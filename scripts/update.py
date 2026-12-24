#!/usr/bin/env python3
"""Bring data/people.json up to date from the Nobel Prize API and Wikidata.

    python scripts/update.py            # change the data and write update-report.md
    python scripts/update.py --dry-run  # only say what would change

What it does
  * adds new Nobel laureates, with citation, share, birthplace and workplace
  * fills in deaths and more exact birth dates
  * checks everyone still listed as living, Fields medalists included, against Wikidata,
    and every organization still listed as active
What it never does
  * remove anyone, erase a death date, or touch topics, teachers, family or nationality
  * overrule data/overrides.json

Needs only Python 3.9 or later.
"""
import argparse
import datetime
import html
import json
import os
import re
import sys
import time
import unicodedata
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
API = os.environ.get("NOBEL_API", "https://api.nobelprize.org/2.1/laureates")
SPARQL = os.environ.get("WIKIDATA_SPARQL", "https://query.wikidata.org/sparql")
CONTACT = os.environ.get("CONTACT", "https://github.com/" + os.environ.get("GITHUB_REPOSITORY", "laureate-lifelines"))
HEADERS = {"User-Agent": f"LaureateLifelines/1.0 ({CONTACT}) python-urllib"}
CATEGORY = {
    "Physics": "phy", "Chemistry": "che", "Physiology or Medicine": "med",
    "Literature": "lit", "Peace": "pea", "Economic Sciences": "eco",
}
PRIZE = {code: name.lower() for name, code in CATEGORY.items()}
ORDER = list(CATEGORY.values()) + ["fie"]


# ---------- small helpers ----------
def fetch(url, data=None, accept="application/json", tries=4):
    for attempt in range(tries):
        try:
            req = urllib.request.Request(url, data=data, headers={**HEADERS, "Accept": accept})
            with urllib.request.urlopen(req, timeout=60) as reply:
                return json.load(reply)
        except (OSError, ValueError) as err:
            if attempt == tries - 1:
                raise RuntimeError(f"{url.split('?')[0]}: {err}") from err
            time.sleep(3 * 2 ** attempt)


def dig(value, *keys):
    for key in keys:
        if isinstance(value, list):
            value = value[key] if isinstance(key, int) and len(value) > key else None
        elif isinstance(value, dict):
            value = value.get(key)
        else:
            return ""
    return value if value is not None else ""


def date(text):
    """'1943-00-00' means only the year is known."""
    return re.sub(r"(-00)+$", "", str(text or ""))


def clean(text):
    text = html.unescape(re.sub(r"<[^>]+>", "", html.unescape(str(text or ""))))
    return re.sub(r"\s+", " ", text).strip().strip('"“”').rstrip(".")


def plain(text):
    text = text.replace("ø", "o").replace("Ø", "O").replace("ł", "l").replace("Ł", "L").replace("đ", "d")
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()


def slug(text, taken):
    base = re.sub(r"[^a-z0-9]+", "-", plain(text)).strip("-")
    name, n = base, 2
    while name in taken:
        name, n = f"{base}-{n}", n + 1
    return name


def wiki_title(url):
    return urllib.parse.unquote(url.split("/wiki/")[1]).replace("_", " ") if "/wiki/" in url else ""


# ---------- Nobel Prize API ----------
def nobel_laureates():
    found, offset, total = [], 0, None
    while total is None or offset < total:
        page = fetch(f"{API}?offset={offset}&limit=100")
        batch = page.get("laureates") or []
        total = int(dig(page, "meta", "count") or 0)
        if not batch:
            break
        found += batch
        offset += len(batch)
        time.sleep(0.4)
    return found


