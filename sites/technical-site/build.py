#!/usr/bin/env python3
"""Build the one bilingual (EN / ZH) site for all VAMR sub-experiments.

One page (index.html) holds a home page plus, per sub-experiment ("project"), its deliverable documents in
English and Chinese and a figures gallery.

English  : read directly from each project's mirror (../<project>-reproduce/remote-mirror/), so a re-build always
           picks up the current English text. The home page's English text is src/home/en.md.
Chinese  : src/<project>/zh/*.md and src/home/zh.md, translated by hand (note-taking translation rules). Headings get
           the SAME ids as the English headings (matched by order), so links and the language switch land on the
           same section in both languages.
Output   : index.html + assets/<project>/figures/*.png.

Checks before writing (the build fails if any check fails):
  * each ZH doc has the same number of headings, at the same levels, as its EN doc;
  * every number and every inline-code span of an EN doc also appears in its ZH doc;
  * every fenced code block of an EN doc appears verbatim in its ZH doc;
  * every internal link resolves to a known doc and an existing heading id;
  * every image exists; each project's gallery has the expected number of figures;
  * every number on the home page (EN) appears in at least one project's EN documents (no invented numbers).

Usage: <python with markdown-it-py> build.py        (see README.md)
"""
import html
import json
import os
import posixpath
import re
import shutil
import sys
import time

from markdown_it import MarkdownIt

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, "..", ".."))  # repo root (sites/technical-site/..)
OUT_HTML = os.path.join(HERE, "index.html")
OUT_ASSETS = os.path.join(HERE, "assets")

STD_TITLES = {
    "en": {"readme": "Overview", "environment": "Environment", "training": "Training", "evaluation": "Evaluation",
           "results": "Results", "discussion": "Discussion", "reference": "Paper reference", "figures": "Figures",
           "data": "Data"},
    "zh": {"readme": "概览", "environment": "环境搭建", "training": "训练", "evaluation": "评测",
           "results": "结果", "discussion": "讨论", "reference": "论文参考数字", "figures": "图表",
           "data": "数据"},
}
STD_DOCS = [  # (doc id, EN path relative to the mirror root = the doc's virtual path, ZH file)
    ("readme", "README.md", "README.md"),
    ("environment", "docs/environment.md", "environment.md"),
    ("training", "docs/training.md", "training.md"),
    ("evaluation", "docs/evaluation.md", "evaluation.md"),
    ("results", "docs/results.md", "results.md"),
    ("discussion", "docs/discussion.md", "discussion.md"),
]

