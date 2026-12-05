"""Immutable series plans and explainable rule checks; no strategy scores.

An action is a champion ID (or None for a passed ban). Kind and acting team
come from the tournament sequence, independently of map side.
"""
from copy import deepcopy
import argparse
import json
from pathlib import Path

from draft_protocol import ORDER


def check_games(games, teams, champions, mode):
    if mode not in ('full-fearless', 'standard'):
        raise ValueError('Unknown rules profile.')
    if (not isinstance(teams, list) or len(teams) != 2
            or any(not isinstance(t, str) or not t for t in teams)
            or len(set(teams)) != 2):
        raise ValueError('Two distinct team IDs are required.')
    if not isinstance(champions, dict) or not champions or any(
            not isinstance(c, str) or not c or not isinstance(n, str)
            for c, n in champions.items()):
        raise ValueError('Provide a champion ID/name catalog.')
    if not isinstance(games, list) or not 1 <= len(games) <= 5:
        raise ValueError('A plan contains one to five games.')
    prior = {}
    upstream_pending = False
    reports = []
    for number, game in enumerate(games, 1):
        if not isinstance(game, dict) or game.get('first_pick') not in teams:
            raise ValueError('Every game needs a valid first-pick team.')
        actions = game.get('actions')
        if not isinstance(actions, list) or len(actions) > 20:
            raise ValueError('A game contains at most twenty actions.')
        for c in actions:
            if c is not None and (not isinstance(c, str) or c not in champions):
                raise ValueError('An action contains an unknown champion.')
        team_order = [game['first_pick'], next(t for t in teams if t != game['first_pick'])]
        seen, picks, conflicts = {}, {}, []
        for index, c in enumerate(actions):
            kind, actor, _ = ORDER[index]
            here = {'game': number, 'action': index + 1,
                    'team': team_order[actor], 'kind': kind, 'champion': c}
            if c is None:
                if kind == 'pick':
                    conflicts.append({'code': 'missing-pick', 'target': here, 'sources': []})
                continue
            if c in seen:
                conflicts.append({'code': 'already-used-this-game',
                                  'target': here, 'sources': [seen[c]]})
            if mode == 'full-fearless' and c in prior:
                conflicts.append({'code': 'picked-in-earlier-game',
                                  'target': here, 'sources': deepcopy(prior[c])})
            seen.setdefault(c, here)
            if kind == 'pick':
                picks.setdefault(c, []).append(here)
        complete = len(actions) == 20
        # Recorded illegal intents are retained as diagnostic dependencies.
        # They never establish a legal continuation: descendants stay conditional.
        status = ('conflict' if conflicts else 'conditional' if upstream_pending
                  else 'complete' if complete else 'incomplete')
        reports.append({'game': number, 'status': status, 'complete': complete,
                        'upstream_pending': upstream_pending, 'conflicts': conflicts})
        upstream_pending |= bool(conflicts) or not complete
        for c, sources in picks.items():
            prior.setdefault(c, []).extend(sources)
    return {'games': reports,
            'conflict_count': sum(len(g['conflicts']) for g in reports),
            'ready': not upstream_pending}


def new_workspace(teams, champions, games, mode='full-fearless', label='Original'):
    workspace = {'schema_version': 1, 'teams': deepcopy(teams),
                 'champions': deepcopy(champions), 'mode': mode,
                 'revisions': [{'id': 1, 'parent': None, 'label': label,
                                'games': deepcopy(games)}]}
    validate_workspace(workspace)
    return workspace


def validate_workspace(workspace):
    if not isinstance(workspace, dict) or workspace.get('schema_version') != 1:
        raise ValueError('Unsupported workspace format.')
    revisions = workspace.get('revisions')
    if not isinstance(revisions, list) or not revisions:
        raise ValueError('A workspace needs a revision.')
    seen = set()
    for position, r in enumerate(revisions):
        if not isinstance(r, dict):
            raise ValueError('Invalid revision.')
        rid = r.get('id')
        if type(rid) is not int or rid <= 0 or rid in seen:
            raise ValueError('Revision IDs must be unique positive integers.')
        if (position == 0 and r.get('parent') is not None) or (
                position > 0 and (type(r.get('parent')) is not int or r['parent'] not in seen)):
            raise ValueError('Revisions must reference an earlier parent.')
        if not isinstance(r.get('label'), str) or not r['label'].strip():
            raise ValueError('A revision needs a label.')
        check_games(r.get('games'), workspace.get('teams'),
                    workspace.get('champions'), workspace.get('mode'))
        seen.add(rid)
    return workspace


def revision(workspace, rid):
    if type(rid) is not int:
        raise ValueError('Unknown revision.')
    for r in workspace['revisions']:
        if r['id'] == rid:
            return r
    raise ValueError('Unknown revision.')


def fork(workspace, source_id, label, games=None):
    """Return a NEW workspace. Parent and sibling snapshots never change."""
    validate_workspace(workspace)
    source = revision(workspace, source_id)
    result = deepcopy(workspace)
    result['revisions'].append({'id': max(r['id'] for r in result['revisions']) + 1,
        'parent': source_id, 'label': label,
        'games': deepcopy(source['games'] if games is None else games)})
    validate_workspace(result)
    return result


def edit_action(workspace, source_id, game_number, action_number, champion, label):
    """Edit an existing action or append the next action, retaining later plans."""
    validate_workspace(workspace)
    games = deepcopy(revision(workspace, source_id)['games'])
    if type(game_number) is not int or not 1 <= game_number <= len(games):
        raise ValueError('Unknown game.')
    actions = games[game_number - 1]['actions']
    if type(action_number) is not int or not 1 <= action_number <= min(20, len(actions) + 1):
        raise ValueError('Edit an existing action or append the next action.')
    if action_number == len(actions) + 1:
        actions.append(champion)
    else:
        actions[action_number - 1] = champion
    return fork(workspace, source_id, label, games)


def inspect(workspace, rid):
    validate_workspace(workspace)
    r = revision(workspace, rid)
    return check_games(r['games'], workspace['teams'], workspace['champions'], workspace['mode'])


def compare(workspace, left_id, right_id):
    validate_workspace(workspace)
    left = revision(workspace, left_id)['games']
    right = revision(workspace, right_id)['games']
    changes = []
    for i in range(max(len(left), len(right))):
        a = left[i] if i < len(left) else None
        b = right[i] if i < len(right) else None
        if a is None or b is None:
            changes.append({'game': i + 1, 'field': 'game', 'before': a, 'after': b})
            continue
        if a['first_pick'] != b['first_pick']:
            changes.append({'game': i + 1, 'field': 'first_pick',
                            'before': a['first_pick'], 'after': b['first_pick']})
        for j in range(max(len(a['actions']), len(b['actions']))):
            # An absent action differs from a deliberately passed ban.
            old = {'present': j < len(a['actions']), 'champion': a['actions'][j] if j < len(a['actions']) else None}
            new = {'present': j < len(b['actions']), 'champion': b['actions'][j] if j < len(b['actions']) else None}
            if old != new:
                changes.append({'game': i + 1, 'action': j + 1,
                                'field': 'action', 'before': old, 'after': new})
    return deepcopy(changes)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('workspace', type=Path)
    parser.add_argument('--revision', type=int, default=1)
    args = parser.parse_args()
    print(json.dumps(inspect(json.loads(args.workspace.read_text(encoding='utf-8')),
                             args.revision), indent=2))
