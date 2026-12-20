"""s06: the frozen 3a run list (EXPERIMENT_PLAN §4 s06, DECISIONS K7, N4, N10) and the comparison pairs.

    python s06_runs.py list  -> prints the TSV (seq, phase, scene, pkg, k, method, run_id, cond) on stdout
    python s06_runs.py pairs -> prints the TSV (scene, cond, k, minuend run, subtrahend run, comparison) on stdout

Order (plan s06): minimal 6 = Mixed k3 x fr1/fr3 x frozen/nf/robust; then the other 66 (fr1 then fr3; k3, k4, k5;
Clean, Rotation L5, Translation L5, Mixed; frozen, nf, robust); then the 12 optional (Mixed k3-k5: robust_origpc,
robust_nf; fr1 then fr3).  Packages (s05, wp4v3/data/pkg/<scene>/): frozen / nf -> N package (Clean: <scene>_clean,
shared by k3-k5; else <cond>_k<k>); robust / robust_nf -> Y package <cell>_k<k>_robust; robust_origpc -> Y package
<cond>_k<k>_robust_origpc.  Run id = robust3dgs.v3.train_v3.run_id(root N cell, k, method).
Pure python (no numpy), so it runs anywhere.
"""
import sys

COND = {"fr1": [("clean", "fr1_clean"), ("rot", "fr1_pose_rot_7p34deg"), ("trans", "fr1_pose_trans_7p46cm"),
                ("mixed", "fr1_pose_rot_2deg__pose_trans_3cm")],
        "fr3": [("clean", "fr3_clean"), ("rot", "fr3_pose_rot_4p44deg"), ("trans", "fr3_pose_trans_12p6cm"),
                ("mixed", "fr3_pose_rot_2deg__pose_trans_3cm")]}
SCENES = ["fr1", "fr3"]
KS = [3, 4, 5]
CORE = ["frozen", "nf", "robust"]
OPT = ["robust_origpc", "robust_nf"]


def base(scene, ck):
    return dict(COND[scene])[ck]


def pkg_for(scene, ck, k, method):
    b = base(scene, ck)
    n_cell = b if ck == "clean" else "%s_k%d" % (b, k)
    if method in ("frozen", "nf"):
        return n_cell
    if method in ("robust", "robust_nf"):
        return "%s_k%d_robust" % (b, k)
    if method == "robust_origpc":
        return "%s_k%d_robust_origpc" % (b, k)
    raise ValueError(method)


def run_id(scene, ck, k, method):
    return "%s_k%d_%s" % (base(scene, ck), k, method)


def runs():
    out = []
    mini = [(s, "mixed", 3, m) for s in SCENES for m in CORE]
    for s, ck, k, m in mini:
        out.append(("min6", s, ck, k, m))
    for s in SCENES:
        for k in KS:
            for ck, _ in COND[s]:
                for m in CORE:
                    if (s, ck, k, m) in mini:
                        continue
                    out.append(("main", s, ck, k, m))
    for s in SCENES:
        for k in KS:
            for m in OPT:
                out.append(("opt", s, "mixed", k, m))
    return [(i + 1, ph, s, pkg_for(s, ck, k, m), k, m, run_id(s, ck, k, m), ck) for i, (ph, s, ck, k, m) in enumerate(out)]


def pairs():
    out = []
    for s in SCENES:
        for ck, _ in COND[s]:
            for k in KS:
                r = lambda m: run_id(s, ck, k, m)
                out += [(s, ck, k, r("robust"), r("nf"), "robust-nf"), (s, ck, k, r("robust"), r("frozen"), "robust-frozen"),
                        (s, ck, k, r("nf"), r("frozen"), "nf-frozen")]
                if ck == "mixed":
                    out += [(s, ck, k, r("robust_origpc"), r("robust"), "robust_origpc-robust"),
                            (s, ck, k, r("robust_nf"), r("robust"), "robust_nf-robust")]
    return out


if __name__ == "__main__":
    what = sys.argv[1]
    rows = runs() if what == "list" else pairs()
    assert what != "list" or (len(rows) == 84 and len({r[6] for r in rows}) == 84
                              and sum(r[1] == "min6" for r in rows) == 6 and sum(r[1] == "opt" for r in rows) == 12)
    assert what != "pairs" or len(rows) == 84
    for r in rows:
        print("\t".join(str(x) for x in r))
