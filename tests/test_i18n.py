"""Multilingual tests: switching, persistence, fallback, key parity, detection, Devanagari PDFs."""

import sys
from pathlib import Path

import pytest
from conftest import login, register

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from check_translations import find_problems  # noqa: E402

from pawcare.services import language_service, pdf_service  # noqa: E402


def test_all_translation_files_have_same_keys():
    assert find_problems() == []


def test_switching_language_changes_page_text(client):
    assert "Welcome back" in client.get("/login").get_data(as_text=True)
    response = client.get("/language/hi?next=/login")
    assert response.status_code == 302 and response.headers["Location"].endswith("/login")
    assert "फिर से स्वागत है" in client.get("/login").get_data(as_text=True)
    client.get("/language/mr?next=/login")
    page = client.get("/login").get_data(as_text=True)
    assert "पुन्हा स्वागत आहे" in page and 'lang="mr"' in page


def test_unknown_language_is_ignored(client):
    client.get("/language/fr?next=/login")
    assert "Welcome back" in client.get("/login").get_data(as_text=True)


def test_language_switch_blocks_external_redirects(client):
    response = client.get("/language/hi?next=//evil.example.com")
    assert "evil" not in response.headers["Location"]


def test_language_persists_after_login(app, client):
    from pawcare.models import User

    register(client)
    login(client)
    client.get("/language/mr?next=/dashboard")
    with app.app_context():
        assert User.query.filter_by(username="tester").first().preferred_language == "mr"
    client.post("/logout")
    client.get("/language/en?next=/login")  # anonymous visitor switches back to English
    login(client)
    assert "नमस्कार, Test User" in client.get("/dashboard").get_data(as_text=True)


def test_validation_errors_are_translated(client):
    client.get("/language/hi?next=/register")
    page = client.post("/register", data={}).get_data(as_text=True)
    assert "यह फ़ील्ड आवश्यक है।" in page


def test_missing_key_falls_back_to_english(app, monkeypatch):
    original = language_service.load_translations

    def fake_load(language):
        data = dict(original(language))
        if language == "hi":
            data.pop("nav.home")
        return data

    monkeypatch.setattr(language_service, "load_translations", fake_load)
    with app.test_request_context():
        assert language_service.t("nav.home", "hi") == "Home"
        assert language_service.t("does.not_exist", "hi") == "does.not_exist"


def test_dataset_terms_translate_or_stay_english():
    assert language_service.term("symptoms", "Fever", "hi") == "बुखार"
    assert language_service.term("symptoms", "Fever", "mr") == "ताप"
    assert language_service.term("diseases", "Bovine Leukemia Virus", "mr") == "Bovine Leukemia Virus"  # needs review
    assert language_service.term("symptoms", "Fever", "en") == "Fever"


def test_marathi_numbers_and_dates():
    from datetime import datetime

    assert language_service.format_number(1234.5, 1, "mr") == "1,234.5"  # CLDR default digits for mr
    assert language_service.format_number(48.6, 1, "hi") == "48.6"
    assert "डिसें" in language_service.format_date(datetime(2026, 12, 6, 9, 30), language="mr")


@pytest.mark.skipif(not language_service.LANGUAGE_MODEL_FILE.exists(),
                    reason="models/language_detector.keras missing - run notebooks/language_model.ipynb")
def test_language_detection_returns_valid_labels():
    assert language_service.detect_language("my cat is not eating") == "en"
    assert language_service.detect_language("मेरी बिल्ली खाना नहीं खा रही है") == "hi"
    assert language_service.detect_language("माझी मांजर काही खात नाही") == "mr"
    assert language_service.detect_language("???") in language_service.LANGUAGES


def test_reply_language_navbar_overrides_detection():
    assert language_service.reply_language("hi", "my dog is sick")[0] == "hi"
    assert language_service.reply_language("en", "my dog is sick")[0] == "en"


def test_chat_uses_selected_language(logged_in_client):
    from unittest.mock import patch

    from pawcare.services import chatbot_service

    logged_in_client.get("/language/mr?next=/chat")
    with patch.object(chatbot_service, "ask_groq", return_value="नमस्कार") as groq:
        data = logged_in_client.post("/chat/message", json={"message": "hello"}).get_json()
    assert data["reply_language"] == "mr"
    assert "Reply only in Marathi" in groq.call_args[0][0][0].content


@pytest.mark.skipif(not pdf_service.xelatex_available(), reason="xelatex (TeX Live) not installed")
def test_marathi_pdf_report(app, logged_in_client):
    from pawcare.extensions import db
    from pawcare.models import Prediction, User

    with app.app_context():
        user = User.query.filter_by(username="tester").first()
        prediction = Prediction(user_id=user.id, prediction_type="form", species="Dog", breed="Labrador",
                                input_details={"symptoms": ["Fever"], "age": 3, "gender": "Male", "weight": 20,
                                               "duration_days": 2, "body_temperature": 39.5, "heart_rate": 100},
                                predicted_disease="Parvovirus", confidence=40.0,
                                top_predictions=[{"disease": "Parvovirus", "probability": 40.0}], medicine_suggestion="Fluids")
        db.session.add(prediction)
        db.session.commit()
        prediction_id = prediction.id
    pdf = logged_in_client.get(f"/history/{prediction_id}/pdf?lang=mr")
    assert pdf.status_code == 200 and pdf.data.startswith(b"%PDF")
    assert "_mr.pdf" in pdf.headers["Content-Disposition"]


def test_clinics_sorted_by_distance_from_user(client):
    """Thane station coordinates -> the first clinic listed must be the nearest one."""
    from pawcare.services.clinic_service import load_clinics, sort_by_distance

    page = client.get("/clinics?lat=19.1860&lng=72.9750").get_data(as_text=True)
    nearest = sort_by_distance(load_clinics(), (19.1860, 72.9750)).iloc[0]
    assert 'data-testid="clinic-distance-1"' in page
    assert page.index(nearest.clinic_name) < page.index('data-testid="clinic-item-2"')


def test_clinics_ignores_invalid_location(client):
    page = client.get("/clinics?lat=abc&lng=999").get_data(as_text=True)
    assert 'data-testid="clinic-distance-1"' not in page
