from dataclasses import dataclass

import numpy as np

from shared.clean_text import clean_text
from shared.team_match import route


@dataclass(frozen=True)
class Prediction:
    label: str
    confidence: float
    confident: bool


@dataclass(frozen=True)
class Triage:
    text: str
    embedding: np.ndarray
    type: Prediction
    severity: Prediction
    team: str | None
    team_score: float
    team_reason: str


def classify(clf, text):
    probs = clf.pipeline.predict_proba([text])[0]
    best = int(probs.argmax())
    confidence = float(probs[best])
    return Prediction(clf.classes[best], confidence, bool(text) and confidence >= clf.threshold)


def embed(embedder, texts):
    return embedder.encode(texts, normalize_embeddings=True)


def triage(models, title, body, settings):
    text = clean_text(title, body)
    vec = embed(models.embedder, [text])[0]
    teams = list(settings.teams)
    team_vecs = embed(models.embedder, [settings.teams[t] for t in teams]) if teams else None
    team, score, reason = route(f"{title}\n{body}", vec, settings.path_rules, teams, team_vecs, settings.team_min_score)
    return Triage(
        text=text,
        embedding=vec,
        type=classify(models.type_clf, text),
        severity=classify(models.severity_clf, text),
        team=team,
        team_score=score,
        team_reason=reason,
    )