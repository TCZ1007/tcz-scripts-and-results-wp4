import sys
p, lang = sys.argv[1], sys.argv[2]
s = open(p).read()
R = {"en": ("As row means, the higher pose learning rate makes a large difference only at the largest level of the window. so3hi − so3 is +4.40 dB at pose_rot L5 and +2.74 dB at pose_trans L5. At L3–L4 and on clean the two are within 0.2 dB. With 1e-3 the ATE of the learned trajectory is higher than with 1e-4 in every cell except pose_trans L5.",
            "As row means, so3hi (1e-3) is well above so3 (1e-4) only at the largest level of the window: so3hi − so3 is +4.40 dB at pose_rot L5 and +2.74 dB at pose_trans L5. At L3–L4 and on clean the two are within 0.2 dB. The so3hi trajectory has a higher ATE than the so3 trajectory (learning rate 1e-3 against 1e-4) in every cell except pose_trans L5. The so3 runs are WP2 checkpoints, mostly trained on va, while the so3hi runs were trained on tool, so these differences are not attributed to the learning rate alone (§10)."),
     "zh": ("按行平均看，位姿学习率调高只在窗口的最大一档上有大的差别：pose_rot L5 上 so3hi − so3 是 +4.40 dB，pose_trans L5 上是 +2.74 dB。在 L3–L4 和 clean 上，两者相差不超过 0.2 dB。用 1e-3 时学到的轨迹 ATE 比 1e-4 高，只有 pose_trans L5 例外。",
            "按行平均看，so3hi（1e-3）只在窗口的最大一档上明显高于 so3（1e-4）：pose_rot L5 上 so3hi − so3 是 +4.40 dB，pose_trans L5 上是 +2.74 dB。在 L3–L4 和 clean 上，两者相差不超过 0.2 dB。so3hi 学到的轨迹 ATE 比 so3 高（学习率 1e-3 对 1e-4），只有 pose_trans L5 例外。so3 的 run 是 WP2 的 checkpoint，大多在 va 上训练，so3hi 是在 tool 上训练的，所以这些差别不只归因于学习率（§10）。")}
old, new = R[lang]
assert s.count(old) == 1
open(p, "w").write(s.replace(old, new))
