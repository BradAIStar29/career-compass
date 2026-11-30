#!/usr/bin/env python3
"""Verify every number the site displays matches the computed truth.

Bradley's rule: whenever a count changes, EVERY place that shows it must change
too. This is the gate for that. Run before every deploy; exit 1 on any drift.

Checks
  1. hero total  = section items + state groups  (the site's convention)
  2. every "N+ resources" claim equals that total
  3. SEO floor claims (meta/og/JSON-LD) never exceed the real total
  4. career-function stat equals the unique FNGROUPS tag count
  5. section count claim equals the real number of sections
  6. state coverage claim is 51 (50 states + DC)
  7. verified-date strings agree with each other
"""
import json, re, sys, os

HERE = os.path.dirname(os.path.abspath(__file__))
INDEX = os.path.join(HERE, "index.html")
f = open(INDEX, encoding="utf-8").read()
fails, notes = [], []


def seg(name):
    i = f.find("const " + name + "=")
    if i < 0:
        return None
    j = i + len("const " + name + "=")
    while f[j] not in "[{":
        j += 1
    op = f[j]
    cl = "]" if op == "[" else "}"
    dep = 0; ins = False; esc = False
    for k in range(j, len(f)):
        c = f[k]
        if esc:
            esc = False; continue
        if c == "\\":
            esc = True; continue
        if ins:
            if c == '"':
                ins = False
            continue
        if c == '"':
            ins = True
        elif c == op:
            dep += 1
        elif c == cl:
            dep -= 1
            if dep == 0:
                return f[j:k + 1]
    return None


SECS = ["BOARDS", "IND", "EXEC", "AI", "LDP", "VOL", "ADDL", "NET", "SPK", "SUP", "INC"]
items = 0
for s in SECS:
    raw = seg(s)
    if raw is None:
        fails.append("const %s not found" % s); continue
    data = json.loads(raw)
    items += sum(len(c["i"]) for c in data)

sg = json.loads(seg("STATEGROUPS"))
groups = sum(len(v) for v in sg.values())
hero = items + groups
print("computed: %d section items + %d state groups = %d" % (items, groups, hero))
print("states covered: %d" % len(sg))

# 1+2. every total claim
# Only the slots that are SUPPOSED to carry the live total. A bare "resources"
# keyword match produced false positives ("50+ or later career" -> 50+ resources).
CLAIM_PATTERNS = [
    r'<b id="heroStat">(\d[\d,]*)\+',
    r'<p class="sub">(\d[\d,]*)\+ vetted resources',
    r'placeholder="Search all (\d[\d,]*)\+ resources',
    r'directory of (\d[\d,]*)\+ vetted career',
    r'and (\d[\d,]*)\+ resources fits',
]
claims = []
for pat in CLAIM_PATTERNS:
    for m in re.finditer(pat, f):
        claims.append((int(m.group(1).replace(",", "")), pat[:38]))
bad = [(n, c) for n, c in claims if n != hero]
if bad:
    for n, c in bad:
        fails.append("total claim %d != %d | %s" % (n, hero, c))
print("total claims found: %d (all match: %s)" % (len(claims), not bad))

# 3. SEO floors must not overstate
for m in re.finditer(r'"(?:description|og:description)"[^"]*?content="(\d[\d,]*)\+', f):
    n = int(m.group(1).replace(",", ""))
    if n > hero:
        fails.append("SEO description claims %d+ but real total is %d" % (n, hero))
for m in re.finditer(r'"description":"(\d[\d,]*)\+', f):
    n = int(m.group(1).replace(",", ""))
    if n > hero:
        fails.append("JSON-LD claims %d+ but real total is %d" % (n, hero))

# 4. career-function stat
fg = json.loads(seg("FNGROUPS"))
tags = set(t for g in fg for t in g[1])
m = re.search(r'<b id="fnStat">(\d+)</b>', f)
if not m:
    fails.append("fnStat element missing")
elif int(m.group(1)) != len(tags):
    fails.append("fnStat says %s but FNGROUPS has %d unique tags" % (m.group(1), len(tags)))
print("career functions: %d declared / %d real" % (int(m.group(1)) if m else -1, len(tags)))

# 5. section count
# The sidebar is built in JS. "13 Sections" counts every SIDE_LABEL entry except
# the two that are not sections: True North (a tool) and Suggest a Resource.
sl = re.search(r'const SIDE_LABEL=\{([^}]*)\}', f)
side_keys = re.findall(r'([a-z]+):"', sl.group(1)) if sl else []
sections = len([k for k in side_keys if k not in ("profile", "submit")])
declared = re.search(r'<div class="stat"><b>(\d+)</b><span>Sections</span>', f)
nav_sections = sections
print("sections: %d real (sidebar minus True North/Suggest), claim %s" % (sections, declared.group(1) if declared else "none"))
if declared and int(declared.group(1)) != nav_sections:
    fails.append("section claim %s != %d real sections" % (declared.group(1), nav_sections))

# 6. state coverage
m = re.search(r'<span>State coverage</span>', f)
if m:
    block = f[max(0, m.start() - 60):m.start()]
    if "50 + DC" not in block and "50+DC" not in block:
        notes.append("state-coverage stat text changed; confirm it still reads 50 + DC")
if len(sg) != 51:
    fails.append("STATEGROUPS has %d states, expected 51" % len(sg))

# 7. dates
ls = re.search(r'const LASTSWEEP="([^"]+)"', f)
lsh = re.search(r'const LSHORT="([^"]+)"', f)
static = re.findall(r'id="sweepDate">([^<]+)<', f)
if ls and lsh:
    long_date = ls.group(1)
    mon, day = long_date.split()[0][:3], long_date.split()[1].rstrip(",")
    expect_short = "%s %s" % (mon, day)
    if lsh.group(1) != expect_short:
        fails.append("LSHORT %r != expected %r" % (lsh.group(1), expect_short))
    for s in static:
        if s.strip() != long_date:
            fails.append("static sweepDate %r != LASTSWEEP %r" % (s.strip(), long_date))
    print("verified date: %s / %s" % (long_date, lsh.group(1)))

# --- filter-tag integrity: every item's fn tags must be real chips -----------
gm = re.search(r'const FNGROUPS=(\[\[.*?\]\]);', f)
if gm:
    valid = set(re.findall(r'"([^"]+)"', gm.group(1)))
    valid -= {"Career field", "Your situation", "Work style"}
    bad_tags = []
    untagged = 0
    for sec in SECS:
        try:
            data = json.loads(f[slice(*seg(sec))])
        except Exception:
            continue
        for g in data:
            for it in g.get('i', []):
                fn = it.get('fn') or []
                if not fn:
                    untagged += 1
                for t in fn:
                    if t not in valid:
                        bad_tags.append((it.get('n', '?')[:30], t))
    print("filter tags: %d valid chips, %d items with a bogus tag, %d untagged"
          % (len(valid), len(bad_tags), untagged))
    if bad_tags:
        fails.append("items carrying tags no chip can match: %s" % bad_tags[:5])
    if untagged:
        fails.append("%d items have no fn tag, so no function filter can reach them" % untagged)

print()
for n in notes:
    print("NOTE:", n)
if fails:
    print("FAIL (%d):" % len(fails))
    for x in fails:
        print("  -", x)
    sys.exit(1)
print("PASS - every displayed number matches the computed truth")
