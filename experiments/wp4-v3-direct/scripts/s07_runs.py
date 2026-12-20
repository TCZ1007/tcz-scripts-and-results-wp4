"""s07: frozen run list of experiment 2 (CF / CL) and known-start Robust, and the comparison pairs
(EXPERIMENT_PLAN §4 s07, §5.4; DECISIONS N12-N15, K14, K6/JC5, S1-S3).

    python s07_runs.py list            -> TSV (seq, phase, scene, pkg, k, method, run_id, cond, branches) on stdout
    python s07_runs.py pairs [k ...]   -> TSV (scene, cond, k, run A, branch A, run B, branch B, comparison, pair file name)
                                          for the given seeds (default 3 4 5); B - A = the comparison's difference

Phases: k3 = 14 trainings (per scene: Rotation, Translation, Mixed x cf, cl; Clean only cl; Clean's CF = the s06 nf run,
plan :226 "Clean 下 CF 与 NF 相同"); k45 = the same 7 per scene for k4 and k5 (28, only if the N14 trigger fires);
ks = robust_ks on Mixed x 2 scenes x k3-k5 (6, K14).  NL is not trained (K6 / JC5).
Packages (s05, wp4v3/data/pkg/<scene>/): cf / cl on the C package <base>_k<k>_C (Clean: the N package <scene>_clean, N13
"合并运行"); robust_ks on the Y package <base>_k<k>_robust_ks.  Run id = robust3dgs.v3.train_v3.run_id(root N cell, k,
method) = <base>_k<k>_<method>.  Scoring branches: cf U,S (S for CL - (CF o S)); cl, robust_ks U.
Pure python (no numpy), so it runs anywhere.
"""
import sys

COND = {"fr1": [("clean", "fr1_clean"), ("rot", "fr1_pose_rot_7p34deg"), ("trans", "fr1_pose_trans_7p46cm"),
                ("mixed", "fr1_pose_rot_2deg__pose_trans_3cm")],
        "fr3": [("clean", "fr3_clean"), ("rot", "fr3_pose_rot_4p44deg"), ("trans", "fr3_pose_trans_12p6cm"),
                ("mixed", "fr3_pose_rot_2deg__pose_trans_3cm")]}
SCENES = ["fr1", "fr3"]
KS = [3, 4, 5]
NOISY = ["rot", "trans", "mixed"]
BRANCHES = {"cf": "U,S", "cl": "U", "robust_ks": "U", "nf": "U,S", "robust": "U"}


def base(scene, ck):
    return dict(COND[scene])[ck]


def run_id(scene, ck, k, method):
    return "%s_k%d_%s" % (base(scene, ck), k, method)


def cf_id(scene, ck, k):
    """the CF run of a cell: Clean -> the s06 nf run (identical input, plan :226)."""
    return run_id(scene, ck, k, "nf" if ck == "clean" else "cf")


def pkg_for(scene, ck, k, method):
    b = base(scene, ck)
    if method in ("cf", "cl"):
        return b if ck == "clean" else "%s_k%d_C" % (b, k)
    if method == "robust_ks":
        return "%s_k%d_robust_ks" % (b, k)
    raise ValueError(method)


def cells_exp2(k):
    out = []
    for s in SCENES:
        for ck, _ in COND[s]:
            for m in (["cl"] if ck == "clean" else ["cf", "cl"]):
                out.append((s, ck, k, m))
    return out


def runs():
    out = [("k3",) + c for c in cells_exp2(3)]
    for k in (4, 5):
        out += [("k45",) + c for c in cells_exp2(k)]
    out += [("ks", s, "mixed", k, "robust_ks") for s in SCENES for k in KS]
    return [(i + 1, ph, s, pkg_for(s, ck, k, m), k, m, run_id(s, ck, k, m), ck, BRANCHES[m])
            for i, (ph, s, ck, k, m) in enumerate(out)]


def pairs(ks=KS):
    """(scene, cond, k, A, branch A, B, branch B, comparison); difference = B - A."""
    out = []
    for s in SCENES:
        for ck, _ in COND[s]:
            for k in ks:
                cl, cf = run_id(s, ck, k, "cl"), cf_id(s, ck, k)
                out.append((s, ck, k, cf, "U", cl, "U", "cl-cf"))
                out.append((s, ck, k, cf, "S", cl, "U", "cl-cfS"))
                if ck != "clean":
                    out.append((s, ck, k, run_id(s, ck, k, "nf"), "U", cf, "U", "cf-nf"))
        for k in ks:
            out.append((s, "mixed", k, run_id(s, "mixed", k, "robust"), "U", run_id(s, "mixed", k, "robust_ks"), "U",
                        "robust_ks-robust"))
    return [r + ("%s_%s__minus__%s_%s.json" % (r[5], r[6], r[3], r[4]),) for r in out]


if __name__ == "__main__":
    what = sys.argv[1]
    if what == "list":
        rows = runs()
        assert len(rows) == 48 and len({r[6] for r in rows}) == 48
        assert [sum(r[1] == p for r in rows) for p in ("k3", "k45", "ks")] == [14, 28, 6]
    else:
        ks = [int(x) for x in sys.argv[2:]] or KS
        rows = pairs(ks)
        if what == "pairs-ks":   # robust_ks pairs only (always k3-k5)
            rows = [r for r in pairs(KS) if r[7] == "robust_ks-robust"]
        elif what != "pairs":
            raise SystemExit("list | pairs [k ...] | pairs-ks")
        else:
            rows = [r for r in rows if r[7] != "robust_ks-robust"]
    for r in rows:
        print("\t".join(str(x) for x in r))
