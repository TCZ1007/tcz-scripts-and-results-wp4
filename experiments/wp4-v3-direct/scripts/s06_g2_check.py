"""s06: independent recomputation of G2 (DECISIONS K2 + JC2-JC4), written apart from s06_g2.py and reading lower-level files:

    python s06_g2_check.py  -> outputs/s06/g2_check.json  (exit 0 iff the verdict, D* and every sub-condition agree with
                               outputs/g2.json and the numbers agree within 1e-6)

Differences to s06_g2.py (on purpose):
- PSNR(U) = mean over the val views of the per-view PSNR in eval_v3/val_metrics.json (not the summary);
- Robust centre RMSE = from the delivered cameras delivery/cameras_final.npz against G_train taken from WP2's split.json
  (train frames, matched by name), sqrt(mean |C_P - C_G|^2) in cm (not the scorer's record);
- edge errors recomputed from the P-solve's edges_solve.npz (Z, pairs, accepted) against G (R9: E = Z^-1 G_j^-1 G_i),
  rejected = candidates not accepted, fallback frames = frames without an accepted edge (all frames if the solve
  failed) (not edges.json);
- Uniform / Robust trajectory centre RMSE from Y.npz against G (not traj_metrics.json);
- the decision logic is written again here.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import s06_runs as RL  # noqa: E402

WS = Path("/home/ryan/ws/vamr/wp4v3")
OUT = WS / "outputs"
SPLIT = {"fr1": Path("/home/ryan/ws/vamr/wp2v2/data/fr1_desk/split.json"),
         "fr3": Path("/home/ryan/ws/vamr/wp2v2/data/fr3_long_office_household/split.json")}
CONDS = ["clean", "rot", "trans", "mixed"]


def jload(p):
    with open(p) as fh:
        return json.load(fh)


def gt_train(scene):
    fr = [f for f in jload(SPLIT[scene])["frames"] if f["split"] == "train"]
    return {f["rgb"]: np.asarray(f["c2w_cv"], dtype=np.float64) for f in fr}


def centre_rmse_cm(P, names, G):
    # camera exports carry absolute paths through the package folder (.../frames_train/rgb/<stem>.png);
    # package/trajectory files carry the split's own key (rgb/<stem>.png)
    Gm = np.stack([G[str(n).split("/frames_train/", 1)[-1]] for n in names])
    return float(np.sqrt(np.mean(np.sum((P[:, :3, 3] - Gm[:, :3, 3]) ** 2, axis=1))) * 100.0)


def angle_deg(R):
    return float(np.degrees(np.arccos(np.clip((np.trace(R) - 1.0) / 2.0, -1.0, 1.0))))


def rid(s, ck, k, m):
    return "%s_k%d_%s" % (dict(RL.COND[s])[ck], k, m)


def tdir(s, ck, k, mode):
    return OUT / s / "traj" / ("%s_k%d_%s" % (dict(RL.COND[s])[ck], k, mode))


def established(pairs_by_scene, thr):
    """returns +1 / -1 if all six pairs share that strict sign and both scene medians reach thr that way, else 0."""
    allv = np.array([v for s in ("fr1", "fr3") for v in pairs_by_scene[s]])
    for sg in (1, -1):
        if np.all(sg * allv > 0) and all(sg * np.median(pairs_by_scene[s]) >= thr for s in ("fr1", "fr3")):
            return sg
    return 0


def main():
    G = {s: gt_train(s) for s in ("fr1", "fr3")}
    out = {"conditions": {}}
    num = {}
    for ck in CONDS:
        c = {}
        # condition 1a: Robust - Frozen PSNR, per scene "met" = 3/3 > 0 and median >= 0.3; 1a = met nowhere
        d1a, met = {}, {}
        for s in ("fr1", "fr3"):
            v = []
            for k in (3, 4, 5):
                ps = {}
                for m in ("robust", "frozen"):
                    vm = jload(OUT / s / "runs" / rid(s, ck, k, m) / "eval_v3" / "val_metrics.json")
                    per = vm["branches"]["U"]
                    ps[m] = float(np.mean([per[n]["psnr"] for n in vm["views"]]))
                v.append(ps["robust"] - ps["frozen"])
            d1a[s] = v
            met[s] = bool(np.all(np.array(v) > 0) and np.median(v) >= 0.3)
        c["1a"] = (not met["fr1"]) and (not met["fr3"])
        num["%s.1a" % ck] = d1a
        # condition 1b: Robust(c) - Robust(Clean) centre RMSE (delivered cameras), 成立 with sign +
        if ck == "clean":
            c["1b"] = False
        else:
            d1b = {}
            for s in ("fr1", "fr3"):
                v = []
                for k in (3, 4, 5):
                    r = {}
                    for cc in (ck, "clean"):
                        z = np.load(str(OUT / s / "runs" / rid(s, cc, k, "robust") / "delivery" / "cameras_final.npz"), allow_pickle=False)
                        r[cc] = centre_rmse_cm(z["c2w_metric_cv"], z["names"], G[s])
                    v.append(r[ck] - r["clean"])
                d1b[s] = v
            c["1b"] = established(d1b, 0.3) == 1
            num["%s.1b" % ck] = d1b
        c["cond1"] = c["1a"] or c["1b"]
        # condition 2a from edges_solve.npz
        a = {}
        for s in ("fr1", "fr3"):
            tr, rr, ncand, nacc, nfb, ntot = [], [], 0, 0, 0, 0
            for k in (3, 4, 5):
                td = tdir(s, ck, k, "robust")
                e = np.load(str(td / "edges_solve.npz"), allow_pickle=False)
                srec = jload(td / "solve_record.json")
                pkgname = srec["package_cell"]
                names = [str(x) for x in np.load(str(WS / "data" / "pkg" / s / pkgname / "train" / "X.npz"), allow_pickle=False)["names"]]
                Gl = [G[s][n] for n in names]
                acc = e["accepted"].astype(bool)
                for (i, j), Z in zip(e["pairs"][acc], e["Z"][acc]):
                    E = np.linalg.inv(Z) @ np.linalg.inv(Gl[j]) @ Gl[i]
                    tr.append(float(np.linalg.norm(E[:3, 3])) * 100.0)
                    rr.append(angle_deg(E[:3, :3]))
                ncand += len(acc)
                nacc += int(acc.sum())
                n = len(names)
                if srec["end_state"] == "solver_failed":
                    nfb += n
                else:
                    covered = set(e["pairs"][acc].ravel().tolist())
                    nfb += sum(1 for i in range(n) if i not in covered)
                ntot += n
            vals = {"trans_med": float(np.median(tr)), "rot_med": float(np.median(rr)), "rej": 1.0 - nacc / ncand, "fb": nfb / ntot}
            a[s] = vals["trans_med"] > 1.0 or vals["rot_med"] > 0.5 or vals["rej"] > 0.10 or vals["fb"] > 0.05
            num["%s.2a.%s" % (ck, s)] = vals
        c["2a"] = a["fr1"] and a["fr3"]
        # condition 2b from Y.npz
        d2b = {}
        for s in ("fr1", "fr3"):
            v = []
            for k in (3, 4, 5):
                rm = {}
                for mode in ("uniform", "robust"):
                    z = np.load(str(tdir(s, ck, k, mode) / "Y.npz"), allow_pickle=False)
                    rm[mode] = centre_rmse_cm(z["Y"], z["names"], G[s])
                v.append(rm["uniform"] - rm["robust"])
            d2b[s] = v
        c["2b"] = established(d2b, 0.3) != 0
        num["%s.2b" % ck] = d2b
        out["conditions"][ck] = c
    dstar = [ck for ck in CONDS if out["conditions"][ck]["cond1"]]
    g2 = any(out["conditions"][ck]["2a"] and out["conditions"][ck]["2b"] for ck in dstar)
    out.update({"D_star": dstar, "G2": g2, "numbers": num})
    # comparison with outputs/g2.json
    p = jload(OUT / "g2.json")
    cmp = {"G2": p["G2"] == g2, "D_star": p["D_star"] == dstar}
    diffs = []
    for ck in CONDS:
        pc, mc = p["conditions"][ck], out["conditions"][ck]
        cmp["%s.1a" % ck] = pc["1a"]["holds"] == mc["1a"]
        cmp["%s.1b" % ck] = pc["1b"]["holds"] == mc["1b"]
        cmp["%s.2a" % ck] = pc["2a"]["holds"] == mc["2a"]
        cmp["%s.2b" % ck] = pc["2b"]["holds"] == mc["2b"]
        for s in ("fr1", "fr3"):
            diffs.append(np.abs(np.array(pc["1a"]["robust_minus_frozen_psnr_db"][s]) - np.array(num["%s.1a" % ck][s])).max())
            if ck != "clean":
                diffs.append(np.abs(np.array(pc["1b"]["robust_c_minus_robust_clean_centre_rmse_cm"][s]) - np.array(num["%s.1b" % ck][s])).max())
            diffs.append(np.abs(np.array(pc["2b"]["uniform_minus_robust_centre_rmse_cm"][s]) - np.array(num["%s.2b" % ck][s])).max())
            q, n2 = pc["2a"]["per_scene"][s], num["%s.2a.%s" % (ck, s)]
            diffs += [abs(q["edge_trans_median_cm"] - n2["trans_med"]), abs(q["edge_rot_median_deg"] - n2["rot_med"]),
                      abs(q["rejected_fraction"] - n2["rej"]), abs(q["fallback_fraction"] - n2["fb"])]
    out["max_abs_number_diff"] = float(max(diffs))
    out["agree_flags"] = cmp
    out["agree"] = all(cmp.values()) and out["max_abs_number_diff"] <= 1e-6
    out["time"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    (OUT / "s06").mkdir(exist_ok=True)
    with open(OUT / "s06" / "g2_check.json", "w") as fh:
        json.dump(out, fh, indent=1)
    print("independent G2 = %s, D* = %s; agree with g2.json: %s (max number diff %.3g)" % (g2, dstar, out["agree"], out["max_abs_number_diff"]))
    if not out["agree"]:
        print("disagreements:", {k: v for k, v in cmp.items() if not v})
    return 0 if out["agree"] else 1


if __name__ == "__main__":
    sys.exit(main())
