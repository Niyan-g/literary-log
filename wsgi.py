"""Entry point for production servers (e.g. PythonAnywhere, gunicorn).

Locally you can keep running `python app.py`. In production the app must
have a real secret key, so we refuse to start without one instead of
silently falling back to the public development key.
"""
import os

if not os.environ.get("SECRET_KEY"):
    raise RuntimeError(
        "SECRET_KEY is not set. Set it to a long random value before starting the app."
    )

from app import app as application  # noqa: E402  (servers look for `application`)
