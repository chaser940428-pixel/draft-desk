Draft Desk — Series Planner 0.2

Run
Python 3.13+; no pip dependencies or account required.
Double-click START.cmd in the standalone source archive, or
outputs/cloud9-draft/啟動方案管理.cmd in the original workspace.
Command line: python planner_app.py --port 18770
Browser: http://127.0.0.1:18770

Workflow
Load example opens invented draft plans. It is not a strategic demonstration.
New plan creates 1, 3 or 5 planned games under Full Fearless or Standard rules.
Click a recorded action or the next empty step, choose a champion, and save.
Save revision preserves the original and all later actions, including conflicts.
Fork plan makes a separate child of the current version.
First-pick team changes preserve the sequence and create a separate revision.
Open earlier versions to restore their view or start another branch.
Change impact lists affected steps and links to the source of each conflict.
Compare new, absent, unchanged and changed-source issues with a reference.
An absent issue does not certify an unfinished or otherwise conflicted plan.
Compare versions lists changed actions and first-pick teams side by side.
Export saves every version; Import validates a file before replacing the view.

Persistence
Autosave uses this browser's local storage at the current local address.
Other browsers or ports have separate storage. Export before switching browsers,
moving the application or clearing browser data. The server does not save plans
to disk and does not send plans off this machine.
If the usual port is occupied, the launcher opens another local port; import
your exported file there. Normal launches reuse port 18770 when available.
Maximum workspace: 250 revisions; file size: 1 MB.

Rules and limits
The 20-action tournament sequence determines the acting team, independently of
map side. Prior picks exclude champions from both teams under Full Fearless;
bans reset each game. Standard rules have no prior-game champion exclusions.
Each revision is one possible series path; siblings do not share exclusions.
Later drafts are conditional when an earlier draft is incomplete or conflicted.
This is preparation software, not an official tournament rules service.
No role, roster, mastery, strategy, win probability, timer or penalty evaluation.
G4/G5 remain hypothetical when a series might finish earlier.

Inputs
Public champion names: Riot Data Dragon 16.23.1, retrieved 2026-12-05.
https://ddragon.leagueoflegends.com/cdn/16.23.1/data/en_US/champion.json
The archive contains no GRID datasets or reconstructed professional drafts.
Catalog refresh is optional; normal use requires no network connection.
Imported files must match the bundled catalog to preserve champion identity.

Verification, 2026-12-05
python -m unittest -v test_series_planner test_impact_audit test_planner_app
26 tests passed across the component runs, including randomized comparisons to sequential rule replay,
source tracing, sibling independence, revert, round trip and HTTP boundaries.
JavaScript syntax: node --check planner-web/planner.js
Browser UI verified: edit G1 Gnar to Ahri; G3 conflict points to G1; original
preserved; new branch; first-pick changes; blank 5-game conditional states;
export/import and reload restoration. Current narrow viewport had no page-wide
horizontal overflow; the version strip scrolls horizontally by design.

Submission status
Working desktop and public browser prototype. Actual PyCharm implementation, test-runner and
debugger activity is recorded in JETBRAINS-DEVELOPMENT.txt.
Repository: https://github.com/chaser940428-pixel/draft-desk
Public demo: https://draft-desk-fearless-audit.ip112.chatgpt.site
Public video and project submission are still outstanding.
No user study or verified competitive novelty has been completed.
