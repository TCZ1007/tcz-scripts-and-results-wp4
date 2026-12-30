"""Writes APPENDIX.md and the two appendix CSV files from the records of the experiment (no GPU needed):   python wp4_final_results/make_appendix_results.py"""
from make_final_results import HERE, SCENES, SEEDS, SPLITS, delta as _d, load, med, name as _name, num, sig, table, two, write, KIND  # noqa: F401

KIND["dsc"] = "尺度漂移"
CFG = {"frozen": "Frozen", "b6": "Method B", "nf": "Method A (H)", "nf_depth": "A + Depth", "nf_e": "A + E", "nf_depth_e": "A + Depth + E", "nfL_depth_e": "A, step L, + Depth + E",
       "nfS_depth_e": "A, step S, + Depth + E", "nfD_depth_e": "A, step D, + Depth + E", "frozen_depth": "Frozen + Depth", "robust": "Robust (simplified pose graph)",
       "robust_plain": "Robust, no exposure gain", "plain": "Frozen, no exposure gain", "e1s_plain": "Method B, no exposure gain", "e1hqs": "Method B, drift corrected again after jitter",
       "b3": "Method B, earlier jitter correction (B3)", "e1h": "Form of the drift known"}
JIT, SCALE = ("rot", "trans", "mix"), ["dsc3", "dsc4", "dsc5", "mix3+dsc3", "mix4+dsc4", "mix5+dsc5"]
A_DRIFT = ["yaw3", "yaw4", "yaw5", "dtr3", "dtr4", "dtr5"]      # rule 23.46
SHOW = "混合抖动 + 平移漂移 + 曝光 + 模糊，都是 L4"
name = lambda c: SHOW if c == "show4" else _name(c)
get = lambda sp, c, m, s, k: SPLITS[sp].get("%s|%s|%s|%d" % (c, m, s, k))
def diff(sp, c, a, b, s, q="psnr"):
    return med([get(sp, c, a, s, k)[q] - get(sp, c, b, s, k)[q] for k in SEEDS if get(sp, c, a, s, k) and get(sp, c, b, s, k)])
def value(sp, c, m, s, q):
    return med([get(sp, c, m, s, k)[q] for k in SEEDS if get(sp, c, m, s, k) and get(sp, c, m, s, k).get(q) is not None])
both = lambda c, a, b: [two(lambda s: diff(sp, c, a, b, s), sig) for sp in ("val", "test")]


