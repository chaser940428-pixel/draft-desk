"""Shared planner service for the desktop server and browser Python runtime."""
from copy import deepcopy
import json
from pathlib import Path
from draft_protocol import ORDER
from series_planner import new_workspace, validate_workspace, revision, fork, edit_action, inspect, compare
from planner_review import build
from impact_audit import impact_delta

STATIC = Path(__file__).parent / 'planner-web'


class Planner:
    def __init__(self):
        self.catalog = json.loads((STATIC / 'champions.json').read_text(encoding='utf-8-sig'))

    def example(self):
        old = build()
        names = {name.replace('’', "'"): cid for cid, name in self.catalog['champions'].items()}
        mapping = {cid: names[name.replace('’', "'")] for cid, name in old['champions'].items()}
        result = deepcopy(old)
        result['champions'] = deepcopy(self.catalog['champions'])
        result['title'] = 'Example workspace · invented plans'
        for r in result['revisions']:
            for g in r['games']:
                g['actions'] = [mapping[c] if c is not None else None for c in g['actions']]
        return result

    def validate(self, w):
        if not isinstance(w, dict) or not isinstance(w.get('revisions'), list) or not 1 <= len(w['revisions']) <= 250:
            raise ValueError('A workspace supports 1–250 revisions. Export and start a new workspace if needed.')
        if not isinstance(w.get('title', ''), str) or len(w.get('title', '')) > 160:
            raise ValueError('Workspace title is too long.')
        for r in w['revisions']:
            if not isinstance(r, dict) or not isinstance(r.get('label'), str) or len(r['label']) > 120:
                raise ValueError('Revision names must be 1–120 characters.')
        validate_workspace(w)
        if w['champions'] != self.catalog['champions']:
            raise ValueError('This file uses a different champion catalog. Keep its original file; it has not been overwritten.')
        return w

    def view(self, w, rid, baseline):
        self.validate(w)
        selected = revision(w, rid)
        reference = revision(w, baseline)
        return {'workspace': w, 'selected': rid, 'baseline': baseline,
                'report': inspect(w, rid), 'baseline_report': inspect(w, baseline),
                'changes': compare(w, baseline, rid),
                'impact': impact_delta(w, baseline, rid),
                'revisions': [{'id': r['id'], 'parent': r['parent'], 'label': r['label'],
                               **inspect(w, r['id'])} for r in w['revisions']],
                'games': selected['games'], 'baseline_games': reference['games']}

    def handle(self, path, q):
        if path == '/api/new':
            teams = q.get('teams')
            if not isinstance(teams, list) or any(not isinstance(t, str) or len(t) > 60 for t in teams):
                raise ValueError('Use two team names, at most 60 characters each.')
            count = q.get('games')
            if type(count) is not int or not 1 <= count <= 5:
                raise ValueError('Choose one to five games.')
            w = new_workspace(teams, self.catalog['champions'],
                 [{'first_pick': teams[0], 'actions': []} for _ in range(count)],
                 mode=q.get('mode'), label='Original plan')
            w['title'] = q.get('title', 'Untitled series')
            return self.view(w, 1, 1)
        if path == '/api/example':
            return self.view(self.example(), 1, 1)
        w = self.validate(q.get('workspace'))
        rid = q.get('revision'); revision(w, rid)
        baseline = q.get('baseline', rid)
        if path == '/api/view':
            return self.view(w, rid, baseline)
        if path != '/api/change':
            raise ValueError('Unknown operation.')
        label = q.get('label', '')
        operation = q.get('operation')
        if operation == 'action':
            result = edit_action(w, rid, q.get('game'), q.get('action'), q.get('champion'), label)
        elif operation == 'fork':
            result = fork(w, rid, label)
        elif operation == 'first_pick':
            games = deepcopy(revision(w, rid)['games'])
            number = q.get('game')
            if type(number) is not int or not 1 <= number <= len(games):
                raise ValueError('Unknown game.')
            games[number - 1]['first_pick'] = q.get('first_pick')
            result = fork(w, rid, label, games)
        else:
            raise ValueError('Unknown change type.')
        return self.view(result, result['revisions'][-1]['id'], rid)
