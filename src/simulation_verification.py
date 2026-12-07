"""Deterministic verification cases executed by the simulation engine."""

from dataclasses import dataclass, replace

if __package__:
    from .simulation_engine import IntegratedDeliveryModel, SimulationConfig, build_experiment_scenario
    from .simulation_experiments import FIXED_PARAMETERS
    from .simulation_parameters import GROCERY_DELAY_TICKS, HORIZON, TIMEOUT
else:
    from simulation_engine import IntegratedDeliveryModel, SimulationConfig, build_experiment_scenario
    from simulation_experiments import FIXED_PARAMETERS
    from simulation_parameters import GROCERY_DELAY_TICKS, HORIZON, TIMEOUT


@dataclass(frozen=True)
class Case:
    title: str
    expected: str
    variants: tuple[tuple[str, str], ...] = (("default", "Default"),)


CASES = {
    "integrated": Case("Integrated Delivery", "One driver collects both components before delivery, and the agents complete the documented state transitions."),
    "separated": Case("Separated Delivery", "Two available drivers claim the food and grocery orders immediately and carry them in parallel."),
    "store_selection": Case("Store Selection", "The driver visits the store selected by the chosen policy.",
                            (("near_restaurant", "Near Restaurant"), ("near_customer", "Near Customer"),
                             ("unrestricted:7", "No Restriction (seed 7)"), ("unrestricted:13", "No Restriction (seed 13)"),
                             ("unrestricted:17", "No Restriction (seed 17)"))),
    "pickup_order": Case("Pickup Order", "The driver begins pickup according to the chosen sequence.",
                         (("food_first", "Food First"), ("grocery_first", "Grocery First"),
                          ("nearest_first:food", "Nearest First (restaurant closer)"),
                          ("nearest_first:grocery", "Nearest First (store closer)"),
                          ("nearest_first:tie", "Nearest First (equal distance)"))),
    "matching": Case("Order Matching", "Claim the eligible order whose first pickup is closest to the driver."),
    "movement": Case("Driver Movement", "Each tick leaves the driver in place or moves the driver by one orthogonal cell."),
    "handover": Case("Preparation & Handover", "Components become ready as scheduled. Handover waits for readiness, an assigned driver at the correct pickup, and the component's turn."),
    "cancellation": Case("Order Cancellation", f"An unassigned order is cancelled at {TIMEOUT} ticks, and its customer and merchants follow the documented cancellation transitions."),
    "termination": Case("Simulation Termination", "Stop only after arrivals close and all active or pending orders are resolved.",
                         (("active", "Active order after closing"), ("pending", "Grocery release after closing"))),
}

STORES = ((21, 22), (28, 27), (34, 34))
SELECTION_CASES = {"near_restaurant", "near_customer", "unrestricted"}
PICKUP_CASES = {"food_first", "grocery_first", "nearest_first"}
HANDOVER_PREPARATION = {"FOOD": 6, "GROCERY": 1}


def catalog():
    return [
        {"id": key, "title": case.title, "variants": case.variants}
        for key, case in CASES.items()
    ]


def distance(first, second):
    return abs(first[0] - second[0]) + abs(first[1] - second[1])


