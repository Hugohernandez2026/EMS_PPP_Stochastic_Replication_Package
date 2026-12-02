"""Export all result tables to CSV plus a single Excel workbook."""
import numpy as np
import pandas as pd

import config as C


def frontier_to_df(front):
    rows = []
    for k, d in enumerate(front):
        rows.append(dict(
            id=k + 1, coverage=round(d["coverage"], 4), time=round(d["time"], 3),
            cost=round(d["cost"], 2), gap=round(d["gap"], 4),
            n_pub=";".join(map(str, d["n_pub"])),
            n_pri=";".join(map(str, d["n_pri"])),
            n_on=";".join(map(str, d["n_on"])),
            a_st_mean=round(float(d["a_st"].mean()), 2),
            a_on_mean=round(float(d["a_on"].mean()), 2),
            a_st_peak=int(d["a_st"][2].sum()),
        ))
    return pd.DataFrame(rows)


def anchors_to_df(anchors):
    rows = []
    for k, d in anchors.items():
        rows.append(dict(anchor=k, coverage=round(d["coverage"], 4),
                         time=round(d["time"], 3), cost=round(d["cost"], 2),
                         gap=round(d["gap"], 4),
                         n_pub=";".join(map(str, d["n_pub"])),
                         n_pri=";".join(map(str, d["n_pri"])),
                         n_on=";".join(map(str, d["n_on"]))))
    return pd.DataFrame(rows)


def export_all(inst, front, rank_df, win_share, comp_df, sim_df, sens_df,
               anchors, summary):
    fd = frontier_to_df(front)
    fd.to_csv(C.OUT_DIR / "frontier.csv", index=False)
    anchors_to_df(anchors).to_csv(C.OUT_DIR / "anchors.csv", index=False)
    rank_df.to_csv(C.OUT_DIR / "topsis_ranking.csv", index=False)
    comp_df.to_csv(C.OUT_DIR / "comparators.csv", index=False)
    sim_df.to_csv(C.OUT_DIR / "des_validation.csv", index=False)
    sens_df.to_csv(C.OUT_DIR / "sensitivity.csv", index=False)
    inst["scen"].to_csv(C.OUT_DIR / "scenario_table.csv", index=False)
    pd.DataFrame({"frontier_index": range(len(win_share)),
                  "win_share": win_share}).to_csv(
        C.OUT_DIR / "topsis_win_shares.csv", index=False)

    with pd.ExcelWriter(C.TAB_DIR / "EMS_stochastic_tables.xlsx",
                        engine="openpyxl") as xw:
        inst["scen"].to_excel(xw, sheet_name="T3_scenarios", index=False)
        pd.read_csv(C.DATA_DIR / "contract_parameters.csv").to_excel(
            xw, sheet_name="T2_parameters", index=False)
        anchors_to_df(anchors).to_excel(xw, sheet_name="T4_anchors", index=False)
        fd.to_excel(xw, sheet_name="T5_frontier", index=False)
        comp_df.to_excel(xw, sheet_name="T7_comparators", index=False)
        sim_df.to_excel(xw, sheet_name="T8_des_validation", index=False)
        sens_df.to_excel(xw, sheet_name="T9_sensitivity", index=False)
        rank_df.to_excel(xw, sheet_name="T10_topsis", index=False)
    print("tables exported: outputs/*.csv + tables/EMS_stochastic_tables.xlsx")
