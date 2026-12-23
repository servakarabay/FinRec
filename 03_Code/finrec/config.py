"""Central configuration. Every threshold used by the engine is defined here."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
EXTERNAL = ROOT / "data" / "external"      # evidence added after the original uploads
PREVIOUS = ROOT / "data" / "previous_results"
ARTIFACTS = ROOT / "artifacts"
OUTPUTS = ROOT / "outputs"

SCORING_VERSION = "v2.0"         # scoring rule; unchanged since engine v2
ENGINE_VERSION = "v4.0"
TRAIN_YEARS = (2020, 2021, 2022, 2023)
VALIDATION_YEAR = 2024
TEST_YEAR = 2025
IAS29_START = 2023          # first fiscal year of IAS/TMS 29 restated statements

STRATEGIES = {"S2": "Reduce Debt", "S3": "Improve Profitability",
              "S4": "Improve Asset Efficiency"}
# strategy -> (indicator column, sign). sign=+1: a higher ratio is more adverse.
INDICATOR = {"S2": ("debt_to_equity", 1), "S3": ("net_profit_margin", -1),
             "S4": ("roa", -1)}
DIMENSION = {"S2": "leverage", "S3": "profitability", "S4": "asset_return"}

# --- vulnerability bands (0-100 adverse percentile against the reference) -----
MODERATE_CUT = 50.0         # worse than the median reference peer
HIGH_CUT = 80.0             # worst quintile of the reference peers
LOSS_FLOOR = 80.0           # a net loss is never scored below the High band
COMPOSITE_HIGH_CUT = 70.0
# 50% capital structure, 50% earnings (NPM and ROA share net income as numerator)
COMPOSITE_WEIGHTS = {"S2": 0.50, "S3": 0.25, "S4": 0.25}

# --- priority adjustments (points on the 0-100 scale) -------------------------
TREND_POINTS, TREND_TRIGGER = 5.0, 15.0
DRIVER_POINTS, DRIVER_HIGH, DRIVER_LOW = 5.0, 66.7, 33.3
COMPOUND_POINTS = 5.0
NEAR_TIE_POINTS = 2.0

# --- data validity ------------------------------------------------------------
NOTE_REVENUE_MAX = 1.0      # thousand TL: 0 < revenue < 1,000 TL is a note number
MIN_REVENUE_TO_ASSETS = 1e-3
THIN_EQUITY_TO_ASSETS = 0.01
BALANCE_TOLERANCE = 0.02
MIN_REFERENCE_N = 30

# --- context, sub-strategy and simulation layers (none of these affect the ranking) ---
MIN_SECTOR_PEERS = 8        # smaller sector groups fall back to all non-financial companies
CURRENT_RATIO_CUTS = (1.0, 1.5)
INTEREST_COVER_MIN = 1.5    # operating profit / interest expense, or / finance expense when interest is unknown
BORROWING_SHARE_MIN = 0.30  # borrowings / total liabilities that make refinancing material
ITEM_SHARE_MIN = 0.20       # receivables or inventories / total assets that make them material
MAX_DAYS = 1095             # longer periods mean the balance does not come from this year's sales; not interpreted
MIN_BORROWINGS_TO_ASSETS = 0.01     # below this, interest / year-end borrowings is not a rate
RELEVANT_CUT, CONSIDER_CUT = 50.0, 25.0
# Trade receivables of these companies are client and settlement balances, so working-capital rules do not apply.
CLIENT_MONEY_SECTORS = ("Brokerage houses", "Investment trusts")
TAX_RATE = 0.25             # standard Turkish corporate rate; user-adjustable assumption

PEER_CLASSES = ("corporate", "bank", "finance", "insurance", "spv")
SEED = 42
