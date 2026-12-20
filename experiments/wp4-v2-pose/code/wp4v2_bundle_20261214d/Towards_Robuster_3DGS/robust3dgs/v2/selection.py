"""Screening selection rule (plan §3.4, DECISIONS R4, R5, D24 … D26) -> candidate.json.  No GPU, pure Python.

    python -m robust3dgs.v2.selection --out-root <OUT> --cache-index <OUT>/match_cache/index.json --out candidate.json

Inputs per (method, core condition) of fr1 k0: P11 PSNR run mean, ATE (cm, SE(3)), mean rotation error (deg), own-region
depth coverage under the P00 cameras (fraction), training wall time (s) -- read from ``<run>/eval_v2/val_summary.json``
and ``<run>/run_meta.json``; for E methods the first build time of the fr1 shared match cache.  ``decide`` works on that
table alone (unit-tested on constructed data, ties included).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from typing import Dict, List

CORE = ["clean", "rot", "trans", "scale", "yaw"]
COND_FR1 = {"clean": ("fr1_clean", "fr1_clean"), "rot": ("fr1_pose_rot_7p34deg", "fr1_pose_rot_7p34deg_k0"),
            "trans": ("fr1_pose_trans_7p46cm", "fr1_pose_trans_7p46cm_k0"),
            "scale": ("fr1_drift_scale_1p62pct", "fr1_drift_scale_1p62pct"), "yaw": ("fr1_drift_yaw_0p165degpm", "fr1_drift_yaw_0p165degpm")}
ORDER = ["L", "S", "D", "HE", "LE", "SE", "DE"]
PSNR_DROP, PSNR_DROP_CLEAN, ATE_TRANS_UP, COV_DROP_PP, ATE_ROT_GAIN, NEAR_BEST = 0.2, 0.1, 0.2, 1.0, 0.2, 0.2


def has_e(m: str) -> bool:
    return m.endswith("E")


def decide(tab: Dict[str, Dict[str, Dict[str, float]]], cache_first_build_s: float) -> Dict:
    """tab[method][cond] = {p11, ate, rot_mean, cov, train_s}; methods H and the 7 candidates, conditions CORE.
    Returns every intermediate value and the decision (rules 1-2 of §3.4)."""
    H = tab["H"]
    out = {"rule1": {}, "rule2": {}, "candidates": ORDER}
    pass1 = []
    for m in ORDER:
        X = tab[m]
        r = {}
        for c in CORE:
            d = X[c]["p11"] - H[c]["p11"]
            lim = -PSNR_DROP_CLEAN if c == "clean" else -PSNR_DROP
            r["p11_%s" % c] = {"diff_db": d, "limit": lim, "ok": d >= lim}
            dc = 100.0 * (X[c]["cov"] - H[c]["cov"])
            r["cov_%s" % c] = {"diff_pp": dc, "limit": -COV_DROP_PP, "ok": dc >= -COV_DROP_PP}
        da = X["trans"]["ate"] - H["trans"]["ate"]
        r["ate_trans"] = {"diff_cm": da, "limit": ATE_TRANS_UP, "ok": da <= ATE_TRANS_UP}
        r["pass"] = all(v["ok"] for k, v in r.items() if isinstance(v, dict))
        out["rule1"][m] = r
        if r["pass"]:
            pass1.append(m)
    pass2 = []
    for m in pass1:
        X = tab[m]
        a_ok = X["rot"]["ate"] <= H["rot"]["ate"] - ATE_ROT_GAIN
        r_ok = X["rot"]["rot_mean"] <= H["rot"]["rot_mean"]
        M = 0.5 * (X["rot"]["ate"] + X["yaw"]["ate"])
        cost = (cache_first_build_s if has_e(m) else 0.0) + sum(X[c]["train_s"] for c in CORE) / len(CORE)
        out["rule2"][m] = {"ate_rot": X["rot"]["ate"], "ate_rot_H": H["rot"]["ate"], "ate_rot_ok": a_ok,
                           "rot_mean_rot": X["rot"]["rot_mean"], "rot_mean_rot_H": H["rot"]["rot_mean"], "rot_ok": r_ok,
                           "M": M, "cost_s": cost, "pass": a_ok and r_ok}
        if a_ok and r_ok:
            pass2.append(m)
    if not pass2:
        why = "no method passes rule 1" if not pass1 else "no method that passes rule 1 also passes rule 2"
        out.update({"decision": "keep H", "candidate": None, "reason": why})
        return out
    best = min(out["rule2"][m]["M"] for m in pass2)
    T = [m for m in pass2 if out["rule2"][m]["M"] - best < NEAR_BEST]
    key = lambda m: (round(out["rule2"][m]["cost_s"]), out["rule2"][m]["M"], ORDER.index(m))
    choice = sorted(T, key=key)[0]
    out.update({"best_M": best, "set_T": T, "tie_key": "(cost rounded to whole s, M, fixed order L,S,D,HE,LE,SE,DE)",
                "decision": "candidate", "candidate": choice, "candidate_has_E": has_e(choice),
                "candidate_noE": choice[:-1] if has_e(choice) else choice})
    out["pairing_runs_needed"] = bool(has_e(choice) and choice[:-1] != "H")
    return out


def sha(p) -> str:
    with open(p, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def gather(out_root: str, cache_index: str):
    tab, files = {}, {}
    for m in ["H"] + ORDER:
        tab[m] = {}
        for c in CORE:
            base, folder = COND_FR1[c]
            rid = "%s_k0_%s" % (base, m)
            rd = os.path.join(out_root, "fr1", "runs", rid)
            sp, mp = os.path.join(rd, "eval_v2", "val_summary.json"), os.path.join(rd, "run_meta.json")
            s, meta = json.load(open(sp)), json.load(open(mp))
            if not s.get("checks_pass"):
                raise SystemExit("%s: scorer checks did not pass" % rid)
            tab[m][c] = {"p11": s["P11"]["psnr"], "ate": s["trajectory"]["ate_cm"], "rot_mean": s["trajectory"]["rot_err_mean_deg"],
                         "cov": s["coverage_P00"], "train_s": float(meta["train_wall_s"])}
            files[rid] = {"val_summary.json": sha(sp), "run_meta.json": sha(mp)}
    idx = json.load(open(cache_index))
    keys = {idx["conditions"][COND_FR1[c][1]]["key"] for c in CORE}
    if len(keys) != 1:
        raise SystemExit("fr1 core conditions do not share one match cache: %s" % keys)
    first = float(idx["conditions"][COND_FR1["rot"][1]]["first_build_time_s"])
    return tab, files, first, keys.pop()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out-root", required=True)
    ap.add_argument("--cache-index", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    tab, files, first, key = gather(a.out_root, a.cache_index)
    res = decide(tab, first)
    doc = {"rule": "plan §3.4 (frozen §5.3 values)", "inputs": tab, "input_files_sha256": files,
           "fr1_cache_key": key, "fr1_cache_first_build_s": first, "result": res}
    with open(a.out, "w") as fh:
        json.dump(doc, fh, indent=1)
    print("decision: %s %s" % (res["decision"], res.get("candidate") or res.get("reason")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
