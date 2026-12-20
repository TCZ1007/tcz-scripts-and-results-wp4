#!/usr/bin/env python3
"""s10b: apply the two planned English wording fixes (A4-1, A4-5) to docs/results.md.
Backs up to logs/s10/results.md.pre_s10b first; each replacement must match exactly once."""
import shutil, sys, pathlib
ws = pathlib.Path('/home/ryan/ws/vamr/wp2')
doc = ws / 'docs/results.md'
bak = ws / 'logs/s10/results.md.pre_s10b'
if bak.exists():
    sys.exit('backup already exists, refusing')
shutil.copy2(doc, bak)
t = doc.read_text(encoding='utf-8')
reps = [
    ("E0's training config differs from B0's only in the data path and the\n",
     "E0's training config differs from B0's only in the run name, the data path and the\n"),
    ("- Fixed views: at ℓ_tol the INIT and clean renders are visually indistinguishable and the V-mid depth-error maps differ\n"
     "  only locally. At L_hi the renders are similarly blurred with fragments at different places; the V-mid depth-error maps\n"
     "  of INIT have larger high-error (yellow) regions (top left and right for `init_rot_1deg_d0`; top left and bottom right\n"
     "  for `init_trn_4cm_d0`).\n",
     "- Fixed views: at ℓ_tol the INIT and clean renders are visually very similar and the V-mid depth-error maps differ\n"
     "  only locally. At L_hi the renders are similarly blurred with fragments at different places; the V-mid depth-error maps\n"
     "  of INIT have slightly more high-error (yellow) area overall, at different places (for `init_rot_1deg_d0` more at the\n"
     "  top left and less at the top right; for `init_trn_4cm_d0` more at the bottom left and less at the top left).\n"),
]
for old, new in reps:
    n = t.count(old)
    if n != 1:
        sys.exit(f'expected 1 match, got {n}: {old[:60]!r}')
    t = t.replace(old, new)
doc.write_text(t, encoding='utf-8')
print('EDIT OK')
