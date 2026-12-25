"""post hoc exploration: strict score that a map would have if it had been trained with other poses W, without training it.  A trained map (poses A) stands for it: near training image i the new
map is the old one moved by W_i A_i^-1, so a test camera T between the images i and i + 1 is rendered from the middle of A_i W_i^-1 T and A_i+1 W_i+1^-1 T.  What this leaves out is the blur
that contradictions inside W would cause; the cells that were trained show how much that is.  Rendering only, inside WSL with the bundle environment:
    local_placement_scores.py <bundle> <fr1 | fr3> <seeds> <map: clean | again> <out.json> [lower]        lower: the rows with drift of level 4 instead"""
import sys, os, re, json
from pathlib import Path
B = Path(sys.argv[1]); sys.path.insert(0, str(Path(__file__).resolve().parent.parent)); sys.path.insert(0, str(Path(__file__).resolve().parent))
for p in (B, B / "src", B / "scripts"):
    if p.exists(): sys.path.insert(0, str(p))
import numpy as np
import align_score as AS
W0 = Path.home() / "wp4v4p"; GPU = W0 / "realdrift/gpu"; PK = W0 / "data/pkg"; OUT = W0 / "realdrift/place"
AMP = {"fr1": {"rot4": "pose_rot_1p8deg", "trans4": "pose_trans_1p74cm", "rot": "pose_rot_7p34deg", "trans": "pose_trans_7p46cm", "yaw5": "drift_yaw_0p683degpm", "yaw4": "drift_yaw_0p165degpm", "dtr5": "drift_trans_8p37cm", "dtr4": "drift_trans_1p98cm"},
       "fr3": {"rot4": "pose_rot_1p04deg", "trans4": "pose_trans_2p93cm", "rot": "pose_rot_4p44deg", "trans": "pose_trans_12p6cm", "yaw5": "drift_yaw_0p406degpm", "yaw4": "drift_yaw_0p0981degpm", "dtr5": "drift_trans_13p6cm", "dtr4": "drift_trans_3p25cm"}}
CELLS = {"rot5": ("rot",), "trans5": ("trans",), "mix5": ("rot", "trans"), "yaw4": ("yaw4",), "yaw5": ("yaw5",), "dtr5": ("dtr5",), "mix5+yaw5": ("rot", "trans", "yaw5"), "mix5+dtr5": ("rot", "trans", "dtr5")}
LOWER = {"yaw4": ("yaw4",), "dtr4": ("dtr4",), "mix4+yaw4": ("rot4", "trans4", "yaw4"), "mix4+dtr4": ("rot4", "trans4", "dtr4")}
when = lambda n: float(re.search(r"(\d+(?:\.\d+)?)(?:\.png)?$", str(n)).group(1))
def middle(P, Q):
    from robust3dgs.v4p import fastpg as F
    return P @ F.se3_exp(0.5 * F.se3_log(F.inv(P) @ Q))
def score(run, pkg_root, expo, A, names, ways):
    """{way: scores} for training poses W = ways[way]"""
    import tto_v23 as TTO
    from robust3dgs.v3 import score_v3 as SC
    TTO.STEPS, old, m = 0, SC.score_pkg, len(ways); t = np.array([when(n) for n in names]); assert (np.diff(t) > 0).all()
    def moved(*q):
        doc, h = old(*q); h = {k: h[k] for k in h.files}; V, nv = np.asarray(h["G_val"], np.float64), h["names_val"]; j = np.clip(np.searchsorted(t, [when(n) for n in nv]), 1, len(t) - 1); i = j - 1
        h["names_val"] = np.array(["./" * w + str(n) for w in range(m) for n in nv]); h["G_val"] = np.concatenate([middle(A[i] @ np.linalg.inv(W[i]) @ V, A[j] @ np.linalg.inv(W[j]) @ V) for W in ways.values()]); return doc, h
    pv = json.loads((expo / (run.name + ".json")).read_text())
    if "per_view" in pv: pv["per_view"] = {"./" * i + n: v for i in range(m) for n, v in pv["per_view"].items()}
    P = OUT / ("P_%d" % os.getpid()); P.mkdir(parents=True, exist_ok=True); (P / (run.name + ".json")).write_text(json.dumps(pv)); SC.score_pkg = moved
    try: v = list(TTO.tto_run(run, pkg_root, Path(os.environ["WP2_DATA"]), P)["per_view"].values())
    finally: SC.score_pkg = old
    n = len(v) // m; return {w: {k: float(np.mean([q["before"][k] for q in v[i * n:(i + 1) * n]])) for k in ("psnr", "ssim", "lpips")} for i, w in enumerate(ways)}
