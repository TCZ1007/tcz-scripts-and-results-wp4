"""Post hoc summary (reads the reference poses only for the errors): what Method B of the report (sixth version, rule 23.40) does with
errors that are NOT the jitter and drift of the main experiment.  Poses only, no maps.  Source: outputs/diagnostics/sixth_version_*.json(l),
seventh_version_test.jsonl (its columns for the sixth version), sixth_version_main.json."""
import json, sys, statistics as st
from pathlib import Path
D = Path(sys.argv[1])
rd = lambda n: [json.loads(l) for l in open(D / n, encoding="utf-8")]
T = rd("sixth_version_test.jsonl")
NAMES = dict(accurate="accurate poses", y5="yaw drift L5", d5="translation drift L5", slow="heading rate that changes slowly + random walk", cam="gyroscope bias, axis fixed in the camera",
             jy5="mixed jitter L5 + yaw drift L5", jd5="mixed jitter L5 + translation drift L5", jaccurate="mixed jitter L5",
             rgbd="real RGB-D odometry", w1="replayed wheel odometry 1", w2="replayed wheel odometry 2", w3="replayed wheel odometry 3", w4="replayed wheel odometry 4")
med = lambda x: st.median(x)
print("A. 20 recordings that were never used to develop Method B (ETH3D 8, ICL-NUIM 6, Replica 6), one seed, k4.  RMSE of the centres (cm) and of the rotation (deg), no alignment.")
print("   Counted: at least 10 loop closures and an input error of at least 2 cm or 1 deg.  'worse' = 0.5 cm or 0.5 deg above the input.  'anew' = the input was judged useless and the whole path measured from the images.")
for k, n in NAMES.items():
    r = [x for x in T if x["input"] == k and x["loops"] >= 10 and (k == "accurate" or x["e_input"][0] >= 2 or x["e_input"][1] >= 1)]
    if not r: continue
    i = (med([x["e_input"][0] for x in r]), med([x["e_input"][1] for x in r])); b = (med([x["e_sixth"][0] for x in r]), med([x["e_sixth"][1] for x in r]))
    a = (med([x["e_sixth"][2] for x in r]), med([x["e_sixth"][3] for x in r]))
    w = [x["name"] for x in r if x["e_sixth"][0] > x["e_input"][0] + .5 or x["e_sixth"][1] > x["e_input"][1] + .5]
    print("   %-46s n=%2d  input %5.1f cm %5.2f deg -> B %4.1f cm %4.2f deg (aligned %.1f, %.2f)  worse %d  returned %d  anew %d" % (n, len(r), *i, *b, *a, len(w), sum(x["same_sixth"] for x in r), sum(x["measured_again"] for x in r)))
V = rd("seventh_version_test.jsonl")
print("\nB. Same recordings, drift of the size L3 and L4 (columns of the sixth version)")
for k, n in dict(y3="yaw drift L3", d3="translation drift L3", y4="yaw drift L4", d4="translation drift L4", iy4="mixed jitter L4 + yaw drift L4", id4="mixed jitter L4 + translation drift L4").items():
    r = [x for x in V if x["input"] == k and x["loops"] >= 10]
    if not r: continue
    w = sum(x["e_sixth"][0] > x["e_input"][0] + .5 or x["e_sixth"][1] > x["e_input"][1] + .5 for x in r)
    c = [x for x in r if not x["same_sixth"]]
    print("   %-40s n=%2d  input %.2f cm %.2f deg -> B %.2f cm %.2f deg, returned %d, worse %d;  where corrected: %.2f cm %.2f deg -> %.2f cm %.2f deg" % (n, len(r), med([x["e_input"][0] for x in r]), med([x["e_input"][1] for x in r]), med([x["e_sixth"][0] for x in r]), med([x["e_sixth"][1] for x in r]), len(r) - len(c), w,
          *( [med([x["e_input"][0] for x in c]), med([x["e_input"][1] for x in c]), med([x["e_sixth"][0] for x in c]), med([x["e_sixth"][1] for x in c])] if c else [0] * 4)))
print("\nC. Desk and office (k4), other forms and other knowledge.  how: moved = whole input moved, foreign = calibration from other cameras, coupled = see code, norate / nowalk = the matching part of the drift model removed")
for f in ("sixth_version_audit.json", "sixth_version_forms.json"):
    for x in json.load(open(D / f, encoding="utf-8")):
        print("   %-7s %-8s %-9s input %5.1f cm %4.2f deg -> %5.2f cm %4.2f deg   %s" % (x["scene"], x["input"], x["how"], *x["input_error"], *(x.get("result") or x.get("sixth")), "(as in the report %.2f, %.2f)" % tuple(x["stored"]) if x.get("stored") else ""))
