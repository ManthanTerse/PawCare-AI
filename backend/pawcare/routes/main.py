"""Home page, dashboard, pet records and contact page."""

from flask import Blueprint, abort, flash, redirect, render_template, url_for
from flask_login import current_user, login_required

from ..extensions import db
from ..forms import ContactForm, PetForm
from ..models import Pet, Prediction
from ..services.email_service import EmailNotConfiguredError, send_contact_email

bp = Blueprint("main", __name__)


@bp.route("/")
def home():
    return render_template("index.html")


@bp.route("/dashboard")
@login_required
def dashboard():
    """Stats, recent predictions and animal records of the logged-in user only."""
    my_predictions = Prediction.query.filter_by(user_id=current_user.id)
    stats = {
        "total": my_predictions.count(),
        "form": my_predictions.filter_by(prediction_type="form").count(),
        "image": my_predictions.filter_by(prediction_type="image").count(),
    }
    recent = my_predictions.order_by(Prediction.created_at.desc()).limit(5).all()
    pets = Pet.query.filter_by(user_id=current_user.id).order_by(Pet.created_at.desc()).all()
    return render_template("dashboard.html", stats=stats, recent=recent, pets=pets, pet_form=PetForm())


@bp.route("/pets", methods=["POST"])
@login_required
def add_pet():
    form = PetForm()
    if form.validate_on_submit():
        pet = Pet(user_id=current_user.id, name=form.name.data.strip(), species=form.species.data,
                  breed=(form.breed.data or "").strip() or None, age=form.age.data,
                  gender=form.gender.data or None, weight=form.weight.data)
        db.session.add(pet)
        db.session.commit()
        flash(f"{pet.name} was added to your animals.", "success")
    else:
        errors = "; ".join(f"{getattr(form, name).label.text}: {msgs[0]}" for name, msgs in form.errors.items())
        flash(f"Could not save the animal. {errors}", "danger")
    return redirect(url_for("main.dashboard") + "#pets")


@bp.route("/pets/<int:pet_id>/delete", methods=["POST"])
@login_required
def delete_pet(pet_id):
    pet = Pet.query.filter_by(id=pet_id, user_id=current_user.id).first() or abort(404)
    Prediction.query.filter_by(pet_id=pet.id, user_id=current_user.id).update({"pet_id": None})
    db.session.delete(pet)
    db.session.commit()
    flash("Animal record deleted.", "info")
    return redirect(url_for("main.dashboard") + "#pets")


@bp.route("/contact", methods=["GET", "POST"])
def contact():
    """Validate the form with Flask-WTF and e-mail it to the team via SMTP."""
    form = ContactForm()
    if current_user.is_authenticated and not form.is_submitted():
        form.name.data, form.email.data = current_user.full_name, current_user.email
    if form.validate_on_submit():
        try:
            send_contact_email(form.name.data.strip(), form.email.data.strip(), form.message.data.strip())
            flash("Thank you! Your message has been sent to the PawCare AI team.", "success")
            return redirect(url_for("main.contact"))
        except EmailNotConfiguredError as error:
            flash(str(error), "danger")
        except Exception:
            flash("Sorry, the message could not be sent right now. Please try again later.", "danger")
    return render_template("contact.html", form=form)
