"""Discrete-event simulation of one operating month per scenario and comparator.

Validates whether the configurations selected by the strategic model still
perform when units are busy, calls queue for dispatch, and private providers
fail to release the contracted fleet (scenario S4). Pure-Python event loop;
no external simulation dependency.

Protocol per (comparator, scenario, replication):
  - arrivals per zone from a two-level diurnal profile consistent with the
    model's rush-hour design point (peak windows at phi x average, off-peak
    at the residual rate so that daily totals match the scenario demand);
  - public units preferred, activated private units as fallback, FIFO waiting
    queue matched on service completions, give-up after 10 min of waiting;
  - response time = wait + dispatch time + travel; covered if <= theta;
  - S4 applies per-unit availability draws (public alpha, private gamma).
"""
import heapq

import numpy as np

import config as C

GIVE_UP_WAIT = 10.0     # min a call may wait before abandoning (uncovered)


def _service_time(rng):
    cv = C.SIM_SERVICE_CV
    sigma = np.sqrt(np.log(1 + cv * cv))
    mu = np.log(C.S_HOURS) - sigma * sigma / 2
    return float(rng.lognormal(mu, sigma))


def _hourly_block_rates(inst, w):
    """Per-zone arrival rate per hour block (peak windows vs off-peak)."""
    lam_avg = inst["lam"][w] / C.PHI_RUSH        # 24h-average rate per zone
    peak_rate = inst["lam"][w]                    # rush-hour design point
    off_scalar = (24.0 * lam_avg.sum() - 6.0 * peak_rate.sum()) / 18.0
    off_rate = off_scalar / lam_avg.sum() * lam_avg
    return peak_rate, off_rate


def generate_calls(rng, inst, w, days):
    """Return sorted list of (time_h, zone) calls over the horizon."""
    peak_rate, off_rate = _hourly_block_rates(inst, w)
    calls = []
    for d in range(days):
        for h in range(24):
            peak = any(a <= h < b for a, b in C.SIM_PEAK_WINDOWS)
            rate = peak_rate if peak else off_rate
            n = rng.poisson(rate)                 # per-zone counts this hour
            for i, ni in enumerate(n):
                if ni:
                    ts = d * 24 + h + rng.random(ni)
                    calls.extend(zip(ts.tolist(), [i] * ni))
    calls.sort(key=lambda c: c[0])
    return calls


