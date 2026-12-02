"""Central configuration of the two-stage stochastic multiobjective model for
designing public-private cooperation agreements in emergency medical services
(Barranquilla, Colombia case).

Extends the deterministic companion model (EMS_Decision_Model_Replication_Package)
with scenario-based demand and availability uncertainty, contract activation
decisions, an exact epsilon-constraint solution method, six comparators,
discrete-event validation and sensitivity analysis.

Every value is either (a) a documented case parameter kept from the companion
study (fleet sizes, response threshold, demand range) or (b) a declared
synthetic scenario assumption (costs, scenario probabilities, availability
factors) - see data/DATA_DICTIONARY.md.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
OUT_DIR = ROOT / "outputs"
FIG_DIR = OUT_DIR / "figures"
TAB_DIR = OUT_DIR / "tables"

SEED = 42

# ---------------------------------------------------------------- case data
PUBLIC_QUOTA = 12          # committable public units (companion study)
PRIVATE_QUOTA = 8          # contractable private units (companion study)
FLEET_TOTAL = 20
N_FLOOR = 8                # institutional floor on committed public fleet
BASE_CAP = 8               # max units stationable at one base site
THETA = 8.0                # coverage threshold (min)
THETA_MAX = 20.0           # eligibility ceiling for any assignment (min)

# ---------------------------------------------------------------- operations
TAU = 1.5                  # dispatch/administrative time (min)
V_KMH = 32.0               # average urban speed (km/h)
ETA_CIRCUIT = 1.3          # route circuit factor
S_HOURS = 0.75             # mean service time (h/incident)
PHI_RUSH = 1.75            # rush-hour concentration factor
BETA = 8.0                 # injury -> total prehospital demand expansion
TAU_OUT = 15.0             # response-time penalty for uncovered incidents (min)
K_BUSY = 0.70              # congestion factor on in-time capacity: share of
                           # nominal unit-hours usable for within-threshold
                           # service at the design-point offered load (declared;
                           # keeps mean dispatch wait near 1 min per Erlang-C)
PRIORITY_COV_MIN = 0.75    # contractual minimum service in priority zones
PRIORITY_ZONES = [4, 5]    # Z5, Z6 (0-indexed) - peripheral lower-income zones

# ---------------------------------------------------------------- costs (monthly, million COP per unit; declared synthetic)
C_PUB = 19.5               # public committed unit operating cost
C_AV = 9.8                 # stationed private availability fee per unit-month
C_AV_ON = 2.8              # on-call private availability fee per unit-month
C_ACT = 4.2                # private activation fee per activated unit-month
T_MOB = 12.0               # mobilisation time of on-call units (min); on-call
                           # assignments cannot meet the 8-min threshold

# ---------------------------------------------------------------- demand anchors (companion study)
D_LOW = 412.0              # June, incidents with injuries per month
D_MEAN = 504.3             # scenario mean
D_PEAK = 577.0             # December, incidents with injuries per month

# ---------------------------------------------------------------- scenario set
# name, monthly injuries, private availability gamma, public availability alpha,
# travel factor kappa, probability
SCENARIOS = [
    ("S1_low",      D_LOW,  1.00, 1.00, 1.00, 2.0 / 12.0),
    ("S2_mean",     D_MEAN, 1.00, 1.00, 1.00, 6.0 / 12.0),
    ("S3_peak",     D_PEAK, 1.00, 1.00, 1.00, 2.0 / 12.0),
    ("S4_avail",    D_PEAK, 0.70, 0.88, 1.00, 1.0 / 12.0),
    ("S5_travel",   D_MEAN, 1.00, 1.00, 1.35, 1.0 / 12.0),
]
GAMMA_S4 = 0.70            # SLA stress: private per-unit availability in S4
ALPHA_S4 = 0.88            # public per-unit availability in S4
KAPPA_S5 = 1.35            # travel-time factor in S5 (rain disruption)

# ---------------------------------------------------------------- epsilon-constraint grid
EPS_COV_STEPS = 7          # grid resolution on expected coverage
EPS_TIME_STEPS = 5         # grid resolution on expected response time
EPS_GAP_LEVELS = [None, 0.15, 0.08]   # None = equity not constrained
MILP_TIME_LIMIT = 120      # seconds per solve

# ---------------------------------------------------------------- TOPSIS
WEIGHT_PROFILES = {
    "central":    {"coverage": 0.30, "time": 0.30, "cost": 0.15, "gap": 0.25},
    "efficiency": {"coverage": 0.35, "time": 0.30, "cost": 0.20, "gap": 0.15},
    "equity":     {"coverage": 0.25, "time": 0.30, "cost": 0.10, "gap": 0.35},
}
DIRICHLET_SAMPLES = 2000

# ---------------------------------------------------------------- DES simulation
SIM_REPS = 30              # replications per (comparator, scenario)
SIM_MONTH_DAYS = 30
SIM_OFFPEAK_FACTOR = 0.45  # off-peak arrival intensity relative to base rate
SIM_PEAK_WINDOWS = [(7, 9), (12, 14), (17, 19)]
SIM_SERVICE_CV = 0.4       # lognormal coefficient of variation
SIM_BURN_FRACTION = 0.1    # discard initial fraction of horizon
COMPARATORS_SIM = ["C1_status_quo", "C2_public_only", "C3_simple_rule",
                   "C5_expected_value", "C6_full_model"]

# ---------------------------------------------------------------- sensitivity
SENS_FEE_FACTORS = [0.7, 1.0, 1.3]      # availability fee multipliers
SENS_DEMAND_FACTORS = [0.8, 1.0, 1.2]   # demand multipliers
SENS_THETAS = [8.0, 9.0, 10.0]          # response thresholds (min)
SENS_GAMMAS = [0.5, 0.7, 0.9]           # S4 private availability levels
