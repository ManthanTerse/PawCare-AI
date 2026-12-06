"""
Shared pytest fixtures.

Tests use a SEPARATE PostgreSQL database given by TEST_DATABASE_URL so your
real data is never touched. CSRF is switched off only inside tests.
"""

import io
import sys
from pathlib import Path

import pytest
from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND_DIR))
load_dotenv(BACKEND_DIR / ".env")

import os  # noqa: E402

from pawcare import create_app  # noqa: E402
from pawcare.extensions import db  # noqa: E402


@pytest.fixture()
def app():
    test_db = os.environ.get("TEST_DATABASE_URL")
    if not test_db:
        pytest.skip("TEST_DATABASE_URL is not set in backend/.env")
    # Safety: tests drop all tables, so never run them against the real database
    if test_db == os.environ.get("DATABASE_URL") or "test" not in test_db.rsplit("/", 1)[-1]:
        pytest.exit("TEST_DATABASE_URL must be a separate database whose name contains 'test'.")
    app = create_app({"TESTING": True, "WTF_CSRF_ENABLED": False, "SQLALCHEMY_DATABASE_URI": test_db})
    with app.app_context():
        db.drop_all()
        db.create_all()
    yield app
    with app.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


def register(client, username="tester", email="tester@example.com", password="Password123"):
    return client.post("/register", data={
        "full_name": "Test User", "username": username, "email": email,
        "password": password, "confirm_password": password})


def login(client, identifier="tester", password="Password123"):
    return client.post("/login", data={"username_or_email": identifier, "password": password})


@pytest.fixture()
def logged_in_client(client):
    register(client)
    login(client)
    return client


def make_image_bytes(color=(200, 120, 90), file_format="JPEG"):
    from PIL import Image

    buffer = io.BytesIO()
    Image.new("RGB", (160, 160), color).save(buffer, file_format)
    buffer.seek(0)
    return buffer
