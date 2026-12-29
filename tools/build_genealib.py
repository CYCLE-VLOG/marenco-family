#!/usr/bin/env python3
"""Rebuild the Genealib advanced tree explorer linked from the Export menu.

  ../family.ged  (from explorer-data.json, via export_gedcom_from_handoff.py)
      -> ../genealib-tree.html   single-file offline Genealib viewer

Replicated from the de Courcey landing tools/build_genealib.py (tree step only —
the book and wall chart on this site are the hand-built book.html / wallchart.html
PDFs). Run after any change to explorer-data.json:  python3 tools/build_genealib.py
"""
import shutil
import subprocess
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
LANDING = TOOLS.parent
GED = LANDING / "family.ged"
TREE_HTML = LANDING / "genealib-tree.html"
GEN = shutil.which("genealib") or str(Path.home() / ".local" / "bin" / "genealib")


def run(args):
    subprocess.run(args, check=True)


def main():
    run([sys.executable, str(TOOLS / "export_gedcom_from_handoff.py")])
    run([GEN, "tree", str(GED), "-o", str(TREE_HTML)])
    if TREE_HTML.is_file():
        t_html = TREE_HTML.read_text(encoding="utf-8")
        inject = '<meta name="color-scheme" content="light">\n<meta name="robots" content="noindex, nofollow">\n<style>:root{color-scheme:only light}</style>\n'
        if 'name="robots"' not in t_html and "</head>" in t_html:
            TREE_HTML.write_text(t_html.replace("<head>", "<head>\n" + inject, 1), encoding="utf-8")
    if not TREE_HTML.is_file():
        raise SystemExit(f"genealib did not write {TREE_HTML}")
    print(f"export ready: {TREE_HTML} ({TREE_HTML.stat().st_size / 1e6:.2f} MB)")


if __name__ == "__main__":
    main()