def main():
    s, seeds, base = sys.argv[2], [int(q) for q in sys.argv[3].split(",")], sys.argv[4]; res = {}; lower = sys.argv[6:] == ["lower"]
    M = json.loads((Path(__file__).resolve().parents[2] / "outputs/final_v23/final_v23.json").read_text())["metrics"]; G = np.load(PK / s / ("%s_clean" % s) / "train/X.npz", allow_pickle=False)["X"].astype(float); six = W0 / "realdrift" / os.environ.get("SIXTH", "noform6"); free = W0 / "realdrift/noform"
    for k in seeds:
        if base == "clean": n = "%s_clean_k%d_frozen" % (s, k); run, root, expo = W0 / "outputs" / s / "runs" / n, PK, W0 / "outputs/final_v23/expoP"; A, names = G, np.load(PK / s / ("%s_clean" % s) / "train/X.npz", allow_pickle=False)["names"]
        else: n = "%s_re_rgbd_new2_k4" % s; run, root, expo = GPU / "out" / s / "runs" / (n + "_frozen"), GPU / "pkg", GPU / "P"; A, names = AS.trained_poses(GPU / "pkg" / s / n / "train")
        ways, true = {"accurate poses": G}, {"accurate poses": M["clean|frozen|%s|%d" % (s, k)]}
        for c, parts in (LOWER if lower else CELLS).items():
            cell = "%s_%s%s" % (s, "__".join(AMP[s][q] for q in parts), "" if parts in (("yaw4",), ("yaw5",)) else "_k%d" % k)
            for d in (PK / s / ("%s_e1h" % (cell if cell.endswith("_k%d" % k) else cell + "_k%d" % k)) / "train",):
                if d.exists(): ways[c + " trained B"], true[c + " trained B"] = AS.trained_poses(d)[0], M.get("%s|e1h|%s|%d" % (c, s, k))
            if lower or parts[-1] in ("yaw5", "dtr5"):
                if lower:                                                                                                  # the input itself: how good is the estimate at this level?
                    q = six / ("%s.npz" % (cell if cell.endswith("_k%d" % k) else cell + "_k%d" % k)); ways[c + " input"], true[c + " input"] = np.load(q, allow_pickle=False)["X"], M.get("%s|frozen|%s|%d" % (c, s, k))
                f = "%s.npz" % (cell if cell.endswith("_k%d" % k) else cell + "_k%d" % k)
                for tag, where in (("again", free), ("sixth", six)):
                    if (where / f).exists(): ways["%s %s" % (c, tag)] = np.load(where / f, allow_pickle=False)["W"]
        for tag, where in (("again", free), ("sixth", six)):
            if k == 4 and not lower and (where / ("%s_rgbd_k4.npz" % s)).exists(): ways["real odometry " + tag] = np.load(where / ("%s_rgbd_k4.npz" % s), allow_pickle=False)["W"]
        r = score(run, root, expo, A, names, ways)
        for w in ways:
            t = true.get(w); r[w]["poses"] = AS.errors(ways[w], G); r[w]["trained"] = t.get("psnr") if isinstance(t, dict) else t; print("%s k%d map %-5s %-24s %5.1f cm %5.2f | %6.2f dB%s" % (s, k, base, w, *r[w]["poses"], r[w]["psnr"], "" if r[w]["trained"] is None else ", trained %6.2f" % r[w]["trained"]), flush=True)
        res["k%d" % k] = r
    Path(sys.argv[5]).write_text(json.dumps(res, indent=1))
if __name__ == "__main__": main()
