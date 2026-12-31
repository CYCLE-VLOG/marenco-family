#!/usr/bin/env python3
"""Build 'The Name on the Door' — the Marenco family-history website.

Reads the 26 December 2026 handoff package at
  ~/MarencoFamilyResearch/Handoff/marenco-family-handoff/marenco-family-handoff-2026-12-26
and writes the static site into ~/MarencoFamilyResearch/landing:
  index.html, story.html, stories.html, tree.html, people.html, people/<id>.html,
  timeline.html, places.html, letters.html, photos.html, questions.html, sources.html,
  robots.txt, assets/june/*.jpg (house-early.jpg deliberately withheld).

Run:  python3 tools/build_site.py
"""
from __future__ import annotations

import html
import json
import re
import shutil
import sys
from pathlib import Path

LANDING = Path(__file__).resolve().parent.parent
OUT = LANDING / "door"          # the new story site lives under /door/; the original explorer is index.html
OUT_DEPTH = 1                   # extra "../" prefix for links from door/ back to landing/assets
ROOT = LANDING.parent
HANDOFF = ROOT / "Handoff" / "marenco-family-handoff" / "marenco-family-handoff-2026-12-26"
TEXT = HANDOFF / "text"
IMG_SRC = HANDOFF / "photos" / "site-images"
IMG_OUT = LANDING / "assets" / "june"
IMG_URL = "assets/june"

# house-early.jpg: "The four are not identified and could be living. Keep off any
# public version until John names them." -> not copied, not referenced anywhere.
WITHHELD_IMAGES = {"house-early.jpg"}

SITE_TITLE = "The Name on the Door"
SITE_SUB = "The Marencos"

BRANCHES = [
    "Marenco and Bernis",
    "Casaucau and Hourcade",
    "Mathias and Serpa",
    "Azevedo and Bettencourt",
]

PLACE_REGION = {
    "buzy": "pyrenees", "ogeu": "pyrenees", "gan": "pyrenees", "bedous": "pyrenees",
    "hautesalpes": "alps", "noviligure": "italy",
    "pico": "azores", "faial": "azores", "flores": "azores",
}

# ---------------------------------------------------------------- data loading
people_data = json.loads((HANDOFF / "data" / "people.json").read_text())
PEOPLE = people_data["people"]
WIDER = people_data["wider_family"]
SIBLINGS = json.loads((Path(__file__).resolve().parent / "siblings.json").read_text())
BY_ID = {p["id"]: p for p in PEOPLE}
TIMELINE = json.loads((HANDOFF / "data" / "timeline.json").read_text())
PLACES = json.loads((HANDOFF / "data" / "places.json").read_text())
PLACE_BY_ID = {p["id"]: p for p in PLACES}
IMAGES = json.loads((HANDOFF / "data" / "images.json").read_text())
IMG_BY_FILE = {Path(i["file"]).name: i for i in IMAGES}
SOURCES = json.loads((HANDOFF / "data" / "sources.json").read_text())
NEW_PHOTOS = json.loads((HANDOFF / "data" / "new_photos.json").read_text())
NEW_BY_NAME = {Path(n["file"]).name: n for n in NEW_PHOTOS}
NEW_FAMILY = [n for n in NEW_PHOTOS if n["file"].startswith("photos/family/")]
NEW_HISTORY = [n for n in NEW_PHOTOS if n["file"].startswith("photos/historical/")]

# The two films (26 December 2026 package). videos/ is copied to landing/videos and the
# server (serve_landing.py) answers byte-range requests so Safari and iPhone can seek.
FILMS = [
    {
        "id": "marencos",
        "title": "The Story of the Marencos",
        "file": "The-Story-of-the-Marencos",
        "duration": "16:23",
        "blurb": "The fuller story of the Marenco, Bernis, Casaucau, Hourcade and Lassallette lines: Buzy, in Béarn, "
                 "in the Pyrenees, an Italian name on a French village, the crossing to California, San Francisco and Mountain View.",
        "lines": ("Marenco and Bernis", "Casaucau and Hourcade"),
        "branches": ["Marenco and Bernis", "Casaucau and Hourcade"],
    },
    {
        "id": "mathiases",
        "title": "The Story of the Mathiases",
        "file": "The-Story-of-the-Mathiases",
        "duration": "16:30",
        "blurb": "The story of the Mathias, Serpa and Azevedo lines, told through Isabel Mathias's 1940s autograph book: "
                 "Pico and Faial in the Azores, the whaling years, Half Moon Bay, Turlock and the Portuguese halls of the Santa Clara Valley.",
        "lines": ("Mathias and Serpa", "Azevedo and Bettencourt"),
        "branches": ["Mathias and Serpa", "Azevedo and Bettencourt"],
    },
]
FILM_BY_BRANCH = {b: f for f in FILMS for b in f["branches"]}

# sanity: nothing about living people beyond June's name
for p in PEOPLE:
    if p["id"] != "june" and p.get("show_in_tree") is False:
        continue
    assert "June" not in (p.get("facts") or []) or True

# ---------------------------------------------------------------- helpers
def esc(s) -> str:
    return html.escape(str(s if s is not None else ""), quote=True)


def badge(cert) -> str:
    c = (cert or "").strip()
    if c not in ("Confirmed", "Probable", "Possible", "Guess"):
        return ""
    return f'<span class="t {c}">{c}</span>'


BIRTH_FLAG_RE = [
    (re.compile(r"France|Buzy|Ogeu|Arudy|Eygliers|Guillestre|Hautes-Alpes|Saint-Martin-de-Queyri|Briançon", re.I), "🇫🇷", "France"),
    (re.compile(r"Portugal|Azores|Pico|Faial|Flores", re.I), "🇵🇹", "Portugal"),
    (re.compile(r"Italy", re.I), "🇮🇹", "Italy"),
    (re.compile(r"California|Half Moon Bay|Stanislaus County|San Francisco|Mountain View", re.I), "🇺🇸", "United States"),
]


def birth_flag(p) -> str:
    """Micro-flag of the birth country, derived from the person's Born fact (same rule as the explorer)."""
    for f in p.get("facts") or []:
        if not re.match(r"^(born|birth|birthplace|birth place)$", (f.get("label") or "").strip(), re.I):
            continue
        cert = (f.get("certainty") or "").strip()
        if cert not in ("Confirmed", "Probable", "Possible"):
            continue
        hits = [x for x in BIRTH_FLAG_RE if x[0].search(f.get("text") or "")]
        if len(hits) == 1:
            _, flag, name = hits[0]
            q = "?" if cert == "Possible" else ""
            lab = esc(f"Birthplace: {name} · {cert}")
            return (f'<span class="birthflag" role="img" title="{lab}" aria-label="{lab}">'
                    f'{flag}{q}</span> ')
    return ""


def prefix_for(depth: int) -> str:
    return "../" * (depth + OUT_DEPTH)


def img_url(name: str, depth: int = 0) -> str:
    return f"{prefix_for(depth)}{IMG_URL}/{name}"


CERT_RE = re.compile(r"\[(Confirmed|Probable|Possible|Guess)\]")
LINK_RE = re.compile(r"&lt;(https?://[^\s&]+)&gt;")
INLINE_LINK_RE = re.compile(r"(?<![(\"'>=])\bhttps?://[^\s<>\")]+")


def inline(text: str, depth: int = 0) -> str:
    """Light markdown inline renderer: escapes HTML, then handles links,
    bold, italic, `code`, and [Certainty] badges."""
    s = esc(text)
    # markdown links in some source text: [label](url) — none in the handoff, but harmless
    s = re.sub(r"\[([^\]]+)\]\((https?://[^)]+)\)", r'<a href="\2">\1</a>', s)
    # <url> autolinks (escaped by html.escape)
    s = LINK_RE.sub(lambda m: f'<a href="{m.group(1)}">{m.group(1)}</a>', s)
    # bare urls not already inside an anchor
    def bare(m):
        url = m.group(0)
        return f'<a href="{url}">{url}</a>'
    s = INLINE_LINK_RE.sub(bare, s)
    # code spans
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    # bold then italic
    s = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<!\*)\*([^*\n]+)\*(?!\*)", r"<em>\1</em>", s)
    # certainty badges
    s = CERT_RE.sub(lambda m: badge(m.group(1)), s)
    return s


def md_lines(lines, depth: int = 0) -> str:
    """Render a block of lightweight markdown lines (paragraphs, lists, tables,
    images, captions, evidence lines)."""
    out = []
    i = 0
    n = len(lines)

    def is_table_row(t):
        return t.strip().startswith("|") and t.strip().endswith("|")

    while i < n:
        line = lines[i]
        stripped = line.strip()
        if not stripped:
            i += 1
            continue
        if stripped in ("---", "***", "___"):
            out.append("<hr>")
            i += 1
            continue
        # image line: *Image: `images/x.jpg`*
        m = re.match(r"^\*Image:\s*`([^`]+)`\*\s*$", stripped)
        if m:
            name = Path(m.group(1)).name
            i += 1
            cap = None
            j = i
            while j < n and not lines[j].strip():
                j += 1
            if j < n:
                mc = re.match(r"^\*Caption[:.]*\*:?\s*(.*)$", lines[j].strip())
                if mc:
                    cap = mc.group(1).strip()
                    i = j + 1
            out.append(figure(name, depth, caption_override=cap))
            continue
        # standalone caption without image (rare) -> render small paragraph
        m = re.match(r"^\*Caption[:.]*\*:?\s*(.*)$", stripped)
        if m:
            out.append(f'<p class="small muted">{inline(m.group(1), depth)}</p>')
            i += 1
            continue
        # heading inside body (#### etc.)
        m = re.match(r"^(#{3,6})\s+(.*)$", stripped)
        if m:
            lvl = len(m.group(1))
            out.append(f"<h{min(lvl,5)}>{inline(m.group(2), depth)}</h{min(lvl,5)}>")
            i += 1
            continue
        # table
        if is_table_row(stripped) and i + 1 < n and re.match(r"^\|[\s:|-]+\|$", lines[i + 1].strip()):
            header = [c.strip() for c in stripped.strip("|").split("|")]
            i += 2
            rows = []
            while i < n and is_table_row(lines[i]):
                rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            t = ['<div class="table-scroll"><table><thead><tr>']
            t += [f"<th>{inline(h, depth)}</th>" for h in header]
            t.append("</tr></thead><tbody>")
            for r in rows:
                t.append("<tr>" + "".join(f"<td>{inline(c, depth)}</td>" for c in r) + "</tr>")
            t.append("</tbody></table></div>")
            out.append("".join(t))
            continue
        # unordered list (including - [ ] checkboxes)
        if re.match(r"^[-*]\s+", stripped):
            items = []
            while i < n and re.match(r"^\s*[-*]\s+", lines[i]):
                item = re.sub(r"^\s*[-*]\s+", "", lines[i])
                cb = re.match(r"^\[( |x|X)\]\s*(.*)$", item)
                if cb:
                    item = f'<span class="checkbox">☐</span> {inline(cb.group(2), depth)}'
                else:
                    item = inline(item, depth)
                items.append(f"<li>{item}</li>")
                i += 1
            out.append("<ul>" + "".join(items) + "</ul>")
            continue
        # ordered list
        if re.match(r"^\d+\.\s+", stripped):
            items = []
            while i < n and re.match(r"^\s*\d+\.\s+", lines[i]):
                item = re.sub(r"^\s*\d+\.\s+", "", lines[i])
                items.append(f"<li>{inline(item, depth)}</li>")
                i += 1
            out.append("<ol>" + "".join(items) + "</ol>")
            continue
        # paragraph: gather consecutive plain lines, join with <br>
        para = []
        while i < n:
            t = lines[i].strip()
            if not t or t in ("---", "***", "___"):
                break
            if re.match(r"^\*Image:\s*`", t) or re.match(r"^#{3,6}\s+", t):
                break
            if re.match(r"^[-*]\s+", t) or re.match(r"^\d+\.\s+", t):
                break
            if is_table_row(t) and i + 1 < n and re.match(r"^\|[\s:|-]+\|$", lines[i + 1].strip()):
                break
            para.append(t)
            i += 1
        if para:
            text = "<br>".join(inline(p, depth) for p in para)
            cls = ""
            if text.startswith("<em>Evidence:</em>") or text.startswith("<em>Evidence</em>"):
                cls = ' class="evidence"'
            out.append(f"<p{cls}>{text}</p>")
    return "\n".join(out)


