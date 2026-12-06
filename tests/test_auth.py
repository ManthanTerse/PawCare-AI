"""Signup, login and protected-route tests."""

from conftest import login, register


def test_signup_redirects_to_login(client):
    response = register(client)
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


def test_duplicate_username_is_rejected(client):
    register(client)
    response = register(client, email="other@example.com")
    assert b"already taken" in response.data


def test_login_redirects_to_dashboard(client):
    register(client)
    response = login(client)
    assert response.status_code == 302
    assert "/dashboard" in response.headers["Location"]
    dashboard = client.get("/dashboard")
    assert b"Hello, Test User" in dashboard.data


def test_wrong_password_fails(client):
    register(client)
    response = login(client, password="wrong-password")
    assert b"Invalid username/email or password" in response.data


def test_password_is_hashed(app, client):
    from pawcare.models import User

    register(client)
    with app.app_context():
        user = User.query.filter_by(username="tester").first()
        assert user.password_hash != "Password123"
        assert user.check_password("Password123")


def test_protected_routes_require_login(client):
    for url in ["/dashboard", "/predict", "/image-diagnosis", "/chat", "/history", "/history/1"]:
        response = client.get(url)
        assert response.status_code == 302, url
        assert "/login" in response.headers["Location"]


def test_users_cannot_see_each_others_predictions(app, client):
    from pawcare.extensions import db
    from pawcare.models import Prediction, User

    register(client, "alice", "alice@example.com")
    register(client, "bob", "bob@example.com")
    with app.app_context():
        alice = User.query.filter_by(username="alice").first()
        prediction = Prediction(user_id=alice.id, prediction_type="form", predicted_disease="Test", confidence=50.0, top_predictions=[])
        db.session.add(prediction)
        db.session.commit()
        prediction_id = prediction.id

    login(client, "bob")
    assert client.get(f"/history/{prediction_id}").status_code == 404
    assert client.get(f"/history/{prediction_id}/pdf").status_code == 404
