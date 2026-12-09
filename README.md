# 📖 Literary Log

[![Tests](https://github.com/Niyan-g/literary-log/actions/workflows/tests.yml/badge.svg)](https://github.com/Niyan-g/literary-log/actions/workflows/tests.yml)

A personal reading tracker in the spirit of Letterboxd, for books. Search millions of books, keep a shelf of what you want to read, are reading and have finished, and rate, like and review what you read.

**Live demo:** https://niyan.pythonanywhere.com (click **👀 Try the demo** to look around without signing up)

![Screenshot of Literary Log](docs/screenshot.png)

## Features

- **Search** books through the [Open Library](https://openlibrary.org/developers/api) API
- **Shelf with reading stages**: want to read → reading → finished, with start and finish dates recorded automatically
- **Likes, 1–5 star ratings and reviews** (ratings and reviews for finished books)
- **My Shelf page** with tabs: all, want to read, reading, finished, liked and reviews (reviews appear as flip cards)
- **User accounts** with hashed passwords; every user only sees and changes their own books
- **Read-only demo mode**: visitors can explore a sample shelf with one click, without an account

## Tech stack

- **Backend:** Python, Flask
- **Database:** SQLite
- **Frontend:** Jinja templates, HTML, CSS (no JavaScript framework)
- **External API:** Open Library Search API
- **Tests:** pytest

## Design decisions

- **One `books` table with a single `status` column.** A book is always in exactly one reading stage, so `status` is one column restricted to `want_to_read`, `reading` or `finished` (enforced by a database `CHECK` rule). Likes are a separate `is_liked` column because liking is independent of the reading stage. An earlier version stored both in one column, so liking a book removed it from the "read" list.
- **Rules live in the database.** `UNIQUE (user_id, ol_key)` prevents duplicate books even under double-clicks, and `CHECK` rules reject invalid statuses and ratings no matter which code path writes them.
- **Books are identified by their Open Library key**, not their title, so two different books with the same title never collide.
- **Dates for future statistics.** `started_at` and `finished_at` are recorded when the status changes, as groundwork for a yearly reading-statistics page.

## Security

- Passwords are hashed with Werkzeug (`generate_password_hash`), never stored in plain text.
- All SQL uses `?` placeholders, so user input can't change queries (SQL injection).
- Every query that reads or changes books filters by the logged-in user's ID.
- Jinja escapes all user text in templates, so reviews can't inject scripts (XSS).
- The session secret key comes from the `SECRET_KEY` environment variable; the production entry point (`wsgi.py`) refuses to start without it.

## How it was built

I came up with the idea and the features and built the first version with help from Gemini. I then reviewed and extended it with Claude through pull requests: redesigning the database (I designed the new schema), fixing bugs, adding automated tests and deploying it. I can explain every part of the code.

## Run it locally

Requires Python 3.10+.

```bash
git clone https://github.com/Niyan-g/literary-log.git
cd literary-log
python -m venv .venv
# Windows (PowerShell):
.venv\Scripts\Activate.ps1
# macOS / Linux:
source .venv/bin/activate

pip install -r requirements.txt
python app.py
```

Then open http://127.0.0.1:5000, sign up and start searching. The SQLite database (`bookshelf.db`) is created automatically.

### Optional: demo mode

To show a "Try the demo" button on the login page:

1. Sign up for an account (e.g. `demo`) and fill its shelf with books.
2. Set the environment variable `DEMO_USERNAME` to that account's name.

Visitors who click the button see that shelf but can't change anything. You can still edit it by logging in with the account's password.

## Run the tests

```bash
pip install -r requirements-dev.txt
python -m pytest
```

The tests use a temporary database and a fake book search, so they don't need internet access and never touch your real data. They also run automatically on GitHub for every push and pull request (see the badge at the top).

## Project structure

```
app.py            routes (pages and shelf actions)
database.py       all database access (users and books)
api_service.py    Open Library search
wsgi.py           entry point for production servers
templates/        Jinja templates (base layout, search, shelf, login, signup)
static/           CSS
tests/            pytest tests
.github/workflows GitHub Actions: runs the tests on every push
```

## Planned

- **Year in Pages**: a yearly statistics page (books and pages read per month, top authors and genres, favourite book)
- Editable finish dates, for logging books read in the past
- CSRF protection for forms
