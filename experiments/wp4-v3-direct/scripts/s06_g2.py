"""s06: gate G2 (DECISIONS K2 with JC2-JC4; EXPERIMENT_PLAN §5.2) on val, after all 84 3a runs and the trajectories.

    python s06_g2.py   -> wp4v3/outputs/g2.json   (exit 0; G2 true / false in the file)

D = {Clean, Rotation L5, Translation L5, Mixed}, D' = D \\ {Clean}.  Per scene "per-scene criterion" = all 3 pairs (k3-k5)
have the stated sign and the scene median reaches the magnitude.
(1a) c in D: per-scene criterion of "Robust - Frozen PSNR(U) > 0, >= 0.3 dB" met in neither fr1 nor fr3 (JC3).
(1b) c in D': "Robust(c) - Robust(Clean) unaligned centre RMSE > 0, >= 0.3 cm" (paired by seed) is 成立 by the full §5.2
     rule: all 6 pairs > 0 and each scene median >= 0.3 cm (JC4).
D* = {c : (1a) or (1b)}.
(2a) c, in both scenes (pooled over k3-k5 Robust trajectories of c): median accepted-edge error > 1 cm or > 0.5 deg, or
     rejected candidate edges > 10 % of candidates, or fallback frames > 5 % of n_train (summed over seeds).
(2b) c: Uniform - Robust unaligned centre RMSE is 成立 by §5.2 in either direction (all 6 one strict sign, each scene
     median |.| >= 0.3 cm).
G2 = D* != {} and exists c in D*: (2a) and (2b).  Also written (for the orchestrator's O3, no decision here): D* without
Clean and whether G2 holds through a condition other than Clean.
Inputs: runs' eval_v3/val_summary.json (U PSNR) and val_record.json (delivered-camera centre RMSE); trajectories'
eval_v3/edges.json (R9, scorer-side) and traj_metrics.json; every input file's sha256 is listed.
"""
from __future__ import annotations

import math
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import s06_runs as RL  # noqa: E402

from robust3dgs.v3 import proto as PR  # noqa: E402

WS = Path("/home/ryan/ws/vamr/wp4v3")
OUT = WS / "outputs"
D = ["clean", "rot", "trans", "mixed"]
THR_DB, THR_CM = 0.3, 0.3
EDGE_CM, EDGE_DEG, REJ_FRAC, FALLBACK_FRAC = 1.0, 0.5, 0.10, 0.05
INPUTS = {}


def load(p: Path):
    INPUTS[str(p)] = PR.sha256_file(p)
    return PR.read_json(p)


def run(scene, ck, k, m):
    return OUT / scene / "runs" / RL.run_id(scene, ck, k, m)


def traj(scene, ck, k, mode):
    return OUT / scene / "traj" / ("%s_k%d_%s" % (RL.base(scene, ck), k, mode))


def per_scene_crit(vals, sign, thr):
    """all 3 pairs strictly of `sign` and the median reaches thr in that direction."""
    if len(vals) != 3 or not all(math.isfinite(v) for v in vals):
        return None
    return all(v * sign > 0 for v in vals) and float(np.median(vals)) * sign >= thr


def full_rule(per, thr):
    """§5.2 成立 over both scenes: returns (成立 bool, sign or None)."""
    vals = [v for s in RL.SCENES for v in per[s]]
    if len(vals) != 6 or not all(math.isfinite(v) for v in vals):
        return None, None
    for sign in (1, -1):
        if all(v * sign > 0 for v in vals):
            return all(float(np.median(per[s])) * sign >= thr for s in RL.SCENES), sign
    return False, None


