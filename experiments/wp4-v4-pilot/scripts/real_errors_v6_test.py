#!/usr/bin/env python3
"""Test of rule 23.40: a Method B that is not told the form of the drift, three versions side by side on recordings with known poses.  Trajectories only: CPU, no training, no rendering.
  B        Method B of the main experiment; it knows the form of WP2's heading drift (a constant rate per metre)
  again    the fifth version (real_errors_v5.py) without this drift model: what it corrects, it measures again from the images
  sixth    real_errors_v6.py: reads from the recording how the error of the input grows, and how far the input is to be trusted
Inside WSL with the bundle environment:
  python -I real_errors_v6_test.py <bundle> run  <processes> <laws.json> <jsonl> <versions> <inputs> <seeds> <name> ...
  python -I real_errors_v6_test.py <bundle> show <jsonl> [<jsonl of the sixth version with other laws>]              medians and the counts of the rule
  python -I real_errors_v6_test.py <bundle> judge <jsonl>                                                            the four criteria of the rule
laws.json: error of the image measurements, from the other recordings of the same camera (drift_law_calibrate.py).  Inputs made from the reference poses:
  accurate       the reference itself
  y3 y4 y5       heading drift of WP2, a constant angle per metre about the room's up axis (0.0237, 0.0981, 0.406 deg)
  d3 d4 d5       drift of the position of WP2, a random walk (rms 0.461, 1.98, 8.37 cm)
  slow           heading error whose rate changes slowly (rms 0.5 deg per metre, memory a fifth of the path), distances 1 % too long, positions with a random walk of 1 cm per root metre
  cam            a gyroscope with a constant bias (0.406 deg per metre about an axis that is fixed in the camera)
  w1 .. w4       step errors of the wheel odometry of four robots, replayed (drift_steps_test.py)
  j<input>       mixed jitter of level 5 (4.44 deg, 7.46 cm) on top
and one that no reference makes:  rgbd, RGB-D odometry over the whole video (real_errors_test.py odo)
The reference is read to make the inputs and for the errors written down, never by the versions."""
import json
import math
import statistics as st
import sys
import time
from multiprocessing import get_context
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import real_errors_test as RT  # noqa: E402
import numpy as np  # noqa: E402

RO, NR = RT.RO, RT.NR
for _d in (NR / "seq").iterdir():
    if _d.name.startswith(RT.OTHER):
        RO.REC.setdefault(_d.name, (_d.name, _d, 100 + sum(map(ord, _d.name))))
YAW, WALK, RATE = {"y3": 0.0237, "y4": 0.0981, "y5": 0.406}, {"d3": 0.461, "d4": 1.98, "d5": 8.37}, 0.406


def slow(G, z):
    import v2_common as V
    import v2_pert as VP
    s, u = VP.path_length(G[:, :3, 3]), VP.up_axis(G[:, :3, :3])
    d, r, X = np.diff(s), [z[0, 0]], G.copy()
    for q, e in zip(d, z[1:, 0]):
        a = math.exp(-q / (s[-1] / 5))
        r.append(a * r[-1] + math.sqrt(1 - a * a) * e)
    psi = np.concatenate([[0], np.cumsum(0.5 * np.array(r[1:]) * d)])
    for j in range(1, len(G)):
        R = V.exp_so3(u * math.radians(psi[j]))
        X[j, :3, :3] = R @ G[j, :3, :3]
        X[j, :3, 3] = X[j - 1, :3, 3] + 1.01 * R @ (G[j, :3, 3] - G[j - 1, :3, 3]) + 0.01 * math.sqrt(d[j - 1]) * z[j, :3]
    return X


def cam(G):
    from robust3dgs.v4p import fastpg as F
    X, a = [G[0]], np.array([0.6, 0.64, 0.48])
    for m in F.inv(G[:-1]) @ G[1:]:
        X.append(X[-1] @ m @ F.se3_exp(np.r_[0, 0, 0, a * math.radians(RATE) * np.linalg.norm(m[:3, 3])]))
    return np.array(X)


def make(name, tag, k, G):
    """input poses"""
    import v2_pert as VP
    if tag[0] == "j":
        z = np.random.default_rng([20261226, sum(map(ord, name)), k]).standard_normal((2, len(G), 3))
        return VP.perturb_poses("pose_trans", 7.46, VP.perturb_poses("pose_rot", 4.44, make(name, tag[1:], k, G), z[0])[0], z[1])[0]
    z = np.random.default_rng([20261225, sum(map(ord, name)), k, len(tag)]).standard_normal((len(G), 3))
    if tag == "accurate":
        return G.copy()
    if tag == "rgbd":
        return np.load(NR.parent / "odometry/odo" / (name + ".npz"), allow_pickle=False)["X"].astype(float)
    if tag in RT.DT.ROBOT:
        return RT.DT.replay(G, tag)
    if tag in YAW:
        return VP.perturb_poses("drift_yaw", YAW[tag], G)[0]
    return VP.perturb_poses("drift_trans", WALK[tag], G, z)[0] if tag in WALK else {"slow": lambda: slow(G, z), "cam": lambda: cam(G)}[tag]()


