# technical-site: all VAMR documents in one bilingual page (EN / ZH)

One page holds a home page plus, per sub-experiment, its English result documents, their Chinese translations and a
figure gallery. The language switch (top right) stays on the same section.

一个网页收录全部子实验：首页 + 每个子实验的英文文档、中文译文和图表页。右上角切换语言，切换时停留在同一节。

## Open / 打开

`index.html` and `assets/` belong together. Open `index.html` directly, or serve the folder:

```bash
python3 -m http.server 8765 --directory sites/technical-site     # from the repository root
```

Addresses: `#home`, `#<project>/<doc>/<heading-anchor>`, e.g. `#wp2v2/results`.

## Sources / 内容来源

| Part | Source |
|---|---|
| Home page | `src/home/en.md`, `src/home/zh.md` (hand-written; every number of the English home page must appear in an experiment document) |
| English documents | read directly from `../../experiments/<name>/README.md` and `docs/*.md` (paths in `PROJECTS` of `build.py`) |
| Chinese documents | `src/<project>/zh/*.md`, translated by hand; headings keep the English anchors |
| Figures | copied from each experiment's `docs/figures/` into `assets/<project>/figures/` |

English is authoritative. 英文为准，中文是译文。

## Rebuild / 重新生成

```bash
cd sites/technical-site
python3 -m venv .venv && .venv/bin/pip install markdown-it-py      # once
.venv/bin/python build.py
```

Before writing `index.html` the build checks, and stops on any failure: each Chinese document has the same headings
(count and levels) as its English one; every number, inline-code span and code block of an English document also
appears in its Chinese version; every internal link and every figure resolves; each gallery has the expected number of
figures; no table is rendered as plain text; every number of the English home page appears in an experiment document.
