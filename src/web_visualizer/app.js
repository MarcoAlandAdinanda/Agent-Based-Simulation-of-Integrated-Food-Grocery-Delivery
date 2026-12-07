const byId = (id) => document.getElementById(id);
const play = byId("play");
const step = byId("step");
const reset = byId("reset");
const speed = byId("speed");
const form = byId("config");
const deliveryMode = form.elements.namedItem("delivery_mode");
const storeSelection = form.elements.namedItem("store_selection");
const pickupOrder = form.elements.namedItem("pickup_order");
const mapMode = byId("map-mode");
const verificationCase = byId("verification-case");
const verificationVariant = byId("verification-variant");
const jump = byId("verification-jump");
const canvas = byId("map");
const ctx = canvas.getContext("2d");
const grid = document.createElement("canvas");
const gridCtx = grid.getContext("2d");
const metricElements = document.querySelectorAll("[data-metric]");
const numbers = new Intl.NumberFormat("en-US", { maximumFractionDigits: 2 });
const integers = new Intl.NumberFormat("en-US");
const separatedColors = { food: "#b45309", grocery: "#6d28d9" };

const driverStyles = {
  IDLE: ["#64748b", "Idle"],
  FOOD_TRAVEL: ["#1d4ed8", "To restaurant"],
  FOOD_PICKUP: ["#0369a1", "Food pickup"],
  GROCERY_TRAVEL: ["#0f766e", "To store"],
  GROCERY_PICKUP: ["#4d7c0f", "Grocery pickup"],
  DELIVER: ["#6d28d9", "Delivering"],
};

let state;
let scenarios;
let integratedFactors = { store_selection: storeSelection.value, pickup_order: pickupOrder.value };
let playing = false;
let timer;
let pendingFrame;
let changingRun = false;
let hasPlayed = false;
let metricsAt = -Infinity;
let drawQueued = false;
let gridKey = "";
let hitTargets = [];
let selectedDriverId;
let verificationCases;

function runPath(action) {
  return `/api/${state?.verification ? "verification/" : ""}${action}`;
}

async function request(path, payload) {
  const response = await fetch(path, payload === undefined ? undefined : {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ revision: state.revision, ...payload }),
  });
  const data = await response.json();
  if (!response.ok) {
    const error = new Error(data.error ?? "The simulation request failed.");
    error.status = response.status;
    throw error;
  }
  return data;
}

function showError(message) {
  const element = byId("error");
  element.textContent = message;
  element.hidden = !message;
}

function updateControls() {
  play.textContent = playing ? "Pause" : "Play";
  play.disabled = !state || changingRun || state.finished || Boolean(pendingFrame && !playing);
  step.disabled = !state || playing || Boolean(pendingFrame) || changingRun || state.finished;
  reset.disabled = !state || changingRun;
  reset.textContent = state?.verification ? "Reset case" : "Reset";
  mapMode.disabled = !state || changingRun;
  byId("verification-controls").disabled = changingRun;
  jump.disabled = Boolean(state?.finished || state?.elapsed_ticks >= state?.verification?.checkpoint);
  byId("config-fields").disabled = !state || changingRun;
  byId("run-status").textContent = !state ? "Disconnected"
    : state.finished ? "Finished"
    : playing ? "Running"
    : hasPlayed ? "Paused" : "Ready";
}

function pause() {
  playing = false;
  clearTimeout(timer);
  if (state) updateMetrics();
  updateControls();
}

function formatClock(elapsed, horizon) {
  const tick = Math.max(0, elapsed - 1);
  const day = Math.floor(tick / horizon);
  const minute = tick % horizon;
  const hh = String(Math.floor(minute / 60)).padStart(2, "0");
  const mm = String(minute % 60).padStart(2, "0");
  return (day ? `D+${day} ` : "") + `${hh}:${mm}`;
}

function updateMetrics() {
  metricsAt = performance.now();
  for (const element of metricElements) {
    const value = state.indicators[element.dataset.metric];
    element.textContent = value === null ? "—" : numbers.format(value);
  }
  if (state.verification) renderVerification(state.verification);
}

