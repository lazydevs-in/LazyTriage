from types import SimpleNamespace

import numpy as np

from app.ml import Classifier
from app.predict import Prediction, classify, triage


class FakePipeline:
    def __init__(self, probs):
        self.probs = np.array([probs])

    def predict_proba(self, texts):
        return self.probs


class FakeEmbedder:
    def encode(self, texts, normalize_embeddings):
        return np.ones((len(texts), 3)) / np.sqrt(3)


def clf(probs, threshold):
    return Classifier(FakePipeline(probs), ["bug", "feature"], threshold, "v1")


def models():
    return SimpleNamespace(type_clf=clf([0.2, 0.8], 0.62), severity_clf=clf([0.6, 0.4], 0.74), embedder=FakeEmbedder())


def repo(teams, path_rules):
    return SimpleNamespace(teams=teams, path_rules=path_rules, team_min_score=0.4)


def test_classify_uses_the_models_own_threshold():
    assert classify(clf([0.2, 0.8], 0.62), "app crashes") == Prediction("feature", 0.8, True)
    assert classify(clf([0.2, 0.8], 0.90), "app crashes").confident is False


def test_empty_text_is_never_confident():
    assert classify(clf([0.01, 0.99], 0.62), "").confident is False


def test_path_rule_matches_raw_text_and_wins():
    t = triage(models(), "Broken button", "See src/UI/Button.tsx", repo({"api": "server errors"}, [["src/UI/*", "ui"]]))
    assert (t.team, t.team_reason) == ("ui", "path rule")
    assert t.type.label == "feature" and t.type.confident
    assert t.severity.confident is False
    assert t.embedding.shape == (3,)


def test_no_teams_configured():
    t = triage(models(), "Broken button", "nothing here", repo({}, []))
    assert (t.team, t.team_reason) == (None, "no teams")