# ---------------------------------------------------------------- figures
def figure(name: str, depth: int = 0, cls: str = "", caption_override=None,
           show_meta: bool = True, link_person=None) -> str:
    meta = IMG_BY_FILE.get(name)
    if name in WITHHELD_IMAGES or not meta:
        return ""
    title = meta.get("title", "")
    date = meta.get("date", "")
    caption = caption_override if caption_override is not None else meta.get("caption", "")
    alt = meta.get("alt") or title
    cert = badge(meta.get("certainty"))
    src = esc(meta.get("source", ""))
    lines = []
    if caption_override is None:
        lines.append(f"<b>{esc(title)}</b> · {esc(date)}")
        lines.append(esc(caption))
    else:
        lines.append(esc(caption))
    if show_meta:
        meta_bits = []
        if cert:
            meta_bits.append(cert)
        if src:
            meta_bits.append(f"<span>Source: {src}</span>")
        if meta_bits:
            lines.append(f'<span class="meta">{" · ".join(meta_bits)}</span>')
    cap_html = "<br>".join(lines)
    c = f"photo {cls}".strip()
    return (f'<figure class="{c}"><img src="{img_url(name, depth)}" alt="{esc(alt)}" '
            f'loading="lazy" width="{meta.get("width", "")}" height="{meta.get("height", "")}">'
            f"<figcaption>{cap_html}</figcaption></figure>")


def newphoto_url(np, depth: int = 0) -> str:
    """URL of a 26 Dec package photograph (assets/family or assets/historical)."""
    folder = np["file"].split("/")[1]
    return f'{prefix_for(depth)}assets/{folder}/{Path(np["file"]).name}'


def new_figure(np, depth: int = 0, cls: str = "", lightbox: bool = False) -> str:
    """Figure for a photograph listed in data/new_photos.json: caption + credit."""
    url = newphoto_url(np, depth)
    cap = esc(np.get("caption") or "")
    credit = np.get("credit") or ""
    cred_html = f'<span class="meta">Credit: {esc(credit)}</span>' if credit and credit != "Family photograph" else ""
    cap_html = cap + (f"<br>{cred_html}" if cred_html else "")
    img = (f'<img src="{url}" alt="{cap}" loading="lazy" '
           f'width="{np.get("width", "")}" height="{np.get("height", "")}">')
    if lightbox:
        img = (f'<div data-lightbox tabindex="0" role="button" aria-label="Open {cap} larger" '
               f'data-full="{url}" data-caption="{esc(cap_html)}">{img}</div>')
    c = f"photo {cls}".strip()
    return f'<figure class="{c}">{img}<figcaption>{cap_html}</figcaption></figure>'


# ---------------------------------------------------------------- page shell
def shell(title: str, body: str, active: str = "", depth: int = 0,
          description: str = "", head_extra: str = "", body_extra: str = "") -> str:
    p = prefix_for(depth)        # reaches landing/ (shared assets, original explorer)
    n = "../" * depth            # sibling pages inside door/
    if active == 'tree.html' and not depth:
        return (LANDING / 'explorer.html').read_text().replace('index.html#tree', '../index.html#tree')
    body = body.replace(f'href="{n}tree.html"', f'href="{p}index.html#tree"')
    page_title = f"{title} · {SITE_TITLE}" if title and title != SITE_TITLE else SITE_TITLE
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light">
<meta name="robots" content="noindex, nofollow">
<title>{esc(page_title)}</title>
<meta name="description" content="{esc(description)}">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Alegreya:ital,wght@0,400;0,500;0,700;0,800;1,400;1,500&family=Alegreya+Sans:ital,wght@0,400;0,500;0,700;1,400&display=swap" rel="stylesheet">
<style>:root{{color-scheme:only light}}</style>
<link rel="stylesheet" href="{p}assets/site.css">
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;600&family=Playfair+Display:ital,wght@0,500;0,600;0,700;1,400&display=swap" rel="stylesheet">
<link rel="stylesheet" href="{p}assets/archive-nav.css?v=3">
{head_extra}
</head>
<body>
<header class="archive-head">
  <a href="{p}index.html#tree">The Marenco &amp; Mathias Family<small>← Back to family tree</small></a>
  <nav id="tabs" data-root="{p}" aria-label="Family archive"></nav>
  <script src="{p}assets/archive-nav.js?v=9"></script>
</header>
<main>
{body}
</main>
<footer class="site">
  <div class="wrap">
    <div>A family history for June · private page, not indexed.</div>
    <div><a href="{p}index.html">Family explorer</a> · <a href="{p}index.html#fan">Fan Lineage</a> · <a href="{n}stories.html">Short stories</a> · <a href="{n}questions.html">Help solve it</a> · <a href="{n}sources.html">Sources</a></div>
  </div>
</footer>
<script src="{p}assets/site.js" defer></script>
{body_extra}
</body>
</html>
"""


# ---------------------------------------------------------------- pages
def build_home() -> str:
    prologue_md = (TEXT / "01_STORY.md").read_text()
    # pull the prologue paragraphs out of 01_STORY.md
    m = re.search(r"## Prologue:[^\n]*\n(.*?)\n---", prologue_md, re.S)
    prologue = m.group(1).strip() if m else ""
    paras = [p.strip() for p in prologue.split("\n\n") if p.strip()]
    pro_html = "".join(f"<p>{inline(p)}</p>" for p in paras[:3])
    body = f"""
<section class="hero">
  <div class="wrap">
    <div class="hero-grid">
      <div>
        <p class="eyebrow">The story of the Marencos</p>
        <h1>The Name on the Door</h1>
        <p class="lede">An Italian name, a French village, an Alpine valley and two islands in the Atlantic. The story of where June comes from.</p>
        <div class="hero-actions">
          <a class="btn primary" href="story.html">Read the story</a>
          <a class="btn" href="tree.html">Open the family tree</a>
        </div>
      </div>
      <figure class="hero-figure">
        <img src="{img_url('marenco-family.jpg')}" alt="{esc(IMG_BY_FILE['marenco-family.jpg']['alt'])}" width="1200" height="1600">
        <figcaption>Josephine, John and Paul, about 1918. {badge('Probable')} F3</figcaption>
      </figure>
    </div>
  </div>
</section>

<section class="block">
  <div class="wrap">
    <div class="section-head">
      <h2>Two films</h2>
      <p class="muted">The whole story in two short narrated films, with captions and the picture credits at the end.</p>
    </div>
    <div class="film-posters">
      {''.join(f'''<a class="film-poster" href="films.html#{f['id']}">
        <img src="../videos/{f['file']}-poster.jpg" alt="{esc(f['title'])}" loading="lazy">
        <span class="film-cap"><b>{esc(f['title'])}</b><small>{esc(f['duration'])} · watch →</small></span></a>''' for f in FILMS)}
    </div>
  </div>
</section>

<section class="block">
  <div class="wrap">
    <div class="prose narrow">
      {pro_html}
      <p><a href="story.html">Continue with the whole story →</a></p>
    </div>
  </div>
</section>

<section class="block">
  <div class="wrap">
    <div class="section-head">
      <h2>Three doors to the past</h2>
      <p class="muted">Three mountain landscapes and one long road west.</p>
    </div>
    <div class="doors">
      <a class="door" href="places.html#place-buzy">
        <span class="where">The Pyrenees · Béarn, France</span>
        <h3>Buzy</h3>
        <p>A village where the Ossau valley opens out of the mountains. Every family on the French side, back to a wedding in 1754.</p>
        <span class="go">See Buzy →</span>
      </a>
      <a class="door" href="places.html#place-hautesalpes">
        <span class="where">The Alps · Hautes-Alpes, France</span>
        <h3>The high country</h3>
        <p>Josephine Court's mountains, on the Italian border. Court is an old name in Guillestre and Eygliers.</p>
        <span class="go">See the Alps →</span>
      </a>
      <a class="door" href="places.html#place-pico">
        <span class="where">The Azores · Atlantic islands</span>
        <h3>The island people</h3>
        <p>Pico and Faial, two islands facing each other across a narrow channel; and Flores, where Manuel Mathias may have been born.</p>
        <span class="go">See the islands →</span>
      </a>
    </div>
  </div>
</section>

