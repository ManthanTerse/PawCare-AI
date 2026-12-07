"""
Image-based diagnosis service (TensorFlow / Keras CNN).

The CNN is trained in `notebooks/cnn_model.ipynb` and saved as
`models/animal_disease_cnn.keras` (older versions: `animal_disease_cnn.h5`). TensorFlow is imported only when the first
image is diagnosed, so the website starts fast. The model is then cached.
"""

import json
from pathlib import Path

import numpy as np
from PIL import Image, UnidentifiedImageError

MODELS_DIR = Path(__file__).resolve().parents[3] / "models"
CNN_MODEL_FILE = MODELS_DIR / "animal_disease_cnn.keras"   # v3 ensemble (native Keras format)
LEGACY_CNN_MODEL_FILE = MODELS_DIR / "animal_disease_cnn.h5"
CNN_METADATA_FILE = MODELS_DIR / "cnn_metadata.json"

_cached_classifier = None


class CnnNotReadyError(Exception):
    """Raised when the CNN model files are missing."""


class InvalidImageError(Exception):
    """Raised when the uploaded file is not a readable image."""


def load_rgb_image(file_path_or_stream):
    """Open an image and convert it to RGB. Raises InvalidImageError if unreadable."""
    try:
        image = Image.open(file_path_or_stream)
        image.verify()  # detects broken / fake image files
        if hasattr(file_path_or_stream, "seek"):
            file_path_or_stream.seek(0)
        return Image.open(file_path_or_stream).convert("RGB")
    except (UnidentifiedImageError, OSError, SyntaxError) as error:
        raise InvalidImageError("The uploaded file is not a valid image.") from error


def species_from_label(label):
    """The dataset labels contain the species ('... in Dog', 'Feline ...')."""
    if label.endswith(" in Dog"):
        return "Dog"
    if label.endswith(" in Cat") or label.startswith("Feline"):
        return "Cat"
    return None


class ImageDiseaseClassifier:
    """Wraps the saved Keras CNN and its class names."""

    def __init__(self, model_file, metadata_file):
        from tensorflow import keras  # heavy import, done only once

        self.model = keras.models.load_model(model_file, compile=False)
        with open(metadata_file, encoding="utf-8") as handle:
            self.metadata = json.load(handle)
        self.class_names = self.metadata["class_names"]
        self.image_size = int(self.metadata["image_size"])

    def preprocess(self, rgb_image):
        """Resize like in training. Pixels stay 0-255 (rescaling is inside the model)."""
        resized = rgb_image.resize((self.image_size, self.image_size))
        return np.expand_dims(np.asarray(resized, dtype=np.float32), axis=0)

    def predict_top_diseases(self, rgb_image, top_k=3, species=None):
        """
        Return [{"disease", "probability" (0-100)}] sorted by probability.

        If the species (Cat/Dog) is known, only that species' classes are kept
        and the probabilities are re-scaled to 100 %.
        """
        image = self.preprocess(rgb_image)
        if self.metadata.get("tta_horizontal_flip"):
            # Test-time augmentation: average the prediction of the image and its mirror image
            batch = np.concatenate([image, image[:, :, ::-1, :]], axis=0)
            probabilities = self.model.predict(batch, verbose=0).mean(axis=0)
        else:
            probabilities = self.model.predict(image, verbose=0)[0]
        if species:
            mask = np.array([species_from_label(name) == species for name in self.class_names])
            if mask.any():
                probabilities = np.where(mask, probabilities, 0.0)
                probabilities = probabilities / probabilities.sum()
        best_indexes = np.argsort(probabilities)[::-1][:top_k]
        return [
            {"disease": self.class_names[i], "probability": round(float(probabilities[i]) * 100, 2)}
            for i in best_indexes
        ]


def get_image_classifier():
    """Load the CNN once and reuse it."""
    global _cached_classifier
    if _cached_classifier is None:
        model_file = CNN_MODEL_FILE if CNN_MODEL_FILE.exists() else LEGACY_CNN_MODEL_FILE
        if not model_file.exists() or not CNN_METADATA_FILE.exists():
            raise CnnNotReadyError(
                "The CNN model is missing. Run notebooks/cnn_model.ipynb to create "
                "models/animal_disease_cnn.keras and models/cnn_metadata.json.")
        _cached_classifier = ImageDiseaseClassifier(model_file, CNN_METADATA_FILE)
    return _cached_classifier
