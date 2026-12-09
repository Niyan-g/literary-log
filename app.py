import os
from functools import wraps

from flask import Flask, render_template, request, redirect, url_for, session, flash

import database as db
from api_service import fetch_books

app = Flask(__name__)
# Read the secret key from the environment so sessions survive restarts and
# work no matter how the app is started (python app.py, flask run, gunicorn).
# The fallback is only for local development — never use it in production.
app.secret_key = os.environ.get("SECRET_KEY", "dev-only-change-me")

db.init_table()

# The tabs on the "My Shelf" page: URL name -> (label, filters for db.get_books)
SHELF_VIEWS = {
    'all':          ('All', {}),
    'want_to_read': ('Want to read', {'status': 'want_to_read'}),
    'reading':      ('Reading', {'status': 'reading'}),
    'finished':     ('Finished', {'status': 'finished'}),
    'liked':        ('Liked', {'liked': True}),
    'reviews':      ('Reviews', {'reviewed': True}),
}


def login_required(func):
    """Redirect to the login page unless the user is logged in."""
    @wraps(func)
    def wrapper(*args, **kwargs):
        if not session.get('logged_in'):
            return redirect(url_for('home'))
        result = func(*args, **kwargs)
        return result
    return wrapper


def demo_username():
    """Name of the read-only demo account, or None if demo mode is off.

    Set the DEMO_USERNAME environment variable to turn demo mode on.
    """
    return os.environ.get("DEMO_USERNAME") or None


def not_in_demo(func):
    """Block changes for visitors using the read-only demo account."""
    @wraps(func)
    def wrapper(*args, **kwargs):
        if session.get('is_demo'):
            flash('This is a read-only demo. Sign up to build your own shelf!')
            return go_back()
        return func(*args, **kwargs)
    return wrapper


def book_from_form():
    """Collect the book details sent by a form's hidden fields into a dict."""
    return {
        'ol_key': request.form.get('ol_key'),
        'title': request.form.get('title'),
        'author': request.form.get('author'),
        'year': request.form.get('year', type=int),
        'cover_url': request.form.get('cover_url'),
        'pages': request.form.get('pages', type=int),
        'genre': request.form.get('genre'),
    }


def go_back():
    """Send the user back to the page they came from (or home)."""
    return redirect(request.referrer or url_for('home'))


# ---------------------------------------------------------------------------
# Pages
# ---------------------------------------------------------------------------

@app.route('/')
def home():
    if not session.get('logged_in'):
        return render_template('login.html', demo_enabled=demo_username() is not None)
    search_query = request.args.get('q', 'subject:classics')
    books = fetch_books(search_query)
    # The user's saved books by key, so search results can show
    # "already on your shelf", liked, etc.
    shelf = {book['ol_key']: book for book in db.get_books(session['user_id'])}
    return render_template('index.html', books=books, shelf=shelf,
                           query=request.args.get('q', ''))


@app.route('/shelf')
@login_required
def shelf():
    view = request.args.get('view', 'all')
    if view not in SHELF_VIEWS:
        view = 'all'
    label, filters = SHELF_VIEWS[view]
    books = db.get_books(session['user_id'], **filters)
    return render_template('shelf.html', books=books, view=view, views=SHELF_VIEWS)


# ---------------------------------------------------------------------------
# Accounts
# ---------------------------------------------------------------------------

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        if not username or not password:
            flash('Please fill out all fields!')
            return render_template('signup.html')

        if db.create_user(username, password):
            flash('Account created successfully! Please log in.')
            return redirect(url_for('home'))
        flash('Username already exists. Try another.')

    return render_template('signup.html')


@app.route('/login', methods=['POST'])
def login():
    username = request.form.get('username')
    password = request.form.get('password')
    user_id = db.verify_user(username, password)

    if user_id:
        session['logged_in'] = True
        session['username'] = username
        session['user_id'] = user_id
        return redirect(url_for('home'))

    flash('Invalid username or password!')
    return redirect(url_for('home'))


@app.route('/demo', methods=['POST'])
def demo_login():
    """Log a visitor into the read-only demo account, no password needed."""
    name = demo_username()
    user_id = db.get_user_id(name) if name else None
    if user_id is None:
        flash('The demo is not available right now.')
        return redirect(url_for('home'))

    session.clear()
    session['logged_in'] = True
    session['username'] = name
    session['user_id'] = user_id
    session['is_demo'] = True
    return redirect(url_for('shelf'))


@app.route('/logout', methods=['POST'])
def logout():
    session.clear()
    # The demo banner's "Sign up" button logs out and goes straight to sign-up
    if request.form.get('next') == 'signup':
        return redirect(url_for('signup'))
    return redirect(url_for('home'))


# ---------------------------------------------------------------------------
# Shelf actions (all POST, because they change data)
# ---------------------------------------------------------------------------

@app.route('/shelf/add', methods=['POST'])
@login_required
@not_in_demo
def shelf_add():
    book = book_from_form()
    if not book['ol_key'] or not book['title']:
        flash('Something went wrong: missing book details.')
        return go_back()

    db.add_book(session['user_id'], book)
    return go_back()


@app.route('/shelf/status', methods=['POST'])
@login_required
@not_in_demo
def shelf_status():
    book = book_from_form()
    status = request.form.get('status')
    if not book['ol_key'] or not book['title']:
        flash('Something went wrong: missing book details.')
        return go_back()

    # Make sure the book is on the shelf (does nothing if it already is)
    db.add_book(session['user_id'], book)
    try:
        db.set_status(session['user_id'], book['ol_key'], status)
    except ValueError:
        flash('Something went wrong: Status invalid.')
    return go_back()


@app.route('/shelf/like', methods=['POST'])
@login_required
@not_in_demo
def shelf_like():
    book = book_from_form()
    if not book['ol_key'] or not book['title']:
        flash('Something went wrong: missing book details.')
        return go_back()

    db.add_book(session['user_id'], book)
    db.toggle_like(session['user_id'], book['ol_key'])
    return go_back()


@app.route('/shelf/rate', methods=['POST'])
@login_required
@not_in_demo
def shelf_rate():
    ol_key = request.form.get('ol_key')
    rating = request.form.get('rating', type=int)   # None if not a whole number
    try:
        saved = db.set_rating(session['user_id'], ol_key, rating)
    except ValueError:
        flash('Rating must be between 1 and 5.')
        return go_back()

    if not saved:
        flash('Mark the book as finished before rating it.')
    return go_back()


@app.route('/shelf/review', methods=['POST'])
@login_required
@not_in_demo
def shelf_review():
    ol_key = request.form.get('ol_key')
    review = request.form.get('review', '').strip()
    # An empty review removes the existing one
    saved = db.set_review(session['user_id'], ol_key, review or None)
    if not saved:
        flash('Mark the book as finished before reviewing it.')
    return go_back()


@app.route('/shelf/delete/<int:book_id>', methods=['POST'])
@login_required
@not_in_demo
def shelf_delete(book_id):
    db.delete_book(session['user_id'], book_id)
    return go_back()


if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1")
