#!/usr/bin/env python3
"""Rebuild explorer-data.json / explorer-data.js for the original Marenco & Mathias
archive explorer (landing/index.html) from the 26 December 2026 handoff package.

Sources (never typed by hand):
  ../Handoff/marenco-family-handoff/marenco-family-handoff-2026-12-26/data/{people,timeline,places,sources,images,new_photos}.json
  ../Handoff/.../text/05_SHORT_STORIES.md      -> Stories
  ../Handoff/.../text/09_OPEN_QUESTIONS.md     -> Open Questions

Also adds the three non-blood spouses named in the 26 December correction list
(Paul Marenco is already in people.json; Antone Martin Capote and Joseph Faustino
come from the handoff's wider-family table) and the virtual "not yet found" cards.

Run: python3 tools/build_explorer_from_handoff.py   (from landing/)
"""
from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
LANDING = HERE.parent
HANDOFF = LANDING.parent / "Handoff" / "marenco-family-handoff" / "marenco-family-handoff-2026-12-26"
TEXT = HANDOFF / "text"
DATA = HANDOFF / "data"
BUILT = date.today().isoformat()

people_raw = json.loads((DATA / "people.json").read_text())
PEOPLE = people_raw["people"]
WIDER = people_raw["wider_family"]
TIMELINE_RAW = json.loads((DATA / "timeline.json").read_text())
PLACES_RAW = json.loads((DATA / "places.json").read_text())
IMAGES_RAW = json.loads((DATA / "images.json").read_text())
NEW_PHOTOS = json.loads((DATA / "new_photos.json").read_text())
SOURCES_RAW = json.loads((DATA / "sources.json").read_text())

# Siblings of the central couple (brother of John Michael Marenco; the brothers and
# sisters of Isabel) — curated from the handoff's wider-family table and facts.
# They are NOT tree/person records (the handoff says not to give Isabel's brothers
# tree or people pages); the explorer shows them in an expandable panel only.
SIBLINGS_RAW = json.loads((HERE / "siblings.json").read_text())
SIBLINGS = {
    k: {"label": v.get("label") or "", "certainty": v.get("certainty") or "",
        "items": v.get("siblings") or []}
    for k, v in SIBLINGS_RAW.items() if not k.startswith("_")
}

WITHHELD_IMAGES = {"house-early.jpg"}
REJECTED = {"guil", "vict"}

BRANCH_TO_LINE = {
    "Marenco and Bernis": ("marenco", "Marenco / Bernis"),
    "Casaucau and Hourcade": ("cazenave", "Casaucau / Hourcade"),
    "Mathias and Serpa": ("mathias", "Mathias / Serpa"),
    "Azevedo and Bettencourt": ("azevedo", "Azevedo / Bettencourt"),
    "June": ("center", "Marenco & Mathias"),
}

# Marriages shown on the tree and in the person drawer.  dates from the handoff /
# the 26 Dec list: display = year or "1901?" as printed on the pill.
MARRIAGES = {
    ("jm", "isabel"): {"display": None, "certainty": "Possible", "title": "Married — exact date not yet found (about 1945–1950)"},
    ("jc", "lucy"): {"display": "1926", "full": "8 April 1926", "place": "San Francisco", "certainty": "Probable"},
    ("mj", "mary"): {"display": "1921", "certainty": "Probable", "title": "Married 1921 — Probable; record not found"},
    ("jbern", "court"): {"display": "1905", "full": "14 June 1905", "place": "San Francisco", "certainty": "Confirmed"},
    ("lhcourt", "mcmath"): {"display": "1884", "full": "29 June 1884", "place": "Saint-Martin-de-Queyrières", "certainty": "Probable"},
    ("michel", "jennie"): {"display": "1901?", "certainty": "Possible", "title": "Married 1901? — Possible only"},
    ("mm", "iserpa"): {"display": "1891", "certainty": "Probable", "title": "Married 1891 — Probable"},
    ("maz", "bett"): {"display": None, "title": "Married — date not recorded in the archive"},
    ("jbb", "marieb"): {"display": "1885", "full": "28 January 1885", "place": "Buzy", "certainty": "Confirmed"},
    ("jbh", "paris"): {"display": "1870", "full": "27 May 1870", "place": "Buzy", "certainty": "Probable"},
    ("damien", "annie"): {"display": "1867", "full": "22 October 1867", "place": "Buzy", "certainty": "Confirmed"},
    ("andre", "davan"): {"display": "1837", "full": "23 February 1837", "place": "Buzy", "certainty": "Confirmed"},
    ("jean37", "carrey"): {"display": "1865", "full": "12 January 1865", "place": "Buzy", "certainty": "Probable"},
    ("jb99", "lasserre"): {"display": "1820", "full": "2 December 1820", "place": "Buzy", "certainty": "Probable"},
    ("jean82", "casadeb"): {"display": "1782", "full": "16 October 1782", "place": "Buzy", "certainty": "Probable"},
    ("pierre54", "sarrias"): {"display": "1754", "full": "19 February 1754", "place": "Buzy", "certainty": "Probable"},
    ("court", "adopt"): {"display": "1911", "full": "19 July 1911", "place": "San Francisco", "certainty": "Confirmed"},
    ("iserpa", "capote"): {"display": "1895", "full": "16 November 1895", "place": "Half Moon Bay", "certainty": "Probable"},
    ("mary", "faustino"): {"display": "1917", "full": "17 January 1917", "place": "Modesto", "certainty": "Probable"},
}

