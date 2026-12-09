import os
import sys
import tempfile

import pytest

# Point the app at a throwaway database *before* it is imported,
# so tests never touch your real bookshelf.db.
os.environ["DATABASE_PATH"] = os.path.join(tempfile.mkdtemp(), "import.db")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import app as app_module  # noqa: E402
import database as db  # noqa: E402

FAKE_BOOKS = [
    {
        "ol_key": "/works/OL893415W", "title": "Dune", "author": "Frank Herbert",
        "year": 1965, "pages": 604, "genre": "Science fiction",
        "cover": "https://example.com/dune.jpg", "cover_url": "https://example.com/dune.jpg",
    },
]


@pytest.fixture
def client(tmp_path, monkeypatch):
    """A test client with a fresh, empty database and a fake book search."""
    monkeypatch.setattr(db, "DB_NAME", str(tmp_path / "test.db"))
    db.init_table()
    # Don't call the real Open Library API in tests
    monkeypatch.setattr(app_module, "fetch_books", lambda query: FAKE_BOOKS)
    app_module.app.config["TESTING"] = True
    return app_module.app.test_client()


def signup_and_login(client, username="anna", password="secret"):
    client.post("/signup", data={"username": username, "password": password})
    client.post("/login", data={"username": username, "password": password})


def book_form(**overrides):
    """The hidden form fields a book card sends."""
    book = FAKE_BOOKS[0]
    form = {key: "" if value is None else str(value) for key, value in book.items()}
    form.update(overrides)
    return form
