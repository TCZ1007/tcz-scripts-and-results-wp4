"""Reads the N2 checkpoint (never modifies it); writes only outputs/<RUN>/pose_adjustment_per_cam.json. Exports per-training-camera pose correction of N2 (SO3xR3) from the final checkpoint.
Same math as collect_run.pose_adjustment_stats; also checks that the summary equals run_meta.json.
Usage (workspace root, env nerfstudio): python scripts/50_export_pose_per_cam.py N2_truck_camopt"""
import json, os, sys
import torch
from nerfstudio.cameras.lie_groups import exp_map_SO3xR3

run = sys.argv[1]
ws = "/home/ryan/ws/vamr/nerfstudio"
run_dir = os.path.join(ws, "outputs", run, "splatfacto", "run")
ckpt = os.path.join(run_dir, "nerfstudio_models", "step-000029999.ckpt")
state = torch.load(ckpt, map_location="cpu")["pipeline"]
keys = [k for k in state if k.endswith("camera_optimizer.pose_adjustment")]
assert len(keys) == 1, keys
pa = state[keys[0]].float()
m = exp_map_SO3xR3(pa)
t = m[:, :, 3].norm(dim=1)
ang = torch.rad2deg(torch.acos(((m[:, 0, 0] + m[:, 1, 1] + m[:, 2, 2] - 1) / 2).clamp(-1, 1)))
scale = float(json.load(open(os.path.join(run_dir, "dataparser_transforms.json")))["scale"])
st = lambda x: {"min": float(x.min()), "mean": float(x.mean()), "median": float(x.median()), "max": float(x.max())}
summ = {"rotation_deg": st(ang), "translation_ns_units": st(t), "translation_colmap_units": st(t / scale)}
ref = json.load(open(os.path.join(ws, "logs", "train", run, "run_meta.json")))["camera_pose_adjustment"]
match = all(abs(summ[g][k] - ref[g][k]) <= 1e-9 * max(1.0, abs(ref[g][k])) for g in summ for k in summ[g])
out = {"run": run, "checkpoint": ckpt, "key": keys[0], "n_cameras": int(pa.shape[0]), "dataparser_scale": scale,
       "summary": summ, "summary_equals_run_meta": bool(match),
       "note": "index = camera index in the nerfstudio train dataset (cam_idx); rotation from acos of trace (float32)",
       "rotation_deg": [float(x) for x in ang], "translation_ns_units": [float(x) for x in t],
       "translation_colmap_units": [float(x) / scale for x in t],
       "raw_se3_6d": [[float(v) for v in row] for row in pa]}
dst = os.path.join(ws, "outputs", run, "pose_adjustment_per_cam.json")
json.dump(out, open(dst, "w"), indent=1)
print(dst, "n", out["n_cameras"], "summary_equals_run_meta", match)
sys.exit(0 if match else 1)