def main():
    res = {"rule": "DECISIONS K2 (+ JC2-JC4), EXPERIMENT_PLAN §5.2", "conditions": {}}
    psnr, crm = {}, {}
    for s in RL.SCENES:
        for ck in D:
            for k in RL.KS:
                for m in ("robust", "frozen"):
                    psnr[(s, ck, k, m)] = load(run(s, ck, k, m) / "eval_v3" / "val_summary.json")["U"]["psnr"]
                crm[(s, ck, k)] = load(run(s, ck, k, "robust") / "eval_v3" / "val_record.json")["trajectory"]["all"]["centre_rmse_cm"]
    dstar = []
    for ck in D:
        c = {}
        # (1a)
        rf = {s: [psnr[(s, ck, k, "robust")] - psnr[(s, ck, k, "frozen")] for k in RL.KS] for s in RL.SCENES}
        crit = {s: per_scene_crit(rf[s], +1, THR_DB) for s in RL.SCENES}
        c["1a"] = {"robust_minus_frozen_psnr_db": rf, "medians": {s: float(np.median(rf[s])) for s in RL.SCENES},
                   "per_scene_criterion_met": crit, "holds": all(crit[s] is False for s in RL.SCENES)}
        # (1b)
        if ck != "clean":
            dc = {s: [crm[(s, ck, k)] - crm[(s, "clean", k)] for k in RL.KS] for s in RL.SCENES}
            ok, sign = full_rule(dc, THR_CM)
            c["1b"] = {"robust_c_minus_robust_clean_centre_rmse_cm": dc, "medians": {s: float(np.median(dc[s])) for s in RL.SCENES},
                       "holds": bool(ok) and sign == 1}
        else:
            c["1b"] = {"holds": False, "note": "(1b) applies to D' only"}
        c["condition_1"] = c["1a"]["holds"] or c["1b"]["holds"]
        if c["condition_1"]:
            dstar.append(ck)
        # (2a) per scene, pooled over k3-k5
        a2 = {}
        for s in RL.SCENES:
            te, re_, cand, acc, fb, ntr = [], [], 0, 0, 0.0, 0
            for k in RL.KS:
                e = load(traj(s, ck, k, "robust") / "eval_v3" / "edges.json")
                srec = load(traj(s, ck, k, "robust") / "solve_record.json")
                pe = e["per_edge"]
                if len(pe) != e["n_accepted"]:
                    raise SystemExit("per_edge length != n_accepted in %s" % traj(s, ck, k, "robust"))
                te += [x[2] for x in pe]
                re_ += [x[3] for x in pe]
                cand += e["n_candidate_edges"]
                acc += e["n_accepted"]
                n = srec["pose_graph"]["n_frames"]
                fb += e["fallback_fraction"] * n
                ntr += n
            mt, mr = float(np.median(te)), float(np.median(re_))
            rej = (cand - acc) / cand
            fbf = fb / ntr
            sub = {"edge_trans_median_gt_1cm": mt > EDGE_CM, "edge_rot_median_gt_0p5deg": mr > EDGE_DEG,
                   "rejected_gt_10pct": rej > REJ_FRAC, "fallback_gt_5pct": fbf > FALLBACK_FRAC}
            a2[s] = {"edge_trans_median_cm": mt, "edge_rot_median_deg": mr, "n_accepted_pooled": acc, "n_candidates_pooled": cand,
                     "rejected_fraction": rej, "fallback_frames": fb, "n_train_pooled": ntr, "fallback_fraction": fbf,
                     "sub": sub, "holds": any(sub.values())}
        c["2a"] = {"per_scene": a2, "holds": all(a2[s]["holds"] for s in RL.SCENES)}
        # (2b)
        ur = {}
        for s in RL.SCENES:
            ur[s] = []
            for k in RL.KS:
                u = load(traj(s, ck, k, "uniform") / "eval_v3" / "traj_metrics.json")["Y"]["all"]["centre_rmse_cm"]
                r = load(traj(s, ck, k, "robust") / "eval_v3" / "traj_metrics.json")["Y"]["all"]["centre_rmse_cm"]
                ur[s].append(u - r)
        ok, sign = full_rule(ur, THR_CM)
        c["2b"] = {"uniform_minus_robust_centre_rmse_cm": ur, "medians": {s: float(np.median(ur[s])) for s in RL.SCENES},
                   "sign": sign, "holds": bool(ok)}
        c["condition_2_here"] = c["2a"]["holds"] and c["2b"]["holds"]
        res["conditions"][ck] = c
    g2 = bool(dstar) and any(res["conditions"][c]["condition_2_here"] for c in dstar)
    nonclean = [c for c in dstar if c != "clean"]
    res.update({"D_star": dstar, "D_star_without_clean": nonclean,
                "conditions_in_D_star_with_2a_and_2b": [c for c in dstar if res["conditions"][c]["condition_2_here"]],
                "G2": g2, "G2_through_non_clean_condition": bool(nonclean) and any(res["conditions"][c]["condition_2_here"] for c in nonclean),
                "note_O3": "3b is decided by the orchestrator (O3: only if G2 and D* holds a condition other than Clean); not decided here",
                "inputs_sha256": INPUTS, "n_inputs": len(INPUTS), "code": "scripts/s06_g2.py",
                "code_sha256": PR.sha256_file(Path(__file__)), "time": time.strftime("%Y-%m-%dT%H:%M:%S%z")})
    PR.write_json(OUT / "g2.json", res)
    print("G2 = %s; D* = %s; with (2a)&(2b): %s; through non-Clean: %s" % (g2, dstar, res["conditions_in_D_star_with_2a_and_2b"],
                                                                       res["G2_through_non_clean_condition"]))
    for ck in D:
        c = res["conditions"][ck]
        print("  %s: 1a %s 1b %s | 2a %s 2b %s" % (ck, c["1a"]["holds"], c["1b"]["holds"], c["2a"]["holds"], c["2b"]["holds"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
