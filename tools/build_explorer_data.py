#!/usr/bin/env python3
"""Build explorer-data.json / explorer-data.js for the Marenco landing site.

Reads the canonical archive at ../../FamilyArchive/archive/ and writes:
  ../explorer-data.json   (for tools / inspection)
  ../explorer-data.js     (window.EXPLORER_DATA = {...}; loaded by index.html)

Run:  python3 tools/build_explorer_data.py   (from the landing/ directory)

Nothing is invented here: every value comes from the archive. Where the archive
is silent the output carries null / an empty list and the site shows an empty state.
"""
from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
LANDING = HERE.parent
ARCHIVE = LANDING.parent / "FamilyArchive" / "archive"

CENTER = ("PER-0029", "PER-0030")          # John Michael Marenco & Isabel Mary Mathias
BUILT = date.today().isoformat()

# --------------------------------------------------------------------------
# Load archive
# --------------------------------------------------------------------------
def load_dir(sub: str) -> list[dict]:
    d = ARCHIVE / sub
    if not d.is_dir():
        return []
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(d.glob("*.json"))]


def parse_frontmatter(text: str):
    if not text.startswith("---"):
        return {}, text
    _, fm, body = text.split("---", 2)
    data = {}
    key = None
    for line in fm.splitlines():
        if re.match(r"^\S", line) and ":" in line:
            key, _, val = line.partition(":")
            key, val = key.strip(), val.strip()
            data[key] = [] if val == "" else val.strip('"')
        elif line.strip().startswith("- ") and key:
            if isinstance(data.get(key), list):
                data[key].append(line.strip()[2:].strip().strip('"'))
            else:
                data[key] = [data[key], line.strip()[2:].strip().strip('"')]
    return data, body.lstrip("\n")


persons = {p["id"]: p for p in load_dir("persons")}
claims = load_dir("claims")
events = load_dir("events")
sources = {s["id"]: s for s in load_dir("sources")}
disputes_raw = load_dir("disputes")

stories, decisions = [], []
for p in sorted((ARCHIVE / "stories").glob("*.md")) if (ARCHIVE / "stories").is_dir() else []:
    fm, body = parse_frontmatter(p.read_text(encoding="utf-8"))
    stories.append({**fm, "body": body})
for p in sorted((ARCHIVE / "decisions").glob("*.md")) if (ARCHIVE / "decisions").is_dir() else []:
    fm, body = parse_frontmatter(p.read_text(encoding="utf-8"))
    decisions.append({**fm, "body": body})

# --------------------------------------------------------------------------
# Index claims / helpers
# --------------------------------------------------------------------------
claims_by_subject: dict[str, list[dict]] = {}
for c in claims:
    claims_by_subject.setdefault(c["subject"], []).append(c)


def first_claim(pid: str, pred: str):
    for c in claims_by_subject.get(pid, []):
        if c["predicate"] == pred and c.get("value"):
            return c
    return None


def all_claims(pid: str, pred: str):
    return [c for c in claims_by_subject.get(pid, []) if c["predicate"] == pred]


_FEMALE = {"isabel","isabela","isabelle","geneviève","genevieve","anne","debra","caron","gloria","june","mary","lucy","anna","annie",
           "eugenie","jennie","josephine","maria","julia","emilia","victorina","marie","agnes","helen"}
_MALE = {"john","manuel","michael","andré","andre","romain","joseph","damien","guillaume","paul","pierre","jean","james","william"}


def sex_of(name):
    """Display-only avatar hint. The archive records no sex field; first-name
    convention only, 'u' (unknown) whenever the name does not settle it."""
    first = (name or "").strip().split()[0].lower() if (name or "").strip() else ""
    first = first.strip(",.")
    if first in _FEMALE:
        return "f"
    if first in _MALE:
        return "m"
    return "u"


def year_of(v):
    if not v:
        return None
    m = re.search(r"(\d{4})", str(v))
    return int(m.group(1)) if m else None


# parent / child graph
father = {}
mother = {}
children: dict[str, list[str]] = {}
spouse_links: dict[str, list[dict]] = {pid: [] for pid in persons}

