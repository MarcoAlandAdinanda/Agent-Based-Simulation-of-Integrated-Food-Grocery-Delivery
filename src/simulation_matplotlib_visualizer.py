"""Desktop simulation playback with the web Simulation layout.

Run: python -B src/simulation_matplotlib_visualizer.py
Reset, applying a new configuration, completion, and close export the current run.
"""

from __future__ import annotations

import argparse
from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP
from dataclasses import replace
from math import ceil, cos, pi, sin
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
from matplotlib.font_manager import FontProperties
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle
from matplotlib.widgets import Button, TextBox
import numpy as np

if __package__:
    from .simulation_engine import DriverState, IntegratedDeliveryModel, add_simulation_arguments, config_from_args
    from .simulation_parameters import DEFAULT_VISUALIZER_INTERVAL_MS
else:
    from simulation_engine import DriverState, IntegratedDeliveryModel, add_simulation_arguments, config_from_args
    from simulation_parameters import DEFAULT_VISUALIZER_INTERVAL_MS


BACKGROUND = "#e8eff8"
SURFACE = "#ffffff"
SUBTLE = "#f3f6f9"
BORDER = "#64748b"
PANEL_BORDER = "#94a3b8"
GRID = "#d8e2f0"
TEXT = "#0f172a"
MUTED = "#334155"
PRIMARY = "#1d4ed8"
PRIMARY_HOVER = "#1e40af"
PRIMARY_LIGHT = "#dbeafe"
FONT_DIR = Path(__file__).with_name("visualizer_fonts")
INTER = FontProperties(fname=FONT_DIR / "Inter-Regular.ttf")
INTER_BOLD = FontProperties(fname=FONT_DIR / "Inter-SemiBold.ttf")

DRIVER_STYLES = {
    DriverState.IDLE: ("#64748b", "Idle"),
    DriverState.FOOD_TRAVEL: ("#1d4ed8", "To restaurant"),
    DriverState.FOOD_PICKUP: ("#0369a1", "Food pickup"),
    DriverState.GROCERY_TRAVEL: ("#0f766e", "To store"),
    DriverState.GROCERY_PICKUP: ("#4d7c0f", "Grocery pickup"),
    DriverState.DELIVER: ("#6d28d9", "Delivering"),
}
INDICATORS = (
    ("customer_lead_time", "Customer lead time", "min"),
    ("driver_profit", "Driver net revenue", "IDR"),
    ("restaurant_revenue", "Restaurant revenue", "IDR"),
    ("store_revenue", "Store revenue", "IDR"),
    ("platform_revenue", "Platform revenue", "IDR"),
)
STORE_OPTIONS = {
    "nearest_restaurant": "Nearest to restaurant",
    "nearest_customer": "Nearest to customer",
    "uniform": "No restriction",
}
PICKUP_OPTIONS = {
    "grocery_first": "Grocery first",
    "food_first": "Food first",
    "nearest_first": "Nearest first",
}
SPEED_OPTIONS = {value: f"{value:g}×" for value in (0.25, 0.5, 1, 2, 4, 8, 10)}
RUN_FIELDS = (
    ("seed", "Seed"), ("daily_customers", "Customers per day"),
    ("num_drivers", "Drivers"), ("num_restaurants", "Restaurants"), ("num_stores", "Stores"),
)
ROUTE_NAMES = {"FOOD_PICKUP": "Restaurant", "GROCERY_PICKUP": "Store", "DELIVER": "Customer"}


