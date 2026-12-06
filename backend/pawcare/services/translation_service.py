"""
Translate the dynamic parts of a report (disease names, symptoms, medicine text)
into Hindi using the same LangChain providers as the chatbot (Groq, then Hugging Face).

If translation fails, the Hindi report is still created with the English text.
"""

import json
import re

from flask import current_app
from langchain_core.messages import HumanMessage, SystemMessage

from .chatbot_service import ask_groq, ask_huggingface

TRANSLATION_PROMPT = (
    "You translate veterinary text from English to Hindi (Devanagari script). "
    "Keep every number, unit (mg/kg, mL, IU, PO, SC, IM, q12h, d) and medicine/drug name exactly as written in Latin letters. "
    "Do not add, remove or change any medical information. "
    "Reply ONLY with a JSON array of strings, the same length and order as the input array."
)


def collect_texts(prediction):
    """All English strings in the report that should be translated."""
    details = prediction.input_details or {}
    texts = [prediction.species, prediction.predicted_disease, prediction.medicine_suggestion, details.get("gender")]
    texts += [item["disease"] for item in prediction.top_predictions or []]
    texts += details.get("symptoms", [])
    return list(dict.fromkeys(t for t in texts if t))  # unique, keeps order


def parse_json_array(reply_text):
    match = re.search(r"\[.*\]", reply_text, re.DOTALL)
    return json.loads(match.group()) if match else None


def translate_report_texts(prediction):
    """Return {english: hindi}, or {} when no provider could translate."""
    texts = collect_texts(prediction)
    if not texts:
        return {}
    messages = [SystemMessage(content=TRANSLATION_PROMPT), HumanMessage(content=json.dumps(texts, ensure_ascii=False))]
    for provider in (ask_groq, ask_huggingface):
        try:
            translated = parse_json_array(provider(messages))
            if isinstance(translated, list) and len(translated) == len(texts):
                return {english: str(hindi) for english, hindi in zip(texts, translated)}
        except Exception as error:
            current_app.logger.warning("Report translation via %s failed: %s", provider.__name__, type(error).__name__)
    return {}
