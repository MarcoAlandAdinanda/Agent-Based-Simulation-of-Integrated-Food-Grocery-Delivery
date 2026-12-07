"""Serve a browser visualizer for one local simulation run."""

from __future__ import annotations

import argparse
from dataclasses import replace
from decimal import Decimal
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from threading import Lock
import webbrowser

if __package__:
    from .simulation_engine import IntegratedDeliveryModel, SimulationConfig
    from .simulation_experiments import (
        FIXED_PARAMETERS, STAGE_TWO_SCENARIO_IDS, _engine_store_selection, factorial_conditions,
    )
    from .simulation_parameters import DEFAULT_DELIVERY_MODE
    from .simulation_verification import VerificationRun, catalog
else:
    from simulation_engine import IntegratedDeliveryModel, SimulationConfig
    from simulation_experiments import (
        FIXED_PARAMETERS, STAGE_TWO_SCENARIO_IDS, _engine_store_selection, factorial_conditions,
    )
    from simulation_parameters import DEFAULT_DELIVERY_MODE
    from simulation_verification import VerificationRun, catalog


CONFIG_FIELDS = (
    "seed", "daily_customers", "num_drivers", "num_restaurants", "num_stores",
)
SCENARIOS = {
    f"Integrated_{row['scenario_id']}": {
        "delivery_mode": "integrated",
        "store_selection": _engine_store_selection(row["store_selection"]),
        "pickup_order": row["pickup_order"],
    }
    for row in factorial_conditions()
}
SCENARIOS["Separated"] = {
    "delivery_mode": "separated", "store_selection": "uniform", "pickup_order": "grocery_first",
}
FIXED_POLICIES = {name: value for name, value in FIXED_PARAMETERS.items() if name not in CONFIG_FIELDS}
INDICATORS = (
    "customer_lead_time", "driver_profit", "restaurant_revenue", "store_revenue",
    "platform_revenue", "total_emission_g_co2e",
)
ASSETS = Path(__file__).with_name("web_visualizer")
STATIC_FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/app.css": ("app.css", "text/css; charset=utf-8"),
    "/inter.woff2": ("inter.woff2", "font/woff2"),
}


def rows_for_map(rows, fields):
    return [{field: row[field] for field in fields} for row in rows]


def json_value(value):
    if isinstance(value, Decimal):
        return str(value)
    raise TypeError(f"Unsupported snapshot value: {type(value).__name__}")


def map_snapshot(model, revision):
    snapshot = model.snapshot()
    return {
        "revision": revision,
        "width": snapshot["width"],
        "height": snapshot["height"],
        "elapsed_ticks": snapshot["elapsed_ticks"],
        "horizon_ticks": snapshot["horizon_ticks"],
        "finished": snapshot["finished"],
        "drivers": rows_for_map(
            snapshot["drivers"], ("driver_id", "x", "y", "state", "target_pos", "route")
        ),
        "merchants": rows_for_map(
            snapshot["merchants"], ("merchant_id", "kind", "x", "y", "state")
        ),
        "customers": rows_for_map(snapshot["customers"], ("customer_id", "x", "y", "state")),
        "indicators": {key: snapshot["kpis"][key] for key in INDICATORS},
    }


def verification_snapshot(run):
    snapshot = map_snapshot(run.model, run.revision)
    snapshot["verification"] = run.report()
    snapshot["finished"] = run.outcome != "Pending"
    return snapshot


class VisualizerRun:
    def __init__(self, config):
        self.model = IntegratedDeliveryModel(config)
        self.revision = 0

    def snapshot(self):
        config = self.model.config
        scenario = "Separated" if config.delivery_mode == "separated" else next(
            name for name, settings in SCENARIOS.items()
            if all(getattr(config, key) == value for key, value in settings.items())
        )
        snapshot = map_snapshot(self.model, self.revision)
        snapshot["config"] = {
            **{field: getattr(config, field) for field in CONFIG_FIELDS},
            "scenario": scenario,
        }
        return snapshot

    def advance(self, ticks):
        if type(ticks) is not int or not 1 <= ticks <= 8:
            raise ValueError("The tick count must be an integer between 1 and 8.")
        for _ in range(ticks):
            if self.model.finished:
                break
            self.model.step()
        self.revision += 1

    def reset(self, changes):
        if not isinstance(changes, dict) or changes.keys() - {*CONFIG_FIELDS, "scenario"}:
            raise ValueError("Invalid simulation configuration.")
        overrides = changes.copy()
        if "scenario" in overrides:
            name = overrides.pop("scenario")
            if not isinstance(name, str) or name not in SCENARIOS:
                raise ValueError("Select an available experiment scenario.")
            scenario = SCENARIOS[name]
            overrides.update(FIXED_POLICIES, **scenario, p_integration=float(scenario["delivery_mode"] == "integrated"))
        config = replace(self.model.config, **overrides)
        self.model = IntegratedDeliveryModel(config)
        self.revision += 1