# Order = order in the sidebar and on the home page. "figures" is the generated gallery (from results.md).
PROJECTS = [
    {"id": "3dgs", "mirror": "experiments/3dgs-reproduce",
     "name": {"en": "Official 3DGS", "zh": "官方 3DGS"},
     "docs": STD_DOCS + [("reference", "docs/reference/paper_3dgs_tables.md", "reference.md")],
     "order": ["readme", "environment", "training", "evaluation", "results", "discussion", "figures", "reference"],
     "n_figures": 7},
    {"id": "nerfstudio", "mirror": "experiments/nerfstudio-reproduce",
     "name": {"en": "Nerfstudio splatfacto", "zh": "Nerfstudio splatfacto"},
     "docs": STD_DOCS,
     "order": ["readme", "environment", "training", "evaluation", "results", "discussion", "figures"],
     "n_figures": 5},
    # WP1: README + data / evaluation / results (+ gallery of the 4 figures of results.md §8); n_figures 0 = no gallery
    {"id": "wp1", "mirror": "experiments/wp1-tum-baseline",
     "name": {"en": "WP1 TUM RGB-D baseline", "zh": "WP1 TUM RGB-D 基线"},
     "docs": [("readme", "README.md", "README.md"), ("data", "docs/data.md", "data.md"),
              ("evaluation", "docs/evaluation.md", "evaluation.md"), ("results", "docs/results.md", "results.md")],
     "order": ["readme", "data", "evaluation", "results", "figures"],
     "n_figures": 4},
    # WP2 v2: README + 6 docs; results.md embeds 16 figures (4 groups, one shared italic caption per group) and links
    # 24 render figures inside one caption paragraph. Gallery mode "groups": one section per caption group, a card
    # per figure (embedded or linked), so all 40 figures appear. Linked PNGs are copied to assets/ like images.
    {"id": "wp2v2", "mirror": "experiments/wp2-v2-degradations",
     "name": {"en": "WP2 v2 degradations", "zh": "WP2 v2 扰动实验"},
     "docs": [("readme", "README.md", "README.md"), ("data", "docs/data.md", "data.md")] + STD_DOCS[1:],
     "order": ["readme", "data", "environment", "training", "evaluation", "results", "discussion", "figures"],
     "n_figures": 40, "gallery": "groups"},
    # WP2 Replica (s10 of wp2-replica): README + 6 docs; results.md §10 links its 30 figures from caption paragraphs that
    # start with a bold title (no embedded images). Gallery mode "groups_strong" = "groups" with <strong> as the caption
    # tag; linked PNGs are copied to assets/ like images. s17: plus the 4 fine-round figures of results §11.9, each a list
    # item that links one PNG (34 figures).
    {"id": "wp2replica", "mirror": "experiments/wp2-replica",
     "name": {"en": "WP2 on Replica", "zh": "WP2 Replica 对照"},
     "docs": [("readme", "README.md", "README.md"), ("data", "docs/data.md", "data.md")] + STD_DOCS[1:],
     "order": ["readme", "data", "environment", "training", "evaluation", "results", "discussion", "figures"],
     "n_figures": 34, "gallery": "groups_strong"},
    # WP4 round 1 (wp4-correction s06-s08): only docs/results.md so far (no README / delivery docs yet), so the
    # sidebar starts at Results. Its 13 figures: 5 single images and one paragraph of 8 images, each followed by a
    # paragraph that starts with a bold caption title ("groups_strong"). HTML comments (<!-- check:… -->,
    # <!-- fig:… -->, markers for the number check) are removed before rendering.
    {"id": "wp4", "mirror": "experiments/wp4-correction",
     "name": {"en": "WP4 correction (round 1)", "zh": "WP4 校正（第一轮）"},
     "docs": [("results", "docs/results.md", "results.md")],
     "order": ["results", "figures"],
     "n_figures": 13, "gallery": "groups_strong"},
    # WP4 round 2 (wp4-v2-pose s10): only docs/results.md (no README / delivery docs), so the sidebar starts at Results.
    # Its 8 figures are single images, each followed by a paragraph that starts with a bold caption title; gallery mode
    # "groups_strong" as in round 1 (one section per figure, caption shown once). ZH = refine-logs/EXPERIMENT_RESULTS.md
    # with the figure paths changed from ../figures/ to figures/ only.
    {"id": "wp4v2", "mirror": "experiments/wp4-v2-pose",
     "name": {"en": "WP4 pose refinement (round 2)", "zh": "WP4 位姿校正（第二轮）"},
     "docs": [("results", "docs/results.md", "results.md")],
     "order": ["results", "figures"],
     "n_figures": 8, "gallery": "groups_strong",
     # inline code that names the other language's file (EN points at the ZH copy, ZH at the EN one); the ZH text is
     # kept byte-equal to EXPERIMENT_RESULTS.md, so these two spans are exempt from the inline-code check, nothing else
     "zh_code_exempt": {"results": ["wp4-v2-pose/refine-logs/EXPERIMENT_RESULTS.md", "wp4-v2-pose/scripts/"]}},
    # WP4 round 3 (wp4-v3-direct s13): only docs/results.md, sidebar starts at Results. Its 9 figures are single images,
    # each followed by a plain caption paragraph (no bold or italic title), so gallery mode "plain": one card per figure,
    # titled with the figure's file name, caption below. ZH = refine-logs/EXPERIMENT_RESULTS.md with the figure paths
    # changed from ../figures/ to figures/ only.
    {"id": "wp4v3", "mirror": "experiments/wp4-v3-direct",
     "name": {"en": "WP4 direct rendering (round 3)", "zh": "WP4 直接渲染（第三轮）"},
     "docs": [("results", "docs/results.md", "results.md")],
     "order": ["results", "figures"],
     "n_figures": 9, "gallery": "plain",
     # the ZH caption of fig_main_traj writes "90th percentile" in words (第九十百分位数); the ZH text stays byte-equal
     # to EXPERIMENT_RESULTS.md, so this one number is exempt from the number check, nothing else
     "zh_num_exempt": {"results": ["90"]},
     # render-only fix, both languages: the x_seg table header has a bare |…| (absolute value) inside a cell, which
     # splits the cell and breaks the table; escape exactly that header cell (each string must occur exactly once)
     "md_fixes": {"results": [("| |common shift| fr1 / fr3 (cm) |", "| \\|common shift\\| fr1 / fr3 (cm) |"),
                              ("| |共同位移| fr1 / fr3（cm） |", "| \\|共同位移\\| fr1 / fr3（cm） |")]}},
]
PROJ = {p["id"]: p for p in PROJECTS}
for p in PROJECTS:
    p["en_root"] = os.path.join(REPO, p["mirror"])
    p["zh_root"] = os.path.join(HERE, "src", p["id"], "zh")
    p["path2id"] = {vp: did for did, vp, _ in p["docs"]}

md = MarkdownIt("commonmark", {"html": False, "linkify": False, "typographer": False}).enable("table")
NUM = r"(?<![\w.])\d+(?:[.,]\d+)*"
errors = []


def slugify(text):
    """GitHub-style heading slug."""
    t = html.unescape(re.sub(r"<[^>]+>", "", text)).strip().lower()
    t = re.sub(r"[^\w\- ]", "", t)
    return t.replace(" ", "-")


def strip_fences(src):
    return re.sub(r"^[ \t]*```.*?^[ \t]*```[ \t]*$", "", src, flags=re.M | re.S)


def fences(src):
    blocks = re.findall(r"^([ \t]*)```[^\n]*\n(.*?)^[ \t]*```", src, flags=re.M | re.S)
    return ["\n".join(l[len(ind):] if l.startswith(ind) else l for l in body.rstrip("\n").split("\n"))
            for ind, body in blocks]


