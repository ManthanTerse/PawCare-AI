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


def register_error_pages(app):
    """Friendly HTML pages for common errors."""

    @app.errorhandler(404)
    def not_found(_error):
        return render_template("error.html", code=404, message="Page not found."), 404

    @app.errorhandler(413)
    def too_large(_error):
        return render_template("error.html", code=413, message="File too large. Maximum upload size is 5 MB."), 413

    @app.errorhandler(CSRFError)
    def csrf_failed(_error):
        return render_template("error.html", code=400, message="Your form session expired. Please go back and try again."), 400


def create_app(test_config=None):
    app = Flask(__name__, template_folder=str(FRONTEND_DIR / "templates"),
                static_folder=str(FRONTEND_DIR / "static"))
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)

    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)

    from .routes import auth, chat, history, main, prediction
    for blueprint in (auth.bp, main.bp, prediction.bp, chat.bp, history.bp):
        app.register_blueprint(blueprint)

    register_error_pages(app)

    for folder in ("UPLOAD_DIR", "REPORTS_DIR"):
        app.config[folder].mkdir(parents=True, exist_ok=True)

    with app.app_context():
        from . import models  # noqa: F401  (registers tables)
        db.create_all()
    return app
