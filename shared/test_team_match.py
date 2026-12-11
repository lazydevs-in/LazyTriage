import numpy as np

from shared.team_match import match_description, match_path_rules, route

RULES = [("src/*", "core"), ("src/auth/*", "auth")]
TEAMS, VECS = ["ui", "api"], np.array([[1.0, 0.0], [0.0, 1.0]])


def test_last_matching_rule_wins():
    assert match_path_rules("login fails in src/auth/login.py", RULES) == "auth"
    assert match_path_rules("crash in src/db/pool.py", RULES) == "core"


def test_no_path_no_team():
    assert match_path_rules("login is broken", RULES) is None


def test_description_respects_min_score():
    assert match_description(np.array([0.8, 0.6]), VECS, TEAMS, 0.5) == ("ui", 0.8)
    assert match_description(np.array([0.8, 0.6]), VECS, TEAMS, 0.9) == (None, 0.8)


def test_route_order_and_empty_teams():
    assert route("see src/auth/x.py", np.array([1.0, 0.0]), RULES, TEAMS, VECS, 0.5) == ("auth", 1.0, "path rule")
    assert route("no path here", np.array([1.0, 0.0]), RULES, [], np.empty((0, 2)), 0.5) == (None, 0.0, "no teams")