import unittest
from copy import deepcopy
from unittest.mock import patch

from series_planner import edit_action, fork, inspect
from test_series_planner import sample
from impact_audit import impact_delta


class ImpactDeltaChecks(unittest.TestCase):
    def conflicted(self):
        return edit_action(sample(),1,1,7,'c20','Use G3 champion earlier')

    def test_new_conflict_names_target_and_source(self):
        result = impact_delta(self.conflicted(),1,2)
        self.assertEqual(len(result['introduced']),1)
        self.assertEqual(result['introduced'][0]['target']['game'],3)
        self.assertEqual(result['introduced'][0]['sources'][0]['game'],1)
        self.assertEqual(result['resolved'],[])
        self.assertFalse(result['ready'])

    def test_restoring_choice_resolves_issue_without_losing_revision(self):
        w = edit_action(self.conflicted(),2,1,7,'c0','Restore original')
        result = impact_delta(w,2,3)
        self.assertEqual(len(result['resolved']),1)
        self.assertEqual(result['introduced'],[])
        self.assertTrue(result['ready'])
        self.assertEqual(inspect(w,2)['conflict_count'],1)

    def test_same_revision_keeps_existing_issue(self):
        result = impact_delta(self.conflicted(),2,2)
        self.assertEqual(len(result['unchanged']),1)
        self.assertEqual(result['introduced'],[])
        self.assertEqual(result['resolved'],[])
        self.assertEqual(result['changed_causes'],[])

    def test_moving_source_is_not_reported_as_resolved(self):
        w = edit_action(self.conflicted(),2,1,7,'c0','Remove first source')
        w = edit_action(w,3,2,7,'c20','Move source to G2')
        result = impact_delta(w,2,4)
        self.assertEqual(result['introduced'],[])
        self.assertEqual(result['resolved'],[])
        self.assertEqual(len(result['changed_causes']),1)
        changed = result['changed_causes'][0]
        self.assertEqual(changed['before']['sources'][0]['game'],1)
        self.assertEqual(changed['after']['sources'][0]['game'],2)
        self.assertEqual(changed['after']['target']['game'],3)
        self.assertFalse(result['ready'])

    def test_incomplete_plan_is_not_ready_even_without_conflicts(self):
        w = sample(); games = deepcopy(w['revisions'][0]['games']); games[0]['actions'] = []
        w = fork(w,1,'Incomplete early game',games)
        result = impact_delta(w,1,2)
        self.assertFalse(result['ready'])
        self.assertEqual(result['pending_games'],[1,2,3])
        self.assertEqual(result['introduced'],[])

    def test_additional_source_is_a_changed_cause_and_retains_new_issue(self):
        w = edit_action(self.conflicted(),2,2,7,'c20','Second earlier source')
        result = impact_delta(w,2,3)
        self.assertEqual(len(result['introduced']),1)  # G2 now also conflicts with G1.
        self.assertEqual(len(result['changed_causes']),1)  # G3 has two sources.
        self.assertEqual(len(result['changed_causes'][0]['after']['sources']),2)

    def test_source_order_does_not_change_an_issue(self):
        w = edit_action(self.conflicted(),2,2,7,'c20','Second earlier source')
        before = inspect(w,3); after = deepcopy(before)
        after['games'][2]['conflicts'][0]['sources'].reverse()
        with patch('impact_audit.inspect',side_effect=[before,after]):
            result = impact_delta(w,3,3)
        self.assertEqual(result['changed_causes'],[])
        self.assertEqual(len(result['unchanged']),2)


if __name__ == '__main__': unittest.main(verbosity=2)
