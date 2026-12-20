"""Cross-scene confirmation verdict (plan §3.5, DECISIONS R3, D17, D27, D28) -> verdict.json.  No GPU.

    python -m robust3dgs.v2.confirm --out-root <OUT> --candidate candidate.json --cache-index <index.json> --out verdict.json

``verdict`` works on a table alone (unit-tested): tab[scene][k][cond][method] = {p11, p01, ate, rot_mean, cov, train_s,
depth (path of val_depth_P00.npz)} for methods fixed, H, CAND (and CAND-noE when paired).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from typing import Dict

import numpy as np

CONDS = {"fr1": {"clean": "fr1_clean", "rot": "fr1_pose_rot_7p34deg", "trans": "fr1_pose_trans_7p46cm",
                 "scale": "fr1_drift_scale_1p62pct", "yaw": "fr1_drift_yaw_0p165degpm", "exposure": "fr1_exposure_1p27ev"},
         "fr3": {"clean": "fr3_clean", "rot": "fr3_pose_rot_4p44deg", "trans": "fr3_pose_trans_12p6cm",
                 "scale": "fr3_drift_scale_1p15pct", "yaw": "fr3_drift_yaw_0p0981degpm", "exposure": "fr3_exposure_1p19ev"}}
SEEDS = (1, 2)
TRANS_ERR = ("trans", "scale", "yaw")
HIGH_COST = 0.20


def verdict(tab: Dict, cache_first_build_s: Dict[str, float], common_depth=None) -> Dict:
    pairs = {}
    ok_all = True
    for sc in ("fr1", "fr3"):
        for k in SEEDS:
            t = tab[sc][k]
            d_rot = t["rot"]["CAND"]["ate"] - t["rot"]["H"]["ate"]
            d_tr = t["trans"]["CAND"]["ate"] - t["trans"]["H"]["ate"]
            d_ex = t["exposure"]["CAND"]["p11"] - t["exposure"]["H"]["p11"]
            p = {"ate_rot_diff_cm": d_rot, "ate_rot_ok": d_rot <= -0.2, "ate_trans_diff_cm": d_tr, "ate_trans_ok": d_tr <= 0.2,
                 "p11_exposure_diff_db": d_ex, "p11_exposure_ok": d_ex >= -0.2}
            p["pass"] = p["ate_rot_ok"] and p["ate_trans_ok"] and p["p11_exposure_ok"]
            p["paired"] = {c: {"cand_minus_H": {m: t[c]["CAND"][m] - t[c]["H"][m] for m in ("p11", "p01", "ate", "rot_mean", "cov")},
                               "cand_minus_fixed": {m: t[c]["CAND"][m] - t[c]["fixed"][m] for m in ("p11", "p01", "ate", "rot_mean", "cov")}}
                           for c in CONDS[sc]}
            claims = {}
            for c in TRANS_ERR:
                cd = common_depth(sc, k, c) if common_depth else None
                claims[c] = {"ate_lower_than_fixed": t[c]["CAND"]["ate"] < t[c]["fixed"]["ate"],
                             "cov_not_lower_than_fixed": t[c]["CAND"]["cov"] >= t[c]["fixed"]["cov"],
                             "common_depth": cd,
                             "mae_not_worse_than_fixed": None if cd is None or not np.isfinite(cd["mae_a"]) else cd["mae_a"] <= cd["mae_b"]}
                claims[c]["improves_trajectory_and_map"] = bool(claims[c]["ate_lower_than_fixed"] and claims[c]["cov_not_lower_than_fixed"]
                                                                and claims[c]["mae_not_worse_than_fixed"])
            p["claims_rule4"] = claims
            pairs["%s_k%d" % (sc, k)] = p
            ok_all = ok_all and p["pass"]
    cost = {}
    for sc in ("fr1", "fr3"):
        cand = [tab[sc][k][c]["CAND"]["train_s"] for k in SEEDS for c in CONDS[sc]]
        h = [tab[sc][k][c]["H"]["train_s"] for k in SEEDS for c in CONDS[sc]]
        ratio = (cache_first_build_s.get(sc, 0.0) + float(np.mean(cand))) / float(np.mean(h)) - 1.0
        cost[sc] = {"cache_first_build_s": cache_first_build_s.get(sc, 0.0), "mean_cand_train_s": float(np.mean(cand)),
                    "mean_H_train_s": float(np.mean(h)), "relative_extra": ratio, "high": ratio > HIGH_COST}
    return {"pairs": pairs, "confirmed": ok_all, "failing_pairs": [k for k, v in pairs.items() if not v["pass"]],
            "cost": cost, "high_cost_control": any(v["high"] for v in cost.values())}


def gather(out_root: str, cand: str):
    tab = {}
    for sc, conds in CONDS.items():
        tab[sc] = {}
        for k in SEEDS:
            tab[sc][k] = {}
            for c, base in conds.items():
                tab[sc][k][c] = {}
                for role, m in (("fixed", "fixed"), ("H", "H"), ("CAND", cand)):
                    rd = os.path.join(out_root, sc, "runs", "%s_k%d_%s" % (base, k, m))
                    s = json.load(open(os.path.join(rd, "eval_v2", "val_summary.json")))
                    meta = json.load(open(os.path.join(rd, "run_meta.json")))
                    if not s.get("checks_pass"):
                        raise SystemExit("%s: scorer checks did not pass" % rd)
                    tab[sc][k][c][role] = {"p11": s["P11"]["psnr"], "p01": s["P01"]["psnr"], "ate": s["trajectory"]["ate_cm"],
                                           "rot_mean": s["trajectory"]["rot_err_mean_deg"], "cov": s["coverage_P00"],
                                           "train_s": float(meta["train_wall_s"]), "depth": os.path.join(rd, "eval_v2", "val_depth_P00.npz")}
    return tab


def main(argv=None) -> int:
    from robust3dgs.v2.geometry import common_support_depth

    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out-root", required=True)
    ap.add_argument("--candidate", required=True)
    ap.add_argument("--cache-index", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    c = json.load(open(a.candidate))["result"]
    if c.get("decision") != "candidate":
        raise SystemExit("no qualified candidate: no confirmation (plan §4.4)")
    tab = gather(a.out_root, c["candidate"])
    idx = json.load(open(a.cache_index))
    first = {}
    if c["candidate_has_E"]:
        for sc in ("fr1", "fr3"):
            first[sc] = float(idx["conditions"][CONDS[sc]["rot"] + "_k1"]["first_build_time_s"])

    def cd(sc, k, cond):
        A = np.load(tab[sc][k][cond]["CAND"]["depth"])
        B = np.load(tab[sc][k][cond]["fixed"]["depth"])
        return common_support_depth(A["abs_err_m"], A["support"], B["abs_err_m"], B["support"])

    res = verdict(tab, first, cd)
    with open(a.out, "w") as fh:
        json.dump({"candidate": c["candidate"], "result": res}, fh, indent=1, default=str)
    print("confirmed: %s; failing pairs %s; high-cost %s" % (res["confirmed"], res["failing_pairs"], res["high_cost_control"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