function showState(next, forceMetrics = false) {
  state = next;
  const verification = Boolean(state.verification);
  mapMode.value = verification ? "verification" : "simulation";
  byId("verification-panel").hidden = !verification;
  byId("verification-timeline").hidden = !verification;
  byId("matching-activity").hidden = !state.verification?.matching_activity;
  const separated = Boolean(state.verification?.separated_activity);
  byId("separated-activity").hidden = !separated;
  byId("verification-trail-legend").hidden = !verification || separated;
  document.querySelectorAll("[data-separated-trail]").forEach((element) => {
    element.hidden = !separated;
  });
  document.querySelectorAll("[data-planned-route]").forEach((element) => {
    element.hidden = separated || Boolean(state.verification?.actual_path_only);
  });
  byId("config-panel").hidden = verification;
  byId("progress").hidden = verification;
  if (state.finished) playing = false;
  byId("clock").textContent = formatClock(state.elapsed_ticks, state.horizon_ticks);
  byId("ticks").textContent = verification ? `Ticks executed: ${integers.format(state.elapsed_ticks)}`
    : `${integers.format(state.elapsed_ticks)} / ${integers.format(state.horizon_ticks)} ticks`;
  byId("progress").max = state.horizon_ticks;
  byId("progress").value = state.elapsed_ticks;
  if (forceMetrics || !playing || performance.now() - metricsAt >= 200) updateMetrics();
  updateControls();
  queueDraw();
}

function syncConfig() {
  const { scenario, ...numericConfig } = state.config;
  const settings = scenarios[scenario];
  deliveryMode.value = settings.delivery_mode;
  if (settings.delivery_mode === "integrated") integratedFactors = settings;
  syncFactors();
  for (const [key, value] of Object.entries(numericConfig)) {
    form.elements.namedItem(key).value = value;
  }
  selectedDriverId = undefined;
}

function syncFactors() {
  const separated = deliveryMode.value === "separated";
  storeSelection.disabled = pickupOrder.disabled = separated;
  storeSelection.value = separated ? scenarios.Separated.store_selection : integratedFactors.store_selection;
  pickupOrder.value = separated ? "" : integratedFactors.pickup_order;
}

async function handleError(error) {
  pause();
  showError(error.message);
  // Reconcile the local view after a failed connection or a change from another tab.
  try {
    const next = await request(runPath("state"));
    const configChanged = JSON.stringify(next.config) !== JSON.stringify(state?.config);
    showState(next, true);
    if (configChanged && !next.verification) syncConfig();
  } catch {
    // A later request can reconnect to the same local server.
  }
}

function startFrame() {
  if (!playing) return;
  const rate = (state.verification ? 4 : 20) * Number(speed.value);
  const ticks = Math.min(8, Math.max(1, Math.ceil(rate / 20)));
  const interval = ticks * 1000 / rate;
  const start = performance.now();
  pendingFrame = request(runPath("advance"), { ticks })
    .then((next) => showState(next))
    .catch(handleError)
    .finally(() => {
      pendingFrame = undefined;
      updateControls();
      if (playing) timer = setTimeout(startFrame, Math.max(0, interval - (performance.now() - start)));
    });
}

async function runAction(path, payload) {
  if (!state || changingRun) return;
  changingRun = true;
  pause();
  await pendingFrame;
  showError("");
  try {
    const next = await request(path, payload);
    hasPlayed = next.elapsed_ticks > 0;
    showState(next, true);
    if (path === "/api/reset") syncConfig();
    if (path === "/api/verification/reset") selectedDriverId = next.drivers[0]?.driver_id;
  } catch (error) {
    await handleError(error);
  } finally {
    changingRun = false;
    updateControls();
  }
}

play.addEventListener("click", () => {
  if (playing) {
    pause();
    return;
  }
  showError("");
  hasPlayed = playing = true;
  updateControls();
  startFrame();
});
step.addEventListener("click", () => runAction(runPath("advance"), { ticks: 1 }));
reset.addEventListener("click", () => {
  const report = state.verification;
  const payload = report ? { case: report.case, variant: report.variant } : { config: {} };
  runAction(runPath("reset"), payload);
});

