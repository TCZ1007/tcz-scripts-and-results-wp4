"""Compatibility shims between Nerfstudio 1.1.5 and recent PyTorch."""
from __future__ import annotations


def allow_nerfstudio_checkpoint_globals() -> None:
    """Let ``torch.load(weights_only=True)`` read Nerfstudio checkpoints.

    PyTorch >= 2.6 defaults to ``weights_only=True``.  Nerfstudio checkpoints
    contain a few numpy scalars (scheduler state), which the safe unpickler
    rejects.  We keep the safe unpickler and allowlist exactly those numpy
    types instead of disabling the check.
    """
    import numpy as np
    import torch

    allowed = [np.dtype, np.ndarray]
    try:
        from numpy.core.multiarray import _reconstruct, scalar  # numpy 1.x
    except Exception:  # numpy 2.x
        from numpy._core.multiarray import _reconstruct, scalar
    allowed += [scalar, _reconstruct]
    for name in ("Float64DType", "Float32DType", "Int64DType", "Int32DType", "BoolDType"):
        if hasattr(np.dtypes, name):
            allowed.append(getattr(np.dtypes, name))
    # BAD-Gaussians stores its camera trajectories as pypose Lie tensors.
    try:
        import inspect

        import pypose.lietensor.lietensor as lt

        allowed += [obj for _, obj in inspect.getmembers(lt, inspect.isclass) if obj.__module__ == lt.__name__]
    except Exception:
        pass  # pypose is only present in the BAD-Gaussians environment
    torch.serialization.add_safe_globals(allowed)
