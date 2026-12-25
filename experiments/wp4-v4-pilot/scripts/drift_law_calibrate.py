#!/usr/bin/env python3
"""Rule 23.40: how large is the error of the image measurements?  Measured like the error of any sensor, on recordings whose poses are known: for every recording the law is read on all
OTHER recordings of the same camera, so its own reference is never used for it.  Position (cm) and rotation (deg) apart:
    two images with change of view T (cm), R (deg)                    square = still + a T^2 + b R^2
Same fit as in drift_law.py (nonnegative parts, composite likelihood).  "spread" is how much the size varies between those recordings (rms of the logarithm of the factor that fits the
squares of one recording best).  Inside WSL with the bundle environment, about a minute:
    drift_law_calibrate.py <bundle> <processes> <laws.json> <same | foreign> [<recording>...]
foreign: from all recordings of the OTHER cameras instead, to see how much the method depends on this measurement"""
import json
import math
import sys
from multiprocessing import get_context
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import real_errors_test as RT  # noqa: E402
import numpy as np  # noqa: E402

RO, W0 = RT.RO, Path.home() / "wp4v4p"
NAMES = """desk office fr1_360 fr1_desk2 fr1_floor fr1_plant fr1_room fr1_rpy fr1_teddy fr1_xyz fr2_desk fr2_desk_with_person fr2_rpy fr2_xyz fr3_nostructure_texture_near_withloop
fr3_sitting_halfsphere fr3_sitting_rpy fr3_structure_texture_far fr3_structure_texture_near fr3_teddy eth_cables_1 eth_einstein_global_light_changes_2 eth_kidnap_1 eth_mannequin_face_2
eth_planar_2 eth_planar_3 eth_table_3 eth_table_4 nui_lr1 nui_lr2 nui_lr3 nui_of0 nui_of2 nui_of3 rep_office0 rep_office2 rep_office3 rep_room0 rep_room1 rep_room2""".split()
for _d in (W0 / "realdrift/seq").iterdir():
    if _d.name.startswith(RT.OTHER):
        RO.REC.setdefault(_d.name, (_d.name, _d, 100 + sum(map(ord, _d.name))))


def camera(name):
    """fr1, fr2, fr3: the three Kinects of the TUM benchmark; eth, nui, rep: ETH3D, ICL-NUIM, Replica"""
    return {"desk": "fr1", "office": "fr3"}.get(name, name.split("_")[0])


def errors(name):
    """squared errors of the loops against the reference (position, rotation) and their change of view"""
    import drift_law as DL
    import drift_steps as DS
    import real_errors as RE
    RO.half_turns()
    G, _ = RO.load(RO.folder(W0 / "odometry", name))
    gap, loops = RT.measured(name, 4)
    L = DS.some_loops([q for q, s in zip(loops, RT.shares(name, 4, loops)) if s > RE.MAJORITY])
    gap, _ = RT.measured(name, 4, True)
    im = DL.Images(G, gap, L, {})
    return {"name": name, "loops": [q[:len(L)] for q in im.compare(G)], "view": DL.view(im.Zi)}


def law(R):
    import drift_law as DL
    out = {}
    for h, u in enumerate(("cm", "deg")):
        V, y = np.concatenate([r["view"] for r in R]), np.concatenate([r["loops"][h] for r in R])
        c, _ = DL.fit(y, V, 0.0)
        size = [DL.fit(r["loops"][h], (r["view"] @ c)[:, None], 0.0)[0][0] for r in R]
        out[u] = {"still": c[0], "view": [c[1], c[2]], "spread": float(np.sqrt(np.mean(np.log(size) ** 2)))}
    return out


def main():
    same, names = {"same": True, "foreign": False}[sys.argv[4]], sys.argv[5:] or NAMES
    with get_context("spawn").Pool(int(sys.argv[2])) as p:
        R = p.map(errors, names, chunksize=1)
        jobs = [[r for r in R if r["name"] != n and (camera(r["name"]) == camera(n)) == same] for n in names]
        L = dict(zip(names, p.map(law, jobs, chunksize=1)))
    Path(sys.argv[3]).write_text(json.dumps(L, indent=1))
    for n in names:
        print("%-38s" % n, " | ".join("%s: still %.2f, %.1f %% of the translation, %.3f per deg, spread %.2f" % (u, math.sqrt(q["still"]), 100 * math.sqrt(q["view"][0]), math.sqrt(q["view"][1]), q["spread"]) for u, q in L[n].items()))


if __name__ == "__main__":
    main()
