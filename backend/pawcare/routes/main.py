"""Home page, dashboard, pet records and contact page."""

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, session, url_for
from flask_login import current_user, login_required

from ..extensions import db
from ..forms import ContactForm, PetForm
from ..models import Pet, Prediction
from ..services.email_service import EmailNotConfiguredError, send_contact_email
from ..services.language_service import LANGUAGES, t

bp = Blueprint("main", __name__)


@bp.route("/language/<code>")
def set_language(code):
    """
    Navbar language switcher: save the choice and go back to the same page.

    Saved in the session for everyone, and in User.preferred_language for
    logged-in users so it comes back at the next login.
    """
    if code in LANGUAGES:
        session["lang"] = code
        if current_user.is_authenticated:
            current_user.preferred_language = code
            db.session.commit()
    next_page = request.args.get("next", "")
    if not next_page.startswith("/") or next_page.startswith("//"):
        next_page = url_for("main.home")
    return redirect(next_page)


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
        flash(t("dashboard.pet_added", name=pet.name), "success")
    else:
        errors = "; ".join(f"{getattr(form, name).label.text}: {msgs[0]}" for name, msgs in form.errors.items())
        flash(f"{t('dashboard.pet_not_saved')} {errors}", "danger")
    return redirect(url_for("main.dashboard") + "#pets")


@bp.route("/pets/<int:pet_id>/delete", methods=["POST"])
@login_required
def delete_pet(pet_id):
    pet = Pet.query.filter_by(id=pet_id, user_id=current_user.id).first() or abort(404)
    Prediction.query.filter_by(pet_id=pet.id, user_id=current_user.id).update({"pet_id": None})
    db.session.delete(pet)
    db.session.commit()
    flash(t("dashboard.pet_deleted"), "info")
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
            flash(t("contact.sent"), "success")
            return redirect(url_for("main.contact"))
        except EmailNotConfiguredError as error:
            current_app.logger.error("Contact e-mail not configured: %s", error)
            flash(t("contact.not_configured"), "danger")
        except Exception:
            current_app.logger.exception("Contact e-mail could not be sent")
            flash(t("contact.failed"), "danger")
    return render_template("contact.html", form=form)