class ChoiceField:
    """A Matplotlib button with a compact list of choices drawn over the figure."""

    def __init__(self, view, bounds, options, selected, on_change=None):
        self.view = view
        self.options = options
        self.choices = tuple(options)
        self.value = selected
        self.on_change = on_change
        self.button = view._button(bounds, options[selected], lambda _event: view._open_choice(self), size=8)
        self.button.label.set_x(.08)
        self.button.label.set_ha("left")
        self.button.ax.plot(.91, .5, "v", color=MUTED, markersize=3, transform=self.button.ax.transAxes)

        x, y, width, height = bounds
        self.menu = view._control_axes((x, y - height * len(options), width, height * len(options)))
        self.menu.set_zorder(12)
        self.menu.set_ylim(len(options), 0)
        self.menu.set_xlim(0, 1)
        self.highlight = self.menu.add_patch(Rectangle((0, 0), 1, 1, facecolor=PRIMARY_LIGHT, edgecolor="none"))
        for index, text in enumerate(options.values()):
            self.menu.text(.08, index + .5, text, color=TEXT, fontproperties=INTER, fontsize=8, va="center")
        self.menu.set_visible(False)

    def set_value(self, value):
        self.value = value
        self.button.label.set_text(self.options[value])
        self.highlight.set_y(self.choices.index(value))

    def set_enabled(self, enabled, label=None):
        self.button.set_active(enabled)
        self.button.color = SURFACE if enabled else BACKGROUND
        self.button.ax.set_facecolor(self.button.color)
        self.button.label.set_color(TEXT if enabled else MUTED)
        self.button.label.set_text(self.options[self.value] if label is None else label)

    def choose(self, event):
        if event.ydata is None or not 0 <= event.ydata < len(self.choices):
            return
        self.set_value(self.choices[int(event.ydata)])
        if self.on_change:
            self.on_change(self.value)


class RunField(TextBox):
    def _resize(self, _event):
        # ResizeEvent has no axes or mouse coordinates for TextBox to reparent.
        self.stop_typing()


