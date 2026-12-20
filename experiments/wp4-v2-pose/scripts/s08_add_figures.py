#!/usr/bin/env python3
"""s08: put the 8 figures and their captions into the results docs (figures and captions only; no body number changes).

EN: refine-logs/orchestration/s07_results_en.md (= tool docs/results.md after s07) -> refine-logs/orchestration/s08_results_en.md
    (then copied to tool wp4v2/docs/results.md); ZH: refine-logs/orchestration/s08_zh_before_figures.md (copy of
    EXPERIMENT_RESULTS.md as s07 left it) -> refine-logs/EXPERIMENT_RESULTS.md.  Re-running gives the same output.
Each figure goes at the end of its section as
    <!-- fig:NAME -->\n![NAME](figures/NAME.png)\n\n<caption>\n<!-- /fig -->
(ZH links ../figures/NAME.png, relative to refine-logs/), captions from figures/data/captions.json.  The one sentence
that said the figures are not part of the document is replaced by one that points to them (no numbers)."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RL = ROOT / "refine-logs"
CAP = json.loads((ROOT / "figures" / "data" / "captions.json").read_text())
PLACE = [("fig_e1_cells", 2), ("fig_e2_lr", 3), ("fig_e2_curves", 3), ("fig_e3_pairs", 4), ("fig_e3_epipolar", 4),
         ("fig_selection", 5), ("fig_confirm", 5), ("fig_cost", 8)]
SENT = {"en": ("Figures are not part of this document (step s08).",
               "The figures (step s08) stand at the end of the sections they belong to;\ntheir values and captions are "
               "computed from the same run files by `scripts/make_figures.py` and checked by `scripts/figure_asserts.py` "
               "(`refine-logs/FIGURE_ASSERTS.json`)."),
        "zh": ("本文不含图（图在 s08）。",
               "图（s08 步）放在各自所属小节的末尾；\n图中数值和图注由 `scripts/make_figures.py` 从同一批运行文件算出，"
               "由 `scripts/figure_asserts.py` 核对（`refine-logs/FIGURE_ASSERTS.json`）。")}


def add(text, lang):
    old, new = SENT[lang]
    assert text.count(old) == 1, "sentence to replace not found once (%s)" % lang
    text = text.replace(old, new)
    assert "<!-- fig:" not in text
    lines = text.split("\n")
    heads = [i for i, l in enumerate(lines) if re.match(r"## \d+\.", l)]
    num = {int(re.match(r"## (\d+)\.", lines[i]).group(1)): i for i in heads}
    for sec in sorted({s for _, s in PLACE}, reverse=True):
        end = min([i for i in heads if i > num[sec]], default=len(lines))
        while end > 0 and not lines[end - 1].strip():
            end -= 1
        block = []
        for name, s in PLACE:
            if s != sec:
                continue
            link = ("figures/%s.png" if lang == "en" else "../figures/%s.png") % name
            block += ["", "<!-- fig:%s -->" % name, "![%s](%s)" % (name, link), "", CAP[name][lang], "<!-- /fig -->"]
        lines[end:end] = block
    return "\n".join(lines)


def main():
    en = add((RL / "orchestration" / "s07_results_en.md").read_text(), "en")
    (RL / "orchestration" / "s08_results_en.md").write_text(en)
    zh = add((RL / "orchestration" / "s08_zh_before_figures.md").read_text(), "zh")
    (RL / "EXPERIMENT_RESULTS.md").write_text(zh)
    print("wrote refine-logs/orchestration/s08_results_en.md and refine-logs/EXPERIMENT_RESULTS.md")


if __name__ == "__main__":
    main()