def build_model(case, variant, demand_csv):
    """Control exogenous inputs only. The engine performs every domain transition."""
    drivers = ((22, 22),)
    restaurants = ((24, 22),)
    stores = ((26, 23),)
    requests = [{"created_tick": 0, "customer_pos": (28, 25), "food_preparation": 5, "grocery_preparation": 5}]
    settings = {"delivery_mode": "integrated", "pickup_order": "food_first"}
    seed = 42
    if case == "separated":
        settings.update(delivery_mode="separated", grocery_order_timing=FIXED_PARAMETERS["grocery_order_timing"])
        restaurants, stores = ((20, 24),), ((32, 22),)
        drivers = ((17, 23), (35, 21))
        requests[0].update(customer_pos=(26, 30))
    elif case in SELECTION_CASES:
        drivers = ((22, 19),)
        restaurants, stores = ((22, 22),), STORES
        requests[0].update(customer_pos=(28, 28))
        settings["store_selection"] = {
            "near_restaurant": "nearest_restaurant", "near_customer": "nearest_customer",
            "unrestricted": "uniform",
        }[case]
        if case == "unrestricted":
            seed = int(variant)
    elif case in PICKUP_CASES:
        restaurants, stores = ((22, 24),), ((28, 24),)
        settings["pickup_order"] = case
        closer = {"food_first": "grocery", "grocery_first": "food"}.get(case, variant)
        drivers = ({"food": (23, 24), "grocery": (27, 24), "tie": (25, 24)}[closer],)
    elif case == "matching":
        settings["order_priority"] = FIXED_PARAMETERS["order_priority"]
        drivers, stores = ((24, 24),), ((24, 24),)
        restaurants = ((24, 24), (34, 24), (28, 28), (29, 24))
        requests = [
            {
                "created_tick": at, "customer_pos": customer,
                "food_preparation": 0, "grocery_preparation": 0,
                "restaurant_uniform": (index + 0.5) / 4,
                "food_item_value": value,
            }
            for index, (at, customer, value) in enumerate((
                (0, (28, 24), 50_000),
                (5, (34, 27), 50_000),
                (6, (31, 29), 90_000),
                (7, (32, 24), 50_000),
            ))
        ]
    elif case == "cancellation":
        restaurants = ((24, 22), (25, 23))
        stores = ((26, 23), (27, 24))
        requests[0].update(food_preparation=20, restaurant_uniform=0.25, store_uniform=0.25)
        requests.append({
            "created_tick": 1, "customer_pos": (28, 25), "food_preparation": 20,
            "grocery_preparation": 20, "restaurant_uniform": 0.75, "store_uniform": 0.75,
        })
    elif case == "handover":
        drivers = ((24, 22),)
        requests[0].update(food_preparation=HANDOVER_PREPARATION["FOOD"],
                           grocery_preparation=HANDOVER_PREPARATION["GROCERY"])
    elif case == "termination":
        if variant == "pending":
            settings.update(delivery_mode="separated", grocery_order_timing="delayed")
            drivers = restaurants = stores = ((24, 24),)
            requests[0].update(created_tick=HORIZON - 6, customer_pos=(24, 24),
                               food_preparation=0, grocery_preparation=0)
        else:
            requests[0].update(created_tick=HORIZON - 1, food_preparation=8)

    config = SimulationConfig(
        p_integration=float(settings["delivery_mode"] == "integrated"), seed=seed,
        demand_csv=demand_csv, daily_customers=len(requests), num_drivers=len(drivers),
        num_restaurants=len(restaurants), num_stores=len(stores), **settings,
    )
    fixture = build_experiment_scenario(seed, demand_csv, len(requests), len(drivers), len(restaurants), len(stores))
    orders = tuple(replace(base, **overrides) for base, overrides in zip(fixture.orders, requests))
    schedule = [0] * HORIZON
    for order in orders:
        schedule[order.created_tick] += 1
    fixture = replace(fixture, driver_positions=drivers, restaurant_positions=restaurants,
                      store_positions=stores, orders=orders, demand_schedule=tuple(schedule))
    return IntegratedDeliveryModel(config, scenario=fixture)


