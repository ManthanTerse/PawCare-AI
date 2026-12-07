"""Flask extensions are created here once and attached to the app in create_app()."""

from flask_login import LoginManager
from flask_wtf import CSRFProtect

from .mongo import MongoDatabase

db = MongoDatabase()
login_manager = LoginManager()
csrf = CSRFProtect()

login_manager.login_view = "auth.login"
login_manager.login_message_category = "warning"