def points(name, gap, loops):
    """middles of the matched points of the neighbours and the loops of a recording"""
    import drift_law as DL
    d = RO.folder(NR.parent / "odometry", name)
    T = json.loads((d / "pkg/transforms.json").read_text())
    return {k: v for q, f in ((gap, "gap/matches.npz"), (loops, "loop_matches.npz")) for k, v in DL.middles(q, np.load(str(d / f), allow_pickle=False), [T[c] for c in ("fl_x", "fl_y", "cx", "cy")]).items()}


def again(X, gap, loops, share):
    import real_errors_v5 as R5
    import real_errors_v6 as R6
    R5.method_b = lambda P, g, q: (*R6.jitter_only(P, g, q), None)
    dec, _, W, _ = R5.decide(X, gap, loops, share)
    return dec, W


def _one(a):
    import real_errors_v6 as R6
    from robust3dgs.v4p import heldout_decide as HD
    laws, versions, name, tag, k = a
    RO.half_turns()
    G, _ = RO.load(RO.folder(NR.parent / "odometry", name))
    X, E, (gap, loops) = make(name, tag, k, G), lambda P: [round(float(v), 4) for v in RT.DT._errors(P, G)], RT.measured(name, k)
    share, r = RT.shares(name, k, loops), {"name": name, "input": tag, "k": k, "images": len(G), "loops": len(loops), "e_input": E(X)}
    if "B" in versions:
        r["decision_B"], Y, _ = HD.decide(X.copy(), gap, loops)
        r["e_B"], r["same_B"] = E(Y), bool(np.array_equal(Y, X))
    gap, _ = RT.measured(name, k, True)
    if "again" in versions:
        r["decision_again"], W = again(X, gap, loops, share)
        r["e_again"], r["same_again"] = E(W), bool(np.array_equal(W, X))
    if "sixth" in versions:
        t, q = time.time(), json.loads(Path(laws).read_text())[name]
        r["decision"], Y, W, n = R6.decide(X, gap, loops, share, points(name, gap, loops), [q["cm"], q["deg"]])
        keep = lambda v: v if isinstance(v, (bool, str, type(None), int, float)) else [round(float(x), 4) for x in np.atleast_1d(v)]
        r.update(e_sixth=E(W), e_before=E(Y), same_sixth=bool(np.array_equal(W, X)), used=bool(n["used"]), measured_again=bool(n.get("again")), scope=bool(n["scope"]), read=n.get("read"), law=n.get("law"), seconds=round(time.time() - t, 1),
                 **{q: keep(n[q]) for q in ("gross_used", "still", "ratio", "share", "kappa", "jumps", "before", "after") if q in n})
    return r


def run(procs, laws, dst, versions, kinds, seeds, *names):
    done = {(r["name"], r["input"], r["k"]) for r in map(json.loads, open(dst))} if Path(dst).exists() else set()
    jobs = [(laws, versions.split(","), n, q, int(k)) for q in kinds.split(",") for k in seeds.split(",") for n in names if (n, q, int(k)) not in done]
    with get_context("spawn").Pool(int(procs)) as pool, open(dst, "a") as fh:
        for r in pool.imap_unordered(_one, jobs, chunksize=1):
            fh.write(json.dumps(r) + "\n")
            fh.flush()
            print("%-38s %-9s k%d %4d loops | input %5.1f %5.2f |" % (r["name"], r["input"], r["k"], r["loops"], *r["e_input"][:2]),
                  " | ".join("%s %5.1f %5.2f%s" % (v, *r["e_" + v][:2], " (input)" if r["same_" + v] else "") for v in ("B", "again", "sixth") if "e_" + v in r), flush=True)


ORDER = "accurate jaccurate y3 y4 y5 d3 d4 d5 slow cam jy4 jy5 jd4 jd5 rgbd w1 w2 w3 w4".split()
V3 = ("B", "again", "sixth")