for c in claims:
    if c["predicate"] == "father" and c.get("object") in persons:
        father[c["subject"]] = c["object"]
        children.setdefault(c["object"], []).append(c["subject"])
    elif c["predicate"] == "mother" and c.get("object") in persons:
        mother[c["subject"]] = c["object"]
        children.setdefault(c["object"], []).append(c["subject"])
    elif c["predicate"] == "married_to":
        subj, obj = c["subject"], c.get("object")
        if obj in persons:
            spouse_links[subj].append({"id": obj, "date": c.get("value"), "place": None, "claim": c["id"]})
            spouse_links.setdefault(obj, []).append({"id": subj, "date": c.get("value"), "place": None, "claim": c["id"]})
        else:
            raw = c.get("value") or ""
            nm, dt, pl = raw, None, None
            mm = re.match(r"^(.*?)\s*\((.*)\)\s*$", raw)
            if mm:
                nm = mm.group(1).strip()
                inner = mm.group(2).strip()
                mi = re.match(r"^(\d{4}-\d{2}-\d{2})\s*(.*)$", inner)
                if mi:
                    dt, pl = mi.group(1), (mi.group(2) or None)
                else:
                    dt = inner
            spouse_links[subj].append({"id": None, "name": nm, "date": dt, "place": pl, "claim": c["id"]})

# generation relative to the centre couple
gen: dict[str, int] = {CENTER[0]: 0, CENTER[1]: 0}
changed = True
while changed:
    changed = False
    for pid in list(persons):
        if pid in gen:
            continue
        f, m = father.get(pid), mother.get(pid)
        if f in gen:
            gen[pid] = gen[f] - 1          # child of a known person → one generation down
            changed = True
        elif m in gen:
            gen[pid] = gen[m] - 1
            changed = True
    for pid, sps in spouse_links.items():
        if pid in gen:
            for sp in sps:
                if sp.get("id") in persons and sp["id"] not in gen:
                    gen[sp["id"]] = gen[pid]
                    changed = True
    for pid in list(persons):
        if pid not in gen and pid in children:
            for ch in children[pid]:
                if ch in gen:
                    gen[pid] = gen[ch] + 1
                    changed = True
                    break

LINE_ROOTS = {
    "PER-0001": ("marenco", "Marenco / Bernis"),
    "PER-0002": ("cazenave", "Casaucau / Hourcade"),
    "PER-0003": ("mathias", "Mathias / Serpa"),
    "PER-0004": ("azevedo", "Azevedo / Bettencourt"),
}
LINE_LABELS = {
    "marenco": "Marenco / Bernis", "cazenave": "Casaucau / Hourcade",
    "mathias": "Mathias / Serpa", "azevedo": "Azevedo / Bettencourt",
    "center": "Marenco & Mathias",
}

line_of: dict[str, str] = {
    "PER-0001": "marenco", "PER-0002": "cazenave",
    "PER-0003": "mathias", "PER-0004": "azevedo",
}
changed = True
while changed:
    changed = False
    for pid in persons:
        if pid in line_of or gen.get(pid, 0) <= 0:
            continue
        ln = line_of.get(father.get(pid)) or line_of.get(mother.get(pid))
        if ln:
            line_of[pid] = ln
            changed = True
            continue
        for ch in children.get(pid, []):
            if gen.get(ch, 0) >= 1 and ch in line_of:
                line_of[pid] = line_of[ch]
                changed = True
                break
    if not changed:
        for pid in persons:
            if pid in line_of or gen.get(pid, 0) <= 0:
                continue
            for sp in spouse_links.get(pid, []):
                if sp.get("id") in line_of:
                    line_of[pid] = line_of[sp["id"]]
                    changed = True
                    break
for pid in persons:
    line_of.setdefault(pid, "center")