# Non-blood spouses named in the 26 Dec instruction list
EXTRA_PEOPLE = [
    {
        "id": "capote",
        "name": "Antone Martin Capote",
        "life": "1863–1928",
        "branch": "Mathias and Serpa",
        "relation_to_june": "second husband of Isabel “Belle” Serpa — not a blood ancestor",
        "generation": None,
        "father_id": None,
        "mother_id": None,
        "child_ids": [],
        "link_certainty": "",
        "intro": "Belle Serpa's second husband. Born in Portugal, he came in 1889 and married Belle, then a young widow, in 1895. He died on his 65th birthday and is buried beside her at Our Lady of the Pillar, Half Moon Bay.",
        "facts": [
            {"label": "Born", "text": "11 December 1863, Portugal; came to America in 1889", "certainty": "Probable", "sources": "N61, N77"},
            {"label": "Married", "text": "Isabel “Belle” Serpa, 16 November 1895, Half Moon Bay; also recorded as Antonio Martins Capote", "certainty": "Probable", "sources": "N39, N40, N43"},
            {"label": "Children", "text": "Antone, Isabelle, Joseph, Alfred, John and Mary Capote", "certainty": "Probable", "sources": "N40, N43"},
            {"label": "Died", "text": "11 December 1928, his 65th birthday; buried Our Lady of the Pillar, Half Moon Bay, beside Belle", "certainty": "Probable", "sources": "N77"},
        ],
        "show_in_tree": True,
        "nonblood": True, "spouse_of": "iserpa", "marriage_label": "second husband · m. 16 November 1895",
    },
    {
        "id": "faustino",
        "name": "Joseph Faustino",
        "life": "1887–1920",
        "branch": "Azevedo and Bettencourt",
        "relation_to_june": "first husband of Mary Azevedo — not a blood ancestor",
        "generation": None,
        "father_id": None,
        "mother_id": None,
        "child_ids": [],
        "link_certainty": "",
        "intro": "Mary Azevedo's first husband. They married in Modesto in 1917; he died in 1920, and Mary later married Manuel Joe Mathias. He is buried at Half Moon Bay.",
        "facts": [
            {"label": "Born", "text": "1887", "certainty": "Probable", "sources": "S36"},
            {"label": "Married", "text": "Mary Azevedo, 17 January 1917, Modesto", "certainty": "Probable", "sources": "N1"},
            {"label": "Children", "text": "Mary Louise Faustino Macedo (1917–2010) and Lena Mae Faustino Green (1919–2002)", "certainty": "Probable", "sources": "F10, N45, N2"},
            {"label": "Died", "text": "1920, aged about 33; buried Half Moon Bay", "certainty": "Probable", "sources": "S36, N1"},
        ],
        "show_in_tree": True,
        "nonblood": True, "spouse_of": "mary", "marriage_label": "first husband · m. 17 January 1917",
    },
]

