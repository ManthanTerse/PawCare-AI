"""
Flask-WTF forms. Every form automatically includes a CSRF token.

Labels and error messages use lazy_t("key"): the text is looked up in
frontend/translations/<language>.json only when the page is shown, so the
same form works in English, Hindi and Marathi.

Choices that depend on the dataset (species, breeds, symptoms) are filled in
by the route from the saved model metadata, so nothing is hard-coded here.
"""

from flask_wtf import FlaskForm
from flask_wtf.file import FileAllowed, FileField, FileRequired
from wtforms import (EmailField, FloatField, IntegerField, PasswordField, SelectField,
                     SelectMultipleField, StringField, SubmitField, TextAreaField)
from wtforms.validators import DataRequired, Email, EqualTo, Length, NumberRange, Optional, Regexp

from .services.dataset_info import SPECIES_IN_DATASET
from .services.language_service import lazy_t, t, term

# WTForms' own built-in messages -> our translation keys
WTFORMS_MESSAGES = {
    "Not a valid integer value.": "validation.number",
    "Not a valid float value.": "validation.number",
    "Not a valid choice.": "validation.invalid_choice",
    "This field is required.": "validation.required",
}


class FormTranslations:
    """Tiny gettext-style object that WTForms calls for its built-in messages."""

    def gettext(self, text):
        return t(WTFORMS_MESSAGES[text]) if text in WTFORMS_MESSAGES else text

    def ngettext(self, singular, plural, count):
        return self.gettext(singular if count == 1 else plural)


class TranslatedForm(FlaskForm):
    class Meta:
        def get_translations(self, form):
            return FormTranslations()


REQUIRED = lazy_t("validation.required")


def required():
    return DataRequired(message=REQUIRED)


def length(minimum=-1, maximum=-1):
    key = "validation.length_between" if minimum > 0 else "validation.length_max"
    return Length(minimum, maximum, message=lazy_t(key))


def number_range(minimum, maximum):
    return NumberRange(minimum, maximum, message=lazy_t("validation.number_range"))


class RegistrationForm(TranslatedForm):
    full_name = StringField(lazy_t("form.full_name"), validators=[required(), length(2, 120)])
    username = StringField(lazy_t("form.username"), validators=[
        required(), length(3, 40),
        Regexp(r"^[A-Za-z0-9_.]+$", message=lazy_t("validation.username_chars"))])
    email = EmailField(lazy_t("form.email"), validators=[required(), Email(message=lazy_t("validation.email")), length(maximum=160)])
    password = PasswordField(lazy_t("form.password"), validators=[required(), Length(min=8, message=lazy_t("validation.min_password"))])
    confirm_password = PasswordField(lazy_t("form.confirm_password"), validators=[
        required(), EqualTo("password", message=lazy_t("validation.passwords_match"))])
    submit = SubmitField(lazy_t("auth.create_button"))


class LoginForm(TranslatedForm):
    username_or_email = StringField(lazy_t("form.username_or_email"), validators=[required(), length(maximum=160)])
    password = PasswordField(lazy_t("form.password"), validators=[required()])
    submit = SubmitField(lazy_t("auth.login_button"))


class PetForm(TranslatedForm):
    name = StringField(lazy_t("form.animal_name"), validators=[required(), length(1, 80)])
    species = SelectField(lazy_t("form.species"), validators=[required()])
    breed = StringField(lazy_t("form.breed"), validators=[Optional(), length(maximum=80)])
    age = FloatField(lazy_t("form.age_years"), validators=[Optional(), number_range(0, 50)])
    gender = SelectField(lazy_t("form.gender"), validators=[Optional()])
    weight = FloatField(lazy_t("form.weight_kg"), validators=[Optional(), number_range(0.05, 2000)])
    submit = SubmitField(lazy_t("dashboard.save_animal"))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # values stay English (stored in the database), labels follow the language
        self.species.choices = [(s, term("species", s)) for s in SPECIES_IN_DATASET]
        self.gender.choices = [("", t("form.not_specified"))] + [(g, term("genders", g)) for g in ("Male", "Female")]


class SymptomPredictionForm(TranslatedForm):
    pet_id = SelectField(lazy_t("form.link_pet"), coerce=int, validators=[Optional()])
    species = SelectField(lazy_t("form.species"), validators=[required()])
    breed = SelectField(lazy_t("form.breed"), validators=[required()], validate_choice=False)
    gender = SelectField(lazy_t("form.gender"), validators=[required()])
    age = IntegerField(lazy_t("form.age_years"), validators=[required(), number_range(0, 40)])
    weight = FloatField(lazy_t("form.weight_kg"), validators=[required(), number_range(0.1, 1500)])
    duration_days = IntegerField(lazy_t("form.duration_days"), validators=[required(), number_range(1, 90)])
    body_temperature = FloatField(lazy_t("form.body_temperature"), validators=[required(), number_range(34, 44)])
    heart_rate = IntegerField(lazy_t("form.heart_rate"), validators=[required(), number_range(20, 300)])
    symptoms = SelectMultipleField(lazy_t("common.symptoms"), validators=[DataRequired(message=lazy_t("validation.select_symptom"))])
    submit = SubmitField(lazy_t("predict.submit"))


class ImageDiagnosisForm(TranslatedForm):
    pet_id = SelectField(lazy_t("form.link_pet"), coerce=int, validators=[Optional()])
    image = FileField(lazy_t("form.animal_image"), validators=[
        FileRequired(lazy_t("validation.choose_image")),
        FileAllowed(["jpg", "jpeg", "png", "webp"], lazy_t("validation.image_types"))])
    submit = SubmitField(lazy_t("image.submit"))


class ContactForm(TranslatedForm):
    name = StringField(lazy_t("form.name"), validators=[required(), length(2, 120)])
    email = EmailField(lazy_t("form.email"), validators=[required(), Email(message=lazy_t("validation.email"))])
    message = TextAreaField(lazy_t("form.message"), validators=[required(), length(10, 3000)])
    submit = SubmitField(lazy_t("contact.send"))
