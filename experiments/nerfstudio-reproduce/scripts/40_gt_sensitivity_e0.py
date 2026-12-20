#!/usr/bin/env python
"""E0 half of the GT-decoder sensitivity table (plan revision R1): score E0's EXISTING test renders against
(a) E0's own GT PNGs (IJG libjpeg 9 decode) and (b) the libjpeg-turbo decode of the same JPGs (nerfstudio env).
No training, no rendering; the 3dgs workspace is only read. Driven by 40_gt_sensitivity_e0.sh.

  build   (nerfstudio env): outputs/E0_gt_sensitivity/{e0_gt,turbo_gt}/test/ours_30000/{renders,gt}/{i:05d}.png
          renders = byte copies of E0's renders; e0_gt/gt = byte copies of E0's GT; turbo_gt/gt = PIL (turbo)
          decode of truck/images/<name>, name = i-th line of the SPLIT file (= E0's GT order).
  collect (nerfstudio env): validates both official results.json, checks that the e0_gt recomputation
          reproduces E0's published results.json, writes logs/train/E0_gt_sensitivity/summary.json.
cwd must be the workspace root and stdin /dev/null."""
import argparse
import hashlib
import json
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import collect_run as cr  # noqa: E402

E0 = cr.GS_WS + "/outputs/E0_truck_default"
E0_RENDERS = E0 + "/test/ours_30000/renders"
E0_GT = E0 + "/test/ours_30000/gt"
METHOD = "ours_30000"
OUT = "outputs/E0_gt_sensitivity"
LOGD = "logs/train/E0_gt_sensitivity"
REPRO_TOL = 1e-5          # e0_gt recomputation vs E0's published results.json (same files, same code)


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def build():
    import numpy as np
    import PIL
    from PIL import Image, features
    names = [l.strip() for l in open(cr.SPLIT_REF) if l.strip()]
    want = ["%05d.png" % i for i in range(cr.N_TEST)]
    rep = {"PIL": PIL.__version__, "libjpeg_turbo": features.check_feature("libjpeg_turbo"), "checks": {}, "per_view": []}
    c = rep["checks"]
    c["e0_files_32"] = sorted(os.listdir(E0_RENDERS)) == want and sorted(os.listdir(E0_GT)) == want and len(names) == cr.N_TEST
    c["decoder_is_turbo"] = rep["libjpeg_turbo"] is True
    d = {k: (os.path.join(OUT, k, "test", METHOD, "renders"), os.path.join(OUT, k, "test", METHOD, "gt")) for k in ("e0_gt", "turbo_gt")}
    for k in d:
        for x in d[k]:
            os.makedirs(x)                     # refuse to overwrite
        with open(os.path.join(OUT, k, "names.txt"), "w") as f:
            f.write("\n".join(names) + "\n")
    for i, fn in enumerate(want):
        r0, g0 = os.path.join(E0_RENDERS, fn), os.path.join(E0_GT, fn)
        for k in d:
            shutil.copyfile(r0, os.path.join(d[k][0], fn))
        shutil.copyfile(g0, os.path.join(d["e0_gt"][1], fn))
        turbo = np.array(Image.open(os.path.join(cr.TRUCK, "images", names[i])))
        tp = os.path.join(d["turbo_gt"][1], fn)
        Image.fromarray(turbo).save(tp)
        e0 = np.array(Image.open(g0).convert("RGB"))
        diff = np.abs(turbo.astype(int) - e0.astype(int))
        rep["per_view"].append({
            "i": i, "name": names[i],
            "copies_exact": all(sha(os.path.join(d[k][0], fn)) == sha(r0) for k in d) and sha(os.path.join(d["e0_gt"][1], fn)) == sha(g0),
            "sizes_ok": Image.open(r0).size == Image.open(g0).size == (turbo.shape[1], turbo.shape[0]) == (cr.IMG_W, cr.IMG_H),
            "turbo_roundtrip_exact": bool((np.array(Image.open(tp)) == turbo).all()),
            "turbo_vs_e0_frac_px_diff": round(float((diff.max(2) > 0).mean()), 5),
            "turbo_vs_e0_mean_abs": round(float(diff.mean()), 5), "turbo_vs_e0_max_abs": int(diff.max()),
            "turbo_gt_sha256": sha(tp)})
    pv = rep["per_view"]
    c["copies_exact"] = all(p["copies_exact"] for p in pv)
    c["sizes_979x546"] = all(p["sizes_ok"] for p in pv)
    c["turbo_roundtrip_exact"] = all(p["turbo_roundtrip_exact"] for p in pv)
    rep["ok"] = all(c.values())
    cr.write_json(os.path.join(LOGD, "build.json"), rep)
    print(json.dumps({"ok": rep["ok"], "checks": c,
                      "turbo_vs_e0_mean_abs_mean": sum(p["turbo_vs_e0_mean_abs"] for p in pv) / max(1, len(pv))}, indent=2))
    return rep["ok"]


def collect():
    b = cr.read_json(os.path.join(LOGD, "build.json")) or {}
    out = {"build_ok": b.get("ok") is True, "checks": {}}
    for k in ("e0_gt", "turbo_gt"):
        out[k] = cr.official_results(os.path.join(OUT, k), METHOD, os.path.join(LOGD, "metrics_%s.log" % k))
        out["checks"]["%s_results_valid" % k] = out[k]["ok"]
    pub = (cr.read_json(E0 + "/results.json") or {}).get(METHOD) or {}
    rec = out["e0_gt"]["metrics"]
    out["e0_published"] = pub
    out["e0_recomputed_minus_published"] = {k: rec.get(k, float("nan")) - pub.get(k, float("nan")) for k in ("PSNR", "SSIM", "LPIPS")}
    out["checks"]["e0_gt_reproduces_published"] = all(
        cr.finite(v) and abs(v) <= REPRO_TOL for v in out["e0_recomputed_minus_published"].values())
    t = out["turbo_gt"]["metrics"]
    out["E0_gt_swap_delta_turbo_minus_e0gt"] = {k: t.get(k, float("nan")) - rec.get(k, float("nan")) for k in ("PSNR", "SSIM", "LPIPS")}
    out["note"] = ("E0 row of the 2x2 GT-decoder sensitivity table; renders are E0's own (official render.py). "
                   "Main table GT = e0_gt. N0's row comes from collect_run (unified vs unified_gt_turbo).")
    out["all_checks_pass"] = out["build_ok"] and all(out["checks"].values())
    cr.write_json(os.path.join(LOGD, "summary.json"), out)
    print(json.dumps({k: out[k] for k in ("all_checks_pass", "checks", "e0_recomputed_minus_published",
                                          "E0_gt_swap_delta_turbo_minus_e0gt")}, indent=2))
    return out["all_checks_pass"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["build", "collect"])
    a = ap.parse_args()
    cr.require_root_and_devnull()
    os.makedirs(LOGD, exist_ok=True)
    sys.exit(0 if (build() if a.mode == "build" else collect()) else 1)


if __name__ == "__main__":
    main()
