import json

import pytest

from app.config import ROOT
from app.ml import load_classifier, load_models
from app.models import EMBED_DIM

MODELS = ROOT / "models"


def test_version_mismatch_refuses_before_unpickling(tmp_path):
    meta = {"version": "v1", "classes": ["bug"], "threshold": 0.5, "sklearn": "0.0.1"}
    (tmp_path / "type_v1.json").write_text(json.dumps(meta))
    with pytest.raises(RuntimeError, match="scikit-learn 0.0.1"):
        load_classifier(tmp_path, "type")


@pytest.mark.skipif(not (MODELS / "type_v1.joblib").is_file(), reason="trained models not in models/")
def test_real_models_load_and_predict():
    m = load_models(MODELS)
    for clf in (m.type_clf, m.severity_clf):
        probs = clf.pipeline.predict_proba(["app crashes when I click save"])[0]
        assert len(probs) == len(clf.classes)
        assert abs(probs.sum() - 1) < 1e-6
    assert m.embedder.encode(["app crashes"]).shape == (1, EMBED_DIM)