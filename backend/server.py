"""
Emergent platform entry point (do not use for local development - use run.py).

The Emergent preview routes every URL that starts with /api to this server,
so the Flask app is mounted under /api. Flask's url_for() automatically adds
the /api prefix, so templates and routes need no changes.
"""

from pathlib import Path

from a2wsgi import WSGIMiddleware
from dotenv import load_dotenv
from starlette.applications import Starlette
from starlette.responses import RedirectResponse
from starlette.routing import Mount, Route

load_dotenv(Path(__file__).parent / ".env")
from pawcare import create_app  # noqa: E402

flask_app = create_app()

app = Starlette(routes=[
    Route("/api", lambda request: RedirectResponse("/api/")),
    Mount("/api", app=WSGIMiddleware(flask_app)),
])
