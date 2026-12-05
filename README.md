# Draft Desk — Fearless Plan Change Audit

Change an early draft decision. Inspect which later plans conflict and why.

[Open the public demo](https://draft-desk-fearless-audit.ip112.chatgpt.site)
· [Source code](https://github.com/chaser940428-pixel/draft-desk)

Coaches author their own series plans. Every edit creates a separate revision;
later actions stay visible. Full Fearless checks trace prior champion picks
across both teams. Standard mode resets availability between games.

The comparison distinguishes new, absent, unchanged and changed-source issues.
An absent issue does not mean an incomplete plan is ready. Each diagnostic links
to the affected action and its earlier source. Sibling branches stay independent.

## Run locally

Use Python 3.13 or newer. No pip installation is required.

```sh
python planner_app.py --port 18770
```

Open http://127.0.0.1:18770. On Windows, double-click `START.cmd`.
Plans use browser-local storage; export a JSON backup before moving devices,
switching addresses, or clearing browser data. Import retains every revision.

## Browser build

The hosted static build executes the same Python planner in a Pyodide module
worker. Rule checks and workspace messages run on the visitor's device. The
server serves application assets; no draft API receives the workspace. The
first visit downloads the bundled Python runtime before the controls activate.
This is a larger first load than the desktop build.

`build_browser.py` assembles the allowlisted app, Python source and pinned
Pyodide 314.0.8 runtime. To rebuild, place the five runtime files listed in
`build_browser.py`, plus its original LICENSE, under `.cache/pyodide/314.0.8/`;
then run `python build_browser.py`. Serve `web-site/dist/` as static files.
The included `web/` directory is a ready-to-serve browser build.
See `THIRD-PARTY.txt` and `web/runtime/provenance.json` for origins and hashes.

## Verification

```sh
python -m unittest -v test_series_planner test_impact_audit test_planner_app
node --check planner-web/planner.js
```

Core tests cover branch isolation, source tracing, unchanged and moved causes,
incomplete games and immutable restores. HTTP tests check import validation,
origin boundaries and occupied ports. Randomized comparisons with a sequential
replay checker test internal consistency; they are not independent tournament
certification. `JETBRAINS-DEVELOPMENT.txt` records actual PyCharm work.

## Scope

This checks recorded draft order, duplicate champions and the selected series
rules. It does not score strategy, roles, rosters, mastery or win probability.
Use the event's official rules for preparation. Future games remain hypothetical
when a series might end earlier. No coach study or measured time savings has
been completed. The example plans are invented, not professional match replays.

Branching and Fearless tracking are established features of existing tools.
This project's focus is immediate rechecking of retained downstream actions,
version-specific conflict differences and precise source navigation.

Original code: MIT. Third-party data/runtime: see `THIRD-PARTY.txt`.
