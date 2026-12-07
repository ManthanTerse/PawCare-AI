"""
Form-based prediction service.

How Flask uses the trained model:
    1. `notebooks/ml_model.ipynb` trains the model and saves
       `models/disease_model.joblib` + `models/model_metadata.json`.
    2. The first time a prediction is requested, `get_disease_predictor()` loads
       both files ONCE and keeps them in memory (no training in Flask).
    3. Every later request reuses the same loaded model.
"""

import json
from pathlib import Path

import joblib
import numpy as np

from . import feature_engineering as fe

MODELS_DIR = Path(__file__).resolve().parents[3] / "models"
MODEL_FILE = MODELS_DIR / "disease_model.joblib"
METADATA_FILE = MODELS_DIR / "model_metadata.json"

_cached_predictor = None


class ModelNotReadyError(Exception):
    """Raised when the saved model files are missing."""


class DiseasePredictor:
    """Wraps the saved scikit-learn pipeline and its metadata."""

    def __init__(self, model_file, metadata_file):
        self.pipeline = joblib.load(model_file)
        with open(metadata_file, encoding="utf-8") as handle:
            self.metadata = json.load(handle)

    def medicine_for(self, disease, species=None):
        """
        Medicine guide from the CSV, or None.

        With a species we ONLY use that species' guide (a cat dose must never be shown for a dog).
        Image labels may use an older spelling (e.g. 'Parvovirus') -> also try the merged CSV name.
        """
        merged_name = fe.DISEASE_SPELLING_FIXES.get(disease, disease)
        if species:
            per_species = self.metadata.get("medicine_by_species_disease", {})
            return per_species.get(f"{species}|{disease}") or per_species.get(f"{species}|{merged_name}")
        by_disease = self.metadata["medicine_by_disease"]
        return by_disease.get(disease) or by_disease.get(merged_name)

    def predict_top_diseases(self, form_values, top_k=5):
        """
        Return the `top_k` most probable diseases, highest first.

        Each item: {"disease": str, "probability": float (0-100), "medicine": str | None}
        """
        input_row = fe.build_single_input(form_values, self.metadata["symptoms"])
        input_row = input_row[self.metadata["feature_columns"]]
        probabilities = self.pipeline.predict_proba(input_row)[0]
        classes = np.asarray(self.pipeline.classes_)
        if classes.dtype.kind in "iu":  # model trained on encoded labels -> map back to names
            classes = np.asarray(self.metadata["labels"])[classes]
        species = form_values["species"]

        # Only keep diseases the dataset contains for this species, then re-scale to 100 %
        allowed = set(self.metadata.get("diseases_by_species", {}).get(species, classes))
        mask = np.array([str(label) in allowed for label in classes])
        probabilities = np.where(mask, probabilities, 0.0)
        if probabilities.sum() <= 0:  # model gave this species 0 % everywhere -> equal chances
            probabilities = mask.astype(float)
        probabilities = probabilities / probabilities.sum()

        best_indexes = [i for i in np.argsort(probabilities)[::-1] if mask[i]][:top_k]
        return [
            {
                "disease": str(classes[index]),
                "probability": round(float(probabilities[index]) * 100, 2),
                "medicine": self.medicine_for(str(classes[index]), species),
            }
            for index in best_indexes
        ]


def get_disease_predictor():
    """Load the model once and reuse it (simple module-level cache)."""
    global _cached_predictor
    if _cached_predictor is None:
        if not MODEL_FILE.exists() or not METADATA_FILE.exists():
            raise ModelNotReadyError(
                "The disease prediction model is missing. Run notebooks/ml_model.ipynb to create "
                "models/disease_model.joblib and models/model_metadata.json.")
        _cached_predictor = DiseasePredictor(MODEL_FILE, METADATA_FILE)
    return _cached_predictor