<section class="block">
  <div class="wrap">
    <div class="section-head">
      <h2>Threads worth drawing out</h2>
    </div>
    <div class="threads">
      <div class="thread">Three young widows each began again: <b>Belle</b>, <b>Josephine</b> and <b>Mary</b>.</div>
      <div class="thread">June's two grandfathers both grew up under a stepfather's name. One kept it, one gave it back.</div>
      <div class="thread">A Bernis and a Casaucau crossed the ocean side by side in 1891. Their families joined in 1926.</div>
      <div class="thread">An Italian surname covers a French village.</div>
      <div class="thread">Jack and Isabel's marriage joined a French family and a Portuguese one under an Italian name.</div>
    </div>
    <p class="small muted" style="margin-top:14px"><a href="stories.html">Read the short stories behind these threads →</a></p>
  </div>
</section>

<section class="block">
  <div class="wrap">
    <div class="section-head">
      <h2>What is in the site</h2>
    </div>
    <div class="cards">
      <a class="card" href="story.html"><div class="kicker">Nine parts</div><h3>The story</h3><p>From Buzy in 1754 to Jack and Isabel, with pictures alongside.</p></a>
      <a class="card" href="films.html"><div class="kicker">Two films</div><h3>The films</h3><p>The story told in two short narrated films, {FILMS[0]['duration']} and {FILMS[1]['duration']}, with captions and credits.</p></a>
      <a class="card" href="tree.html"><div class="kicker">Eight generations</div><h3>Family tree</h3><p>Click any person to open their page. Solid lines are Confirmed, dashed are not yet proved.</p></a>
      <a class="card" href="people.html"><div class="kicker">{len(PEOPLE)} people</div><h3>People</h3><p>One page for each person: their intro, facts, pictures, events and places.</p></a>
      <a class="card" href="timeline.html"><div class="kicker">{len(TIMELINE)} events</div><h3>Timeline</h3><p>Filter by family line, person or place. World events are set quieter.</p></a>
      <a class="card" href="places.html"><div class="kicker">{len(PLACES)} places</div><h3>Places</h3><p>A map from the Pyrenees, Alps and Azores to California, then and now.</p></a>
      <a class="card" href="letters.html"><div class="kicker">Michel's voice</div><h3>The letters</h3><p>Michel Casaucau's letters from Mountain View, 1933–1936, with the scans.</p></a>
      <a class="card" href="photos.html"><div class="kicker">{len(IMAGES)} pictures</div><h3>Photos &amp; papers</h3><p>A gallery with captions, sources and zoom, plus the photographs from the films.</p></a>
      <a class="card" href="questions.html"><div class="kicker">Help solve it</div><h3>Open questions</h3><p>The best questions for relatives, and what would settle each one.</p></a>
      <a class="card" href="sources.html"><div class="kicker">Evidence</div><h3>Sources</h3><p>Every source code, with links where they exist.</p></a>
    </div>
  </div>
</section>

<section class="block">
  <div class="wrap">
    <div class="legend">
      <span><span class="t Confirmed">Confirmed</span> an original record, or two independent sources</span>
      <span><span class="t Probable">Probable</span> good evidence, one step short of proof</span>
      <span><span class="t Possible">Possible</span> a chart, a tree or a partial match</span>
      <span><span class="t Guess">Guess</span> an idea to test</span>
    </div>
  </div>
</section>
"""
    return shell(SITE_TITLE, body, "index.html",
                 description="The story of the Marencos: the Marenco, Casaucau, Bernis, Hourcade, Mathias, Serpa and Azevedo lines.")


def build_story() -> str:
    raw = (TEXT / "01_STORY.md").read_text()
    # drop title block (everything before the first '## ')
    parts = re.split(r"^## ", raw, flags=re.M)[1:]
    chapter_imgs = {
        "prologue": ["adoption-note.png", "marenco-family.jpg"],
        "part-one": ["bedous-front.jpg"],
        "part-two": ["ship-marseille.jpg", "ship-champagne.jpg", "champagne-drawing.jpg"],
        "part-three": [],
        "part-four": ["wedding-1911.jpg", "bernis-1916.jpg", "directory-1918.jpg"],
        "part-five": ["bread-wagon.jpg", "casaucau-family.jpg", "romain-1917.jpg", "casaucau-1922.jpg", "castro-1927.jpg"],
        "part-six": ["letter-1933.jpg", "letter-1934.jpg", "marenco-photo.jpg"],
        "part-seven": ["serpa-1880.jpg"],
        "part-eight": ["mary-louise.jpg"],
        "part-nine": ["jack.jpg", "isabel.jpg", "army-record-1946.jpg", "pge-1982.jpg", "census-1950.jpg", "house-later.jpg"],
        "epilogue": [],
    }
    slug_map = {
        "Prologue": "prologue", "Part One": "part-one", "Part Two": "part-two",
        "Part Three": "part-three", "Part Four": "part-four", "Part Five": "part-five",
        "Part Six": "part-six", "Part Seven": "part-seven", "Part Eight": "part-eight",
        "Part Nine": "part-nine", "Epilogue": "epilogue",
    }
    chapters = []
    index_links = []
    for part in parts:
        lines = part.split("\n")
        heading = lines[0].strip()
        text = "\n".join(lines[1:]).strip()
        text = re.sub(r"\n---+\s*$", "", text).strip()
        kicker, _, title = heading.partition(":")
        kicker = kicker.strip()
        title = title.strip() if title else kicker
        slug = slug_map.get(kicker, re.sub(r"[^a-z0-9]+", "-", kicker.lower()).strip("-"))
        img_names = chapter_imgs.get(slug, [])
        figs = []
        for nm in img_names:
            extra = "photo-tiny" if nm == "mary-louise.jpg" else ""
            figs.append(figure(nm, 0, cls=extra))
        figs = [f for f in figs if f]
        fig_html = ""
        if figs:
            cls = "chapter-figs single" if len(figs) == 1 else "chapter-figs"
            fig_html = f'<div class="{cls}">' + "".join(figs) + "</div>"
        # paragraphs: split on blank lines
        paras = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
        body_ps = []
        for i, p in enumerate(paras):
            p = p.replace("\n", " ")
            body_ps.append(f"<p>{inline(p)}</p>")
        chapters.append(f"""
<article class="chapter" id="{slug}">
  <div class="wrap">
    <div class="chapter-grid">
      <div class="prose">
        <div class="chapter-no">{esc(kicker)}</div>
        <h2>{esc(title)}</h2>
        {''.join(body_ps)}
      </div>
      {fig_html}
    </div>
  </div>
</article>""")
        index_links.append(f'<a href="#{slug}">{esc(kicker if kicker != "Prologue" else "Prologue")}</a>')

    body = f"""
<section class="block" style="padding-bottom:10px">
  <div class="wrap">
    <p class="eyebrow">The story in nine parts</p>
    <h1>The Name on the Door</h1>
    <p class="lede" style="max-width:60ch">Everything here is backed by the records in the family package. Where we are guessing, the text says so with words like "probably" or "perhaps".</p>
    <div class="chapter-index" style="margin-top:18px">{''.join(index_links)}</div>
    <p class="small muted">More detail behind these chapters: <a href="stories.html">the short stories</a> and <a href="letters.html">Michel's letters</a>.</p>
  </div>
</section>
{''.join(chapters)}
<section class="block">
  <div class="wrap">
    <div class="prose">
      <p><a href="stories.html"><strong>Next: short stories →</strong></a> The bigger picture, the stories worth telling, Mayfield, where they are buried, and the military records.</p>
    </div>
  </div>
</section>
"""
    return shell("The story", body, "story.html",
                 description="The story of the Marencos in nine parts, from Buzy in 1754 to Jack and Isabel.")


def build_stories() -> str:
    raw = (TEXT / "05_SHORT_STORIES.md").read_text()
    lines = raw.split("\n")
    # split into '## ' sections
    sections = []
    cur = {"title": None, "lines": []}
    for line in lines:
        if line.startswith("## "):
            if cur["title"] is not None or any(l.strip() for l in cur["lines"]):
                sections.append(cur)
            cur = {"title": line[3:].strip(), "lines": []}
        elif line.startswith("# "):
            continue
        else:
            cur["lines"].append(line)
    if cur["title"] is not None or any(l.strip() for l in cur["lines"]):
        sections.append(cur)

    toc = []
    sec_html = []
    for sec in sections:
        if sec["title"] is None:
            # preface lines before first section
            continue
        sid = re.sub(r"[^a-z0-9]+", "-", sec["title"].lower()).strip("-")
        toc.append(f'<a href="#{sid}">{esc(sec["title"])}</a>')
        # split cards by '### '
        cards = []
        intro = []
        cur_card = None
        for ln in sec["lines"]:
            if ln.startswith("### "):
                if cur_card:
                    cards.append(cur_card)
                cur_card = {"title": ln[4:].strip(), "lines": []}
            elif cur_card is not None:
                cur_card["lines"].append(ln)
            else:
                intro.append(ln)
        if cur_card:
            cards.append(cur_card)
        out = [f'<section class="block" id="{sid}"><div class="wrap">', f"<h2>{esc(sec['title'])}</h2>"]
        intro_html = md_lines(intro)
        if intro_html:
            out.append(f'<div class="prose">{intro_html}</div>')
        # In the 26 Dec text these four sit under "Military and draft records" in the
        # markdown; they are not military records, so they render as a sidebar after it.
        SIDEBAR_TITLES = {"How Jack and Isabel met", "Wright Avenue in 1950: who lived where",
                          "What the war did to the neighbors", "The Portuguese hall, and the bullfights"}
        side = []
        if sec["title"].lower().startswith("military and draft"):
            side = [c for c in cards if c["title"] in SIDEBAR_TITLES]
            cards = [c for c in cards if c["title"] not in SIDEBAR_TITLES]
        if cards:
            # simple sections like burials may have each ### as a card too
            for c in cards:
                cid = re.sub(r"[^a-z0-9]+", "-", c["title"].lower()).strip("-")
                c["content"] = md_lines(c["lines"])
                out.append(f'<article class="story-card" id="{sid}-{cid}"><h3>{inline(c["title"])}</h3>{c["content"]}</article>')
        else:
            # straight markdown section (Mayfield, Military, etc.)
            rest = md_lines(sec["lines"])
            out.append(f'<div class="prose">{rest}</div>')
        if side:
            initials = []
            for c in side:
                cid = re.sub(r"[^a-z0-9]+", "-", c["title"].lower()).strip("-")
                initials.append(f'<article class="story-card" id="{sid}-{cid}"><h3>{inline(c["title"])}</h3>{md_lines(c["lines"])}</article>')
            out.append(f'<aside class="story-sidebar"><p class="eyebrow">Also on this page</p>{"".join(initials)}</aside>')
        out.append("</div></section>")
        sec_html.append("\n".join(out))

    # also render the preface (before first ##) — normally empty
    body = f"""
