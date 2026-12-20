# Environments

One conda environment per method family. Exact resolved versions are pinned in the
`*.pip-freeze.txt` files (and `r3dgs.conda-export.yml` for the conda side of the main env).
Verified on WSL2 Ubuntu 26.04, RTX 5070 Ti Laptop GPU (Blackwell, sm_120), driver CUDA 13.5.

| Env | Recipe | Python | PyTorch | CUDA toolkit | Nerfstudio | gsplat | Used by |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `r3dgs` | `setup_r3dgs.sh` | 3.11.18 | 2.13.0+cu129 | 12.9 (nvcc 12.9.86), gcc 14.4.0 | 1.1.5 | 1.5.3 | `splatfacto`, `robust_splatfacto`, runner, evaluator |
| `r3dgs-sfw` | `setup_external.sh splatfacto_w` | same | same | same | 1.1.5 | 1.4.0 | `splatfacto_w` |
| `r3dgs-dn` | `setup_external.sh dn_splatter` | same | same | same | 1.1.3 | 1.0.0 | `dn_splatter` |
| `r3dgs-bad` | `setup_external.sh bad_gaussians` | same | same | same | 1.0.3 | 0.1.11 | `bad_gaussians` |

External sources are cloned to `third_party/` at these commits: splatfacto-w `119a3bf`,
dn-splatter `97588b4`, BAD-Gaussians `bdd8b3e`.

## Things that are not obvious

- **No sudo is needed.** Compiler, CUDA toolkit and libusb come from conda-forge.
- **gsplat has no prebuilt wheel for this GPU and PyTorch.** It compiles its CUDA code
  the first time it is used in an environment (15 to 20 minutes with two jobs).
- **Limit compile jobs.** One nvcc job peaks at about 3 GB of RAM. gsplat's default is 10
  parallel jobs, which exhausts a 16 GB WSL machine and makes WSL shut down (this
  happened once). Every environment therefore sets `MAX_JOBS=2`.
- **Environment variables stored in each env** (`conda env config vars list -n <env>`):
  `CUDA_HOME`, `CPATH` (conda keeps CUDA headers in `targets/x86_64-linux/include`),
  `LIBRARY_PATH`, `TORCH_CUDA_ARCH_LIST=12.0`, `MAX_JOBS=2`, and for the external envs
  `TORCH_EXTENSIONS_DIR` (each needs its own gsplat build).
- **numpy must stay below 2** (Nerfstudio 1.1.5 dependencies). An unconstrained
  `pip install` of a new package can upgrade it silently.
- **`pip check` reports conflicts on purpose**: gsplat 1.5.3 against Nerfstudio's pin of
  1.4.0 in the main env; in the external envs the old Nerfstudio versions were installed
  with `--no-deps` on top of newer dependencies.
- **`robust3dgs` is installed only in `r3dgs`.** For other environments the runner puts
  the package on `PYTHONPATH`, so the `robust-splatfacto` plugin is not registered there.
- **PyTorch >= 2.6 refuses to unpickle Nerfstudio checkpoints by default.** Our export
  allowlists the few numpy types involved (`robust3dgs/compat.py`); `ns-eval` and
  `ns-render` from the command line still fail in these environments.
