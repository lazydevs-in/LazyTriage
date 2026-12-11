import json
from dataclasses import dataclass

import joblib
import sklearn
from sentence_transformers import SentenceTransformer

from app.models import EMBED_DIM


@dataclass(frozen=True)
class Classifier:
    pipeline: object
    classes: list
    threshold: float
    version: str


@dataclass(frozen=True)
class Models:
    type_clf: Classifier
    severity_clf: Classifier
    embedder: SentenceTransformer
    duplicates: dict
    teams: dict


def _read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def load_classifier(models_dir, task):
    meta = _read_json(models_dir / f"{task}_v1.json")
    if meta["sklearn"] != sklearn.__version__:
        raise RuntimeError(
            f"{task} model was trained with scikit-learn {meta['sklearn']} but {sklearn.__version__} is installed; "
            "install the same version or retrain"
        )
    pipeline = joblib.load(models_dir / f"{task}_v1.joblib")
    if list(pipeline.classes_) != meta["classes"]:
        raise RuntimeError(f"{task} model classes {list(pipeline.classes_)} don't match {task}_v1.json {meta['classes']}")
    threshold = meta["threshold"]
    if not (isinstance(threshold, float) and 0 < threshold < 1):
        raise RuntimeError(f"{task}_v1.json threshold must be a number between 0 and 1, got {threshold!r}")
    return Classifier(pipeline, meta["classes"], threshold, meta["version"])


def load_embedder(name):

    embedder = SentenceTransformer(name)
    dim = embedder.get_embedding_dimension()
    if dim != EMBED_DIM:
        raise RuntimeError(f"{name} makes {dim}-dim embeddings but issues.embedding is vector({EMBED_DIM})")
    return embedder


def load_models(models_dir):
    duplicates = _read_json(models_dir / "duplicates_v1.json")
    return Models(
        type_clf=load_classifier(models_dir, "type"),
        severity_clf=load_classifier(models_dir, "severity"),
        embedder=load_embedder(duplicates["embedding_model"]),
        duplicates=duplicates,
        teams=_read_json(models_dir / "teams_v1.json"),
    )