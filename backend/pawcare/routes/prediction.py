"""
Form-based prediction (ML boosting model) and image diagnosis (CNN).

Frontend -> Flask connection:
    The HTML <form> in predict_form.html / image_diagnosis.html POSTs to the
    routes below. The route validates the form, calls the model service,
    saves a Prediction row and redirects to the result page.
"""

import uuid

from flask import Blueprint, current_app, flash, redirect, render_template, url_for
from flask_login import current_user, login_required

from ..extensions import db
from ..forms import ImageDiagnosisForm, SymptomPredictionForm
from ..models import Pet, Prediction
from ..services.cnn_service import CnnNotReadyError, InvalidImageError, get_image_classifier, load_rgb_image
from ..services.cnn_service import species_from_label as cnn_species_from_label
from ..services.language_service import t, term
from ..services.ml_service import ModelNotReadyError, get_disease_predictor

bp = Blueprint("prediction", __name__)


def my_pet_choices():
    pets = Pet.query.filter_by(user_id=current_user.id).order_by(Pet.name).all()
    return pets, [(0, t("form.no_pet"))] + [(p.id, f"{p.name} ({term('species', p.species)})") for p in pets]


def owned_pet_id(pet_id):
    """Return pet_id only if the pet belongs to the current user."""
    if pet_id and Pet.query.filter_by(id=pet_id, user_id=current_user.id).first():
        return pet_id
    return None


def fill_form_choices(form, metadata):
    """Dropdown/checkbox options come from the saved model metadata (= the real CSV)."""
    # (value, label): values stay English for the model, labels follow the language
    form.species.choices = [(s, term("species", s)) for s in metadata["species"]]
    all_breeds = sorted({b for breeds in metadata["breeds_by_species"].values() for b in breeds})
    form.breed.choices = [(b, b) for b in all_breeds]
    form.gender.choices = [(g, term("genders", g)) for g in metadata["genders"]]
    form.symptoms.choices = [(s, term("symptoms", s)) for s in metadata["symptoms"]]


@bp.route("/predict", methods=["GET", "POST"])
@login_required
def predict_form():
    try:
        predictor = get_disease_predictor()
    except ModelNotReadyError as error:
        current_app.logger.error(str(error))
        return render_template("predict_form.html", model_error=t("predict.model_missing"), form=None)

    metadata = predictor.metadata
    form = SymptomPredictionForm()
    pets, form.pet_id.choices = my_pet_choices()
    fill_form_choices(form, metadata)

    if not form.is_submitted():
        ranges = metadata["numeric_ranges"]
        form.age.data = int(ranges["Age"]["median"])
        form.duration_days.data = int(ranges["Duration_Days"]["median"])
        form.body_temperature.data = ranges["Body_Temperature_C"]["median"]
        form.heart_rate.data = int(ranges["Heart_Rate"]["median"])

    if form.validate_on_submit():
        if form.breed.data not in metadata["breeds_by_species"].get(form.species.data, []):
            form.breed.errors = [t("validation.breed_species")]
        else:
            return save_form_prediction(form, predictor)

    return render_template("predict_form.html", form=form, pets=pets, metadata=metadata, model_error=None)


def save_form_prediction(form, predictor):
    """Run the model, store the result for this user and open the result page."""
    form_values = {
        "species": form.species.data, "breed": form.breed.data, "gender": form.gender.data,
        "age": form.age.data, "weight": form.weight.data, "duration_days": form.duration_days.data,
        "body_temperature": form.body_temperature.data, "heart_rate": form.heart_rate.data,
        "symptoms": form.symptoms.data,
    }
    top_diseases = predictor.predict_top_diseases(form_values, top_k=5)
    best = top_diseases[0]
    prediction = Prediction(
        user_id=current_user.id, pet_id=owned_pet_id(form.pet_id.data), prediction_type="form",
        species=form_values["species"], breed=form_values["breed"],
        input_details={key: value for key, value in form_values.items() if key not in ("species", "breed")},
        predicted_disease=best["disease"], confidence=best["probability"],
        top_predictions=top_diseases, medicine_suggestion=best["medicine"])
    db.session.add(prediction)
    db.session.commit()
    return redirect(url_for("history.view_prediction", prediction_id=prediction.id))


@bp.route("/image-diagnosis", methods=["GET", "POST"])
@login_required
def image_diagnosis():
    form = ImageDiagnosisForm()
    pets, form.pet_id.choices = my_pet_choices()
    try:
        classifier = get_image_classifier()
    except CnnNotReadyError as error:
        current_app.logger.error(str(error))
        return render_template("image_diagnosis.html", form=form, model_error=t("image.model_missing"), cnn_meta=None)

    if form.validate_on_submit():
        try:
            rgb_image = load_rgb_image(form.image.data.stream)
        except InvalidImageError:
            form.image.errors = [t("image.invalid_image")]
        else:
            return save_image_prediction(form, classifier, rgb_image)
    return render_template("image_diagnosis.html", form=form, model_error=None, cnn_meta=classifier.metadata)


def species_from_label(label):
    """The dataset labels contain the species ('... in Dog', 'Feline ...')."""
    return cnn_species_from_label(label)


def save_image_prediction(form, classifier, rgb_image):
    pet_id = owned_pet_id(form.pet_id.data)
    pet = db.session.get(Pet, pet_id) if pet_id else None
    supported_species = classifier.metadata.get("species", ["Cat", "Dog"])
    if pet and pet.species not in supported_species:
        form.pet_id.errors = [t("image.unsupported_pet", supported=", ".join(term("species", s) for s in supported_species),
                                name=pet.name, species=term("species", pet.species))]
        return render_template("image_diagnosis.html", form=form, model_error=None, cnn_meta=classifier.metadata)

    top_diseases = classifier.predict_top_diseases(rgb_image, top_k=3, species=pet.species if pet else None)
    try:
        predictor = get_disease_predictor()
    except ModelNotReadyError:
        predictor = None
    for item in top_diseases:
        # Only use a medicine text if the CSV contains the same disease name
        item_species = species_from_label(item["disease"])
        base_name = item["disease"].replace(" in Dog", "").replace(" in Cat", "")
        item["medicine"] = predictor and (predictor.medicine_for(item["disease"], item_species)
                                          or predictor.medicine_for(base_name, item_species))

    filename = f"{uuid.uuid4().hex}.jpg"
    rgb_image.save(current_app.config["UPLOAD_DIR"] / filename, "JPEG", quality=90)

    best = top_diseases[0]
    prediction = Prediction(
        user_id=current_user.id, pet_id=pet_id, prediction_type="image",
        species=species_from_label(best["disease"]) or (pet.species if pet else None),
        breed=pet.breed if pet else None,
        input_details={"original_filename": form.image.data.filename[:120]},
        image_filename=filename, predicted_disease=best["disease"], confidence=best["probability"],
        top_predictions=top_diseases, medicine_suggestion=best["medicine"])
    db.session.add(prediction)
    db.session.commit()
    return redirect(url_for("history.view_prediction", prediction_id=prediction.id))
