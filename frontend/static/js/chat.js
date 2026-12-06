/*
 * PawCare AI chatbot (browser side).
 *
 * Sends the message to Flask with fetch(); Flask calls Groq/Hugging Face
 * through LangChain and returns {reply, provider}. API keys never reach the
 * browser. Voice input uses the Web Speech API when the browser supports it,
 * in the site language (en-IN / hi-IN / mr-IN).
 * tr() comes from main.js (translated texts).
 */
/* global tr */

const chatForm = document.getElementById("chatForm");
const chatInput = document.getElementById("chatInput");
const chatMessages = document.getElementById("chatMessages");
const sendButton = document.getElementById("sendButton");
const micButton = document.getElementById("micButton");
const micStatus = document.getElementById("micStatus");
const providerLabel = document.getElementById("providerLabel");
const csrfToken = document.querySelector('meta[name="csrf-token"]').content;

const conversation = []; // [{role: "user"|"assistant", content}]
const languageNames = JSON.parse(chatForm.dataset.languageNames);

function addBubble(text, role, provider) {
  const bubble = document.createElement("div");
  bubble.className = `bubble ${role}`;
  bubble.textContent = text;
  bubble.dataset.testid = `chat-bubble-${role}`;
  if (provider) {
    const tag = document.createElement("span");
    tag.className = "provider";
    tag.textContent = `${tr("via")} ${provider}`;
    bubble.appendChild(tag);
  }
  chatMessages.appendChild(bubble);
  chatMessages.scrollTop = chatMessages.scrollHeight;
  return bubble;
}

function showTyping() {
  const bubble = document.createElement("div");
  bubble.className = "bubble assistant typing";
  bubble.dataset.testid = "chat-typing-indicator";
  bubble.innerHTML = "<span></span><span></span><span></span>";
  chatMessages.appendChild(bubble);
  chatMessages.scrollTop = chatMessages.scrollHeight;
  return bubble;
}

async function sendMessage(text) {
  addBubble(text, "user");
  const typing = showTyping();
  sendButton.disabled = true;
  try {
    const response = await fetch(chatForm.dataset.endpoint, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-CSRFToken": csrfToken },
      body: JSON.stringify({
        message: text,
        history: conversation.slice(-10),
        prediction_id: chatForm.dataset.predictionId || null,
      }),
    });
    const data = await response.json();
    typing.remove();
    if (!response.ok) {
      addBubble(data.error || tr("chat_error"), "error");
      return;
    }
    conversation.push({ role: "user", content: text }, { role: "assistant", content: data.reply });
    addBubble(data.reply, "assistant", data.provider);
    let label = `${tr("answered_by")}: ${data.provider}`;
    if (data.detected_language) label += ` · ${tr("detected")}: ${languageNames[data.detected_language]}`;
    providerLabel.textContent = label;
  } catch (error) {
    typing.remove();
    addBubble(tr("network_error"), "error");
  } finally {
    sendButton.disabled = false;
    chatInput.focus();
  }
}

chatForm.addEventListener("submit", (event) => {
  event.preventDefault();
  const text = chatInput.value.trim();
  if (!text) return;
  chatInput.value = "";
  sendMessage(text);
});

// Speech-to-text (Chrome / Edge support the Web Speech API)
const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
if (!SpeechRecognition) {
  micButton.disabled = true;
  micButton.title = tr("mic_unsupported");
  micStatus.textContent = tr("mic_unsupported");
} else {
  const recognition = new SpeechRecognition();
  recognition.interimResults = true;
  let listening = false;

  micButton.addEventListener("click", () => {
    if (listening) { recognition.stop(); return; }
    recognition.lang = chatForm.dataset.speechLang; // en-IN, hi-IN or mr-IN
    recognition.start();
  });
  recognition.onstart = () => { listening = true; micButton.classList.add("listening"); micStatus.textContent = tr("listening"); };
  recognition.onend = () => { listening = false; micButton.classList.remove("listening"); micStatus.textContent = ""; };
  recognition.onerror = (event) => {
    // "language-not-supported" = the browser has no speech model for hi-IN / mr-IN
    micStatus.textContent = event.error === "language-not-supported" ? tr("mic_lang_unsupported") : `${tr("mic_error")} (${event.error})`;
  };
  recognition.onresult = (event) => {
    chatInput.value = Array.from(event.results).map((result) => result[0].transcript).join("");
  };
}
