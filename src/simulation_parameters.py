"""Central values for the food-grocery simulation and experiment design.

Edit this file before starting a run. The simulator CLI uses DEFAULT_DELIVERY_MODE.
The hourly demand shape is read from DEFAULT_DEMAND_CSV, not defined here.
"""

from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DEMAND_CSV = ROOT / "dataset" / "food_hourly_demand_profile.csv"

# Environment, population, and time (one tick is one minute).
GRID_WIDTH = 50
GRID_HEIGHT = 50
# Thesis Chapter 3 adapts the medium scenario and assumes equal merchant counts.
DAILY_CUSTOMERS = 300
NUM_DRIVERS = 30
NUM_RESTAURANTS = 50
NUM_STORES = 50
HORIZON = 1440
TICKS_PER_HOUR = 60
# Fixed threshold rounded from the 7.5-minute reference matching patience.
# https://doi.org/10.1016/j.trb.2024.103082
TIMEOUT = 8
GROCERY_DELAY_TICKS = 10
DEFAULT_SEED = 42
DEFAULT_DELIVERY_MODE = "integrated"

# Underlying normal means and standard deviations in minutes.
FOOD_PREPARATION = (17.0, 10.0)
GROCERY_PREPARATION = (12.61, 9.68)
PREPARATION_BOUNDS = (5, 120)
FOOD_ITEM_VALUE = 50_000
GROCERY_ITEM_VALUE = 50_000


def preparation_and_value_parameters() -> dict:
    """Return the revised order inputs as JSON-compatible metadata."""
    return {
        "food_preparation": {
            "distribution": "truncated_normal",
            "mu_minutes": FOOD_PREPARATION[0],
            "sigma_minutes": FOOD_PREPARATION[1],
            "lower_minutes": PREPARATION_BOUNDS[0],
            "upper_minutes": PREPARATION_BOUNDS[1],
            "source": "https://doi.org/10.3390/urbansci8010017",
        },
        "grocery_preparation": {
            "distribution": "truncated_normal",
            "mu_minutes": GROCERY_PREPARATION[0],
            "sigma_minutes": GROCERY_PREPARATION[1],
            "lower_minutes": PREPARATION_BOUNDS[0],
            "upper_minutes": PREPARATION_BOUNDS[1],
            "source": "https://doi.org/10.3390/su16104270",
        },
        "rounding": "ceil to whole-minute ticks",
        "food_item_value_rp": FOOD_ITEM_VALUE,
        "grocery_item_value_rp": GROCERY_ITEM_VALUE,
    }

# Distance, operating cost, emissions, and billing.
KM_PER_STEP = Decimal("0.5")
COST_PER_STEP = Decimal("200")
# Motorcycle emissions in grams of CO2 equivalent per actual kilometer.
EMISSION_FACTORS_G_PER_KM = {
    "co2e": Decimal("83.06"),
}
TOTAL_EMISSION_COLUMNS = tuple(f"total_emission_g_{pollutant}" for pollutant in EMISSION_FACTORS_G_PER_KM)
# Fuel-cost proxy uses the existing travel-cost assumption: Rp200 per 0.5 km.
# This is a modeling assumption, not measured fuel consumption or a fuel tariff.
FUEL_COST_PER_KM_RP: Decimal = COST_PER_STEP / KM_PER_STEP
# Generic delivery-tariff proxy using the upper end of Zone II in KP 667/2022.
DELIVERY_MINIMUM_FEE = Decimal("11200")
DELIVERY_FEE_PER_KM = Decimal("2800")
TAX_RATE = Decimal("0.10")
# Grab announced a maximum 8% Driver revenue share for the platform from
# 1 July 2026. The model applies that percentage uniformly to every order.
DRIVER_PLATFORM_SHARE = Decimal("0.08")
DRIVER_DELIVERY_FEE_SHARE = Decimal("1") - DRIVER_PLATFORM_SHARE

# Grab does not publish one universal GrabFood/GrabMart merchant commission;
# commercial terms can differ by merchant and delivery model. The simulation
# therefore uses one explicit baseline assumption for both Restaurants and
# Stores. This effective share preserves the prior merchant settlement level
# while expressing it as a single, generalizable proportion of gross merchant
# proceeds (item value plus modeled tax). It is not an official Grab tariff.
MERCHANT_COMMISSION_RATE = Decimal("0.1801")
MERCHANT_COMMISSION_MULTIPLIER = Decimal("1.11")
MERCHANT_COMMISSION_REDUCTION_RATE = Decimal("0.02")
MERCHANT_PLATFORM_SHARE = (
    MERCHANT_COMMISSION_RATE * MERCHANT_COMMISSION_MULTIPLIER
    * (1 - MERCHANT_COMMISSION_REDUCTION_RATE) / (1 + TAX_RATE)
)

# Experiment defaults.
DEFAULT_REPLICATIONS = 50
POLICY_ORDER_PRIORITY_LEVELS = ("nearest", "oldest")
POLICY_FIXED_STORE_SELECTION = "nearest_restaurant"
POLICY_FIXED_PICKUP_ORDER = "grocery_first"
POLICY_FIXED_MAX_EXTRA_SERVICE_TICKS = None
DEFAULT_VISUALIZER_INTERVAL_MS = 50