def simulate_month(inst, w, n_pub, a_st_quota, a_on_quota, alpha_pub,
                   gamma_pri, rng):
    """One replication. Returns dict of realised metrics.

    n_pub[j]       public units at base j (per-unit availability alpha_pub)
    a_st_quota[j]  stationed private units dispatchable at base j (availability
                   gamma, normal dispatch)
    a_on_quota[j]  on-call private units dispatchable at base j (availability
                   gamma, mobilisation time T_MOB added, last-resort only)
    """
    days = C.SIM_MONTH_DAYS
    horizon_end = days * 24.0
    calls = generate_calls(rng, inst, w, days)

    nB = inst["nB"]
    ttime = inst["ttime"][w]
    pub_units = [[rng.random() < alpha_pub for _ in range(n_pub[j])]
                 for j in range(nB)]
    st_units = [[rng.random() < gamma_pri for _ in range(a_st_quota[j])]
                for j in range(nB)]
    on_units = [[rng.random() < gamma_pri for _ in range(a_on_quota[j])]
                for j in range(nB)]
    busy_pub = [[None] * len(u) for u in pub_units]
    busy_st = [[None] * len(u) for u in st_units]
    busy_on = [[None] * len(u) for u in on_units]

    completions = []      # heap of (free_time, kind, j, k)
    waiting = []          # FIFO of [arrival_time, zone]
    stats = dict(served=0, uncovered=0, covered=0, resp_sum=0.0,
                 wait_sum=0.0, zone_served=np.zeros(inst["nZ"]),
                 zone_covered=np.zeros(inst["nZ"]), busy_pub_h=0.0,
                 busy_st_h=0.0, busy_on_h=0.0, priv_used_calls=0,
                 on_used_calls=0)

    def find_free(t, j, kind):
        units, busy = {"pub": (pub_units[j], busy_pub[j]),
                       "st": (st_units[j], busy_st[j]),
                       "on": (on_units[j], busy_on[j])}[kind]
        for k, alive in enumerate(units):
            if alive and (busy[k] is None or busy[k] <= t):
                return k
        return None

    def dispatch(t, zone, wait_extra=0.0):
        """Assign the zone's call to a free unit; returns success.

        Rule: among free units that can still meet the threshold given the
        accumulated wait (resp = wait + tau + tt <= theta), take the nearest;
        if none can cover, take the nearest eligible unit of any class
        (on-call units pay the mobilisation time T_MOB). Class priority is
        only a tie-break, mirroring the model's coverage-first assignment."""
        cands = []       # (total_time, kind, j, k, can_cover)
        for kind, quota, mob in (("pub", None, 0.0), ("st", a_st_quota, 0.0),
                                 ("on", a_on_quota, C.T_MOB)):
            for j in range(nB):
                tt = ttime[zone, j] + mob
                if tt > C.THETA_MAX:
                    continue
                if quota is not None and quota[j] <= 0:
                    continue
                k = find_free(t, j, kind)
                if k is not None:
                    cands.append((tt, kind, j, k,
                                  wait_extra + C.TAU + tt <= C.THETA))
        if not cands:
            return False
        covering = [c for c in cands if c[4]]
        best = min(covering or cands, key=lambda c: (c[0], 0 if c[1] == "pub"
                                                     else 1 if c[1] == "st"
                                                     else 2))
        tt, kind, j, k, _ = best
        st = _service_time(rng)
        busy = {"pub": busy_pub, "st": busy_st, "on": busy_on}[kind]
        busy[j][k] = t + st
        heapq.heappush(completions, (t + st, kind, j, k))
        resp = wait_extra + C.TAU + tt
        stats["served"] += 1
        stats["resp_sum"] += resp
        if resp <= C.THETA:
            stats["covered"] += 1
            stats["zone_covered"][zone] += 1
        stats["zone_served"][zone] += 1
        if kind in ("st", "on"):
            stats["priv_used_calls"] += 1
        if kind == "on":
            stats["on_used_calls"] += 1
        key = {"pub": "busy_pub_h", "st": "busy_st_h", "on": "busy_on_h"}[kind]
        stats[key] += st
        return True

    idx = 0
    while True:
        if idx >= len(calls) and not completions:
            for ta, zq in waiting:            # nobody left to serve them
                stats["uncovered"] += 1
            waiting.clear()
            break
        t_arr = calls[idx][0] if idx < len(calls) else np.inf
        t_cmp = completions[0][0] if completions else np.inf
        if t_arr <= t_cmp:
            t, zone = calls[idx]
            idx += 1
            if not dispatch(t, zone):
                waiting.append([t, zone])
                while waiting and t - waiting[0][0] > GIVE_UP_WAIT:
                    waiting.pop(0)
                    stats["uncovered"] += 1
        else:
            t, kind, j, k = heapq.heappop(completions)
            matched = False
            for qi, (ta, zq) in enumerate(waiting):
                mob = C.T_MOB if kind == "on" else 0.0
                if (ttime[zq, j] + mob <= C.THETA_MAX
                        and t - ta <= GIVE_UP_WAIT):
                    waiting.pop(qi)
                    st = _service_time(rng)
                    busy = {"pub": busy_pub, "st": busy_st, "on": busy_on}[kind]
                    busy[j][k] = t + st
                    heapq.heappush(completions, (t + st, kind, j, k))
                    resp = (t - ta) + C.TAU + ttime[zq, j] + mob
                    stats["served"] += 1
                    stats["resp_sum"] += resp
                    stats["wait_sum"] += t - ta
                    if resp <= C.THETA:
                        stats["covered"] += 1
                        stats["zone_covered"][zq] += 1
                    stats["zone_served"][zq] += 1
                    if kind in ("st", "on"):
                        stats["priv_used_calls"] += 1
                    if kind == "on":
                        stats["on_used_calls"] += 1
                    key = {"pub": "busy_pub_h", "st": "busy_st_h",
                           "on": "busy_on_h"}[kind]
                    stats[key] += st
                    matched = True
                    break
            if matched:
                continue
            while waiting:
                ta, zq = waiting[0]
                if t - ta > GIVE_UP_WAIT:
                    waiting.pop(0)
                    stats["uncovered"] += 1
                    continue
                if dispatch(t, zq, wait_extra=t - ta):
                    stats["wait_sum"] += t - ta
                    waiting.pop(0)
                else:
                    break
        if idx >= len(calls) and not completions and not waiting:
            break

    for ta, zq in waiting:
        stats["uncovered"] += 1

    denom = stats["zone_served"].sum() + stats["uncovered"]
    unit_hours_pub = sum(n_pub) * 24 * days * alpha_pub
    unit_hours_st = sum(a_st_quota) * 24 * days * gamma_pri
    unit_hours_on = sum(a_on_quota) * 24 * days * gamma_pri
    out = dict(
        coverage=stats["covered"] / max(denom, 1),
        mean_response=stats["resp_sum"] / max(stats["served"], 1),
        mean_wait=stats["wait_sum"] / max(stats["served"], 1),
        uncovered_share=stats["uncovered"] / max(denom, 1),
        zone_coverage=(stats["zone_covered"] /
                       np.maximum(stats["zone_served"], 1)),
        util_pub=stats["busy_pub_h"] / max(unit_hours_pub, 1),
        util_pri=stats["busy_st_h"] / max(unit_hours_st, 1),
        util_on=stats["busy_on_h"] / max(unit_hours_on, 1),
        priv_calls_share=stats["priv_used_calls"] / max(stats["served"], 1),
        on_calls_share=stats["on_used_calls"] / max(stats["served"], 1),
        total_calls=stats["served"] + stats["uncovered"],
    )
    return out


