"""Read-only (s08): wall-clock time of every WP2 GPU queue from its own log (first 'queue start' line and the
'queue done' line), written to logs/train/queue_walltimes.json. Needed because the s06 queue log is > 50 MB and
is not mirrored by sync_from_tool.sh. Stdlib only. Usage: python3 scripts/85_queue_walltimes.py"""
import datetime, glob, json, os, re
WS = '/home/ryan/ws/vamr/wp2'
PAT = re.compile(r'^=== (\S+) queue (start: (\d+) runs|done exit=(\d+))')
out = []
for p in sorted(glob.glob(os.path.join(WS, 'logs/train/queue_*.log'))):
    start = done = n = ex = None
    with open(p, 'rb') as f:
        for raw in f:
            m = PAT.match(raw.decode('utf-8', 'replace'))
            if not m:
                continue
            t = datetime.datetime.fromisoformat(m.group(1))
            if m.group(3) and start is None:
                start, n = t, int(m.group(3))
            elif m.group(4) is not None:
                done, ex = t, int(m.group(4))
    if start is None or done is None:
        raise SystemExit('incomplete queue log %s' % p)
    out.append({'log': os.path.relpath(p, WS), 'start': start.isoformat(), 'done': done.isoformat(),
                'runs_listed': n, 'exit': ex, 'wall_s': (done - start).total_seconds()})
tot = sum(q['wall_s'] for q in out)
res = {'generator': 'scripts/85_queue_walltimes.py', 'queues': out, 'total_wall_s': tot, 'total_wall_h': tot / 3600}
json.dump(res, open(os.path.join(WS, 'logs/train/queue_walltimes.json'), 'w'), indent=1)
print(json.dumps(res, indent=1))
