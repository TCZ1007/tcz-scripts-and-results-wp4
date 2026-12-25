"""post hoc exploration: the sixth version (real_errors_v6.py, drift_law.py), which reads from the recording how the error of the input grows, on the inputs of the main experiment.  Poses only,
CPU; the reference is read for the printed errors.  Inside WSL with the bundle environment:
    sixth_version_main.py <bundle> <processes> <laws.json> <folder> drift  [<filter>]    every L5 input with drift (with exposure and blur too) and the real odometry (k4); writes the poses
                                                                                      X (input), Y (before the drift step), W (sixth version), A (fifth version without its drift model)
    sixth_version_main.py <bundle> <processes> <laws.json> <folder> jitter [<filter>]    every input without drift: does the stored result of Method B stay as it is?
    sixth_version_main.py <bundle> <processes> <laws.json> <folder> lower  [<filter>]    the same for the inputs with drift of the levels 3 and 4 (which of them would be trained again)"""
import sys, os, json, glob
from multiprocessing import get_context
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import numpy as np
W = Path.home() / "wp4v4p"; NAME = {"fr1": "desk", "fr3": "office"}; L5 = {"fr1": ("drift_yaw_0p683degpm", "drift_trans_8p37cm"), "fr3": ("drift_yaw_0p406degpm", "drift_trans_13p6cm")}

def load(a):
    """scene, name, reference, input, measurements, share of the matches that each loop explains, middles of the matched points, stored result of Method B"""
    import real_errors_test as RT, real_errors as RE, drift_law as DL
    if a.startswith("rgbd"):
        import real_errors_v6_test as T6
        s = a[5:]; name = NAME[s]; G, _ = RT.RO.load(RT.RO.folder(W / "odometry", name)); gap, loops = RT.measured(name, 4, True)
        return s, s + "_rgbd_k4", G, T6.make(name, "rgbd", 4, G), gap, loops, RT.shares(name, 4, loops), T6.points(name, gap, loops), None
    d = Path(a); rec = json.loads((d / "solve_record.json").read_text()); s = rec["scene"]; P = W / "data/pkg" / s; arr = lambda f, k: np.load(f, allow_pickle=False)[k].astype(float)
    e = np.load(d / "edges_v4p.npz", allow_pickle=False); gap, loops = ([(int(i), int(j), Z) for (i, j), Z in zip(e[q + "_pairs"], e[q + "_Z"])] for q in ("gap", "loop"))
    tr = json.loads((RT.RO.folder(W / "odometry", NAME[s]) / "pkg/transforms.json").read_text()); K = [tr[q] for q in ("fl_x", "fl_y", "cx", "cy")]
    m, z = (np.load(W / "outputs" / f, allow_pickle=False) for f in ("match_cache_v3/%s/matches.npz" % rec["cache_key"], "loop_cache_v4p/%s/loop_matches.npz" % rec["loop_cache_key"]))
    share = [RE.explained(i, j, Z, *(z["%s_%d_%d" % (q, i, j)] for q in ("uvi", "uvj", "di", "dj")), K) for i, j, Z in loops]
    return s, d.name[:-4], arr(P / (s + "_clean") / "train/X.npz", "X"), arr(P / rec["package_cell"] / "train/X.npz", "X"), gap, loops, share, {**DL.middles(gap, m, K), **DL.middles(loops, z, K)}, arr(d / "Y.npz", "Y")

def one(q):
    import real_errors_test as RT, real_errors_v6 as R6, real_errors_v6_test as T6
    a, laws, out, mode = q; RT.RO.half_turns(); E = lambda P: [round(float(v), 4) for v in RT.DT._errors(P, G)[:2]]; s, run, G, X, gap, loops, share, points, B = load(a)
    law = json.loads(Path(laws).read_text())[NAME[s]]; dec, Y, V, g = R6.decide(X, gap, loops, share, points, [law["cm"], law["deg"]])
    r = {"run": run, "decision": dec, "used": bool(g["used"]), "input": E(X), "before": E(Y), "sixth": E(V), "evidence": [round(v["evidence"], 1) for v in g["read"]] if g.get("read") else None}
    if B is not None: r["B"] = E(B)
    if mode != "drift": r.update(same=bool(np.array_equal(B, V)), off=float(np.abs(B - V).max()), returned=bool(np.array_equal(X, V)), law=g.get("law"), measured_again=bool(g.get("again")))
    if mode == "lower": np.savez(Path(out) / (run + ".npz"), X=X, Y=Y, W=V)
    if mode != "drift": return r
    A = T6.again(X, gap, loops, share)[1]; np.savez(Path(out) / (run + ".npz"), X=X, Y=Y, W=V, A=A)
    keep = lambda v: [round(float(x), 4) for x in np.atleast_1d(v)] if not isinstance(v, (bool, str, type(None))) else v
    return {**r, "again": E(A), "law": g.get("law"), "read": g.get("read"), "measured_again": bool(g.get("again")), **{k: keep(g[k]) for k in ("still", "ratio", "share", "kappa", "jumps") if k in g}, "check": [keep(g.get(k, np.nan))[0] for k in ("before", "after")]}

if __name__ == "__main__":
    procs, laws, out, mode = sys.argv[2:6]; wanted = sys.argv[6].split(",") if len(sys.argv) > 6 else [""]; Path(out).mkdir(parents=True, exist_ok=True)
    J = ["rgbd:fr1", "rgbd:fr3"] if mode == "drift" else []
    for s in ("fr1", "fr3"):
        for d in sorted(glob.glob(str(W / "outputs" / s / "traj/*_e1h"))):
            kind = "jitter" if "drift" not in d else "drift" if any(v in d for v in L5[s]) else "lower"
            if os.path.exists(d + "/solve_record.json") and kind == mode: J.append(d)
    J = [j for j in J if any(v in j for v in wanted)]; print(len(J), "inputs", flush=True); R = []
    with get_context("spawn").Pool(int(procs)) as pool:
        for r in pool.imap_unordered(one, [(j, laws, out, mode) for j in J], chunksize=1): R.append(r)
    R.sort(key=lambda r: r["run"]); (Path(out) / (mode + ".json")).write_text(json.dumps(R, indent=1)); f = lambda r, k: "%5.1f %5.2f" % tuple(r[k]) if k in r else "    -    "
    if mode != "drift": print("%d of %d results are exactly those of Method B, largest difference %.2g; drift step used %d times, largest evidence %s" % (sum(r["same"] for r in R), len(R), max(r["off"] for r in R), sum(r["used"] for r in R), max(max(r["evidence"]) for r in R if r["evidence"])))
    if mode == "lower":
        for r in R: print("%-72s input %s | B %s | sixth %s | %s | evidence %s" % (r["run"], f(r, "input"), f(r, "B"), f(r, "sixth"), "same" if r["same"] else "input returned" if r["returned"] else "other poses", r["evidence"]))
    if mode == "drift":
        for r in R: print("%-72s input %s | B %s | again %s | sixth %s | evidence %s ratio %s check %s" % (r["run"], f(r, "input"), f(r, "B"), f(r, "again"), f(r, "sixth"), r["evidence"], r.get("ratio"), r["check"]))
