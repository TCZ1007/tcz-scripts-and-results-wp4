"""WP4 round-4 pilot back ends B3 and E1 (experiments/wp4-v4-pilot/FROZEN_RULES_v4_pose.md, sections 3, 8 and 9).

Ported from the pilot's CPU scripts (scripts/s00_diag.py, s03_loops.py, s04_backends.py, s06_explore_rotonly.py and
sim_loop_drift/fastpg.py) so that they run inside round 3's P-solve sandbox: every input is the training package, its
frame pool and the match caches; no reference pose is read anywhere in this package.
"""