class VerificationRun:
    def __init__(self, demand_csv):
        self.demand_csv = demand_csv
        self.revision = -1
        self.reset("integrated", None)

    def reset(self, key, variant):
        if not isinstance(key, str) or key not in CASES:
            raise ValueError("Select an available verification case.")
        case = CASES[key]
        variant = case.variants[0][0] if variant is None else variant
        if not isinstance(variant, str) or variant not in dict(case.variants):
            raise ValueError("Select an available case variant.")
        rule, _, detail = variant.partition(":") if key in {"store_selection", "pickup_order"} else (key, "", variant)
        self.model = build_model(rule, detail, self.demand_csv)
        self.key, self.variant = key, variant
        self.rule, self.detail = rule, detail
        self.events = []
        self.outcome = "Pending"
        self.observed = "Step or play the case to observe the engine."
        self.result_tick = None
        self.trails = {d.unique_id: [d.pos] for d in self.model.drivers}
        self.states = {}
        self.record_states(-1, {})
        self.first_delivery = None
        self.handover_drivers = {}
        self.separated_departures = {}
        self.matching_queued = set()
        self.motion = [0, 0]
        self.checked_cutoff = False
        self.checkpoint = HORIZON - 8 if key == "termination" else None
        self.revision += 1

    def emit(self, tick, text):
        self.events.append({"tick": tick, "text": text})

    def record_states(self, tick, recent_customers):
        model = self.model
        customers = {**recent_customers, **model.customers}
        groups = [
            ("Driver", model.drivers), ("Customer", customers.values()),
            ("Restaurant", model.restaurants), ("Store", model.stores),
        ]
        for label, agents in groups:
            for agent in agents:
                history = self.states.setdefault((label, agent.unique_id), [])
                if not history or history[-1] != agent.state:
                    history.append(agent.state)
                    if tick >= 0:
                        self.emit(tick, f"{label} {agent.unique_id} → {agent.state}.")

    def verdict(self, ok, tick, observed):
        self.outcome = "Pass" if ok else "Fail"
        self.observed = observed
        self.result_tick = tick

    def advance(self, ticks, *, jump=False):
        if type(ticks) is not int or not 1 <= ticks <= 8:
            raise ValueError("The tick count must be an integer between 1 and 8.")
        if jump:
            if self.checkpoint is None or self.model.tick_counter >= self.checkpoint:
                raise ValueError("There is no upcoming checkpoint.")
            ticks = self.checkpoint - self.model.tick_counter
        for _ in range(ticks):
            if self.outcome != "Pending":
                break
            self.step()
        self.revision += 1

    def step(self):
        model = self.model
        tick = model.tick_counter
        before = {d.unique_id: (d.pos, d.state, d.current_order_id) for d in model.drivers}
        customers = model.customers.copy()
        assigned = {o.order_id: o.assigned_driver_id for o in model.orders.values() if o.status == "ASSIGNED"}
        try:
            model.step()
        except (AssertionError, RuntimeError) as error:
            self.verdict(False, tick, f"Engine error: {error}")
            return
        if model.tick_counter == tick:
            self.verdict(False, tick, "The engine stopped before the expected result was observed.")
            return
        self.record_orders(tick, before)
        self.record_states(tick, customers)
        for order in model.orders.values():
            for part in order.components:
                if part.handed_over_tick == tick:
                    self.handover_drivers[order.order_id, part.kind] = assigned.get(order.order_id)
        for driver in model.drivers:
            position, previous_state, order_id = before[driver.unique_id]
            if position != driver.pos:
                self.trails[driver.unique_id].append(driver.pos)
                if self.key == "movement":
                    self.emit(tick, f"Driver {driver.unique_id}: {position} → {driver.pos}.")
            if self.first_delivery is None and previous_state != "DELIVER" and driver.state == "DELIVER":
                self.first_delivery = (tick, driver.unique_id, driver.current_order_id or order_id)
        self.check(tick, before, assigned)
        limit = HORIZON + 80 if self.key == "termination" else 120
        if self.outcome == "Pending" and (model.finished or tick >= limit):
            self.verdict(False, tick, f"Expected evidence was not observed. Last observation: {self.observed}")

    def record_orders(self, tick, before):
        milestones = []
        for order in self.model.orders.values():
            created = f"Order {order.order_id} created ({order.order_type})."
            if self.key == "matching" and order.created_tick == tick and order.status == "AVAILABLE":
                driver = self.model.drivers[0]
                position, prior_state, prior_order = before[driver.unique_id]
                if prior_state == "DELIVER" and position != driver.pos:
                    created = f"Order {order.order_id} joined the queue while D{driver.unique_id} was delivering order {prior_order}."
                    if prior_order == 1:
                        self.matching_queued.add(order.order_id)
            fields = (
                (0, order.created_tick, created),
                (1, order.completed_tick, f"Order {order.order_id} completed."),
                (1, order.cancelled_tick, f"Order {order.order_id} cancelled."),
                (3, order.assigned_tick, f"Order {order.order_id} assigned to D{order.assigned_driver_id}."),
                (3, order.food_arrival_tick, f"D{order.assigned_driver_id} arrived for food."),
                (3, order.grocery_arrival_tick, f"D{order.assigned_driver_id} arrived for grocery."),
                (3, order.delivered_tick, f"Order {order.order_id} delivered."),
            )
            milestones.extend((phase, message) for phase, at, message in fields if at == tick)
            # Merchant preparation and handover can occur in the same tick.
            for component in order.components:
                for at, verb in ((component.ready_tick, "ready"), (component.handed_over_tick, "handed over"),
                                 (component.cancelled_tick, "cancelled")):
                    if at == tick:
                        milestones.append((2, f"Order {order.order_id}: {component.kind.lower()} {verb} (merchant {component.merchant_id})."))
        for _, message in sorted(milestones, key=lambda event: event[0]):
            self.emit(tick, message)

    def check(self, tick, before, assigned):
        orders = self.model.orders
        order = orders.get(1)
        if self.key == "termination":
            self.check_termination(tick)
        elif order is None:
            return
        elif self.key != "separated" and (order.food is None or order.grocery is None):
            self.verdict(False, tick, f"Order 1 has {len(order.components)} components; the case requires food and grocery.")
        elif self.key == "integrated":
            self.check_integrated(tick, order)
        elif self.key == "separated":
            self.check_separation(tick, before)
        elif self.key == "store_selection":
            self.check_store(tick, order)
        elif self.rule in {"food_first", "grocery_first"}:
            self.check_sequence(tick, order)
        elif self.rule == "nearest_first" and order.assigned_tick is not None:
            self.check_nearest(tick, order, before)
        elif self.key == "matching":
            self.check_matching(tick, before)
        elif self.key == "movement":
            for driver in self.model.drivers:
                prior = before[driver.unique_id][0]
                change = distance(prior, driver.pos)
                if change > 1:
                    self.verdict(False, tick, f"D{driver.unique_id} moved from {prior} to {driver.pos}.")
                    return
                self.motion[int(change > 0)] += 1
            self.observed = f"{self.motion[1]} orthogonal moves; {self.motion[0]} stationary activations."
            if order.completed_tick is not None:
                self.verdict(all(self.motion), tick, self.observed)
        elif self.key == "handover":
            self.check_handover(tick, order, before, assigned)
        elif self.key == "cancellation" and len(orders) >= 2:
            target = orders[2]
            due = target.created_tick + TIMEOUT
            self.observed = f"Order 2 age {tick - target.created_tick} ticks, {target.status.lower()}, assigned driver {target.assigned_driver_id}."
            if tick >= due or target.status != "AVAILABLE":
                if target.status != "CANCELLED" or target.cancelled_tick != due or target.assigned_driver_id is not None:
                    self.verdict(False, tick, self.observed)
                    return
            self.check_transitions(tick, target, self.observed, cancelled=True)

    def check_integrated(self, tick, order):
        if len(self.model.orders) != 1 or order.order_type != "INTEGRATED":
            self.verdict(False, tick, "The request did not create exactly one integrated order.")
            return
        evidence = ""
        if self.first_delivery or order.delivered_tick is not None:
            departure, driver, order_id = self.first_delivery or (tick, None, None)
            stops = [part.handed_over_tick for part in order.components]
            evidence = f"D{driver}; component handovers {stops}; departure at tick {departure}."
            if not (all(at is not None and at <= departure for at in stops)
                    and all(self.handover_drivers.get((order.order_id, part.kind)) == driver for part in order.components)
                    and order_id == order.order_id and driver == order.assigned_driver_id):
                self.verdict(False, tick, evidence)
                return
        self.check_transitions(tick, order, evidence)

    def check_separation(self, tick, before):
        orders = list(self.model.orders.values())
        if (len(orders) != 2 or {order.order_type for order in orders} != {"FOOD_ONLY", "GROCERY_ONLY"}
                or any(len(order.components) != 1 for order in orders) or orders[0].request_id != orders[1].request_id):
            self.verdict(False, tick, f"Observed order types: {[str(order.order_type) for order in orders]}.")
            return

        available = orders[0].available_tick
        if (any(o.available_tick != available or o.assigned_tick != available or o.assigned_driver_id is None for o in orders)
                or orders[0].assigned_driver_id == orders[1].assigned_driver_id):
            self.verdict(False, tick, "Both orders must be claimed by different drivers when they become available.")
            return
        for order in orders:
            driver = self.model.drivers_by_id[order.assigned_driver_id]
            position, prior_state, prior_order = before[driver.unique_id]
            moved = position != driver.pos and prior_order == order.order_id
            if tick == available + 1 and not (moved and prior_state in {"FOOD_TRAVEL", "GROCERY_TRAVEL"}):
                self.verdict(False, tick, f"D{driver.unique_id} did not start travelling on the first tick after assignment.")
                return
            if tick == available + 1:
                self.emit(tick, f"D{driver.unique_id} moved toward the first pickup for order {order.order_id}.")
            if moved and prior_state == "DELIVER" and order.order_id not in self.separated_departures:
                self.separated_departures[order.order_id] = tick
                self.emit(tick, f"D{driver.unique_id} started transporting order {order.order_id} to the customer.")
        if len(set(self.separated_departures.values())) > 1 or (
            any(order.delivered_tick is not None for order in orders) and len(self.separated_departures) < 2
        ):
            self.verdict(False, tick, "The delivery trips did not start in parallel.")
            return

        details = "; ".join(f"order {o.order_id} {o.status.lower()} (D{o.assigned_driver_id}, completion tick {o.completed_tick})" for o in orders)
        self.observed = f"Request {orders[0].request_id}: {details}."
        if all(o.completed_tick is not None for o in orders):
            self.verdict(all(o.status == "COMPLETED" for o in orders), tick, self.observed)

    def separated_activity(self):
        activity = []
        for order in self.model.orders.values():
            if order.assigned_driver_id is None:
                continue
            driver = self.model.drivers_by_id[order.assigned_driver_id]
            activity.append({
                "id": order.order_id, "kind": "food" if order.order_type == "FOOD_ONLY" else "grocery",
                "driver_id": driver.unique_id, "state": driver.state, "status": order.status,
                "assigned_tick": order.assigned_tick,
                "departure_tick": self.separated_departures.get(order.order_id),
            })
        return activity

    def check_store(self, tick, order):
        actual = order.grocery.merchant_id
        stores = self.model.stores
        if tick == order.created_tick:
            if self.rule == "unrestricted":
                draw = self.model.experiment_scenario.orders[0].store_uniform
                expected = stores[int(draw * len(stores))]
            else:
                restaurant = self.model.merchants_by_id[order.food.merchant_id]
                reference = order.customer_pos if self.rule == "near_customer" else restaurant.pos
                expected = min(stores, key=lambda store: distance(store.pos, reference))
            label = next((f"S{index}" for index, store in enumerate(stores, 1) if store.unique_id == actual), "no candidate")
            if actual != expected.unique_id:
                self.verdict(False, tick, f"Selected {label}; expected store S{stores.index(expected) + 1}.")
                return
            self.observed = "The driver has not reached the store yet."
        if order.grocery_arrival_tick == tick:
            driver = self.model.drivers_by_id[order.assigned_driver_id]
            store = self.model.merchants_by_id[actual]
            label = f"S{stores.index(store) + 1}"
            if driver.pos != store.pos:
                self.verdict(False, tick, f"D{driver.unique_id} reported arrival away from {label}.")
                return
            self.observed = f"D{driver.unique_id} reached {label} at tick {tick}."
        self.finish_factor_trip(tick, order, order.grocery_arrival_tick is not None)

    def check_sequence(self, tick, order):
        times = (order.food.handed_over_tick, order.grocery.handed_over_tick)
        first, second = (0, 1) if self.rule == "food_first" else (1, 0)
        if times[second] is not None:
            kinds = ("Food", "Grocery")
            self.observed = f"{kinds[first]} handover at tick {times[first]}; {kinds[second].lower()} at tick {times[second]}."
            if times[first] is None or times[first] >= times[second]:
                self.verdict(False, tick, self.observed)
                return
        self.finish_factor_trip(tick, order, times[second] is not None)

    def check_nearest(self, tick, order, before):
        expect_food = self.detail == "food"
        if order.assigned_tick == tick:
            position = before[order.assigned_driver_id][0]
            food, grocery = (distance(position, self.model.merchants_by_id[c.merchant_id].pos) for c in (order.food, order.grocery))
            first = self.model.drivers_by_id[order.assigned_driver_id].state
            if first != ("FOOD_TRAVEL" if expect_food else "GROCERY_TRAVEL"):
                self.verdict(False, tick, f"D{order.assigned_driver_id}: restaurant {food} cells, store {grocery} cells. First state: {first}.")
                return
        food_arrival, store_arrival = order.food_arrival_tick, order.grocery_arrival_tick
        first_arrival = min((at for at in (food_arrival, store_arrival) if at is not None), default=None)
        if first_arrival == tick:
            valid = ((food_arrival is not None and store_arrival is None) if expect_food
                     else (store_arrival is not None and food_arrival is None))
            self.observed = f"First arrival: {'restaurant' if food_arrival is not None else 'store'} at tick {tick}."
            if not valid:
                self.verdict(False, tick, self.observed)
                return
        self.finish_factor_trip(tick, order, first_arrival is not None)

    def finish_factor_trip(self, tick, order, checked_stop):
        if order.delivered_tick is None:
            return
        driver = self.model.drivers_by_id[order.assigned_driver_id]
        valid = (checked_stop and driver.pos == order.customer_pos
                 and all(part.handed_over_tick is not None for part in order.components))
        detail = f"Delivered to the customer at {order.customer_pos} on tick {order.delivered_tick}." if valid else (
            f"Delivery recorded at tick {order.delivered_tick}; D{driver.unique_id} at {driver.pos}, customer at {order.customer_pos}."
        )
        self.verdict(valid, tick, f"{self.observed} {detail}")

    def check_matching(self, tick, before):
        candidates = [o for o in self.model.orders.values() if o.order_id > 1]
        chosen = next((o for o in candidates if o.assigned_tick is not None), None)
        if chosen is None:
            return
        driver = self.model.drivers_by_id[chosen.assigned_driver_id]
        position, prior_state, _ = before[driver.unique_id]
        if chosen.assigned_tick == tick:
            distances = ", ".join(
                f"order {order.order_id}: {distance(position, self.model.merchants_by_id[order.food.merchant_id].pos)}"
                for order in candidates
            )
            self.observed = f"D{driver.unique_id} claimed order {chosen.order_id}. First pickup distances in cells: {distances}."
            incumbent = self.model.orders[1]
            if not (chosen.order_id == 4 and len(candidates) == 3 and prior_state == "IDLE"
                    and incumbent.delivered_tick is not None and incumbent.delivered_tick < tick
                    and self.matching_queued == {2, 3, 4}):
                self.verdict(False, tick, self.observed)
                return
        if chosen.food_arrival_tick == tick:
            pickup = self.model.merchants_by_id[chosen.food.merchant_id].pos
            self.verdict(driver.pos == pickup and position != pickup, tick,
                         f"{self.observed} D{driver.unique_id} reached the pickup at {pickup}.")

    def matching_activity(self):
        driver = self.model.drivers[0]
        orders = self.model.orders.values()
        return {
            "driver_id": driver.unique_id,
            "state": driver.state,
            "active_order": driver.current_order_id,
            "queue": [
                {"id": order.order_id, "created_tick": order.created_tick}
                for order in orders if order.status == "AVAILABLE"
            ],
            "markers": {
                order.customer_id: {"id": order.order_id, "queued": order.status == "AVAILABLE"}
                for order in orders if order.status in {"AVAILABLE", "ASSIGNED", "DELIVERED"}
            },
        }

    def check_handover(self, tick, order, before, assigned):
        for part in order.components:
            due = part.created_tick + HANDOVER_PREPARATION[part.kind]
            if tick < due:
                ready_on_time = part.ready_tick is None and part.status == "PREPARING"
            else:
                ready_on_time = part.ready_tick == due and part.status in {"READY", "HANDED_OVER"}
            if not ready_on_time:
                self.verdict(False, tick,
                             f"{part.kind} expected ready at tick {due}; observed tick {part.ready_tick}, state {part.status}.")
                return
            if part.handed_over_tick != tick:
                continue
            driver = assigned.get(order.order_id)
            position, state, current = before.get(driver, (None, None, None))
            merchant = self.model.merchants_by_id[part.merchant_id]
            correct = (
                part.status == "HANDED_OVER" and part.ready_tick is not None
                and part.ready_tick <= tick and current == order.order_id
                and position == merchant.pos and state == merchant.pickup_state
                and (part.kind == "FOOD" or order.food.handed_over_tick is not None
                     and order.food.handed_over_tick < tick)
            )
            if not correct:
                self.verdict(False, tick, f"{part.kind} handed over with driver D{driver}, state {state}, position {position}, ready tick {part.ready_tick}.")
                return
        food, grocery = order.food, order.grocery
        self.observed = f"Food ready {food.ready_tick}, handover {food.handed_over_tick}; grocery ready {grocery.ready_tick}, handover {grocery.handed_over_tick}."
        if grocery.handed_over_tick is not None:
            self.verdict(
                order.food_arrival_tick is not None and order.grocery_arrival_tick is not None
                and order.food_arrival_tick < food.ready_tick
                and grocery.ready_tick < order.grocery_arrival_tick < grocery.handed_over_tick,
                tick, self.observed,
            )

    def check_transitions(self, tick, order, evidence, *, cancelled=False):
        model = self.model
        if order.food is None or order.grocery is None:
            self.verdict(False, tick, f"Order {order.order_id} has an unexpected component count.")
            return
        restaurant = model.merchants_by_id[order.food.merchant_id]
        store = model.merchants_by_id[order.grocery.merchant_id]
        expected = {
            ("Customer", order.customer_id): ("WAITING", "EXIT") if cancelled else ("WAITING", "IN_SERVICE", "EXIT"),
            ("Restaurant", restaurant.unique_id): ("IDLE", "ACTIVE", "IDLE"),
            ("Store", store.unique_id): ("IDLE", "ACTIVE", "IDLE"),
        }
        if not cancelled:
            expected["Driver", model.drivers[0].unique_id] = (
                "IDLE", "FOOD_TRAVEL", "FOOD_PICKUP", "GROCERY_TRAVEL", "GROCERY_PICKUP", "DELIVER", "IDLE",
            )
        records = [(label, self.states.get((label, key), []), sequence) for (label, key), sequence in expected.items()]
        observed = "; ".join(f"{label}: {' → '.join(history)}" for label, history, _ in records)
        if any(tuple(history) != sequence[:len(history)] for _, history, sequence in records):
            self.verdict(False, tick, observed)
            return
        if order.status in {"COMPLETED", "CANCELLED"}:
            timestamps = (order.created_tick, order.assigned_tick, order.delivered_tick, order.completed_tick)
            legal_order = (order.status == "CANCELLED" and order.assigned_tick is None
                           if cancelled else order.status == "COMPLETED" and all(at is not None for at in timestamps)
                           and timestamps[0] <= timestamps[1] < timestamps[2] < timestamps[3])
            legal_parts = all(
                part.status == "CANCELLED" and part.ready_tick is None if cancelled else
                part.status == "HANDED_OVER" and part.ready_tick is not None
                and part.ready_tick <= part.handed_over_tick
                for part in order.components
            )
            self.verdict(legal_order and legal_parts and all(tuple(history) == sequence for _, history, sequence in records),
                         tick, f"{evidence} {observed}; order {order.status}; components {', '.join(str(p.status) for p in order.components)}.".strip())
        else:
            self.observed = f"{evidence} {observed}".strip()

    def check_termination(self, tick):
        model = self.model
        active, pending = len(model.active_orders), len(model._pending_grocery_orders)
        self.observed = f"After tick {tick}: active orders {active}, pending releases {pending}, finished {model.finished}."
        if tick == HORIZON - 1:
            self.emit(tick, f"Arrivals closed. {self.observed}")
            blocked = (pending > 0 and active == 0) if self.variant == "pending" else (active > 0 and pending == 0)
            if model.finished or not blocked:
                self.verdict(False, tick, self.observed)
            else:
                self.checked_cutoff = True
        if self.outcome == "Pending" and model.finished:
            expected_orders = 2 if self.variant == "pending" else 1
            released_on_time = (self.variant != "pending" or
                                any(o.order_type == "GROCERY_ONLY" and o.created_tick == HORIZON - 6 + GROCERY_DELAY_TICKS
                                    for o in model.orders.values()))
            self.verdict(self.checked_cutoff and not active and not pending and released_on_time
                         and model._created_request_count == 1 and len(model.orders) == expected_orders
                         and all(o.status == "COMPLETED" for o in model.orders.values()), tick, self.observed)
        elif self.outcome == "Pending" and tick >= HORIZON - 1 and not active and not pending:
            self.verdict(False, tick, "The engine kept running after arrivals closed and all orders were resolved.")

    def report(self):
        model = self.model
        fixture = model.experiment_scenario
        points = (*fixture.driver_positions, *fixture.restaurant_positions, *fixture.store_positions,
                  *(order.customer_pos for order in fixture.orders))
        left, right = min(x for x, _ in points), max(x for x, _ in points)
        bottom, top = min(y for _, y in points), max(y for _, y in points)
        size = max(14, right - left + 7, top - bottom + 7)
        return {
            "case": self.key, "variant": self.variant, "seed": model.config.seed,
            "expected": CASES[self.key].expected, "observed": self.observed,
            "outcome": self.outcome, "result_tick": self.result_tick, "checkpoint": self.checkpoint,
            "events": self.events.copy(), "trails": {key: trail.copy() for key, trail in self.trails.items()},
            "actual_path_only": self.key in {"store_selection", "pickup_order"},
            "label_stores": self.key == "store_selection",
            "matching_activity": self.matching_activity() if self.key == "matching" else None,
            "separated_activity": self.separated_activity() if self.key == "separated" else None,
            "view": {
                "x": max(0, min(model.grid.width - size, (left + right - size) // 2)),
                "y": max(0, min(model.grid.height - size, (bottom + top - size) // 2)),
                "width": size, "height": size,
            },
        }
