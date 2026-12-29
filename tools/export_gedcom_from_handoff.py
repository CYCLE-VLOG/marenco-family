#!/usr/bin/env python3
"""Export the Marenco family archive as GEDCOM 5.5.1 (../family.ged) from explorer-data.json.

Reads the generated explorer data (landing/explorer-data.json), which is built from the
26 December 2026 handoff package by tools/build_explorer_from_handoff.py — so the GEDCOM
always matches the site. Living people: only June, by name only (no dates, no facts);
no other living person is in the data. Every fact keeps its certainty label in a NOTE so
an importer never mistakes a chart reading for a proven record.

Run from landing/:  python3 tools/export_gedcom_from_handoff.py
"""
from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
LANDING = HERE.parent
DATA = LANDING / "explorer-data.json"
MONTHS = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
MONTH_NAMES = {m: i + 1 for i, m in enumerate(
    ["january", "february", "march", "april", "may", "june", "july", "august",
     "september", "october", "november", "december"])}
MONTH_NAMES.update({m[:3]: i for m, i in zip(
    ["january", "february", "march", "april", "may", "june", "july", "august",
     "september", "october", "november", "december"], range(1, 13))})

D = json.loads(DATA.read_text(encoding="utf-8"))
P = D["persons"]
SOURCES = D["sources"]
ORDER = list(P.keys())
IID = {pid: f"@I{n+1}@" for n, pid in enumerate(ORDER)}
SID = {s: f"@S{n+1}@" for n, s in enumerate(SOURCES)}


def gdate(text: str) -> str:
    """Loose human date → GEDCOM date. Returns '' when it cannot be parsed cleanly."""
    if not text:
        return ""
    t = text.strip().rstrip(".,;").split(",")[0].strip()
    prefix = ""
    low = t.lower()
    for word, tag in (("about", "ABT"), ("c.", "ABT"), ("ca.", "ABT"), ("approximately", "ABT"),
                      ("before", "BEF"), ("after", "AFT"), ("by", "BEF"), ("in", "")):
        if low.startswith(word + " "):
            prefix = tag
            t = t[len(word) + 1:].strip()
            break
    m = re.fullmatch(r"(\d{1,2})\s+([A-Za-z]+)\.?\s+(\d{4})", t)
    if m and m.group(2).lower() in MONTH_NAMES:
        return (prefix + " " if prefix else "") + f"{int(m.group(1))} {MONTHS[MONTH_NAMES[m.group(2).lower()]-1]} {m.group(3)}"
    m = re.fullmatch(r"([A-Za-z]+)\.?\s+(\d{4})", t)
    if m and m.group(1).lower() in MONTH_NAMES:
        return (prefix + " " if prefix else "") + f"{MONTHS[MONTH_NAMES[m.group(1).lower()]-1]} {m.group(2)}"
    m = re.fullmatch(r"(\d{4})", t)
    if m:
        return (prefix + " " if prefix else "") + m.group(1)
    m = re.search(r"\b(1[78]\d\d|19\d\d|20\d\d)\b", t)
    if m:
        return (prefix + " " if prefix else "") + m.group(1)
    return ""


def note_lines(text: str, maxlen: int = 110):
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
today = date.today()
A("0 HEAD")
A("1 SOUR MARENCO_FAMILY_ARCHIVE")
A("2 VERS 0.2.0")
A("2 NAME The Marenco & Mathias Family archive")
A("1 GEDC")
A("2 VERS 5.5.1")
A("2 FORM LINEAGE-LINKED")
A("1 CHAR UTF-8")
A("1 SUBM @U1@")
A(f"1 DATE {today.day} {MONTHS[today.month-1]} {today.year}")
A(f"1 FILE Marenco family — draft export built {D['meta'].get('built_at','')}; every fact carries its certainty in a NOTE")
A("0 @U1@ SUBM")
A("1 NAME Marenco Family Archive")

# ---- families -------------------------------------------------------------
fam_key: dict[tuple, str] = {}


def F(father, mother):
    key = (father, mother)
    if key not in fam_key:
        fam_key[key] = f"@F{len(fam_key)+1}@"
    return fam_key[key]


children_of: dict[tuple, list] = {}
for pid in ORDER:
    p = P[pid]
    f = p.get("father_id") if p.get("father_id") in P else None
    m = p.get("mother_id") if p.get("mother_id") in P else None
    if f or m:
        F(f, m)
        children_of.setdefault((f, m), []).append(pid)

marriages = []  # (famkey, date, place, certainty, title)
seen_mar = set()
for pid in ORDER:
    p = P[pid]
    for sp in p.get("spouses") or []:
        o = sp.get("id")
        if o not in P or o == pid:
            continue
        a, b = sorted((pid, o))
        pa, pb = P[a], P[b]
        if pa.get("sex") == "f":
            fa, mo = b, a
        else:
            fa, mo = a, b
        fid = F(fa if fa in P else None, mo if mo in P else None)
        key = (fid, sp.get("date") or sp.get("full_date"))
        if key in seen_mar:
            continue
        seen_mar.add(key)
        marriages.append((fid, sp.get("full_date") or sp.get("date") or "", sp.get("place") or "",
                          sp.get("certainty") or "", sp.get("title") or ""))

