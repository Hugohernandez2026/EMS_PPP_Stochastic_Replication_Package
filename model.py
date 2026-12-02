"""Two-stage stochastic multiobjective MILP for public-private EMS cooperation.

Stage 1 (here-and-now, before the demand/availability scenario is known):
    n_pub[j]   public units committed to base j
    n_pri[j]   private units contracted STATIONED at base j (full availability
               fee, dispatchable within the 8-min threshold)
    n_on[j]    private units contracted ON-CALL at base j (reduced availability
               fee, mobilisation time T_MOB; serve late demand only)
Stage 2 (recourse, per scenario w):
    x_st[w,i,j]  incident rate served in-time from stationed capacity
    x_on[w,i,j]  incident rate served late by activated on-call units
    u[w,i]       uncovered incident rate in zone i
    a_st[w,j]    stationed units activated ( = released for dispatch )
    a_on[w,j]    on-call units activated at base j

Objectives (epsilon-constrained, exact MILP via HiGHS):
    F1 expected coverage (max)       F2 expected response time (min)
    F3 expected monthly cost (min)   F4 territorial equity gap (min)
"""
import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp

import config as C


class StochasticEMS:
    """Builds and solves the two-stage stochastic programme."""

    def __init__(self, inst):
        self.inst = inst
        nZ, nB, nS = inst["nZ"], inst["nB"], inst["nS"]
        self.nZ, self.nB, self.nS = nZ, nB, nS

        # layout: n_pub | n_pri | n_on | a_st[w,j] | a_on[w,j] |
        #         per w: x_st[w,i,j], x_on[w,i,j], u[w,i] | cmax, cmin
        self.i_np = np.arange(nB)
        self.i_nv = np.arange(nB, 2 * nB)
        self.i_no = np.arange(2 * nB, 3 * nB)
        off = 3 * nB
        self.i_ast = (off + np.arange(nS * nB).reshape(nS, nB)); off += nS * nB
        self.i_aon = (off + np.arange(nS * nB).reshape(nS, nB)); off += nS * nB
        self.i_xst = (off + np.arange(nS * nZ * nB).reshape(nS, nZ, nB))
        off += nS * nZ * nB
        self.i_xon = (off + np.arange(nS * nZ * nB).reshape(nS, nZ, nB))
        off += nS * nZ * nB
        self.i_u = (off + np.arange(nS * nZ).reshape(nS, nZ)); off += nS * nZ
        self.i_cmax, self.i_cmin = off, off + 1
        self.nvar = off + 2

        # eligibility sets
        self.elig = inst["ttime"] <= C.THETA_MAX          # stationed, any service
        self.cov_elig = inst["ttime"] <= C.THETA          # in-time (coverage)
        # on-call: mobilisation added -> own-zone service only (late)
        self.elig_on = inst["ttime"] + C.T_MOB <= C.THETA_MAX

        lam = inst["lam"]                                  # (nS, nZ)
        self.Lam = lam.sum(axis=1)
        p = inst["scen"]["probability"].to_numpy()

        # objective coefficient vectors
        self.c_cov = np.zeros(self.nvar)
        self.c_time = np.zeros(self.nvar)
        for w in range(nS):
            for i in range(nZ):
                for j in range(nB):
                    if self.elig[w, i, j]:
                        self.c_time[self.i_xst[w, i, j]] = \
                            p[w] * inst["ttime"][w, i, j] / self.Lam[w]
                        if self.cov_elig[w, i, j]:
                            self.c_cov[self.i_xst[w, i, j]] = p[w] / self.Lam[w]
                for j in range(nB):
                    if self.elig_on[w, i, j]:
                        self.c_time[self.i_xon[w, i, j]] = \
                            p[w] * (inst["ttime"][w, i, j] + C.T_MOB) / self.Lam[w]
                self.c_time[self.i_u[w, i]] = p[w] * C.TAU_OUT / self.Lam[w]
        self.c_gapcoef = np.zeros((nZ, self.nvar))
        for i in range(nZ):
            for w in range(nS):
                for j in range(nB):
                    if self.elig[w, i, j] and self.cov_elig[w, i, j]:
                        self.c_gapcoef[i, self.i_xst[w, i, j]] += p[w] / lam[w, i]

        self.c_cost = np.zeros(self.nvar)
        self.c_cost[self.i_np] = C.C_PUB
        self.c_cost[self.i_nv] = C.C_AV
        self.c_cost[self.i_no] = C.C_AV_ON
        for w in range(nS):
            self.c_cost[self.i_ast[w]] = C.C_ACT * p[w]
            self.c_cost[self.i_aon[w]] = C.C_ACT * p[w]

        # integrality and bounds
        self.integrality = np.zeros(self.nvar)
        for idx in (self.i_np, self.i_nv, self.i_no):
            self.integrality[idx] = 1
        self.integrality[self.i_ast.ravel()] = 1
        self.integrality[self.i_aon.ravel()] = 1
        lb = np.zeros(self.nvar)
        ub = np.full(self.nvar, np.inf)
        for idx in (self.i_np, self.i_nv, self.i_no):
            ub[idx] = C.BASE_CAP
        # institutional constraint: public units can only be committed at the
        # existing public bases (Z1-Z4); the peripheral zones Z5-Z6 host no
        # public station and can only be served through contracted capacity
        ub[self.i_np[4]] = 0
        ub[self.i_np[5]] = 0
        ub[self.i_ast.ravel()] = C.PRIVATE_QUOTA
        ub[self.i_aon.ravel()] = C.PRIVATE_QUOTA
        ub[self.i_cmax], ub[self.i_cmin] = 1.0, 1.0
        self.bounds = Bounds(lb, ub)

        # ---------------- static constraints -----------------
        cons = []
        priority_rows = []
        eye = np.eye(self.nvar)

        def add(A, lo, hi):
            cons.append(LinearConstraint(A, lo, hi))

        r = np.zeros(self.nvar); r[self.i_np] = 1
        add(r.copy(), C.N_FLOOR, C.PUBLIC_QUOTA)
        r = np.zeros(self.nvar); r[self.i_nv] = 1
        add(r.copy(), 0, C.PRIVATE_QUOTA)
        r = np.zeros(self.nvar); r[self.i_no] = 1
        add(r.copy(), 0, C.PRIVATE_QUOTA)
        # site capacity: all three fleets at one base
        for j in range(nB):
            r = np.zeros(self.nvar)
            r[self.i_np[j]] = 1; r[self.i_nv[j]] = 1; r[self.i_no[j]] = 1
            add(r.copy(), -np.inf, C.BASE_CAP)
        # activation <= contracted
        for w in range(nS):
            for j in range(nB):
                r = np.zeros(self.nvar)
                r[self.i_ast[w, j]] = 1; r[self.i_nv[j]] = -1
                add(r.copy(), -np.inf, 0)
                r = np.zeros(self.nvar)
                r[self.i_aon[w, j]] = 1; r[self.i_no[j]] = -1
                add(r.copy(), -np.inf, 0)
        # demand balance, capacity, priority-zone minimum service
        alpha = inst["scen"]["alpha_public"].to_numpy()
        gamma = inst["scen"]["gamma_private"].to_numpy()
        for w in range(nS):
            for i in range(nZ):
                r = np.zeros(self.nvar)
                r[self.i_xst[w, i][self.elig[w, i]]] = 1
                r[self.i_xon[w, i][self.elig_on[w, i]]] = 1
                r[self.i_u[w, i]] = 1
                add(r.copy(), lam[w, i], lam[w, i])
            for j in range(nB):
                # in-time capacity: public + stationed units only, discounted
                # by the congestion factor (on-call units pay T_MOB and cannot
                # serve within the threshold)
                r = np.zeros(self.nvar)
                for i in range(nZ):
                    if self.elig[w, i, j]:
                        r[self.i_xst[w, i, j]] = C.S_HOURS
                r[self.i_np[j]] = -C.K_BUSY * alpha[w]
                r[self.i_ast[w, j]] = -C.K_BUSY * gamma[w]
                add(r.copy(), -np.inf, 0)
                # total capacity adds activated on-call units (late service)
                r = np.zeros(self.nvar)
                for i in range(nZ):
                    if self.elig[w, i, j]:
                        r[self.i_xst[w, i, j]] = C.S_HOURS
                    if self.elig_on[w, i, j]:
                        r[self.i_xon[w, i, j]] = C.S_HOURS
                r[self.i_np[j]] = -alpha[w]
                r[self.i_ast[w, j]] = -gamma[w]
                r[self.i_aon[w, j]] = -gamma[w]
                add(r.copy(), -np.inf, 0)
            for i in C.PRIORITY_ZONES:
                r = np.zeros(self.nvar)
                r[self.i_xst[w, i][self.elig[w, i]]] = 1
                r[self.i_xon[w, i][self.elig_on[w, i]]] = 1
                priority_rows.append(len(cons))
                add(r.copy(), C.PRIORITY_COV_MIN * lam[w, i], np.inf)
        # equity bookkeeping: cmax >= c_i >= cmin on in-time zone coverage
        for i in range(nZ):
            r = eye[self.i_cmax] - self.c_gapcoef[i]
            add(r, 0, np.inf)
            r = eye[self.i_cmin] - self.c_gapcoef[i]
            add(r, -np.inf, 0)
        self.base_cons = cons
        self.priority_rows = priority_rows

    # ------------------------------------------------------------------ solve
    def solve(self, obj, eps=None, extra=None):
        """One MILP. eps = dict(coverage, time, gap) epsilon constraints."""
        cons = list(self.base_cons)
        if eps:
            if eps.get("coverage") is not None:
                r = -self.c_cov.copy()
                cons.append(LinearConstraint(r.reshape(1, -1), -np.inf,
                                             -eps["coverage"]))
            if eps.get("time") is not None:
                cons.append(LinearConstraint(self.c_time.reshape(1, -1),
                                             -np.inf, eps["time"]))
            if eps.get("gap") is not None:
                r = np.zeros(self.nvar)
                r[self.i_cmax] = 1; r[self.i_cmin] = -1
                cons.append(LinearConstraint(r.reshape(1, -1), -np.inf,
                                             eps["gap"]))
        if extra:
            cons.extend(extra)
        res = milp(c=obj, constraints=cons, integrality=self.integrality,
                   bounds=self.bounds,
                   options=dict(time_limit=C.MILP_TIME_LIMIT, mip_rel_gap=1e-4,
                                presolve=False))  # HiGHS presolve misreports
        # infeasible on integer-only objectives at this size
        return res

    def unpack(self, res):
        z = res.x
        return dict(
            n_pub=np.rint(z[self.i_np]).astype(int),
            n_pri=np.rint(z[self.i_nv]).astype(int),
            n_on=np.rint(z[self.i_no]).astype(int),
            a_st=np.rint(z[self.i_ast]).astype(int),
            a_on=np.rint(z[self.i_aon]).astype(int),
            x=z[self.i_xst].copy(), x_on=z[self.i_xon].copy(),
            u=z[self.i_u].copy(),
            cost=float(self.c_cost @ z),
            coverage=float(self.c_cov @ z),
            time=float(self.c_time @ z),
            gap=float(z[self.i_cmax] - z[self.i_cmin]),
        )

    # ------------------------------------------------------------ anchors
    def anchors(self):
        out = {}
        res = self.solve(self.c_cost)
        out["min_cost"] = self.unpack(res)
        res = self.solve(-self.c_cov)
        out["max_coverage"] = self.unpack(res)
        res = self.solve(self.c_time)
        out["min_time"] = self.unpack(res)
        r = np.zeros(self.nvar)
        r[self.i_cmax] = 1; r[self.i_cmin] = -1
        res = self.solve(r)
        out["min_gap"] = self.unpack(res)
        return out

    # ---------------------------------------------------------- frontier
    def frontier(self, anchors):
        """Epsilon-constraint sweep producing candidate solutions."""
        cov_lo = anchors["min_cost"]["coverage"]
        cov_hi = anchors["max_coverage"]["coverage"]
        t_lo = anchors["min_time"]["time"]
        t_hi = anchors["min_cost"]["time"]
        cov_grid = np.linspace(cov_lo + 0.02, cov_hi, C.EPS_COV_STEPS)
        time_grid = np.linspace(t_lo, min(t_lo + 0.6 * (t_hi - t_lo), t_hi),
                                C.EPS_TIME_STEPS)
        rows, infeasible = [], 0
        for eg in C.EPS_GAP_LEVELS:
            for ec in cov_grid:
                for et in time_grid:
                    eps = dict(coverage=ec, time=et, gap=eg)
                    res = self.solve(self.c_cost, eps=eps)
                    if not res.success:
                        infeasible += 1
                        continue
                    d = self.unpack(res)
                    d.update(eps_coverage=ec, eps_time=et, eps_gap=eg)
                    rows.append(d)
        return rows, infeasible


