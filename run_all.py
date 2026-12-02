"""Run the full two-stage stochastic EMS cooperation pipeline.

Stages:
  1. Instance construction          - zones, travel times, scenarios (data/)
  2. Anchor problems                - single-objective extremes
  3. Epsilon-constraint sweep       - non-dominated frontier of contracts
  4. TOPSIS ranking                 - institutional profiles + robustness
  5. Comparators C1-C6              - common evaluation protocol
  6. Discrete-event validation      - 30 replications x 5 scenarios
  7. Sensitivity analysis           - fees, demand, threshold, availability
  8. Tables and figures             - outputs/

Usage:  python src/run_all.py
"""
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

import config as C
import instance as I
import model as M
import comparators as CP
import simulate as SIM
import sensitivity as SENS
import topsis as TP
import export_tables as EX
import make_figures as MF


def ems_factory(overrides):
    """Rebuild instance+model with patched config values (sensitivity)."""
    saved = {}
    keys = ["C_AV", "GAMMA_S4", "THETA"]
    for k in keys:
        saved[k] = getattr(C, k)
    try:
        if "C_AV" in overrides:
            C.C_AV = overrides["C_AV"]
        if "GAMMA_S4" in overrides:
            C.GAMMA_S4 = overrides["GAMMA_S4"]
            sc = [list(s) for s in C.SCENARIOS]
            for row in sc:
                if row[0] == "S4_avail":
                    row[2] = overrides["GAMMA_S4"]
            C.SCENARIOS[:] = [tuple(r) for r in sc]
        if "theta" in overrides:
            C.THETA = overrides["theta"]
        if "demand_factor" in overrides:
            f = overrides["demand_factor"]
            sc = [list(s) for s in C.SCENARIOS]
            for row in sc:
                row[1] = row[1] * f
            C.SCENARIOS[:] = [tuple(r) for r in sc]
        inst = I.build(write_csv=False)
        return M.StochasticEMS(inst), inst
    finally:
        for k, v in saved.items():
            setattr(C, k, v)
        # restore SCENARIOS exactly
        C.SCENARIOS[:] = [
            ("S1_low", C.D_LOW, 1.00, 1.00, 1.00, 2.0 / 12.0),
            ("S2_mean", C.D_MEAN, 1.00, 1.00, 1.00, 6.0 / 12.0),
            ("S3_peak", C.D_PEAK, 1.00, 1.00, 1.00, 2.0 / 12.0),
            ("S4_avail", C.D_PEAK, C.GAMMA_S4, C.ALPHA_S4, 1.00, 1.0 / 12.0),
            ("S5_travel", C.D_MEAN, 1.00, 1.00, C.KAPPA_S5, 1.0 / 12.0),
        ]


