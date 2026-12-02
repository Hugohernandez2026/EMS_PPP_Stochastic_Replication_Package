"""Comparator configurations and the common evaluation protocol.

Six comparators share the same five scenarios, the same stage-2 recourse
solver and the same four metrics:

  C1 status quo       - nominal public deployment + stationed-only private
                        contract at the two central bases, activation rule R0
  C2 public only      - stage-1 optimised with private contracting disabled,
                        same epsilon levels as the selected model solution
  C3 simple rule      - heuristic private sizing (stationed units at the two
                        largest zones plus an on-call backup), activation R0
  C4 single objective - minimum cost subject to institutional constraints
  C5 expected value   - stage 1 solved on the mean-demand scenario only, then
                        evaluated on all scenarios (VSS protocol)
  C6 full model       - TOPSIS-selected two-stage stochastic solution

Evaluation protocol:
  rule-based comparators (C1, C3) use the declared activation rule R0 and a
  stage-2 assignment MILP minimising expected response time with the rule's
  activation levels fixed; recourse-based comparators (C2, C4, C5, C6)
  re-optimise activation per scenario.
"""
import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp

import config as C
import model as M


def _pinned_bounds(ems, n_pub, n_pri, n_on, a_fixed=None):
    """Bounds pinning stage-1 integers (and optionally activation levels)."""
    bounds = Bounds(ems.bounds.lb.copy(), ems.bounds.ub.copy())
    for j in range(ems.nB):
        for idx, val in ((ems.i_np[j], n_pub[j]), (ems.i_nv[j], n_pri[j]),
                         (ems.i_no[j], n_on[j])):
            bounds.lb[idx] = val
            bounds.ub[idx] = val
    if a_fixed is not None:
        a_st, a_on = a_fixed
        for w in range(ems.nS):
            for j in range(ems.nB):
                bounds.lb[ems.i_ast[w, j]] = a_st[w, j]
                bounds.ub[ems.i_ast[w, j]] = a_st[w, j]
                bounds.lb[ems.i_aon[w, j]] = a_on[w, j]
                bounds.ub[ems.i_aon[w, j]] = a_on[w, j]
    return bounds


def _solve_pinned(ems, obj, bounds, allow_slack=False):
    cons = ems.base_cons
    if allow_slack:
        keep = set(range(len(ems.base_cons))) - set(ems.priority_rows)
        cons = [ems.base_cons[k] for k in sorted(keep)]
    return milp(c=obj, constraints=cons,
                integrality=ems.integrality, bounds=bounds,
                options=dict(time_limit=C.MILP_TIME_LIMIT, mip_rel_gap=1e-4,
                             presolve=False))


def _priority_breach(ems, d):
    """Probability of breaching the priority-zone service obligation (share of
    scenario probability in which any priority zone cannot be served at the
    contractual minimum)."""
    p = ems.inst["scen"]["probability"].to_numpy()
    return float(p @ np.array([1.0 if _scenario_breach(ems, d, w) else 0.0
                               for w in range(ems.nS)]))


def _scenario_breach(ems, d, w):
    lam = ems.inst["lam"]
    for i in C.PRIORITY_ZONES:
        served = float(d["x"][w, i].sum() + d["x_on"][w, i].sum())
        need = C.PRIORITY_COV_MIN * lam[w, i]
        if need > 0 and served < need - 1e-6:
            return True
    return False


def rule_R0_activation(ems, n_pri, n_on, scen_flags):
    """Declared simple rule: in stress scenarios activate the whole contracted
    fleet (stationed and on-call); in normal scenarios keep on-call idle."""
    a_st = np.zeros((ems.nS, ems.nB), dtype=int)
    a_on = np.zeros((ems.nS, ems.nB), dtype=int)
    for w, flag in enumerate(scen_flags):
        if flag:
            a_st[w] = n_pri
            a_on[w] = n_on
    return a_st, a_on


