"""s07: experiment-2 k4/k5 trigger (EXPERIMENT_PLAN §5.4, DECISIONS N14), primary computation.

    python s07_trigger.py            -> outputs/exp2/trigger.json ; exit 0 (computed), 3 (an input missing / not finite)

Rule (frozen, N14): on k3, for each scene, Delta_scene = mean over {Rotation L5, Translation L5, Mixed} of the paired
difference CL - CF in unaligned centre RMSE **excluding the first frame** (cm, training cameras, val-stage scoring).
Trigger = sign(Delta_fr1) = sign(Delta_fr3) != 0  -> train k4/k5 (28 runs).
Source of the numbers: <run>/eval_v3/val_summary.json  trajectory.centre_rmse_cm_frames_1_on (written by score_v3 run
from delivery/cameras_final.npz vs the scene's G_train).  An independent recomputation is s07_trigger_check.py.
Pure python + json (no bundle needed).
"""
import json
import math
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import s07_runs as RL  # noqa: E402

OUT = Path("/home/ryan/ws/vamr/wp4v3/outputs")


def sgn(x):
    return 0 if x == 0 else (1 if x > 0 else -1)


def main():
    res = {"rule": "DECISIONS N14 / EXPERIMENT_PLAN §5.4: Delta_scene = mean over {rot, trans, mixed} of (CL - CF) unaligned "
                   "centre RMSE excluding the first frame (cm), k3; trigger = sign(Delta_fr1) = sign(Delta_fr3) != 0",
           "source": "eval_v3/val_summary.json trajectory.centre_rmse_cm_frames_1_on", "code": "scripts/s07_trigger.py",
           "per_scene": {}}
    ok = True
    for s in RL.SCENES:
        rows = []
        for ck in RL.NOISY:
            cf, cl = RL.run_id(s, ck, 3, "cf"), RL.run_id(s, ck, 3, "cl")
            v = {}
            for lab, rid in (("cf", cf), ("cl", cl)):
                p = OUT / s / "runs" / rid / "eval_v3" / "val_summary.json"
                try:
                    d = json.load(open(p))
                    x = d["trajectory"]["centre_rmse_cm_frames_1_on"]
                    if not d.get("checks_pass") or x is None or not math.isfinite(x):
                        raise ValueError("not finite / checks failed")
                    v[lab] = x
                except Exception as e:  # noqa: BLE001
                    v[lab] = None
                    ok = False
                    res.setdefault("problems", []).append("%s: %r" % (p, e))
            d = (v["cl"] - v["cf"]) if None not in v.values() else None
            rows.append({"cond": ck, "cf_run": cf, "cl_run": cl, "cf_centre_rmse_cm_frames_1_on": v["cf"],
                         "cl_centre_rmse_cm_frames_1_on": v["cl"], "cl_minus_cf_cm": d})
        ds = [r["cl_minus_cf_cm"] for r in rows]
        delta = sum(ds) / len(ds) if None not in ds else None
        res["per_scene"][s] = {"pairs": rows, "delta_cm": delta, "sign": sgn(delta) if delta is not None else None}
    if not ok:
        res["trigger"] = None
        res["why"] = "an input is missing or not finite: the trigger is not computed (fails closed)"
    else:
        a, b = res["per_scene"]["fr1"]["sign"], res["per_scene"]["fr3"]["sign"]
        res["trigger"] = bool(a == b and a != 0)
        res["n_runs_if_triggered"] = 28
    res["time"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    (OUT / "exp2").mkdir(exist_ok=True)
    with open(OUT / "exp2" / "trigger.json", "w") as fh:
        json.dump(res, fh, indent=1, sort_keys=True)
    print("trigger: %s; Delta fr1 %s cm, fr3 %s cm" % (res["trigger"], res["per_scene"]["fr1"]["delta_cm"],
                                                       res["per_scene"]["fr3"]["delta_cm"]))
    return 0 if ok else 3


if __name__ == "__main__":
    sys.exit(main())