# --------------------------------------------------------------------------
# Places
# --------------------------------------------------------------------------
PLACE_CATALOG = [
    # (regex, key, name, region, lat, lng, tag, blurb)
    (r"san francisco", "san-francisco", "San Francisco, California", "California, USA", 37.7749, -122.4194, "city",
     "Birthplace given for John Charles Marenco (as John Bernis, 21 Jun 1907) and the 8 Jan 1918 adoption order."),
    (r"mayfield", "mayfield", "Mayfield, California", "now Palo Alto, Santa Clara Co., California", 37.4419, -122.1430, "village",
     "Where Michel Casaucau emigrated in 1891 aged 14 to learn baking under his uncle Romain Casaucau; typed-record birthplace of Lucy Marie Casaucau (1905). Absorbed into Palo Alto."),
    (r"mountain view", "mountain-view", "Mountain View, California", "Santa Clara Co., California", 37.3861, -122.0839, "city",
     "Home of Michel Casaucau's Parisian Bakery (1922), birthplace (1927) and death place (2004) of John Michael Marenco, and residence of the Marenco, Casaucau and Mathias families."),
    (r"hughson", "hughson", "Hughson, California", "Stanislaus Co., California", 37.5969, -120.8669, "town",
     "Birthplace given for Isabel Mary Mathias, 13 Aug 1928."),
    (r"santa clara", "santa-clara", "Santa Clara, California", "Santa Clara Co., California", 37.3541, -121.9552, "city",
     "Santa Clara County vital registrations and Santa Clara Mission Cemetery burials (Manuel J., Mary, and Manuel Jacinto Mathias; Romain Michel Casaucau; John Charles Marenco)."),
    (r"buzy", "buzy", "Buzy, Aquitaine", "Pyrénées-Atlantiques, France", 43.1515, -0.4550, "village",
     "Béarn village at the mouth of the Ossau Valley, Pyrénées-Atlantiques — ancestral home of the Casaucau, Bignes, Davancaze, Hourcade and Bernis families back to 1837."),
    (r"basses", "basses", "Basses, Aquitaine", "Basses-Pyrénées (now Pyrénées-Atlantiques), France", 43.3000, -0.3700, "region",
     "Printed on the chart as the birthplace of Maria (Annie) Vignes — almost certainly Basses-Pyrénées, the department renamed Pyrénées-Atlantiques in 1969."),
    (r"pico", "pico", "Pico, Azores", "Azores, Portugal", 38.4500, -28.3200, "island",
     "Island named as the birthplace of Joseph K Serpa and Isabel Serpa (1850). The chart prints 'picho'."),
    (r"azores", "azores", "Azores, Portugal", "Azores, Portugal", 38.5000, -28.0000, "region",
     "Birthplace of the Mathias, Serpa, Azevedo and Bettencourt lines."),
    (r"^portugal$", "portugal", "Portugal", "Portugal", 39.3999, -8.2245, "country",
     "Death place given for Maria Julia Emilia ('Aft. 24 Jul 1908')."),
    (r"^france$", "france", "France", "France", 46.2276, 2.2137, "country",
     "Country-level birthplace for the Aquitaine lines where only 'France' is stated."),
    (r"aquitaine", "aquitaine", "Aquitaine", "Aquitaine, France", 44.8000, -0.6000, "region",
     "Region of south-west France from which the Bernis, Casaucau and Hourcade lines came."),
    (r"half moon bay", "half-moon-bay", "Half Moon Bay, California", "San Mateo Co., California", 37.4636, -122.4286, "town",
     "Confirmed birthplace of Manuel Joe Mathias (21 Apr 1892) and historic Azorean coastal community."),
    (r"turlock", "turlock", "Turlock, California", "Stanislaus Co., California", 37.4947, -120.8466, "city",
     "Turlock Memorial Park (Lot 37 Block 11): shared burial lot of Manuel Enos Azevedo (1876–1939) and Maria Bettencourt Azevedo (1868–1920)."),
    (r"modesto", "modesto", "Modesto, California", "Stanislaus Co., California", 37.6391, -120.9969, "city",
     "Site of Mary Enos Azevedo's first marriage to Joseph Faustino on 17 Jan 1917."),
    (r"ceres", "ceres", "Ceres, California", "Stanislaus Co., California", 37.5949, -120.9577, "town",
     "1930 census home of Manuel J. and Mary Mathias (and candidate 1920 residence of Manuel Enos Azevedo)."),
    (r"palo alto|alta mesa", "palo-alto", "Palo Alto, California", "Santa Clara Co., California", 37.4419, -122.1430, "city",
     "Alta Mesa Memorial Park — burial place of John Michael Marenco (2004) and Isabel Mary Marenco (2009)."),
    (r"oakland", "oakland", "Oakland, California", "Alameda Co., California", 37.8044, -122.2712, "city",
     "Where Michel Casaucau married Jennie Hourcade (1922 biography) and Saint Marys Cemetery burial of John Bernis (d. 19 Dec 1906)."),
    (r"colma", "colma", "Colma, California", "San Mateo Co., California", 37.6769, -122.4597, "town",
     "Holy Cross Catholic Cemetery (plot J 19 8 g4): Find a Grave listings for Marie Bernis (1916) and John B Bernis (1919)."),
    (r"^(california)(, usa)?$|^california, u\.s\.a\.$", "california", "California, USA", "United States", 36.7783, -119.4177, "state",
     "State-level place as given on the chart where no town is recorded."),
    (r"^(usa|united states)$", "usa", "United States", "United States", 39.8283, -98.5795, "country",
     "Place given as 'USA' (death place of Joseph K Serpa, no date)."),
]

