from dataclasses import dataclass

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sqlalchemy import select

from app.models import Issue


@dataclass(frozen=True)
class Duplicate:
    number: int
    title: str
    score: float


def nearest_older(session, repo, number, created_at, embedding, limit):
    distance = Issue.embedding.cosine_distance(embedding).label("distance")
    query = (
        select(Issue.number, Issue.title, Issue.text, distance)
        .where(Issue.repo == repo, Issue.created_at < created_at, Issue.number != number)
        .order_by(distance)
        .limit(limit)
    )
    return session.execute(query).all()


def keyword_similarity(session, repo, text, candidate_texts, tfidf_cfg):
    corpus = session.scalars(select(Issue.text).where(Issue.repo == repo)).all()
    vectorizer = TfidfVectorizer(
        min_df=tfidf_cfg["min_df"], max_features=tfidf_cfg["max_features"], sublinear_tf=tfidf_cfg["sublinear_tf"]
    )
    try:
        vectorizer.fit([*corpus, text])
    except ValueError:
        return None
    query_vec = vectorizer.transform([text])
    candidate_vecs = vectorizer.transform(candidate_texts)
    return (candidate_vecs @ query_vec.T).toarray().ravel()


def find_duplicates(session, repo, number, text, embedding, created_at, cfg, threshold):
    if not text:
        return []
    rows = nearest_older(session, repo, number, created_at, embedding, cfg["candidates"])
    if not rows:
        return []
    dense = 1 - np.array([r.distance for r in rows])
    sparse = keyword_similarity(session, repo, text, [r.text for r in rows], cfg["tfidf"])
    scores = dense if sparse is None else cfg["w"] * dense + (1 - cfg["w"]) * sparse
    ranked = sorted(zip(rows, scores), key=lambda pair: pair[1], reverse=True)
    return [Duplicate(r.number, r.title, float(s)) for r, s in ranked if s >= threshold][: cfg["show_top"]]