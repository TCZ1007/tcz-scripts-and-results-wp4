"""Run WP4 methods under the WP2 v2 protocol so results compare directly with WP2.

Same inputs (WP2 condition folders, split, normalisation, depth-initialised point
cloud), same seeds, same ``ns-train`` settings and the same evaluation as WP2
v2's ``s04_30_evaluate.py`` (unaligned / SE(3)-aligned scores), plus one extra
score type: test-time pose optimisation (``tto``) of the held-out cameras with
the map frozen.  See ``robust3dgs/wp2/README.md``.

Modules: ``protocol`` (paths, naming, geometry ported from WP2), ``train``,
``evaluate``, ``plan``.  Compatible with Python 3.8 (WP2's cluster environment).
"""
