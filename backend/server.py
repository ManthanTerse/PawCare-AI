"""
Emergent platform entry point (do not use for local development - use run.py).

The Emergent preview routes every URL that starts with /api to this server,
so the Flask app is mounted under /api. Flask's url_for() automatically adds
the /api prefix, so templates and routes need no changes.
"""

import os
import shutil
import subprocess
from pathlib import Path

from a2wsgi import WSGIMiddleware
from dotenv import load_dotenv
from starlette.applications import Starlette
from starlette.responses import RedirectResponse
from starlette.routing import Mount, Route

load_dotenv(Path(__file__).parent / ".env")
LOCAL_PG_DATA = Path("/root/pgdata")


def start_workspace_postgres():
    """Start the PostgreSQL server installed in this workspace if it is not running."""
    pg_bins = sorted(Path("/usr/lib/postgresql").glob("*/bin/pg_ctl"))
    if not LOCAL_PG_DATA.exists() or not pg_bins or not shutil.which("su"):
        return
    pg_ctl = str(pg_bins[-1])
    status = subprocess.run(["su", "postgres", "-c", f"{pg_ctl} -D {LOCAL_PG_DATA} status"], capture_output=True)
    if status.returncode != 0:
        subprocess.run(["su", "postgres", "-c",
                        f"{pg_ctl} -D {LOCAL_PG_DATA} -l {LOCAL_PG_DATA}/server.log -o '-k /tmp -p 5432' -w start"],
                       capture_output=True)


if "localhost" in os.environ.get("DATABASE_URL", ""):
    start_workspace_postgres()

from pawcare import create_app  # noqa: E402

flask_app = create_app()

app = Starlette(routes=[
    Route("/api", lambda request: RedirectResponse("/api/")),
    Mount("/api", app=WSGIMiddleware(flask_app)),
])
