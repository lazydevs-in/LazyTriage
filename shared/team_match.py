import fnmatch
import re

_PATH = re.compile(r"[\w.-]+(?:/[\w.-]+)+")


def match_path_rules(text, rules):
    """rules: [(glob, team), ...] in CODEOWNERS order; like CODEOWNERS, the last matching rule wins."""
    paths = _PATH.findall(text)
    team = None
    for pattern, owner in rules:
        # shortcut: fnmatch's * also crosses "/" (CODEOWNERS' doesn't); fine for simple rules, use pathspec if rules get complex
        if any(fnmatch.fnmatch(p, pattern) for p in paths):
            team = owner
    return team


def match_description(issue_vec, team_vecs, teams, min_score):
    """Vectors are normalised MiniLM embeddings, so the dot product is the cosine similarity."""
    scores = team_vecs @ issue_vec
    best = int(scores.argmax())
    return (teams[best] if scores[best] >= min_score else None), float(scores[best])


def route(text, issue_vec, rules, teams, team_vecs, min_score):
    team = match_path_rules(text, rules)
    if team:
        return team, 1.0, "path rule"
    if not teams:
        return None, 0.0, "no teams"
    team, score = match_description(issue_vec, team_vecs, teams, min_score)
    return team, score, "description"