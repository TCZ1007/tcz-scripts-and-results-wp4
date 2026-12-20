"""Method adapters.  Importing this package registers all of them."""
from robust3dgs.adapters import bad_gaussians, dn_splatter, dummy, robust_splatfacto, splatfacto, splatfacto_w  # noqa: F401
from robust3dgs.adapters.base import MethodAdapter, RunContext, available_adapters, get_adapter, register  # noqa: F401
