#!/usr/bin/env python3
"""Assemble the static site in ./_site: the page plus the Python it runs in the browser.

  python web/build_site.py            # then open it with: python -m http.server -d _site
"""
import shutil
from pathlib import Path

root = Path(__file__).resolve().parent.parent
site = root / "_site"
if site.exists():
    shutil.rmtree(site)
site.mkdir()
for source in (root / "web" / "index.html", root / "web" / "web_api.py", root / "tics_gen.py"):
    shutil.copy(source, site / source.name)
(site / ".nojekyll").write_text("")
print("built", site)
