/*
 * PawCare AI chatbot (browser side).
 *
 * Sends the message to Flask with fetch(); Flask calls Groq/Hugging Face
 * through LangChain and returns {reply, provider}. API keys never reach the
 * browser. Voice input uses the Web Speech API when the browser supports it,
 * in the site language (en-IN / hi-IN / mr-IN).
 * Translated texts come from tr() in main.js.
 */
const chatText = (key) => window.tr(key); // tr() is defined in main.js

const chatForm = document.getElementById("chatForm");
const chatInput = document.getElementById("chatInput");
const chatMessages = document.getElementById("chatMessages");
const sendButton = document.getElementById("sendButton");
const micButton = document.getElementById("micButton");
const micStatus = document.getElementById("micStatus");
const providerLabel = document.getElementById("providerLabel");
const csrfToken = document.querySelector('meta[name="csrf-token"]').content;

const languageNames = JSON.parse(chatForm.dataset.languageNames);

/*
 * Chat history is kept in the browser's sessionStorage, so it survives a page
 * reload (for example when the user switches the site language).
 * One history per user and per discussed prediction; cleared at logout.
 */
const STORAGE_KEY = `pawcare-chat:${chatForm.dataset.userId}:${chatForm.dataset.predictionId || "general"}`;
const saved = JSON.parse(sessionStorage.getItem(STORAGE_KEY) || "{}");
const conversation = saved.messages || []; // [{role: "user"|"assistant", content, provider}]

function saveChat() {
  sessionStorage.setItem(STORAGE_KEY, JSON.stringify({ messages: conversation, draft: chatInput.value }));
}

function addBubble(text, role, provider) {
  const bubble = document.createElement("div");
  bubble.className = `bubble ${role}`;
  bubble.textContent = text;
  bubble.dataset.testid = `chat-bubble-${role}`;
  if (provider) {
    const tag = document.createElement("span");
    tag.className = "provider";
    tag.textContent = `${chatText("via")} ${provider}`;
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
        history: conversation.slice(-10).map(({ role, content }) => ({ role, content })),
        prediction_id: chatForm.dataset.predictionId || null,
      }),
    });
    // An expired login/CSRF session returns an HTML page instead of JSON
    const isJson = (response.headers.get("Content-Type") || "").includes("application/json");
    const data = isJson ? await response.json() : { error: chatText("session_expired") };
    typing.remove();
    if (!response.ok) {
      addBubble(data.error || chatText("chat_error"), "error");
      return;
    }
    conversation.push({ role: "user", content: text }, { role: "assistant", content: data.reply, provider: data.provider });
    saveChat();
    addBubble(data.reply, "assistant", data.provider);
    let label = `${chatText("answered_by")}: ${data.provider}`;
    if (data.detected_language) label += ` · ${chatText("detected")}: ${languageNames[data.detected_language]}`;
    providerLabel.textContent = label;
  } catch (error) {
    typing.remove();
    addBubble(chatText("network_error"), "error");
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
  saveChat();
  sendMessage(text);
});

chatInput.addEventListener("input", saveChat); // keep an unsent question too

// Restore the earlier conversation (after the server-rendered greeting)
conversation.forEach((message) => addBubble(message.content, message.role, message.provider));
if (saved.draft) chatInput.value = saved.draft;

document.getElementById("newChatButton").addEventListener("click", () => {
  sessionStorage.removeItem(STORAGE_KEY);
  window.location.reload();
});

// Speech-to-text (Chrome / Edge support the Web Speech API)
const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
if (!SpeechRecognition) {
  micButton.disabled = true;
  micButton.title = chatText("mic_unsupported");
  micStatus.textContent = chatText("mic_unsupported");
} else {
  const recognition = new SpeechRecognition();
  recognition.interimResults = true;
  let listening = false;

  micButton.addEventListener("click", () => {
    if (listening) { recognition.stop(); return; }
    recognition.lang = chatForm.dataset.speechLang; // en-IN, hi-IN or mr-IN
    recognition.start();
  });
  recognition.onstart = () => { listening = true; micButton.classList.add("listening"); micStatus.textContent = chatText("listening"); };
  recognition.onend = () => {
    listening = false;
    micButton.classList.remove("listening");
    if (micStatus.textContent === chatText("listening")) micStatus.textContent = ""; // keep any error message visible
    saveChat();
  };
  recognition.onerror = (event) => {
    // "language-not-supported" = the browser has no speech model for hi-IN / mr-IN
    micStatus.textContent = event.error === "language-not-supported" ? chatText("mic_lang_unsupported") : `${chatText("mic_error")} (${event.error})`;
  };
  recognition.onresult = (event) => {
    chatInput.value = Array.from(event.results).map((result) => result[0].transcript).join("");
  };
}