def main():
    q = ("psnr", "ssim", "lpips", "centre_rmse_cm", "rot_rms_deg")
    cut = lambda x: "" if x is None else "%.4f" % x
    conds = list(dict.fromkeys(k.split("|")[0] for k in SPLITS["val"]))
    keys = [(sp, c, m, s) for sp in SPLITS for c in conds for m in CFG for s in SCENES if any(get(sp, c, m, s, k) for k in SEEDS)]
    head = ["condition", "method", "config", "scene"]
    write("appendix_scores_per_seed.csv", ["split", *head, "seed", *q], [[sp, c, CFG[m], m, SCENES[s], k, *(cut(get(sp, c, m, s, k).get(x)) for x in q)] for sp, c, m, s in keys for k in SEEDS if get(sp, c, m, s, k)])
    write("appendix_scores_median.csv", ["split", *head, *q, "psnr_minus_frozen"], [[sp, c, CFG[m], m, SCENES[s], *(cut(value(sp, c, m, s, x)) for x in q), cut(diff(sp, c, m, "frozen", s))]
                                                                                  for sp, c, m, s in keys if all(get(sp, c, m, s, k) for k in SEEDS)])
    H2 = ["条件", "验证集", "测试集"]
    strong, jit = ["clean", "rot5", "trans5", "mix5"], [k + l for l in "345" for k in JIT]
    ab = table(["条件", "B 减 A，验证集", "B 减 A，测试集", "B 减（A + Depth + E），验证集", "B 减（A + Depth + E），测试集"], [[name(c), *both(c, "b6", "nf"), *both(c, "b6", "nf_depth_e")] for c in ["clean"] + jit])
    step = "\n\n".join("%s：\n\n%s" % (t, table(["条件", "H", "L", "S", "D"], [[name(c), *(two(lambda s: diff(sp, c, "b6", m, s), sig) for m in ("nf_depth_e", "nfL_depth_e", "nfS_depth_e", "nfD_depth_e"))] for c in strong]))
                       for sp, t in (("val", "验证集"), ("test", "测试集")))
    poses = table(["条件", "H", "L", "S", "D", "Method B"], [[name(c), *("%s、%s" % tuple(two(lambda s: value("val", c, m, s, x), num) for x in ("centre_rmse_cm", "rot_rms_deg")) for m in ("nf_depth_e", "nfL_depth_e", "nfS_depth_e", "nfD_depth_e", "b6"))] for c in strong])
    loss = table(["条件", "Depth，A 上", "E，A 上", "Depth，Frozen 上"], [[name(c), *(two(lambda s: diff("test", c, a, b, s), sig) for a, b in (("nf_depth", "nf"), ("nf_e", "nf"), ("frozen_depth", "frozen")))] for c in ["clean"] + jit])
    t = {(r["cid"], r["other"]): r for r in load("final_v23/final_v23.json")["tto_b_minus"]}
    tto = table(["条件", "Method B 减", "优化前", "优化后"], [[name(c), {**CFG, "ext": "ORB-SLAM3（规则 23.5 的摆放）"}[m], *(two(lambda s: r[w][s], sig) for w in ("before", "after"))] for (c, m), r in t.items() if r["n_after"] == 6 and (c, m) != ("clean", "frozen")])
    lost = lambda c, m, s: med([get("test", "clean", "frozen", s, k)["psnr"] - get("test", c, m, s, k)["psnr"] for k in SEEDS])
    scale = table(["条件", "B 减 Frozen，验证集", "B 减 Frozen，测试集", "Frozen 比 Clean 低，测试集", "Method B 比 Clean 低，测试集"], [[name(c), *both(c, "b6", "frozen"), *(two(lambda s: lost(c, m, s)) for m in ("frozen", "b6"))] for c in SCALE])
    spose = table(["条件", "输入（Frozen）", "Method B"], [[name(c), *("%s、%s" % tuple(two(lambda s: value("val", c, m, s, x), num) for x in ("centre_rmse_cm", "rot_rms_deg")) for m in ("frozen", "b6"))] for c in SCALE])
    adrift = table(["条件", "（A + Depth + E）减 Frozen，验证集", "（A + Depth + E）减 Frozen，测试集", "B 减（A + Depth + E），验证集", "B 减（A + Depth + E），测试集"],
                   [[name(c), *both(c, "nf_depth_e", "frozen"), *both(c, "b6", "nf_depth_e")] for c in A_DRIFT])
    apose = table(["条件", "输入（Frozen）", "A + Depth + E", "Method B"], [[name(c), *("%s、%s" % tuple(two(lambda s: value("val", c, m, s, x), num) for x in ("centre_rmse_cm", "rot_rms_deg")) for m in ("frozen", "nf_depth_e", "b6"))] for c in A_DRIFT])
    show = table(H2, [[SHOW, *both("show4", "b6", "frozen")]])
    abl = [[("%s，%s" % (t, name(c))), *both(c, a, b)] for t, a, b, cs in (
        ("曝光增益（B 减不带增益的 B）", "b6", "e1s_plain", strong + ["exp5"]), ("曝光增益（Robust 减不带增益的）", "robust", "robust_plain", strong), ("B 减 Robust", "b6", "robust", strong),
        ("B 减早期的抖动修正（B3）", "b6", "b3", ["rot3", "rot4", "rot5"]), ("修完抖动再修一次漂移，减 B", "e1hqs", "b6", ["rot5", "trans5", "mix5", "mix5+exp5", "mix5+blur6", "rot5+trans3", "rot3+trans5"]),
        ("B 减事先知道漂移形式的版本", "b6", "e1h", ["yaw4", "yaw5", "dtr4", "dtr5", "mix5+yaw5", "mix5+dtr5", "yaw5+exp5", "yaw5+blur6"])) for c in cs]
    doc = (HERE / "APPENDIX.template.md").read_text(encoding="utf-8")
    for a, b in {"AB": ab, "STEP": step, "POSES": poses, "LOSS": loss, "TTO": tto, "SCALE": scale, "SPOSE": spose, "SHOW": show, "ADRIFT": adrift, "APOSE": apose, "ABL": table(["比较", "验证集", "测试集"], abl)}.items():
        assert "{{%s}}" % a in doc; doc = doc.replace("{{%s}}" % a, b)
    (HERE / "APPENDIX.md").write_text(doc, encoding="utf-8", newline="\n")
    print(doc)


if __name__ == "__main__":
    main()