def check_translation(tag, en_src, zh_src, code_exempt=(), num_exempt=()):
    miss = sorted(set(re.findall(NUM, en_src)) - set(re.findall(NUM, zh_src)) - set(num_exempt))
    if miss:
        errors.append(f"[{tag}] numbers in EN but not in ZH: {miss}")
    code = r"`([^`\n]+)`"
    miss = sorted(set(re.findall(code, strip_fences(en_src))) - set(re.findall(code, strip_fences(zh_src)))
                  - set(code_exempt))
    if miss:
        errors.append(f"[{tag}] inline code in EN but not in ZH: {miss}")
    zf = fences(zh_src)
    for b in fences(en_src):
        if b not in zf:
            errors.append(f"[{tag}] fenced block missing/changed in ZH: {b[:60]!r}")


def resolve(pid, vpath, href):
    """Link target -> (project, doc, anchor) or None. Home links name the project first: 3dgs/README.md#x."""
    path, _, anchor = href.partition("#")
    if not path:
        return pid, None, anchor
    if pid == "home":
        first, _, rest = path.partition("/")
        if first not in PROJ:
            return None
        tp, tgt = first, posixpath.normpath(rest)
    else:
        tp, tgt = pid, posixpath.normpath(posixpath.join(posixpath.dirname(vpath), path))
    did = PROJ[tp]["path2id"].get(tgt)
    return (tp, did, anchor) if did else None


def render(pid, did, vpath, src, lang, en_ids=None, img_root=None):
    """Markdown -> HTML with prefixed heading ids, rewritten links and image paths."""
    body = md.render(re.sub(r"<!--.*?-->[ \t]*\n?", "", src, flags=re.S))   # WP4: check/figure marker comments
    # <details><summary>…</summary> … </details> in the docs (raw HTML is otherwise escaped)
    body = re.sub(r"<p>&lt;details&gt;&lt;summary&gt;(.*?)&lt;/summary&gt;</p>", r'<details><summary>\1</summary>', body)
    body = body.replace("<p>&lt;/details&gt;</p>", "</details>")
    heads, ids, seen, idx = [], [], {}, [0]
    tag = f"{pid}/{did}/{lang}"

    def head(m):
        lvl, inner = int(m.group(1)), m.group(2)
        if en_ids is None:
            s = slugify(inner)
            if s in seen:
                seen[s] += 1
                s = f"{s}-{seen[s]}"
            else:
                seen[s] = 0
        elif idx[0] >= len(en_ids) or en_ids[idx[0]][0] != lvl:
            errors.append(f"[{tag}] heading #{idx[0]+1} (h{lvl}) does not match the EN structure")
            s = slugify(inner)
        else:
            s = en_ids[idx[0]][1]
        idx[0] += 1
        ids.append((lvl, s))
        if lvl in (2, 3):
            heads.append((lvl, s, re.sub(r"<[^>]+>", "", inner)))
        return f'<h{lvl} id="{lang}--{pid}--{did}--{s}">{inner}</h{lvl}>'

    body = re.sub(r"<h([1-6])>(.*?)</h\1>", head, body, flags=re.S)
    if en_ids is not None and idx[0] != len(en_ids):
        errors.append(f"[{tag}] {idx[0]} headings, EN has {len(en_ids)}")

    links = []

    def link(m):
        href = html.unescape(m.group(1))
        if re.match(r"^(https?:|mailto:)", href):
            return f'<a href="{html.escape(href)}" target="_blank" rel="noopener">'
        if re.match(r"^[^#:]+\.png$", href) and p_links_png(pid):   # link to a figure file (WP2 v2 renders)
            return f'<a href="{copy_fig(pid, did, vpath, href, img_root, tag)}" target="_blank" rel="noopener">'
        r = resolve(pid, vpath, href)
        if r is None:
            errors.append(f"[{tag}] link to unknown file: {href}")
            return '<a class="dead">'
        tp, tdoc, anchor = r
        tdoc = tdoc or did
        links.append((tp, tdoc, anchor))
        base = "home" if tp == "home" else f"{tp}/{tdoc}"
        return f'<a href="#{base}{"/" + anchor if anchor else ""}" data-internal="1">'

    body = re.sub(r'<a href="([^"]*)">', link, body)

    def img(m):
        src_, alt = html.unescape(m.group(1)), m.group(2)
        return f'<img src="{copy_fig(pid, did, vpath, src_, img_root, tag)}" alt="{alt}" loading="lazy">'

    for bad in re.findall(r"<p>(\|[^\n]{0,60})", body):   # a table that markdown could not parse (column mismatch)
        errors.append(f"[{tag}] table rendered as text (unescaped | or column-count mismatch?): {html.unescape(bad)!r}")
    body = re.sub(r'<img src="([^"]*)" alt="([^"]*)"\s*/?>', img, body)
    body = body.replace("<table>", '<div class="table-wrap"><table>').replace("</table>", "</table></div>")
    return body, ids, heads, links


def p_links_png(pid):
    return PROJ.get(pid, {}).get("gallery") in ("groups", "groups_strong")