class VisualizerServer(ThreadingHTTPServer):
    def __init__(self, port, config):
        self.run = VisualizerRun(config)
        self.verification = None
        self.model_lock = Lock()
        super().__init__(("127.0.0.1", port), VisualizerHandler)

    def verification_run(self):
        if self.verification is None:
            self.verification = VerificationRun(self.run.model.config.demand_csv)
        return self.verification


class VisualizerHandler(BaseHTTPRequestHandler):
    def setup(self):
        self.request.settimeout(5)
        super().setup()

    def log_request(self, code="-", size="-"):
        if isinstance(code, int) and code >= 500:
            super().log_request(code, size)

    def send_body(self, status, content_type, content, cache="no-store"):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", cache)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; frame-ancestors 'none'; base-uri 'none'")
        self.end_headers()
        try:
            self.wfile.write(content)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def send_json(self, status, value):
        self.send_body(
            status, "application/json; charset=utf-8",
            json.dumps(value, default=json_value, allow_nan=False).encode("utf-8"),
        )

    def valid_host(self):
        port = self.server.server_port
        if self.headers.get("Host") in (f"127.0.0.1:{port}", f"localhost:{port}"):
            return True
        self.send_json(HTTPStatus.FORBIDDEN, {"error": "Use the local visualizer address."})
        return False

    def do_GET(self):
        if not self.valid_host():
            return
        if self.path == "/api/scenarios":
            self.send_json(HTTPStatus.OK, SCENARIOS)
            return
        if self.path == "/api/verification/cases":
            self.send_json(HTTPStatus.OK, catalog())
            return
        if self.path == "/api/verification/state":
            with self.server.model_lock:
                snapshot = verification_snapshot(self.server.verification_run())
            self.send_json(HTTPStatus.OK, snapshot)
            return
        if self.path == "/api/state":
            with self.server.model_lock:
                snapshot = self.server.run.snapshot()
            self.send_json(HTTPStatus.OK, snapshot)
            return
        if self.path not in STATIC_FILES:
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        filename, content_type = STATIC_FILES[self.path]
        asset = ASSETS / filename
        if not asset.is_file():
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        self.send_body(HTTPStatus.OK, content_type, asset.read_bytes())

    def do_POST(self):
        if not self.valid_host():
            return
        if self.path not in ("/api/advance", "/api/reset", "/api/verification/advance",
                             "/api/verification/reset", "/api/verification/checkpoint"):
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        origin = self.headers.get("Origin")
        if origin is not None and origin != f"http://{self.headers['Host']}":
            self.send_json(HTTPStatus.FORBIDDEN, {"error": "Requests must come from the local visualizer."})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if self.headers.get_content_type() != "application/json" or not 0 < length <= 4096:
                raise ValueError("Invalid JSON payload.")
            body = json.loads(self.rfile.read(length))
            if not isinstance(body, dict):
                raise ValueError("The JSON payload must be an object.")
            with self.server.model_lock:
                is_verification = self.path.startswith("/api/verification/")
                run = self.server.verification_run() if is_verification else self.server.run
                if type(body.get("revision")) is not int or body["revision"] != run.revision:
                    snapshot = None
                elif is_verification:
                    if self.path.endswith("/reset"):
                        run.reset(body.get("case"), body.get("variant"))
                    else:
                        run.advance(body.get("ticks", 1), jump=self.path.endswith("/checkpoint"))
                    snapshot = verification_snapshot(run)
                else:
                    if self.path == "/api/advance":
                        run.advance(body.get("ticks"))
                    else:
                        run.reset(body.get("config"))
                    snapshot = run.snapshot()
        except (ValueError, TypeError, OSError) as exc:
            self.send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            return
        if snapshot is None:
            self.send_json(HTTPStatus.CONFLICT, {"error": "The run state has changed. Refresh the visualizer to sync."})
        else:
            self.send_json(HTTPStatus.OK, snapshot)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--delivery-mode", choices=("integrated", "separated"), default=DEFAULT_DELIVERY_MODE)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    scenario = "Separated" if args.delivery_mode == "separated" else f"Integrated_{STAGE_TWO_SCENARIO_IDS[0]}"
    config = SimulationConfig(
        p_integration=float(args.delivery_mode == "integrated"), **FIXED_PARAMETERS, **SCENARIOS[scenario],
    )
    try:
        server = VisualizerServer(args.port, config)
    except (ValueError, OSError, OverflowError) as exc:
        parser.error(str(exc))
    with server:
        url = f"http://127.0.0.1:{server.server_port}"
        print(f"Visualizer: {url}  |  Press Ctrl+C to stop.", flush=True)
        if not args.no_browser:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
