#!/usr/bin/env python3
"""s03, plan §4.1 revision V1: write $OUT/gate_s03_k23_accepted.json once (refuses to overwrite).
Records the user's decision as relayed by the orchestrator, the K2/K3 numbers of attempt c and of the rerun, and the
sha256 of every K2/K3 input (from `wp4v2_queue.py k23-inputs`).  The accepted values are the rerun's (the run folders
that are in place now); the gate compares them with the values it recomputes.
Usage on tool: python3 s03_write_k23_acceptance.py <OUT> <k23_inputs.json>"""
import json
import os
import sys
import time

out, inputs_file = sys.argv[1], sys.argv[2]
dst = os.path.join(out, "gate_s03_k23_accepted.json")
if os.path.exists(dst):
    sys.exit("%s exists: written once" % dst)


def vals(p):
    r = json.load(open(p))
    return {"d": float(r["d_ab"]["d"]), "tolerance": float(r["tolerance"]), "pass": bool(r["pass"]),
            "d_a_rerun": float(r["d_a_rerun"]["d"]), "lr_trace_max_rel": r["lr_trace_max_rel"],
            "lr_trace_complete": r["lr_trace_complete"], "adam_pose_equal": r["adam_pose_equal"], "source": p}


C = os.path.join(out, "_s03_attempt_c_T003-T005", "checks")
k2_now = vals(os.path.join(out, "checks", "K2.json"))
k3_now = vals(os.path.join(out, "checks", "K3_after_K2_fail.json"))
inputs = json.load(open(inputs_file))
doc = {
    "decision": {
        "accepted": True,
        "user_words": "A吧",
        "date": "2026-12-15",
        "relayed_by": "orchestrator session local_2d9f6ac4 (WP4 v2 实验计划), message received 2026-12-15 ~00:53 CET",
        "question": ("s03 K2/K3 gate: attempt c K3 FAIL (2.489e-3 > 2.401e-3), rerun of T003-T005 (user: '重跑 3 个 smoke 再判') "
                     "K2 FAIL (1.296e-3 > 3.943e-4) with K3 PASS; options A = accept K2/K3 as noise-limited GPU "
                     "non-determinism (plan revision after the data, acceptance file bound to the input sha256), "
                     "B = revise the K2/K3 rule, C = other"),
        "meaning": ("plan revision V1 made AFTER seeing the K2/K3 results; evidence: 11 H-configuration smokes in 3 noise "
                    "clusters, every configuration in more than one cluster (checks/K23_pairwise_diag_c2.json)"),
        "plan": "refine-logs/EXPERIMENT_PLAN.md §4.1 'Revision V1 (after data)'; refine-logs/DECISIONS.md row V1",
    },
    "k2": {"accepted_values": {k: k2_now[k] for k in ("d", "tolerance", "pass")},
           "rerun": k2_now, "attempt_c": vals(os.path.join(C, "K2.json"))},
    "k3": {"accepted_values": {k: k3_now[k] for k in ("d", "tolerance", "pass")},
           "rerun": k3_now, "attempt_c": vals(os.path.join(C, "K3.json"))},
    "evidence": ["checks/K23_pairwise_diag.json", "checks/K23_pairwise_diag_c2.json", "checks/K3_diag_attempt_b.json",
                 "checks/K2_diag_attempt_b.json"],
    "inputs": inputs,
    "written": time.strftime("%F %T %z"),
}
with open(dst, "w") as fh:
    json.dump(doc, fh, indent=1, ensure_ascii=False)
print("wrote %s: K2 accepted %s, K3 accepted %s, %d input files" % (dst, doc["k2"]["accepted_values"],
                                                                    doc["k3"]["accepted_values"], len(inputs)))