def copy_fig(pid, did, vpath, src_, img_root, tag):
    """Copy a figure referenced from a doc to assets/<pid>/figures/ and return its site path."""
    real = posixpath.normpath(posixpath.join(posixpath.dirname(vpath), src_))
    fn = posixpath.basename(real)
    srcfile = os.path.join(img_root or "", real)
    out_dir = os.path.join(OUT_ASSETS, pid, "figures")
    if not img_root or not os.path.exists(srcfile):
        errors.append(f"[{tag}] missing image {real}")
    else:
        os.makedirs(out_dir, exist_ok=True)
        dst = os.path.join(out_dir, fn)
        if os.path.exists(dst):            # wp2-replica s10: read-only (0444) sources stay read-only in the copy
            os.remove(dst)
        shutil.copy2(srcfile, dst)
    return f"assets/{pid}/figures/{fn}"


def gallery_groups(pid, lang, results_html, cap="em"):
    """Gallery for results.md files whose figures come in groups: a run of image paragraphs followed by one caption
    paragraph that starts with <em>Group title</em>, or a caption paragraph that links the figure files instead of
    embedding them. One section per group (caption shown once), one card per figure, in document order."""
    secs, cur_sec, pending, n = [], "", [], 0
    more = "View in context" if lang == "en" else "在原文中查看"
    pat = (r'<h2 id="[^"]*--results--([^"]+)">|<p>((?:<img src="[^"]+" alt="[^"]*"[^>]*>\s*)+)</p>|'
           r'<p><%s>(.*?)</%s>(.*?)</p>' % (cap, cap))
    if cap == "strong":     # wp2-replica s17 (groups_strong only): list items that link one figure (results §11.9)
        pat += r'|<li><a href="(assets/[^"]+\.png)"[^>]*>(.*?)</a>(.*?)</li>'
    for m in re.finditer(pat, results_html, flags=re.S):
        if m.group(1):
            cur_sec, pending = m.group(1), []
            continue
        if m.group(2):   # one or more images in one paragraph (alt text is already HTML-escaped)
            pending += [(s_, html.unescape(a_)) for s_, a_ in
                        re.findall(r'<img src="([^"]+)" alt="([^"]*)"', m.group(2))]
            continue
        if cap == "strong" and m.group(5):
            title, rest = m.group(6), re.sub(r"^\s*—\s*", "", m.group(7))
            pending = [(m.group(5), html.unescape(re.sub(r"<[^>]+>", "", m.group(6))))]
        else:
            title, rest = m.group(3), m.group(4)
        figs = pending or [(h, html.unescape(re.sub(r"<[^>]+>", "", t))) for h, t in
                           re.findall(r'<a href="(assets/[^"]+\.png)"[^>]*>(.*?)</a>', rest)]
        pending = []
        if not figs:
            continue
        cards = "".join(f'<figure class="card"><img src="{s}" alt="{html.escape(a)}" loading="lazy">'
                        f'<figcaption><strong>{html.escape(a)}</strong></figcaption></figure>' for s, a in figs)
        n += len(figs)
        secs.append(f'<h2 id="{lang}--{pid}--figures--g{len(secs) + 1}">{title}</h2><p>{rest}'
                    f'<a class="ctx" href="#{pid}/results/{cur_sec}" data-internal="1"> {more} →</a></p>'
                    f'<div class="gallery">{cards}</div>')
    pname = PROJ[pid]["name"][lang]
    head = f"Figures · {pname}" if lang == "en" else f"图表 · {pname}"
    note = ("All result figures of this sub-experiment, grouped as in the results document; each group's caption is "
            "shown once. Click a figure to enlarge it." if lang == "en" else
            "这个子实验的全部结果图，按结果文档里的分组排列，每组的图注只显示一次。点击图片可以放大。")
    return f'<h1 id="{lang}--{pid}--figures--top">{head}</h1><p class="lede">{note}</p>{"".join(secs)}', n


def gallery(pid, lang, results_html):
    cards, cur_sec = [], ""
    for m in re.finditer(r'<h2 id="[^"]*--results--([^"]+)">|<p><img src="([^"]+)" alt="([^"]*)"[^>]*></p>\s*'
                         r'<p><strong>(.*?)</strong>(.*?)</p>', results_html, flags=re.S):
        if m.group(1):
            cur_sec = m.group(1)
            continue
        src_, alt, title, rest = m.group(2), m.group(3), m.group(4), m.group(5)
        num = re.search(r"(\d+)", title)
        more = "View in context" if lang == "en" else "在原文中查看"
        cards.append((int(num.group(1)) if num else 999,
                      f'<figure class="card"><img src="{src_}" alt="{alt}" loading="lazy">'
                      f'<figcaption><strong>{title}</strong>{rest}'
                      f'<a class="ctx" href="#{pid}/results/{cur_sec}" data-internal="1">{more} →</a></figcaption></figure>'))
    cards.sort(key=lambda c: c[0])
    pname = PROJ[pid]["name"][lang]
    head = f"Figures · {pname}" if lang == "en" else f"图表 · {pname}"
    note = ("All result figures of this sub-experiment, with their captions, in figure order. Click a figure to enlarge it."
            if lang == "en" else "这个子实验的全部结果图及图注，按图号排列。点击图片可以放大。")
    return (f'<h1 id="{lang}--{pid}--figures--top">{head}</h1><p class="lede">{note}</p>'
            f'<div class="gallery">{"".join(c for _, c in cards)}</div>', len(cards))


