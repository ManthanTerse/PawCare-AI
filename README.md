# PawCare AI – Animal Disease Prediction Web Application

PawCare AI is a beginner-friendly Flask web app that:

* predicts likely animal diseases from **symptoms** (boosting model trained on the provided CSV),
* diagnoses **images** of cats and dogs with a **CNN** (TensorFlow / Keras),
* answers questions with an **AI chatbot** (LangChain → Groq, automatic Hugging Face fallback, voice input),
* works fully in **English, हिन्दी and मराठी** (every page, form, message and PDF),
* shows **veterinary clinics** of the Mumbai region on a **Folium** map,
* creates **PDF reports** (PyLaTeX + pdflatex / xelatex),
* stores users, animals and predictions in **PostgreSQL**,
* sends **contact-form** e-mails through SMTP.

> ⚠️ PawCare AI is an educational project. Predictions are **not** a veterinary diagnosis.

---

## 1. Project structure

```
backend/
  run.py                  ← start the app locally (python run.py)
  server.py               ← entry point used by the Emergent platform (mounts Flask under /api)
  pawcare/
    __init__.py           ← create_app(): builds the Flask app
    config.py             ← reads settings from backend/.env
    extensions.py         ← db, login_manager, csrf
    models.py             ← User, Pet, Prediction tables
    forms.py              ← Flask-WTF forms (CSRF protected)
    routes/               ← auth, main (home/dashboard/pets/contact/language), prediction, chat, history, clinics
    services/             ← feature_engineering, ml_service, cnn_service, chatbot_service, pdf_service,
                            email_service, language_service (translations + language detection), clinic_service
frontend/
  templates/              ← Jinja2 pages (base.html + one file per page)
  static/css/style.css    ← theme
  static/js/main.js       ← breed dropdown, image preview, small helpers
  static/js/chat.js       ← chatbot + speech-to-text
  translations/           ← en.json, hi.json, mr.json (all website text)
data/
  cleaned_animal_disease_prediction_with_medicine.csv
  mumbai_region_veterinary_clinics.csv  ← clinics shown on the map
  translations/           ← species / symptoms / diseases / genders in Hindi & Marathi (+ "needs_review" lists)
  animal_images/          ← resized image dataset (created by the CNN notebook, git-ignored)
notebooks/
  ml_model.ipynb          ← trains & compares GradientBoosting / AdaBoost / CatBoost
  cnn_model.ipynb         ← trains the CNN
  language_model.ipynb    ← trains the chatbot language detector (NLTK + TensorFlow)
models/                   ← disease_model.joblib, animal_disease_cnn.h5, language_detector.keras (+ *_metadata.json)
architecture/             ← pipeline.drawio, workflow.drawio (open with https://app.diagrams.net)
tests/                    ← pytest tests
scripts/setup_workspace.sh← (Emergent workspace only) re-installs PostgreSQL + TeX Live
scripts/check_translations.py ← checks en/hi/mr.json have the same keys
.env.example              ← all required environment variables
```

(The `frontend/src`, `package.json` etc. files belong to the Emergent preview shell: they only forward the
browser to the Flask app. You can ignore them when running locally.)

---

## 2. Datasets used and what was found in them

### CSV – `cleaned_animal_disease_prediction_with_medicine.csv`
* 431 rows, 23 columns, 8 species: Dog, Cat, Cow, Horse, Sheep, Goat, Pig, Rabbit.
* **Target:** `Disease_Prediction` · **Medicine guide:** `Medicine suggestion` (NOT used as a feature – it would leak the answer).
* **Features used:** `Animal_Type`, `Breed`, `Gender`, `Age`, `Weight`, `Duration` (→ days), `Body_Temperature` (→ °C number),
  `Heart_Rate`, and 19 symptoms built from `Symptom_1..4` + the Yes/No symptom columns.
