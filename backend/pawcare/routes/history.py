"""Prediction history, result page, uploaded images and PDF reports (owner only)."""

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, send_file, url_for
from flask_login import current_user, login_required

from ..extensions import db
from ..models import Prediction
from ..services.language_service import LANGUAGES, get_language, t
from ..services.pdf_service import PdfToolMissingError, build_report

bp = Blueprint("history", __name__)


def get_my_prediction_or_404(prediction_id):
    """Users can only ever load their OWN predictions."""
    return Prediction.query.filter_by(id=prediction_id, user_id=current_user.id).first() or abort(404)


@bp.route("/history")
@login_required
def history():
    predictions = (Prediction.query.filter_by(user_id=current_user.id)
                   .order_by(Prediction.created_at.desc()).limit(200).all())  # newest 200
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
    """?lang=en|hi|mr picks the report language; default = the current site language."""
    prediction = get_my_prediction_or_404(prediction_id)
    language = request.args.get("lang") if request.args.get("lang") in LANGUAGES else get_language()
    image_path = (current_app.config["UPLOAD_DIR"] / prediction.image_filename) if prediction.image_filename else None
    try:
        pdf_path = build_report(prediction, current_user, current_app.config["REPORTS_DIR"], image_path, language=language)
    except PdfToolMissingError as error:
        current_app.logger.error(str(error))
        flash(t("pdf.missing_tool"), "danger")
        return redirect(url_for("history.view_prediction", prediction_id=prediction.id))
    except Exception:
        current_app.logger.exception("PDF generation failed")
        flash(t("pdf.failed"), "danger")
        return redirect(url_for("history.view_prediction", prediction_id=prediction.id))
    return send_file(pdf_path, mimetype="application/pdf", as_attachment=True,
                     download_name=f"PawCare_Report_{prediction.id}_{language}.pdf")


@bp.route("/history/<int:prediction_id>/delete", methods=["POST"])
@login_required
def delete_prediction(prediction_id):
    prediction = get_my_prediction_or_404(prediction_id)
    if prediction.image_filename:
        (current_app.config["UPLOAD_DIR"] / prediction.image_filename).unlink(missing_ok=True)
    db.session.delete(prediction)
    db.session.commit()
    flash(t("history.deleted"), "info")
    return redirect(url_for("history.history"))