def gallery_plain(pid, lang, results_html):
    """Gallery for results.md files (wp4v3) whose figures are single images followed by a plain caption paragraph.
    One card per figure in document order, titled with the figure name (alt text), caption below, link to its section."""
    cards, cur_sec = [], ""
    more = "View in context" if lang == "en" else "在原文中查看"
    for m in re.finditer(r'<h2 id="[^"]*--results--([^"]+)">|<p><img src="([^"]+)" alt="([^"]*)"[^>]*></p>\s*'
                         r'<p>(?!<img)(.*?)</p>', results_html, flags=re.S):
        if m.group(1):
            cur_sec = m.group(1)
            continue
        src_, alt, cap_ = m.group(2), m.group(3), m.group(4)
        label = f"Figure {len(cards) + 1} · {alt}" if lang == "en" else f"图 {len(cards) + 1} · {alt}"
        cards.append(f'<figure class="card"><img src="{src_}" alt="{alt}" loading="lazy">'
                     f'<figcaption><strong>{label}</strong> {cap_}'
                     f'<a class="ctx" href="#{pid}/results/{cur_sec}" data-internal="1"> {more} →</a></figcaption></figure>')
    pname = PROJ[pid]["name"][lang]
    head = f"Figures · {pname}" if lang == "en" else f"图表 · {pname}"
    note = ("All result figures of this sub-experiment, with their captions, in document order. Click a figure to "
            "enlarge it." if lang == "en" else "这个子实验的全部结果图及图注，按在结果文档中的顺序排列。点击图片可以放大。")
    return (f'<h1 id="{lang}--{pid}--figures--top">{head}</h1><p class="lede">{note}</p>'
            f'<div class="gallery">{"".join(cards)}</div>', len(cards))


def main():
    if os.path.isdir(OUT_ASSETS):
        shutil.rmtree(OUT_ASSETS)
    articles, tocs, link_log, ids_all, en_numbers = [], {}, [], {}, set()

    for p in PROJECTS:
        pid, results_html = p["id"], {}
        for did, vpath, zfile in p["docs"]:
            en_src = open(os.path.join(p["en_root"], vpath), encoding="utf-8").read()
            zp = os.path.join(p["zh_root"], zfile)
            if not os.path.exists(zp):
                errors.append(f"[{pid}/{did}] missing ZH file {os.path.relpath(zp, HERE)}")
                continue
            zh_src = open(zp, encoding="utf-8").read()
            en_numbers |= set(re.findall(NUM, en_src))
            check_translation(f"{pid}/{did}", en_src, zh_src, p.get("zh_code_exempt", {}).get(did, ()),
                              p.get("zh_num_exempt", {}).get(did, ()))
            fixes = p.get("md_fixes", {}).get(did, ())
            for a, b in fixes:        # wp4v3: render-only escapes; a fix that does not apply exactly once is an error
                n_en, n_zh = en_src.count(a), zh_src.count(a)
                if n_en + n_zh != 1:
                    errors.append(f"[{pid}/{did}] md_fix {a!r} occurs {n_en} (EN) + {n_zh} (ZH) times, want 1")
                en_src, zh_src = en_src.replace(a, b), zh_src.replace(a, b)
            en_html, en_ids, en_heads, en_links = render(pid, did, vpath, en_src, "en", img_root=p["en_root"])
            zh_html, _, zh_heads, zh_links = render(pid, did, vpath, zh_src, "zh", en_ids, img_root=p["en_root"])
            ids_all[(pid, did)] = {s for _, s in en_ids}
            for lang, h, heads, lk in (("en", en_html, en_heads, en_links), ("zh", zh_html, zh_heads, zh_links)):
                articles.append(f'<article data-proj="{pid}" data-doc="{did}" data-lang="{lang}" hidden>{h}</article>')
                tocs[f"{pid}|{did}|{lang}"] = heads
                link_log += [(f"{pid}/{did}/{lang}", t) for t in lk]
                if did == "results":
                    results_html[lang] = h
        for lang in ("en", "zh"):
            if lang not in results_html or p["n_figures"] == 0:
                continue
            mode = p.get("gallery")
            if mode == "groups_strong":
                g, n = gallery_groups(pid, lang, results_html[lang], cap="strong")
            elif mode == "plain":
                g, n = gallery_plain(pid, lang, results_html[lang])
            else:
                g, n = (gallery_groups if mode == "groups" else gallery)(pid, lang, results_html[lang])
            if n != p["n_figures"]:
                errors.append(f"[{pid}/figures/{lang}] expected {p['n_figures']} figures, found {n}")
            articles.append(f'<article data-proj="{pid}" data-doc="figures" data-lang="{lang}" hidden>{g}</article>')
            tocs[f"{pid}|figures|{lang}"] = []

    # home page: hand-written EN + ZH; its numbers must come from the project documents
    home_en = open(os.path.join(HERE, "src", "home", "en.md"), encoding="utf-8").read()
    home_zh = open(os.path.join(HERE, "src", "home", "zh.md"), encoding="utf-8").read()
    invented = sorted(set(re.findall(NUM, home_en)) - en_numbers)
    if invented:
        errors.append(f"[home] numbers not found in any project EN document: {invented}")
    check_translation("home", home_en, home_zh)
    h_en, h_ids, h_heads, h_links = render("home", "home", "", home_en, "en")
    h_zh, _, z_heads, z_links = render("home", "home", "", home_zh, "zh", h_ids)
    ids_all[("home", "home")] = {s for _, s in h_ids}
    for lang, h, heads, lk in (("en", h_en, h_heads, h_links), ("zh", h_zh, z_heads, z_links)):
        articles.insert(0, f'<article data-proj="home" data-doc="home" data-lang="{lang}" hidden>{h}</article>')
        tocs[f"home|home|{lang}"] = heads
        link_log += [(f"home/{lang}", t) for t in lk]

    for src, (tp, td, a) in link_log:
        if a and a not in ids_all.get((tp, td), set()):
            errors.append(f"[{src}] link anchor not found: {tp}/{td}#{a}")
    if errors:
        print("BUILD FAILED:\n  " + "\n  ".join(errors))
        sys.exit(1)

    nav = {"projects": [{"id": p["id"], "name": p["name"], "order": p["order"]} for p in PROJECTS],
           "titles": STD_TITLES}
    built = time.strftime("%Y-%m-%d %H:%M")
    page = (TEMPLATE.replace("__ARTICLES__", "\n".join(articles))
            .replace("__TOCS__", json.dumps(tocs, ensure_ascii=False))
            .replace("__NAV__", json.dumps(nav, ensure_ascii=False))
            .replace("__BUILT__", built))
    open(OUT_HTML, "w", encoding="utf-8").write(page)
    nfig = sum(len(os.listdir(os.path.join(OUT_ASSETS, p["id"], "figures"))) for p in PROJECTS
               if os.path.isdir(os.path.join(OUT_ASSETS, p["id"], "figures")))
    ndocs = sum(len(p["docs"]) for p in PROJECTS)
    print(f"OK: {OUT_HTML} ({len(page)//1024} KB), {len(PROJECTS)} projects, {ndocs} docs x 2 languages + home "
          f"+ {sum(1 for p in PROJECTS if p['n_figures'])} figure pages, {nfig} figures; all checks passed")