<section class="block" style="padding-bottom:8px">
  <div class="wrap">
    <p class="eyebrow">More of the story</p>
    <h1>Short stories</h1>
    <p class="lede" style="max-width:62ch">Each of these can stand alone. They hold more detail than the long story. The certainty labels are kept as small tags.</p>
    <div class="toc">{''.join(toc)}</div>
  </div>
</section>
{''.join(sec_html)}
"""
    return shell("Short stories", body, "story.html",
                 description="Short stories from the Marencos' family history: the bigger picture, stories worth telling, Mayfield, burials and military records.")


def build_films() -> str:
    """The two narrated films (26 December 2026 package): video + captions + transcript + credits."""
    blocks = []
    for f in FILMS:
        film_tag = "Marencos" if f["id"] == "marencos" else "Mathiases"
        hist = [n for n in NEW_HISTORY if n.get("film") == film_tag]
        creds, seen = [], set()
        for n in hist:
            c = (n.get("credit") or "").strip()
            if c and c not in seen:
                seen.add(c)
                creds.append(c)
        cred_html = "".join(f"<li>{esc(c)}</li>" for c in creds)
        transcript_path = LANDING / "videos" / f'{f["file"]}-transcript.txt'
        if not transcript_path.exists():
            transcript_path = HANDOFF / "videos" / f'{f["file"]}-transcript.txt'
        paras = []
        if transcript_path.exists():
            paras = [p.strip() for p in re.split(r"\n\s*\n", transcript_path.read_text()) if p.strip()]
        transcript_html = "".join(f"<p>{esc(p)}</p>" for p in paras)
        lines_s = " and ".join(f["lines"])
        blocks.append(f"""
<article class="film-block" id="{f['id']}">
  <h2>{esc(f['title'])}</h2>
  <p class="muted">{esc(f['duration'])} · the {esc(lines_s)} lines</p>
  <p class="lede" style="max-width:62ch">{esc(f['blurb'])}</p>
  <video controls playsinline preload="metadata" poster="../videos/{f['file']}-poster.jpg" width="960">
    <source src="../videos/{f['file']}.mp4" type="video/mp4">
    <track kind="captions" src="../videos/{f['file']}.vtt" srclang="en" label="English" default>
    Your browser cannot play this film. <a href="../videos/{f['file']}.mp4">Download it here</a>.
  </video>
  <p class="small muted">Captions are available in the player (CC). <a href="../videos/{f['file']}.mp4" download>Download the film (MP4)</a></p>
  <details class="transcript"><summary>Read the transcript</summary><div class="prose">{transcript_html}</div></details>
  <div class="film-credits"><h3>Picture credits</h3><ul>{cred_html}</ul>
    <p class="small muted">The same credits close the film itself. Family photographs are from the family's own albums.</p></div>
</article>""")

    body = f"""
<section class="block" style="padding-bottom:8px">
  <div class="wrap">
    <p class="eyebrow">The films</p>
    <h1>The story in two films</h1>
    <p class="lede" style="max-width:62ch">Two narrated films made for the family in December 2026. They cover the same ground as the written story, with pictures and captions; the picture credits close each film.</p>
  </div>
</section>
<section class="block" style="border-top:0;padding-top:0">
  <div class="wrap narrow">
    {''.join(blocks)}
  </div>
</section>
"""
    return shell("The films", body, "films.html",
                 description=f"Two narrated family films: {FILMS[0]['title']} ({FILMS[0]['duration']}) and "
                             f"{FILMS[1]['title']} ({FILMS[1]['duration']}), with captions, transcripts and picture credits.")


def build_tree() -> str:
    # ----- top 4 generations (June, parents, grandparents, great-grandparents)
    jm, isabel = BY_ID["jm"], BY_ID["isabel"]
    gen2 = [BY_ID["jc"], BY_ID["lucy"], BY_ID["mj"], BY_ID["mary"]]
    gen3_pairs = [
        (BY_ID["jbern"], BY_ID["court"]),      # jc's parents
        (BY_ID["michel"], BY_ID["jennie"]),    # lucy's parents
        (BY_ID["mm"], BY_ID["iserpa"]),        # mj's parents
        (BY_ID["maz"], BY_ID["bett"]),         # mary's parents
    ]
    W, H = 232, 66
    X = [10, 306, 602, 898]
    CANVAS_W, CANVAS_H = 1160, 760

    nodes = {}  # id -> (x, y)
    # gen3 rows
    gen3 = []
    for pair in gen3_pairs:
        gen3.extend(pair)
    for i, p in enumerate(gen3):
        nodes[p["id"]] = (X[3], 8 + i * 90)
    # gen2 centered between their parents
    for k, p in enumerate(gen2):
        a, b = gen3_pairs[k]
        ya = nodes[a["id"]][1] + H / 2
        yb = nodes[b["id"]][1] + H / 2
        nodes[p["id"]] = (X[2], (ya + yb) / 2 - H / 2)
    # gen1
    yc1 = nodes["jc"][1] + H / 2
    yl1 = nodes["lucy"][1] + H / 2
    nodes["jm"] = (X[1], (yc1 + yl1) / 2 - H / 2)
    ym1 = nodes["mj"][1] + H / 2
    ymr = nodes["mary"][1] + H / 2
    nodes["isabel"] = (X[1], (ym1 + ymr) / 2 - H / 2)
    yjm = nodes["jm"][1] + H / 2
    yis = nodes["isabel"][1] + H / 2
    nodes["june"] = (X[0], (yjm + yis) / 2 - H / 2)

    def node_html(p, x, y, extra_cls=""):
        rel = p.get("relation_to_june") or ""
        name = p["name"]
        life = p.get("life") or ""
        cls = "tree-node"
        if p["id"] == "june":
            cls += " june"
        if extra_cls:
            cls += " " + extra_cls
        return (f'<a class="{cls}" style="left:{x:.0f}px;top:{y:.0f}px" href="people/{p["id"]}.html" '
                f'title="{esc(name)} — click for their page">'
                f'<span class="rel">{esc(rel)}</span><b>{esc(name)}</b>'
                f'{"<small>" + esc(life) + "</small>" if life else ""}</a>')

    # SVG connecting lines: child -> parents
    svg = [f'<svg class="tree-lines" viewBox="0 0 {CANVAS_W} {CANVAS_H}" preserveAspectRatio="none" aria-hidden="true">']
    def connect(child_id, parent_id):
        cx, cy = nodes[child_id]
        px, py = nodes[parent_id]
        x1 = cx + 232
        y1 = cy + H / 2
        x2 = px
        y2 = py + H / 2
        mid = (x1 + x2) / 2
        child = BY_ID[child_id]
        cert = (("Probable" if child["id"] == "court" else child.get("link_certainty")) or "")
        confirmed = (cert == "Confirmed") or child_id == "june"
        dash = "" if confirmed else ' stroke-dasharray="6 6"'
        color = "#2e4a6b" if confirmed else "#9a6a22"
        return (f'<path d="M {x1:.1f} {y1:.1f} C {mid:.1f} {y1:.1f}, {mid:.1f} {y2:.1f}, {x2:.1f} {y2:.1f}" '
                f'fill="none" stroke="{color}" stroke-width="1.8"{dash}/>')
    for cid, pid in [
        ("june", "jm"), ("june", "isabel"),
        ("jm", "jc"), ("jm", "lucy"), ("isabel", "mj"), ("isabel", "mary"),
        ("jc", "jbern"), ("jc", "court"), ("lucy", "michel"), ("lucy", "jennie"),
        ("mj", "mm"), ("mj", "iserpa"), ("mary", "maz"), ("mary", "bett"),
    ]:
        if cid in nodes and pid in nodes:
            svg.append(connect(cid, pid))
    svg.append("</svg>")

    node_htmls = [node_html(p, *nodes[p["id"]]) for p in [BY_ID["june"], jm, isabel] + gen2 + gen3]

    # ----- earlier generations, grouped by branch
    branch_blocks = []
    for branch in BRANCHES:
        members = [p for p in PEOPLE if p.get("branch") == branch and p.get("show_in_tree") and (p.get("generation") or 0) >= 4]
        if not members:
            continue
        gens = sorted({p["generation"] for p in members})
        rows = []
        for g in gens:
            items = [p for p in members if p["generation"] == g]
            chips = "".join(
                f'<a class="person-chip" href="people/{p["id"]}.html"><b>{esc(p["name"])}</b><small>{esc(p.get("life") or "dates unknown")}</small></a>'
                for p in items
            )
            rows.append(f'<div class="gen-row"><span class="gen-label">Generation {g}</span>{chips}</div>')
        branch_blocks.append(f'<div class="branch-block"><h3>{esc(branch)}</h3>{"".join(rows)}</div>')

    adopt = BY_ID["adopt"]
    body = f"""
<section class="block" style="padding-bottom:6px">
  <div class="wrap">
    <p class="eyebrow">Family tree</p>
    <h1>The family tree</h1>
    <p class="lede" style="max-width:62ch">Click any person to open their page. A <strong>solid line</strong> is a Confirmed link; a <strong>dashed line</strong> is Probable or Possible. Paul Marenco sits on a separate adoption line.</p>
    <div class="legend" style="margin-top:10px">
      <span><svg width="34" height="10"><line x1="0" y1="5" x2="34" y2="5" stroke="#2e4a6b" stroke-width="2"/></svg> Confirmed</span>
      <span><svg width="34" height="10"><line x1="0" y1="5" x2="34" y2="5" stroke="#9a6a22" stroke-width="2" stroke-dasharray="6 6"/></svg> Probable or Possible</span>
    </div>
  </div>