* Cleaning: pure spelling variants were merged (e.g. `Blue Tongue` → `Bluetongue`, `Appetite Loss` → `Loss of Appetite`),
  10 duplicate rows removed. Diseases with fewer than 3 rows cannot be learned or tested, so the model supports
  **50 diseases (326 rows)**. All other diseases still have their medicine text stored in the metadata.

### Images – Kaggle `smadive/pet-disease-images`
* 1,736 images, **22 disease folders**, cats and dogs only (e.g. *Ringworm in Cat*, *Parvovirus in Dog*).
* So image diagnosis supports **cats and dogs only**; symptom prediction supports all 8 species.

### Honest model results (held-out test sets)
| Model | Accuracy | Weighted F1 | Log loss |
|---|---|---|---|
| GradientBoosting | 37.8 % | 0.338 | 8.50 (very over-confident) |
| AdaBoost | 28.0 % | 0.198 | 3.91 |
| **CatBoost (selected)** | 36.6 % | 0.309 | **2.19** |

CatBoost was selected because its F1 is within 0.05 of the best and its probabilities are far more trustworthy
(the app shows % probabilities). Accuracy is limited by the small dataset (≈6 rows per disease).
**Image model (CNN):** transfer learning with **MobileNetV2** pretrained on ImageNet (frozen head training,
then fine-tuning the top 40 layers) reaches **48.6 % test accuracy** (weighted F1 0.474) on 251 held-out
images across 22 classes – up from **22.7 %** for the first CNN trained from scratch (chance = 4.5 %).
Full metrics and the confusion matrix are in `notebooks/cnn_model.ipynb` / `models/cnn_metadata.json`.

---

## 3. Run it on your computer

