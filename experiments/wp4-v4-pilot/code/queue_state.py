"""rows of every stage of the training queue by configuration and state (read only);  started by queue_state.sh with the folder of the driver"""
import collections, os, sys
os.environ["V23_SPEC_DIR"] = sys.argv[1]; sys.path.insert(0, sys.argv[1]); sys.dont_write_bytecode = True
import final_v23 as FV
SP = FV.SP
for stage in SP.STAGES:
    n, per = collections.Counter(), collections.defaultdict(collections.Counter)
    for sub, k, s, cid, m in FV.stage_rows([stage], SP.SEEDS):
        q = FV.row_state(s, cid, k, m)[0].split(":")[0]; n[q] += 1; per[m][q] += 1
    print("%-13s %-55s %s" % (stage, dict(n), {m: dict(v) for m, v in per.items() if set(v) - {"done", "reuse"}}))
