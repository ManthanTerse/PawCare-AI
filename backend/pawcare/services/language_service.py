"""
Language service: everything about English / हिन्दी / मराठी in one place.

1. UI text      -> t("nav.home") reads frontend/translations/<lang>.json
2. Dataset text -> term("symptoms", "Fever") reads data/translations/symptoms_<lang>.json
3. Formatting   -> format_date() / format_number() use the Babel library (CLDR locale rules)
4. Chatbot      -> detect_language("मला मदत हवी") uses the NLTK + TensorFlow model
                   trained in notebooks/language_model.ipynb

The chosen language is stored in the Flask session (and in User.preferred_language).
"""

import json
import re
from functools import lru_cache

from babel.dates import format_datetime
from babel.numbers import format_decimal
from flask import current_app, has_request_context, session
from markupsafe import escape
from nltk.tokenize import wordpunct_tokenize

from ..config import FRONTEND_DIR, PROJECT_ROOT

LANGUAGES = {"en": "English", "hi": "हिन्दी", "mr": "मराठी"}
DEFAULT_LANGUAGE = "en"
SPEECH_CODES = {"en": "en-IN", "hi": "hi-IN", "mr": "mr-IN"}
LLM_LANGUAGE_NAMES = {"en": "English", "hi": "Hindi (Devanagari script)", "mr": "Marathi (Devanagari script)"}

TRANSLATIONS_DIR = FRONTEND_DIR / "translations"
TERMS_DIR = PROJECT_ROOT / "data" / "translations"
LANGUAGE_MODEL_FILE = PROJECT_ROOT / "models" / "language_detector.keras"
LANGUAGE_METADATA_FILE = PROJECT_ROOT / "models" / "language_metadata.json"


# ---------------------------------------------------------------- 1. UI text
@lru_cache(maxsize=None)
def load_translations(language):
    """Read one translation file once and keep it in memory."""
    with open(TRANSLATIONS_DIR / f"{language}.json", encoding="utf-8") as handle:
        return json.load(handle)


def get_language():
    """Language of the current request (session value, default English)."""
    if has_request_context():
        language = session.get("lang")
        if language in LANGUAGES:
            return language
    return DEFAULT_LANGUAGE


def t(key, in_language=None, **values):
    """
    Translate a key, e.g. t("dashboard.hello", name="Asha").

    Missing in the chosen language -> English text + a warning in the log.
    Missing everywhere              -> the key itself (the page never crashes).
    """
    language = in_language if in_language in LANGUAGES else get_language()
    text = load_translations(language).get(key)
    if text is None:
        if has_request_context():
            current_app.logger.warning("Missing translation '%s' for language '%s'", key, language)
        text = load_translations(DEFAULT_LANGUAGE).get(key, key)
    return text % values if values else text


class LazyText:
    """
    Text that is translated only when it is shown.

    Forms are defined once at import time, but the language is only known
    during a request - so labels/messages use lazy_t("form.email").
    """

    def __init__(self, key):
        self.key = key

    def __str__(self):
        return t(self.key)

    def __html__(self):
        return str(escape(str(self)))

    def __mod__(self, values):  # WTForms does message % {"min": 2, "max": 120}
        return str(self) % values

    def __eq__(self, other):
        return str(self) == str(other)

    def __hash__(self):
        return hash(self.key)


def lazy_t(key):
    return LazyText(key)


def js_strings(language=None):
    """All "js.*" texts, given to JavaScript through a JSON <script> tag."""
    return {key[3:]: t(key, language) for key in load_translations(DEFAULT_LANGUAGE) if key.startswith("js.")}


# ----------------------------------------------------------- 2. Dataset text
@lru_cache(maxsize=None)
def load_terms(kind, language):
    """data/translations/<kind>_<language>.json -> {"English": "translation"}."""
    path = TERMS_DIR / f"{kind}_{language}.json"
    if not path.exists():
        return {}
    with open(path, encoding="utf-8") as handle:
        return json.load(handle).get("translations", {})


def term(kind, english_value, language=None):
    """Translate a dataset term for display. Unknown or 'needs review' terms stay English."""
    language = language or get_language()
    if not english_value or language == DEFAULT_LANGUAGE:
        return english_value
    return load_terms(kind, language).get(english_value, english_value)


def has_translation(kind, english_value, language=None):
    language = language or get_language()
    return language != DEFAULT_LANGUAGE and english_value in load_terms(kind, language)


# ------------------------------------------------------------- 3. Formatting
def format_date(value, pattern="d MMM y, HH:mm", language=None):
    """Dates with month names in the chosen language (Babel / CLDR)."""
    return format_datetime(value, pattern, locale=language or get_language()) if value else ""


def format_number(value, decimals=1, language=None):
    """Numbers in the locale style (CLDR rules for en / hi / mr: digit grouping and decimal sign)."""
    if value is None:
        return ""
    pattern = "#,##0." + "0" * decimals if decimals else "#,##0"
    return format_decimal(value, format=pattern, locale=language or get_language())


# ---------------------------------------------- 4. Chatbot language detection
DEVANAGARI_LETTERS = re.compile(r"[\u0900-\u097F]")


def clean_text(text):
    """
    Same preprocessing as in notebooks/language_model.ipynb:
    NLTK tokenizer -> keep word tokens -> lower-case -> join with spaces.
    """
    tokens = [token.lower() for token in wordpunct_tokenize(str(text)) if any(ch.isalpha() for ch in token)]
    return " ".join(tokens)


class LanguageDetector:
    """Wraps the saved Keras model (character n-grams -> en / hi / mr)."""

    def __init__(self):
        from tensorflow import keras

        self.model = keras.models.load_model(LANGUAGE_MODEL_FILE)
        with open(LANGUAGE_METADATA_FILE, encoding="utf-8") as handle:
            self.labels = json.load(handle)["labels"]

    def detect(self, text):
        """Return (label, confidence 0-1)."""
        import tensorflow as tf

        cleaned = clean_text(text)
        if not cleaned:
            return DEFAULT_LANGUAGE, 0.0
        probabilities = self.model.predict(tf.constant([[cleaned]]), verbose=0)[0]
        best = int(probabilities.argmax())
        return self.labels[best], float(probabilities[best])


_detector = None


def load_language_detector():
    """Called ONCE when Flask starts. Returns None (and logs why) if the model is missing."""
    global _detector
    if _detector is None and LANGUAGE_MODEL_FILE.exists():
        _detector = LanguageDetector()
    return _detector


def detect_language(text):
    """
    Detect en / hi / mr for a chat message.

    Without the trained model we can still tell English from Devanagari text,
    but not Hindi from Marathi, so we return None for Devanagari in that case.
    """
    detector = load_language_detector()
    if detector:
        return detector.detect(text)[0]
    return None if DEVANAGARI_LETTERS.search(str(text)) else DEFAULT_LANGUAGE


def reply_language(site_language, message, chosen_explicitly=False):
    """
    Which language the chatbot must answer in.

    If the user picked a language in the navbar, that choice always wins.
    Only when no language was ever chosen (English by default) do we
    auto-detect, so a Marathi message still gets a Marathi reply.
    """
    if chosen_explicitly or site_language != DEFAULT_LANGUAGE:
        return site_language, None
    detected = detect_language(message)
    return (detected or DEFAULT_LANGUAGE), detected
