"""post hoc exploration: the fifth version (real_errors_v5.py) WITHOUT the constant-rate drift model of Method B, so that nothing knows the form of the drift; every L5 drift input of the main
experiment and the real odometry (k4).  Poses only, CPU; the reference is read for the printed errors.  Inside WSL with the bundle environment:   without_drift_model.py <bundle> <processes>"""
import sys, os, json, glob
from multiprocessing import get_context
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import numpy as np
W = Path.home() / "wp4v4p"; OUT = W / "realdrift/noform"; NAME = {"fr1": "desk", "fr3": "office"}

def patched():
    import real_errors_v5 as R5
    from robust3dgs.v4p import heldout_decide as HD
    def mb(X, gap, loops):
        dec, Y, _ = HD.decide(X.copy(), gap, loops)
        return ("returns the input (drift model not used)", X.copy(), None) if dec == "corrects drift" else (dec, Y, None)
    old = R5.method_b
    return R5, old, mb

def one(a):
    import real_errors_test as RT, real_errors as RE
    RT.RO.half_turns(); R5, old, mb = patched(); E = RT.DT._errors
    if a.startswith("rgbd"):
        _, s = a.split(":"); name = NAME[s]; G, _ = RT.RO.load(RT.RO.folder(W / "odometry", name)); X = np.load(W / "odometry/odo" / (name + ".npz"), allow_pickle=False)["X"].astype(float)
        gap, loops = RT.measured(name, 4, True); share = RT.shares(name, 4, loops); run = "%s_rgbd_k4" % s
    else:
        d = Path(a); rec = json.loads((d / "solve_record.json").read_text()); s = rec["scene"]; P = W / "data/pkg" / s; run = d.name[:-4]
        X = np.load(P / rec["package_cell"] / "train/X.npz", allow_pickle=False)["X"].astype(float); G = np.load(P / (s + "_clean") / "train/X.npz", allow_pickle=False)["X"].astype(float)
        e = np.load(d / "edges_v4p.npz", allow_pickle=False); gap, loops = ([(int(i), int(j), Z) for (i, j), Z in zip(e[q + "_pairs"], e[q + "_Z"])] for q in ("gap", "loop"))
        c = RT.RO.folder(W / "odometry", NAME[s]); tr = json.loads((c / "pkg/transforms.json").read_text()); K = [tr[q] for q in ("fl_x", "fl_y", "cx", "cy")]
        z = np.load(W / "outputs/loop_cache_v4p" / rec["loop_cache_key"] / "loop_matches.npz", allow_pickle=False)
        share = [RE.explained(i, j, Z, *(z["%s_%d_%d" % (q, i, j)] for q in ("uvi", "uvj", "di", "dj")), K) for i, j, Z in loops]
    R5.method_b = mb; dec, _, V, g = R5.decide(X, gap, loops, share)
    R5.method_b = old; dec5, _, V5, _ = R5.decide(X, gap, loops, share)
    np.savez(OUT / (run + ".npz"), X=X, W=V, W5=V5)
    return {"run": run, "decision": dec, "own": bool(g["used"]), "before": g.get("before"), "after": g.get("after"), "input": E(X, G)[:2], "new": E(V, G)[:2], "v5": E(V5, G)[:2], "v5_decision": dec5, "scope": g["scope"], "gross": g["gross_used"]}

if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    J = ["rgbd:fr1", "rgbd:fr3"] + [d for s, q in (("fr1", ("drift_yaw_0p683degpm", "drift_trans_8p37cm")), ("fr3", ("drift_yaw_0p406degpm", "drift_trans_13p6cm"))) for d in sorted(glob.glob(str(W / "outputs" / s / "traj/*_e1h"))) if any(v in d for v in q) and "blur" not in d and "exposure" not in d and os.path.exists(d + "/solve_record.json")]
    print(len(J), "inputs", flush=True); R = []
    with get_context("spawn").Pool(int(sys.argv[2])) as pool:
        for r in pool.imap_unordered(one, J, chunksize=1): R.append(r)
    (OUT / "noform.json").write_text(json.dumps(R, indent=1))
    for r in sorted(R, key=lambda r: r["run"]): print("%-78s input RMS %6.1f cm %5.2f | without the form %5.1f %5.2f (%s, own steps %s, loops %.2f to %.2f) | v5 %5.1f %5.2f (%s)" % (r["run"], *r["input"], *r["new"], r["decision"], r["own"], r["before"] or 0, r["after"] or 0, *r["v5"], r["v5_decision"]))