mapMode.addEventListener("change", async () => {
  const verification = mapMode.value === "verification";
  changingRun = true;
  pause();
  await pendingFrame;
  showError("");
  try {
    let next;
    if (verification) {
      const [snapshot, cases] = await Promise.all([
        request("/api/verification/state"),
        verificationCases ?? request("/api/verification/cases"),
      ]);
      if (!verificationCases) {
        verificationCases = cases;
        verificationCase.replaceChildren(...cases.map(({ id, title }) => new Option(title, id)));
      }
      next = snapshot;
      selectedDriverId = next.drivers[0]?.driver_id;
    } else {
      next = await request("/api/state");
    }
    hasPlayed = next.elapsed_ticks > 0;
    showState(next, true);
    if (!verification) syncConfig();
  } catch (error) {
    await handleError(error);
  } finally {
    changingRun = false;
    mapMode.value = state.verification ? "verification" : "simulation";
    updateControls();
  }
});

verificationCase.addEventListener("change", () => {
  runAction("/api/verification/reset", { case: verificationCase.value });
});
verificationVariant.addEventListener("change", () => {
  runAction("/api/verification/reset", { case: state.verification.case, variant: verificationVariant.value });
});
jump.addEventListener("click", () => runAction("/api/verification/checkpoint", { ticks: 1 }));
for (const radio of deliveryMode) radio.addEventListener("change", syncFactors);
for (const factor of [storeSelection, pickupOrder]) {
  factor.addEventListener("change", () => {
    integratedFactors = { store_selection: storeSelection.value, pickup_order: pickupOrder.value };
  });
}
form.addEventListener("submit", (event) => {
  event.preventDefault();
  const scenario = deliveryMode.value === "separated" ? "Separated" : Object.keys(scenarios).find((name) => {
    const settings = scenarios[name];
    return settings.delivery_mode === "integrated"
      && settings.store_selection === storeSelection.value && settings.pickup_order === pickupOrder.value;
  });
  if (!scenario) {
    showError("Select an available combination of experiment factors.");
    return;
  }
  const config = { scenario };
  for (const input of form.querySelectorAll('input[type="number"]')) {
    config[input.name] = input.valueAsNumber;
  }
  runAction("/api/reset", { config });
});
document.addEventListener("visibilitychange", () => {
  if (document.hidden && playing) pause();
});

function renderVerification(report) {
  verificationCase.value = report.case;
  const variants = verificationCases.find(({ id }) => id === report.case).variants;
  if (verificationVariant.dataset.case !== report.case) {
    verificationVariant.dataset.case = report.case;
    verificationVariant.replaceChildren(...variants.map(([id, title]) => new Option(title, id)));
  }
  verificationVariant.value = report.variant;
  byId("verification-variant-field").hidden = variants.length <= 1;
  jump.hidden = report.checkpoint === null || state.elapsed_ticks >= report.checkpoint;
  if (report.matching_activity) renderMatchingActivity(report.matching_activity);
  if (report.separated_activity) renderSeparatedActivity(report.separated_activity);
  const list = byId("verification-events");
  const signature = JSON.stringify(report.events);
  if (list.dataset.events === signature) return;
  list.dataset.events = signature;
  byId("verification-empty").hidden = Boolean(report.events.length);
  const follow = list.scrollTop + list.clientHeight >= list.scrollHeight - 8;
  list.replaceChildren(...report.events.map(({ tick, text }) => {
    const item = document.createElement("li");
    const at = document.createElement("time");
    at.textContent = `Tick ${tick}`;
    item.append(at, text);
    return item;
  }));
  if (follow) list.scrollTop = list.scrollHeight;
}

function renderMatchingActivity(activity) {
  const label = driverStyles[activity.state][1];
  byId("matching-driver").textContent = `D${activity.driver_id} · ${label}${activity.active_order === null ? "" : ` · Order ${activity.active_order}`}`;
  byId("matching-queue-title").textContent = `Waiting orders (${activity.queue.length})`;
  byId("matching-empty").hidden = activity.queue.length > 0;
  byId("matching-queue").replaceChildren(...activity.queue.map(({ id, created_tick }) => {
    const item = document.createElement("li");
    const order = document.createElement("span");
    const time = document.createElement("span");
    order.textContent = `Order ${id}`;
    time.textContent = `Since tick ${created_tick}`;
    item.append(order, time);
    return item;
  }));
}

