"""Does the 'prep' re-estimation reproduce the stored project edges (outputs/loops/gap_*, loops_*) and s05's numbers?"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402

import fd_common as C  # noqa: E402


def main():
    out = {}
    for scene in sys.argv[1].split(","):
        k = 3
        S = C.scene_info(scene)
        G = S["G"]
        st = np.load(str(C.PILOT / "outputs/loops" / ("gap_%s_k%d.npz" % (scene, k))))
        mine = np.load(str(C.OUT / ("gap_%s_prep_k%d.npz" % (scene, k))))
        r = {}
        for v in ("kabsch", "reproj_all"):
            a = {tuple(p): Z for p, Z in zip(st[v + "_pairs"], st[v + "_Z"])}
            b = {tuple(p): Z for p, Z in zip(mine["pairs"], mine[v + "_Z"])}
            com = sorted(set(a) & set(b))
            r[v] = {"n_stored": len(a), "n_mine": len(b), "n_common": len(com),
                    "max_abs_diff": float(max(np.abs(a[p] - b[p]).max() for p in com))}
            r[v + " slopes stored"] = C.slopes([(i, j, Z) for (i, j), Z in sorted(a.items())], G)
            r[v + " slopes mine"] = C.slopes([(i, j, Z) for (i, j), Z in sorted(b.items())], G)
        p = C.OUT / ("loops_%s_prep_k%d.npz" % (scene, k))
        if p.exists():
            st = np.load(str(C.PILOT / "outputs/loops" / ("loops_%s_k%d.npz" % (scene, k))))
            mine = np.load(str(p))
            a = {tuple(p): Z for p, Z in zip(st["pairs"], st["Z"])}
            b = {tuple(p): Z for p, Z in zip(mine["pairs"], mine["reproj_all_Z"])}
            com = sorted(set(a) & set(b))
            r["loops"] = {"n_stored": len(a), "n_mine": len(b), "n_common": len(com),
                          "max_abs_diff": float(max(np.abs(a[q] - b[q]).max() for q in com))}
        out[scene] = r
    print(json.dumps(out, indent=1))
    json.dump(out, open(C.OUT / ("s1_check_repro_%s.json" % sys.argv[1].replace(",", "_")), "w"), indent=1)


if __name__ == "__main__":
    main()