def evaluate_fixed_config(ems, n_pub, n_pri, n_on, activation="recourse",
                          scen_flags=None, config="", allow_slack=False):
    """Common evaluation of a fixed stage-1 configuration on all scenarios.

    allow_slack=True drops the priority-zone minimum service rows so that a
    configuration that cannot honour its territorial obligation in some
    scenario is still evaluable; the breach is reported separately."""
    if activation == "rule":
        a_st, a_on = rule_R0_activation(ems, n_pri, n_on, scen_flags)
        res = _solve_pinned(ems, ems.c_time,
                            _pinned_bounds(ems, n_pub, n_pri, n_on,
                                           (a_st, a_on)), allow_slack)
        if not res.success:
            return None
        d = ems.unpack(res)
        d["a_st"], d["a_on"] = a_st, a_on
    else:
        res = _solve_pinned(ems, ems.c_time,
                            _pinned_bounds(ems, n_pub, n_pri, n_on),
                            allow_slack)
        if not res.success:
            return None
        d = ems.unpack(res)
    d["n_pub"] = np.asarray(n_pub).copy()
    d["n_pri"] = np.asarray(n_pri).copy()
    d["n_on"] = np.asarray(n_on).copy()
    d["feasible"] = True
    d["config"] = config
    d["breach"] = _priority_breach(ems, d) if allow_slack else (
        0.0 if not any(_scenario_breach(ems, d, w) for w in range(ems.nS))
        else _priority_breach(ems, d))
    return d


# ---------------------------------------------------------------- comparators
def c1_status_quo(ems):
    """Nominal arrangement kept from the companion study: public units on the
    historically grown bases (Z1-Z4), the private fleet stationed at the two
    central zones, activation rule R0."""
    n_pub = np.array([4, 4, 2, 2, 0, 0])
    n_pri = np.array([4, 4, 0, 0, 0, 0])
    n_on = np.zeros(6, dtype=int)
    flags = [False, False, True, True, True]      # stress: S3, S4, S5
    return evaluate_fixed_config(ems, n_pub, n_pri, n_on, activation="rule",
                                 scen_flags=flags, config="C1_status_quo")


def c2_public_only(ems, eps):
    """Stage-1 optimisation with private contracting disabled. Epsilon levels
    of the selected full-model solution are imposed when reachable; if the
    public-only system cannot honour them, the comparison uses the lexicographic
    public-only optimum (maximum achievable coverage, then minimum cost)."""
    cons = list(ems.base_cons)
    eye = np.eye(ems.nvar)
    for j in range(ems.nB):
        for idx in (ems.i_nv[j], ems.i_no[j]):
            cons.append(LinearConstraint(eye[idx].reshape(1, -1), 0, 0))
    for w in range(ems.nS):
        for j in range(ems.nB):
            for idx in (ems.i_ast[w, j], ems.i_aon[w, j]):
                cons.append(LinearConstraint(eye[idx].reshape(1, -1), 0, 0))

    def _solve(rows):
        return milp(c=ems.c_cost, constraints=cons + rows,
                    integrality=ems.integrality, bounds=ems.bounds,
                    options=dict(time_limit=C.MILP_TIME_LIMIT, mip_rel_gap=1e-4,
                                 presolve=False))

    def _eps_rows(e):
        rows = []
        if e.get("coverage") is not None:
            r = -ems.c_cov.copy()
            rows.append(LinearConstraint(r.reshape(1, -1), -np.inf,
                                         -e["coverage"]))
        if e.get("time") is not None:
            rows.append(LinearConstraint(ems.c_time.reshape(1, -1), -np.inf,
                                         e["time"]))
        if e.get("gap") is not None:
            r = np.zeros(ems.nvar)
            r[ems.i_cmax] = 1; r[ems.i_cmin] = -1
            rows.append(LinearConstraint(r.reshape(1, -1), -np.inf, e["gap"]))
        return rows

    res = _solve(_eps_rows(eps))
    note = "same epsilon levels"
    if not res.success:
        res = _solve(_eps_rows({"coverage": eps["coverage"], "time": None,
                                "gap": None}))
        note = "relaxed: coverage level only"
    if not res.success:
        res_max = milp(c=-ems.c_cov, constraints=cons,
                       integrality=ems.integrality, bounds=ems.bounds,
                       options=dict(time_limit=C.MILP_TIME_LIMIT,
                                    mip_rel_gap=1e-4, presolve=False))
        if not res_max.success:
            return None
        cov_star = float(ems.c_cov @ res_max.x)
        r = -ems.c_cov.copy()
        res = _solve([LinearConstraint(r.reshape(1, -1), -np.inf,
                                       -(cov_star - 1e-6))])
        note = "relaxed: public-only maximum coverage"
    if not res.success:
        return None
    d = ems.unpack(res)
    d["config"] = "C2_public_only"
    d["note"] = note
    return d


