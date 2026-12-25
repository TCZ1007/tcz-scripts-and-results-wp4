#!/usr/bin/env python3
"""Rule 23.39, addition (read only, post hoc): with the training images alone (no odometry, no video frames in between), does the method's own scope check notice the recordings on which this goes wrong, and what happens at the steps where the images do not connect?
  python -I diag_images_only_scope.py <bundle> <processes> <json>"""
import sys, json
from pathlib import Path
from multiprocessing import get_context
sys.path.insert(0, str(Path(__file__).resolve().parent))
import diag_images_only as D
import numpy as np
RT, RO, NR = D.RT, D.RO, D.NR
def one(n):
    import real_errors as RE, real_errors_v2 as R2, real_errors_v3 as R3
    F, _ = RO.half_turns(); d = RO.folder(NR.parent / "odometry", n); G, names = RO.load(d)
    gap, loops = RT.measured(n, 4); good = [q for q, s in zip(loops, RT.shares(n, 4, loops)) if s > RE.MAJORITY]
    ok, g = R3.scope(len(G), gap, good, R3.TORN); I = set(int(i) for i in R3.largest_piece(len(G), gap + good))
    M = F.inv(G[1:]) @ G[:-1]; c, r = 100 * np.linalg.norm(M[:, :3, 3], axis=1), F.rot_angle_deg(M[:, :3, :3]); t = np.array([float(q.split("/")[-1][:-4]) for q in names]); dt = np.diff(t)
    O = R2.open_steps(len(G), gap + good); near = {i for i, j, _ in gap if j == i + 1}
    return dict(name=n, ok=bool(ok), **{k: (None if v is None else float(v)) for k, v in g.items()}, images=len(G), lost=len(G) - len(I), open=[[int(i), float(c[i]), float(r[i]), float(dt[i])] for i in O], med=[float(np.median(c)), float(np.median(r)), float(np.median(dt))], p95=[float(np.percentile(c, 95)), float(np.percentile(r, 95))], no_direct=len(G) - 1 - len(near))
if __name__ == "__main__":
    old = {r["name"]: r for r in map(json.loads, open(Path(__file__).resolve().parents[1] / "outputs/diagnostics/images_only.jsonl"))}
    with get_context("spawn").Pool(int(sys.argv[2])) as p: R = list(p.imap_unordered(one, old, chunksize=1))
    json.dump(R, open(Path(sys.argv[3]), "w")); bad = lambda r: any(old[r["name"]]["e_images_only"][i] > old[r["name"]]["e_odometry"][i] + 0.5 for i in (2, 3))
    for r in sorted(R, key=lambda r: (r["ok"], r["name"])):
        if not r["ok"] or bad(r) or r["lost"] > 0.1 * r["images"]:
            print("%-34s own check %s | piece %.0f %% conflict %s torn %s | %d of %d images lost | %s | usual step %.1f cm %.1f deg %.2f s (95 %%: %.1f cm %.1f deg) | open steps: %s" % (r["name"], "passes" if r["ok"] else "REFUSES", 100 * r["piece"], r["conflict"] and "%.1f %%" % (100 * r["conflict"]), r["torn"] and "%.1f" % r["torn"], r["lost"], r["images"], "WORSE" if bad(r) else "-", *r["med"], *r["p95"], " ".join("[%.0f cm %.0f deg %.1f s]" % tuple(q[1:]) for q in r["open"][:14])))
    P = [r for r in R if r["ok"]]; print("own check with the training images alone: passes %d of %d; of these worse %s; refused %s" % (len(P), len(R), [r["name"] for r in P if bad(r)], [r["name"] for r in R if not r["ok"]]))