function renderSeparatedActivity(deliveries) {
  byId("separated-empty").hidden = deliveries.length > 0;
  byId("separated-orders").replaceChildren(...deliveries.map((delivery) => {
    const item = document.createElement("li");
    item.dataset.kind = delivery.kind;
    const label = document.createElement("strong");
    const timing = document.createElement("small");
    const kind = delivery.kind === "food" ? "Food" : "Grocery";
    const status = { DELIVERED: "Delivered", COMPLETED: "Completed" }[delivery.status] ?? driverStyles[delivery.state][1];
    label.textContent = `${kind} · D${delivery.driver_id} · ${status}`;
    timing.textContent = `Assigned at tick ${delivery.assigned_tick}${delivery.departure_tick === null
      ? "" : ` · Delivery started at tick ${delivery.departure_tick}`}`;
    item.append(label, timing);
    return item;
  }));
}

function queueDraw() {
  if (drawQueued) return;
  drawQueued = true;
  requestAnimationFrame(() => {
    drawQueued = false;
    if (state) drawMap();
  });
}

function drawGrid(width, height, ratio, frame) {
  grid.width = canvas.width;
  grid.height = canvas.height;
  const g = gridCtx;
  g.setTransform(ratio, 0, 0, ratio, 0, 0);
  g.fillStyle = "#ffffff";
  g.fillRect(0, 0, width, height);
  g.fillStyle = "#f8fafc";
  g.fillRect(frame.x, frame.y, frame.w, frame.h);
  g.font = "10px Inter";
  g.lineWidth = 0.65;
  for (let x = 0; x <= frame.view.width; x++) {
    const cell = frame.x + x * frame.cell;
    const coordinate = x + frame.view.x;
    g.strokeStyle = coordinate % 5 ? "#e2e8f0" : "#cbd5e1";
    line(g, [cell, frame.y], [cell, frame.y + frame.h]);
    if (x < frame.view.width && coordinate % 5 === 0) {
      g.fillStyle = "#475569";
      g.textAlign = "center";
      g.fillText(coordinate, cell + frame.cell / 2, frame.y + frame.h + 17);
    }
  }
  for (let y = 0; y <= frame.view.height; y++) {
    const cell = frame.y + frame.h - y * frame.cell;
    const coordinate = y + frame.view.y;
    g.strokeStyle = coordinate % 5 ? "#e2e8f0" : "#cbd5e1";
    line(g, [frame.x, cell], [frame.x + frame.w, cell]);
    if (y < frame.view.height && coordinate % 5 === 0) {
      g.fillStyle = "#475569";
      g.textAlign = "right";
      g.textBaseline = "middle";
      g.fillText(coordinate, frame.x - 7, cell - frame.cell / 2);
    }
  }
}

function line(context, from, to) {
  context.beginPath();
  context.moveTo(...from);
  context.lineTo(...to);
  context.stroke();
}

function positionsForMap() {
  const groups = [
    [state.drivers, "driver_id"], [state.merchants, "merchant_id"], [state.customers, "customer_id"],
  ];
  const cells = new Map();
  const positions = new Map();
  for (const [rows, id] of groups) {
    for (const row of rows) {
      const key = `${row.x},${row.y}`;
      if (!cells.has(key)) cells.set(key, []);
      cells.get(key).push({ row, id: row[id] });
    }
  }
  for (const members of cells.values()) {
    members.sort((a, b) => a.id - b.id);
    for (const [index, { row }] of members.entries()) {
      const angle = 2 * Math.PI * index / members.length + Math.PI / 4;
      const offset = members.length > 1 ? 0.25 : 0;
      positions.set(row, [row.x + offset * Math.cos(angle), row.y + offset * Math.sin(angle)]);
    }
  }
  return positions;
}