def main():
    t0 = time.time()
    C.OUT_DIR.mkdir(exist_ok=True)
    C.FIG_DIR.mkdir(exist_ok=True)
    C.TAB_DIR.mkdir(exist_ok=True)
    summary = {}

    # ---- 1. instance -------------------------------------------------------
    inst = I.build(write_csv=True)
    print(f"[1] instance: {inst['nZ']} zones, {inst['nB']} bases, "
          f"{inst['nS']} scenarios "
          f"(peak lambda {inst['scen']['lambda_total_per_h'].max():.2f}/h)")

    # ---- 2. anchors ----------------------------------------------------------
    ems = M.StochasticEMS(inst)
    anchors = ems.anchors()
    for k, d in anchors.items():
        print(f"[2] anchor {k:14s}: cov={d['coverage']:.3f} t={d['time']:.2f} "
              f"K={d['cost']:.1f} gap={d['gap']:.3f}")
    summary["anchors"] = {k: {kk: float(vv) for kk, vv in
                              [("coverage", d["coverage"]), ("time", d["time"]),
                               ("cost", d["cost"]), ("gap", d["gap"])]}
                          for k, d in anchors.items()}

    # ---- 3. frontier ----------------------------------------------------------
    cand, infeas = ems.frontier(anchors)
    print(f"[3] epsilon sweep: {len(cand)} feasible solves, {infeas} infeasible")
    front = M.pareto_filter(cand)
    print(f"[3] non-dominated frontier: {len(front)} solutions")
    summary["frontier_size"] = len(front)

    # ---- 4. TOPSIS ------------------------------------------------------------
    rank_df, win_share = TP.rank_frontier(front)
    top_rows = rank_df[(rank_df["profile"] == "central") &
                       (rank_df["rank"] == 1)]
    top_idx = int(top_rows["index"].to_numpy()[0])
    rec = front[top_idx]
    print(f"[4] recommendation: cov={rec['coverage']:.3f} t={rec['time']:.2f} "
          f"K={rec['cost']:.1f} gap={rec['gap']:.3f} | "
          f"n_pub={rec['n_pub']} n_pri={rec['n_pri']}")
    summary["recommended"] = dict(coverage=rec["coverage"], time=rec["time"],
                                  cost=rec["cost"], gap=rec["gap"],
                                  n_pub=rec["n_pub"].tolist(),
                                  n_pri=rec["n_pri"].tolist(),
                                  n_on=rec["n_on"].tolist(),
                                  a_st=rec["a_st"].tolist(),
                                  a_on=rec["a_on"].tolist(),
                                  win_share_best=float(win_share.max()))
    eps_selected = dict(coverage=rec["coverage"], time=rec["time"],
                        gap=rec["gap"])

    # ---- 5. comparators --------------------------------------------------------
    comp = CP.run_all_comparators(ems, inst, eps_selected)
    comp["C6_full_model"] = dict(rec, config="C6_full_model", feasible=True,
                                 breach=0.0)
    rows = []
    for name, d in comp.items():
        if d is None:
            rows.append(dict(comparator=name, feasible=False, breach=np.nan))
            continue
        if "breach" not in d:
            d["breach"] = CP._priority_breach(ems, d)
        rows.append(dict(comparator=name, feasible=True,
                         coverage=d["coverage"], time=d["time"],
                         cost=d["cost"], gap=d["gap"], breach=d["breach"],
                         note=d.get("note", "same epsilon levels"),
                         n_pub=";".join(map(str, d["n_pub"])),
                         n_pri=";".join(map(str, d["n_pri"])),
                         n_on=";".join(map(str, d["n_on"])),
                         a_total=int(d["a_st"].sum() + d["a_on"].sum())))
    comp_df = pd.DataFrame(rows)
    print("[5] comparators:")
    print(comp_df.to_string(index=False))
    c5_row = comp_df[comp_df.comparator == "C5_expected_value"].iloc[0]
    summary["vss"] = dict(
        c5_feasible_all_scenarios=bool(c5_row["feasible"]) and
        float(c5_row["breach"]) == 0.0 if c5_row["feasible"] else False,
        c5_breach_probability=float(c5_row["breach"])
        if c5_row["feasible"] else None,
        c5_cost=float(c5_row["cost"]) if c5_row["feasible"] else None,
        c6_cost=rec["cost"],
        note="C5 evaluated with priority-service slack; breach reported")
    if c5_row["feasible"]:
        summary["vss"]["cost_premium_pct"] = round(
            100.0 * (rec["cost"] - float(c5_row["cost"])) /
            float(c5_row["cost"]), 1)

    # ---- 6. DES validation ------------------------------------------------------
    print("[6] discrete-event simulation ...")
    sim_configs = []
    for name in C.COMPARATORS_SIM:
        d = comp.get(name)
        if d is None:
            continue
        if name in ("C1_status_quo", "C3_simple_rule"):
            flags = [False, False, True, True, True]
            a_st, a_on = CP.rule_R0_activation(ems, d["n_pri"], d["n_on"],
                                               flags)
        else:
            a_st, a_on = d["a_st"], d["a_on"]
        sim_configs.append(dict(name=name, n_pub=d["n_pub"],
                                a_st=a_st, a_on=a_on))
    sim_rows = SIM.run_comparator_simulations(inst, sim_configs)
    sim_df = pd.DataFrame(sim_rows)
    print(sim_df[["comparator", "scenario", "coverage", "mean_response",
                  "uncovered_share", "util_pub", "util_pri"]].to_string(index=False))

    # ---- 7. sensitivity ----------------------------------------------------------
    print("[7] sensitivity ...")
    sens_df = SENS.run_sensitivity(ems_factory, eps_selected)
    print(sens_df.to_string(index=False))

    # ---- 8. outputs ---------------------------------------------------------------
    EX.export_all(inst, front, rank_df, win_share, comp_df, sim_df, sens_df,
                  anchors, summary)
    MF.make_all(inst, front, rec, comp_df, sim_df, sens_df, anchors)
    summary["runtime_s"] = round(time.time() - t0, 1)
    with open(C.OUT_DIR / "summary.json", "w") as f:
        json.dump(summary, f, indent=2)
    print(f"[8] done in {summary['runtime_s']} s -> outputs/")


if __name__ == "__main__":
    main()
