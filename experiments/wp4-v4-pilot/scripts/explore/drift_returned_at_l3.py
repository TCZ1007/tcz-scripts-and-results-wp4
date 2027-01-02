"""why Method B returns the input at L3 drift: stored records only"""
import json, glob, os
H = os.path.expanduser("~/wp4v4p/outputs")
for s in ("fr1", "fr3"):
    for f in sorted(glob.glob("%s/%s/traj/%s_drift_*_b6/solve_record.json" % (H, s, s))):
        r = json.load(open(f)); n = os.path.basename(os.path.dirname(f)); h = r.get("heldout") or {}
        def walk(o, p=""):
            if isinstance(o, dict):
                for k, v in o.items(): yield from walk(v, p + "/" + k)
            elif not isinstance(o, list) or len(o) < 7: yield p, o
        keep = {k: v for k, v in walk(r) if any(w in k.lower() for w in ("decision", "evidence", "before", "after", "drift_gain", "gain", "used", "grow")) and not isinstance(v, (list, dict)) or k.endswith("evidence")}
        print(n, {k.split("/")[-2] + "/" + k.split("/")[-1]: (round(v, 3) if isinstance(v, float) else v) for k, v in list(keep.items())[:14]})
