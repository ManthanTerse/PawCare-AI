"""Signup, login and logout."""

from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from flask_login import current_user, login_required, login_user, logout_user
from sqlalchemy import func

from ..extensions import db
from ..forms import LoginForm, RegistrationForm
from ..models import User
from ..services.language_service import LANGUAGES, get_language, t

bp = Blueprint("auth", __name__)


@bp.route("/register", methods=["GET", "POST"])
def register():
    """Create an account, then send the user to the login page."""
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))
    form = RegistrationForm()
    if form.validate_on_submit():
        username = form.username.data.strip()
        email = form.email.data.strip().lower()
        if User.query.filter(func.lower(User.username) == username.lower()).first():
            form.username.errors.append(t("auth.username_taken"))
        elif User.query.filter_by(email=email).first():
            form.email.errors.append(t("auth.email_taken"))
        else:
            user = User(full_name=form.full_name.data.strip(), username=username, email=email,
                        preferred_language=get_language())
            user.set_password(form.password.data)
            db.session.add(user)
            db.session.commit()
            flash(t("auth.account_created"), "success")
            return redirect(url_for("auth.login"))
    return render_template("auth/register.html", form=form)


@bp.route("/login", methods=["GET", "POST"])
def login():
    """Log in with username or email, then go to the dashboard."""
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))
    form = LoginForm()
    if form.validate_on_submit():
        identifier = form.username_or_email.data.strip().lower()
        user = User.query.filter((func.lower(User.username) == identifier) | (User.email == identifier)).first()
        if user and user.check_password(form.password.data):
            login_user(user)
            # Restore the language this user chose last time
            if user.preferred_language in LANGUAGES:
                session["lang"] = user.preferred_language
            next_page = request.args.get("next", "")
            # Only allow redirects inside this site
            if next_page.startswith("/") and not next_page.startswith("//"):
                return redirect(next_page)
            return redirect(url_for("main.dashboard"))
        flash(t("auth.invalid_login"), "danger")
    return render_template("auth/login.html", form=form)


@bp.route("/logout", methods=["POST"])
@login_required
def logout():
    logout_user()
    session.pop("lang", None)  # the next person on this browser starts in English again
    flash(t("auth.logged_out"), "info")
    return redirect(url_for("main.home"))
