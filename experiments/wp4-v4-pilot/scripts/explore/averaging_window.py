"""From the stored records of Method B (no reference pose is read): how strongly each corrected pose still hangs on its own input pose.
tr(S) = degrees of freedom of the smoother for one component, so 3 N / tr(S) = the number of input poses that one corrected pose averages over."""
import json, glob, os, re
from collections import defaultdict
H = os.path.expanduser("~/wp4v4p/outputs"); g = defaultdict(list)
LV = {"fr1": {"rot": {"0p439": 3, "1p8": 4, "7p34": 5}, "trans": {"0p406": 3, "1p74": 4, "7p46": 5}}, "fr3": {"rot": {}, "trans": {}}}
for s in ("fr1", "fr3"):
    for f in sorted(glob.glob("%s/%s/traj/%s_pose_*_e1h/solve_record.json" % (H, s, s))):
        n = os.path.basename(os.path.dirname(f)); m = re.fullmatch(r"fr\d((?:_pose_rot_[0-9p]+deg)?)_?((?:_?pose_trans_[0-9p]+cm)?)_k(\d)_e1h", n)
        if not m: continue
        r = json.load(open(f)); p = r.get("pose_graph") or {}
        if "sigma_hat_c_m" not in p and "sigma_hat_r_deg" not in p: continue
        gc = p.get("grid_choice"); G = p.get("grid") or []; N = p["n_unknown"]
        ch = [x for x in G if abs(x.get("sigma_c_m", 0) - p["sigma_c_m"]) < 1e-12 and abs(x.get("sigma_r_deg", 0) - p["sigma_r_deg"]) < 1e-9]
        if not ch: print("no grid entry", n); continue
        c = ch[0]; rot = re.search(r"rot_([0-9p]+)deg", n); tr = re.search(r"trans_([0-9p]+)cm", n)
        key = (s, "mix" if rot and tr else "rot" if rot else "trans", rot[1] if rot else "-", tr[1] if tr else "-")
        g[key].append((p["sigma_c_m"] * 100, 3 * N / c["tr_c"] if p.get("jit_c") else None, p["sigma_r_deg"], 3 * N / c["tr_r"] if p.get("jit_r") else None))
med = lambda v: sorted(v)[len(v) // 2] if v else None; fm = lambda v, u: "-" if v is None else ("%." + u + "f") % v
for k, v in sorted(g.items(), key=lambda kv: (kv[0][0], kv[0][1], float(kv[0][2].replace("p", ".").replace("-", "0") or 0), float(kv[0][3].replace("p", ".").replace("-", "0") or 0))):
    a = [med([x[i] for x in v if x[i] is not None]) for i in range(4)]
    print("%s %-5s rot %6s deg  trans %6s cm  n=%d | centre: prior %s cm, averages over %s poses | rotation: prior %s deg, averages over %s poses" % (*k, len(v), fm(a[0], "1"), fm(a[1], "1"), fm(a[2], "2"), fm(a[3], "1")))
