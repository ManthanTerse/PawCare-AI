"""
Flask-WTF forms. Every form automatically includes a CSRF token.

Choices that depend on the dataset (species, breeds, symptoms) are filled in
by the route from the saved model metadata, so nothing is hard-coded here.
"""

from flask_wtf import FlaskForm
from flask_wtf.file import FileAllowed, FileField, FileRequired
from wtforms import (EmailField, FloatField, IntegerField, PasswordField, SelectField,
                     SelectMultipleField, StringField, SubmitField, TextAreaField)
from wtforms.validators import DataRequired, Email, EqualTo, Length, NumberRange, Optional, Regexp

from .services.dataset_info import SPECIES_IN_DATASET


class RegistrationForm(FlaskForm):
    full_name = StringField("Full name", validators=[DataRequired(), Length(2, 120)])
    username = StringField("Username", validators=[
        DataRequired(), Length(3, 40),
        Regexp(r"^[A-Za-z0-9_.]+$", message="Use letters, numbers, dots or underscores only.")])
    email = EmailField("Email", validators=[DataRequired(), Email(), Length(max=160)])
    password = PasswordField("Password", validators=[DataRequired(), Length(min=8, message="Use at least 8 characters.")])
    confirm_password = PasswordField("Confirm password", validators=[DataRequired(), EqualTo("password", "Passwords must match.")])
    submit = SubmitField("Create account")


class LoginForm(FlaskForm):
    username_or_email = StringField("Username or email", validators=[DataRequired(), Length(max=160)])
    password = PasswordField("Password", validators=[DataRequired()])
    submit = SubmitField("Log in")


class PetForm(FlaskForm):
    name = StringField("Animal name", validators=[DataRequired(), Length(1, 80)])
    species = SelectField("Species", choices=[(s, s) for s in SPECIES_IN_DATASET], validators=[DataRequired()])
    breed = StringField("Breed", validators=[Optional(), Length(max=80)])
    age = FloatField("Age (years)", validators=[Optional(), NumberRange(0, 50)])
    gender = SelectField("Gender", choices=[("", "Not specified"), ("Male", "Male"), ("Female", "Female")], validators=[Optional()])
    weight = FloatField("Weight (kg)", validators=[Optional(), NumberRange(0.05, 2000)])
    submit = SubmitField("Save animal")


class SymptomPredictionForm(FlaskForm):
    pet_id = SelectField("Link to one of my animals (optional)", coerce=int, validators=[Optional()])
    species = SelectField("Species", validators=[DataRequired()])
    breed = SelectField("Breed", validators=[DataRequired()], validate_choice=False)
    gender = SelectField("Gender", validators=[DataRequired()])
    age = IntegerField("Age (years)", validators=[DataRequired(), NumberRange(0, 40)])
    weight = FloatField("Weight (kg)", validators=[DataRequired(), NumberRange(0.1, 1500)])
    duration_days = IntegerField("Symptoms duration (days)", validators=[DataRequired(), NumberRange(1, 90)])
    body_temperature = FloatField("Body temperature (°C)", validators=[DataRequired(), NumberRange(34, 44)])
    heart_rate = IntegerField("Heart rate (beats/min)", validators=[DataRequired(), NumberRange(20, 300)])
    symptoms = SelectMultipleField("Symptoms", validators=[DataRequired(message="Select at least one symptom.")])
    submit = SubmitField("Predict disease")


class ImageDiagnosisForm(FlaskForm):
    pet_id = SelectField("Link to one of my animals (optional)", coerce=int, validators=[Optional()])
    image = FileField("Animal image", validators=[
        FileRequired("Please choose an image."),
        FileAllowed(["jpg", "jpeg", "png", "webp"], "Only JPG, PNG or WEBP images are allowed.")])
    submit = SubmitField("Diagnose image")


class ContactForm(FlaskForm):
    name = StringField("Name", validators=[DataRequired(), Length(2, 120)])
    email = EmailField("Email", validators=[DataRequired(), Email()])
    message = TextAreaField("Message", validators=[DataRequired(), Length(10, 3000)])
    submit = SubmitField("Send message")
