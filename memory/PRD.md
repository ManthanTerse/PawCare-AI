# PawCare AI – PRD

## Original problem statement
AI-powered animal disease prediction web app (college hackathon). Flask + Flask-Login + Flask-SQLAlchemy + Flask-WTF, PostgreSQL, Jinja2 + Bootstrap 5 (no React), ML boosting model (GB/AdaBoost/CatBoost compared in notebook), Keras CNN (.h5) for image disease classification, LangChain chatbot (Groq primary, Hugging Face fallback, EN/HI, voice input), PyLaTeX PDF reports, SMTP contact form, draw.io diagrams, pytest tests, README with Emergent deployment.

User choices: CSV uploaded; image dataset Kaggle smadive/pet-disease-images; PostgreSQL in workspace; no vet clinic map; real SMTP.

## Architecture
- backend/pawcare (Flask factory, blueprints auth/main/prediction/chat/history, services ml/cnn/chatbot/pdf/email/feature_engineering)
- backend/server.py mounts Flask under /api for Emergent preview (React shell at / redirects to /api/)
- PostgreSQL data at /root/pgdata (auto-started by server.py; scripts/setup_workspace.sh reinstalls if pod reset)
- models/: disease_model.joblib (CatBoost, 50 diseases, 36.6% test acc), animal_disease_cnn.h5 (22 classes cat/dog, 22.7% test acc)

## Implemented (2026-12-06)
- Auth (signup→login→dashboard), dashboard stats, pets CRUD, form prediction (top 5 by %, species-filtered, per-species medicine guide), image diagnosis (preview, validation, species-constrained when pet linked), history (view/filter/delete), PDF reports, chatbot (Groq working; HF fallback wired), contact via SMTP, notebooks executed, drawio diagrams, 20/20 pytest pass.

## Iteration 2 (2026-12-06)
- CNN replaced by MobileNetV2 transfer learning (224px, head + fine-tune): test acc 48.6% (was 22.7%)
- Hindi PDF reports (?lang=hi): xelatex + FreeSans, Hindi labels/disclaimer, AI translation (Groq→HF) of disease/symptom/medicine text with English original shown
- Re-requested SMTP credentials

## Known issues
- Hugging Face account returns 402 (no credits) – fallback won't answer until credits added
- SMTP credentials entered look invalid (username not an email, password not 16-char Gmail app password)

## Backlog
- P1: Server-side session revocation, Secure cookie flag, case-insensitive unique username index
- P2: Vet clinic map, chatbot output safety filter, keyboard-accessible upload

## Iteration 3 (2026-12-06)
- Full EN / हिन्दी / मराठी: JSON translation files (294 keys, parity script), t() helper, navbar switcher (session + User.preferred_language), translated forms/validation/flash/PDF labels, dataset-term files with needs_review lists, Babel dates/numbers, Noto Sans Devanagari
- Hindi/Marathi PDFs via xelatex + FreeSans; medicine text stays English
- Chat language detection: NLTK + TF char n-gram model (98.9% test acc) in notebooks/language_model.ipynb; navbar choice overrides
- Vet clinics Folium map (/clinics) from user CSV (200 clinics); GitHub footer icon
- Fixed after review: no cross-species medicine fallback, form restore after language switch, explicit English choice overrides detection, language reset on logout
- Backlog: chat history kept across language switch, all-disease medicine guides in PDF, local time zone display, decimal ages

## Iteration 4 (2026-12-06)
- Chat history + unsent draft kept in sessionStorage across language switch/reload; New chat button; cleared on logout; expired-session message
- Clinics near me: browser geolocation -> /clinics?lat&lng -> haversine sort, km badges, you-are-here marker, zoom to 5 nearest