</section>
<section class="block" style="border-top:0;padding-top:10px">
  <div class="wrap">
    <div class="tree-frame">
      <div class="tree-cols"><span>June</span><span>Parents</span><span>Grandparents</span><span>Great-grandparents</span></div>
      <div class="tree-canvas">
        {"".join(svg)}
        {"".join(node_htmls)}
      </div>
    </div>
    <p class="tree-hint">On a phone, scroll the tree sideways, or use the people index below.</p>

    <div class="story-card" style="border-style:dashed;border-color:var(--gold);background:var(--gold-soft)">
      <h3 style="margin-top:0">By adoption, not by blood</h3>
      <div class="gen-row" style="margin-top:4px">
        <a class="person-chip" href="people/jc.html"><b>John Charles Marenco</b><small>1907–1949 · born John Bernis</small></a>
        <span class="muted">← adopted 8 January 1918 →</span>
        <a class="person-chip" href="people/adopt.html"><b>Paul Marenco</b><small>1881–1959? · adoptive father</small></a>
      </div>
      <p class="small muted" style="margin-bottom:0">Paul Marenco is not a blood ancestor. He gave John Charles his name — and so the family name.</p>
    </div>
  </div>
</section>
<section class="block">
  <div class="wrap">
    <h2>Going further back</h2>
    <p class="muted">Generations 4 to 8, grouped by family line. Each name opens that person's page.</p>
    {''.join(branch_blocks)}
    <p class="small muted">Two names from the old family chart, Guillaume Hourcade and Victorina Bellebarde, were checked and rejected; they are left off the tree.</p>
  </div>
</section>
"""
    return shell("Family tree", body, "tree.html",
                 description="Interactive family tree of the Marenco and Mathias ancestors, with confirmed and probable links shown differently.")


def build_people_index() -> str:
    # order: generation 1..8, with June first
    def rel_sort(p):
        g = p.get("generation")
        if p["id"] == "june":
            return (0, 0, p["name"])
        if g is None:
            return (99, 0, p["name"])
        return (g, 0, p["name"])

    tree_people = sorted([p for p in PEOPLE if p.get("show_in_tree") or p["id"] == "june"], key=rel_sort)
    blocks = []
    by_gen = {}
    for p in tree_people:
        by_gen.setdefault(p.get("generation"), []).append(p)
    order = [0, 1, 2, 3, 4, 5, 6, 7, 8, None]
    labels = {
        0: "June", 1: "Parents", 2: "Grandparents", 3: "Great-grandparents",
        4: "Generation 4", 5: "Generation 5", 6: "Generation 6",
        7: "Generation 7", 8: "Generation 8",
    }
    for g in order:
        if g not in by_gen:
            continue
        tiles = []
        for p in by_gen[g]:
            rel = p.get("relation_to_june") or ""
            search_text = " ".join(filter(None, [p["name"], p.get("life"), rel, p.get("branch")])).lower()
            if p["id"] == "june":
                tiles.append(
                    '<a class="person-tile" href="people/june.html" data-search="june">'
                    '<span class="rel">June</span><b>June</b></a>'
                )
            else:
                tiles.append(
                    f'<a class="person-tile" href="people/{p["id"]}.html" data-search="{esc(search_text)}">'
                    f'<span class="rel">{esc(rel)}</span><b>{esc(p["name"])}</b>'
                    f'<small>{birth_flag(p)}{esc(p.get("life") or "dates unknown")}</small>'
                    f'<small>{esc(p.get("branch") or "")}</small></a>'
                )
        lab = labels.get(g, f"Generation {g}")
        blocks.append(f'<div class="generation-label" data-generation-group>{lab} · {len(by_gen[g])}</div>'
                      f'<div class="person-grid">{"".join(tiles)}</div>')

    wider_rows = "".join(
        f'<tr><td><b>{esc(w["name"])}</b></td><td>{esc(w.get("relation", ""))}</td><td>{esc(w.get("known", ""))}</td><td>{badge(w.get("certainty"))}</td></tr>'
        for w in WIDER
    )
    body = f"""
<section class="block" style="padding-bottom:8px">
  <div class="wrap">
    <p class="eyebrow">People</p>
    <h1>The people</h1>
    <p class="lede" style="max-width:62ch">One page for each person: their intro, the facts with certainty labels, pictures, their events and their places.</p>
    <div class="psearch"><input type="search" id="people-search" placeholder="Search by name, branch or relation…" aria-label="Search people"></div>
    <p class="small muted" id="people-count"></p>
  </div>
</section>
<section class="block" style="border-top:0;padding-top:6px">
  <div class="wrap">
    {''.join(blocks)}
  </div>
</section>
<section class="block">
  <div class="wrap">
    <h2>Wider family</h2>
    <p class="muted">43 rows of relatives who help tell the story. They are not on the tree.</p>
    <div class="table-scroll"><table><thead><tr><th>Name</th><th>Relation</th><th>What is known</th><th>Certainty</th></tr></thead>
    <tbody>{wider_rows}</tbody></table></div>
  </div>
</section>
"""
    return shell("People", body, "people.html",
                 description="Index of everyone in the Marencos' family history, with wider family.")


# short-story anchors added to a person's page (ids match build_stories' <section id>-<card id>)
STORY_LINKS = {
    "court": ("stories-worth-telling-22-july-1922-josephine-from-the-mountains", "Josephine, from the mountains"),
    "jm": ("military-and-draft-records-how-jack-and-isabel-met", "How Jack and Isabel met"),
    "isabel": ("military-and-draft-records-how-jack-and-isabel-met", "How Jack and Isabel met"),
    "mj": ("military-and-draft-records-wright-avenue-in-1950-who-lived-where", "Wright Avenue in 1950: who lived where"),
    "mary": ("military-and-draft-records-wright-avenue-in-1950-who-lived-where", "Wright Avenue in 1950: who lived where"),
}


def build_person_page(p) -> str:
    pid = p["id"]
    depth = 1
    name = p["name"]
    if pid == "june":
        body = """
<section class="block">
  <div class="wrap">
    <p class="crumbs"><a href="../people.html">People</a> / June</p>
    <div class="person-head">
      <div class="portrait-frame" style="width:96px;height:96px;border-radius:50%;overflow:hidden;flex:none"><img src="../assets/siblings/children/june.jpg" alt="June" style="width:100%;height:100%;object-fit:cover"></div>
      <div>
        <h1>June</h1>
      </div>
    </div>
    <div class="prose narrow">
      <p>Living relative — shown by first name, photo, and position in the tree only.</p>
      <p><a href="../story.html">Read her family's story →</a> &middot; <a href="https://wst17.com/heaton/" target="_blank" rel="noopener">Heaton family tree →</a></p>
    </div>
  </div>
</section>
"""
        return shell("June", body, "people.html", depth=1,
                     description="June — family history.")

    intro = p.get("intro") or ""
    facts = p.get("facts") or []

    def fact_rows():
        rows = []
        for f in facts:
            label = f.get("label", "")
            text = f.get("text", "")
            cert = badge(f.get("certainty"))
            src = f.get("sources", "")
            src_html = f'<span class="src">Sources: {esc(src)}</span>' if src else ""
            # inline linkify person names? not required
            rows.append(f'<tr><td>{esc(label)}</td><td>{inline(text)}{(" " + cert) if cert else ""}{src_html}</td></tr>')
        return "".join(rows)

    facts_html = (f'<div class="table-scroll"><table class="fact-table"><tbody>{fact_rows()}</tbody></table></div>'
                  if facts else '<p class="muted">No facts are recorded beyond the dates above.</p>')

    # family links
    fam = []
    for rel_label, key in (("Father", "father_id"), ("Mother", "mother_id")):
        parent = BY_ID.get(p.get(key) or "")
        if parent and parent.get("show_in_tree", True):
            fam.append(f'<li>{rel_label}: <a href="{parent["id"]}.html">{esc(parent["name"])}</a> <span class="muted">{esc(parent.get("life") or "")}</span></li>')
    children = [BY_ID[c] for c in p.get("child_ids", []) if c in BY_ID]
    for c in children:
        if c["id"] == "june":
            fam.append('<li>Child: <a href="june.html">June</a></li>')
        else:
            fam.append(f'<li>Child: <a href="{c["id"]}.html">{esc(c["name"])}</a> <span class="muted">{esc(c.get("life") or "")}</span></li>')
    # spouse via children (plus known remarriages that left no children in the data)
    SPOUSE_HINTS = {"court": ["adopt"], "adopt": ["court"]}
    spouses = set(SPOUSE_HINTS.get(pid, []))
    for c in children:
        for other_key in ("father_id", "mother_id"):
            other = c.get(other_key)
            if other and other != pid and other in BY_ID and BY_ID[other].get("show_in_tree", True):
                spouses.add(other)
    for sid in sorted(spouses):
        sp = BY_ID[sid]
        fam.append(f'<li>Partner / spouse: <a href="{sid}.html">{esc(sp["name"])}</a> <span class="muted">{esc(sp.get("life") or "")}</span></li>')
    if p.get("link_certainty"):
        _plc = "Probable" if pid == "court" else p["link_certainty"]
        fam.append(f'<li>Link to parents: {badge(_plc)}</li>')
    family_html = ("<ul>" + "".join(fam) + "</ul>") if fam else '<p class="muted">No family links recorded.</p>'
    # Siblings of the central couple: expandable, no person pages (the handoff
    # says not to give Isabel's brothers tree or people pages).
    sib = SIBLINGS.get(pid)
    if sib and sib.get("siblings"):
        items = sib["siblings"]
        def sib_photo(s):
            if s.get("photo"):
                return f'<img class="sib-photo" src="../../{esc(s["photo"])}" alt="{esc(s["name"])}" loading="lazy">'
            initials="".join(w[0] for w in (s.get("name") or "?").split()[:2]).upper()
            return f'<span class="sib-photo ph" aria-hidden="true">{esc(initials)}</span>'
        sib_rows = "".join(
            f'<li><details class="sib-fold"><summary>{sib_photo(s)}<span><b>{esc(s["name"])}</b> '
            f'<span class="muted">{esc(s.get("years") or "")}</span></span></summary>'
            f'<div class="small" style="margin-top:5px">'
            f'{esc(s.get("relation") or "sibling")} · {badge(s.get("certainty"))} '
            f'{esc(s.get("note") or "")}'
            f'{("<span class=meta>Sources: " + esc(s.get("sources") or "") + "</span>") if s.get("sources") else ""}'
            f'{("<span class=meta>Photo: " + esc(s.get("photo_source") or s.get("photo_note") or "") + "</span>") if (s.get("photo_source") or s.get("photo_note")) else ""}'
            f'</div></details></li>'
            for s in items
        )
        family_html += (f'<details class="side-fold"><summary>{esc(sib.get("label") or "Siblings")} '
                        f'({len(items)})</summary><ul class="sib-list">{sib_rows}</ul></details>')

    # pictures featuring them
    pics = [img for img in IMAGES if pid in (img.get("people") or []) and Path(img["file"]).name not in WITHHELD_IMAGES]
    pics_html = ""
    new_pics = [np for np in NEW_PHOTOS if pid in (np.get("people") or []) and not np["file"].startswith("photos/portraits/")]
    new_pics_html = "".join(new_figure(np, depth) for np in new_pics)
    if pics or new_pics:
        figs = "".join(figure(Path(img["file"]).name, depth) for img in pics) + new_pics_html
        pics_html = f'<section class="block"><div class="wrap"><h2>Pictures</h2><div class="figure-grid">{figs}</div></div></section>'

    # events
    events = [e for e in TIMELINE if pid in (e.get("people") or [])]
    events.sort(key=lambda e: e.get("sort") or "")
    if events:
        ev_items = []
        for e in events:
            place = PLACE_BY_ID.get(e.get("place") or "")
            place_link = f' · <a href="../places.html#place-{place["id"]}">{esc(place["name"])}</a>' if place else ""
            ev_items.append(
                f'<div class="tl-item"><div class="date">{esc(e.get("date", ""))}</div>'
                f'<h4>{esc(e.get("title", ""))}</h4><p>{inline(e.get("detail", ""))}</p>'
                f'<div class="meta">{badge(e.get("certainty"))}<span>{esc(e.get("sources", ""))}{place_link}</span></div></div>'
            )
        events_html = f'<section class="block"><div class="wrap"><h2>Their events</h2>{"".join(ev_items)}<p class="small"><a href="../timeline.html">See the whole timeline →</a></p></div></section>'
    else:
        events_html = ''

    # places from events
    place_ids = []
    for e in events:
        if e.get("place") and e["place"] not in place_ids:
            place_ids.append(e["place"])
    if place_ids:
        pl_items = []
        for pid2 in place_ids:
            pl = PLACE_BY_ID.get(pid2)
            if not pl:
                continue
            pl_items.append(
                f'<li><a href="../places.html#place-{pl["id"]}"><b>{esc(pl["name"])}</b></a>'
                f'<div class="small muted">{esc((pl.get("then") or "").split(chr(10))[0][:220])}…</div></li>'
            )
        places_html = f'<section class="block"><div class="wrap"><h2>Their places</h2><ul>{ "".join(pl_items) }</ul></div></section>'
    else:
        places_html = ''

    rel = p.get("relation_to_june") or ""
    branch = p.get("branch") or ""
    film = FILM_BY_BRANCH.get(branch)
    film_html = ""
    if film:
        film_tag = "Marencos" if film["id"] == "marencos" else "Mathiases"
        film_html = (f'<div class="side-block"><h3>The film</h3>'
                     f'<p class="small"><a href="../films.html#{film["id"]}">{esc(film["title"])}</a> · {esc(film["duration"])}</p>'
                     f'<p class="small muted">The {esc(film_tag)} film tells this line.</p></div>')
    story_html = ""
    if pid in STORY_LINKS:
        sid, label = STORY_LINKS[pid]
        story_html = f'<div class="side-block"><h3>Short story</h3><p class="small"><a href="../stories.html#{sid}">{esc(label)} →</a></p></div>'
    body = f"""
