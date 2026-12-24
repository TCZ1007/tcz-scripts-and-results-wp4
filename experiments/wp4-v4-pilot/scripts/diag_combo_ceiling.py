"""Why is the gain of Method B smaller when exposure changes are added to a heading drift?  Post hoc, report only, reads the scores in the repository:

    python scripts/diag_combo_ceiling.py

For every combination of a pose error with an image degradation it prints, per scene and paired over the seeds,
  gain     Method B minus Frozen on the combination, and the same on the pose error alone;
  to exact Method B on the combination minus Frozen with exact poses and the same image degradation, and Method B on the pose error alone minus
           Clean.  If the correction itself were worse, this distance would grow; if the image degradation only lowers what any map can reach, it
           stays the same while the gain shrinks.
Standard library only.
"""
import json
import statistics as st
from pathlib import Path

M = json.load(open(Path(__file__).resolve().parent.parent / "outputs" / "final_v23" / "final_v23.json", encoding="utf-8"))["metrics"]


def diff(c1, m1, c2, m2, s):
    return [M["%s|%s|%s|%s" % (c1, m1, s, k)]["psnr"] - M["%s|%s|%s|%s" % (c2, m2, s, k)]["psnr"] for k in "456"]


print("dB, median of k4 to k6 (single seeds)".ljust(46) + "combination".ljust(32) + "pose error alone")
for combo in ("mix5+exp5", "mix5+blur6", "yaw5+exp5", "yaw5+blur6"):
    pose, image = combo.split("+")
    for s, name in (("fr1", "desk"), ("fr3", "office")):
        for label, a, b in (("gain", diff(combo, "e1h", combo, "frozen", s), diff(pose, "e1h", pose, "frozen", s)),
                            ("to exact", diff(combo, "e1h", image, "frozen", s), diff(pose, "e1h", "clean", "frozen", s))):
            print("%-12s %-7s %-24s" % (combo, name, label) + "".join(("%+.2f (%s)" % (st.median(x), " ".join("%+.2f" % y for y in x))).ljust(32) for x in (a, b)))
