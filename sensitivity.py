"""Sensitivity analysis around the recommended model solution.

Varies the private availability fee, demand level, response threshold and
S4 private availability, re-solving the same epsilon-constrained programme
each time and reporting the resulting change in the four metrics.
"""
import numpy as np
import pandas as pd

import config as C


def run_sensitivity(ems_factory, eps_selected):
    """ems_factory(params) -> fresh StochasticEMS with modified config.

    Returns a long DataFrame with one row per variation."""
    rows = []

    def solve_and_record(label, family, ems, eps):
        model = ems[0] if isinstance(ems, tuple) else ems
        res = model.solve(model.c_cost, eps=eps)
        if not res.success:
            rows.append(dict(family=family, variation=label, feasible=False,
                             coverage=np.nan, time=np.nan, cost=np.nan,
                             gap=np.nan))
            return
        d = model.unpack(res)
        rows.append(dict(family=family, variation=label, feasible=True,
                         coverage=d["coverage"], time=d["time"],
                         cost=d["cost"], gap=d["gap"],
                         n_pub=";".join(map(str, d["n_pub"])),
                         n_pri=";".join(map(str, d["n_pri"]))))

    base_eps = dict(eps_selected)
    solve_and_record("base", "reference", ems_factory({}), base_eps)

    for f in C.SENS_FEE_FACTORS:
        solve_and_record(f"C_av x{f}", "availability_fee",
                         ems_factory({"C_AV": C.C_AV * f}), base_eps)
    for f in C.SENS_DEMAND_FACTORS:
        solve_and_record(f"demand x{f}", "demand",
                         ems_factory({"demand_factor": f}), base_eps)
    for th in C.SENS_THETAS:
        eps_th = dict(base_eps)
        # keep the same relative coverage ambition when the threshold moves
        solve_and_record(f"theta {th}", "threshold",
                         ems_factory({"theta": th}), eps_th)
    for g in C.SENS_GAMMAS:
        solve_and_record(f"gamma_S4 {g}", "s4_availability",
                         ems_factory({"GAMMA_S4": g}), base_eps)
    return pd.DataFrame(rows)
