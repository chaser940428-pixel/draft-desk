import json
import random
import unittest
from copy import deepcopy

from draft_protocol import ORDER, replay
from series_planner import new_workspace, edit_action, fork, inspect, compare, check_games, validate_workspace


def sample():
    catalog = {f'c{i}': f'Champion {i}' for i in range(60)}
    games = []
    for g in range(3):
        picks = iter(f'c{i}' for i in range(g * 10, (g + 1) * 10))
        games.append({'first_pick': 'a' if g % 2 == 0 else 'b',
                      'actions': [next(picks) if k == 'pick' else None for k, _, _ in ORDER]})
    return new_workspace(['a', 'b'], catalog, games)


class SeriesPlannerChecks(unittest.TestCase):
    def test_edit_preserves_original_and_reports_exact_downstream_source(self):
        old = sample(); frozen = deepcopy(old)
        changed = edit_action(old, 1, 1, 7, 'c20', 'Use G3 champion earlier')
        self.assertEqual(old, frozen)
        self.assertTrue(inspect(changed, 1)['ready'])
        result = inspect(changed, 2)
        self.assertEqual(result['conflict_count'], 1)
        issue = result['games'][2]['conflicts'][0]
        self.assertEqual((issue['target']['game'], issue['target']['action']), (3, 7))
        self.assertEqual((issue['sources'][0]['game'], issue['sources'][0]['action']), (1, 7))
        self.assertEqual(compare(changed, 1, 2)[0]['action'], 7)

    def test_siblings_are_alternatives_not_a_union_of_picks(self):
        w = edit_action(sample(), 1, 1, 7, 'c40', 'Branch A')
        w = edit_action(w, 1, 2, 7, 'c40', 'Branch B')
        self.assertTrue(inspect(w, 2)['ready'])
        self.assertTrue(inspect(w, 3)['ready'])
        self.assertEqual(w['revisions'][1]['parent'], w['revisions'][2]['parent'])

    def test_revert_frees_champion_without_destroying_conflicted_revision(self):
        w = edit_action(sample(), 1, 1, 7, 'c20', 'Conflict')
        w = edit_action(w, 2, 1, 7, 'c0', 'Restore original pick')
        self.assertFalse(inspect(w, 2)['ready'])
        self.assertTrue(inspect(w, 3)['ready'])
        self.assertEqual(compare(w, 1, 3), [])

    def test_ban_does_not_consume_future_champion(self):
        w = edit_action(sample(), 1, 1, 1, 'c20', 'Ban now, pick later')
        self.assertTrue(inspect(w, 2)['ready'])

    def test_banning_an_already_fearless_locked_champion_is_flagged(self):
        w = edit_action(sample(), 1, 2, 1, 'c0', 'Redundant ban')
        issue = inspect(w, 2)['games'][1]['conflicts'][0]
        self.assertEqual(issue['code'], 'picked-in-earlier-game')
        self.assertEqual(issue['target']['kind'], 'ban')

    def test_duplicate_and_missing_pick_do_not_become_valid(self):
        w = edit_action(sample(), 1, 1, 8, 'c0', 'Duplicate')
        r = inspect(w, 2)
        self.assertEqual(r['games'][0]['conflicts'][0]['code'], 'already-used-this-game')
        self.assertEqual(r['games'][1]['status'], 'conditional')
        w = edit_action(sample(), 1, 1, 7, None, 'Missing pick')
        self.assertEqual(inspect(w, 2)['games'][0]['conflicts'][0]['code'], 'missing-pick')

    def test_incomplete_earlier_game_cannot_certify_future_plan(self):
        w = sample(); games = deepcopy(w['revisions'][0]['games']); games[0]['actions'] = []
        w = fork(w, 1, 'Partial early game', games)
        result = inspect(w, 2)
        self.assertEqual([g['status'] for g in result['games']], ['incomplete', 'conditional', 'conditional'])
        self.assertFalse(result['ready'])

    def test_unknown_catalog_entry_and_bad_revision_graph_rejected(self):
        with self.assertRaises(ValueError):
            edit_action(sample(), 1, 1, 7, 'unknown', 'Invalid champion')
        w = sample(); w['revisions'][0]['parent'] = 1
        with self.assertRaises(ValueError): validate_workspace(w)
        with self.assertRaises(ValueError):
            edit_action(sample(), 1, 1, 0, 'c0', 'Invalid action')
        with self.assertRaises(ValueError): inspect(sample(), 999)

    def test_export_import_preserves_branches_and_diagnostics(self):
        w = edit_action(sample(), 1, 1, 7, 'c20', 'Conflict')
        restored = json.loads(json.dumps(w))
        self.assertEqual(inspect(restored, 2), inspect(w, 2))
        self.assertEqual(compare(restored, 1, 2), compare(w, 1, 2))

    def test_absent_action_differs_from_passed_ban(self):
        w = sample(); games = [{'first_pick': 'a', 'actions': []}]
        w = fork(w, 1, 'Empty', games)
        w = edit_action(w, 2, 1, 1, None, 'Passed ban')
        diff = compare(w, 2, 3)
        self.assertFalse(diff[0]['before']['present'])
        self.assertTrue(diff[0]['after']['present'])

    def test_rule_results_agree_with_existing_sequential_replay(self):
        rng = random.Random(20261205)
        catalog = {f'c{i}': f'C{i}' for i in range(60)}
        for mode in ('standard', 'full-fearless'):
            for _ in range(80):
                prior, games, expected = set(), [], True
                for _ in range(3):
                    first = rng.choice(['a', 'b'])
                    used, actions = set(), []
                    for kind, _, _ in ORDER:
                        available = sorted(set(catalog) - used - (prior if mode == 'full-fearless' else set()))
                        c = rng.choice(available) if kind == 'pick' or rng.random() < .3 else None
                        actions.append(c)
                        if c is not None: used.add(c)
                    games.append({'first_pick': first, 'actions': actions})
                    team_order = [first, 'b' if first == 'a' else 'a']
                    converted = [{'kind': k, 'team': team_order[t], 'champion': c}
                                 for c, (k, t, _) in zip(actions, ORDER)]
                    try:
                        replay(converted, first, {'a': 'A', 'b': 'B'}, catalog,
                               {t: prior if mode == 'full-fearless' else set() for t in ['a', 'b']})
                    except ValueError:
                        expected = False
                    prior |= {c for c, (k, _, _) in zip(actions, ORDER) if k == 'pick'}
                self.assertEqual(check_games(games, ['a', 'b'], catalog, mode)['ready'], expected)
                self.assertTrue(expected)
                # Force one duplicate; it must be found rather than silently fixed.
                games[rng.randrange(3)]['actions'][7] = games[0]['actions'][6]
                # Same-game duplicate is guaranteed in this additional mutation.
                games[0]['actions'][7] = games[0]['actions'][6]
                self.assertFalse(check_games(games, ['a', 'b'], catalog, mode)['ready'])


if __name__ == '__main__':
    unittest.main(verbosity=2)
