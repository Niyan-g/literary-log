import database as db
from conftest import book_form, signup_and_login


def user_books(user_id=1, **filters):
    return db.get_books(user_id, **filters)


# --- Accounts ---------------------------------------------------------------

def test_logged_out_users_see_login_page(client):
    response = client.get("/")
    assert b"Login" in response.data


def test_protected_pages_redirect_when_logged_out(client):
    response = client.get("/shelf")
    assert response.status_code == 302
    assert response.headers["Location"] == "/"


def test_signup_and_login(client):
    signup_and_login(client)
    response = client.get("/")
    assert b"Dune" in response.data


def test_wrong_password_is_rejected(client):
    client.post("/signup", data={"username": "anna", "password": "secret"})
    client.post("/login", data={"username": "anna", "password": "wrong"})
    assert client.get("/shelf").status_code == 302


# --- Adding books and changing status --------------------------------------

def test_adding_a_book_twice_keeps_one_copy(client):
    signup_and_login(client)
    client.post("/shelf/add", data=book_form())
    client.post("/shelf/add", data=book_form())
    assert len(user_books()) == 1


def test_status_changes_record_dates(client):
    signup_and_login(client)
    client.post("/shelf/status", data=book_form(status="reading"))
    book = user_books()[0]
    assert book["status"] == "reading"
    assert book["started_at"] is not None

    client.post("/shelf/status", data=book_form(status="finished"))
    book = user_books()[0]
    assert book["status"] == "finished"
    assert book["finished_at"] is not None


def test_invalid_status_is_rejected(client):
    signup_and_login(client)
    client.post("/shelf/status", data=book_form(status="read"))
    assert user_books()[0]["status"] == "want_to_read"


# --- Likes, ratings, reviews -------------------------------------------------

def test_liking_does_not_change_status(client):
    """The original bug: liking a read book removed it from the Read list."""
    signup_and_login(client)
    client.post("/shelf/status", data=book_form(status="finished"))
    client.post("/shelf/like", data=book_form())
    book = user_books()[0]
    assert book["is_liked"] == 1
    assert book["status"] == "finished"


def test_like_toggles(client):
    signup_and_login(client)
    client.post("/shelf/like", data=book_form())
    client.post("/shelf/like", data=book_form())
    assert user_books()[0]["is_liked"] == 0


def test_only_finished_books_can_be_rated(client):
    signup_and_login(client)
    client.post("/shelf/add", data=book_form())
    client.post("/shelf/rate", data={"ol_key": "/works/OL893415W", "rating": "4"})
    assert user_books()[0]["rating"] is None

    client.post("/shelf/status", data=book_form(status="finished"))
    client.post("/shelf/rate", data={"ol_key": "/works/OL893415W", "rating": "4"})
    assert user_books()[0]["rating"] == 4


def test_invalid_ratings_are_rejected(client):
    signup_and_login(client)
    client.post("/shelf/status", data=book_form(status="finished"))
    for bad in ["", "abc", "0", "9", "3.5"]:
        response = client.post("/shelf/rate", data={"ol_key": "/works/OL893415W", "rating": bad})
        assert response.status_code == 302          # no crash
    assert user_books()[0]["rating"] is None


def test_reviews_are_escaped_in_html(client):
    """User text must never run as code in the browser (XSS)."""
    signup_and_login(client)
    client.post("/shelf/status", data=book_form(status="finished"))
    client.post("/shelf/review", data={"ol_key": "/works/OL893415W",
                                       "review": "<script>alert(1)</script>"})
    page = client.get("/shelf?view=reviews").get_data(as_text=True)
    assert "<script>alert(1)</script>" not in page
    assert "&lt;script&gt;" in page


# --- Privacy between users -------------------------------------------------

def test_users_cannot_delete_each_others_books(client):
    signup_and_login(client, "anna")
    client.post("/shelf/add", data=book_form())
    book_id = user_books(1)[0]["id"]
    client.post("/logout")

    signup_and_login(client, "ben")
    client.post(f"/shelf/delete/{book_id}")
    assert len(user_books(1)) == 1


def test_users_only_see_their_own_shelf(client):
    signup_and_login(client, "anna")
    client.post("/shelf/add", data=book_form())
    client.post("/logout")

    signup_and_login(client, "ben")
    page = client.get("/shelf").get_data(as_text=True)
    assert "Dune" not in page


# --- Demo mode -------------------------------------------------------------

def make_demo_account(client, monkeypatch):
    """Owner creates the demo account and adds a finished book, then logs out."""
    signup_and_login(client, "demo", "owner-password")
    client.post("/shelf/status", data=book_form(status="finished"))
    client.post("/logout")
    monkeypatch.setenv("DEMO_USERNAME", "demo")


def test_no_demo_button_when_demo_is_off(client, monkeypatch):
    monkeypatch.delenv("DEMO_USERNAME", raising=False)
    assert b"Try the demo" not in client.get("/").data
    response = client.post("/demo")
    assert response.headers["Location"] == "/"


def test_demo_button_logs_in_without_password(client, monkeypatch):
    make_demo_account(client, monkeypatch)
    assert b"Try the demo" in client.get("/").data

    response = client.post("/demo")
    assert response.headers["Location"] == "/shelf"
    page = client.get("/shelf").get_data(as_text=True)
    assert "Dune" in page
    assert "read-only demo" in page


def test_demo_visitors_cannot_change_anything(client, monkeypatch):
    make_demo_account(client, monkeypatch)
    client.post("/demo")
    book_id = user_books(1)[0]["id"]

    client.post("/shelf/status", data=book_form(status="reading"))
    client.post("/shelf/like", data=book_form())
    client.post("/shelf/rate", data={"ol_key": "/works/OL893415W", "rating": "1"})
    client.post("/shelf/review", data={"ol_key": "/works/OL893415W", "review": "spam"})
    client.post("/shelf/add", data=book_form(ol_key="/works/OL2W", title="Other"))
    client.post(f"/shelf/delete/{book_id}")

    books = user_books(1)
    assert len(books) == 1
    book = books[0]
    assert book["status"] == "finished"
    assert book["is_liked"] == 0
    assert book["rating"] is None
    assert book["review"] is None


def test_owner_can_still_edit_demo_shelf_with_password(client, monkeypatch):
    make_demo_account(client, monkeypatch)
    client.post("/login", data={"username": "demo", "password": "owner-password"})
    client.post("/shelf/like", data=book_form())
    assert user_books(1)[0]["is_liked"] == 1


def test_demo_banner_sign_up_goes_to_signup(client, monkeypatch):
    make_demo_account(client, monkeypatch)
    client.post("/demo")
    response = client.post("/logout", data={"next": "signup"})
    assert response.headers["Location"] == "/signup"
    assert client.get("/shelf").status_code == 302      # demo session is gone
