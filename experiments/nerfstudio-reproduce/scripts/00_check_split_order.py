#!/usr/bin/env python
"""Check whether nerfstudio's colmap split (COLMAP image-ID order, idx % 8 == 0) picks the same
test views as official 3DGS (filename order, idx % 8 == 0) for a COLMAP scene.
Read-only. Usage: python 00_check_split_order.py <scene_dir> [<official_split_file>]
Uses the official 3DGS COLMAP reader (gaussian-splatting/scene/colmap_loader.py), unchanged."""
import sys, os
sys.path.insert(0, "/home/ryan/ws/vamr/3dgs/gaussian-splatting")
from scene.colmap_loader import read_extrinsics_binary

scene = sys.argv[1]
imgs = read_extrinsics_binary(os.path.join(scene, "sparse/0/images.bin"))
by_id = [imgs[k].name for k in sorted(imgs)]          # nerfstudio v1.1.5: sorted(im_id_to_image.keys())
by_name = sorted(by_id)                                # official 3DGS: sorted(cam_names)
ns_test = [n for i, n in enumerate(by_id) if i % 8 == 0]
gs_test = [n for i, n in enumerate(by_name) if i % 8 == 0]
print(f"images: {len(by_id)}  id order == name order: {by_id == by_name}")
print(f"test views nerfstudio(id order): {len(ns_test)}  official(name order): {len(gs_test)}")
print(f"same test set: {set(ns_test) == set(gs_test)}")
diff = sorted(set(ns_test) ^ set(gs_test))
if diff:
    print("only in nerfstudio:", sorted(set(ns_test) - set(gs_test)))
    print("only in official:  ", sorted(set(gs_test) - set(ns_test)))
if len(sys.argv) > 2:
    ref = [l.strip() for l in open(sys.argv[2]) if l.strip()]
    print(f"official split file matches name-order recomputation: {sorted(ref) == sorted(gs_test)}")
print("first 10 by id:", by_id[:10])
