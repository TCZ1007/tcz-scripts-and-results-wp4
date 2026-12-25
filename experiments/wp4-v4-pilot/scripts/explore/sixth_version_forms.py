"""post hoc audit of the sixth version (rule 23.40), second part: what does each of the two kinds of drift that it can recognise contribute on the inputs that have this form?
WP2: heading drift = a constant angle per metre about an axis fixed in the room; translation drift = a random walk.  Poses only, k4, CPU; the reference is read for the printed errors only.
  norate, nowalk     the sixth version without its constant rate / without its random walk
Other forms of drift were planned too and stopped (user: not needed); the one that had finished stays in the output: turning = heading drift whose rate changes along the path, office.
For comparison on the same input: everything measured again from the images and the earlier Method B.  Inside WSL with the bundle environment:   sixth_version_forms.py <processes> <out.json>"""
import sys, json, inspect
from multiprocessing import get_context
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent)); sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import numpy as np
from sixth_version_audit import W, D, NAME, CELL

def ban(DL, parts):
    """growth() without some of its explanations; order there: nothing, rate (room), rate (camera), walk, walk + rate (room), walk + rate (camera)"""
    s = inspect.getsource(DL.growth); a = "value, walk, rate = np.array(out).T\n"; assert s.count(a) == 1
    DL.BAN = np.array([1e9 * (i in parts) for i in range(6)]); exec(s.replace(a, a + "    value = value + BAN\n"), DL.__dict__)

def one(q):
    import sixth_version_main as M, real_errors_test as RT, real_errors_v6 as R6, real_errors_v6_test as T6, drift_law as DL
    from robust3dgs.v4p import heldout_decide as HD
    s, c, how = q; RT.RO.half_turns(); _, _, G, X, gap, loops, share, points, _ = M.load(str(W / "outputs" / s / "traj" / (CELL[s][c] + "_e1h"))); E = lambda P: [round(float(v), 3) for v in RT.DT._errors(P, G)[:2]]
    law = json.loads((D / "image_error_laws.json").read_text())[NAME[s]]
    if how == "norate": ban(DL, (1, 2, 4, 5))
    if how == "nowalk": ban(DL, (3, 4, 5))
    dec, _, V, g = R6.decide(X, gap, loops, share, points, [law["cm"], law["deg"]])
    return {"scene": NAME[s], "input": c, "how": how, "decision": dec, "drift_step": bool(g["used"]), "measured_again": bool(g.get("again")), "input_error": E(X), "sixth": E(V), "again": E(T6.again(X, gap, loops, share)[1]),
            "old_B": E(HD.decide(X.copy(), gap, loops)[1]), "share": [v["share"] for v in g["read"]] if g.get("read") else None}

def safe(q):
    try: return one(q)
    except Exception as e: return {"job": q, "error": repr(e)}

if __name__ == "__main__":
    J = [(s, c, h) for c, h in (("yaw5", "norate"), ("dtr5", "nowalk")) for s in CELL]; R = []
    with get_context("spawn").Pool(int(sys.argv[1])) as p:
        for r in p.imap_unordered(safe, J, chunksize=1): R.append(r); print(json.dumps(r), flush=True); Path(sys.argv[2]).write_text(json.dumps(R, indent=1))