place_keys: dict[str, str] = {}
places: dict[str, dict] = {}


def place_key(raw: str | None) -> str | None:
    if not raw:
        return None
    r = raw.strip()
    if r in place_keys:
        return place_keys[r]
    key = None
    for rx, k, name, region, lat, lng, tag, blurb in PLACE_CATALOG:
        if re.search(rx, r, re.I):
            key = k
            if k not in places:
                places[k] = {"id": k, "name": name, "region": region, "lat": lat, "lng": lng,
                             "tag": tag, "blurb": blurb, "as_written": [], "persons": [],
                             "events": 0}
            if r not in places[k]["as_written"]:
                places[k]["as_written"].append(r)
            break
    place_keys[r] = key
    return key


# --------------------------------------------------------------------------
# Person records
# --------------------------------------------------------------------------
PHOTOS = {
    "PER-0004": ("assets/photos/PER-0004.jpg", "assets/photos/PER-0004-thumb.jpg"),
    "PER-0003": ("assets/photos/PER-0003.jpg", "assets/photos/PER-0003-thumb.jpg"),
    "PER-0001": ("assets/photos/PER-0001-PER-0002.jpg", "assets/photos/PER-0001-av.jpg"),
    "PER-0002": ("assets/photos/PER-0001-PER-0002.jpg", "assets/photos/PER-0002-av.jpg"),
}

REL_LABEL = {
    "center": "the central couple",
    1: "parent",
    2: "grandparent",
    3: "great-grandparent",
}


def short_name(name: str) -> str:
    return name


def lifespan(b, d):
    yb, yd = year_of(b), year_of(d)
    if yb and yd:
        return f"{yb} – {yd}"
    if yb:
        return f"b. {yb}"
    if yd:
        return f"d. {yd}"
    return "dates unknown"


def precision_note(pid: str, pred: str) -> str:
    cs = all_claims(pid, pred)
    if len(cs) > 1:
        return "disputed"
    return cs[0]["confidence"].lower() if cs else ""


