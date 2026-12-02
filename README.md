# Two-Stage Stochastic Multiobjective Model for Public-Private EMS Cooperation — Replication Package

**Companion artifact for the manuscript:**

> Designing public-private cooperation agreements for emergency medical services
> under demand and availability uncertainty: a two-stage stochastic multiobjective
> model with contractual activation rules

**Author:** Hugo Gaspar Hernández Palma
**Affiliation:** Faculty of Engineering, Corporación Universitaria Iberoamericana, Bogotá, Colombia
**Contact:** hugo.hernandez@docente.ibero.edu.co

---

## 1. What this package is

A complete, runnable implementation of the two-stage stochastic programme that
extends the deterministic companion model (`EMS_Decision_Model_Replication_Package`)
toward contract-level decision support. The model determines, before the demand
and availability scenario is known:

- how many public units to commit at each existing public base (Z1-Z4),
- how many private units to contract as **stationed** capacity (full
  availability fee) and as **on-call** capacity (reduced fee, mobilisation
  delay) at each candidate site (Z1-Z6),
- which contractual activation levels apply in each demand/availability
  scenario,
- subject to an institutional floor on the public fleet, site capacity, a
  contractual minimum service level in the peripheral priority zones (Z5, Z6),
  and per-unit availability draws in the stress scenario.

Four objectives are negotiated with an exact epsilon-constraint method over a
HiGHS MILP: expected coverage (max), expected response time (min), expected
monthly public cost (min) and the territorial equity gap (min). The resulting
non-dominated frontier is ranked with TOPSIS under three institutional weight
profiles plus a Dirichlet robustness check. Six comparators (status quo,
public-only, simple-rule cooperation, single-objective cost, expected-value
design and the full stochastic model) are evaluated on identical scenarios, and
the operationally relevant configurations are validated with a discrete-event
simulation (30 replications per scenario) that reproduces unit busy periods,
dispatch queues, private activation and the S4 availability shortfall.

Case: the emergency medical service of Barranquilla (Colombia) — 20 ambulances
(12 public committable at the four existing bases + 8 private contractable),
8-minute response threshold, demand range 412-577 incidents with injuries per
month, six demand zones.

| Pipeline stage | Module | Content |
|---|---|---|
| Instance (zones, travel times, scenarios) | `instance.py` | Tables 1-3 data, data dictionary |
| Two-stage stochastic MILP (eqs. 1-14) | `model.py` | decision variables, objectives, constraints, epsilon sweep |
| TOPSIS ranking | `topsis.py` | three weight profiles + Dirichlet robustness |
| Comparators C1-C6 | `comparators.py` | common evaluation protocol (Table 6) |
| Discrete-event validation | `simulate.py` | 30 reps x 5 scenarios, busy periods, activation rules |
| Sensitivity analysis | `sensitivity.py` | fees, demand, threshold, S4 availability |
| Tables | `export_tables.py` | `outputs/*.csv` + editable Excel workbook |
| Figures 1-6 | `make_figures.py` | PNG 300 dpi + TIFF + editable SVG + source data |

## 2. Reproducibility

```
pip install -r requirements.txt
python src/run_all.py
```

Full pipeline runtime: about 4-6 minutes on a laptop (the epsilon sweep is 105
exact MILP solves; the discrete-event stage simulates 750 operating months).
Deterministic given the fixed seeds in `config.py` (`SEED = 42` and derived
seeds for replications). No proprietary solver is required: the MILP is solved
with HiGHS through `scipy.optimize.milp`.

**Data provenance.** The three key real-case values (20-unit fleet split into
12 public committable + 8 private contractable, the 8-minute response threshold
and the 412-577 monthly demand range) are maintained from the documented case.
The zone geography is carried over from the companion deterministic study. All
cost figures, scenario probabilities, availability factors and contract terms
are declared synthetic scenario constructions (see `data/DATA_DICTIONARY.md`)
and are distributed as editable CSV files.

## 3. Package contents

```
EMS_PPP_Stochastic_Replication_Package/
├── README.md
├── LICENSE                                   CC BY 4.0
├── requirements.txt
├── data/
│   ├── instance_zones.csv                    zone layout, demand shares
│   ├── travel_times.csv                      per-scenario response-time matrix
│   ├── scenarios.csv                         Table 3: scenario definitions
│   ├── contract_parameters.csv               Table 2: operational + cost parameters
│   ├── demand_profile.csv                    monthly injury incidents
│   └── DATA_DICTIONARY.md                    every field, unit, source, status
├── src/                                      modules listed above + run_all.py
└── outputs/
    ├── frontier.csv                          non-dominated cooperation agreements
    ├── anchors.csv                           single-objective extremes
    ├── topsis_ranking.csv                    ranking under three profiles
    ├── topsis_win_shares.csv                 Dirichlet robustness
    ├── comparators.csv                       C1-C6 evaluation
    ├── des_validation.csv                    realised performance (30 reps)
    ├── sensitivity.csv                       fee/demand/threshold/availability
    ├── scenario_table.csv, summary.json
    ├── tables/EMS_stochastic_tables.xlsx     editable workbook (all tables)
    └── figures/                              fig1-fig6 (png/tiff/svg + data/)
```

## 4. License

CC BY 4.0. The author requests citation of the companion manuscript in any
derived work.
