"""Live (public URL) regression tests for PawCare AI after the PostgreSQL -> MongoDB migration.

Run: cd /app/backend && python -m pytest tests/test_pawcare_live_mongo.py -v
"""
import io
import os
import re
import uuid

import pytest
import requests
from bs4 import BeautifulSoup
from dotenv import dotenv_values

BASE_URL = (os.environ.get("REACT_APP_BACKEND_URL") or dotenv_values("/app/frontend/.env").get("REACT_APP_BACKEND_URL")
            or os.environ["PAWCARE_BASE_URL"]).rstrip("/")
API = BASE_URL + "/api"
PW = "Test@12345"
CREATED_USERNAMES = []  # cleaned up at session end (by username -> id) in conftest-less teardown


def csrf_from(html):
    soup = BeautifulSoup(html, "html.parser")
    inp = soup.find("input", {"name": "csrf_token"})
    if inp:
        return inp["value"]
    meta = soup.find("meta", {"name": "csrf-token"})
    return meta["content"] if meta else None


def new_session():
    s = requests.Session()
    s.headers["User-Agent"] = "pawcare-pytest"
    return s


def register_user(s, suffix=None):
    suffix = suffix or uuid.uuid4().hex[:8]
    username = f"TEST_user_{suffix}"
    email = f"test_{suffix}@example.com"
    r = s.get(f"{API}/register")
    token = csrf_from(r.text)
    r = s.post(f"{API}/register", data={"csrf_token": token, "full_name": "TEST User", "username": username,
                                       "email": email, "password": PW, "confirm_password": PW}, allow_redirects=False)
    CREATED_USERNAMES.append(username)
    return username, email, r


def login_user(s, identifier, password=PW):
    r = s.get(f"{API}/login")
    token = csrf_from(r.text)
    return s.post(f"{API}/login", data={"csrf_token": token, "username_or_email": identifier, "password": password},
                  allow_redirects=True)


def logout(s):
    r = s.get(f"{API}/dashboard")
    s.post(f"{API}/logout", data={"csrf_token": csrf_from(r.text)})


@pytest.fixture(scope="module")
def user():
    s = new_session()
    username, email, r = register_user(s)
    assert r.status_code == 302 and "/api/login" in r.headers["Location"], r.text[:500]
    r = login_user(s, username)
    assert r.url.endswith("/api/dashboard"), r.url
    return {"s": s, "username": username, "email": email}


@pytest.fixture(scope="session", autouse=True)
def cleanup():
    yield
    from pymongo import MongoClient
    env = dotenv_values("/app/backend/.env")
    db = MongoClient(env["MONGO_URL"])[env["DB_NAME"]]
    for name in CREATED_USERNAMES:
        u = db.users.find_one({"username": name})
        if u:
            db.predictions.delete_many({"user_id": u["id"]})
            db.pets.delete_many({"user_id": u["id"]})
            db.users.delete_one({"id": u["id"]})


# --- Startup / health
class TestHealth:
    def test_home(self):
        r = requests.get(f"{API}/")
        assert r.status_code == 200 and "PawCare" in r.text

    def test_login_page(self):
        r = requests.get(f"{API}/login")
        assert r.status_code == 200 and 'name="username_or_email"' in r.text

    def test_demo_login(self):
        s = new_session()
        r = login_user(s, "demouser", "Demo@12345")
        assert r.url.endswith("/api/dashboard")


# --- Auth
class TestAuth:
    def test_case_insensitive_username(self, user):
        s = new_session()
        r = login_user(s, user["username"].upper())
        assert r.url.endswith("/api/dashboard")

    def test_case_insensitive_email(self, user):
        s = new_session()
        r = login_user(s, user["email"].upper())
        assert r.url.endswith("/api/dashboard")

    def test_wrong_password(self, user):
        s = new_session()
        r = login_user(s, user["username"], "wrongpass1")
        assert r.url.endswith("/api/login")

    def test_duplicate_username_case_insensitive(self, user):
        s = new_session()
        token = csrf_from(s.get(f"{API}/register").text)
        r = s.post(f"{API}/register", data={"csrf_token": token, "full_name": "TEST Dup",
                                           "username": user["username"].lower(), "email": f"dup_{uuid.uuid4().hex[:6]}@example.com",
                                           "password": PW, "confirm_password": PW}, allow_redirects=False)
        assert r.status_code == 200  # form re-rendered with error, no redirect

    def test_dashboard_requires_login(self):
        r = requests.get(f"{API}/dashboard", allow_redirects=False)
        assert r.status_code == 302 and "login" in r.headers["Location"]