out_persons: dict[str, dict] = {}
for pid, p in persons.items():
    my_events = []
    for e in events:
        if pid in e.get("participant_ids", []):
            my_events.append(e)
    # birth/death dates from the primary claim
    b = (first_claim(pid, "birth") or {})
    d = (first_claim(pid, "death") or {})
    bp = first_claim(pid, "birth_place")
    dp = first_claim(pid, "death_place")
    pclaims = []
    for c in claims_by_subject.get(pid, []):
        ev = (c.get("source_evidence") or [{}])[0]
        pclaims.append({
            "id": c["id"],
            "predicate": c["predicate"],
            "value": c.get("value") or (persons.get(c.get("object")) or {}).get("primary_name") or c.get("object") or "",
            "object": c.get("object"),
            "confidence": c.get("confidence"),
            "status": c.get("assessment_status"),
            "source_id": ev.get("source_id"),
            "says": ev.get("says"),
            "reference": ev.get("reference"),
            "note": c.get("research_note") or "",
        })

    genv = gen.get(pid, 0)
    if genv == 0:
        rel = "the central couple"
    elif genv == -1:
        rel = "child of the central couple (living)"
    elif genv == -2:
        rel = "grandchild (living)"
    elif genv == 1:
        rel = "parent of the central couple"
    elif genv == 2:
        rel = "grandparent"
    elif genv == 3:
        rel = "great-grandparent"
    else:
        rel = f"generation {genv}"

    photo, thumb = PHOTOS.get(pid, (None, None))
    out_persons[pid] = {
        "id": pid,
        "name": p["primary_name"],
        "variants": p.get("name_variants") or [],
        "birth": b.get("value"),
        "death": d.get("value"),
        "birth_place": bp.get("value") if bp else None,
        "death_place": dp.get("value") if dp else None,
        "birth_year": year_of(b.get("value")),
        "death_year": year_of(d.get("value")),
        "lifespan": lifespan(b.get("value"), d.get("value")),
        "generation": genv,
        "line": line_of.get(pid, "marenco"),
        "line_label": LINE_LABELS.get(line_of.get(pid, "marenco"), "Marenco / Bernis"),
        "relation": rel,
        "father_id": father.get(pid),
        "mother_id": mother.get(pid),
        "adoptive_father_id": next((c["object"] for c in claims_by_subject.get(pid, []) if c["predicate"] == "adoptive_father"), None),
        "spouses": [s for s in spouse_links.get(pid, [])],
        "children": children.get(pid, []),
        "events": [{
            "id": e["id"], "type": e["event_type"], "date": e.get("date"),
            "year": year_of(e.get("date")), "place": e.get("location"),
            "precision": e.get("date_precision"), "note": e.get("research_notes") or "",
            "confidence": None,
        } for e in my_events],
        "claims": pclaims,
        "summary": p.get("summary") or "",
        "notes": p.get("research_notes") or "",
        "related_claims": p.get("related_claims") or [],
        "related_stories": p.get("related_stories") or [],
        "disputes": [dsp["id"] for dsp in disputes_raw if pid in (dsp.get("subject_ids") or [])],
        "living": p.get("living_status") == "living",
        "publication_status": p.get("publication_status"),
        "photo": photo,
        "thumb": thumb,
        "date_precision": p.get("date_precision"),
        "sex": sex_of(p["primary_name"]),
    }

# sort: centre couple first, then by generation, then birth year
def sort_key(pid):
    pp = out_persons[pid]
    return (0 if pp["generation"] == 0 else 1, pp["generation"], pp["birth_year"] or 9999, pp["name"])

# The central couple's descendants are published (family request, DEC-0006):
# everyone else who is living stays withheld.
_desc: set[str] = set()
_pile = list(CENTER)
while _pile:
    _cur = _pile.pop()
    for _ch in children.get(_cur, []):
        if _ch not in _desc:
            _desc.add(_ch)
            _pile.append(_ch)
_center_set = set(CENTER)
published_descendants = sorted(pid for pid in _desc if pid not in _center_set and pid in out_persons)
withheld = [pid for pid, pp in out_persons.items() if pp["living"] and pid not in _desc]
for pid in withheld:
    out_persons.pop(pid, None)
withheld_names = sorted(persons[pid]["primary_name"] for pid in withheld)
withheld_set = set(withheld)
ordered = sorted(out_persons, key=sort_key)
out_persons = {pid: out_persons[pid] for pid in ordered}

# --------------------------------------------------------------------------
# Places: fill person lists + counts
# --------------------------------------------------------------------------
for pid, pp in out_persons.items():
    for raw in (pp.get("birth_place"), pp.get("death_place")):
        k = place_key(raw)
        if k and k in places and pid not in places[k]["persons"]:
            places[k]["persons"].append(pid)
for e in events:
    k = place_key(e.get("location"))
    if k and k in places:
        places[k]["events"] += 1
        for pid in e.get("participant_ids", []):
            if pid in out_persons and pid not in places[k]["persons"]:
                places[k]["persons"].append(pid)

# --------------------------------------------------------------------------
# Timeline
# --------------------------------------------------------------------------
timeline = []
for e in events:
    parts = [out_persons[p]["name"] for p in e.get("participant_ids", []) if p in out_persons]
    who = " & ".join(parts) if parts else ""
    et = e["event_type"]
    title = {
        "birth": f"{who} born" if who else "Birth",
        "death": f"{who} died" if who else "Death",
        "marriage": f"{who} married",
        "adoption": f"{who} — adoption recorded",
    }.get(et, f"{who} — {et}")
    prim = (e.get("related_claims") or [None])[0]
    conf = None
    for c in claims:
        if c["id"] == prim:
            conf = c["confidence"]
            break
    timeline.append({
        "id": e["id"], "year": year_of(e.get("date")), "date": e.get("date"),
        "precision": e.get("date_precision"),
        "type": et, "title": title, "desc": e.get("research_notes") or "",
        "place": e.get("location"), "place_key": place_key(e.get("location")),
        "persons": e.get("participant_ids", []), "confidence": conf,
        "claims": e.get("related_claims", []), "sources": e.get("source_ids", []),
        "living": any(out_persons.get(p, {}).get("living") for p in e.get("participant_ids", [])),
    })