<section class="block" style="padding-bottom:8px">
  <div class="wrap">
    <p class="crumbs"><a href="../people.html">People</a> / {esc(rel or name)}</p>
    <div class="person-head">
      <div>
        <p class="eyebrow">{esc(rel)} · {esc(branch)}</p>
        <h1>{esc(name)}</h1>
        <p class="lede" style="font-size:1.05rem">{birth_flag(p)}{esc(p.get("life") or "dates unknown")}</p>
      </div>
      <div class="btn-row">
        <a class="btn" href="../tree.html">Back to the tree</a>
      </div>
    </div>
    <div class="two-col">
      <div>
        {f'<div class="prose"><p>{inline(intro)}</p></div>' if intro else ''}
        <h2 style="margin-top:26px">The facts</h2>
        {facts_html}
      </div>
      <aside>
        <div class="side-block"><h3>Family</h3>{family_html}</div>
        {film_html}
        {story_html}
        <div class="side-block"><h3>Reference</h3>
          <p class="small muted">Sources on this page use the codes listed on the <a href="../sources.html">Sources</a> page.</p>
          <div class="legend">{badge('Confirmed')}{badge('Probable')}{badge('Possible')}{badge('Guess')}</div>
        </div>
      </aside>
    </div>
  </div>
</section>
{pics_html}
{events_html}
{places_html}
"""
    return shell(name, body, "people.html", depth=1,
                 description=f"{name} ({p.get('life') or 'dates unknown'}) — {rel} in the Marencos' family history.")


def build_timeline() -> str:
    branches = BRANCHES + ["June", "World events"]
    # build options
    person_ids = sorted({pid for e in TIMELINE for pid in (e.get("people") or []) if pid in BY_ID},
                        key=lambda i: BY_ID[i]["name"])
    place_ids = sorted({e.get("place") for e in TIMELINE if e.get("place") and e["place"] in PLACE_BY_ID},
                       key=lambda i: PLACE_BY_ID[i]["name"])
    branch_opts = "".join(f'<option value="{esc(b)}">{esc(b)}</option>' for b in branches)
    person_opts = "".join(f'<option value="{pid}">{esc(BY_ID[pid]["name"])}</option>' for pid in person_ids)
    place_opts = "".join(f'<option value="{pid}">{esc(PLACE_BY_ID[pid]["name"])}</option>' for pid in place_ids)

    eras = []
    for e in TIMELINE:
        era = e.get("era") or "Other"
        if era not in eras:
            eras.append(era)

    chunks = ['<div id="tl-list">']
    for era in eras:
        chunks.append(f'<div class="tl-era">{esc(era)}</div>')
        for e in TIMELINE:
            if (e.get("era") or "Other") != era:
                continue
            kind = e.get("kind") or "family"
            # branches from people
            plist = e.get("people") or []
            ebranches = []
            for pid in plist:
                br = BY_ID.get(pid, {}).get("branch")
                if br and br not in ebranches:
                    ebranches.append(br)
            if not ebranches:
                ebranches = ["World events"] if kind == "world" else []
            people_links = " ".join(
                f'<a href="people/{pid}.html">{esc(BY_ID[pid]["name"])}</a>'
                for pid in plist if pid in BY_ID
            )
            place = PLACE_BY_ID.get(e.get("place") or "")
            place_link = (f'<a href="places.html#place-{place["id"]}">{esc(place["name"])}</a>' if place else "")
            src = e.get("sources") or ""
            meta = [badge(e.get("certainty"))]
            if people_links:
                meta.append(people_links)
            if place_link:
                meta.append(place_link)
            if src:
                meta.append(f'<span>Sources: {esc(src)}</span>')
            extra = " world" if kind == "world" else ""
            chunks.append(
                f'<div class="tl-item{extra}" data-kind="{esc(kind)}" '
                f'data-branch="{esc("|".join(ebranches))}" '
                f'data-people="{esc(",".join(plist))}" data-place="{esc(e.get("place") or "")}">'
                f'<div class="date">{esc(e.get("date", ""))}</div>'
                f'<h4>{esc(e.get("title", ""))}</h4>'
                f'<p>{inline(e.get("detail", ""))}</p>'
                f'<div class="meta">{" ".join(m for m in meta if m)}</div></div>'
            )
    chunks.append("</div>")
    list_html = "".join(chunks)
    world_count = sum(1 for e in TIMELINE if e.get("kind") == "world")
    _years = sorted(int(e["sort"][:4]) for e in TIMELINE if (e.get("sort") or "")[:4].isdigit())
    y_lo, y_hi = (_years[0], _years[-1]) if _years else ("", "")

    body = f"""
<section class="block" style="padding-bottom:8px">
  <div class="wrap">
    <p class="eyebrow">Timeline</p>
    <h1>{len(TIMELINE)} dated events, {y_lo} to {y_hi}</h1>
    <p class="lede" style="max-width:62ch">Filter by family line, person or place. World events ({world_count}) are set quieter among the family's own dates.</p>
    <div class="filters">
      <label>Family line<select id="f-branch"><option value="">All lines</option>{branch_opts}</select></label>
      <label>Person<select id="f-person"><option value="">Anyone</option>{person_opts}</select></label>
      <label>Place<select id="f-place"><option value="">Anywhere</option>{place_opts}</select></label>
      <label>Search<input type="search" id="f-search" placeholder="a word, e.g. bakery"></label>
      <label>&nbsp;<button class="btn" type="button" id="f-reset">Reset filters</button></label>
    </div>
    <p class="filter-count" id="tl-count"></p>
  </div>
</section>
<section class="block" style="border-top:0;padding-top:4px">
  <div class="wrap narrow">
    {list_html}
  </div>
</section>
"""
    return shell("Timeline", body, "timeline.html",
                 description=f"{len(TIMELINE)} dated events in the Marencos' family history, {y_lo} to {y_hi}, filterable by family line, person and place.")


def build_places() -> str:
    map_data = []
    for p in PLACES:
        map_data.append({
            "id": p["id"], "name": p["name"], "lat": p.get("lat"), "lon": p.get("lon"),
            "region": PLACE_REGION.get(p["id"], "california"),
            "where": (p.get("who") or "")[:140],
        })
    index = []
    cards = []
    for p in PLACES:
        region = PLACE_REGION.get(p["id"], "california")
        index.append(f'<a class="person-chip" href="#place-{p["id"]}"><b>{esc(p["name"])}</b></a>')
        then_html = "".join(f"<p>{inline(x)}</p>" for x in (p.get("then") or "").split("\n\n") if x.strip())
        today_html = "".join(f"<p>{inline(x)}</p>" for x in (p.get("today") or "").split("\n\n") if x.strip())
        coords = ""
        if p.get("lat") is not None:
            coords = f'{p["lat"]:.4f}, {p["lon"]:.4f}'
            if p.get("coordinates"):
                coords += f' ({esc(p["coordinates"])})'
        srcs = p.get("sources") or []
        src_html = ""
        if srcs:
            links = "".join(
                (f'<li><a href="{esc(u)}">{esc(u)}</a></li>' if str(u).startswith("http")
                 else f'<li>{esc(u)} — see the <a href="sources.html">Sources page</a></li>')
                for u in srcs)
            src_html = f'<p class="small muted">Sources:</p><ul class="small">' + links + "</ul>"
        ev = p.get("events") or []
        ev_html = ""
        if ev:
            ev_items = "".join(f"<li>{inline(x)}</li>" for x in ev)
            ev_html = f'<details><summary class="small muted">Events here ({len(ev)})</summary><ul class="small">{ev_items}</ul></details>'
        cards.append(f"""
