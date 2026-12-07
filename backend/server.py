"""
Emergent platform entry point (do not use for local development - use run.py).

The Emergent preview routes every URL that starts with /api to this server,
so the Flask app is mounted under /api. Flask's url_for() automatically adds
the /api prefix, so templates and routes need no changes.
"""

import os
import shutil
import socket
import subprocess
from pathlib import Path

from a2wsgi import WSGIMiddleware
from dotenv import load_dotenv
from starlette.applications import Starlette
from starlette.responses import RedirectResponse
from starlette.routing import Mount, Route

load_dotenv(Path(__file__).parent / ".env")
LOCAL_PG_DATA = Path("/root/pgdata")


def postgres_accepts_connections():
    """True when something is listening on localhost:5432."""
    with socket.socket() as probe:
        probe.settimeout(1)
        return probe.connect_ex(("127.0.0.1", 5432)) == 0


def start_workspace_postgres():
    """Start the PostgreSQL server installed in this workspace if it is not running."""
    pg_bins = sorted(Path("/usr/lib/postgresql").glob("*/bin/pg_ctl"))
    if not LOCAL_PG_DATA.exists() or not pg_bins or not shutil.which("su") or postgres_accepts_connections():
        return
    # After a container restart a stale postmaster.pid can fool "pg_ctl status"; pg_ctl start handles it
    pg_ctl = str(pg_bins[-1])
    subprocess.run(["chmod", "o+x", "/root"], capture_output=True)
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