def c3_simple_rule(ems):
    """Heuristic contracting: stationed units at the two highest-demand zones
    plus an on-call backup at the same bases; public sizing kept at the status
    quo split so the test isolates the contracting rule."""
    shares = ems.inst["shares"]
    order = np.argsort(-shares)
    n_pri = np.zeros(ems.nB, dtype=int)
    n_on = np.zeros(ems.nB, dtype=int)
    n_pri[order[0]] = 2
    n_pri[order[1]] = 2
    n_on[order[0]] = 2
    n_on[order[1]] = 2
    n_pub = np.array([4, 4, 2, 2, 0, 0])
    flags = [False, False, True, True, True]
    return evaluate_fixed_config(ems, n_pub, n_pri, n_on, activation="rule",
                                 scen_flags=flags, config="C3_simple_rule")


def c4_single_objective_cost(ems):
    res = ems.solve(ems.c_cost)
    d = ems.unpack(res)
    d["config"] = "C4_single_cost"
    return d


def _compliance_probability(ems, inst, n_pub, n_pri, n_on):
    """Share of scenario probability in which the pinned stage-1 configuration
    CAN still honour the priority-zone obligation (per-scenario feasibility
    test on single-scenario replicas with the obligation rows kept)."""
    import instance as I
    p = inst["scen"]["probability"].to_numpy()
    ok = np.zeros(ems.nS)
    for w in range(ems.nS):
        sub = M.StochasticEMS(I.single_scenario_instance(inst, w))
        bounds = _pinned_bounds(sub, n_pub, n_pri, n_on)
        res = _solve_pinned(sub, np.zeros(sub.nvar), bounds)
        ok[w] = 1.0 if res.success else 0.0
    return float(p @ ok)


def c5_expected_value(ems, inst):
    """Stage 1 solved on a mean-demand-only replica (S2), evaluated on the
    full scenario set. The priority-zone obligation is enforced wherever it
    is feasible; scenarios where the deterministic configuration cannot honour
    it at all are reported through the breach probability (VSS protocol)."""
    import instance as I
    sub_inst = I.single_scenario_instance(inst, 1)     # S2_mean
    sub = M.StochasticEMS(sub_inst)
    res = sub.solve(sub.c_cost)
    if not res.success:
        return None
    ds = sub.unpack(res)
    n_pub, n_pri, n_on = ds["n_pub"], ds["n_pri"], ds["n_on"]
    strict = evaluate_fixed_config(ems, n_pub, n_pri, n_on,
                                   activation="recourse",
                                   config="C5_expected_value")
    if strict is not None:                    # obligation feasible everywhere
        strict["stage1_from"] = "S2_mean"
        strict["breach"] = 0.0
        return strict
    d = evaluate_fixed_config(ems, n_pub, n_pri, n_on, activation="recourse",
                              config="C5_expected_value", allow_slack=True)
    if d is None:
        return None
    d["stage1_from"] = "S2_mean"
    d["breach"] = 1.0 - _compliance_probability(ems, inst, n_pub, n_pri, n_on)
    d["note"] = ("priority obligation infeasible in some scenarios; "
                 "slack evaluation")
    return d


def run_all_comparators(ems, inst, eps_selected):
    out = {}
    out["C1_status_quo"] = c1_status_quo(ems)
    out["C2_public_only"] = c2_public_only(ems, eps_selected)
    out["C3_simple_rule"] = c3_simple_rule(ems)
    out["C4_single_cost"] = c4_single_objective_cost(ems)
    out["C5_expected_value"] = c5_expected_value(ems, inst)
    return out
