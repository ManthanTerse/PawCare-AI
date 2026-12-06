"""Prediction history, result page, uploaded images and PDF reports (owner only)."""

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, send_file, url_for
from flask_login import current_user, login_required

from ..extensions import db
from ..models import Prediction
from ..services.pdf_service import PdfToolMissingError, build_report
from ..services.translation_service import translate_report_texts

bp = Blueprint("history", __name__)


def get_my_prediction_or_404(prediction_id):
    """Users can only ever load their OWN predictions."""
    return Prediction.query.filter_by(id=prediction_id, user_id=current_user.id).first() or abort(404)


@bp.route("/history")
@login_required
def history():
    predictions = (Prediction.query.filter_by(user_id=current_user.id)
                   .order_by(Prediction.created_at.desc()).all())
    return render_template("history.html", predictions=predictions)


@bp.route("/history/<int:prediction_id>")
@login_required
def view_prediction(prediction_id):
    prediction = get_my_prediction_or_404(prediction_id)
    return render_template("prediction_detail.html", prediction=prediction)


@bp.route("/history/<int:prediction_id>/image")
@login_required
def prediction_image(prediction_id):
    prediction = get_my_prediction_or_404(prediction_id)
    if not prediction.image_filename:
        abort(404)
    image_path = current_app.config["UPLOAD_DIR"] / prediction.image_filename
    if not image_path.exists():
        abort(404)
    return send_file(image_path, mimetype="image/jpeg")


@bp.route("/history/<int:prediction_id>/pdf")
@login_required
def download_pdf(prediction_id):
    """?lang=hi gives a Hindi report, anything else an English report."""
    prediction = get_my_prediction_or_404(prediction_id)
    language = "hi" if request.args.get("lang") == "hi" else "en"
    image_path = (current_app.config["UPLOAD_DIR"] / prediction.image_filename) if prediction.image_filename else None
    try:
        translations = translate_report_texts(prediction) if language == "hi" else None
        if language == "hi" and not translations:
            flash("Hindi translation of the disease and medicine text was unavailable, so those parts stay in English.", "warning")
        pdf_path = build_report(prediction, current_user, current_app.config["REPORTS_DIR"], image_path,
                                language=language, translations=translations)
    except PdfToolMissingError as error:
        flash(str(error), "danger")
        return redirect(url_for("history.view_prediction", prediction_id=prediction.id))
    except Exception:
        current_app.logger.exception("PDF generation failed")
        flash("The PDF report could not be generated. Please try again.", "danger")
        return redirect(url_for("history.view_prediction", prediction_id=prediction.id))
    return send_file(pdf_path, mimetype="application/pdf", as_attachment=True,
                     download_name=f"PawCare_Report_{prediction.id}{'_Hindi' if language == 'hi' else ''}.pdf")


@bp.route("/history/<int:prediction_id>/delete", methods=["POST"])
@login_required
def delete_prediction(prediction_id):
    prediction = get_my_prediction_or_404(prediction_id)
    if prediction.image_filename:
        (current_app.config["UPLOAD_DIR"] / prediction.image_filename).unlink(missing_ok=True)
    db.session.delete(prediction)
    db.session.commit()
    flash("Prediction deleted.", "info")
    return redirect(url_for("history.history"))
