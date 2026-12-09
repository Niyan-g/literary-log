import os
import sqlite3
from werkzeug.security import generate_password_hash, check_password_hash

# The database file lives next to this file, so the app finds it no matter
# which folder it is started from. DATABASE_PATH can override it (tests use this).
DB_NAME = os.environ.get(
    "DATABASE_PATH",
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "bookshelf.db"),
)


def get_connection():
    """Open a connection whose rows can be accessed by column name."""
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn


def init_table():
    """Create the tables if they don't exist yet."""
    conn = get_connection()
    conn.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            username      TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL
        )
    ''')
    conn.execute('''
        CREATE TABLE IF NOT EXISTS books (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id     INTEGER NOT NULL REFERENCES users(id),
            ol_key      TEXT NOT NULL,
            title       TEXT NOT NULL,
            author      TEXT,
            year        INTEGER,
            cover_url   TEXT,
            pages       INTEGER,
            genre       TEXT,
            status      TEXT NOT NULL DEFAULT 'want_to_read'
                        CHECK (status IN ('want_to_read', 'reading', 'finished')),
            is_liked    INTEGER NOT NULL DEFAULT 0,
            rating      INTEGER CHECK (rating BETWEEN 1 AND 5),
            review      TEXT,
            started_at  TEXT,
            finished_at TEXT,
            added_at    TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            UNIQUE (user_id, ol_key)
        )
    ''')
    conn.commit()
    conn.close()


# ---------------------------------------------------------------------------
# Users
# ---------------------------------------------------------------------------

def create_user(username, password):
    """Create a user with a hashed password. Returns False if the name is taken."""
    conn = get_connection()
    cursor = conn.cursor()
    hashed_pw = generate_password_hash(password)
    try:
        cursor.execute('''
            INSERT INTO users (username, password_hash)
            VALUES (?, ?)
        ''', (username, hashed_pw))
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()

def verify_user(username, password):
    """Verifies stored password hash and returns the integer user_id if valid, else None."""
    conn = get_connection()
    user = conn.execute('SELECT * FROM users WHERE username = ?', (username,)).fetchone()
    conn.close()

    if user and check_password_hash(user['password_hash'], password):
        return user['id']
    return None


def get_user_id(username):
    """Return the id of the user with this name, or None if there is none."""
    conn = get_connection()
    user = conn.execute('SELECT id FROM users WHERE username = ?', (username,)).fetchone()
    conn.close()
    return user['id'] if user else None


# ---------------------------------------------------------------------------
# Books
# ---------------------------------------------------------------------------

VALID_STATUSES = ('want_to_read', 'reading', 'finished')
VALID_RATINGS = (1, 2, 3, 4, 5)


def add_book(user_id, book, status='want_to_read'):
    """Save a book for a user. If the user already has it, do nothing.

    `book` is a dict from api_service.fetch_books().
    """
    conn = get_connection()
    conn.execute('''
        INSERT INTO books (user_id, ol_key, title, author, year, cover_url, pages, genre, status)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT (user_id, ol_key) DO NOTHING
    ''', (user_id, book['ol_key'], book['title'], book.get('author'), book.get('year'),
          book.get('cover_url'), book.get('pages'), book.get('genre'), status))
    conn.commit()
    conn.close()


def set_status(user_id, ol_key, status):
    """Move a book to another reading stage and record when it happened."""
    if status not in VALID_STATUSES:
        raise ValueError(f"Unknown status: {status}")

    conn = get_connection()
    if status == 'reading':
        # COALESCE keeps the old start date if there is one, so pressing
        # "reading" twice doesn't reset when you started.
        conn.execute('''
            UPDATE books SET status = ?, started_at = COALESCE(started_at, CURRENT_TIMESTAMP)
            WHERE user_id = ? AND ol_key = ?
        ''', (status, user_id, ol_key))
    elif status == 'finished':
        conn.execute('''
            UPDATE books SET status = ?, finished_at = CURRENT_TIMESTAMP
            WHERE user_id = ? AND ol_key = ?
        ''', (status, user_id, ol_key))
    else:
        conn.execute('''
            UPDATE books SET status = ?
            WHERE user_id = ? AND ol_key = ?
        ''', (status, user_id, ol_key))
    conn.commit()
    conn.close()


def toggle_like(user_id, ol_key):
    """Flip is_liked between 0 and 1 for this user's book."""
    conn = get_connection()
    conn.execute('''
        UPDATE books SET is_liked = NOT is_liked
        WHERE user_id = ? AND ol_key = ?
    ''', (user_id, ol_key))
    conn.commit()
    conn.close()


def set_rating(user_id, ol_key, rating):
    """Save a 1-5 star rating for this user's book. Only finished books can be rated.

    Returns True if the rating was saved, False if the book isn't finished.
    """
    if rating not in VALID_RATINGS:
        raise ValueError(f"Rating must be 1-5, got: {rating!r}")
    conn = get_connection()
    cursor = conn.execute('''
        UPDATE books SET rating = ?
        WHERE user_id = ? AND ol_key = ? AND status = 'finished'
    ''', (rating, user_id, ol_key))
    conn.commit()
    conn.close()
    return cursor.rowcount == 1


def set_review(user_id, ol_key, review):
    """Save the review text for this user's book. Only finished books can be reviewed.

    Returns True if the review was saved, False if the book isn't finished.
    """
    conn = get_connection()
    cursor = conn.execute('''
        UPDATE books SET review = ?
        WHERE user_id = ? AND ol_key = ? AND status = 'finished'
    ''', (review, user_id, ol_key))
    conn.commit()
    conn.close()
    return cursor.rowcount == 1


def get_books(user_id, status=None, liked=None, reviewed=None):
    """Return a user's books, optionally filtered.

    get_books(1)                      -> all books
    get_books(1, status='finished')   -> only finished books
    get_books(1, liked=True)          -> only liked books
    get_books(1, reviewed=True)       -> only books with a review
    """
    conditions = ["user_id = ?"]
    values = [user_id]

    if status is not None:
        conditions.append("status = ?")
        values.append(status)
    if liked is not None:
        conditions.append("is_liked = ?")
        values.append(1 if liked else 0)
    if reviewed:
        conditions.append("review IS NOT NULL AND review != ''")

    query = "SELECT * FROM books WHERE " + " AND ".join(conditions) + " ORDER BY added_at DESC"

    conn = get_connection()
    books = conn.execute(query, values).fetchall()
    conn.close()
    return books


def delete_book(user_id, book_id):
    """Remove a book from this user's shelf. Other users' books are never touched."""
    conn = get_connection()
    conn.execute("DELETE FROM books WHERE id = ? AND user_id = ?", (book_id, user_id))
    conn.commit()
    conn.close()