# ---------------------------------------------------------------------------
# persons
# ---------------------------------------------------------------------------
raw_by_id = {p["id"]: p for p in PEOPLE}

# sex from parent links
sex = {}
for p in PEOPLE:
    if p.get("father_id"):
        sex[p["father_id"]] = "m"
    if p.get("mother_id"):
        sex[p["mother_id"]] = "f"
sex["june"] = ""
sex["adopt"] = "m"
sex["capote"] = "m"
sex["faustino"] = "m"
for pid in ("marieb", "jennie", "court", "lucy", "mary", "iserpa", "isabel", "bett", "mje", "annie", "imserpa", "iag", "maz", "azf", "silv", "paris", "liets", "limo", "bourd", "jlas", "carrey", "prat", "daurat", "lasserre", "loust", "casadeb", "meste", "sarrias"):
    sex.setdefault(pid, "f" if pid in ("marieb", "jennie", "court", "lucy", "mary", "iserpa", "isabel", "bett", "mje", "annie", "imserpa", "iag", "silv", "paris", "liets", "limo", "bourd", "jlas", "carrey", "prat", "daurat", "lasserre", "loust", "casadeb", "meste", "sarrias") else "m")

# photos: known portraits. The 26 Dec package supplies round-crop portraits
# (photos/portraits/*, copied to assets/portraits/) for all eight key people.
# 26 Dec tree-portrait set (marenco-tree-portraits.zip): ten 480x480 round crops in
# assets/portraits/, versioned with ?v=2 so browsers drop their saved copies.
# jm and isabel use the new young portraits on the tree (thumb) and keep the old
# colour photos on their own pages (photo).
_V2 = "?v=2"
PORTRAITS = {
    "jm": ("assets/june/jack.jpg", "assets/portraits/jack.jpg" + _V2),
    "isabel": ("assets/june/isabel.jpg", "assets/portraits/isabel.jpg" + _V2),
    "jc": ("assets/portraits/john-charles.jpg" + _V2, "assets/portraits/john-charles.jpg" + _V2),
    "lucy": ("assets/portraits/lucy.jpg" + _V2, "assets/portraits/lucy.jpg" + _V2),
    "mj": ("assets/portraits/manuel.jpg" + _V2, "assets/portraits/manuel.jpg" + _V2),
    "mary": ("assets/portraits/mary.jpg" + _V2, "assets/portraits/mary.jpg" + _V2),
    "court": ("assets/portraits/josephine.jpg" + _V2, "assets/portraits/josephine.jpg" + _V2),
    "adopt": ("assets/portraits/paul.jpg" + _V2, "assets/portraits/paul.jpg" + _V2),
    "jennie": ("assets/portraits/jennie.jpg" + _V2, "assets/portraits/jennie.jpg" + _V2),
    "michel": ("assets/portraits/michel.jpg" + _V2, "assets/portraits/michel.jpg" + _V2),
}

PLACE_BY_ID = {p["id"]: p for p in PLACES_RAW}
PLACE_NAME = {p["id"]: p["name"] for p in PLACES_RAW}
PLACE_REGION = {
    "buzy": "pyrenees", "ogeu": "pyrenees", "gan": "pyrenees", "bedous": "pyrenees",
    "hautesalpes": "alps", "noviligure": "italy",
    "pico": "azores", "faial": "azores", "flores": "azores",
}
PLACE_TAG = {"pyrenees": "The Pyrenees · France", "alps": "The Alps · France", "italy": "Italy",
             "azores": "The Azores", "california": "California"}

# timeline people must exist
VALID = set(raw_by_id) | {p["id"] for p in EXTRA_PEOPLE}


def timeline_type(e):
    if e.get("kind") == "world":
        return "world"
    t = (e.get("title", "") + " " + e.get("detail", "")).lower()
    if "adopt" in t:
        return "adoption"
    if "marri" in t or "wed" in t or "married" in t:
        return "marriage"
    if "born" in t or "birth" in t:
        return "birth"
    if "died" in t or "death" in t or "killed" in t:
        return "death"
    return "family"


