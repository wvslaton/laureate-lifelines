# Laureate lifelines

An interactive timeline of every Nobel laureate and Fields medalist: when they lived, when they won, whose lives overlapped, and who taught whom.

Each line is a life. It is thin before the prize and thick after it, with an arrow if the person is still living.

## Share a view

The web address always holds the current view, and the Share button copies it. A group travels in the link, so nothing is stored anywhere.

## Change something

Edit the files in `data/`. The page rebuilds and publishes itself when the change reaches `main`.

| File | What it holds |
|---|---|
| `people.json` | One laureate per line |
| `family.json` | Family ties: first person, second person, what the first is to the second, what the second is to the first |
| `solvay.json` | Laureates at the early Solvay Conferences on Physics |
| `earlier_teachers.json` | Teachers of teachers who never won, used to trace how two people connect |
| `events.json` | Milestones: `y` year, `n` name, `t` sentence, `r` importance (1 is shown first), `c` prizes it belongs with (all if left out), `p` laureates involved |
| `gap_notes.json` | Reasons a prize was not awarded in a given year |
| `overrides.json` | Corrections that win over the official data, each with a reason. An empty `d` keeps a line open |

Fields in `people.json`:

| Field | Meaning |
|---|---|
| `id`, `n`, `nid` | Short id, name, Nobel Foundation id |
| `b`, `d` | Born and died, as `1879-03-14` or just `1879`. Leave `d` out while someone is living. For an organization, founded and closed |
| `now` | For an organization, a sentence on what became of it |
| `w` | Title of their English Wikipedia article |
| `bp`, `bc`, `nat` | Birthplace, birth country today, nationality |
| `m` | Who they learned from: another laureate's `id`, or a plain name for anyone else |
| `img` | Saved portrait or logo on Wikimedia. Without one, the page asks Wikipedia |
| `org` | `1` for an organization |
| `a` | Awards: `c` prize, `y` year, `s` share, `t` citation, `k` topic, `kw` the topic's Wikipedia title, `at` and `ac` workplace and its country, `x` if declined, `b` if `t` is a summary and not the official citation |

Prize codes: `phy`, `che`, `med`, `lit`, `pea`, `eco`, `fie`.

Files in `src/public/` are published exactly as they are. The `google….html` file there proves to Google Search Console that the site is yours, so leave it in place.

## Try it on your computer

You need Python 3.9 or later and nothing else.

```
python3 tests/check_data.py     # look for mistakes
python3 scripts/build.py        # writes site/index.html; open it in a browser
python3 scripts/update.py --dry-run   # see what is new, change nothing
```

## Updates

On the 15th of each month, GitHub looks for new Nobel laureates, recent deaths, and organizations that have closed. If it finds any, it opens a pull request with a summary and a list of what to add by hand. Read it, then merge it to publish. You can also start a check yourself from the Actions tab.

These always need a person: topics, teachers, family ties, nationality, and Fields medalists (next awarded in 2030).

## First-time setup

1. **Settings, Pages:** set Source to "GitHub Actions".
2. **Settings, Actions, General:** under Workflow permissions, tick "Allow GitHub Actions to create and approve pull requests".
3. **Actions tab:** run "Publish the page", then "Check for new laureates".

## Sources

- Nobel laureates and citations: Nobel Prize API, Nobel Foundation
- Teachers of science and economics laureates through 2022: Richard S. J. Tol, "The Nobel family" (2024), by way of the kuzudb/nobel-network repository
- Teachers of Fields medalists: Mathematics Genealogy Project and Wikipedia
- Fields medalists, newer physics laureates, family ties and recent deaths: Wikipedia, Wikidata and news reports
- Solvay rosters: published photograph captions and participant lists, so anyone missing from those may be missing here
- Milestone dates: Wikipedia
- Portraits: loaded from Wikipedia and Wikimedia Commons, under each image's own license
- Flags: flag-icons (MIT). Typefaces: Libre Franklin and Libre Baskerville (SIL Open Font License)
