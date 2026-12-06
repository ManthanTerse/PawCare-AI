"""Chatbot tests. Real providers are replaced by fakes, so no API key is used."""

from unittest.mock import patch

from pawcare.services import chatbot_service


def test_chat_uses_groq_first(logged_in_client):
    with patch.object(chatbot_service, "ask_groq", return_value="Hi from Groq") as groq, \
         patch.object(chatbot_service, "ask_huggingface") as hf:
        response = logged_in_client.post("/chat/message", json={"message": "Hello"})
    data = response.get_json()
    assert data["reply"] == "Hi from Groq" and data["provider"] == "Groq"
    groq.assert_called_once()
    hf.assert_not_called()


def test_chat_falls_back_to_huggingface(logged_in_client):
    with patch.object(chatbot_service, "ask_groq", side_effect=RuntimeError("429 rate limit")), \
         patch.object(chatbot_service, "ask_huggingface", return_value="Hi from HF"):
        response = logged_in_client.post("/chat/message", json={"message": "Hello"})
    assert response.get_json()["provider"] == "Hugging Face"


def test_chat_reports_when_both_fail(logged_in_client):
    with patch.object(chatbot_service, "ask_groq", side_effect=RuntimeError("down")), \
         patch.object(chatbot_service, "ask_huggingface", side_effect=RuntimeError("down")):
        response = logged_in_client.post("/chat/message", json={"message": "Hello"})
    assert response.status_code == 503


def test_system_prompt_contains_user_name_and_rules():
    messages = chatbot_service.build_messages("Asha", [], "hi", "hi", None)
    assert "Asha" in messages[0].content
    assert "Never prescribe" in messages[0].content
