#!/usr/bin/env python3
"""Catch mistakes in data/ before they reach the page.   python tests/check_data.py"""
import json
import re
import sys
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
load = lambda name: json.loads((DATA / name).read_text(encoding="utf-8"))
people, family, solvay, overrides = map(load, ("people.json", "family.json", "solvay.json", "overrides.json"))
by_id, problems = {}, []
DATE = re.compile(r"^\d{4}(-\d\d(-\d\d)?)?$")
year = lambda d: int(d[:4])

for p in people:
    who = p.get("id", "?")
    if who in by_id:
        problems.append(f"{who}: id used twice")
    by_id[who] = p
    for key in ("id", "n", "b", "a"):
        if not p.get(key):
            problems.append(f"{who}: missing {key}")
    for key in ("b", "d"):
        if p.get(key) and not DATE.match(p[key]):
            problems.append(f"{who}: {key} should look like 1879-03-14 or 1879")
    for a in p["a"]:
        if a["c"] not in ("phy", "che", "med", "lit", "pea", "eco", "fie"):
            problems.append(f"{who}: unknown prize {a['c']}")
        if not a.get("t"):
            problems.append(f"{who}: no citation")
        if p.get("org"):
            if a["y"] < year(p["b"]) or p.get("d", p["b"]) < p["b"][:4]:
                problems.append(f"{who}: founding, prize and closing dates are out of order")
            continue
        if not 15 < a["y"] - year(p["b"]) < 100:
            problems.append(f"{who}: would be {a['y'] - year(p['b'])} at the {a['y']} prize")
        if p.get("d") and a["y"] > year(p["d"]):
            problems.append(f"{who}: prize in {a['y']} but died {p['d']}")
for p in people:
    for t in p.get("m", []):
        if t in by_id:
            if year(by_id[t]["b"]) - year(p["b"]) > 3:
                problems.append(f"{p['id']}: teacher {t} is younger")
            if by_id[t].get("d") and year(by_id[t]["d"]) < year(p["b"]) + 14:
                problems.append(f"{p['id']}: teacher {t} died too early to have taught them")
        elif t == t.lower():
            problems.append(f"{p['id']}: no laureate has the id {t}")
for a, b, *_ in family:
    problems += [f"family.json: no laureate has the id {x}" for x in (a, b) if x not in by_id]
for y, meeting in solvay.items():
    problems += [f"solvay.json {y}: no laureate has the id {x}" for x in meeting["p"] if x not in by_id]
for e in load("events.json"):
    what = f"events.json {e.get('y')} {e.get('n')}"
    if not (isinstance(e.get("y"), int) and 1800 < e["y"] < 2100 and e.get("n") and e.get("t") and e.get("r") in (1, 2, 3)):
        problems.append(f"{what}: needs y (year), n (name), t (sentence) and r (1, 2 or 3)")
    problems += [f"{what}: unknown prize {c}" for c in e.get("c", []) if c not in ("phy", "che", "med", "lit", "pea", "eco", "fie")]
    problems += [f"{what}: no laureate has the id {x}" for x in e.get("p", []) if x not in by_id]
    problems += [f"{what}: {x} had died, or was not born yet" for x in e.get("p", []) if x in by_id
                 and not year(by_id[x]["b"]) <= e["y"] <= year(by_id[x].get("d", "9999"))]
problems += [f"overrides.json: no laureate has the id {x}" for x in overrides if x not in by_id]
shares = {}
for p in people:
    for a in p["a"]:
        if a["c"] != "fie":
            top, _, bottom = a["s"].partition("/")
            shares[a["c"], a["y"]] = shares.get((a["c"], a["y"]), 0) + int(top) / int(bottom or 1)
problems += [f"{c} {y}: shares add up to {s:.2f}" for (c, y), s in sorted(shares.items()) if abs(s - 1) > .01]

if problems:
    print("\n".join(problems))
    sys.exit(f"{len(problems)} problem(s) found")
print(f"All good: {len(people)} laureates, {sum(len(p['a']) for p in people)} awards")
