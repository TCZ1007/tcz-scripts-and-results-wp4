"""Tier-2 kernel-dispatch witness for the official 3DGS CUDA extensions.

Runs one seeded forward + backward through each compiled submodule:
  diff_gaussian_rasterization, simple_knn, fused_ssim
Prints one "WITNESS <name> ..." line per extension and a final "WITNESS ALL OK".
Exit code != 0 on any failure. Usage (inside the conda env):
  python scripts/02_kernel_witness.py
"""
import math, sys
import torch

REPO = "/home/ryan/ws/vamr/3dgs/gaussian-splatting"
sys.path.insert(0, REPO)
from utils.graphics_utils import getProjectionMatrix  # official helper

torch.manual_seed(0)
dev = torch.device("cuda")
print(f"INFO torch {torch.__version__} cuda {torch.version.cuda} "
      f"device {torch.cuda.get_device_name()} cap {torch.cuda.get_device_capability()} "
      f"arch_list {torch.cuda.get_arch_list()}")

# ---------- simple_knn ----------
from simple_knn._C import distCUDA2
pts = torch.rand(1000, 3, device=dev)
d2 = distCUDA2(pts)
assert d2.shape == (1000,) and torch.isfinite(d2).all() and (d2 > 0).all(), "distCUDA2 bad output"
print(f"WITNESS simple_knn distCUDA2 shape={tuple(d2.shape)} mean={d2.mean().item():.6f}")

# ---------- diff_gaussian_rasterization ----------
from diff_gaussian_rasterization import GaussianRasterizationSettings, GaussianRasterizer
N, H, W, fov = 2000, 128, 160, math.radians(60)
means3D = (torch.rand(N, 3, device=dev) - 0.5) * 2.0
means3D[:, 2] += 4.0                              # in front of the camera at origin
means3D.requires_grad_(True)
means2D = torch.zeros_like(means3D, requires_grad=True)
shs = (torch.randn(N, 16, 3, device=dev) * 0.3).requires_grad_(True)   # sh_degree 3
opac = torch.full((N, 1), 0.5, device=dev, requires_grad=True)
scales = torch.full((N, 3), 0.03, device=dev, requires_grad=True)
rots = torch.zeros(N, 4, device=dev); rots[:, 0] = 1.0; rots.requires_grad_(True)

view = torch.eye(4, device=dev)                   # world == camera; stored transposed like official Camera
proj = getProjectionMatrix(0.01, 100.0, fov, fov).transpose(0, 1).to(dev)
full = view.unsqueeze(0).bmm(proj.unsqueeze(0)).squeeze(0)
for aa in (False, True):
    settings = GaussianRasterizationSettings(
        image_height=H, image_width=W, tanfovx=math.tan(fov / 2), tanfovy=math.tan(fov / 2),
        bg=torch.zeros(3, device=dev), scale_modifier=1.0, viewmatrix=view, projmatrix=full,
        sh_degree=3, campos=torch.zeros(3, device=dev), prefiltered=False, debug=False, antialiasing=aa)
    img, radii, depth = GaussianRasterizer(settings)(
        means3D=means3D, means2D=means2D, opacities=opac, shs=shs, scales=scales, rotations=rots)
    loss = img.mean() + depth.mean()
    for t in (means3D, means2D, shs, opac, scales, rots):
        t.grad = None
    loss.backward()
    gnorm = sum(t.grad.abs().sum().item() for t in (means3D, shs, opac, scales, rots))
    assert img.shape == (3, H, W) and img.abs().sum() > 0, "rasterizer rendered empty image"
    assert (radii > 0).sum() > 0 and gnorm > 0 and math.isfinite(gnorm), "rasterizer backward empty"
    print(f"WITNESS diff_gaussian_rasterization aa={aa} img={tuple(img.shape)} depth={tuple(depth.shape)} "
          f"visible={(radii > 0).sum().item()} img_mean={img.mean().item():.6f} grad_abs_sum={gnorm:.6f}")

# ---------- fused_ssim ----------
from fused_ssim import fused_ssim
a = torch.rand(1, 3, 64, 64, device=dev, requires_grad=True)
b = (a.detach() + 0.05 * torch.randn_like(a)).clamp(0, 1)
s = fused_ssim(a, b)
s.backward()
assert 0 < s.item() < 1 and a.grad.abs().sum() > 0, "fused_ssim bad output"
print(f"WITNESS fused_ssim ssim={s.item():.6f} grad_abs_sum={a.grad.abs().sum().item():.6f}")

torch.cuda.synchronize()
print("WITNESS ALL OK")