# --- Pets
class TestPets:
    def test_add_and_delete_pet(self, user):
        s = user["s"]
        token = csrf_from(s.get(f"{API}/dashboard").text)
        r = s.post(f"{API}/pets", data={"csrf_token": token, "name": "TEST_Rex", "species": "Dog", "breed": "Beagle",
                                       "age": "3", "gender": "Male", "weight": "12.5"})
        assert r.status_code == 200 and "TEST_Rex" in r.text
        ids = re.findall(r'data-testid="pet-item-(\d+)"', r.text)
        assert ids
        pid = ids[0]
        token = csrf_from(r.text)
        r = s.post(f"{API}/pets/{pid}/delete", data={"csrf_token": token})
        assert r.status_code == 200 and f'pet-item-{pid}"' not in r.text


# --- Predictions, history, isolation
class TestPredictions:
    def test_form_prediction_history_stats(self, user):
        s = user["s"]
        token = csrf_from(s.get(f"{API}/predict").text)
        r = s.post(f"{API}/predict", data={"csrf_token": token, "pet_id": "0", "species": "Dog", "breed": "Beagle",
                                          "gender": "Male", "age": "4", "weight": "12", "duration_days": "3",
                                          "body_temperature": "39.5", "heart_rate": "110",
                                          "symptoms": ["Coughing", "Diarrhea"]}, allow_redirects=False)
        assert r.status_code == 302, r.text[:800]
        loc = r.headers["Location"]
        m = re.search(r"/history/(\d+)", loc)
        assert m
        pid = m.group(1)
        user["form_pid"] = pid
        d = s.get(f"{API}/history/{pid}")
        assert d.status_code == 200
        h = s.get(f"{API}/history")
        assert f'history-row-{pid}"' in h.text
        dash = s.get(f"{API}/dashboard").text
        assert f'recent-prediction-{pid}"' in dash
        assert re.search(r'data-testid="stat-total-predictions">\s*1\s*<', dash)
        assert re.search(r'data-testid="stat-form-predictions">\s*1\s*<', dash)

    def test_image_prediction(self, user):
        from PIL import Image
        s = user["s"]
        buf = io.BytesIO()
        Image.new("RGB", (224, 224), (180, 120, 90)).save(buf, "JPEG")
        buf.seek(0)
        token = csrf_from(s.get(f"{API}/image-diagnosis").text)
        r = s.post(f"{API}/image-diagnosis", data={"csrf_token": token, "pet_id": "0"},
                   files={"image": ("TEST_dog.jpg", buf, "image/jpeg")}, allow_redirects=False, timeout=120)
        assert r.status_code == 302, r.text[:800]
        pid = re.search(r"/history/(\d+)", r.headers["Location"]).group(1)
        user["image_pid"] = pid
        assert s.get(f"{API}/history/{pid}").status_code == 200
        img = s.get(f"{API}/history/{pid}/image")
        assert img.status_code == 200 and img.headers["Content-Type"].startswith("image/")
        assert f'history-row-{pid}"' in s.get(f"{API}/history").text

    def test_other_user_cannot_see(self, user):
        pid = user.get("form_pid")
        assert pid
        s2 = new_session()
        name2, _, r = register_user(s2)
        login_user(s2, name2)
        assert s2.get(f"{API}/history/{pid}").status_code == 404
        token = csrf_from(s2.get(f"{API}/history").text)
        assert s2.post(f"{API}/history/{pid}/delete", data={"csrf_token": token}).status_code == 404

    def test_delete_prediction(self, user):
        s = user["s"]
        pid = user.get("image_pid")
        assert pid
        token = csrf_from(s.get(f"{API}/history").text)
        r = s.post(f"{API}/history/{pid}/delete", data={"csrf_token": token})
        assert r.status_code == 200 and f'history-row-{pid}"' not in r.text
        assert s.get(f"{API}/history/{pid}").status_code == 404


# --- Chat
class TestChat:
    def test_chat_reply(self, user):
        s = user["s"]
        token = csrf_from(s.get(f"{API}/chat").text)
        r = s.post(f"{API}/chat/message", json={"message": "My dog is coughing, what should I do?", "history": []},
                   headers={"X-CSRFToken": token}, timeout=90)
        assert r.status_code == 200, r.text[:500]
        data = r.json()
        assert isinstance(data.get("reply"), str) and len(data["reply"]) > 10
        print("provider:", data.get("provider"))

    def test_chat_empty(self, user):
        s = user["s"]
        token = csrf_from(s.get(f"{API}/chat").text)
        r = s.post(f"{API}/chat/message", json={"message": "  "}, headers={"X-CSRFToken": token})
        assert r.status_code == 400

    def test_chat_without_csrf(self, user):
        r = user["s"].post(f"{API}/chat/message", json={"message": "hi"})
        assert r.status_code == 400


# --- Language preference
class TestLanguage:
    def test_language_persists_after_relogin(self):
        s = new_session()
        name, _, _ = register_user(s)
        login_user(s, name)
        r = s.get(f"{API}/language/hi?next=/api/dashboard")
        assert r.status_code == 200 and 'lang="hi"' in r.text
        logout(s)
        s2 = new_session()
        r = login_user(s2, name)
        assert r.url.endswith("/api/dashboard") and 'lang="hi"' in r.text
