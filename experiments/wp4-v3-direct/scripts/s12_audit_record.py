#!/usr/bin/env python3
"""s12: write one chunked-audit result file refine-logs/audit/<YYYYMMDD>_<item>[_reN].md and append audit/index.tsv.

Usage:
  s12_audit_record.py --item A1 --thread <id> --prompt P.txt --answer A.txt --effort high \
      --scope 'path[ :note]' ... [--re N]
Scope entries are paths relative to wp4-v3-direct/ (globs allowed; a directory is hashed as the sorted list of
'relpath sha256' of its files). An optional ' :note' suffix (e.g. ' :§2 (85-198)') is kept in the table only.
The verdict is parsed from the first line 'ITEM <id> VERDICT: X' of the answer; a missing line gives ERROR.
"""
import argparse, glob, hashlib, os, re, sys, datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUD = os.path.join(ROOT, "refine-logs", "audit")


def sha_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def sha_entry(path):
    full = os.path.join(ROOT, path)
    files = []
    if any(c in path for c in "*?["):
        files = sorted(p for p in glob.glob(full, recursive=True) if os.path.isfile(p))
        kind = f"glob, {len(files)} files"
    elif os.path.isdir(full):
        for d, _, fs in os.walk(full, followlinks=True):
            files += [os.path.join(d, f) for f in fs]
        files.sort()
        kind = f"dir, {len(files)} files"
    elif os.path.isfile(full):
        return sha_file(full)[:12]
    else:
        return "MISSING"
    if not files:
        return f"MISSING ({kind})"
    h = hashlib.sha256()
    for p in files:
        h.update(f"{os.path.relpath(p, ROOT)} {sha_file(p)}\n".encode())
    return f"{h.hexdigest()[:12]} ({kind})"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--item", required=True)
    ap.add_argument("--thread", required=True)
    ap.add_argument("--prompt", required=True)
    ap.add_argument("--answer", required=True)
    ap.add_argument("--effort", default="high")
    ap.add_argument("--re", type=int, default=0)
    ap.add_argument("--note", default="")
    ap.add_argument("--scope", nargs="+", required=True)
    a = ap.parse_args()
    prompt = open(a.prompt, encoding="utf-8").read().strip()
    answer = open(a.answer, encoding="utf-8").read().strip()
    m = re.search(r"ITEM\s+\S+\s+VERDICT:\s*(PASS|WARN|FAIL)\b", answer.splitlines()[0] if answer else "")
    verdict = m.group(1) if m else "ERROR"
    if verdict != "ERROR" and len(answer.split()) < 40:
        verdict = "ERROR"  # truncated / near-empty answer never counts
    now = datetime.datetime.now().astimezone()
    stamp = now.strftime("%Y%m%d")
    suffix = f"_re{a.re}" if a.re else ""
    out = os.path.join(AUD, f"{stamp}_{a.item}{suffix}.md")
    os.makedirs(AUD, exist_ok=True)
    rows = []
    for s in a.scope:
        path, _, note = s.partition(" :")
        rows.append((path.strip(), note.strip(), sha_entry(path.strip())))
    title = f"# Audit item {a.item}" + (f" — re-review {a.re}" if a.re else "")
    lines = [title, "",
             f"- Written: {now.strftime('%Y-%m-%d %H:%M:%S')} CET",
             f"- threadId: `{a.thread}`",
             f"- Reviewer: Codex `gpt-5.6-sol`, sandbox `read-only`, approval `never`, cwd `/home/ryan/ws/vamr/wp4-v3-direct`, reasoning effort `{a.effort}`",
             f"- **Verdict: {verdict}**"]
    if a.note:
        lines.append(f"- Note: {a.note}")
    lines += ["", "## Scope (sha256[:12] at write time)", "", "| entry | sha256[:12] |", "|---|---|"]
    for p, n, h in rows:
        lines.append(f"| `{p}`{(' :' + n) if n else ''} | `{h}` |")
    lines += ["", "## Prompt (verbatim)", "", "````text", prompt, "````", "", "## Answer (verbatim)", "",
              "````text", answer, "````", ""]
    with open(out, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    idx = os.path.join(AUD, "index.tsv")
    new = not os.path.exists(idx)
    with open(idx, "a", encoding="utf-8") as f:
        if new:
            f.write("item\tround\tverdict\tthread\tfile\twritten\n")
        f.write(f"{a.item}\t{a.re}\t{verdict}\t{a.thread}\t{os.path.basename(out)}\t{now.strftime('%Y-%m-%d %H:%M:%S')}\n")
    missing = [p for p, _, h in rows if h.startswith("MISSING")]
    print(f"{os.path.relpath(out, ROOT)} verdict={verdict}" + (f" MISSING={missing}" if missing else ""))
    sys.exit(0)


if __name__ == "__main__":
    main()