def dominates(a, b):
    """a dominates b in (coverage up, time down, cost down, gap down)."""
    ge = (a["coverage"] >= b["coverage"] - 1e-6 and
          a["time"] <= b["time"] + 1e-6 and
          a["cost"] <= b["cost"] + 1e-6 and
          a["gap"] <= b["gap"] + 1e-6)
    gt = (a["coverage"] > b["coverage"] + 1e-5 or
          a["time"] < b["time"] - 1e-5 or
          a["cost"] < b["cost"] - 1e-5 or
          a["gap"] < b["gap"] - 1e-5)
    return ge and gt


def pareto_filter(rows):
    """Keep strictly non-dominated solutions, deduped by stage-1 config."""
    keep = []
    for i, a in enumerate(rows):
        if not any(dominates(b, a) for j, b in enumerate(rows) if j != i):
            keep.append(a)
    dedup, seen = [], set()
    for d in sorted(keep, key=lambda r: (-r["coverage"], r["cost"])):
        key = (tuple(d["n_pub"]), tuple(d["n_pri"]), tuple(d["n_on"]),
               round(d["coverage"], 3), round(d["time"], 2),
               round(d["cost"], 2), round(d["gap"], 3))
        if key in seen:
            continue
        seen.add(key)
        dedup.append(d)
    return dedup
