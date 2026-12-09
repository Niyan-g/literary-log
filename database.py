import sqlite3
from werkzeug.security import generate_password_hash, check_password_hash

DB_NAME = "bookshelf.db"

def init_table():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS saved_books (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            author TEXT,
            year TEXT,
            cover_url TEXT,
            status TEXT DEFAULT 'Read',
            rating INTEGER DEFAULT 0,
            review TEXT,
            FOREIGN KEY(user_id) REFERENCES users(id))
    ''')

    try:
        cursor.execute("ALTER TABLE saved_books ADD COLUMN review TEXT")
    except sqlite3.OperationalError:
        pass 

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS readlist_books (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            author TEXT,
            year TEXT,
            cover_url TEXT
        )
    ''')

    cursor.execute('''
       CREATE TABLE IF NOT EXISTS users(
           id INTEGER PRIMARY KEY AUTOINCREMENT,
           username TEXT UNIQUE NOT NULL,
           password_hash TEXT NOT NULL
       )
    ''')

    # New single table that will replace saved_books and readlist_books
    cursor.execute('''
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

def create_user(username, password):
    conn = sqlite3.connect(DB_NAME)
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
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM users WHERE username = ?', (username,))
    user = cursor.fetchone()
    conn.close()
    
    if user and check_password_hash(user['password_hash'], password):
        return user['id']  # FIX: Return integer ID instead of True
    return None

def save_books(user_id, title, author, year, cover_url, status='Read', rating=0):
    if cover_url and str(cover_url).startswith('http://'):
        cover_url = str(cover_url).replace('http://', 'https://', 1)
        
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("SELECT id, cover_url, rating FROM saved_books WHERE user_id = ? AND title = ?", (user_id, title))
    existing = cursor.fetchone()
    
    if existing:
        final_cover = cover_url if cover_url else existing[1]
        # Use new rating if provided (greater than 0), otherwise keep existing rating
        final_rating = rating if rating > 0 else existing[2]
        
        cursor.execute(
            "UPDATE saved_books SET author = ?, year = ?, cover_url = ?, status = ?, rating = ? WHERE id = ?",
            (author, year, final_cover, status, final_rating, existing[0])
        )
    else:
        cursor.execute(
            "INSERT INTO saved_books (user_id, title, author, year, cover_url, status, rating) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (user_id, title, author, year, cover_url, status, rating)
        )
    conn.commit()
    conn.close()


def save_rating(user_id, title, author, year, cover_url, rating):
    """Updates or inserts a rating directly for a book."""
    if cover_url and str(cover_url).startswith('http://'):
        cover_url = str(cover_url).replace('http://', 'https://', 1)

    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM saved_books WHERE user_id = ? AND title = ?", (user_id, title))
    existing = cursor.fetchone()

    if existing:
        cursor.execute(
            "UPDATE saved_books SET rating = ? WHERE id = ?",
            (rating, existing[0])
        )
    else:
        cursor.execute(
            "INSERT INTO saved_books (user_id, title, author, year, cover_url, status, rating) VALUES (?, ?, ?, ?, ?, 'Read', ?)",
            (user_id, title, author, year, cover_url, rating)
        )
    conn.commit()
    conn.close()

def like_books(user_id, title, author, year, cover_url, status='Liked', rating=0):
    # Route through save_books to handle duplicate prevention and status updates seamlessly
    save_books(user_id, title, author, year, cover_url, status=status, rating=rating)

def unread_books(user_id, title, author, year, cover_url):
    if cover_url and cover_url.startswith('http://'):
        cover_url = cover_url.replace('http://', 'https://', 1)
        
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    # Don't add the same book to a user's readlist twice
    cursor.execute("SELECT 1 FROM readlist_books WHERE user_id = ? AND title = ?", (user_id, title))
    if cursor.fetchone() is None:
        cursor.execute('''
            INSERT INTO readlist_books (user_id, title, author, year, cover_url)
            VALUES (?, ?, ?, ?, ?)
        ''', (user_id, title, author, year, cover_url))
        conn.commit()
    conn.close()

def remove_saved_book(user_id, book_id):
    conn = sqlite3.connect(DB_NAME)
    conn.execute("DELETE FROM saved_books WHERE id = ? AND user_id = ?", (book_id, user_id))
    conn.commit()
    conn.close()

def remove_readlist_book(user_id, book_id):
    conn = sqlite3.connect(DB_NAME)
    conn.execute("DELETE FROM readlist_books WHERE id = ? AND user_id = ?", (book_id, user_id))
    conn.commit()
    conn.close()

def save_review(user_id, title, author, year, cover_url, review_text):
    if cover_url and str(cover_url).startswith('http://'):
        cover_url = str(cover_url).replace('http://', 'https://', 1)
        
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("SELECT id, cover_url FROM saved_books WHERE user_id = ? AND title = ?", (user_id, title))
    existing = cursor.fetchone()
    
    if existing:
        # Update review AND fill in cover_url if it was previously missing
        final_cover = cover_url if cover_url else existing[1]
        cursor.execute(
            "UPDATE saved_books SET review = ?, cover_url = ? WHERE id = ?",
            (review_text, final_cover, existing[0])
        )
    else:
        cursor.execute('''
            INSERT INTO saved_books (user_id, title, author, year, cover_url, status, review)
            VALUES (?, ?, ?, ?, ?, 'Read', ?)
        ''', (user_id, title, author, year, cover_url, review_text))
    conn.commit()
    conn.close()

def get_reviewed_books(user_id):
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM saved_books WHERE user_id = ? AND review IS NOT NULL AND review != ""', (user_id,))
    books = cursor.fetchall()
    conn.close()
    return books    

def get_unread_books(user_id):
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM readlist_books WHERE user_id = ?', (user_id,))
    books = cursor.fetchall()
    conn.close()
    return books

def get_all_saved_books(user_id):
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row 
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM saved_books WHERE user_id = ?', (user_id,))
    books = cursor.fetchall()
    conn.close()
    return books

def get_books_by_status(user_id, status_type):
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row  # FIX: Allows key-based access like book['cover_url'] in templates
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM saved_books WHERE user_id = ? AND status = ?', (user_id, status_type))
    books = cursor.fetchall()
    conn.close()
    return books

def get_liked_books(user_id):
    return get_books_by_status(user_id, 'Liked')

# ---------------------------------------------------------------------------
# New functions for the single `books` table
# ---------------------------------------------------------------------------

VALID_STATUSES = ('want_to_read', 'reading', 'finished')
VALID_RATINGS = (1, 2, 3, 4, 5)


def get_connection():
    """Open a connection whose rows can be accessed by column name."""
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn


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
    """Save a 1-5 star rating for this user's book. Only finished books can be rated."""
    if rating not in VALID_RATINGS:
        raise ValueError(f"Rating must be 1-5, got: {rating!r}")
    conn = get_connection()
    conn.execute('''
        UPDATE books SET rating = ?
        WHERE user_id = ? AND ol_key = ? AND status = 'finished'
    ''', (rating, user_id, ol_key))
    conn.commit()
    conn.close()


def set_review(user_id, ol_key, review):
    """Save the review text for this user's book. Only finished books can be reviewed."""
    conn = get_connection()
    conn.execute('''
        UPDATE books SET review = ?
        WHERE user_id = ? AND ol_key = ? AND status = 'finished'
    ''', (review, user_id, ol_key))
    conn.commit()
    conn.close()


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