### 3.1 Install the required software
* **Python 3.11** – https://www.python.org/downloads/
* **PostgreSQL 15+** – https://www.postgresql.org/download/
* **TeX Live** (for PDF reports, provides `pdflatex`, and `xelatex` for Hindi reports)
  * Ubuntu/Debian: `sudo apt install texlive-latex-base texlive-latex-recommended texlive-latex-extra texlive-fonts-recommended lmodern texlive-xetex fonts-freefont-ttf`
  * Windows: MiKTeX (https://miktex.org) or TeX Live · macOS: MacTeX (https://tug.org/mactex/) – also install the free **FreeSans** font (GNU FreeFont) for Hindi
  * Check: `pdflatex --version` and `xelatex --version`

> **Why two compilers?** `pdflatex` cannot draw Devanagari letters. English reports use `pdflatex`;
> Hindi and Marathi reports use the same PyLaTeX code compiled with `xelatex` (also part of TeX Live) with the
> FreeSans font (`fonts-freefont-ttf`), which contains both Latin and Devanagari letters. If `xelatex` is missing,
> the app shows an install message - it never silently produces an English-only PDF.

### 3.2 Create a virtual environment and install requirements
```bash
python -m venv venv
# Windows: venv\Scripts\activate      macOS/Linux: source venv/bin/activate
pip install -r backend/requirements.txt
```

### 3.3 Create the PostgreSQL databases
```sql
-- run inside psql as the postgres user
CREATE USER pawcare WITH PASSWORD 'your_password';
CREATE DATABASE pawcare OWNER pawcare;
CREATE DATABASE pawcare_test OWNER pawcare;   -- used only by the tests
```
Tables are created automatically when the app starts (`db.create_all()`).

### 3.4 Configure `.env`
Copy `.env.example` to `backend/.env` and fill in the values:

| Variable | What it is |
|---|---|
| `FLASK_SECRET_KEY` | any long random text (`python -c "import secrets;print(secrets.token_hex(32))"`) |
| `DATABASE_URL` / `TEST_DATABASE_URL` | `postgresql://pawcare:your_password@localhost:5432/pawcare` |
| `GROQ_API_KEY`, `GROQ_MODEL` | key from https://console.groq.com/keys (default model `openai/gpt-oss-120b`) |
| `HUGGINGFACE_API_KEY`, `HUGGINGFACE_MODEL` | fine-grained token with "Make calls to Inference Providers" from https://huggingface.co/settings/tokens (default `meta-llama/Llama-3.3-70B-Instruct`) |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD` | e.g. Gmail: `smtp.gmail.com`, `587`, your Gmail, a **Gmail App Password** (Google Account → Security → 2-Step Verification → App passwords) |
| `CONTACT_RECEIVER_EMAIL` | the team inbox that receives contact messages |

Keys are only read by Flask on the server – they never appear in HTML or JavaScript.

### 3.5 Add the datasets
* CSV: put it at `data/cleaned_animal_disease_prediction_with_medicine.csv` (already included).
* Images: nothing to do – `cnn_model.ipynb` downloads them with `kagglehub`.
  Manual option: download the zip from https://www.kaggle.com/datasets/smadive/pet-disease-images and extract the
  disease folders into `data/animal_images_raw/` (one folder per disease).

### 3.6 Train the models (Jupyter)
```bash
cd notebooks
jupyter notebook          # Run All in ml_model.ipynb, cnn_model.ipynb and language_model.ipynb
```
This creates `models/disease_model.joblib`, `models/model_metadata.json`,
`models/animal_disease_cnn.h5`, `models/cnn_metadata.json`, `models/language_detector.keras` and
`models/language_metadata.json`. (Trained files are already included.)

### 3.7 Start the web app
```bash
cd backend
python run.py
```
Open http://127.0.0.1:5000 → **Sign up** → **Log in** → Dashboard.

---

## 4. How the pieces connect (for beginners)

1. **Browser → Flask:** every page is a Jinja2 template. Forms `POST` to Flask routes, e.g.
   `predict_form.html` → `POST /predict` → `routes/prediction.py::predict_form()`.
2. **Flask → models:** `services/ml_service.py` loads `disease_model.joblib` **once** (first request) and
   keeps it in memory; `services/cnn_service.py` does the same for the `.h5` CNN. Flask never trains models.
3. **Same features everywhere:** `services/feature_engineering.py` is imported by both the notebook and Flask,
   so the model always receives the same columns.
4. **Chatbot:** `static/js/chat.js` calls `POST /chat/message` with `fetch()` (CSRF token in a header). Flask calls
   Groq via LangChain; on any error (rate limit, outage, missing key) it automatically calls Hugging Face.
5. **Data privacy:** every database query filters by `current_user.id`, so a user can only see their own
   animals, predictions, images and PDFs (other IDs return 404).

6. **Languages:** see section 5 below.

---

## 5. Multilingual support (English / हिन्दी / मराठी)

**Why JSON files instead of Flask-Babel?** JSON files are plain text that any student can open and edit,
need no extra compile step (`pybabel compile`), and the same file is easy to check automatically.
(We still use the small `babel` library only to format dates and numbers correctly.)

| What | Where |
|---|---|
| UI text (pages, buttons, flash messages, form errors, PDF labels, JS messages) | `frontend/translations/en.json`, `hi.json`, `mr.json` – same keys in every file |
| Helper | `backend/pawcare/services/language_service.py` → `t("nav.home")`, available in every template |
| Dataset terms (species, symptoms, diseases, gender) | `data/translations/<kind>_hi.json`, `<kind>_mr.json` |
| Language switcher | navbar dropdown → `GET /language/<code>?next=<page>` → saved in the session and in `User.preferred_language` (restored at login) |

* A missing key falls back to English and logs a warning – the page never crashes.
* Check that all files share the same keys: `python scripts/check_translations.py`
* Typed form values are kept when switching language (saved in `sessionStorage` by `main.js`).
* Fonts: Noto Sans Devanagari (Google Fonts) renders Hindi/Marathi on the website.
* Dates use translated month names (Babel); numbers keep standard digits with locale grouping.
* **Model inputs and labels always stay in English** – only what the user sees is translated.
* **Medicine suggestions are never translated** (brand/generic names and doses stay exactly as in the dataset).
* Breed names are proper names and stay in English.

> ⚠️ **All medical translations (symptoms, diseases) must be reviewed by a native speaker or a veterinarian
> before real use.** Only standard, obvious terms were filled in; everything else is listed under
> `"needs_review"` in each file and is shown in English until someone adds a reviewed translation.

**Chatbot language** (`notebooks/language_model.ipynb`): NLTK tokenises the text, a small TensorFlow model
(character n-grams) detects en / hi / mr. It was trained on NLTK's built-in `indian` corpus (Hindi + Marathi
sentences) and the `brown` corpus (English) – **98.9 % accuracy** on held-out sentences. Flask loads it once at
startup. If the user picked a language in the navbar, the reply is always in that language; until a language is
chosen, the detected language is used, and the LLM is told e.g. *"Reply only in Marathi"*. Limitation: Hindi/Marathi typed
in English letters is detected as English. Voice input uses `en-IN`, `hi-IN` or `mr-IN`; if the browser has no
speech model for a language, a clear message is shown and typing still works.