timeline.sort(key=lambda t: (t["year"] or 9999, t["id"]))
# drop events that concern withheld (living) people
timeline = [t for t in timeline if all(P in out_persons for P in t["persons"])]

# --------------------------------------------------------------------------
# Sources, disputes, stories, decisions
# --------------------------------------------------------------------------
out_sources = {}
for sid, s in sources.items():
    out_sources[sid] = {
        "id": sid, "title": s.get("title"), "type": s.get("source_type"),
        "repo": s.get("repository"), "collection": s.get("collection"),
        "reg": s.get("registration_id"), "date": s.get("record_date"),
        "access": s.get("access_date"), "excerpt": s.get("abstract"),
        "transcription": s.get("transcription"), "exact_excerpt": s.get("exact_excerpt"),
        "reliability": s.get("reliability_notes"), "provenance": s.get("provenance"),
        "url": s.get("original_url"),
    }

out_disputes = []
for d in disputes_raw:
    out_disputes.append({
        "id": d["id"], "question": d.get("question"), "status": d.get("status"),
        "subjects": [out_persons[p]["name"] for p in d.get("subject_ids", []) if p in out_persons],
        "subject_ids": d.get("subject_ids", []),
        "interpretations": d.get("competing_interpretations", []),
        "unresolved": d.get("unresolved_questions", []),
        "negative": d.get("negative_findings", []),
        "next_steps": d.get("next_steps", []),
        "sources": d.get("source_ids", []),
    })

out_stories = [{
    "id": s.get("id"), "title": s.get("title"), "slug": s.get("slug"),
    "summary": s.get("summary"), "body": s.get("body"),
    "persons": s.get("person_ids") or [], "sources": s.get("source_ids") or [],
    "disputes": s.get("dispute_ids") or [],
} for s in stories]

out_decisions = [{
    "id": d.get("id"), "title": d.get("title"), "section": d.get("section"),
    "status": d.get("status"), "decision": d.get("decision"), "detail": d.get("detail"),
    "records": d.get("records") or [], "date": d.get("date_decided"),
} for d in decisions]

artifacts = [
    {"id": "chart-marenco-2026", "title": "The 2026 family chart", "kind": "chart",
     "subtitle": "SRC-0001 · Ancestry-style ancestor chart, photographed 23 Dec 2026 · unsourced",
     "image": "assets/artifacts/chart-marenco-2026.jpg", "thumb": "assets/artifacts/chart-marenco-2026-thumb.jpg",
     "source_id": "SRC-0001",
     "summary": sources.get("SRC-0001", {}).get("abstract") or "",
     "transcription": sources.get("SRC-0001", {}).get("transcription") or ""},
    {"id": "typed-record-2026", "title": "The typed family record", "kind": "document",
     "subtitle": "SRC-0002 · 'Mother's side of family / Father's side of family' · undated typed page",
     "image": "assets/artifacts/typed-record-2026.jpg", "thumb": "assets/artifacts/typed-record-2026-thumb.jpg",
     "source_id": "SRC-0002",
     "summary": sources.get("SRC-0002", {}).get("abstract") or "",
     "transcription": sources.get("SRC-0002", {}).get("transcription") or ""},
]
out_photos = [
    {"id": "PER-0004", "title": "Mary Azevedo (Faustino) Mathias", "subtitle": "batch-1 flatbed scan, 23 Dec 2026 (SRC-0004)",
     "image": "assets/photos/PER-0004.jpg", "thumb": "assets/photos/PER-0004-thumb.jpg", "source_id": "SRC-0004"},
    {"id": "PER-0003", "title": "Manuel Mathias Jr. (Manuel Joe Mathias)", "subtitle": "batch-1 flatbed scan, 23 Dec 2026 (SRC-0005)",
     "image": "assets/photos/PER-0003.jpg", "thumb": "assets/photos/PER-0003-thumb.jpg", "source_id": "SRC-0005"},
    {"id": "PER-0001+PER-0002", "title": "John Charles Marenco and Lucy", "subtitle": "batch-1 flatbed scan, 23 Dec 2026 (SRC-0006)",
     "image": "assets/photos/PER-0001-PER-0002.jpg", "thumb": "assets/photos/PER-0001-PER-0002-thumb.jpg", "source_id": "SRC-0006"},
]