def convert(raw):
    """One API laureate -> our format (without an id)."""
    org = not raw.get("knownName")
    start = raw.get("founded") if org else raw.get("birth")
    person = {
        "n": clean(dig(raw, "orgName", "en") if org else dig(raw, "knownName", "en")),
        "nid": str(raw.get("id")),
        "b": date(dig(start, "date")),
        "d": "" if org else date(dig(raw, "death", "date")),
        "w": wiki_title(str(dig(raw, "wikipedia", "english"))),
    }
    if org:
        person["org"] = 1
    else:
        place = [str(dig(start, "place", k, "en")) for k in ("city", "country")]
        person["bp"] = ", ".join(x for x in place if x)
        person["bc"] = str(dig(start, "place", "countryNow", "en"))
    person["a"] = []
    for prize in raw.get("nobelPrizes") or []:
        code = CATEGORY.get(dig(prize, "category", "en"))
        if not code:
            continue
        award = {"c": code, "y": int(prize["awardYear"]), "s": str(prize.get("portion") or "1"),
                 "t": clean(dig(prize, "motivation", "en"))}
        where = clean(dig(prize, "affiliations", 0, "name", "en"))
        if where:
            award["at"], award["ac"] = where, str(dig(prize, "affiliations", 0, "country", "en"))
        if prize.get("prizeStatus") not in (None, "", "received"):
            award["x"] = {"restricted": "forced to decline"}.get(prize["prizeStatus"], prize["prizeStatus"])
        person["a"].append(award)
    return {k: v for k, v in person.items() if v != ""}


# ---------- merging ----------
class Update:
    def __init__(self, people, overrides, flags):
        self.people, self.overrides, self.flags = people, overrides, flags
        self.added, self.deaths, self.changed, self.todo, self.warnings = [], [], [], [], []

    def match(self, new):
        """By Nobel id; otherwise by prize, year and surname, for people entered by hand."""
        for p in self.people:
            if p.get("nid") == new["nid"]:
                return p
        prizes = {(a["c"], a["y"]) for a in new["a"]}
        last = plain(new["n"]).split()[-1]
        same = [p for p in self.people if not p.get("nid") and plain(p["n"]).split()[-1] == last
                and prizes & {(a["c"], a["y"]) for a in p["a"]}]
        return same[0] if len(same) == 1 else None

    def set_date(self, p, key, value, source):
        old = p.get(key, "")
        fixed = self.overrides.get(p["id"], {})
        if key in fixed:
            if fixed[key]:
                p[key] = fixed[key]
            else:  # an empty date means "still living or active, whatever the sources say"
                p.pop(key, None)
            return
        if not value or value == old or (old.startswith(value) and len(old) > len(value)):
            return  # nothing new, or we already know it more exactly
        p[key] = value
        if key == "d" and not old:
            self.deaths.append(f"{p['n']} {'closed' if p.get('org') else 'died'} {value} ({source})")
        else:
            self.changed.append(f"{p['n']}: {'born' if key == 'b' else 'died'} {old or 'unknown'} is now {value} ({source})")

    def merge(self, new):
        p = self.match(new)
        if not p:
            if not new.get("b") or not new["a"]:
                self.warnings.append(f"Skipped {new['n']}: the API has no birth date or prize yet. It will be tried again next month.")
                return
            p = {"id": slug(new["n"], {q["id"] for q in self.people}), **new}
            self.people.append(p)
            self.added.append(f"{p['n']}, " + " and ".join(f"{PRIZE[a['c']]} {a['y']}" for a in p["a"]))
            self.needs(p)
            for key in ("b", "d"):
                self.set_date(p, key, p.get(key, ""), "Nobel API")
            return
        p.setdefault("nid", new["nid"])
        self.set_date(p, "b", new.get("b", ""), "Nobel API")
        if not p.get("org"):
            self.set_date(p, "d", new.get("d", ""), "Nobel API")
        for key in ("w", "bp", "bc"):
            if new.get(key) and not p.get(key):
                p[key] = new[key]
        for award in new["a"]:
            mine = next((a for a in p["a"] if (a["c"], a["y"]) == (award["c"], award["y"])), None)
            if not mine:
                p["a"].append(award)
                self.added.append(f"{p['n']}, another prize: {PRIZE[award['c']]} {award['y']}")
                self.needs(p, award)
            elif mine.get("b") and award["t"]:  # our summary gives way to the official citation
                mine["t"] = award["t"]
                del mine["b"]
                self.changed.append(f"{p['n']}: official citation added")

    def needs(self, p, award=None):
        for a in [award] if award else p["a"]:
            if a["c"] == "phy":
                self.todo.append(f"{p['n']}: add a topic (`k`, `kw`) and nationality (`nat`)")
            if a["c"] in ("phy", "che", "med", "eco"):
                self.todo.append(f"{p['n']}: add teachers (`m`), if known")
        for c in {p.get("bc")} | {a.get("ac") for a in p["a"]}:
            if c and c not in self.flags:
                self.todo.append(f"No flag yet for {c}. The page simply leaves it out.")

    def check_living(self, ask):
        living = {p["w"]: p for p in self.people if not p.get("d") and p.get("w")}
        titles, seen = sorted(living), 0
        for i in range(0, len(titles), 80):
            for title, died in ask(titles[i:i + 80]):
                seen += 1
                if died:
                    self.set_date(living[title], "d", died, "Wikidata, please confirm")
        if seen < len(titles) * 0.8:
            self.warnings.append(f"Wikidata recognised only {seen} of {len(titles)} living laureates, so some deaths or closures could be missed.")

    def finish(self):
        for p in self.people:
            p["a"].sort(key=lambda a: (a["y"], ORDER.index(a["c"])))
        self.people.sort(key=lambda p: (p["a"][0]["y"], p["a"][0]["c"], p["id"]))


