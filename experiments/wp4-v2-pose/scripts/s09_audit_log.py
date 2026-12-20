#!/usr/bin/env python3
"""s09: write one chunked-audit result file (local, stdlib only).

    python3 scripts/s09_audit_log.py ITEM THREAD_ID PROMPT_FILE ANSWER_FILE SCOPE_FILE [--re N]

-> refine-logs/audit/<YYYYMMDD>_<ITEM>[_reN].md with: threadId, model/sandbox/effort, the prompt sent (verbatim), the raw
answer (verbatim), the VERDICT line found in the answer (or ERROR if none), and sha256[:12] of every scope entry.
SCOPE_FILE: one path per line, relative to wp4-v2-pose/; '#' comments; a ':<range>' suffix (line range or section) is
kept in the listing but not hashed; a glob entry is hashed as the sha256 of the sorted "<sha256>  <path>" lines of its
matches (count given). Also appends one line to refine-logs/audit/index.tsv.
"""
import datetime
import glob
import hashlib
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def scope_rows(scope_file):
    rows = []
    for line in open(scope_file, encoding="utf-8"):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        path, _, rng = line.partition(" :")
        path = path.strip()
        full = os.path.join(ROOT, path)
        if any(c in path for c in "*?["):
            ms = sorted(glob.glob(full))
            if not ms:
                rows.append((line, "MISSING(glob 0)"))
                continue
            agg = "".join(f"{sha(m)}  {os.path.relpath(m, ROOT)}\n" for m in ms)
            rows.append((line, f"{hashlib.sha256(agg.encode()).hexdigest()[:12]} (glob, {len(ms)} files)"))
        elif os.path.isfile(full):
            rows.append((line, sha(full)[:12]))
        else:
            rows.append((line, "MISSING"))
    return rows


def main():
    a = sys.argv[1:]
    re_n = None
    if "--re" in a:
        i = a.index("--re")
        re_n = int(a[i + 1])
        del a[i:i + 2]
    item, thread, pf, af, sf = a
    prompt = open(pf, encoding="utf-8").read()
    answer = open(af, encoding="utf-8").read()
    m = re.search(r"ITEM\s+\S+\s+VERDICT:\s*(PASS|WARN|FAIL)\b", answer)
    verdict = m.group(1) if m else "ERROR (no VERDICT line)"
    if not answer.strip():
        verdict = "ERROR (empty answer)"
    now = datetime.datetime.now()
    name = f"{now:%Y%m%d}_{item}" + (f"_re{re_n}" if re_n else "") + ".md"
    out = os.path.join(ROOT, "refine-logs", "audit", name)
    rows = scope_rows(sf)
    with open(out, "w", encoding="utf-8") as f:
        f.write(f"# Audit item {item}" + (f" — re-review {re_n}" if re_n else "") + "\n\n")
        f.write(f"- Written: {now:%Y-%m-%d %H:%M:%S} CET\n- threadId: `{thread}`\n")
        f.write("- Reviewer: Codex `gpt-5.6-sol`, sandbox `read-only`, approval `never`, cwd `/home/ryan/ws/vamr/wp4-v2-pose`\n")
        f.write(f"- **Verdict: {verdict}**\n\n## Scope (sha256[:12] at write time)\n\n| entry | sha256[:12] |\n|---|---|\n")
        for line, h in rows:
            f.write(f"| `{line}` | `{h}` |\n")
        f.write("\n## Prompt (verbatim)\n\n````text\n" + prompt.rstrip() + "\n````\n\n## Answer (verbatim)\n\n````text\n" + answer.rstrip() + "\n````\n")
    with open(os.path.join(ROOT, "refine-logs", "audit", "index.tsv"), "a", encoding="utf-8") as f:
        f.write(f"{now:%Y-%m-%dT%H:%M:%S}\t{item}\t{re_n or 0}\t{verdict}\t{thread}\t{name}\n")
    print(name, verdict)


if __name__ == "__main__":
    main()
