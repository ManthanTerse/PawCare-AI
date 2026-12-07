"""
Database documents (MongoDB, see mongo.py).

User 1 ── * Pet
User 1 ── * Prediction  (a prediction can optionally be linked to a Pet)
"""

import re
from datetime import datetime, timezone

from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from .extensions import db, login_manager
from .mongo import Document, Field


def utc_now():
    return datetime.now(timezone.utc)


@db.register
class User(UserMixin, Document):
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

    @classmethod
    def find_by_username(cls, username):
        """Case-insensitive username lookup."""
        document = cls.collection().find_one(
            {"username": {"$regex": f"^{re.escape(username)}$", "$options": "i"}}, {"_id": 0})
        return cls.from_document(document) if document else None

    @property
    def pets(self):
        return Pet.query.filter_by(user_id=self.id).all()

    @property
    def predictions(self):
        return Prediction.query.filter_by(user_id=self.id).all()


@db.register
class Pet(Document):
    """An animal owned by a user. A user can have many animals."""

    collection_name = "pets"
    indexes = ["user_id"]
    user_id = Field()
    name = Field()
    species = Field()
    breed = Field()
    age = Field()
    gender = Field()
    weight = Field()
    created_at = Field(utc_now)


@db.register
class Prediction(Document):
    """One saved prediction (form-based or image-based)."""

    collection_name = "predictions"
    indexes = ["user_id", "created_at", [("user_id", 1), ("created_at", -1)]]
    user_id = Field()
    pet_id = Field()
    prediction_type = Field()  # "form" or "image"
    species = Field()
    breed = Field()
    input_details = Field(dict)  # symptoms, vitals or image info
    image_filename = Field()
    predicted_disease = Field()
    confidence = Field()  # 0-100 (%)
    top_predictions = Field(list)  # [{"disease", "probability", "medicine"}]
    medicine_suggestion = Field()
    created_at = Field(utc_now)

    @property
    def pet(self):
        return db.session.get(Pet, self.pet_id) if self.pet_id else None


@login_manager.user_loader
def load_user(user_id):
    """Flask-Login calls this to get the logged-in user from the session."""
    return db.session.get(User, user_id)
