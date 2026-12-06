"""
AI chatbot page + JSON endpoint.

Frontend -> Flask connection:
    static/js/chat.js sends `fetch(POST /chat/message)` with JSON
    {message, language, history, prediction_id} and the CSRF token in the
    `X-CSRFToken` header. Flask answers with {reply, provider}.
"""

from flask import Blueprint, jsonify, render_template, request, session
from flask_login import current_user, login_required

from ..models import Prediction
from ..services.chatbot_service import ChatbotUnavailableError, get_chat_reply
from ..services.language_service import get_language, reply_language, t

bp = Blueprint("chat", __name__)

MAX_MESSAGE_LENGTH = 2000


def describe_prediction(prediction):
    """Short text summary of a prediction so the AI can explain it."""
    lines = [f"Type: {prediction.prediction_type}", f"Species: {prediction.species or 'unknown'}",
             f"Breed: {prediction.breed or 'unknown'}", f"Top result: {prediction.predicted_disease} ({prediction.confidence:.1f}%)"]
    if prediction.prediction_type == "form":
        lines.append("Symptoms: " + ", ".join((prediction.input_details or {}).get("symptoms", [])))
    others = ", ".join(f"{p['disease']} {p['probability']:.1f}%" for p in (prediction.top_predictions or [])[1:])
    if others:
        lines.append(f"Other possibilities: {others}")
    return "\n".join(lines)


@bp.route("/chat")
@login_required
def chat_page():
    prediction_id = request.args.get("prediction_id", type=int)
    prediction = None
    if prediction_id:
        prediction = Prediction.query.filter_by(id=prediction_id, user_id=current_user.id).first()
    return render_template("chat.html", prediction=prediction)


@bp.route("/chat/message", methods=["POST"])
@login_required
def chat_message():
    data = request.get_json(silent=True) or {}
    message = str(data.get("message", "")).strip()
    if not message:
        return jsonify(error=t("chat.empty_message")), 400
    if len(message) > MAX_MESSAGE_LENGTH:
        return jsonify(error=t("chat.too_long", max=MAX_MESSAGE_LENGTH)), 400

    history = data.get("history") if isinstance(data.get("history"), list) else []
    # The navbar choice (session "lang") wins; with no choice made yet the message language is auto-detected
    language, detected_language = reply_language(get_language(), message, chosen_explicitly="lang" in session)

    prediction_context = None
    if data.get("prediction_id"):
        prediction = Prediction.query.filter_by(id=int(data["prediction_id"]), user_id=current_user.id).first()
        if prediction:
            prediction_context = describe_prediction(prediction)

    try:
        reply, provider = get_chat_reply(current_user.full_name, history, message, language, prediction_context)
    except ChatbotUnavailableError:
        return jsonify(error=t("chat.unavailable")), 503
    return jsonify(reply=reply, provider=provider, reply_language=language, detected_language=detected_language)
