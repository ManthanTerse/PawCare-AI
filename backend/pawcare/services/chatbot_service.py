"""
AI chatbot service built with LangChain.

Provider order:
    1. Groq (primary)        -> langchain_groq.ChatGroq
    2. Hugging Face fallback -> langchain_huggingface.ChatHuggingFace
If Groq raises ANY error (missing key, rate limit, timeout, outage) the same
conversation is sent to Hugging Face automatically.

API keys are read on the server only (from .env); the browser never sees them.
"""

import os

from flask import current_app
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

MAX_HISTORY_MESSAGES = 10

SYSTEM_PROMPT = """You are PawCare AI Assistant, a friendly animal-health helper inside the PawCare AI app.
You help with animal health questions, symptoms, general care, nutrition and explaining PawCare AI prediction results.
Rules you must always follow:
- You are NOT a veterinarian. Never claim to give a confirmed diagnosis.
- Never prescribe medicines or medicine dosages. If asked about dosages, say a veterinarian must decide them.
- For emergencies (breathing trouble, seizures, heavy bleeding, poisoning, collapse) tell the user to contact a vet immediately.
- Keep answers clear, short and practical, using bullet points when helpful.
- Reply in the same language as the user (English or Hindi). If the user writes in Hindi, answer in Hindi (Devanagari script).
The user's name is {user_name}. Greet them by name in your first reply.{extra_context}"""


class ChatbotUnavailableError(Exception):
    """Raised when both Groq and Hugging Face fail."""


def build_messages(user_name, history, new_message, language, prediction_context):
    """Turn the chat history (list of {"role", "content"}) into LangChain messages."""
    extra = ""
    if language == "hi":
        extra += "\nThe user selected Hindi: answer in Hindi (Devanagari)."
    if prediction_context:
        extra += f"\nContext - the user's PawCare AI prediction result:\n{prediction_context}"
    messages = [SystemMessage(content=SYSTEM_PROMPT.format(user_name=user_name, extra_context=extra))]
    for item in history[-MAX_HISTORY_MESSAGES:]:
        content = str(item.get("content", ""))[:2000]
        if item.get("role") == "user":
            messages.append(HumanMessage(content=content))
        elif item.get("role") == "assistant":
            messages.append(AIMessage(content=content))
    messages.append(HumanMessage(content=new_message))
    return messages


def ask_groq(messages):
    """Send the conversation to Groq (primary provider)."""
    api_key = current_app.config["GROQ_API_KEY"]
    if not api_key:
        raise RuntimeError("GROQ_API_KEY is not configured")
    from langchain_groq import ChatGroq

    llm = ChatGroq(model=current_app.config["GROQ_MODEL"], api_key=api_key,
                   temperature=0.3, max_retries=0, timeout=30)
    return llm.invoke(messages).content


def ask_huggingface(messages):
    """Send the conversation to Hugging Face (fallback provider)."""
    api_key = current_app.config["HUGGINGFACE_API_KEY"]
    if not api_key:
        raise RuntimeError("HUGGINGFACE_API_KEY is not configured")
    os.environ.setdefault("HUGGINGFACEHUB_API_TOKEN", api_key)
    from langchain_huggingface import ChatHuggingFace, HuggingFaceEndpoint

    endpoint = HuggingFaceEndpoint(repo_id=current_app.config["HUGGINGFACE_MODEL"], task="text-generation",
                                   provider="auto", huggingfacehub_api_token=api_key,
                                   max_new_tokens=700, temperature=0.3, timeout=60)
    return ChatHuggingFace(llm=endpoint).invoke(messages).content


def get_chat_reply(user_name, history, new_message, language="en", prediction_context=None):
    """
    Get an answer. Tries Groq first, then Hugging Face.

    Returns (reply_text, provider_name).
    """
    messages = build_messages(user_name, history, new_message, language, prediction_context)
    try:
        return ask_groq(messages), "Groq"
    except Exception as groq_error:  # rate limit, outage, missing key ...
        current_app.logger.warning("Groq failed, switching to Hugging Face: %s", type(groq_error).__name__)
        try:
            return ask_huggingface(messages), "Hugging Face"
        except Exception as hf_error:
            current_app.logger.error("Hugging Face also failed: %s", hf_error)
            raise ChatbotUnavailableError(
                "The AI assistant is unavailable right now (both Groq and Hugging Face failed). "
                "Check that GROQ_API_KEY / HUGGINGFACE_API_KEY are set correctly and try again.") from hf_error