def run_comparator_simulations(inst, configs, reps=C.SIM_REPS):
    """configs: list of dicts(name, n_pub, a_st (nS,nB), a_on (nS,nB)).
    Availability per scenario is read from the scenario table."""
    rows = []
    scen = inst["scen"]
    for ci, cfg in enumerate(configs):
        for w, srow in scen.iterrows():
            alpha_pub = float(srow["alpha_public"])
            gamma_pri = float(srow["gamma_private"])
            ast = cfg["a_st"][w]
            aon = cfg["a_on"][w]
            agg = []
            for r in range(reps):
                rng = np.random.default_rng(C.SEED + 10007 * r + 331 * w
                                            + 97 * ci)
                res = simulate_month(inst, w, cfg["n_pub"], ast, aon,
                                     alpha_pub, gamma_pri, rng)
                agg.append(res)
            zone_cov = np.mean([a["zone_coverage"] for a in agg], axis=0)
            cov = np.array([a["coverage"] for a in agg])
            resp = np.array([a["mean_response"] for a in agg])
            rows.append(dict(
                comparator=cfg["name"], scenario=srow["scenario"],
                coverage=float(cov.mean()), coverage_sd=float(cov.std()),
                coverage_ci95=1.96 * float(cov.std()) / np.sqrt(reps),
                mean_response=float(resp.mean()),
                mean_response_sd=float(resp.std()),
                mean_wait=float(np.mean([a["mean_wait"] for a in agg])),
                uncovered_share=float(np.mean([a["uncovered_share"]
                                               for a in agg])),
                util_pub=float(np.mean([a["util_pub"] for a in agg])),
                util_pri=float(np.mean([a["util_pri"] for a in agg])),
                util_on=float(np.mean([a["util_on"] for a in agg])),
                priv_calls_share=float(np.mean([a["priv_calls_share"]
                                                for a in agg])),
                on_calls_share=float(np.mean([a["on_calls_share"]
                                              for a in agg])),
                zone_coverage=";".join(f"{v:.3f}" for v in zone_cov),
                reps=reps,
            ))
    return rows
