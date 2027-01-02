"""ORB-SLAM3 with and without the depth loss (rule 23.47) at every level, validation views, rendering only: strict PSNR (gain P) and depth MAE.
Its map is the same in every condition, only the placement differs (rule 23.41, orb_placement.weighted, unchanged code); no reference pose is read for it.
Check of the shortcut: the map where it was trained must give the official validation PSNR and depth MAE of its run.
    orb_depth_levels.py <bundle> <out.json>"""
import sys, os, json
from pathlib import Path
import orb_levels as OL
import numpy as np
OP, PS, AS, DL, W, PK, NONE = OL.OP, OL.PS, OL.AS, OL.DL, OL.W, OL.PK, OL.NONE
D = Path(__file__).resolve().parents[2] / "outputs"; VAL = json.loads((D / "diagnostics/orb_levels.json").read_text())["rows"]
def depth(run, s, ways):
    """{way: depth MAE in m}, mean over the validation views, computed by the official code (score_v3.render_views)"""
    import torch
    from robust3dgs.v2.score import load_pipeline
    from robust3dgs.v3 import package as PKG, score_v3 as SC
    from robust3dgs.wp2 import evaluate as E, protocol as PR
    PR.register_method_env(); dv = SC.verify_delivery(run); assert dv["pass"]; doc, z = SC.score_pkg(PK, s, dv["meta"]["n_cell"]); N, sc = PKG.load_norm_cell(dv["pkg"] / "norm_cell.json")
    names = [str(x) for x in z["names_val"]]; G = np.asarray(z["G_val"], np.float64); fr = {f["rgb"]: f for f in json.loads((Path(os.environ["WP2_DATA"]) / {"fr1": "fr1_desk", "fr3": "fr3_long_office_household"}[s] / "split.json").read_text())["frames"]}
    _, pl, _ = load_pipeline(E.find_config(run), run / "slim.ckpt", "val"); out = {}
    for w, A in ways.items():
        rows, _, _ = SC.render_views(pl, SC.make_cameras(SC.scene_query(np.linalg.inv(A) @ G, N, sc), doc["intrinsics"]), Path(doc["frames_dir"]), names, [fr[n]["depth"] for n in names], sc)
        out[w] = SC._mean([rows[n]["mae"] for n in names])
    del pl; torch.cuda.empty_cache(); return out
def main():
    from robust3dgs.v4p import ext_place as EP
    laws = {r["run"]: (r["law"] or NONE, r["measured_again"]) for f in ("sixth_version_main.json", "sixth_version_lower.json") for r in json.loads((D / "diagnostics" / f).read_text())}; res = {}
    for s, name in (("fr1", "desk"), ("fr3", "office")):
        G = PS.load(s, "clean"); tt = np.asarray(np.load(PK / s / ("%s_clean" % s) / "train/X.npz", allow_pickle=False)["timestamps"], np.float64)
        for k in (4, 5, 6):
            run = "%s_clean_k%d_ext" % (s, k); P, _ = AS.trained_poses(PK / s / run / "train"); rec = json.loads((W / "outputs" / s / "traj" / run / "solve_record.json").read_text()); T0 = np.array(rec["placement"]["T_fit"])
            raw = EP.read_tum([q for q in W.glob("outputs/**/CameraTrajectory.txt") if EP.PR.sha256_file(q) == rec["external_trajectory_sha256"]][0]); m = EP.at_frames(*raw, tt)[1]; f = int(np.flatnonzero(m)[0]); ways = {"as trained": np.eye(4)}
            for c in OL.ROWS:
                n = OL.cell(c, s, k); d = [q for q in (n, n.rsplit("_k", 1)[0]) if (PK / s / q / "train/X.npz").exists()][0]; X = G if c == "clean" else np.load(PK / s / d / "train/X.npz", allow_pickle=False)["X"].astype(float)
                if c[:3] in ("yaw", "dtr"): assert n in laws, n
                law, again = laws.get(n, (NONE, False)); alls = np.array(EP.place(X, tt, *raw)[1]["T_fit"]) @ np.linalg.inv(T0); ways[c] = X[f] @ np.linalg.inv(P[f]) if again else OP.weighted(P[m], X[m], law, alls)[0]
                assert np.abs(np.array(OL.rms(ways[c] @ P, G)) - VAL["%s k%d" % (name, k)][c]["rms"]).max() < 0.02, (run, c)      # the placement behind the numbers of the report
            for tag in ("ext", "ext_depth"):
                rd = W / "outputs" / s / "runs" / (run + tag[3:])
                if not (rd / "run_meta.json").exists(): print(rd.name, "not trained yet"); continue
                assert json.loads((rd / "run_meta.json").read_text())["package"] == run
                q = PS.score(rd, PK, W / "outputs/final_v23/expoP", ways); z = depth(rd, s, ways); off = json.loads((rd / "eval_v3/val_summary.json").read_text())["U"]["depth_mae_mean_own"]; pv = json.loads((W / "outputs/final_v23/expoP" / (rd.name + ".json")).read_text())
                p = float(np.mean([v["P"]["psnr"] if isinstance(v.get("P"), dict) else v["psnr_P"] for v in pv["per_view"].values()])) if "per_view" in pv else pv["P"]["psnr"]
                assert abs(z["as trained"] - off) < 1e-6 and abs(q["as trained"]["psnr"] - p) < 0.03, (rd.name, z["as trained"], off, q["as trained"], p)
                res.setdefault("%s k%d" % (name, k), {})[tag] = {w: {**q[w], "depth_mae_cm": 100 * z[w]} for w in ways}
                print(rd.name, "as trained: PSNR %.3f (official %.3f), depth %.3f cm (official %.3f) |" % (q["as trained"]["psnr"], p, 100 * z["as trained"], 100 * off), " ".join("%s %.2f %.1f" % (c, q[c]["psnr"], 100 * z[c]) for c in OL.ROWS), flush=True)
            Path(sys.argv[2]).write_text(json.dumps({"what": __doc__, "rows": res}, indent=1))
if __name__ == "__main__": main()