# --------------------------------------------------------------------------
# Meta
# --------------------------------------------------------------------------
conf_count: dict[str, int] = {}
for c in claims:
    conf_count[c["confidence"]] = conf_count.get(c["confidence"], 0) + 1

meta = {
    "title": "The Marenco & Mathias Family",
    "subtitle": "John Michael Marenco & Isabel Mary Mathias — four lines to California",
    "center_person_id": CENTER[0],
    "center_spouse_id": CENTER[1],
    "built_at": BUILT,
    "stats": {
        "persons": len(out_persons), "claims": len(claims), "events": len(events),
        "sources": len(out_sources), "disputes": len(out_disputes),
        "stories": len(out_stories), "decisions": len(out_decisions),
        "photos": len(out_photos), "artifacts": len(artifacts),
        "timeline": len(timeline),
        "withheld_living": len(withheld),
        "published_living_descendants": len(published_descendants),
    },
    "confidence": conf_count,
    "note": "Each claim carries its own confidence label (Confirmed, Probable, Possible, or Guess) backed by cited California vital indexes, federal censuses, French civil registers (Buzy), county history, cemetery records, and family papers.",
}

def _desc_node(pid):
    kids = [k for k in children.get(pid, []) if k in out_persons]
    return {
        "id": pid,
        "name": out_persons[pid]["name"],
        "variants": out_persons[pid].get("variants") or [],
        "spouses": out_persons[pid].get("spouses") or [],
        "living": out_persons[pid].get("living"),
        "lifespan": out_persons[pid].get("lifespan"),
        "birth_year": out_persons[pid].get("birth_year"),
        "death_year": out_persons[pid].get("death_year"),
        "photo": out_persons[pid].get("photo"),
        "summary": out_persons[pid].get("summary") or "",
        "children": [_desc_node(k) for k in kids],
    }


def _desc_sort(pid):
    return (out_persons[pid].get("birth_year") or 9999, out_persons[pid]["name"])


descendants = [_desc_node(pid) for pid in sorted(published_descendants, key=_desc_sort)]

data = {
    "meta": meta,
    "descendants": descendants,
    "persons": out_persons,
    "places": places,
    "timeline": timeline,
    "sources": out_sources,
    "disputes": out_disputes,
    "stories": out_stories,
    "decisions": out_decisions,
    "artifacts": artifacts,
    "photos": out_photos,
}

# --------------------------------------------------------------------------
# Redaction: no living person is named anywhere in the published payload
# --------------------------------------------------------------------------
REDACT = [(re.compile(re.escape(n), re.I), "[name withheld]") for n in withheld_names if n]
REDACT += [(re.compile(re.escape(pid)), "[withheld]") for pid in withheld]


def scrub(obj):
    if isinstance(obj, str):
        for rx, rep in REDACT:
            obj = rx.sub(rep, obj)
        return obj
    if isinstance(obj, list):
        out = []
        for x in obj:
            if isinstance(x, str) and x in withheld_set:
                continue
            out.append(scrub(x))
        return out
    if isinstance(obj, dict):
        return {k: scrub(v) for k, v in obj.items()}
    return obj


data = scrub(data)

(LANDING / "explorer-data.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
(LANDING / "explorer-data.js").write_text(
    "window.EXPLORER_DATA = " + json.dumps(data, ensure_ascii=False) + ";\n", encoding="utf-8")

print(f"persons={len(out_persons)} claims={len(claims)} events={len(events)} timeline={len(timeline)} "
      f"places={len(places)} sources={len(out_sources)} disputes={len(out_disputes)} stories={len(out_stories)} "
      f"decisions={len(out_decisions)}")
missing_gen = [p for p in out_persons if p not in gen]
print("no-generation:", missing_gen)