def wikidata_deaths(titles):
    """[(title, date of death or closure, or '')] for English Wikipedia article titles."""
    values = " ".join(json.dumps(t, ensure_ascii=False) + "@en" for t in titles)
    query = f"""SELECT ?t (MIN(?when) AS ?d) (MAX(?prec) AS ?p) WHERE {{
      VALUES ?t {{ {values} }}
      ?page schema:name ?t ; schema:isPartOf <https://en.wikipedia.org/> ; schema:about ?who .
      OPTIONAL {{ ?who (p:P570/psv:P570)|(p:P576/psv:P576) [ wikibase:timeValue ?when ; wikibase:timePrecision ?prec ] }}
    }} GROUP BY ?t"""
    reply = fetch(SPARQL, urllib.parse.urlencode({"query": query}).encode(), "application/sparql-results+json")
    time.sleep(1)
    out = []
    for row in reply["results"]["bindings"]:
        when, precision = dig(row, "d", "value"), int(dig(row, "p", "value") or 0)
        out.append((row["t"]["value"], when[:{11: 10, 10: 7}.get(precision, 4)] if when else ""))
    return out


def report(u, today):
    lines = [f"Checked on {today}.", ""]
    for title, items in (("New laureates", u.added), ("Deaths and closures", u.deaths), ("Other changes", u.changed)):
        if items:
            lines += [f"## {title}", ""] + [f"- {x}" for x in items] + [""]
    if u.todo:
        lines += ["## Still to add by hand", ""] + [f"- [ ] {x}" for x in dict.fromkeys(u.todo)] + [""]
    if u.warnings:
        lines += ["## Worth a look", ""] + [f"- {x}" for x in u.warnings] + [""]
    return "\n".join(lines)


def main():
    args = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    args.add_argument("--dry-run", action="store_true")
    dry = args.parse_args().dry_run
    read = lambda path: json.loads(path.read_text(encoding="utf-8"))
    path = DATA / "people.json"
    before = path.read_text(encoding="utf-8")
    u = Update(json.loads(before), read(DATA / "overrides.json"), read(ROOT / "src" / "flags.json"))

    try:
        raw = nobel_laureates()
    except RuntimeError as err:
        sys.exit(f"Could not reach the Nobel API, so nothing was changed. {err}")
    known = sum(1 for p in u.people if p.get("nid"))
    if len(raw) < known:
        sys.exit(f"The Nobel API returned {len(raw)} laureates but we already have {known}. Nothing was changed.")
    for item in raw:
        u.merge(convert(item))
    try:
        u.check_living(wikidata_deaths)
    except RuntimeError as err:
        u.warnings.append(f"Wikidata could not be checked this time ({err}).")
    u.finish()

    today = datetime.date.today().isoformat()
    after = "[\n" + ",\n".join(json.dumps(p, ensure_ascii=False, separators=(",", ":")) for p in u.people) + "\n]\n"
    text = report(u, today)
    print(text if after != before or u.warnings else f"Checked on {today}. Nothing new.")
    if dry:
        return
    if after != before:
        path.write_text(after, encoding="utf-8")
        (DATA / "status.json").write_text(json.dumps({"as_of": today}) + "\n", encoding="utf-8")
    (ROOT / "update-report.md").write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
