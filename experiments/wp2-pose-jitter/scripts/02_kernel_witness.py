"""Tier-2 kernel-dispatch witness for the nerfstudio v1.1.5 / gsplat 1.4.0 env.
# Copied unchanged 2026-11-24 from /home/ryan/ws/vamr/nerfstudio/scripts/02_kernel_witness.py (sha256 15f81dc0...).
# Copied 2026-12-01 unchanged (except this line) from /home/ryan/ws/vamr/wp1/scripts/02_kernel_witness.py (sha256 fab7bd32...).

One seeded forward + backward through gsplat.rasterization with the SAME call settings splatfacto
uses (nerfstudio/models/splatfacto.py: packed=False, near 0.01, far 1e10, render_mode "RGB+ED",
sh_degree 3, sparse_grad=False, absgrad=True, rasterize_mode "classic"), plus "antialiased".
It also reports where gsplat's CUDA backend came from (prebuilt extension vs JIT build),
the JIT build directory, the first-call (= compile, if cache is cold) time, and the -gencode
flags in the JIT build.ninja. No result is assumed; everything printed is read from the run.

Prints "WITNESS ..." lines and a final "WITNESS ALL OK"; exit code != 0 on any failure.
Usage (inside the conda env):  python scripts/02_kernel_witness.py
"""
import glob, math, os, re, sys, time
import torch

torch.manual_seed(0)
dev = torch.device("cuda")
print(f"INFO python {sys.version.split()[0]} torch {torch.__version__} cuda {torch.version.cuda} "
      f"device {torch.cuda.get_device_name()} cap {torch.cuda.get_device_capability()} "
      f"torch_arch_list {torch.cuda.get_arch_list()}")
print(f"INFO env TORCH_EXTENSIONS_DIR={os.environ.get('TORCH_EXTENSIONS_DIR', '<unset>')} "
      f"TORCH_CUDA_ARCH_LIST={os.environ.get('TORCH_CUDA_ARCH_LIST', '<unset>')} "
      f"CUDA_HOME={os.environ.get('CUDA_HOME', '<unset>')} MAX_JOBS={os.environ.get('MAX_JOBS', '<unset>')}")

import gsplat
print(f"INFO gsplat {gsplat.__version__} at {os.path.dirname(gsplat.__file__)}")

# ---------- backend origin (forces the JIT build if there is no prebuilt extension) ----------
t0 = time.time()
from gsplat.cuda import _backend
_C = _backend._C
t_backend = time.time() - t0
assert _C is not None, "gsplat CUDA backend _C is None (neither prebuilt nor JIT build worked)"
so = getattr(_C, "__file__", "<no __file__>")
from torch.utils.cpp_extension import _get_build_directory
jit_dir = _get_build_directory("gsplat_cuda", verbose=False)
origin = "JIT" if os.path.realpath(so).startswith(os.path.realpath(jit_dir)) else "prebuilt"
print(f"WITNESS gsplat_backend origin={origin} so={so} first_access_s={t_backend:.1f}")
if origin == "JIT":
    print(f"INFO gsplat JIT build dir {jit_dir}")
    ninja = os.path.join(jit_dir, "build.ninja")
    if os.path.exists(ninja):
        txt = open(ninja).read()
        gencode = sorted(set(re.findall(r"-gencode[= ]arch=\S+", txt)))
        print(f"WITNESS gsplat_jit_gencode {' '.join(gencode) if gencode else '<none found>'}")
        m = re.search(r"^nvcc = (.*)$", txt, re.M)
        print(f"INFO gsplat build.ninja nvcc = {m.group(1) if m else '?'}")

# ---------- rasterization forward + backward ----------
from gsplat import rasterization

N, H, W = 5000, 120, 160
means = ((torch.rand(N, 3, device=dev) - 0.5) * 2.0)
means[:, 2] += 4.0                                   # in front of a camera at the origin
quats = torch.randn(N, 4, device=dev)
scales = torch.log(0.005 + 0.05 * torch.rand(N, 3, device=dev))   # anisotropic, so quats get a real gradient
opac = torch.logit(torch.full((N,), 0.5, device=dev))
shs = torch.randn(N, 16, 3, device=dev) * 0.3      # sh_degree 3
params = [t.requires_grad_(True) for t in (means, quats, scales, opac, shs)]
viewmat = torch.eye(4, device=dev)[None]             # [1,4,4] world == camera
f = 0.5 * W / math.tan(math.radians(30))
K = torch.tensor([[f, 0, W / 2], [0, f, H / 2], [0, 0, 1]], device=dev)[None]

for mode in ("classic", "antialiased"):
    for p in params:
        p.grad = None
    render, alpha, info = rasterization(
        means=means, quats=quats, scales=torch.exp(scales), opacities=torch.sigmoid(opac), colors=shs,
        viewmats=viewmat, Ks=K, width=W, height=H, packed=False, near_plane=0.01, far_plane=1e10,
        render_mode="RGB+ED", sh_degree=3, sparse_grad=False, absgrad=True, rasterize_mode=mode)
    info["means2d"].retain_grad()
    rgb, depth = render[..., :3], render[..., 3:4]
    loss = rgb.mean() + 0.01 * depth.mean() + alpha.mean()
    loss.backward()
    torch.cuda.synchronize()
    finite = all(torch.isfinite(x).all().item() for x in (render, alpha))
    gnorm = {n: p.grad.abs().sum().item() for n, p in zip(("means", "quats", "scales", "opac", "sh"), params)}
    absg = info["means2d"].absgrad.abs().sum().item() if getattr(info["means2d"], "absgrad", None) is not None else float("nan")
    visible = int((info["radii"] > 0).sum().item())
    assert render.shape == (1, H, W, 4) and alpha.shape == (1, H, W, 1), f"bad shapes {render.shape} {alpha.shape}"
    assert finite, "non-finite render/alpha"
    assert rgb.abs().sum() > 0 and visible > 0, "empty render"
    assert all(math.isfinite(v) and v > 0 for v in gnorm.values()), f"zero/non-finite grads {gnorm}"
    assert math.isfinite(absg) and absg > 0, "absgrad missing or zero"
    print(f"WITNESS gsplat.rasterization mode={mode} render={tuple(render.shape)} visible={visible} "
          f"rgb_mean={rgb.mean().item():.6f} alpha_mean={alpha.mean().item():.6f} finite={finite} "
          f"grad_abs_sum={{{', '.join(f'{k}: {v:.4g}' for k, v in gnorm.items())}}} absgrad_sum={absg:.4g}")

print(f"INFO peak_cuda_mem_MiB {torch.cuda.max_memory_allocated() / 2**20:.1f}")
print("WITNESS ALL OK")
