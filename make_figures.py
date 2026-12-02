"""Manuscript figures. Each figure is written as PNG (300 dpi), TIFF and SVG
plus a source-data CSV (editable) under outputs/figures/."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.patches import Circle, FancyArrowPatch, FancyBboxPatch

import config as C

BLUE, RED, GREEN, ORANGE, GREY = ("#1f5fa8", "#b23a48", "#3a8a5f",
                                  "#d9822b", "#6b7280")
plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 9,
    "axes.edgecolor": "#333333", "axes.linewidth": 0.8,
    "axes.grid": True, "grid.color": "#d9d9d9", "grid.linewidth": 0.5,
    "figure.dpi": 300,
})

LABELS = {
    "C1_status_quo": "C1 Status quo", "C2_public_only": "C2 Public only",
    "C3_simple_rule": "C3 Simple rule", "C4_single_cost": "C4 Cost only",
    "C5_expected_value": "C5 Expected value", "C6_full_model": "C6 Full model",
}


def _save(fig, name, data_frames):
    for ext in ("png", "tiff", "svg"):
        fig.savefig(C.FIG_DIR / f"{name}.{ext}", dpi=300,
                    bbox_inches="tight", pad_inches=0.02)
    C.FIG_DIR.mkdir(exist_ok=True)
    (C.FIG_DIR / "data").mkdir(exist_ok=True)
    for fname, df in data_frames.items():
        df.to_csv(C.FIG_DIR / "data" / f"{name}_{fname}.csv", index=False)
    plt.close(fig)
    print(f"  figure {name} saved (png/tiff/svg + data)")


def fig1_framework():
    """Two-stage decision framework with contract components."""
    fig, ax = plt.subplots(figsize=(3.6, 4.9))
    ax.axis("off"); ax.set_xlim(0, 10); ax.set_ylim(-0.8, 15.1); ax.grid(False)

    def box(x, y, w, h, text, fc="#eaf1f9", ec=BLUE, fs=8.5, weight="normal"):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.08",
                                    fc=fc, ec=ec, lw=1.1))
        ax.text(x + w / 2, y + h / 2, text, ha="center", va="center",
                fontsize=fs, weight=weight, color="#111111")

    def arrow(x0, y0, x1, y1, style="-|>", color="#444444"):
        ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1), arrowstyle=style,
                                     mutation_scale=11, lw=1.0, color=color))

    box(0.7, 12.4, 8.6, 1.7, "Stage 1 - contract design (before scenarios known)\n"
        "public commitments $n^{pub}_j$ - stationed $n^{pri}_j$ - on-call $n^{on}_j$",
        fc="#dfe9f5", weight="bold")
    box(0.7, 9.6, 8.6, 1.7, "Uncertain scenario $\\omega$\n"
        "demand - availability - travel conditions", fc="#fdf1e3", ec=ORANGE)
    box(0.7, 7.2, 8.6, 1.5, "Probability $p_\\omega$ (declared, Table 3)",
        fc="#fdf1e3", ec=ORANGE)
    box(0.7, 4.6, 8.6, 1.7, "Stage 2 - recourse (per scenario)\n"
        "assignments $x_{ij\\omega}$ - uncovered $u_{i\\omega}$ - "
        "activations $a_{j\\omega}$", fc="#dfe9f5", weight="bold")
    box(0.7, 1.9, 8.6, 1.7, "Contract components\n"
        "capacity - activation - fees - territorial obligations",
        fc="#e7f3ea", ec=GREEN)
    box(0.7, -0.6, 8.6, 1.9, "Objectives\n"
        "F1 coverage up - F2 response time down\n"
        "F3 public cost down - F4 equity gap down",
        fc="#f7e9ec", ec=RED)
    arrow(5.0, 12.35, 5.0, 11.35)
    arrow(5.0, 9.55, 5.0, 8.75)
    arrow(5.0, 7.15, 5.0, 6.35)
    arrow(5.0, 4.55, 5.0, 3.65)
    arrow(5.0, 1.85, 5.0, 1.35)
    ax.text(5.0, 14.5, "Two-stage stochastic programme\n"
            "for public-private EMS cooperation", ha="center",
            fontsize=9, weight="bold")
    fig.tight_layout()
    _save(fig, "fig1_framework", {})


def fig2_case_scenarios(inst):
    """Zone layout with 8-min reach + demand profile with scenario anchors."""
    fig, axes = plt.subplots(2, 1, figsize=(3.6, 6.4))
    ax = axes[0]
    geo = pd.read_csv(C.DATA_DIR / "instance_zones.csv")
    reach = C.V_KMH * (C.THETA - C.TAU) / 60.0 / C.ETA_CIRCUIT
    for _, r in geo.iterrows():
        ax.add_patch(Circle((r.centroid_x_km, r.centroid_y_km), reach,
                            fc="#eaf1f9", ec=BLUE, lw=0.8, alpha=0.55))
        ax.plot(r.centroid_x_km, r.centroid_y_km, "s", color=BLUE, ms=7)
        ax.text(r.centroid_x_km, r.centroid_y_km - 0.28, r.zone, ha="center",
                fontsize=8, weight="bold")
        ax.text(r.centroid_x_km + 0.12, r.centroid_y_km + 0.22,
                f"{int(r.demand_share * 100)}%", fontsize=7, color=GREY)
    ax.set_xlim(-2.6, 11.6); ax.set_ylim(-2.4, 6.4); ax.set_aspect("equal")
    ax.set_xlabel("x (km)"); ax.set_ylabel("y (km)")
    ax.set_title("(a) Zone layout and 8-min reach of a base", fontsize=9)

    ax = axes[1]
    prof = pd.read_csv(C.DATA_DIR / "demand_profile.csv")
    ax.plot(prof.month, prof.incidents_with_injuries, "o-", color=BLUE,
            lw=1.2, ms=3.5)
    ax.axhline(C.D_LOW, color=GREEN, ls="--", lw=0.9)
    ax.axhline(C.D_PEAK, color=RED, ls="--", lw=0.9)
    ax.text(0.1, C.D_LOW + 6, "S1", color=GREEN, fontsize=8)
    ax.text(0.1, C.D_PEAK + 6, "S3/S4", color=RED, fontsize=8)
    ax.axhline(C.D_MEAN, color=ORANGE, ls=":", lw=0.9)
    ax.text(0.1, C.D_MEAN + 6, "S2/S5", color=ORANGE, fontsize=8)
    ax.set_ylabel("Incidents with injuries / month")
    ax.set_ylim(380, 640)
    ax.tick_params(axis="x", rotation=45)
    ax.set_title("(b) Monthly demand and scenario anchors", fontsize=9)
    fig.tight_layout()
    _save(fig, "fig2_case_scenarios",
          {"zones": geo, "demand": prof})


def fig3_frontier(front, rec):
    """Cost vs coverage frontier; colour = response time; marker = gap."""
    df = pd.DataFrame([dict(coverage=d["coverage"], cost=d["cost"],
                            time=d["time"], gap=d["gap"]) for d in front])
    fig, ax = plt.subplots(figsize=(4.8, 3.5))
    sc = ax.scatter(df.coverage, df.cost / 1.0, c=df.time, s=18 + 260 * df.gap,
                    cmap="viridis", edgecolor="#333333", linewidth=0.4,
                    alpha=0.95)
    ax.plot(rec["coverage"], rec["cost"], "*", color=RED, ms=20,
            markeredgecolor="#333333", label="TOPSIS-selected", zorder=5)
    ax.set_xlabel("Expected coverage"); ax.set_ylabel("Expected monthly cost (MCOP)")
    cb = fig.colorbar(sc, ax=ax, pad=0.02)
    cb.set_label("Expected response time (min)")
    ax.legend(loc="lower right", fontsize=8, frameon=True)
    ax.set_title("Non-dominated frontier of cooperation agreements", fontsize=9.5)
    fig.tight_layout()
    _save(fig, "fig3_frontier", {"frontier": df})


def fig4_comparators(comp_df):
    """Two panels: expected coverage and cost by comparator."""
    d = comp_df[comp_df["feasible"] == True].copy()  # noqa: E712
    order = ["C1_status_quo", "C2_public_only", "C3_simple_rule",
             "C4_single_cost", "C5_expected_value", "C6_full_model"]
    d["order"] = d["comparator"].map({c: k for k, c in enumerate(order)})
    d = d.sort_values("order")
    labels = [LABELS[c] for c in d["comparator"]]
    fig, axes = plt.subplots(2, 1, figsize=(3.6, 6.0))
    colors = [GREY, BLUE, GREEN, ORANGE, "#8a5fa8", RED][:len(d)]
    axes[0].bar(labels, d["coverage"], color=colors, edgecolor="#333333",
                lw=0.5)
    axes[0].set_ylabel("Expected coverage")
    axes[0].set_ylim(0, 1.0)
    axes[0].tick_params(axis="x", rotation=40, labelsize=7)
    axes[1].bar(labels, d["cost"], color=colors, edgecolor="#333333", lw=0.5)
    axes[1].set_ylabel("Expected monthly cost (MCOP)")
    axes[1].tick_params(axis="x", rotation=40, labelsize=7)
    for ax in axes:
        ax.grid(axis="x", visible=False)
    fig.tight_layout()
    _save(fig, "fig4_comparators", {"comparators": d})


def fig5_des_zones(sim_df):
    """Realised per-zone coverage in the peak scenario (DES)."""
    row = sim_df[(sim_df.scenario == "S3_peak")]
    zones = ["Z1", "Z2", "Z3", "Z4", "Z5", "Z6"]
    comps = ["C1_status_quo", "C3_simple_rule", "C5_expected_value",
             "C6_full_model"]
    fig, ax = plt.subplots(figsize=(4.8, 3.4))
    width = 0.2
    colors = [GREY, GREEN, "#8a5fa8", RED]
    for k, c in enumerate([x for x in comps
                           if (row.comparator == x).any()]):
        vals = [float(r.zone_coverage.split(";")[i])
                for _, r in row[row.comparator == c].iterrows()
                for i in range(len(zones))]
        xs = np.arange(len(zones)) + (k - 1.5) * width
        ax.bar(xs, vals, width=width, color=colors[k], label=LABELS[c],
               edgecolor="#333333", lw=0.4)
    ax.axhline(C.PRIORITY_COV_MIN, color="#333333", ls="--", lw=0.9)
    ax.text(5.45, C.PRIORITY_COV_MIN + 0.015, "contract floor", fontsize=7.5,
            ha="right")
    ax.set_xticks(np.arange(len(zones))); ax.set_xticklabels(zones)
    ax.set_ylabel("Realised coverage (peak scenario)")
    ax.set_ylim(0, 1.05)
    ax.legend(fontsize=7.5, ncol=2, frameon=True)
    ax.grid(axis="x", visible=False)
    fig.tight_layout()
    _save(fig, "fig5_des_zones", {"des_peak": row})


def fig6_sensitivity(sens_df):
    """Tornado: change in cost and coverage relative to the reference solve."""
    d = sens_df[sens_df.feasible == True].copy()  # noqa: E712
    ref = d[d.family == "reference"].iloc[0]
    d = d[d.family != "reference"].copy()
    d["dcost"] = d.cost - ref.cost
    d["dcov"] = d.coverage - ref.coverage
    d = d.sort_values("dcost")
    fig, axes = plt.subplots(2, 1, figsize=(3.6, 5.6), sharey=True)
    axes[0].barh(d.variation, d.dcost,
                 color=[RED if v > 0 else GREEN for v in d.dcost],
                 edgecolor="#333333", lw=0.4)
    axes[0].set_xlabel("$\\Delta$ cost (MCOP/month)")
    axes[0].axvline(0, color="#333333", lw=0.8)
    axes[1].barh(d.variation, d.dcov,
                 color=[RED if v < 0 else GREEN for v in d.dcov],
                 edgecolor="#333333", lw=0.4)
    axes[1].set_xlabel("$\\Delta$ expected coverage")
    axes[1].axvline(0, color="#333333", lw=0.8)
    for ax in axes:
        ax.grid(axis="y", visible=False)
        ax.tick_params(axis="y", labelsize=7.5)
    fig.tight_layout()
    _save(fig, "fig6_sensitivity", {"sensitivity": d})


def make_all(inst, front, rec, comp_df, sim_df, sens_df, anchors):
    print("figures:")
    fig1_framework()
    fig2_case_scenarios(inst)
    fig3_frontier(front, rec)
    fig4_comparators(comp_df)
    fig5_des_zones(sim_df)
    fig6_sensitivity(sens_df)
