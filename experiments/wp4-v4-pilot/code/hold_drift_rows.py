"""Rule 23.27, supplement of 2026-12-25: keeps Method B's trainings on inputs with drift out of the queue until it is decided which version Method B is to be.  Only the marks "input checked"
(outputs/final_v23/cellcheck/<cell>.json) are moved to cellcheck_held/, together with a list (HELD.txt); the queue then sees these rows as not ready and goes on with the others.  Nothing is
deleted.  Inside WSL with the bundle environment:
    hold_drift_rows.py            only lists the rows
    hold_drift_rows.py --go       holds them (only while another method is being trained)
    hold_drift_rows.py --back     puts them back; the queue trains them as before"""
import json, os, subprocess, sys, time
from pathlib import Path
F = Path.home() / "wp4v4p/outputs/final_v23"; DRV = F / "driver/5259635ec86e"; os.environ["V23_SPEC_DIR"] = str(DRV); sys.path.insert(0, str(DRV)); sys.dont_write_bytecode = True
import final_v23 as FV
SP = FV.SP; H = F / "cellcheck_held"
if "--back" in sys.argv:
    for p in sorted(H.glob("*_e1h*.json")): os.rename(p, FV.CELLCHK / p.name)
    print("put back"); sys.exit()
rows = []
for sub, k, s, cid, m in FV.stage_rows(["levels", "followup", "ablation", "show"], SP.SEEDS):
    if m in ("e1h", "e1hqs") and SP.has_drift(cid) and FV.row_state(s, cid, k, m)[0] == "ready":
        rows.append((sub, k, s, cid, m, FV.traj_dir(s, cid, k, FV.CONFIG[m][1]).name))
n = {}
for r in rows: n[(r[0], r[4], r[3])] = n.get((r[0], r[4], r[3]), 0) + 1
for q, v in n.items(): print("%-3s %-6s %-12s %d" % (*q, v))
print(len(rows), "trainings,", len({r[5] for r in rows}), "marks")
now = subprocess.run("pgrep -af 'robust3dgs.v3.train_v3' | grep -v bwrap | head -1 | grep -o -- '--pkg [^ ]* --k [0-9] --method [a-z0-9_]*'", shell=True, capture_output=True, text=True).stdout.strip(); print("training now:", now or "nothing")
assert all((FV.CELLCHK / (r[5] + ".json")).exists() for r in rows)
if "--go" in sys.argv:
    assert "--method frozen" in now, "between two trainings; try again"
    H.mkdir(exist_ok=True)
    for name in sorted({r[5] for r in rows}): os.rename(FV.CELLCHK / (name + ".json"), H / (name + ".json"))
    (H / "HELD.txt").write_text("held %s: rows of Method B on inputs with drift, not trained until the new Method B is decided (user, 2026-12-25). Put back: move the json files to ../cellcheck/\n" % time.strftime("%Y-%m-%dT%H:%M:%S") + "\n".join("%s k%d %s %s %s %s" % r for r in rows) + "\n")
    st = {}
    for sub, k, s, cid, m in FV.stage_rows(["levels", "followup", "ablation", "show"], SP.SEEDS):
        q = FV.row_state(s, cid, k, m)[0].split(":")[0]; st[(sub, m, q)] = st.get((sub, m, q), 0) + 1
    for q in sorted(st): print(q, st[q])