**Vet clinics map:** `data/mumbai_region_veterinary_clinics.csv` (200 clinics, with latitude/longitude) is shown
on `/clinics` with Folium (OpenStreetMap tiles, clustered markers, filter by city, directions link).
**Clinics near me** asks the browser for the user's location (only after permission), sends `?lat=&lng=` to Flask,
which sorts clinics by straight-line (haversine) distance, shows "x km away" and a blue *you are here* marker.
The location is never stored.

**Chat history** is kept in the browser's `sessionStorage` (per user and per discussed result), so switching
language or reloading keeps the conversation and any unsent question. *New chat* clears it; logging out removes it.

---

## 6. Testing

```bash
cd tests
python -m pytest -v -rs
```
Covers signup/login, password hashing, protected routes, cross-user access, form prediction, model loading,
CNN loading + image inference, invalid/fake/oversized uploads, PDF generation (English, Hindi, Marathi), chatbot
fallback (mocked providers), language switching, language kept after login, missing-key fallback, same keys in
all translation files and language detection.
Tests are **skipped (not passed)** when a model file or `pdflatex` is missing – `-rs` prints the reason.

Manual checklist: sign up → log in → add an animal → form prediction → download PDF → image diagnosis →
ask the chatbot (also in हिन्दी / मराठी and with the mic in Chrome/Edge) → history → vet clinics map → contact form →
switch the navbar language on every page.

---

## 👥 Contributors

- **[Manthan Terse](https://github.com/ManthanTerse)** – Project Lead & Developer
- **[Aayush Patil](https://github.com/ixbaayush2007)** – Contributor
- **[Mayank Jha](https://github.com/MayankJha231007)** – Contributor

Special thanks to all contributors for their efforts and collaboration in building PawCare AI! ❤️




## 7. Deploying with Emergent

The project already contains the Emergent entry point (`backend/server.py`), which serves the Flask app under
`/api` – opening the site root forwards to it automatically.

1. In Emergent, click **Deploy** (top right) and confirm.
2. In the deployment **Secrets** tab, add every variable from `.env.example`.
   **Important:** the deployed app needs a reachable PostgreSQL database – set `DATABASE_URL` to a hosted
   PostgreSQL connection string (e.g. Neon or Supabase). The workspace PostgreSQL only exists in the preview.
3. PDF reports need `pdflatex` on the server; if it is missing, the app shows the install message instead of a PDF.
4. Click **Deploy / Re-publish**, then open the live URL and run through the manual checklist above.

In the Emergent preview workspace, if the container was reset, run `bash scripts/setup_workspace.sh`
to reinstall/start PostgreSQL and TeX Live.
