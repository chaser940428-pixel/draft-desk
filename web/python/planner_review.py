"""Create a small reproducible review artifact using invented planning fixtures."""
import json
from pathlib import Path
from html import escape

from draft_protocol import ORDER
from series_planner import new_workspace, edit_action, inspect, compare


def build():
    names = ['Gnar', 'Wukong', 'Aurora', 'Corki', 'Nami', 'Renekton', 'Nocturne',
             'Neeko', 'Ezreal', 'Milio', 'Kennen', 'Viego', 'Orianna', 'Jinx',
             'Braum', 'Rumble', 'Sejuani', 'Taliyah', 'Varus', 'Leona', 'Ahri',
             'Ambessa', 'Vi', 'Lucian', 'Rakan', 'Poppy', 'Lee Sin', 'Syndra',
             'Kai’Sa', 'Nautilus', 'Aatrox', 'Camille']
    catalog = {str(i): name for i, name in enumerate(names)}
    games = []
    for i in range(3):
        picks = iter(str(c) for c in range(i * 10, i * 10 + 10))
        games.append({'first_pick': 'Team A' if i != 1 else 'Team B',
                      'actions': [next(picks) if kind == 'pick' else None for kind, _, _ in ORDER]})
    w = new_workspace(['Team A', 'Team B'], catalog, games, label='Original plan')
    w = edit_action(w, 1, 1, 7, '20', 'Use Ahri in Game 1')
    w = edit_action(w, 2, 1, 7, '0', 'Restore Gnar in Game 1')
    w = edit_action(w, 1, 1, 7, '30', 'Independent branch: Aatrox in Game 1')
    w = edit_action(w, 1, 2, 7, '30', 'Sibling branch: Aatrox in Game 2')
    w = edit_action(w, 1, 1, 1, '20', 'Ban Ahri in Game 1; pick in Game 3')
    return w


def render(w):
    rows = []
    for r in w['revisions']:
        result = inspect(w, r['id'])
        issues = []
        for g in result['games']:
            for issue in g['conflicts']:
                t = issue['target']; name = w['champions'].get(t['champion'], 'Empty')
                sources = ', '.join(f"G{s['game']} action {s['action']}" for s in issue['sources'])
                issues.append(f"G{t['game']} action {t['action']}: {name} — {issue['code']}; source: {sources}")
        rows.append('<tr><td>' + str(r['id']) + '</td><td>' + escape(r['label']) + '</td><td>' +
                    ('Complete' if result['ready'] else 'Conflict / pending') + '</td><td>' +
                    '<br>'.join(escape(i) for i in issues) + '</td></tr>')
    return '''<!doctype html><html lang="en"><meta charset="utf-8"><title>Series plan rule review</title>
<style>body{font:16px/1.6 system-ui;max-width:1100px;margin:40px auto;padding:20px;color:#172735;background:#f7f9fb}table{border-collapse:collapse;width:100%;background:white}th,td{text-align:left;padding:14px;border:1px solid #dbe2e9}th{background:#e9eef4}h1{line-height:1.2}.note{padding:16px;border-left:4px solid #486981;background:white}</style>
<h1>Series plan change tracing</h1>
<p>Invented plans for rule verification. These are not professional drafts or strategic recommendations.</p>
<p class="note">Original: Gnar at Game 1 action 7; Ahri at Game 3 action 7.<br>
Change: move Ahri into the Game 1 pick slot. The tool retains Game 3 and identifies its conflicting action and source.</p>
<table><tr><th>Revision</th><th>Plan</th><th>Rule status</th><th>Conflict trace</th></tr>''' + ''.join(rows) + '''</table>
<p>Revisions 4 and 5 are mutually exclusive children of revision 1. Aatrox in one does not exclude Aatrox in the other.
Revision 6 checks that ordinary bans do not carry forward. Only the specified draft rules are checked; team mastery, strategic quality and whether Games 4/5 occur are outside scope.</p>
<p>This report demonstrates core behavior. It is not the editing interface, user validation, or evidence of novelty.</p></html>'''


if __name__ == '__main__':
    out = Path(__file__).resolve().parents[2] / 'outputs' / 'cloud9-draft' / 'series-planner'
    out.mkdir(parents=True, exist_ok=True)
    workspace = build()
    (out / 'example-workspace.json').write_text(json.dumps(workspace, indent=2), encoding='utf-8')
    (out / 'review.html').write_text(render(workspace), encoding='utf-8')
    (out / 'checks.json').write_text(json.dumps({
        'kind': 'synthetic rule verification; not strategic or competitive validation',
        'revisions': [{'id': r['id'], 'label': r['label'], 'parent': r['parent'],
                       'checks': inspect(workspace, r['id']),
                       'changes_from_original': compare(workspace, 1, r['id'])}
                      for r in workspace['revisions']]}, indent=2), encoding='utf-8')
    print(out)