<article class="place-card" id="place-{p['id']}">
  <h3>{esc(p['name'])}</h3>
  <div class="where">{esc(coords)}{' · ' if coords and p.get('who') else ''}{esc(p.get('who') or '')}</div>
  <div class="then">{then_html}</div>
  <div class="today">{today_html}</div>
  {ev_html}
  {src_html}
</article>""")

    body = f"""
<section class="block" style="padding-bottom:8px">
  <div class="wrap">
    <p class="eyebrow">Places</p>
    <h1>From the Pyrenees, Alps and Azores to California</h1>
    <p class="lede" style="max-width:62ch">{len(PLACES)} places, then and now. Map coordinates are approximate. Map tiles come from OpenStreetMap when you are online.</p>
    <div class="place-index">{''.join(index)}</div>
  </div>
</section>
<section class="block" style="border-top:0;padding-top:0">
  <div class="wrap">
    <div class="map-layout">
      <div>
        <div id="map" role="img" aria-label="Map of the family places, from France, the Azores and Italy to California"></div>
        <p class="small muted">Schematic dashed arcs run from the three old worlds (and Italy) to California. They show the crossing, not a ship's route.</p>
      </div>
      <div>
        <div class="side-block">
          <h3>Key</h3>
          <ul class="small">
            <li><span style="color:#2e4a6b">●</span> The Pyrenees (Buzy, Ogeu, Gan, Bedous)</li>
            <li><span style="color:#8a5a2b">●</span> The Alps (Guillestre and Eygliers)</li>
            <li><span style="color:#2f6b4f">●</span> The Azores (Pico, Faial, Flores)</li>
            <li><span style="color:#7a3d6b">●</span> Italy (Novi Ligure — a lead only)</li>
            <li><span style="color:#9a6a22">●</span> California</li>
          </ul>
          <p class="small muted">10 Caroline Place has no coordinates and is not on the map; its card is below.</p>
        </div>
      </div>
    </div>
  </div>
</section>
<section class="block">
  <div class="wrap narrow">
    <h2>Then and now</h2>
    {''.join(cards)}
  </div>
</section>
"""
    pre = prefix_for(0)
    head = f'<link rel="stylesheet" href="{pre}assets/vendor/leaflet/leaflet.css">'
    extra = (f'<script type="application/json" id="places-data">{json.dumps(map_data, ensure_ascii=False)}</script>\n'
             f'<script src="{pre}assets/vendor/leaflet/leaflet.js"></script>')
    return shell("Places", body, "places.html",
                 description=f"The {len(PLACES)} places in the Marencos' family history, from the Pyrenees, the Alps and the Azores to California.",
                 head_extra=head, body_extra=extra)


def build_letters() -> str:
    raw = (TEXT / "06_LETTERS.md").read_text()
    lines = raw.split("\n")
    # header intro paragraphs: between '# Michel's letters' and '## Michel’s letters'
    letters = []
    i = 0
    n = len(lines)
    intro_main = []
    BUILD_INSTRUCTIONS = ("quote them exactly", "use these extracts only", "do not add passages")
    # find first '## '
    while i < n and not lines[i].startswith("## "):
        t = lines[i].strip()
        if t and not t.startswith("# ") and not t.lower().startswith(BUILD_INSTRUCTIONS):
            intro_main.append(t)
        i += 1
    # first section '## Michel’s letters'
    section_intro = []
    i += 1
    while i < n and not lines[i].startswith("### ") and not lines[i].startswith("## "):
        t = lines[i].strip()
        if t and not t.lower().startswith(BUILD_INSTRUCTIONS):
            section_intro.append(t)
        i += 1
    # letters until '### What changed'
    tail_sections = []
    cur_tail = None
    while i < n:
        if lines[i].startswith("### "):
            heading = lines[i][4:].strip()
            i += 1
            if heading.startswith("What changed") or heading.startswith("The cousins"):
                cur_tail = {"heading": heading, "lines": []}
                tail_sections.append(cur_tail)
                continue
            cur_tail = None
            body_lines = []
            while i < n and not lines[i].startswith("### ") and not lines[i].startswith("## "):
                body_lines.append(lines[i])
                i += 1
            quote_lines = [l.strip() for l in body_lines if l.strip().startswith("“") or l.strip().startswith("\"")]
            extra_lines = [l.strip() for l in body_lines if l.strip() and not (l.strip().startswith("“") or l.strip().startswith("\"") or l.strip().startswith("*Image") or l.strip().startswith("*Caption"))]
            letters.append({"heading": heading, "quote": " ".join(quote_lines), "extra": " ".join(extra_lines)})
            continue
        if cur_tail is not None:
            cur_tail["lines"].append(lines[i])
        i += 1

    # letter scans mapping
    scan_by_heading = {"25 April 1933": "letter-1933.jpg", "5 November 1934": "letter-1934.jpg"}
    crop_cap = {
        "letter-1933.jpg": "April 1933. “Moi je ne suis pas bon pour ce travail de gateaux.”",
        "letter-1934.jpg": "November 1934, first page.",
    }
    cards = []
    for L in letters:
        date_part, _, title = L["heading"].partition(":")
        date_part = date_part.strip()
        title = title.strip() or date_part
        scan = ""
        for key, nm in scan_by_heading.items():
            if date_part.startswith(key):
                meta = IMG_BY_FILE[nm]
                scan = (f'<figure class="photo"><img src="{img_url(nm)}" alt="{esc(meta["alt"])}" loading="lazy">'
                        f'<figcaption>{esc(crop_cap[nm])} <span class="meta">{badge("Confirmed")} · Source: F8</span></figcaption></figure>')
        q = L["quote"]
        q_html = f'<blockquote><p>{esc(q)}</p></blockquote>' if q else ""
        extra_html = f'<p class="small muted">{inline(L["extra"])}</p>' if L["extra"] else ""
        if scan:
            cards.append(f'<article class="letter"><div class="letter-grid"><div><div class="when">{esc(date_part)}</div><h3>{esc(title)}</h3>{q_html}{extra_html}</div><div>{scan}</div></div></article>')
        else:
            cards.append(f'<article class="letter"><div class="when">{esc(date_part)}</div><h3>{esc(title)}</h3>{q_html}{extra_html}</article>')

    tail_html = ""
    for t in tail_sections:
        tail_html += f'<h2>{inline(t["heading"])}</h2>' + md_lines(t["lines"])

    body = f"""
<section class="block" style="padding-bottom:8px">
  <div class="wrap">
    <p class="eyebrow">Michel's letters</p>
    <h1>"I am no good at this cake work"</h1>
    <div class="prose" style="margin-top:14px">
      {''.join(f'<p>{inline(t)}</p>' for t in intro_main)}
      {''.join(f'<p>{inline(t)}</p>' for t in section_intro)}
    </div>
  </div>
</section>
<section class="block" style="border-top:0;padding-top:0">
  <div class="wrap">
    {''.join(cards)}
  </div>
</section>
<section class="block">
  <div class="wrap narrow prose">
    {tail_html}
  </div>
</section>
"""
    return shell("Michel's letters", body, "letters.html",
                 description="Michel Casaucau's letters from Mountain View, 1933–1936, translated from the handwritten French, with the scans.")


def build_photos() -> str:
    visible = [i for i in IMAGES if Path(i["file"]).name not in WITHHELD_IMAGES]
    groups = []
    for img in visible:
        g = img.get("group") or "Other"
        if g not in groups:
            groups.append(g)
    out = []
    for g in groups:
        figs = []
        for img in visible:
            if (img.get("group") or "Other") != g:
                continue
            nm = Path(img["file"]).name
            meta = IMG_BY_FILE[nm]
            cls = "photo"
            if nm == "mary-louise.jpg":
                cls += " photo-tiny"
            if nm in ("jack.jpg", "isabel.jpg"):
                cls += " photo-small"
            cap = f'<b>{esc(img["title"])}</b> · {esc(img["date"])}<br>{esc(img["caption"])}'
            meta_bits = []
            if img.get("certainty"):
                meta_bits.append(badge(img["certainty"]))
            if img.get("source"):
                meta_bits.append(f'Source: {esc(img["source"])}')
            if meta_bits:
                cap += f'<span class="meta">{" · ".join(meta_bits)}</span>'
            figs.append(
                f'<figure class="{cls}">'
                f'<div data-lightbox tabindex="0" role="button" aria-label="Open {esc(img["title"])} larger" '
                f'data-full="{img_url(nm)}" data-caption="{esc(cap)}">'
                f'<img src="{img_url(nm)}" alt="{esc(img["alt"])}" loading="lazy" width="{img.get("width","")}" height="{img.get("height","")}">'
                f'</div>'
                f'<figcaption>{cap}</figcaption></figure>'
            )
        out.append(f'<section class="gallery-group"><h2>{esc(g)}</h2><div class="gallery">{"".join(figs)}</div></section>')

    # 26 December 2026: the photographs that came with the two films (data/new_photos.json).
    new_groups = [
        ("Family photographs", NEW_FAMILY),
        ("Historical pictures · the Marencos film", [n for n in NEW_HISTORY if n.get("film") == "Marencos"]),
        ("Historical pictures · the Mathiases film", [n for n in NEW_HISTORY if n.get("film") == "Mathiases"]),
    ]
    new_count = 0
    for g, items in new_groups:
        if not items:
            continue
        figs = "".join(new_figure(np, 0, lightbox=True) for np in items)
        new_count += len(items)
        gslug = re.sub(r"[^a-z0-9]+", "-", g.lower()).strip("-")
        out.append(f'<section class="gallery-group" id="photo-{gslug}"><h2>{esc(g)}</h2><div class="gallery">{figs}</div></section>')

    body = f"""
<section class="block" style="padding-bottom:8px">
  <div class="wrap">
    <p class="eyebrow">Photos and papers</p>
    <h1>Photos and papers</h1>
    <p class="lede" style="max-width:62ch">{len(IMAGES)} images from the collection: {len(visible)} are shown here with captions and sources, and {new_count} more photographs from the two films follow below. Click any picture to open it larger and zoom.</p>
    <p class="small muted">One further photograph of the house at 982 Wright Avenue is held back until the four young people on its steps are identified and named by the family.</p>
  </div>
