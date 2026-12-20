#!/usr/bin/env python
"""Map nvidia-smi VRAM samples of a run's TRAIN stage to training iterations.

Usage: python scripts/31_vram_by_iter.py RUN
Reads   logs/train/RUN/vram.csv, logs/train/RUN/stages.tsv,
        outputs/RUN/events.out.tfevents.* (official TensorBoard scalar `iter_time`, one per iteration, its wall_time)
Writes  logs/train/RUN/vram_by_iter.csv  (sample epoch, MiB, iteration = linear interpolation of iteration vs wall_time)
Read-only w.r.t. official code/outputs. Must run on the host (vram.csv timestamps are host local time).
"""
import csv, os, sys, time, bisect
from tensorboard.backend.event_processing.event_accumulator import EventAccumulator

ROOT = "/home/ryan/ws/vamr/3dgs"
run = sys.argv[1]
logdir = os.path.join(ROOT, "logs/train", run)
outdir = os.path.join(ROOT, "outputs", run)

ea = EventAccumulator(outdir, size_guidance={"scalars": 0, "images": 1, "histograms": 1, "tensors": 1})
ea.Reload()
iw = sorted((e.wall_time, e.step) for e in ea.Scalars("iter_time"))
walls = [w for w, _ in iw]

st = {}
with open(os.path.join(logdir, "stages.tsv")) as f:
    for r in csv.DictReader(f, delimiter="\t"):
        st[r["stage"]] = (float(r["start_epoch"]), float(r["end_epoch"]))
t0, t1 = st["train"]

rows = []
with open(os.path.join(logdir, "vram.csv")) as f:
    for r in csv.DictReader(f):
        ts = r["timestamp"].strip()
        ep = time.mktime(time.strptime(ts[:19], "%Y/%m/%d %H:%M:%S")) + float("0" + ts[19:])
        if not (t0 <= ep <= t1):
            continue
        mib = int(r["memory_used_MiB"].strip())
        if ep <= walls[0]:
            it = None  # before first iteration (data loading / init)
        elif ep >= walls[-1]:
            it = None  # after last iteration (final save / exit)
        else:
            j = bisect.bisect_left(walls, ep)
            (wa, sa), (wb, sb) = iw[j - 1], iw[j]
            it = sa + (sb - sa) * (ep - wa) / (wb - wa) if wb > wa else sa
        rows.append((round(ep, 3), round(ep - t0, 3), mib, "" if it is None else round(it, 1)))

out = os.path.join(logdir, "vram_by_iter.csv")
with open(out, "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["epoch", "t_since_train_start_s", "memory_used_MiB", "iteration"])
    w.writerows(rows)
print(f"{run}: {len(rows)} train-stage samples, {sum(1 for r in rows if r[3] != '')} mapped to iterations "
      f"[{iw[0][1]}..{iw[-1][1]}] -> {out}")
