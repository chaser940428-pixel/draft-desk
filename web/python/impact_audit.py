"""Explain which rule conflicts changed between two immutable plans."""
from series_planner import inspect


LOCATION = ("game", "action", "team", "kind", "champion")


def _identity(issue):
    return (issue["code"],) + tuple(issue["target"][f] for f in LOCATION)


def _causes(issue):
    return frozenset(tuple(source[f] for f in LOCATION)
                     for source in issue["sources"])


def _issues(report):
    return {_identity(issue): issue
            for game in report["games"] for issue in game["conflicts"]}


def impact_delta(workspace, reference_id, current_id):
    """Compare issue identity separately from its set of earlier causes.

    A different source does not mean the conflict is fixed. Likewise, the
    absence of conflicts does not certify an unfinished series plan.
    """
    reference = inspect(workspace, reference_id)
    current = inspect(workspace, current_id)
    before, after = _issues(reference), _issues(current)
    introduced, unchanged, changed_causes = [], [], []
    for key, issue in after.items():
        if key not in before:
            introduced.append(issue)
        elif _causes(before[key]) != _causes(issue):
            changed_causes.append({"before": before[key], "after": issue})
        else:
            unchanged.append(issue)
    resolved = [issue for key, issue in before.items() if key not in after]
    return {"introduced": introduced, "resolved": resolved,
            "unchanged": unchanged, "changed_causes": changed_causes,
            "ready": current["ready"],
            "pending_games": [game["game"] for game in current["games"]
                              if not game["complete"] or game["upstream_pending"]]}