# ---- individuals ----------------------------------------------------------
for pid in ORDER:
    p = P[pid]
    A(f"0 {IID[pid]} INDI")
    name = p.get("name") or "Unknown"
    A(f"1 NAME {name}")
    parts = name.rsplit(" ", 1)
    if len(parts) == 2:
        A(f"2 GIVN {parts[0]}")
        A(f"2 SURN {parts[1]}")
    for v in p.get("variants") or []:
        A(f"1 NAME {v}")
    sx = {"m": "M", "f": "F"}.get(p.get("sex"), "U")
    A(f"1 SEX {sx}")
    if p.get("living") or p.get("publication_status") in ("name only", "first_name_photo"):
        A("1 NOTE Living relative — first name and tree position only.")

    claims = p.get("claims") or []
    ev_place = {}
    for ev in p.get("events") or []:
        if ev.get("type") in ("birth", "death") and ev.get("place") and ev["type"] not in ev_place:
            ev_place[ev["type"]] = ev["place"]

    # birth / death / burial from claims
    for pred, tag in (("Born", "BIRT"), ("Died", "DEAT"), ("Buried", "BURI")):
        for c in claims:
            if c.get("predicate") != pred:
                continue
            val = (c.get("value") or "").strip()
            if val.lower() in ("", "not found", "unknown"):
                continue
            A(f"1 {tag}")
            d = gdate(val)
            if tag == "BURI":
                if d and re.match(r"^\d", val):
                    A(f"2 DATE {d}")
                A(f"2 PLAC {val[:100]}")
            else:
                if d:
                    A(f"2 DATE {d}")
                elif len(val) <= 40 and re.search(r"\d", val):
                    A(f"2 DATE ({val})")
                place = ev_place.get({"BIRT": "birth", "DEAT": "death"}.get(tag, ""))
                if place:
                    A(f"2 PLAC {place}")
            line = f"{c.get('confidence','')} · {val}"
            if c.get("source_id"):
                line += f" · source {c['source_id']}"
            for i, ln in enumerate(note_lines(line)):
                A(("2 NOTE " if i == 0 else "3 CONT ") + ln)
            for tok in re.split(r"[,\s]+", c.get("source_id") or ""):
                if tok in SID:
                    A(f"2 SOUR {SID[tok]}")

    # events (adoption etc.) from structured events
    for ev in p.get("events") or []:
        if ev.get("type") == "adoption":
            A("1 ADOP")
            d = gdate(ev.get("date") or "")
            if d:
                A(f"2 DATE {d}")
            if ev.get("place"):
                A(f"2 PLAC {ev['place']}")
            A(f"2 NOTE {ev.get('confidence','')} · {ev.get('note','')}")

    # family links
    f = p.get("father_id") if p.get("father_id") in P else None
    m = p.get("mother_id") if p.get("mother_id") in P else None
    if (f, m) in fam_key:
        A(f"1 FAMC {fam_key[(f, m)]}")
        cert = (p.get("parent_link_certainty") or "").strip()
        if cert and cert != "Confirmed":
            A(f"1 NOTE Link to parents: {cert} (drawn dashed on the site)")
    for (fa, mo), fid in fam_key.items():
        if pid in (fa, mo):
            A(f"1 FAMS {fid}")
    if p.get("adoptive_father_id") in P:
        A(f"1 NOTE Adopted by {P[p['adoptive_father_id']]['name']} — see adoption event")

    if p.get("summary"):
        for i, ln in enumerate(note_lines(p["summary"])):
            A(("1 NOTE " if i == 0 else "2 CONT ") + ln)
    if p.get("notes"):
        for i, ln in enumerate(note_lines("Note: " + p["notes"])):
            A(("1 NOTE " if i == 0 else "2 CONT ") + ln)
    # remaining claims as notes so an importer sees the labelled evidence
    for c in claims:
        if c.get("predicate") in ("Born", "Died", "Buried"):
            continue
        line = f"{c.get('confidence','')} · {c.get('predicate','')}: {c.get('value','')}"
        if c.get("source_id"):
            line += f" ({c['source_id']})"
        for i, ln in enumerate(note_lines(line)):
            A(("1 NOTE " if i == 0 else "2 CONT ") + ln)
    A(f"1 NOTE Archive id {pid} · {p.get('line_label','')} · {p.get('relation','')}")

# ---- families -------------------------------------------------------------
for (fa, mo), fid in fam_key.items():
    A(f"0 {fid} FAM")
    if fa:
        A(f"1 HUSB {IID[fa]}")
    if mo:
        A(f"1 WIFE {IID[mo]}")
    for ch in children_of.get((fa, mo), []):
        A(f"1 CHIL {IID[ch]}")
    for (mfid, mdate, mplace, mcert, mtitle) in marriages:
        if mfid != fid:
            continue
        A("1 MARR")
        d = gdate(mdate)
        if d:
            A(f"2 DATE {d}")
        elif mdate and len(mdate) <= 40:
            A(f"2 DATE ({mdate})")
        if mplace:
            A(f"2 PLAC {mplace}")
        A(f"2 NOTE {mcert} · {mtitle}".rstrip(" ·"))

# ---- sources --------------------------------------------------------------
for sk, s in SOURCES.items():
    A(f"0 {SID[sk]} SOUR")
    A(f"1 TITL {s.get('title','') or '(untitled)'}")
    if s.get("date"):
        A(f"1 DATE {s['date']}")
    if s.get("type"):
        A(f"1 NOTE {s['type']}")
    if s.get("url"):
        A(f"1 NOTE {s['url']}")
    for key, pre in (("excerpt", ""), ("exact_excerpt", "Quoted: "), ("reliability", "Reliability: "),
                     ("provenance", "Provenance: ")):
        if s.get(key):
            for i, ln in enumerate(note_lines(pre + str(s[key]))):
                A(("1 NOTE " if i == 0 else "2 CONT ") + ln)

A("0 TRLR")
(LANDING / "family.ged").write_text("\n".join(out) + "\n", encoding="utf-8")
print(f"family.ged written: {len(out)} lines, {len(ORDER)} individuals, {len(fam_key)} families, "
      f"{len(SOURCES)} sources, {sum(1 for p in P.values() if p.get('living'))} living (name only)")