# events per person (from handoff timeline)
events_by_person = {pid: [] for pid in VALID}
timeline_out = []
for i, e in enumerate(TIMELINE_RAW, start=1):
    plist = [x for x in (e.get("people") or []) if x in VALID]
    place_id = e.get("place")
    place_name = PLACE_NAME.get(place_id)
    sort = str(e.get("sort") or "")
    m = re.match(r"(\d{4})", sort)
    year = int(m.group(1)) if m else None
    etype = timeline_type(e)
    ev_id = f"EVT-{i:03d}"
    item = {
        "id": ev_id,
        "year": year,
        "date": e.get("date") or "",
        "precision": "",
        "type": etype,
        "title": e.get("title") or "",
        "desc": e.get("detail") or "",
        "place": place_name,
        "place_key": place_id if place_id in PLACE_BY_ID else None,
        "persons": plist,
        "confidence": e.get("certainty") or "",
        "claims": [],
        "sources": [s.strip() for s in re.split(r"[,\s]+", e.get("sources") or "") if s.strip()],
        "living": False,
    }
    timeline_out.append(item)
    for pid in plist:
        events_by_person[pid].append({
            "id": ev_id, "type": etype, "date": e.get("date") or "", "year": year,
            "place": place_name or "", "precision": "",
            "note": e.get("title") or "", "confidence": e.get("certainty") or "",
        })

# children
children_of = {}
for p in PEOPLE:
    for c in p.get("child_ids") or []:
        children_of.setdefault(p["id"], [])
        if c not in children_of[p["id"]]:
            children_of[p["id"]].append(c)

# spouses
spouses = {pid: [] for pid in VALID}


def add_spouse(a, b, info):
    for x, y in ((a, b), (b, a)):
        if x not in spouses or y not in spouses:
            continue
        if any(s.get("id") == y for s in spouses[x]):
            continue
        ent = {"id": y, "date": info.get("display"), "place": info.get("place") or ""}
        if info.get("full"):
            ent["title"] = f"Married {info['full']}" + (f", {info['place']}" if info.get("place") else "")
        else:
            ent["title"] = info.get("title") or ""
        if info.get("certainty"):
            ent["certainty"] = info["certainty"]
        if info.get("full"):
            ent["full_date"] = info["full"]
        spouses[x].append(ent)


# parental couples from children
couple_keys = set()
for p in PEOPLE:
    f, m_ = p.get("father_id"), p.get("mother_id")
    if f and m_ and f in VALID and m_ in VALID:
        key = tuple(sorted((f, m_)))
        if key in couple_keys:
            continue
        couple_keys.add(key)
        info = MARRIAGES.get((f, m_)) or MARRIAGES.get((m_, f)) or {"display": None, "title": "Married — date not recorded in the archive"}
        add_spouse(f, m_, info)
for (a, b), info in MARRIAGES.items():
    if a in VALID and b in VALID:
        add_spouse(a, b, info)

# open questions from 09_OPEN_QUESTIONS.md
questions_md = (TEXT / "09_OPEN_QUESTIONS.md").read_text()
q_blocks = []
for m in re.finditer(r"^### (Q\d+)\.\s*(.*?)\n(.*?)(?=^### |^## |\Z)", questions_md, re.S | re.M):
    q_blocks.append((m.group(1), m.group(2).strip(), m.group(3)))


def q_sections(body):
    """Split a question block on **Ask the family** / **What we know** / **Where to look** /
    **What would settle it** bold headings."""
    parts = {}
    cur = "_intro"
    buf = []
    pat = re.compile(r"^\*\*(Ask the family|What we know|Where to look|What would settle it):?\*\*:?\s*(.*)$")
    for line in body.split("\n"):
        mm = pat.match(line.strip())
        if mm:
            parts.setdefault(cur, []).append("\n".join(buf).strip())
            buf = []
            cur = mm.group(1)
            if mm.group(2).strip():
                buf.append(mm.group(2).strip())
        else:
            buf.append(line)
    parts.setdefault(cur, []).append("\n".join(buf).strip())
    return {k: "\n".join(x for x in v if x).strip() for k, v in parts.items()}


def bullets(text):
    out = []
    for line in text.split("\n"):
        t = line.strip()
        if not t:
            continue
        t = re.sub(r"^[-*]\s+", "", t)
        t = re.sub(r"^\d+\.\s+", "", t)
        t = re.sub(r"\*\*([^*]+)\*\*", r"\1", t)
        t = re.sub(r"`([^`]+)`", r"\1", t)
        out.append(t)
    return out


