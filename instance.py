"""Instance construction: zones, travel times, scenario set, demand rates.

Writes the editable CSV inputs under data/ and exposes the in-memory instance
used by the optimisation model, comparators and simulator. Zone geography and
demand shares are carried over unchanged from the companion deterministic study
(Barranquilla, Colombia).
"""
import numpy as np
import pandas as pd

import config as C

ZONE_NAMES = ["Z1", "Z2", "Z3", "Z4", "Z5", "Z6"]

# zone, centroid (km), demand share, equivalent radius, intra-zonal distance
ZONE_GEO = [
    ("Z1", 0.0, 0.0, 0.24, 2.82, 1.69),
    ("Z2", 4.5, 0.0, 0.21, 2.64, 1.58),
    ("Z3", 9.0, 0.0, 0.19, 2.51, 1.50),
    ("Z4", 0.0, 4.0, 0.15, 2.23, 1.34),
    ("Z5", 4.5, 4.0, 0.12, 1.99, 1.20),
    ("Z6", 9.0, 4.0, 0.09, 1.73, 1.04),
]


def build(write_csv=True):
    """Return dict with all instance arrays; write data CSVs if requested."""
    rng = np.random.default_rng(C.SEED)

    nZ, nB = len(ZONE_GEO), len(ZONE_GEO)   # one candidate base per zone centroid
    shares = np.array([g[3] for g in ZONE_GEO])

    # --- travel distance matrix (km), circuit factor applied in time ---------
    dist = np.zeros((nZ, nB))
    for i, gi in enumerate(ZONE_GEO):
        for j, gj in enumerate(ZONE_GEO):
            if i == j:
                dist[i, j] = gi[5]           # intra-zonal distance
            else:
                dist[i, j] = float(np.hypot(gi[1] - gj[1], gi[2] - gj[2]))
    tt_base = C.TAU + C.ETA_CIRCUIT * dist / C.V_KMH * 60.0   # minutes, factor-free

    # --- scenario table -------------------------------------------------------
    scen = pd.DataFrame(C.SCENARIOS, columns=["scenario", "injuries_month",
                                              "gamma_private", "alpha_public",
                                              "kappa_travel", "probability"])
    scen["lambda_total_per_h"] = scen["injuries_month"] * C.BETA * C.PHI_RUSH / 720.0

    # per-zone offered rate (incidents/h, rush-hour equivalent) and time matrix
    nS = len(scen)
    lam = np.zeros((nS, nZ))
    ttime = np.zeros((nS, nZ, nB))
    for w, row in scen.iterrows():
        lam[w] = row["lambda_total_per_h"] * shares
        ttime[w] = C.TAU + C.ETA_CIRCUIT * row["kappa_travel"] * dist / C.V_KMH * 60.0

    # --- editable CSV inputs ---------------------------------------------------
    if write_csv:
        C.DATA_DIR.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(ZONE_GEO, columns=["zone", "centroid_x_km", "centroid_y_km",
                                        "demand_share", "equivalent_radius_km",
                                        "intra_zonal_distance_km"]
                     ).to_csv(C.DATA_DIR / "instance_zones.csv", index=False)
        ttdf = pd.DataFrame(ttime.reshape(nS, nZ * nB), columns=[
            f"t_{ZONE_NAMES[i]}_{ZONE_NAMES[j]}"
            for i in range(nZ) for j in range(nB)])
        ttdf.insert(0, "scenario", scen["scenario"].to_list())
        ttdf.to_csv(C.DATA_DIR / "travel_times.csv", index=False)
        scen.to_csv(C.DATA_DIR / "scenarios.csv", index=False)
        pd.DataFrame({
        "parameter": ["public_quota", "private_quota", "fleet_floor", "base_cap",
                      "theta_min", "theta_max_min", "tau_min", "v_kmh",
                      "eta_circuit", "S_h", "phi_rush", "beta", "tau_out_min",
                      "priority_cov_min", "priority_zones", "C_pub_MCOP_month",
                      "C_av_stationed_MCOP_month", "C_av_oncall_MCOP_month",
                      "C_act_MCOP_month", "T_mob_min"],
            "value": [C.PUBLIC_QUOTA, C.PRIVATE_QUOTA, C.N_FLOOR, C.BASE_CAP,
                      C.THETA, C.THETA_MAX, C.TAU, C.V_KMH, C.ETA_CIRCUIT, C.S_HOURS,
                      C.PHI_RUSH, C.BETA, C.TAU_OUT, C.PRIORITY_COV_MIN,
                      ";".join(ZONE_NAMES[k] for k in C.PRIORITY_ZONES),
                      C.C_PUB, C.C_AV, C.C_AV_ON, C.C_ACT, C.T_MOB],
        }).to_csv(C.DATA_DIR / "contract_parameters.csv", index=False)
        pd.DataFrame({"month": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul",
                                "Aug", "Sep", "Oct", "Nov", "Dec"],
                      "incidents_with_injuries": [532.3, 507.7, 485.2, 466.8, 446.3,
                                                  412.0, 479.0, 503.6, 524.1, 546.6,
                                                  571.0, 577.0]}
                     ).to_csv(C.DATA_DIR / "demand_profile.csv", index=False)

    return dict(rng=rng, shares=shares, dist=dist, scen=scen, lam=lam,
                ttime=ttime, nZ=nZ, nB=nB, nS=nS)


def single_scenario_instance(inst, scen_idx):
    """Trim an instance to one scenario (used by the C5 expected-value
    comparator, which solves stage 1 on the mean-demand scenario only)."""
    sub = dict(inst)
    sub["scen"] = inst["scen"].iloc[[scen_idx]].reset_index(drop=True)
    sub["lam"] = inst["lam"][scen_idx:scen_idx + 1]
    sub["ttime"] = inst["ttime"][scen_idx:scen_idx + 1]
    sub["nS"] = 1
    return sub


if __name__ == "__main__":
    inst = build()
    print("instance built:",
          f"{inst['nZ']} zones, {inst['nB']} bases, {inst['nS']} scenarios")
    print(inst["scen"].to_string(index=False))
    print(f"peak lambda total = {inst['scen']['lambda_total_per_h'].max():.2f} inc/h")
