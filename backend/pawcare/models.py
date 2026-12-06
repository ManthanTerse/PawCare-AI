"""
Database tables (PostgreSQL via Flask-SQLAlchemy).

User 1 ── * Pet
User 1 ── * Prediction  (a prediction can optionally be linked to a Pet)
"""

from datetime import datetime, timezone

from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from .extensions import db, login_manager


def utc_now():
    return datetime.now(timezone.utc)


class User(UserMixin, db.Model):
    """A registered PawCare AI user."""

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(120), nullable=False)
    username = db.Column(db.String(40), unique=True, nullable=False, index=True)
    email = db.Column(db.String(160), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    preferred_language = db.Column(db.String(5), default="en")  # "en", "hi" or "mr"
    created_at = db.Column(db.DateTime(timezone=True), default=utc_now)

    pets = db.relationship("Pet", backref="owner", lazy=True, cascade="all, delete-orphan")
    predictions = db.relationship("Prediction", backref="owner", lazy=True, cascade="all, delete-orphan")

    def set_password(self, plain_password):
        """Store only a secure hash of the password (Werkzeug)."""
        self.password_hash = generate_password_hash(plain_password)

    def check_password(self, plain_password):
        return check_password_hash(self.password_hash, plain_password)


class Pet(db.Model):
    """An animal owned by a user. A user can have many animals."""

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    name = db.Column(db.String(80), nullable=False)
    species = db.Column(db.String(40), nullable=False)
    breed = db.Column(db.String(80))
    age = db.Column(db.Float)
    gender = db.Column(db.String(10))
    weight = db.Column(db.Float)
    created_at = db.Column(db.DateTime(timezone=True), default=utc_now)

    predictions = db.relationship("Prediction", backref="pet", lazy=True)


class Prediction(db.Model):
    """One saved prediction (form-based or image-based)."""

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    pet_id = db.Column(db.Integer, db.ForeignKey("pet.id", ondelete="SET NULL"), nullable=True)
    prediction_type = db.Column(db.String(10), nullable=False)  # "form" or "image"
    species = db.Column(db.String(40))
    breed = db.Column(db.String(80))
    input_details = db.Column(db.JSON, default=dict)  # symptoms, vitals or image info
    image_filename = db.Column(db.String(120))
    predicted_disease = db.Column(db.String(160), nullable=False)
    confidence = db.Column(db.Float)  # 0-100 (%)
    top_predictions = db.Column(db.JSON, default=list)  # [{"disease", "probability", "medicine"}]
    medicine_suggestion = db.Column(db.Text)
    created_at = db.Column(db.DateTime(timezone=True), default=utc_now, index=True)


@login_manager.user_loader
def load_user(user_id):
    """Flask-Login calls this to get the logged-in user from the session."""
    return db.session.get(User, int(user_id))
