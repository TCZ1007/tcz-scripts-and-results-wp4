# report-site: plain-language progress report (EN / ZH)

One page, English and Chinese, for readers without a 3DGS background: what the project did, what came out and what
it means. Each experiment (WP1, WP2, WP4 rounds 1, 2 and 3) opens with a goal / process / results / meaning card,
followed by the details. The full technical documents are in [`../technical-site/`](../technical-site/README.md).

一页中英双语的通俗报告，讲项目做了什么、结果是什么、说明什么，不需要专业背景。每个实验（WP1、WP2、WP4 第一、二、三轮）开头有一张
“目标 / 做法 / 结果 / 含义”小结卡片，后面是细节。完整技术文档见 `../technical-site/`。

| File | Role |
|---|---|
| `index.html` | the page (with `assets/`) |
| `dist/artifact.html` | the same page with CSS and JS inlined; its images still load from `assets/` |
| `src/{en,zh}.html` | hand-written text, sections matched one to one between the languages |
| `src/style.css`, `src/app.js` | style, table of contents, language switch, error slider |
| `src/renders/` | validation renders of fr3 view V-far (`pose_rot`, k0, `fixed` / `so3`), converted to JPEG |
| `src/figures/` | figures taken from the experiments' own `docs/figures/` (WP1 views, WP4 drift, WP4 round 2 curves and epipolar check) and the WP4 round 2 example view (photo, renders and depth-error maps), as JPEG |
| `build.py` | checks the source of every number; builds the slider values and the charts from the report tables of WP2 v2, Replica, WP4 round 1 (`report_v2_localw/cells.csv`), round 2 (`outputs/candidate.json`, `verdict.json`) and round 3 (`refine-logs/s06_tables.json`, `s07b_tables.json`); writes `index.html`, `dist/artifact.html`, `assets/` |

Rebuild: `python3 build.py` (standard library only). Every number in the text must be traceable to an English result
document or a report table of `experiments/` (list `CORPUS` in `build.py`), or be listed in `ROUNDED` / `W43_ROUNDED` /
`TABLE` / `ALLOW` with its reason; the build also fails if a chart value no longer matches its results document.

The WP1 row links to an older online WP1 guide that is not part of this repository.