class GridVisualizer:
    """Render detached engine snapshots. The timer or Step advances the engine."""

    def __init__(
        self, model: IntegratedDeliveryModel,
        interval_ms: int = DEFAULT_VISUALIZER_INTERVAL_MS,
        show_driver_ids: bool = True, show_routes: bool = True,
        output_dir: Path | str | None = None,
    ):
        if interval_ms <= 0:
            raise ValueError("interval_ms must be greater than zero.")
        self.model = model
        self.config = model.config
        self.interval_ms = interval_ms
        self.show_driver_ids = show_driver_ids
        self.show_routes = show_routes
        self.output_dir = Path(output_dir) if output_dir is not None else None
        self.is_closed = False
        self.run_state = "Finished" if model.finished else "Ready"
        self.last_export_path = None
        self.export_error = None
        self._exported = False
        self._run_index = 0
        self._selected_driver = None
        self._driver_positions = {}
        self._choice = None
        self._batch = 1
        self._font_sizes = {}

        with plt.rc_context({"toolbar": "None"}):
            self.figure = plt.figure(figsize=(12.6, 6.7), dpi=100, facecolor=BACKGROUND)
        self.figure.canvas.manager.set_window_title("Food & Grocery Delivery Simulation")
        self._build_layout()
        self.timer = self.figure.canvas.new_timer(interval=interval_ms)
        self.timer.add_callback(self._on_timer)
        self.figure.canvas.mpl_connect("button_press_event", self._on_press)
        self.figure.canvas.mpl_connect("key_press_event", self._on_key)
        self.figure.canvas.mpl_connect("resize_event", self._resize_text)
        self.figure.canvas.mpl_connect("close_event", self._on_close)
        self._refresh_artists()

    def _text(self, x, y, text="", *, size=9, bold=False, color=TEXT, **kwargs):
        return self.figure.text(x, y, text, fontproperties=INTER_BOLD if bold else INTER,
                                fontsize=size, color=color, va="center", **kwargs)

    def _panel(self, x, y, width, height, *, border=PANEL_BORDER):
        self.figure.add_artist(Rectangle(
            (x, y), width, height, transform=self.figure.transFigure, zorder=0,
            facecolor=SURFACE, edgecolor=border, linewidth=.9,
        ))

    def _control_axes(self, bounds):
        axes = self.figure.add_axes(bounds, facecolor=SURFACE)
        axes.set(xticks=[], yticks=[])
        for spine in axes.spines.values():
            spine.set_color(BORDER)
        return axes

    def _button(self, bounds, text, callback, *, primary=False, size=9):
        axes = self._control_axes(bounds)
        button = Button(axes, text, color=PRIMARY if primary else SURFACE,
                        hovercolor=PRIMARY_HOVER if primary else SUBTLE)
        button.label.set_fontproperties(INTER_BOLD if primary else INTER)
        button.label.set_fontsize(size)
        button.label.set_color(SURFACE if primary else TEXT)
        button.on_clicked(callback)
        return button

    def _build_layout(self):
        self._text(.026, .952, "Food & Grocery Delivery Simulation", size=18, bold=True)
        self.status = self._text(.968, .952, ha="right", size=9, bold=True, color=PRIMARY,
                                 bbox={"boxstyle": "square,pad=.35", "facecolor": SURFACE,
                                       "edgecolor": PRIMARY, "linewidth": .9})
        self._panel(.025, .840, .950, .065)
        self.play_button = self._button((.038, .853, .057, .039), "Play", self._toggle_pause, primary=True)
        self.step_button = self._button((.101, .853, .054, .039), "Step", self._step_once)
        self.reset_button = self._button((.161, .853, .058, .039), "Reset", self._reset)
        self._text(.234, .872, "Speed", color=MUTED)
        self.speed = ChoiceField(self, (.273, .853, .063, .039), SPEED_OPTIONS, 1, self._change_speed)
        self.clock_text = self._text(.755, .872, ha="right", size=9, bold=True)
        progress = self._control_axes((.767, .869, .071, .006))
        progress.set_facecolor(GRID)
        for spine in progress.spines.values():
            spine.set_visible(False)
        self.progress_fill = progress.add_patch(Rectangle((0, 0), 0, 1, color=PRIMARY, linewidth=0))
        self.tick_text = self._text(.963, .872, ha="right", size=9, color=MUTED)
        self.footer = self._text(.026, .028, size=8, color=MUTED)
        self._build_map()
        self._build_indicators()
        self._build_configuration()

    def _build_map(self):
        self._panel(.025, .055, .555, .760)
        self._text(.044, .787, "Simulation map", size=11, bold=True)
        self.axis = self.figure.add_axes((.049, .211, .507, .550), facecolor=SURFACE)
        width, height = self.model.grid.width, self.model.grid.height
        self.axis.set(xlim=(-.5, width - .5), ylim=(-.5, height - .5), aspect="equal")
        for axis, cells in ((self.axis.xaxis, width), (self.axis.yaxis, height)):
            axis.set_ticks(np.arange(0, cells, 5))
            axis.set_ticks(np.arange(-.5, cells, 1), minor=True)
            for label in axis.get_ticklabels():
                label.set_fontproperties(INTER)
                label.set_fontsize(7.5)
        self.axis.tick_params(which="both", length=0, pad=5, colors=MUTED)
        self.axis.grid(which="minor", color=GRID, linewidth=.55)
        self.axis.set_axisbelow(True)
        for spine in self.axis.spines.values():
            spine.set_color(BORDER)
        self.driver_scatters = {
            state: self.axis.scatter([], [], s=32, c=color, edgecolors=SURFACE, linewidths=.65, zorder=6, label=label)
            for state, (color, label) in DRIVER_STYLES.items()
        }
        self.restaurant_scatter = self.axis.scatter([], [], s=26, marker="s", c="#b45309", zorder=4, label="Restaurant")
        self.store_scatter = self.axis.scatter([], [], s=30, marker="^", c="#047857", zorder=4, label="Store")
        self.customer_scatter = self.axis.scatter([], [], s=22, marker="D", c="#be185d", zorder=3, label="Customer")
        self.selected_marker = self.axis.scatter([], [], s=77, facecolors="none", edgecolors=TEXT, linewidths=1.1, zorder=7)
        self.driver_label = self.axis.text(0, 0, "", fontproperties=INTER_BOLD, fontsize=8, color=TEXT, zorder=8)
        self.active_lines = LineCollection([], colors=PRIMARY_HOVER, linewidth=1.6, zorder=2)
        self.remaining_lines = LineCollection([], colors=MUTED, linewidth=1.05, linestyles="dashed", alpha=.75, zorder=1)
        self.axis.add_collection(self.active_lines)
        self.axis.add_collection(self.remaining_lines)
        self.driver_state = self._text(.044, .163, size=9, bold=True)
        self.driver_route = self._text(.044, .137, size=8, color=MUTED)
        route_keys = [Line2D([], [], color=PRIMARY_HOVER, label="Current destination"),
                      Line2D([], [], color=MUTED, linestyle="--", label="Remaining route")]
        legend_font = INTER.copy()
        legend_font.set_size(7.4)
        self.legend = self.figure.legend(
            handles=[*self.driver_scatters.values(), self.restaurant_scatter, self.store_scatter,
                     self.customer_scatter, *route_keys],
            loc="lower center", bbox_to_anchor=(.3025, .054), ncols=6,
            frameon=False, prop=legend_font, borderpad=.2, columnspacing=.55, handlelength=1.25,
            handletextpad=.38, labelcolor=MUTED, markerscale=.8,
        )

    def _build_indicators(self):
        self._panel(.600, .429, .375, .386)
        self._text(.617, .785, "Performance indicators", size=11, bold=True)
        self.indicator_texts = {}
        if "total_emission_g_co2e" in self.model.snapshot()["kpis"]:
            emission_indicator = ("total_emission_g_co2e", "Total CO₂e emission", "g CO₂e")
        else:
            emission_indicator = ("total_emission_g_co2", "Total CO₂ emission", "g CO₂")
        for index, (key, label, unit) in enumerate((*INDICATORS, emission_indicator)):
            row, column = divmod(index, 2)
            x, y = .617 + column * .181, .666 - row * .109
            self._panel(x, y, .160, .091, border=BORDER)
            self._text(x + .012, y + .077, label, size=8.5, bold=True, color=MUTED)
            self.indicator_texts[key] = self._text(x + .012, y + .042, size=16, bold=True)
            self._text(x + .012, y + .011, unit, size=7.5, color=MUTED)

    def _build_configuration(self):
        self._panel(.600, .055, .375, .350)
        self._text(.617, .375, "Run configuration", size=11, bold=True)
        self._text(.617, .333, "Delivery mode", size=8, color=MUTED)
        self.mode_buttons = {
            name: self._button((.738 + index * .113, .315, .107, .036), name.title(),
                               lambda _event, mode=name: self._set_delivery_mode(mode), size=8.5)
            for index, name in enumerate(("integrated", "separated"))
        }
        self._text(.617, .292, "Store selection", size=8, color=MUTED)
        self._text(.798, .292, "Pickup order", size=8, color=MUTED)
        self.store_choice = ChoiceField(self, (.617, .245, .160, .034), STORE_OPTIONS, self.config.store_selection)
        self.pickup_choice = ChoiceField(self, (.798, .245, .160, .034), PICKUP_OPTIONS, self.config.pickup_order)
        self.inputs = {}
        for index, (key, label) in enumerate(RUN_FIELDS):
            row, column = divmod(index, 3)
            x, y = .617 + .116 * column, .177 - .065 * row
            self._text(x, y + .046, label, size=8, color=MUTED)
            editor = RunField(self._control_axes((x, y, .109, .033)), "", initial=str(getattr(self.config, key)),
                              color=SURFACE, hovercolor=SUBTLE, label_pad=.02)
            editor.text_disp.set_fontproperties(INTER)
            editor.text_disp.set_fontsize(9)
            editor.text_disp.set_color(TEXT)
            self.inputs[key] = editor
        self.apply_button = self._button((.617, .069, .341, .032), "Apply and start a new run", self._apply)
        self._sync_fields()

    def _resize_text(self, _event):
        width, height = self.figure.bbox.size
        scale = min(1., width / 1260, height / 670)
        choices = (self.speed, self.store_choice, self.pickup_choice)
        widgets = (self.play_button, self.step_button, self.reset_button, self.apply_button,
                   *self.mode_buttons.values(), *(choice.button for choice in choices))
        fields = [
            *self.figure.texts, *self.legend.get_texts(),
            *(widget.label for widget in widgets),
            *(editor.text_disp for editor in self.inputs.values()),
            *(text for choice in choices for text in choice.menu.texts),
        ]
        for field in fields:
            baseline = self._font_sizes.setdefault(field, field.get_fontsize())
            field.set_fontsize(max(6., baseline * scale))
        self.figure.canvas.draw_idle()

    def _set_delivery_mode(self, mode):
        self.draft_mode = mode
        for option, button in self.mode_buttons.items():
            selected = option == mode
            button.color = PRIMARY if selected else SURFACE
            button.hovercolor = PRIMARY_HOVER if selected else SUBTLE
            button.ax.set_facecolor(button.color)
            button.label.set_color(SURFACE if selected else TEXT)
        separated = mode == "separated"
        self.store_choice.set_enabled(not separated, "No restriction" if separated else None)
        self.pickup_choice.set_enabled(not separated, "One pickup per order" if separated else None)
        self.figure.canvas.draw_idle()

    def _sync_fields(self):
        self.store_choice.set_value(self.config.store_selection)
        self.pickup_choice.set_value(self.config.pickup_order)
        self._set_delivery_mode(self.config.delivery_mode or "integrated")
        for key, editor in self.inputs.items():
            editor.set_val(str(getattr(self.config, key)))

    def _open_choice(self, choice):
        was_open = self._choice is choice
        self._close_choice()
        if not was_open:
            self._choice = choice
            choice.menu.set_visible(True)
            choice.highlight.set_y(choice.choices.index(choice.value))
        self.figure.canvas.draw_idle()

    def _close_choice(self):
        if self._choice is not None:
            self._choice.menu.set_visible(False)
            self._choice = None

    def _on_press(self, event):
        if event.button != 1:
            return
        if self._choice is not None:
            choice = self._choice
            if event.inaxes is choice.menu:
                choice.choose(event)
                self._close_choice()
                self.figure.canvas.draw_idle()
                return
            if event.inaxes is choice.button.ax:
                return
            self._close_choice()
            self.figure.canvas.draw_idle()
        if event.inaxes is not self.axis:
            return
        nearest, radius = None, 11
        for driver_id, point in self._driver_positions.items():
            px, py = self.axis.transData.transform(point)
            distance = np.hypot(px - event.x, py - event.y)
            if distance <= radius:
                nearest, radius = driver_id, distance
        self._selected_driver = nearest
        self._refresh_artists()

    def _on_key(self, event):
        if event.key == "escape":
            self._close_choice()
            if self._selected_driver is not None:
                self._selected_driver = None
                self._refresh_artists()
            else:
                self.figure.canvas.draw_idle()

    @staticmethod
    def _display_positions(snapshot):
        """Separate markers that share a cell in the drawing."""
        cells = defaultdict(list)
        for group, key in (("drivers", "driver_id"), ("merchants", "merchant_id"), ("customers", "customer_id")):
            for row in snapshot[group]:
                cells[(row["x"], row["y"])].append((group, row[key]))
        positions = {}
        for cell, members in cells.items():
            members.sort(key=lambda item: item[1])
            for index, key in enumerate(members):
                angle = 2 * pi * index / len(members) + pi / 4
                offset = .25 if len(members) > 1 else 0.
                positions[key] = (cell[0] + offset * cos(angle), cell[1] + offset * sin(angle))
        return positions

    @staticmethod
    def _offsets(points):
        return np.asarray(points, dtype=float).reshape((-1, 2))

    @staticmethod
    def _number(value):
        if value is None:
            return "—"
        rounded = Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        return f"{rounded:,f}".rstrip("0").rstrip(".")

    def _update_dashboard(self, snapshot):
        tick = snapshot["last_tick"] or 0
        elapsed, horizon = snapshot["elapsed_ticks"], snapshot["horizon_ticks"]
        day, minute = divmod(tick, horizon)
        self.clock_text.set_text((f"D+{day} " if day else "") + f"{minute // 60:02d}:{minute % 60:02d}")
        self.tick_text.set_text(f"{elapsed:,} / {horizon:,} ticks")
        self.progress_fill.set_width(min(1, elapsed / horizon))
        self.status.set_text(self.run_state)
        self.status.get_bbox_patch().set_facecolor(PRIMARY_LIGHT if self.run_state == "Running" else SURFACE)
        self.play_button.label.set_text("Pause" if self.run_state == "Running" else "Play")
        for button, active, face, ink in (
            (self.play_button, not self.model.finished, PRIMARY, SURFACE),
            (self.step_button, not self.model.finished and self.run_state != "Running", SURFACE, TEXT),
        ):
            button.set_active(active)
            button.color = face if active else BACKGROUND
            button.ax.set_facecolor(button.color)
            button.label.set_color(ink if active else MUTED)
        for key, artist in self.indicator_texts.items():
            artist.set_text(self._number(snapshot["kpis"][key]))

    def _refresh_artists(self, *, redraw=True):
        snapshot = self.model.snapshot()
        positions = self._display_positions(snapshot)
        self._driver_positions = {row["driver_id"]: positions["drivers", row["driver_id"]] for row in snapshot["drivers"]}
        for state, scatter in self.driver_scatters.items():
            scatter.set_offsets(self._offsets([self._driver_positions[row["driver_id"]]
                                              for row in snapshot["drivers"] if row["state"] == state]))
        for kind, scatter in (("FOOD", self.restaurant_scatter), ("GROCERY", self.store_scatter)):
            merchants = [row for row in snapshot["merchants"] if row["kind"] == kind]
            scatter.set_offsets(self._offsets([positions["merchants", row["merchant_id"]] for row in merchants]))
            scatter.set_edgecolors([TEXT if row["state"] == "ACTIVE" else SURFACE for row in merchants])
            scatter.set_linewidths([1.15 if row["state"] == "ACTIVE" else .55 for row in merchants])
        self.customer_scatter.set_offsets(self._offsets([positions["customers", row["customer_id"]] for row in snapshot["customers"]]))
        driver = next((row for row in snapshot["drivers"] if row["driver_id"] == self._selected_driver), None)
        self._update_selected_driver(driver)
        self._update_dashboard(snapshot)
        if redraw:
            self.figure.canvas.draw_idle()

    def _update_selected_driver(self, driver):
        if driver is None:
            self.selected_marker.set_offsets(self._offsets([]))
            for artist in (self.driver_label, self.driver_state, self.driver_route):
                artist.set_text("")
            self.active_lines.set_segments([])
            self.remaining_lines.set_segments([])
            return
        driver_id = driver["driver_id"]
        x, y = self._driver_positions[driver_id]
        self.selected_marker.set_offsets([(x, y)])
        self.driver_label.set_text(f"D{driver_id}" if self.show_driver_ids else "")
        near_right_edge = x > self.model.grid.width - 4
        self.driver_label.set_position((x - .48 if near_right_edge else x + .48, y + .38))
        self.driver_label.set_ha("right" if near_right_edge else "left")
        state = DRIVER_STYLES[driver["state"]][1]
        self.driver_state.set_text(f"D{driver_id} · {state} · ({driver['x']}, {driver['y']})")
        route = driver["route"]
        stops = [stop["pos"] for stop in route]
        self.active_lines.set_segments([[(x, y), stops[0]]] if self.show_routes and stops else [])
        self.remaining_lines.set_segments(list(zip(stops, stops[1:])) if self.show_routes else [])
        self.driver_route.set_text(
            " → ".join(f"{ROUTE_NAMES[stop['action']]} {stop['pos']}" for stop in route)
            if route and self.show_routes else ("No current destination." if not route else "")
        )

    def _save_current_run(self):
        if self._exported:
            return True
        destination = self.output_dir
        if destination is not None and self._run_index:
            destination = destination.parent / f"{destination.name}_reset_{self._run_index}"
        try:
            self.last_export_path = self.model.export_results(destination)
        except (OSError, ValueError) as exc:
            self.export_error = str(exc)
            self.footer.set_text(f"Export failed: {exc}")
            self.footer.set_color("#9f1239")
            print(f"Export failed: {exc}")
            return False
        self._exported = True
        self.export_error = None
        self.footer.set_text("Results exported.")
        self.footer.set_color(MUTED)
        print(f"{self.model.summary()['run_status']} results: {self.last_export_path}")
        return True

    def _advance_once(self):
        if self.model.finished:
            return
        self.model.step()
        if self.model.finished:
            self.timer.stop()
            self.run_state = "Finished"
            self._save_current_run()

    def _toggle_pause(self, _event=None):
        if self.model.finished or self.is_closed:
            return
        if self.run_state == "Running":
            self.timer.stop()
            self.run_state = "Paused"
        else:
            self.run_state = "Running"
            self.timer.start()
        self._refresh_artists()

    def _step_once(self, _event=None):
        if self.is_closed or self.model.finished or self.run_state == "Running":
            return
        self.run_state = "Paused"
        self._advance_once()
        self._refresh_artists()

    def _on_timer(self):
        if self.run_state != "Running" or self.is_closed:
            return
        for _ in range(self._batch):
            self._advance_once()
            if self.model.finished:
                break
        self._refresh_artists()

    def _change_speed(self, speed):
        self._batch = min(8, ceil(speed))
        self.timer.interval = max(1, round(self.interval_ms * self._batch / speed))

    def _reset(self, _event=None):
        self._restart(apply=False)

    def _apply(self, _event=None):
        self._restart(apply=True)

    def _edited_config(self):
        values = {}
        for key, label in RUN_FIELDS:
            try:
                values[key] = int(self.inputs[key].text)
            except ValueError as exc:
                raise ValueError(f"{label} must be a whole number.") from exc
        separated = self.draft_mode == "separated"
        return replace(
            self.config, **values, delivery_mode=self.draft_mode, p_integration=float(not separated),
            store_selection="uniform" if separated else self.store_choice.value,
            pickup_order="grocery_first" if separated else self.pickup_choice.value,
        )

    def _restart(self, *, apply):
        if self.is_closed:
            return
        self.timer.stop()
        self._close_choice()
        if self.run_state == "Running":
            self.run_state = "Paused"
        try:
            config = self._edited_config() if apply else self.config
            candidate = IntegratedDeliveryModel(config, scenario=None if apply else self.model.experiment_scenario)
            if not apply and candidate.demand_sha256 != self.model.demand_sha256:
                raise ValueError("Demand CSV changed; restore it to reset with identical inputs.")
        except (OSError, ValueError, OverflowError) as exc:
            self.footer.set_text(f"{'Apply' if apply else 'Reset'} failed: {exc}")
            self.footer.set_color("#9f1239")
            self._refresh_artists()
            return
        if not self._save_current_run():
            self._refresh_artists()
            return
        self.model, self.config = candidate, config
        self._run_index += 1
        self._exported = False
        self._selected_driver = None
        self.run_state = "Ready"
        self._sync_fields()
        self._refresh_artists()

    def _on_close(self, _event=None):
        if self.is_closed:
            return
        self.is_closed = True
        self.timer.stop()
        self._save_current_run()

    def run(self):
        plt.show()
        self._on_close()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    add_simulation_arguments(parser)
    parser.set_defaults(store_selection=None, pickup_order=None)
    parser.add_argument("--interval-ms", type=int, default=DEFAULT_VISUALIZER_INTERVAL_MS)
    parser.add_argument("--hide-driver-ids", action="store_true")
    parser.add_argument("--hide-routes", action="store_true")
    args = parser.parse_args(argv)
    if args.delivery_mode == "separated":
        if args.store_selection not in (None, "uniform"):
            parser.error("Separated delivery uses unrestricted store selection.")
        args.store_selection = "uniform"
        args.pickup_order = "grocery_first"
    else:
        args.store_selection = args.store_selection or "nearest_customer"
        args.pickup_order = args.pickup_order or "food_first"
    try:
        view = GridVisualizer(IntegratedDeliveryModel(config_from_args(args)), interval_ms=args.interval_ms,
                              show_driver_ids=not args.hide_driver_ids, show_routes=not args.hide_routes,
                              output_dir=args.output_dir)
    except (ValueError, OSError, OverflowError) as exc:
        parser.error(str(exc))
    view.run()
    if view.export_error is not None:
        parser.exit(1, f"Export failed: {view.export_error}\n")


if __name__ == "__main__":
    main()