function marker([x, y], shape, size, color, outline = "#ffffff") {
  ctx.beginPath();
  if (shape === "circle") {
    ctx.arc(x, y, size, 0, Math.PI * 2);
  } else if (shape === "square") {
    ctx.rect(x - size, y - size, size * 2, size * 2);
  } else {
    ctx.moveTo(x, y - size);
    ctx.lineTo(x + size, y + (shape === "diamond" ? 0 : size));
    if (shape === "diamond") ctx.lineTo(x, y + size);
    ctx.lineTo(x - size, y + (shape === "diamond" ? 0 : size));
    ctx.closePath();
  }
  ctx.fillStyle = color;
  ctx.fill();
  ctx.strokeStyle = outline;
  ctx.lineWidth = outline === "#ffffff" ? 0.85 : 1.4;
  ctx.stroke();
}

function drawRoutes(driver, position, project) {
  if (!driver.route.length && !driver.target_pos) return;
  const [color] = driverStyles[driver.state];
  const target = driver.target_pos ?? driver.route[0].pos;
  ctx.globalAlpha = 0.95;
  ctx.strokeStyle = color;
  ctx.lineWidth = 2.2;
  line(ctx, position, project(target));
  ctx.setLineDash([4, 3]);
  const [first] = driver.route;
  if (first && (first.pos[0] !== target[0] || first.pos[1] !== target[1])) {
    line(ctx, project(target), project(first.pos));
  }
  for (let i = 1; i < driver.route.length; i++) {
    line(ctx, project(driver.route[i - 1].pos), project(driver.route[i].pos));
  }
  ctx.setLineDash([]);
  ctx.globalAlpha = 1;
}

function updateDriverDetail(driver) {
  const detail = byId("driver-detail");
  detail.hidden = Boolean(!driver || state.verification);
  if (detail.hidden) return;
  byId("driver-state").textContent = `D${driver.driver_id} · ${driverStyles[driver.state][1]} · (${driver.x}, ${driver.y})`;
  const names = { FOOD_PICKUP: "Restaurant", GROCERY_PICKUP: "Store", DELIVER: "Customer" };
  const target = driver.target_pos ?? driver.route[0]?.pos;
  const route = driver.route.map(({ action, pos }) => `${names[action]} (${pos.join(", ")})`).join(" → ");
  byId("driver-route").textContent = target
    ? `Current destination (${target.join(", ")})${route ? ` · Route: ${route}` : ""}`
    : "No current destination.";
}

function drawVerificationEvidence(report, project) {
  for (const [driver, trail] of Object.entries(report.trails)) {
    if (trail.length < 2) continue;
    ctx.beginPath();
    ctx.moveTo(...project(trail[0]));
    for (const cell of trail.slice(1)) ctx.lineTo(...project(cell));
    const delivery = report.separated_activity?.find(({ driver_id }) => String(driver_id) === driver);
    ctx.strokeStyle = delivery ? separatedColors[delivery.kind] : "#0f766e";
    ctx.lineWidth = 2.5;
    ctx.stroke();
  }
}

