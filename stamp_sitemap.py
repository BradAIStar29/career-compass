#!/usr/bin/env python3
"""Set every sitemap lastmod to today. Run before any deploy.

The sitemap sat at lastmod 2026-10-17 for six weeks while the site changed daily,
which tells search engines nothing has changed. This keeps it honest.
"""
import datetime, os, re, sys
try:
    from zoneinfo import ZoneInfo
    TODAY = datetime.datetime.now(ZoneInfo("America/New_York")).date().isoformat()
except Exception:
    TODAY = datetime.date.today().isoformat()
targets = [os.path.join(os.path.dirname(os.path.abspath(__file__)), "sitemap.xml"),
           "/tmp/cc-deploy/sitemap.xml"]
for p in targets:
    if not os.path.exists(p):
        print("skip (missing):", p); continue
    s = open(p, encoding="utf-8").read()
    s2, n = re.subn(r"<lastmod>[^<]*</lastmod>", "<lastmod>%s</lastmod>" % TODAY, s)
    if n:
        open(p, "w", encoding="utf-8").write(s2)
    print("%s: %d lastmod entries -> %s" % (p, n, TODAY))