TEMPLATE = r"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>VAMR Experiments</title>
<style>
:root{
  --bg:#f7f6f3;--surface:#ffffff;--text:#1f1f22;--muted:#6a6a70;--border:#e4e1db;
  --accent:#2e5f8f;--accent-soft:#e7eef6;--code-bg:#f1efea;--shadow:0 1px 2px rgba(0,0,0,.05);
  --font:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Hiragino Sans GB","Microsoft YaHei",Roboto,sans-serif;
  --mono:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;
}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){
  --bg:#141518;--surface:#1b1c20;--text:#e6e5e2;--muted:#9b9ba1;--border:#2d2e33;
  --accent:#8fb6de;--accent-soft:#1f2a36;--code-bg:#23242a;--shadow:none;}}
:root[data-theme="dark"]{--bg:#141518;--surface:#1b1c20;--text:#e6e5e2;--muted:#9b9ba1;--border:#2d2e33;
  --accent:#8fb6de;--accent-soft:#1f2a36;--code-bg:#23242a;--shadow:none;}
*{box-sizing:border-box}
html{scroll-padding-top:72px}
body{margin:0;background:var(--bg);color:var(--text);font:16px/1.7 var(--font);-webkit-font-smoothing:antialiased}
header{position:sticky;top:0;z-index:20;height:56px;display:flex;align-items:center;gap:12px;padding:0 20px;
  background:color-mix(in srgb,var(--bg) 88%,transparent);backdrop-filter:blur(8px);border-bottom:1px solid var(--border)}
header .brand{font-weight:650;font-size:15px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;color:var(--text);text-decoration:none}
header .spacer{flex:1}
#menu{display:none;background:none;border:1px solid var(--border);color:var(--text);border-radius:8px;height:34px;width:38px;cursor:pointer;font-size:16px}
.lang{display:inline-flex;flex-shrink:0;border:1px solid var(--border);border-radius:999px;padding:3px;background:var(--surface)}
.lang button{border:0;background:none;color:var(--muted);font:600 13px var(--font);padding:5px 12px;border-radius:999px;cursor:pointer;white-space:nowrap}
#menu{flex-shrink:0}
.lang button[aria-pressed="true"]{background:var(--accent);color:var(--surface)}
.layout{display:grid;grid-template-columns:280px minmax(0,1fr);max-width:1260px;margin:0 auto}
nav#side{position:sticky;top:56px;height:calc(100vh - 56px);overflow:auto;padding:20px 14px 40px 20px;border-right:1px solid var(--border)}
nav#side a{display:block;color:var(--text);text-decoration:none;border-radius:6px}
nav#side .home{padding:7px 10px;font-weight:600;font-size:14.5px;margin-bottom:6px}
nav#side .proj{margin:14px 0 4px;padding:6px 10px;font-size:12px;font-weight:700;letter-spacing:.04em;text-transform:uppercase;color:var(--muted)}
nav#side .proj.cur{color:var(--accent)}
nav#side .doc{padding:6px 10px;font-weight:550;font-size:14.5px}
nav#side .home:hover,nav#side .doc:hover,nav#side .proj:hover{background:var(--accent-soft)}
nav#side .home.active,nav#side .doc.active{background:var(--accent-soft);color:var(--accent)}
nav#side .toc{margin:2px 0 10px 10px;border-left:1px solid var(--border)}
nav#side .toc a{font-size:13px;color:var(--muted);padding:3px 10px;line-height:1.45}
nav#side .toc a.l3{padding-left:22px}
nav#side .toc a.on{color:var(--accent);border-left:2px solid var(--accent);margin-left:-1px}
main{padding:32px 48px 80px;min-width:0}
article{max-width:880px}
article h1{font-size:30px;line-height:1.25;margin:0 0 18px;letter-spacing:-.01em}
article h2{font-size:22px;margin:44px 0 12px;padding-top:6px;border-top:1px solid var(--border)}
article h3{font-size:17.5px;margin:30px 0 8px}
article p,article li{max-width:78ch}
article a{color:var(--accent);text-decoration:underline;text-decoration-color:color-mix(in srgb,var(--accent) 35%,transparent);text-underline-offset:2px}
article a.dead{color:var(--muted);text-decoration:none}
code{font:13.5px var(--mono);background:var(--code-bg);padding:.1em .35em;border-radius:4px;overflow-wrap:anywhere}
pre{background:var(--code-bg);border:1px solid var(--border);border-radius:8px;padding:12px 14px;overflow:auto;line-height:1.5}
pre code{background:none;padding:0;font-size:13px;overflow-wrap:normal;white-space:pre}
.table-wrap{overflow-x:auto;margin:14px 0 18px;border:1px solid var(--border);border-radius:8px;background:var(--surface);box-shadow:var(--shadow)}
table{border-collapse:collapse;width:100%;font-size:14px;line-height:1.5}
th,td{padding:7px 11px;border-bottom:1px solid var(--border);text-align:left;vertical-align:top}
th{background:var(--code-bg);font-weight:600;white-space:nowrap}
tr:last-child td{border-bottom:0}
details{margin:14px 0;border:1px solid var(--border);border-radius:8px;padding:8px 14px;background:var(--surface)}
details summary{cursor:pointer;font-weight:600}
article img{display:block;max-width:100%;height:auto;margin:18px auto 6px;background:#fff;border:1px solid var(--border);border-radius:8px;padding:6px;cursor:zoom-in}
.lede{color:var(--muted)}
.gallery{display:grid;grid-template-columns:repeat(auto-fill,minmax(360px,1fr));gap:18px;margin-top:18px}
.card{margin:0;background:var(--surface);border:1px solid var(--border);border-radius:10px;overflow:hidden;box-shadow:var(--shadow);display:flex;flex-direction:column}
.card img{margin:0;border:0;border-bottom:1px solid var(--border);border-radius:0}
.card figcaption{padding:12px 14px 14px;font-size:13.5px;line-height:1.55;color:var(--muted)}
.card figcaption strong{color:var(--text);display:block;margin-bottom:4px}
.card .ctx{display:inline-block;margin-top:8px;font-weight:600;color:var(--accent);text-decoration:none}
#lightbox{position:fixed;inset:0;z-index:50;background:rgba(0,0,0,.82);display:none;align-items:center;justify-content:center;padding:24px;cursor:zoom-out}
#lightbox.open{display:flex}
#lightbox img{max-width:100%;max-height:100%;background:#fff;border-radius:6px}
footer{max-width:880px;margin-top:56px;padding-top:16px;border-top:1px solid var(--border);color:var(--muted);font-size:13px}
@media (max-width:900px){
  .layout{grid-template-columns:1fr}
  #menu{display:inline-block}
  nav#side{position:fixed;top:56px;left:0;width:min(300px,85vw);background:var(--bg);z-index:15;transform:translateX(-100%);transition:transform .2s;border-right:1px solid var(--border)}
  body.nav-open nav#side{transform:none}
  main{padding:24px 16px 64px}
  article h1{font-size:25px}
  .gallery{grid-template-columns:1fr}
}
</style>
</head>
<body>
<header>
  <button id="menu" aria-label="Menu">☰</button>
  <a class="brand" id="brand" href="#home"></a>
  <span class="spacer"></span>
  <div class="lang" role="group" aria-label="Language">
    <button data-lang="zh" aria-pressed="false">中文</button>
    <button data-lang="en" aria-pressed="false">EN</button>
  </div>
</header>
<div class="layout">
  <nav id="side"></nav>
  <main>
    __ARTICLES__
    <footer id="foot"></footer>
  </main>
</div>
<div id="lightbox"><img alt=""></div>
<script>
const TOCS=__TOCS__, NAV=__NAV__, BUILT="__BUILT__";
const PROJ=Object.fromEntries(NAV.projects.map(p=>[p.id,p]));
const BRAND={en:"VAMR experiments · RTX 4060 Ti 16GB",zh:"VAMR 实验记录 · RTX 4060 Ti 16GB"};
const HOME={en:"Home",zh:"首页"};
const FOOT={en:"English is the source text. The Chinese version is a translation. Built "+BUILT+" from the mirrored deliverable documents.",
            zh:"英文为原文，中文为翻译版，内容以英文为准。生成时间 "+BUILT+"，来源为镜像的交付文档。"};
let lang=(()=>{try{const s=localStorage.getItem("gs-lang");if(s==="en"||s==="zh")return s}catch(e){}
  return (navigator.language||"").toLowerCase().startsWith("zh")?"zh":"en"})();
let cur={proj:"home",doc:"home",anchor:""};
function parse(){
  const parts=decodeURIComponent(location.hash.slice(1)).split("/");
  if(PROJ[parts[0]]){const p=PROJ[parts[0]];const d=p.order.includes(parts[1])?parts[1]:p.order[0];
    return {proj:p.id,doc:d,anchor:p.order.includes(parts[1])?parts.slice(2).join("/"):""}}
  // links of the former 3dgs-only site: #<doc>/<anchor>
  if(PROJ["3dgs"]&&PROJ["3dgs"].order.includes(parts[0])) return {proj:"3dgs",doc:parts[0],anchor:parts.slice(1).join("/")};
  return {proj:"home",doc:"home",anchor:parts[0]==="home"?parts.slice(1).join("/"):""};
}
function key(){return cur.proj==="home"?"home":cur.proj+"/"+cur.doc}
function art(){return document.querySelector(`article[data-proj="${cur.proj}"][data-doc="${cur.doc}"][data-lang="${lang}"]`)}
function title(p,d){return d==="home"?HOME[lang]:NAV.titles[lang][d]}
function addToc(box,proj,doc){
  const t=TOCS[proj+"|"+doc+"|"+lang]||[];if(!t.length)return;
  const wrap=document.createElement("div");wrap.className="toc";
  for(const [lvl,id,txt] of t){const x=document.createElement("a");x.className="l"+lvl;
    x.href="#"+(proj==="home"?"home":proj+"/"+doc)+"/"+id;x.textContent=txt;x.dataset.id=id;wrap.appendChild(x)}
  box.appendChild(wrap);
}
function buildSide(){
  const side=document.getElementById("side");side.innerHTML="";
  const h=document.createElement("a");h.className="home"+(cur.proj==="home"?" active":"");h.href="#home";h.textContent=HOME[lang];side.appendChild(h);
  if(cur.proj==="home")addToc(side,"home","home");
  for(const p of NAV.projects){
    const a=document.createElement("a");a.className="proj"+(p.id===cur.proj?" cur":"");a.href="#"+p.id+"/"+p.order[0];a.textContent=p.name[lang];side.appendChild(a);
    if(p.id!==cur.proj)continue;
    for(const d of p.order){
      const x=document.createElement("a");x.className="doc"+(d===cur.doc?" active":"");x.href="#"+p.id+"/"+d;x.textContent=title(p.id,d);side.appendChild(x);
      if(d===cur.doc)addToc(side,p.id,d);
    }
  }
}
function show(scroll){
  document.querySelectorAll("article").forEach(a=>a.hidden=true);
  const a=art(); if(a) a.hidden=false;
  document.documentElement.lang=lang==="zh"?"zh-CN":"en";
  document.getElementById("brand").textContent=BRAND[lang];
  document.getElementById("foot").textContent=FOOT[lang];
  document.title=cur.proj==="home"?BRAND[lang]:title(cur.proj,cur.doc)+" · "+PROJ[cur.proj].name[lang]+" · VAMR";
  document.querySelectorAll(".lang button").forEach(b=>b.setAttribute("aria-pressed",b.dataset.lang===lang));
  buildSide();
  if(scroll!==false){
    const el=cur.anchor&&document.getElementById(`${lang}--${cur.proj}--${cur.doc}--${cur.anchor}`);
    if(el) el.scrollIntoView(); else window.scrollTo(0,0);
  }
  spy();
}
function currentAnchor(){const a=art();if(!a)return"";let id="";
  for(const h of a.querySelectorAll("h2,h3")){if(h.getBoundingClientRect().top<110)id=h.id.split("--").pop();else break}
  return id}
function spy(){const id=currentAnchor();document.querySelectorAll("nav#side .toc a").forEach(x=>x.classList.toggle("on",x.dataset.id===id))}
let ticking=false;window.addEventListener("scroll",()=>{if(!ticking){ticking=true;requestAnimationFrame(()=>{spy();ticking=false})}});
window.addEventListener("hashchange",()=>{cur=parse();show();document.body.classList.remove("nav-open")});
document.querySelectorAll(".lang button").forEach(b=>b.addEventListener("click",()=>{
  if(b.dataset.lang===lang)return; const anchor=currentAnchor(); lang=b.dataset.lang;
  try{localStorage.setItem("gs-lang",lang)}catch(e){}
  cur.anchor=anchor; history.replaceState(null,"","#"+key()+(anchor?"/"+anchor:"")); show();
}));
document.getElementById("menu").addEventListener("click",()=>document.body.classList.toggle("nav-open"));
const lb=document.getElementById("lightbox");
document.addEventListener("click",e=>{const im=e.target.closest("article img");if(im){lb.querySelector("img").src=im.src;lb.classList.add("open")}});
lb.addEventListener("click",()=>lb.classList.remove("open"));
document.addEventListener("keydown",e=>{if(e.key==="Escape")lb.classList.remove("open")});
cur=parse();show();
</script>
</body>
</html>
"""

if __name__ == "__main__":
    main()