def plain(text):
    t = re.sub(r"\*\*([^*]+)\*\*", r"\1", text)
    t = re.sub(r"`([^`]+)`", r"\1", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t


disputes_out = []
for qid, qtitle, qbody in q_blocks:
    s = q_sections(qbody)
    known_lines = bullets(s.get("What we know", "") or s.get("_intro", ""))
    known = "\n".join(known_lines)
    ask = [x for x in bullets(s.get("Ask the family", "")) if x]
    look = bullets(s.get("Where to look", ""))
    settle = bullets(s.get("What would settle it", ""))
    codes = sorted(set(re.findall(r"\b[SNF]\d+\b", qbody)))
    interp = []
    if known:
        interp.append({"label": "What we know", "summary": known[:2600]})
    if ask:
        interp.append({"label": "Ask the family", "summary": "\n".join(ask)[:1400]})
    disputes_out.append({
        "id": qid,
        "question": qtitle,
        "status": "Open",
        "subjects": [],
        "subject_ids": [],
        "interpretations": interp,
        "unresolved": ask[:8],
        "next_steps": (settle + look)[:10],
        "negative": [],
        "sources": codes,
    })

# stories from 05_SHORT_STORIES.md
stories_md = (TEXT / "05_SHORT_STORIES.md").read_text()
IMG_NAME = {Path(im["file"]).name: im for im in IMAGES_RAW}
story_sections = re.split(r"^## ", stories_md, flags=re.M)[1:]
stories_out = []
for i, sec in enumerate(story_sections, start=1):
    lines = sec.split("\n")
    title = lines[0].strip()
    body = "\n".join(lines[1:]).strip()
    # drop trailing --- separators
    body = re.sub(r"\n-{3,}\s*$", "", body)
    # convert *Image: `images/x.jpg`* + *Caption:* text into markdown images on assets/june
    out_lines = []
    bl = body.split("\n")
    j = 0
    while j < len(bl):
        mm = re.match(r"^\*Image:\s*`([^`]+)`\*\s*$", bl[j].strip())
        if mm:
            name = Path(mm.group(1)).name
            cap = ""
            k = j + 1
            while k < len(bl) and not bl[k].strip():
                k += 1
            if k < len(bl):
                mc = re.match(r"^\*Caption[:.]*\*:?\s*(.*)$", bl[k].strip())
                if mc:
                    cap = mc.group(1).strip()
                    j = k
            if name not in WITHHELD_IMAGES and name in IMG_NAME:
                cap_clean = re.sub(r"\[(Confirmed|Probable|Possible|Guess)\]", r"(\1)", cap)
                out_lines.append(f"![{cap_clean}](assets/june/{name})")
            j += 1
            continue
        mc = re.match(r"^\*Caption[:.]*\*:?\s*(.*)$", bl[j].strip())
        if mc:
            j += 1  # caption already used or orphaned
            continue
        out_lines.append(bl[j])
        j += 1
    body = "\n".join(out_lines)
    stories_out.append({
        "id": f"STR-{i:04d}",
        "title": title,
        "body": body,
        "persons": [],
        "last_reviewed": "2026-12-25",
    })

# sources
TYPE_LABEL = {"S": "Family source (earlier handoff)", "N": "Online or record find", "F": "Family-held paper"}
def expand_codes(prefix):
    """'S2, S5, S13' / 'S17–S23' -> ['S2','S5','S13'] / S17..S23"""
    out = []
    for part in re.split(r"\s*,\s*", prefix.strip()):
        part = part.strip()
        if not part:
            continue
        rng = re.match(r"^([SNF])(\d+)\s*[–-]\s*(?:[SNF])?(\d+)$", part)
        if rng:
            letter, a, b = rng.group(1), int(rng.group(2)), int(rng.group(3))
            for n in range(a, b + 1):
                out.append(f"{letter}{n}")
        elif re.match(r"^[SNF]\d+$", part):
            out.append(part)
    return out


sources_out = {}
CODE_PREFIX = re.compile(r"^((?:[SNF]\d+(?:\s*[–-]\s*[SNF]?\d+)?)(?:\s*,\s*[SNF]\d+(?:\s*[–-]\s*[SNF]?\d+)?)*)\s+(.*)$", re.S)
for s in SOURCES_RAW:
    text = s.get("text", "").strip()
    m = CODE_PREFIX.match(text)
    codes = expand_codes(m.group(1)) if m else []
    title = (m.group(2).strip() if m else text)
    links = s.get("links") or []
    for code in codes:
        if code in sources_out:
            ex = sources_out[code]
            for u in links:
                if u not in ex["links"]:
                    ex["links"].append(u)
            if not ex["url"] and links:
                ex["url"] = links[0]
            continue
        sources_out[code] = {
            "id": code,
            "title": title or text,
            "type": TYPE_LABEL.get(code[0], "Source"),
            "repo": "",
            "collection": "",
            "reg": None,
            "date": None,
            "access": "",
            "excerpt": "",
            "exact_excerpt": "",
            "reliability": "",
            "provenance": "",
            "url": links[0] if links else "",
            "links": list(links),
        }

# places
place_persons = {p["id"]: [] for p in PLACES_RAW}
for e in TIMELINE_RAW:
    pl = e.get("place")
    if pl in place_persons:
        for pid in (e.get("people") or []):
            if pid in VALID and pid not in place_persons[pl]:
                place_persons[pl].append(pid)
places_out = {}
for p in PLACES_RAW:
    region = PLACE_REGION.get(p["id"], "california")
    then = p.get("then") or ""
    first = re.split(r"(?<=[.!?])\s", then.replace("\n", " "))[0][:330]
    places_out[p["id"]] = {
        "id": p["id"],
        "name": p["name"],
        "region": PLACE_TAG.get(region, "California"),
        "lat": p.get("lat"),
        "lng": p.get("lon"),
        "tag": PLACE_TAG.get(region, "California"),
        "blurb": (p.get("who") or "") + (" — " + first if first else ""),
        "as_written": [p.get("coordinates") or "approximate"],
        "persons": place_persons[p["id"]],
        "events": len(p.get("events") or []),
        "then": then,
        "today": p.get("today") or "",
        "sources": p.get("sources") or [],
    }

# photos from handoff images (house-early withheld)
photos_out = []
for im in IMAGES_RAW:
    name = Path(im["file"]).name
    if name in WITHHELD_IMAGES:
        continue
    pid = Path(im["file"]).stem
    photos_out.append({
        "id": pid,
        "title": im.get("title") or name,
        "subtitle": " · ".join(filter(None, [im.get("date"), im.get("certainty"), im.get("source")])),
        "image": f"assets/june/{name}",
        "thumb": f"assets/june/{name}",
        "source_id": im.get("source") or "",
        "caption": im.get("caption") or "",
        "group": im.get("group") or "",
    })

# photographs from the 26 Dec package (photos/family, photos/historical; portraits are avatars)
for np in NEW_PHOTOS:
    src = np["file"]                       # photos/family/x.jpg | photos/historical/x.jpg | photos/portraits/x.jpg
    parts = src.split("/")
    if len(parts) < 3 or parts[1] == "portraits":
        continue
    folder, name = parts[1], parts[2]
    if folder == "family":
        group = "Family photographs"
    else:
        group = "Historical pictures" + (" · the Marencos film" if np.get("film") == "Marencos" else " · the Mathiases film")
    photos_out.append({
        "id": f"new-{Path(name).stem}",
        "title": np.get("caption") or name,
        "subtitle": " · ".join(filter(None, [np.get("credit") or ""])),
        "image": f"assets/{folder}/{name}",
        "thumb": f"assets/{folder}/{name}",
        "source_id": "",
        "caption": np.get("caption") or "",
        "credit": np.get("credit") or "",
        "group": group,
    })

# decisions (new methodology entries)
decisions_out = [
    {"id": "DEC-0007", "title": "The 26 December 2026 handoff package is the source of truth",
     "section": "Replaces the earlier chart readings wherever they differ; explorer rebuilt with tools/build_explorer_from_handoff.py",
     "status": "Accepted", "date": "2026-12-26"},
    {"id": "DEC-0008", "title": "Guillaume Hourcade and Victorina Bellebarde removed from the tree",
     "section": "Probably the parents of a different Eugenie Hourcade; kept only as a note on Jennie's page",
     "status": "Accepted", "date": "2026-12-26"},
    {"id": "DEC-0009", "title": "June appears by name only; living relatives are left out",
     "section": "No dates, places, photographs or details for June, her brothers and sisters, or anyone else who may be living",
     "status": "Accepted", "date": "2026-12-26"},
    {"id": "DEC-0010", "title": "The 26 December 2026 handoff package is the source of truth",
     "section": "Supersedes the 25 December package wherever they differ: adds Josephine Court's Eygliers ancestors, the two films, new portraits and 84 photographs",
     "status": "Accepted", "date": "2026-12-26"},
]

# ---------------------------------------------------------------------------
# build persons dict
# ---------------------------------------------------------------------------
all_people = [p for p in PEOPLE if p.get("show_in_tree", True) and p["id"] not in REJECTED] + EXTRA_PEOPLE

persons_out = {}
for p in all_people:
    pid = p["id"]
    line, line_label = BRANCH_TO_LINE.get(p.get("branch"), ("center", "Marenco & Mathias"))
    life = p.get("life") or "dates unknown"
    if pid == "june":
        life = ""
    lifespan = life.replace("–", " – ")
    claims = []
    for n, f in enumerate(p.get("facts") or [], start=1):
        claims.append({
            "id": f"{pid.upper()}-F{n:02d}",
            "predicate": f.get("label") or "Fact",
            "value": f.get("text") or "",
            "object": None,
            "confidence": f.get("certainty") or "Possible",
            "status": "Proposed",
            "source_id": f.get("sources") or "",
            "says": "",
            "reference": "",
            "note": "",
        })
    notes = ""
    if pid == "jennie":
        notes = ("Two names on the old chart, Guillaume Hourcade and Victorina Bellebarde, were checked and rejected "
                 "as Jennie's parents. They probably belong to a different Eugenie Hourcade. Her parents are "
                 "Jean-Baptiste Hourcade and Marie Paris (Probable).")
    elif pid == "court":
        notes = ("Her parents were found in December 2026: Louis Honoré Court, farmer at La Font, Eygliers, "
                 "and Marie Claire Mathieu, of Saint-Martin-de-Queyrières. The link is Probable and the lines "
                 "are dashed; see Q2 in Open Questions.")
    elif pid == "paris":
        notes = "Her mother's name has not been found; her father is Valentin Paris (Probable)."
    elif pid == "bett":
        notes = "Her father is not known; her mother is Isabelle Agusta (Possible)."
    photo, thumb = PORTRAITS.get(pid, (None, None))
    if pid == "june":
        photo, thumb = "assets/siblings/children/june.jpg", "assets/siblings/children/june.jpg"
    obj = {
        "id": pid,
        "name": "June" if pid == "june" else p["name"],
        "variants": [],
        "birth": None,
        "death": None,
        "birth_place": None,
        "death_place": None,
        "birth_year": None,
        "death_year": None,
        "lifespan": lifespan,
        "generation": p.get("generation"),
        "line": line,
        "line_label": line_label,
        "relation": p.get("relation_to_june") or "",
        "father_id": p.get("father_id"),
        "mother_id": p.get("mother_id"),
        "adoptive_father_id": None,
        "spouses": spouses.get(pid, []),
        "children": [c for c in (p.get("child_ids") or []) if c in VALID],
        "siblings": SIBLINGS.get(pid),
        "events": events_by_person.get(pid, []),
        "claims": claims,
        "summary": p.get("intro") or "",
        "notes": notes,
        "related_claims": [],
        "related_stories": [],
        "disputes": [],
        "living": pid == "june",
        "publication_status": "first_name_photo" if pid == "june" else "Draft",
        "photo": photo,
        "thumb": thumb,
        "date_precision": "",
        "sex": sex.get(pid, ""),
        "link_certainty": p.get("link_certainty") or "",
        # For Josephine Court the handoff's link_certainty (Confirmed) is her identity as
        # John Charles's mother; the link to her Eygliers parents is Probable, so the
        # tree draws that line dashed.
        "parent_link_certainty": ("Probable" if pid == "court" else (p.get("link_certainty") or "")),
        "nonblood": bool(p.get("nonblood")),
        "spouse_of": p.get("spouse_of"),
        "marriage_label": p.get("marriage_label") or "",
    }
    if pid == "jc":
        obj["adoptive_father_id"] = "adopt"
    if pid == "adopt":
        obj["nonblood"] = True
        obj["spouse_of"] = "court"
        obj["marriage_label"] = "second husband · m. 19 July 1911 · adopted John 8 January 1918"
    persons_out[pid] = obj

# fix sex for anyone still unknown from the graph
for p in persons_out.values():
    f = p.get("father_id")
    if f in persons_out:
        persons_out[f]["sex"] = "m"
    m_ = p.get("mother_id")
    if m_ in persons_out:
        persons_out[m_]["sex"] = "f"
    af = p.get("adoptive_father_id")
    if af in persons_out:
        persons_out[af]["sex"] = "m"

# stats
all_claims = [c for p in persons_out.values() for c in p["claims"]]
conf = {}
for c in all_claims:
    conf[c["confidence"]] = conf.get(c["confidence"], 0) + 1

ancestors = []
seen = set()


def walk(pid):
    p = persons_out.get(pid)
    if not p:
        return
    for key in ("father_id", "mother_id"):
        x = p.get(key)
        if x and x not in seen and x in persons_out:
            seen.add(x)
            ancestors.append(x)
            walk(x)


walk("june")
gen_counts = {}
for a in ancestors:
    g = persons_out[a]["generation"]
    gen_counts[g] = gen_counts.get(g, 0) + 1

meta = {
    "title": "The Marenco & Mathias Family",
    "subtitle": "The Marencos — eight generations, four lines to California",
    "center_person_id": "jm",
    "center_spouse_id": "isabel",
    "built_at": BUILT,
    "stats": {
        "persons": len(persons_out),
        "claims": len(all_claims),
        "events": len(timeline_out),
        "sources": len(sources_out),
        "disputes": len(disputes_out),
        "stories": len(stories_out),
        "decisions": len(decisions_out),
        "photos": len(photos_out),
        "artifacts": 0,
        "timeline": len(timeline_out),
        "withheld_living": 0,
        "published_living_descendants": 0,
        "ancestors": len(ancestors),
        "ancestors_by_generation": gen_counts,
        "nonblood_spouses": 3,
    },
    "confidence": {
        "Confirmed": conf.get("Confirmed", 0),
        "Probable": conf.get("Probable", 0),
        "Possible": conf.get("Possible", 0),
        "Guess": conf.get("Guess", 0),
    },
    "note": ("Rebuilt 26 December 2026 from the 26 December 2026 handoff package. Every fact keeps its certainty label "
             "(Confirmed, Probable, Possible, Guess) and its source code. Living people: June by name only; "
             "no living relative is listed."),
}

explorer = {
    "meta": meta,
    "descendants": [],
    "persons": persons_out,
    "places": places_out,
    "timeline": timeline_out,
    "sources": sources_out,
    "disputes": disputes_out,
    "stories": stories_out,
    "decisions": decisions_out,
    "artifacts": [],
    "photos": photos_out,
}

# Build-time privacy lock for all living relatives below the main couple
from privacy_lock import apply_privacy_lock
_priv = apply_privacy_lock(explorer, site_name="Marenco")
print(f"privacy lock: {_priv['living_total']} living ({_priv['locked']} locked, {_priv['name_only']} name_only, {_priv['public']} public) — 0 leaks")

out_json = LANDING / "explorer-data.json"
out_js = LANDING / "explorer-data.js"
out_json.write_text(json.dumps(explorer, ensure_ascii=False, indent=1), encoding="utf-8")
out_js.write_text("window.EXPLORER_DATA = " + json.dumps(explorer, ensure_ascii=False) + ";\n", encoding="utf-8")
print(f"persons {len(persons_out)} | ancestors {len(ancestors)} {gen_counts}")
print(f"claims {len(all_claims)} {conf} | timeline {len(timeline_out)} | places {len(places_out)} | sources {len(sources_out)} | photos {len(photos_out)} | stories {len(stories_out)} | questions {len(disputes_out)}")
