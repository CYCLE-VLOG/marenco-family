#!/usr/bin/env python3
"""Export the Marenco archive as a GEDCOM 5.5.1 file (../family.ged).

Reads ../../FamilyArchive/archive directly. Living people are withheld, as on
the site, except the central couple's descendants (DEC-0006, names only). Every fact carries its confidence in a NOTE so an importer never
mistakes a Possible chart reading for a proven record.

Run:  python3 tools/export_gedcom.py   (from the landing/ directory)
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
LANDING = HERE.parent
ARCHIVE = LANDING.parent / "FamilyArchive" / "archive"
MONTHS = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]


def load(sub):
    d = ARCHIVE / sub
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(d.glob("*.json"))] if d.is_dir() else []


persons = load("persons")
claims = load("claims")
sources = {s["id"]: s for s in load("sources")}
by_subject: dict[str, list[dict]] = {}
for c in claims:
    by_subject.setdefault(c["subject"], []).append(c)

PNAME = {p["id"]: p["primary_name"] for p in persons}
CENTER = ("PER-0029", "PER-0030")
_children: dict[str, list[str]] = {}
for c in claims:
    if c.get("predicate") in ("father", "mother") and c.get("object"):
        _children.setdefault(c["object"], []).append(c["subject"])
_desc: set[str] = set()
_pile = list(CENTER)
while _pile:
    for ch in _children.get(_pile.pop(), []):
        if ch not in _desc:
            _desc.add(ch)
            _pile.append(ch)
# DEC-0006: the central couple's descendants are published (names only); every
# other living person stays withheld.
living = {p["id"] for p in persons
          if p.get("living_status") == "living" and p["id"] not in _desc}
LIVING_NAMES = [PNAME[i] for i in living if PNAME.get(i)]
import re as _re
_REDACT = [(_re.compile(_re.escape(n), _re.I), "[name withheld]") for n in LIVING_NAMES] + \
          [(_re.compile(_re.escape(i)), "[withheld]") for i in living]


def redact(s):
    for rx, rep in _REDACT:
        s = rx.sub(rep, s)
    return s
persons = [p for p in persons if p["id"] not in living]
ids = [p["id"] for p in persons]
iid = {pid: f"@I{n+1}@" for n, pid in enumerate(ids)}
sid = {s: f"@S{n+1}@" for n, s in enumerate(sorted(sources))}


def ged_date(value: str) -> str:
    """ISO date → GEDCOM date. Anything that does not parse is passed as TEXT."""
    if not value:
        return ""
    v = value.strip()
    try:
        y, m, d = (int(x) for x in v.split("-"))
        return f"{d} {MONTHS[m-1]} {y}"
    except Exception:
        low = v.lower()
        if low.startswith("abt") or low.startswith("c.") or low.startswith("ca"):
            digits = "".join(ch for ch in v if ch.isdigit())
            if len(digits) == 4:
                return f"ABT {digits}"
        digits = "".join(ch for ch in v if ch.isdigit())
        if len(digits) == 4:
            return digits
        return ""


def note_lines(text: str, maxlen: int = 120):
    words, lines, cur = (text or "").split(), [], ""
    for w in words:
        if len(cur) + len(w) + 1 > maxlen:
            lines.append(cur)
            cur = w
        else:
            cur = (cur + " " + w).strip()
    if cur:
        lines.append(cur)
    return lines


out = []
A = out.append
A("0 HEAD")
A("1 SOUR MARENCO_FAMILY_ARCHIVE")
A("2 VERS 0.1.0")
A("2 NAME The Marenco & Mathias Family archive")
A("1 GEDC")
A("2 VERS 5.5.1")
A("2 FORM LINEAGE-LINKED")
A("1 CHAR UTF-8")
A("1 SUBM @U1@")
A(f"1 DATE {date.today().day} {MONTHS[date.today().month-1]} {date.today().year}")
A(f"1 FILE {LANDING.name} — draft export; nothing Confirmed")
A("0 @U1@ SUBM")
A("1 NAME Marenco Family Archive")

# families from parent claims
fam_key: dict[tuple, str] = {}


def family(father, mother, spouse=None):
    key = (father, mother)
    if key not in fam_key:
        fam_key[key] = f"@F{len(fam_key)+1}@"
    return fam_key[key]


for p in persons:
    f = next((c.get("object") for c in by_subject.get(p["id"], []) if c["predicate"] == "father"), None)
    m = next((c.get("object") for c in by_subject.get(p["id"], []) if c["predicate"] == "mother"), None)
    if (f or m) and (f in iid or m in iid):
        family(f if f in iid else None, m if m in iid else None)

for c in claims:
    if c["predicate"] == "married_to" and c.get("object") in iid and c["subject"] in iid:
        family(c["subject"], c["object"])

children_of: dict[str, list[str]] = {}
for p in persons:
    f = next((c.get("object") for c in by_subject.get(p["id"], []) if c["predicate"] == "father"), None)
    m = next((c.get("object") for c in by_subject.get(p["id"], []) if c["predicate"] == "mother"), None)
    key = (f if f in iid else None, m if m in iid else None)
    if key in fam_key:
        children_of.setdefault(key, []).append(p["id"])

# individuals
for p in persons:
    pid = p["id"]
    A(f"0 {iid[pid]} INDI")
    name = p.get("primary_name", "Unknown")
    parts = name.rsplit(" ", 1)
    A(f"1 NAME {name}")
    if len(parts) == 2:
        A(f"2 GIVN {parts[0]}")
        A(f"2 SURN {parts[1]}")
    for var in p.get("name_variants") or []:
        A(f"1 NAME {var}")
    A("1 SEX U")

    mine = by_subject.get(pid, [])
    for pred, tag in (("birth", "BIRT"), ("death", "DEAT")):
        cs = [c for c in mine if c["predicate"] == pred and c.get("value")]
        for c in cs:
            A(f"1 {tag}")
            d = ged_date(c["value"])
            if d:
                A(f"2 DATE {d}")
            else:
                A(f"2 DATE {c['value']}")
            place = next((x["value"] for x in mine if x["predicate"] == pred + "_place" and x["confidence"] == c["confidence"]), None)
            if place:
                A(f"2 PLAC {place}")
            ev = (c.get("source_evidence") or [{}])[0]
            A(f"2 NOTE {c['confidence']} · {c.get('assessment_status','')} · {ev.get('says','')}".rstrip(" ·"))
            if ev.get("source_id") in sid:
                A(f"2 SOUR {sid[ev['source_id']]}")
    # adoption as NOTE (GEDCOM has ADOP on events; keep it a note to stay 5.5.1-safe)
    for c in mine:
        if c["predicate"] in ("adoptive_father", "adoptive_son"):
            tgt = c.get("object")
            A(f"1 NOTE ADOPTION ({c['confidence']}): {c['predicate']} {(PNAME.get(tgt, tgt)) if tgt else c.get('value','')} — see the 8 Jan 1918 San Francisco adoption order (Vol. 114 p. 117)")
    # family links
    f = next((c.get("object") for c in mine if c["predicate"] == "father"), None)
    m = next((c.get("object") for c in mine if c["predicate"] == "mother"), None)
    key = (f if f in iid else None, m if m in iid else None)
    if key in fam_key:
        A(f"1 FAMC {fam_key[key]}")
    for k, fid in fam_key.items():
        if pid in k:
            A(f"1 FAMS {fid}")
    if p.get("summary"):
        for i, line in enumerate(note_lines(p["summary"])):
            A(("1 NOTE " if i == 0 else "2 CONT ") + line)
    if p.get("research_notes"):
        for i, line in enumerate(note_lines("Research note: " + p["research_notes"])):
            A(("1 NOTE " if i == 0 else "2 CONT ") + line)
    A(f"1 NOTE Archive record {pid} — publication_status {p.get('publication_status','Draft')}")
    for s in sorted({sid[s] for s in [ev.get("source_id") for c in mine for ev in (c.get("source_evidence") or [])] if s in sid}):
        A(f"1 SOUR {s}")

# families
for (f, m), fid in fam_key.items():
    A(f"0 {fid} FAM")
    if f:
        A(f"1 HUSB {iid[f]}")
    if m:
        A(f"1 WIFE {iid[m]}")
    for ch in children_of.get((f, m), []):
        A(f"1 CHIL {iid[ch]}")
    for c in claims:
        if c["predicate"] == "married_to" and ((c["subject"] == f and c.get("object") == m) or (c["subject"] == m and c.get("object") == f)):
            A("1 MARR")
            dv = c.get("value")
            if dv:
                A(f"2 DATE {dv}")
            ev = (c.get("source_evidence") or [{}])[0]
            A(f"2 NOTE {c['confidence']} · {ev.get('says','')}".rstrip(" ·"))
        if c["subject"] == f and c["predicate"] == "married_to" and c.get("object") in iid and c.get("object") != m:
            pass

# sources
for s_key, s in sources.items():
    A(f"0 {sid[s_key]} SOUR")
    A(f"1 TITL {s.get('title','')}")
    if s.get("repository"):
        A(f"1 REPO {s['repository']}")
    if s.get("abstract"):
        for i, line in enumerate(note_lines(s["abstract"])):
            A(("1 NOTE " if i == 0 else "2 CONT ") + line)
    if s.get("reliability_notes"):
        for i, line in enumerate(note_lines("Reliability: " + s["reliability_notes"])):
            A(("1 NOTE " if i == 0 else "2 CONT ") + line)

A("0 TRLR")

(LANDING / "family.ged").write_text("\n".join(redact(line) for line in out) + "\n", encoding="utf-8")
print(f"family.ged written: {len(out)} lines, {len(persons)} individuals, {len(fam_key)} families, {len(sources)} sources, {len(living)} living withheld")
