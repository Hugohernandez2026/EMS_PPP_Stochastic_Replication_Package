"""TOPSIS ranking of the non-dominated frontier under institutional weight
profiles, plus Dirichlet robustness of the recommendation."""
import numpy as np
import pandas as pd

import config as C

CRITERIA = ["coverage", "time", "cost", "gap"]
BENEFIT = {"coverage": True, "time": False, "cost": False, "gap": False}


def topsis(frontier, weights):
    """weights: dict over CRITERIA. Returns closeness per solution."""
    X = np.array([[r[c] for c in CRITERIA] for r in frontier], dtype=float)
    # vector normalisation
    norm = np.sqrt((X ** 2).sum(axis=0))
    norm[norm == 0] = 1
    V = X / norm
    W = np.array([weights[c] for c in CRITERIA], dtype=float)
    Vw = V * W
    ideal_best = np.array([Vw[:, k].max() if BENEFIT[c] else Vw[:, k].min()
                           for k, c in enumerate(CRITERIA)])
    ideal_worst = np.array([Vw[:, k].min() if BENEFIT[c] else Vw[:, k].max()
                            for k, c in enumerate(CRITERIA)])
    d_best = np.sqrt(((Vw - ideal_best) ** 2).sum(axis=1))
    d_worst = np.sqrt(((Vw - ideal_worst) ** 2).sum(axis=1))
    return d_worst / np.maximum(d_best + d_worst, 1e-12)


def rank_frontier(frontier):
    """Rank under all declared profiles; return DataFrame and the central
    recommendation. Also run Dirichlet robustness on the win shares."""
    rows = []
    closeness = {}
    for prof, w in C.WEIGHT_PROFILES.items():
        cl = topsis(frontier, w)
        closeness[prof] = cl
        order = np.argsort(-cl)
        for rank, idx in enumerate(order[:5], start=1):
            r = frontier[idx]
            rows.append(dict(profile=prof, rank=rank, index=idx,
                             coverage=r["coverage"], time=r["time"],
                             cost=r["cost"], gap=r["gap"], closeness=cl[idx],
                             n_pub=";".join(map(str, r["n_pub"])),
                             n_pri=";".join(map(str, r["n_pri"]))))
    # Dirichlet robustness: sample weight vectors, record which frontier
    # point ranks first under each profile-mixture
    rng = np.random.default_rng(C.SEED + 1)
    base = np.array([C.WEIGHT_PROFILES["central"][c] for c in CRITERIA])
    eff = np.array([C.WEIGHT_PROFILES["efficiency"][c] for c in CRITERIA])
    eq = np.array([C.WEIGHT_PROFILES["equity"][c] for c in CRITERIA])
    U = np.array([[r[c] for c in CRITERIA] for r in frontier], dtype=float)
    wins = np.zeros(len(frontier))
    for _ in range(C.DIRICHLET_SAMPLES):
        alpha = rng.dirichlet(np.ones(3))
        w = alpha[0] * base + alpha[1] * eff + alpha[2] * eq
        cl = topsis(frontier, dict(zip(CRITERIA, w)))
        wins[int(np.argmax(cl))] += 1
    win_share = wins / wins.sum()
    return pd.DataFrame(rows), win_share