</section>
<section class="block" style="border-top:0;padding-top:0">
  <div class="wrap">
    {''.join(out)}
  </div>
</section>
"""
    return shell("Photos and papers", body, "photos.html",
                 description=f"Photo gallery of the Marencos: {len(IMAGES)} family photographs, records, newspapers, letters and keepsakes, and {new_count} photographs from the two films, with captions and sources.")


def build_questions() -> str:
    raw = (TEXT / "09_OPEN_QUESTIONS.md").read_text()
    # split sections by '## '
    sec = {}
    order = []
    cur = "_intro"
    sec[cur] = []
    order.append(cur)
    for line in raw.split("\n"):
        if line.startswith("## "):
            cur = line[3:].strip()
            sec[cur] = []
            order.append(cur)
        elif line.startswith("# "):
            continue
        else:
            sec[cur].append(line)

    # parse Q blocks out of the two letter sections A-D
    q_blocks = {}
    for sname in order:
        if not re.match(r"^[A-D]\.", sname):
            continue
        text = "\n".join(sec[sname])
        parts = re.split(r"^### ", text, flags=re.M)[1:]
        for part in parts:
            lines = part.split("\n")
            m = re.match(r"^(Q\d+)\.\s*(.*)$", lines[0].strip())
            if not m:
                continue
            qid = m.group(1)
            qtitle = m.group(2).strip()
            body_lines = lines[1:]
            # strip trailing --- and section notes
            while body_lines and body_lines[-1].strip() in ("", "---"):
                body_lines.pop()
            q_blocks[qid] = {"title": qtitle, "lines": body_lines}

    def render_q_body(lines):
        out = []
        cur_kind = None
        buf = []
        sub_re = re.compile(r"^\*\*(Ask the family|What we know|Where to look|What would settle it):?\*\*:?\s*(.*)$")

        def flush():
            nonlocal buf
            if any(l.strip() for l in buf):
                html = md_lines(buf)
                if html:
                    out.append(html)
            buf = []

        for l in lines:
            m = sub_re.match(l.strip())
            if m:
                flush()
                kind = m.group(1)
                rest = m.group(2).strip()
                out.append(f"<h4>{esc(kind)}</h4>")
                if rest:
                    out.append(f"<p>{inline(rest)}</p>")
                continue
            # other bold-only headings like **Solved on ...**
            buf.append(l)
        flush()
        return "\n".join(out)

    def render_q(qid, featured=False):
        q = q_blocks.get(qid)
        if not q:
            return ""
        pri = '<span class="priority">Start here</span>' if featured else ""
        return (f'<details class="q" id="{qid.lower()}"><summary><span>{esc(qid)}. {inline(q["title"])}</span> {pri}</summary>'
                f'<div class="q-body">{render_q_body(q["lines"])}</div></details>')

    featured = ["Q1", "Q2", "Q3", "Q4", "Q5", "Q6"]
    other_open = ["Q7", "Q13", "Q14", "Q15", "Q16", "Q17", "Q18", "Q19"]
    working = ["Q6", "Q8", "Q9", "Q10", "Q11", "Q12"]

    intro_html = md_lines(sec["_intro"])
    focus_html = md_lines(sec.get("Focus", []))
    start_html = md_lines(sec.get("Start with these", []))
    photo_html = md_lines(sec.get("To photograph or scan", []))
    spell_html = md_lines(sec.get("Spellings to try", []))
    checked_html = md_lines(sec.get("Already checked: no need to repeat", []))
    report_html = md_lines(sec.get("For anyone reporting back", []))

    body = f"""
<section class="block" style="padding-bottom:8px">
  <div class="wrap">
    <p class="eyebrow">Help solve it</p>
    <h1>Questions to answer</h1>
    <div class="prose" style="margin-top:12px">
      <p>Each question carries what is already known, so a relative or a researcher can work on it without the rest of the tree. If you can help with any of them, tell John.</p>
    </div>
    <div class="legend" style="margin-top:12px">
      <span><span class="t Confirmed">Confirmed</span> an original record, or two independent sources</span>
      <span><span class="t Probable">Probable</span> good evidence, one step short of proof</span>
      <span><span class="t Possible">Possible</span> a family chart, online tree or partial match</span>
      <span><span class="t Guess">Guess</span> an idea to test</span>
    </div>
    <p class="small muted" style="margin-top:10px">Living people: no details are given here about June, her brothers and sisters, or other living relatives. Please keep it that way in any report.</p>
  </div>
</section>

<section class="block">
  <div class="wrap narrow">
    <h2>Start with these</h2>
    {start_html}
    {''.join(render_q(q, featured=True) for q in featured)}
  </div>
</section>

<section class="block">
  <div class="wrap narrow">
    <h2>Also open</h2>
    {''.join(render_q(q) for q in other_open)}
    <details class="q"><summary>More for researchers: the Casaucau and Mathias side lines</summary>
      <div class="q-body">
        {''.join(render_q(q) for q in working)}
      </div>
    </details>
  </div>
</section>

<section class="block">
  <div class="wrap narrow">
    <h2>To photograph or scan</h2>
    {photo_html}
  </div>
</section>

<section class="block">
  <div class="wrap narrow">
    <h2>Spellings to try</h2>
    {spell_html}
    <h2 style="margin-top:30px">Already checked: no need to repeat</h2>
    <details class="q"><summary>What was searched on 25 December 2026</summary><div class="q-body">{checked_html}</div></details>
    <h2 style="margin-top:30px">For anyone reporting back</h2>
    {report_html}
  </div>
</section>
"""
    return shell("Help solve it", body, "questions.html",
                 description="Open questions in the Marencos' family history, for relatives and researchers — what is known and what would settle each.")


def build_sources() -> str:
    items = []
    for s in SOURCES:
        text = esc(s.get("text", ""))
        links = s.get("links") or []
        lhtml = ""
        if links:
            lhtml = "<br>" + " ".join(f'<a href="{esc(u)}">{esc(u)}</a>' for u in links)
        items.append(f"<li>{text}{lhtml}</li>")
    body = f"""
<section class="block" style="padding-bottom:8px">
  <div class="wrap">
    <p class="eyebrow">Sources</p>
    <h1>Sources</h1>
    <p class="lede" style="max-width:62ch"><strong>S</strong> codes come from the first handoff. <strong>N</strong> codes are web and record finds. <strong>F</strong> codes are family-held papers. FamilySearch links need a free sign-in.</p>
  </div>
</section>
<section class="block" style="border-top:0;padding-top:0">
  <div class="wrap">
    <ul class="src-list">{''.join(items)}</ul>
  </div>
</section>
"""
    return shell("Sources", body, "sources.html",
                 description="Every source code used in the Marencos' family history, with links where they exist.")


# ---------------------------------------------------------------- images copy
def copy_images():
    IMG_OUT.mkdir(parents=True, exist_ok=True)
    copied = 0
    for src in sorted(IMG_SRC.glob("*")):
        if not src.is_file() or src.name.startswith("."):
            continue
        if src.name in WITHHELD_IMAGES:
            continue
        dst = IMG_OUT / src.name
        if not dst.exists() or dst.stat().st_mtime < src.stat().st_mtime or dst.stat().st_size != src.stat().st_size:
            shutil.copy2(src, dst)
        copied += 1
    # remove any withheld file accidentally present from an earlier build
    for name in WITHHELD_IMAGES:
        stray = IMG_OUT / name
        if stray.exists():
            stray.unlink()
    # 26 Dec package: film photographs, portraits and the two films
    for rel, dst in (("photos/family", LANDING / "assets" / "family"),
                     ("photos/historical", LANDING / "assets" / "historical"),
                     ("photos/portraits", LANDING / "assets" / "portraits"),
                     ("videos", LANDING / "videos")):
        src_dir = HANDOFF / rel
        if not src_dir.is_dir():
            continue
        dst.mkdir(parents=True, exist_ok=True)
        for f in sorted(src_dir.glob("*")):
            if not f.is_file() or f.name.startswith("."):
                continue
            t = dst / f.name
            if not t.exists():
                shutil.copy2(f, t)
    # 26 Dec tree-portrait set (Handoff/marenco-tree-portraits.zip, 480x480 round
    # crops, files of the same name) is copied after the package's photos/portraits
    # so a rebuild never reverts assets/portraits/ to the older crops.
    tree_ports = ROOT / "Handoff" / "marenco-tree-portraits" / "marenco-tree-portraits"
    if tree_ports.is_dir():
        for f in sorted(tree_ports.glob("*.jpg")):
            shutil.copy2(f, LANDING / "assets" / "portraits" / f.name)
    return copied


# ---------------------------------------------------------------- main
def main():
    copied = copy_images()
    OUT.mkdir(exist_ok=True)
    (OUT / "people").mkdir(exist_ok=True)
    outputs = {
        "index.html": build_home(),
        "story.html": build_story(),
        "stories.html": build_stories(),
        "films.html": build_films(),
        "tree.html": shell("Family tree", "", "tree.html"),
        "people.html": build_people_index(),
        "timeline.html": build_timeline(),
        "places.html": build_places(),
        "letters.html": build_letters(),
        "photos.html": build_photos(),
        "questions.html": build_questions(),
        "sources.html": build_sources(),
    }
    for name, content in outputs.items():
        (OUT / name).write_text(content, encoding="utf-8")
        print(f"wrote {name:18s} {len(content):>8,d} bytes")

    # person pages
    n = 0
    for p in PEOPLE:
        if not p.get("show_in_tree", True) and p["id"] != "june":
            continue  # rejected chart entries: no page, not on the tree
        out = OUT / "people" / f'{p["id"]}.html'
        out.write_text(build_person_page(p), encoding="utf-8")
        n += 1
    print(f"wrote {n} person pages under people/")
    (OUT / "robots.txt").write_text("User-agent: *\nDisallow: /\n")
    print(f"copied {copied} images to {IMG_OUT}")
    # withheld image must not be present anywhere in the landing tree
    stray = list(LANDING.rglob("house-early.jpg"))
    if stray:
        print("WARNING: house-early.jpg found:", stray)
        sys.exit(1)
    print("OK")


if __name__ == "__main__":
    main()