function drawMap() {
  const { width, height } = canvas.getBoundingClientRect();
  if (width < 60 || height < 60) return;
  const ratio = window.devicePixelRatio || 1;
  const padding = 27;
  const view = state.verification?.view ?? { x: 0, y: 0, width: state.width, height: state.height };
  const cell = Math.min((width - 2 * padding) / view.width, (height - 2 * padding) / view.height);
  const w = view.width * cell;
  const h = view.height * cell;
  const frame = { x: (width - w) / 2, y: (height - h) / 2, w, h, cell, view };
  const key = [width, height, ratio, view.x, view.y, view.width, view.height].join("/");
  if (gridKey !== key) {
    canvas.width = Math.round(width * ratio);
    canvas.height = Math.round(height * ratio);
    drawGrid(width, height, ratio, frame);
    gridKey = key;
  }
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.drawImage(grid, 0, 0);
  ctx.setTransform(ratio, 0, 0, ratio, 0, 0);

  const project = ([x, y]) => [
    frame.x + (x - view.x + 0.5) * cell,
    frame.y + h - (y - view.y + 0.5) * cell,
  ];
  const positions = positionsForMap();
  const selected = state.drivers.find((driver) => driver.driver_id === selectedDriverId);
  const size = Math.max(3, Math.min(5, cell * 0.42));
  hitTargets = [];
  ctx.save();
  ctx.beginPath();
  ctx.rect(frame.x, frame.y, w, h);
  ctx.clip();
  if (state.verification) drawVerificationEvidence(state.verification, project);
  if (selected && !state.verification?.actual_path_only && !state.verification?.separated_activity) {
    drawRoutes(selected, project(positions.get(selected)), project);
  }
  for (const row of state.merchants) {
    const restaurant = row.kind === "FOOD";
    marker(project(positions.get(row)), restaurant ? "square" : "triangle", size,
      restaurant ? "#b45309" : "#047857", row.state === "ACTIVE" ? "#0f172a" : "#ffffff");
  }
  for (const row of state.customers) {
    const position = project(positions.get(row));
    const order = state.verification?.matching_activity?.markers[row.customer_id];
    marker(position, "diamond", size, order?.queued ? "#b45309" : "#be185d");
    if (order) {
      const [x, y] = position;
      ctx.font = "600 11px Inter";
      ctx.textBaseline = "bottom";
      ctx.textAlign = "center";
      ctx.fillStyle = order.queued ? "#92400e" : "#831843";
      ctx.fillText(`O${order.id}`, x, y - 7);
    }
  }
  if (state.verification?.label_stores) {
    const stores = state.merchants.filter((row) => row.kind === "GROCERY");
    for (const [index, store] of stores.entries()) {
      const [x, y] = project(positions.get(store));
      ctx.font = "600 12px Inter";
      ctx.textBaseline = "top";
      ctx.textAlign = "center";
      ctx.fillStyle = "#334155";
      ctx.fillText(`S${index + 1}`, x, y + 7);
    }
  }
  ctx.restore();

  // Draw the selected courier on top of nearby markers.
  const drivers = selected ? [...state.drivers.filter((row) => row !== selected), selected] : state.drivers;
  for (const row of drivers) {
    const position = project(positions.get(row));
    const id = row.driver_id;
    hitTargets.push({ id, position });
    marker(position, "circle", size, driverStyles[row.state][0], row === selected ? "#0f172a" : "#ffffff");
    if (row === selected || state.verification) {
      const [x, y] = position;
      ctx.font = "600 11px Inter";
      ctx.textAlign = x > width - 45 ? "right" : "left";
      ctx.textBaseline = "bottom";
      const labelX = x + (ctx.textAlign === "right" ? -6 : 6);
      ctx.lineWidth = 2.5;
      ctx.strokeStyle = "#ffffff";
      ctx.strokeText(`D${id}`, labelX, y - 3);
      ctx.fillStyle = "#0f172a";
      ctx.fillText(`D${id}`, labelX, y - 3);
    }
  }
  updateDriverDetail(selected);
}

canvas.addEventListener("click", (event) => {
  const rect = canvas.getBoundingClientRect();
  let nearest;
  let distance = 11;
  const x = event.clientX - rect.left;
  const y = event.clientY - rect.top;
  for (const { id, position } of hitTargets) {
    const candidate = Math.hypot(x - position[0], y - position[1]);
    if (candidate <= distance) {
      distance = candidate;
      nearest = id;
    }
  }
  selectedDriverId = nearest;
  queueDraw();
});
canvas.addEventListener("keydown", (event) => {
  if (!state?.drivers.length) return;
  const { key } = event;
  if (key === "Escape") {
    selectedDriverId = undefined;
  } else if (key === "ArrowRight" || key === "ArrowDown" || key === "ArrowLeft" || key === "ArrowUp") {
    const index = state.drivers.findIndex((driver) => driver.driver_id === selectedDriverId);
    const offset = key === "ArrowRight" || key === "ArrowDown" ? 1 : -1;
    const next = index < 0 ? 0 : Math.max(0, Math.min(state.drivers.length - 1, index + offset));
    selectedDriverId = state.drivers[next].driver_id;
  } else {
    return;
  }
  event.preventDefault();
  queueDraw();
});
new ResizeObserver(queueDraw).observe(canvas);
document.fonts.load("10px Inter").then(() => {
  gridKey = "";
  queueDraw();
});

try {
  const [next, options] = await Promise.all([request("/api/state"), request("/api/scenarios")]);
  scenarios = options;
  showState(next, true);
  hasPlayed = state.elapsed_ticks > 0;
  syncConfig();
  updateControls();
} catch (error) {
  showError(error.message);
  updateControls();
}