def show(src, foreign=None):
    """errors: centre (cm) and rotation (deg), root mean square over the images, without alignment.  counted: input at least 2 cm or 1 deg wrong, at least 10 loops"""
    R, S = [json.loads(q) for q in open(src)], {(r["name"], r["input"], r["k"]): r for r in map(json.loads, open(foreign))} if foreign else {}
    for r in R:
        if (r["name"], r["input"], r["k"]) in S:
            r["e_foreign"], r["same_foreign"] = (S[r["name"], r["input"], r["k"]][q] for q in ("e_sixth", "same_sixth"))
    ver = [v for v in V3 + ("foreign",) if all("e_" + v in r for r in R)]
    med, wrong = lambda q, key: tuple(st.median(r[key][h] for r in q) for h in (0, 1)), lambda r, a, b, t=0.5: any(r["e_" + a][h] > r["e_" + b][h] + t for h in (0, 1))
    print("medians in cm / deg; 'harmed' = more than 0.5 cm or 0.5 deg worse than the input;  'sixth worse' = more than that worse than 'again'")
    for q in sorted({r["input"] for r in R}, key=ORDER.index):
        A = [r for r in R if r["input"] == q]
        if q == "accurate":
            print("accurate: returned as they are:", ", ".join("%s %d" % (v, sum(r["same_" + v] for r in A)) for v in ver), "of %d;  changed by at most 0.5 cm and 0.5 deg:" % len(A), ", ".join("%s %d" % (v, sum(max(r["e_" + v][:2]) <= 0.5 for r in A)) for v in ver))
            for r in A:
                if not all(r["same_" + v] for v in ver):
                    print("   ", r["name"], ", ".join("%s %.1f/%.2f" % (v, *r["e_" + v][:2]) for v in ver))
            continue
        C = [r for r in A if r["loops"] >= 10 and (r["e_input"][0] >= 2 or r["e_input"][1] >= 1)]
        if C:
            print("%-9s %2d counted | input %5.1f %5.2f |" % (q, len(C), *med(C, "e_input")), " | ".join("%s %5.1f %5.2f, harmed %d" % (v, *med(C, "e_" + v), sum(wrong(r, v, "input") for r in C)) for v in ver),
                  "| sixth worse %d, better %d" % (sum(wrong(r, "sixth", "again") for r in C), sum(wrong(r, "again", "sixth") for r in C)) if "again" in ver else "", flush=True)


def judge(src):
    """criteria a to d of rule 23.40, written before the test recordings were computed"""
    R, U = [json.loads(q) for q in open(src)], (0, 1)
    A, C = [r for r in R if r["input"] == "accurate"], [r for r in R if r["input"] not in ("accurate", "jaccurate") and r["loops"] >= 10 and (r["e_input"][0] >= 2 or r["e_input"][1] >= 1)]
    med, worse = lambda q, v: [st.median(r["e_" + v][h] for r in q) for h in U], lambda r, a, b: any(r["e_" + a][h] > r["e_" + b][h] + 0.5 for h in U)
    n, out = sum(max(r["e_sixth"][:2]) <= 0.5 for r in A), []
    out.append(("a  accurate poses: %d of %d returned or changed by at most 0.5 cm and 0.5 deg (at least 18 of 20)" % (n, len(A)), len(A) == 20 and n >= 18))
    for q in "y5 d5 slow cam jy5 jd5".split():
        D = [r for r in C if r["input"] == q]
        x, y = med(D, "again"), med(D, "sixth")
        out.append(("b  %-4s %2d inputs, medians again %.2f cm %.3f deg, sixth %.2f cm %.3f deg (not worse)" % (q, len(D), *x, *y), all(v <= max(1.05 * u, u + t) for u, v, t in zip(x, y, (0.1, 0.05)))))
    D = [r for r in C if r["input"] in ("rgbd", "w1", "w2", "w3", "w4")]
    x, y, n = med(D, "again"), med(D, "sixth"), sum(worse(r, "sixth", "again") for r in D)
    out.append(("c  real and replayed odometry: %d inputs, sixth worse in %d (at most 20 %%), medians again %.2f cm %.3f deg, sixth %.2f cm %.3f deg (at most 1.2 times)" % (len(D), n, *x, *y), n <= 0.2 * len(D) and all(v <= 1.2 * u for u, v in zip(x, y))))
    n = [sum(worse(r, v, "input") for r in C) for v in ("again", "sixth")]
    out.append(("d  made worse than the input, of %d inputs with drift: again %d, sixth %d (not more)" % (len(C), *n), n[1] <= n[0]))
    for t, ok in out:
        print("yes" if ok else "NO ", "|", t)
    print("all criteria hold" if all(ok for _, ok in out) else "not all criteria hold")


if __name__ == "__main__":
    {"run": run, "show": show, "judge": judge}[sys.argv[2]](*sys.argv[3:])
