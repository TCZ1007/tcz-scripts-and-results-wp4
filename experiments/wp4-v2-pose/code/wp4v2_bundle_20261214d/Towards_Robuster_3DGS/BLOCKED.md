# Blocked items

Things that could not be done, with what was tried. Empty sections mean nothing is blocked.

## Open

(none)

## Worked around

- **WSL shut down during a gsplat compile (2026-11-16).** gsplat 1.4.0 was being compiled
  for the Splatfacto-W environment with its default of 10 parallel jobs; each nvcc job
  needs about 3 GB and the machine has 15 GB. Retried with `MAX_JOBS=2`: built in 15
  minutes with a 6.9 GB peak. `MAX_JOBS=2` is now set in all four environments.
- **Splatfacto-W crashed at its first densification step with gsplat 1.5.3** (shape
  mismatch: gsplat 1.5 returns two radii per Gaussian). Its environment uses gsplat 1.4.0.
- **BAD-Gaussians export failed to load its checkpoint** (pypose types rejected by
  PyTorch's safe loader). The allowlist in `robust3dgs/compat.py` now includes them.

- **No sudo.** System packages (compiler, CUDA toolkit, libusb) were installed from conda-forge inside the env instead.
- **Disabling PyTorch safe checkpoint loading globally** (`TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD=1`) was refused by the session's permission system. Replaced by a narrow allowlist of numpy types (`robust3dgs/compat.py`); the safe loader stays on.
