#!/usr/bin/env bash
# s01 read-only probe (no writes outside stdout): tools for the input-isolation mechanism + nerfstudio split handling
set -u
echo "== tools"; for t in strace bwrap unshare firejail ltrace; do printf '%s: ' $t; command -v $t || echo none; done
strace -V 2>/dev/null | head -1
echo "== userns"; cat /proc/sys/kernel/unprivileged_userns_clone 2>/dev/null; cat /proc/sys/kernel/apparmor_restrict_unprivileged_userns 2>/dev/null; cat /proc/sys/user/max_user_namespaces
echo "== unshare test (no fs change)"; unshare -r -m true && echo "unshare -r -m OK" || echo "unshare -r -m FAILED"
unshare -r -m sh -c 'mount -t tmpfs none /tmp 2>&1 && echo tmpfs-over-ok' 2>&1 | head -2
NS=/home/ryan/ws/vamr/nerfstudio/nerfstudio/nerfstudio
echo "== dataparser split handling"; grep -n "val_filenames\|test_filenames\|train_filenames\|has_split_files_spec\|def _get_fname\|split_files" $NS/data/dataparsers/nerfstudio_dataparser.py | head -20
sed -n 185,215p $NS/data/dataparsers/nerfstudio_dataparser.py
echo "== datamanager eval caching"; sed -n 115,130p $NS/data/datamanagers/full_images_datamanager.py; grep -n "cache_images\|eval_dataset\|def setup_eval\|cached_eval" $NS/data/datamanagers/full_images_datamanager.py | head -20
echo "== trainer eval"; grep -n "steps_per_eval\|def eval_iteration" $NS/engine/trainer.py | head
