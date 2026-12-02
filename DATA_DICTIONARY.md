# Data dictionary — two-stage stochastic EMS cooperation model

Status legend: **CASE** = documented case value kept from the companion study
(Barranquilla EMS); **SYNTH** = declared synthetic scenario construction of the
manuscript, editable; **DERIVED** = computed from the two rows above.

## instance_zones.csv (zone layout)

| field | unit | type | description |
|---|---|---|---|
| zone | - | CASE | zone label Z1-Z6 (six demand zones of the case city) |
| centroid_x_km, centroid_y_km | km | CASE | schematic centroid coordinates |
| demand_share | dimensionless | CASE | share of monthly injury incidents |
| equivalent_radius_km | km | CASE | equivalent circular radius of the zone |
| intra_zonal_distance_km | km | CASE | distance from centroid to own base site |

## travel_times.csv (per-scenario response-time matrix)

| field | unit | type |
|---|---|---|
| scenario | - | S1-S5 label |
| t_Zi_Zj | min | DERIVED = tau + eta * kappa_w * d_ij / v * 60 |

## scenarios.csv (Table 3 of the manuscript)

| field | unit | type | description |
|---|---|---|---|
| scenario | - | SYNTH | S1_low, S2_mean, S3_peak, S4_avail, S5_travel |
| injuries_month | incidents/month | CASE (S1/S2/S3), SYNTH (S4/S5 recombine anchors) | monthly injury incidents |
| gamma_private | dimensionless | SYNTH | per-unit availability of contracted private units when activated (0.70 in S4: provider overcommitment) |
| alpha_public | dimensionless | SYNTH | per-unit availability of public units (0.88 in S4) |
| kappa_travel | dimensionless | SYNTH | travel-time multiplier (1.35 in S5: rain disruption) |
| probability | dimensionless | SYNTH | scenario probability (month counts: 2/12, 6/12, 2/12, 1/12, 1/12) |
| lambda_total_per_h | incidents/h | DERIVED | D * beta * phi / 720 (rush-hour equivalent offered rate) |

## contract_parameters.csv (Table 2 of the manuscript)

| parameter | value | unit | type |
|---|---|---|---|
| public_quota | 12 | units | CASE |
| private_quota | 8 | units | CASE |
| fleet_floor | 8 | units | SYNTH (institutional floor on committed public fleet) |
| base_cap | 8 | units/site | SYNTH |
| theta_min | 8.0 | min | CASE (coverage threshold) |
| theta_max_min | 20.0 | min | SYNTH (eligibility ceiling for any assignment) |
| tau_min | 1.5 | min | SYNTH (dispatch/administrative time) |
| v_kmh | 32 | km/h | SYNTH (average urban speed) |
| eta_circuit | 1.3 | - | SYNTH (route circuit factor) |
| S_h | 0.75 | h/incident | SYNTH (mean service time) |
| phi_rush | 1.75 | - | SYNTH (rush-hour concentration factor) |
| beta | 8 | - | SYNTH (injury -> total prehospital demand expansion) |
| tau_out_min | 15.0 | min | SYNTH (response-time penalty for uncovered incidents) |
| priority_cov_min | 0.75 | - | SYNTH (contractual minimum service in priority zones) |
| priority_zones | Z5;Z6 | - | SYNTH (peripheral lower-income zones, no public base) |
| C_pub_MCOP_month | 19.5 | MCOP/unit-month | SYNTH (public committed unit operating cost) |
| C_av_stationed_MCOP_month | 9.8 | MCOP/unit-month | SYNTH (stationed private availability fee) |
| C_av_oncall_MCOP_month | 2.8 | MCOP/unit-month | SYNTH (on-call private availability fee) |
| C_act_MCOP_month | 4.2 | MCOP/unit-month | SYNTH (activation fee per activated unit-month) |
| T_mob_min | 12.0 | min | SYNTH (on-call mobilisation time; on-call service cannot meet the 8-min threshold) |

## demand_profile.csv

| field | unit | type |
|---|---|---|
| month | - | Jan-Dec |
| incidents_with_injuries | incidents/month | CASE (monthly injury incident profile of the case system) |

## Modelling assumptions that are not data

- Public units can only be committed at the existing public bases (Z1-Z4); the
  peripheral zones Z5-Z6 host no public station, so territorial service there
  must be contracted - this is the institutional condition that motivates the
  agreement.
- On-call units add late-service capacity only (mobilisation T_MOB), so they
  can reduce uncovered demand but never in-time coverage.
- The strategic model uses a rush-hour offered-load capacity constraint
  (workload conservation per base and scenario); congestion beyond that
  constraint (busy periods, dispatch queues) is validated with the
  discrete-event simulation, not in the MILP.
- Scenario probabilities follow the month counts of the demand profile and are
  declared as a construction, not estimated frequencies.
