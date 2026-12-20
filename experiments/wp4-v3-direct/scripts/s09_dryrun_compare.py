"""compare the val-mode s09 table copies (outputs/test/dryrun_val/) with the val tables of s03/s06/s07/s07b: every number
must be equal; keys that only name the generator, a time or a source path are skipped (listed)."""
import json
import math
import sys
from pathlib import Path

O = Path("/data/vamr/wp4v3/outputs")
D = O / "test" / "dryrun_val"
PAIRS = [(O / "exp1/tables/s03_tables.json", D / "exp1/s03_tables.json"), (O / "s06/s06_tables.json", D / "s06/s06_tables.json"),
         (O / "s07/s07_tables.json", D / "s07/s07_tables.json"), (O / "s07b/s07b_tables.json", D / "s07b/s07b_tables.json"),
         (O / "s07b/s07b_spot.json", D / "s07b/s07b_spot.json"),
         (O / "exp1/tables/fig2_branch_diffs.json", D / "exp1/fig2_branch_diffs.json")]
SKIP = {"time", "generated", "source", "code", "title", "split", "sources", "n_sources", "tables_json_sha256", "note"}


def walk(a, b, path, out):
    if isinstance(a, dict) and isinstance(b, dict):
        for k in set(a) | set(b):
            if k in SKIP:
                out["skipped"].add(k)
                continue
            if k not in a or k not in b:
                out["diff"].append((path + "/" + str(k), "key only in one"))
                continue
            walk(a[k], b[k], path + "/" + str(k), out)
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            out["diff"].append((path, "len %d vs %d" % (len(a), len(b))))
        for i, (x, y) in enumerate(zip(a, b)):
            walk(x, y, "%s[%d]" % (path, i), out)
    elif isinstance(a, float) and isinstance(b, float):
        out["n_num"] += 1
        if not (a == b or (math.isnan(a) and math.isnan(b))):
            out["diff"].append((path, a, b))
    else:
        if isinstance(a, (int, float)):
            out["n_num"] += 1
        if a != b and not (isinstance(a, str) and isinstance(b, str) and ("/eval_v3/" in a or a.endswith(".json") or a.endswith(".npz"))):
            out["diff"].append((path, str(a)[:80], str(b)[:80]))


ok = True
for a, b in PAIRS:
    out = {"diff": [], "skipped": set(), "n_num": 0}
    walk(json.loads(a.read_text()), json.loads(b.read_text()), "", out)
    print("%s: numbers compared %d, differences %d, skipped keys %s" % (b.name, out["n_num"], len(out["diff"]), sorted(out["skipped"])))
    for d in out["diff"][:8]:
        print("   ", d)
    ok &= not out["diff"]
md = [(O / "s06/s06_tables.md", D / "s06/s06_tables.md"), (O / "s07/s07_tables.md", D / "s07/s07_tables.md"),
      (O / "s07b/s07b_tables.md", D / "s07b/s07b_tables.md"), (O / "exp1/tables/s03_tables.md", D / "exp1/s03_tables.md")]
for a, b in md:
    la, lb = a.read_text().splitlines(), b.read_text().splitlines()
    nd = sum(1 for x, y in zip(la, lb) if x != y) + abs(len(la) - len(lb))
    print("%s md: lines %d vs %d, differing lines %d (header lines name the split / generator)" % (b.name, len(la), len(lb), nd))
print("DRYRUN_COMPARE", "PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
