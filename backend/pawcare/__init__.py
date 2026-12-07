"""
PawCare AI Flask application factory.

`create_app()` builds the Flask app:
    - templates come from  frontend/templates/
    - CSS / JS come from   frontend/static/
    - routes are grouped in blueprints inside pawcare/routes/
"""

from flask import Flask, render_template
from flask_wtf.csrf import CSRFError

from .config import FRONTEND_DIR, Config
from .extensions import csrf, db, login_manager
from .services import language_service
from .services.language_service import t


def register_error_pages(app):
    """Friendly HTML pages for common errors (text comes from the translation files)."""

    @app.errorhandler(404)
    def not_found(_error):
        return render_template("error.html", code=404, message=t("error.not_found")), 404

    @app.errorhandler(413)
    def too_large(_error):
        return render_template("error.html", code=413, message=t("error.too_large")), 413

    @app.errorhandler(CSRFError)
    def csrf_failed(_error):
        return render_template("error.html", code=400, message=t("error.csrf")), 400


def register_language_helpers(app):
    """Make t(), term(), date/number formatting and the current language available in every template."""
    # Functions are Jinja "globals" so they also work inside imported macros (macros.html)
    app.jinja_env.globals.update(
        t=language_service.t, term=language_service.term, has_translation=language_service.has_translation,
        format_date=language_service.format_date, format_number=language_service.format_number)

    @app.context_processor
    def inject_language_helpers():
        language = language_service.get_language()
        return {
            "lang": language, "LANGUAGES": language_service.LANGUAGES,
            "speech_lang": language_service.SPEECH_CODES[language],
            "js_strings": language_service.js_strings(language),
        }


def create_app(test_config=None):
    app = Flask(__name__, template_folder=str(FRONTEND_DIR / "templates"),
                static_folder=str(FRONTEND_DIR / "static"))
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)

    db.init_app(app)
    login_manager.init_app(app)
    # Flask-Login passes login_message through this function -> translated text
    login_manager.login_message = "auth.login_required"
    login_manager.localize_callback = t
    csrf.init_app(app)

    from .routes import auth, chat, clinics, history, main, prediction
    for blueprint in (auth.bp, main.bp, prediction.bp, chat.bp, history.bp, clinics.bp):
        app.register_blueprint(blueprint)

    register_error_pages(app)
    register_language_helpers(app)

    for folder in ("UPLOAD_DIR", "REPORTS_DIR"):
        app.config[folder].mkdir(parents=True, exist_ok=True)

    with app.app_context():
        from . import models  # noqa: F401  (registers collections)
        try:
            db.create_all()  # creates indexes only; never drops data
        except Exception:
            app.logger.exception("Could not create MongoDB indexes (database unreachable?)")

    # Load the chatbot language-detection model ONCE at startup
    if language_service.load_language_detector() is None:
        app.logger.warning("models/language_detector.keras is missing - run notebooks/language_model.ipynb. "
                           "The chatbot will follow the selected site language only.")
    return app
