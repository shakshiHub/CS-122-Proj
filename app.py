# app.py: the main Flask app (routes for each page)

import os
import secrets
import uuid
import smtplib
import sqlite3
from email.message import EmailMessage
from dotenv import load_dotenv
from flask import Flask, render_template, request, abort, redirect, session, flash
from werkzeug.security import generate_password_hash, check_password_hash

from init_db import DB_PATH, create_tables
from pilot_db import add_sample_data

# read private settings (secret key, email password) from the .env file
load_dotenv()

app = Flask(__name__)
# signs the login cookie so nobody can fake it; set a long random SECRET_KEY in .env
app.secret_key = os.environ.get("SECRET_KEY", "dev-secret-change-me")
app.config["SESSION_COOKIE_HTTPONLY"] = True   # page scripts can't read the login cookie
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"  # other sites can't send it along with their requests

# photo uploads
UPLOAD_FOLDER = os.path.join(app.root_path, "static", "uploads")
ALLOWED_PHOTO_TYPES = {"jpg", "jpeg", "png", "gif", "webp"}
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024  # 5 MB max upload

# choices for the filter dropdowns
CATEGORIES = ["Textbooks", "Electronics", "Furniture", "Clothing", "Other"]
CONDITIONS = ["New", "Like New", "Good", "Fair"]
SORT_OPTIONS = {
    "newest": "created_at DESC, id DESC",
    "price_low": "price ASC",
    "price_high": "price DESC",
}


# set up the database automatically: create the tables and add the sample listings
# (if they're already there, nothing changes, so this is safe every time the app starts)
create_tables()
if add_sample_data():
    print("Created marketplace.db with sample listings")


def get_db():
    """Open a connection to the database."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row  # lets us use row["title"] instead of row[2]
    return conn


def to_number(text):
    """Turn "25" into 25.0. Return None if it's blank or not a number."""
    try:
        return float(text)
    except ValueError:
        return None


def safe_next(target):
    """Only allow redirects to pages on our own site, like "/sell" (never another website)."""
    if target and target.startswith("/") and not target.startswith("//"):
        return target
    return "/"


def require_verified_seller(next_page):
    """Returns a redirect if the user can't sell yet, or None if they're good to go.
    Logged out -> Log In.  Logged in but unverified -> Verify Email."""
    if "user_id" not in session:
        return redirect(f"/login?next={next_page}")

    conn = get_db()
    user = conn.execute("SELECT is_verified FROM users WHERE id = ?", (session["user_id"],)).fetchone()
    conn.close()

    if user is None:
        session.clear()
        return redirect(f"/login?next={next_page}")
    if not user["is_verified"]:
        session["next"] = next_page
        flash("Please verify your email before selling.")
        return redirect("/verify")
    return None


def save_photo(file):
    """Save an uploaded photo with a random unique name and return that name.
    Returns None if no photo was chosen. Raises ValueError if it's not an image type we allow."""
    if file is None or file.filename == "":
        return None

    extension = file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
    if extension not in ALLOWED_PHOTO_TYPES:
        raise ValueError("Photo must be a JPG, PNG, GIF, or WEBP image.")

    filename = f"{uuid.uuid4().hex}.{extension}"  # random name, so two "photo.jpg" uploads never clash
    os.makedirs(UPLOAD_FOLDER, exist_ok=True)
    file.save(os.path.join(UPLOAD_FOLDER, filename))
    return filename


def get_csrf_token():
    """A random secret for this browser, put into every form as a hidden field."""
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(16)
    return session["csrf_token"]


# lets templates write {{ csrf_token() }}
app.jinja_env.globals["csrf_token"] = get_csrf_token


@app.before_request
def check_csrf_token():
    """CSRF protection: every POST must include this browser's secret token.
    A form on another website can't know it, so it can't submit forms as our users."""
    if request.method == "POST":
        sent = request.form.get("csrf_token", "")
        expected = session.get("csrf_token", "")
        if not expected or not secrets.compare_digest(sent.encode(), expected.encode()):
            abort(400)


def make_code():
    """Random 6-digit code as text, e.g. "048213"."""
    return f"{secrets.randbelow(1000000):06d}"


def send_verification_email(email, code):
    """Always print the code in the terminal, and also email it if Gmail is set up in .env."""
    print(f"\n*** Verification code for {email}: {code} ***\n")

    EMAIL_ADDRESS = os.environ.get("EMAIL_ADDRESS")
    EMAIL_APP_PASSWORD = os.environ.get("EMAIL_APP_PASSWORD")
    if not EMAIL_ADDRESS or not EMAIL_APP_PASSWORD:
        return  # email not set up, so the terminal code is all we do

    msg = EmailMessage()
    msg["Subject"] = "Your Spartan Marketplace verification code"
    msg["From"] = f"Spartan Marketplace <{EMAIL_ADDRESS}>"
    msg["To"] = email
    msg.set_content(
        f"Your verification code is: {code}\n\n"
        "Enter it on the Verify Email page to start selling on Spartan Marketplace.\n"
        "If you didn't sign up, you can ignore this email."
    )

    try:
        # connect to Gmail's mail server, switch to a secure connection, log in, and send
        with smtplib.SMTP("smtp.gmail.com", 587) as server:
            server.starttls()
            server.login(EMAIL_ADDRESS, EMAIL_APP_PASSWORD)
            server.send_message(msg)
        print(f"Verification email sent to {email}")
    except Exception as error:
        print(f"Couldn't send email ({error}). Use the code printed above.")


@app.route("/")
def browse():
    # read the search and filter choices from the URL, e.g. /?q=lamp&category=Furniture
    search = request.args.get("q", "").strip()
    category = request.args.get("category", "")
    condition = request.args.get("condition", "")
    min_price = to_number(request.args.get("min_price", ""))
    max_price = to_number(request.args.get("max_price", ""))
    sort = request.args.get("sort", "newest")

    # start with every available listing, then add a condition for each filter used
    query = "SELECT * FROM listings WHERE is_available = 1"
    params = []

    if search:
        query += " AND (title LIKE ? OR description LIKE ?)"
        params += [f"%{search}%", f"%{search}%"]

    if category in CATEGORIES:
        query += " AND category = ?"
        params.append(category)

    if condition in CONDITIONS:
        query += " AND condition = ?"
        params.append(condition)

    if min_price is not None:
        query += " AND price >= ?"
        params.append(min_price)

    if max_price is not None:
        query += " AND price <= ?"
        params.append(max_price)

    # only allow the sort options we defined above
    query += " ORDER BY " + SORT_OPTIONS.get(sort, SORT_OPTIONS["newest"])

    conn = get_db()
    listings = conn.execute(query, params).fetchall()
    conn.close()

    return render_template(
        "browse.html",
        listings=listings,
        categories=CATEGORIES,
        conditions=CONDITIONS,
        filters=request.args,
    )


@app.route("/listing/<int:listing_id>")
def listing_detail(listing_id):
    conn = get_db()
    # JOIN pulls in the seller's name from the users table along with the listing
    listing = conn.execute(
        """SELECT listings.*, users.first_name, users.last_name
           FROM listings
           JOIN users ON listings.user_id = users.id
           WHERE listings.id = ?""",
        (listing_id,),
    ).fetchone()
    conn.close()

    # no listing with that id -> show the "not found" page
    if listing is None:
        abort(404)

    return render_template("listing.html", listing=listing)


@app.context_processor
def add_current_user():
    """Makes `current_user` available in every template (None if logged out)."""
    user = None
    if "user_id" in session:
        conn = get_db()
        user = conn.execute("SELECT * FROM users WHERE id = ?", (session["user_id"],)).fetchone()
        conn.close()
        if user is None:  # account was deleted, so forget the old login
            session.clear()
    return {"current_user": user}


@app.route("/signup", methods=["GET", "POST"])
def signup():
    # GET = someone just opened the page, so show the empty form
    if request.method == "GET":
        return render_template("signup.html", form={})

    # POST = the form was submitted
    first_name = request.form.get("first_name", "").strip()
    last_name = request.form.get("last_name", "").strip()
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")
    confirm = request.form.get("confirm_password", "")

    # check everything and collect any problems
    errors = []
    if not first_name or not last_name:
        errors.append("Please enter your first and last name.")
    # must be exactly name@sjsu.edu (no spaces, something before the @)
    local_part, at_sign, domain = email.partition("@")
    if not at_sign or not local_part or domain != "sjsu.edu" or any(ch.isspace() for ch in email):
        errors.append("Please use your @sjsu.edu email address.")
    if len(password) < 8:
        errors.append("Password must be at least 8 characters.")
    if password != confirm:
        errors.append("Passwords don't match.")

    conn = get_db()
    if conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone():
        errors.append("An account with that email already exists. Try logging in.")

    # if anything is wrong, show the form again with the errors (and keep what they typed)
    if errors:
        conn.close()
        return render_template("signup.html", errors=errors, form=request.form), 400

    # save the new user as unverified, with a fresh verification code
    code = make_code()
    cur = conn.execute(
        """INSERT INTO users (first_name, last_name, email, password_hash, verification_code)
           VALUES (?, ?, ?, ?, ?)""",
        (first_name, last_name, email, generate_password_hash(password), code),
    )
    conn.commit()
    conn.close()

    send_verification_email(email, code)

    # log them in (fresh session) and send them straight to Verify Email
    session.clear()
    session["user_id"] = cur.lastrowid
    return redirect("/verify")


@app.route("/verify", methods=["GET", "POST"])
def verify():
    # must be logged in to verify
    if "user_id" not in session:
        return redirect("/login")

    conn = get_db()
    user = conn.execute("SELECT * FROM users WHERE id = ?", (session["user_id"],)).fetchone()

    # account no longer exists, so log them out
    if user is None:
        conn.close()
        session.clear()
        return redirect("/login")

    # already verified, nothing to do here
    if user["is_verified"]:
        conn.close()
        return redirect("/")

    if request.method == "GET":
        conn.close()
        return render_template("verify.html", email=user["email"])

    # POST: check the code they typed
    entered = request.form.get("code", "").strip()
    if entered != user["verification_code"]:
        conn.close()
        return render_template(
            "verify.html", email=user["email"], error="That code isn't right. Check your email and try again."
        ), 400

    conn.execute(
        "UPDATE users SET is_verified = 1, verification_code = NULL WHERE id = ?",
        (user["id"],),
    )
    conn.commit()
    conn.close()
    flash(f"Thanks, {user['first_name']}! Your email is verified and you can now sell items.")
    # go back to what they were trying to do (e.g. Sell an Item), or Browse
    return redirect(session.pop("next", "/"))


@app.route("/verify/resend", methods=["POST"])
def resend_code():
    if "user_id" not in session:
        return redirect("/login")

    code = make_code()
    conn = get_db()
    conn.execute("UPDATE users SET verification_code = ? WHERE id = ?", (code, session["user_id"]))
    user = conn.execute("SELECT email FROM users WHERE id = ?", (session["user_id"],)).fetchone()
    conn.commit()
    conn.close()

    send_verification_email(user["email"], code)
    flash("We sent you a new code.")
    return redirect("/verify")


@app.route("/login", methods=["GET", "POST"])
def login():
    # where to go after logging in, e.g. /login?next=/sell
    next_page = safe_next(request.args.get("next") or request.form.get("next"))

    # already logged in, no need to log in again
    if "user_id" in session and request.method == "GET":
        return redirect(next_page)

    if request.method == "GET":
        return render_template("login.html", next_page=next_page, email="")

    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")

    conn = get_db()
    user = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    conn.close()

    # same message whether the email or the password is wrong, so we don't reveal which emails have accounts
    if user is None or not check_password_hash(user["password_hash"], password):
        return render_template(
            "login.html", next_page=next_page, email=email, error="Incorrect email or password."
        ), 400

    # start a fresh session for the logged-in user
    session.clear()
    session["user_id"] = user["id"]

    # not verified yet: verify first, then continue to where they were going
    if not user["is_verified"]:
        session["next"] = next_page
        flash("Please verify your email to finish setting up your account.")
        return redirect("/verify")

    flash(f"Welcome back, {user['first_name']}!")
    return redirect(next_page)


@app.route("/logout", methods=["POST"])  # POST only, so a link or image can't log someone out
def logout():
    session.clear()
    flash("You've been logged out.")
    return redirect("/")


def read_listing_form():
    """Read the Sell/Edit form and check it. Returns (data, errors)."""
    data = {
        "title": request.form.get("title", "").strip(),
        "description": request.form.get("description", "").strip(),
        "price": to_number(request.form.get("price", "")),
        "category": request.form.get("category", ""),
        "condition": request.form.get("condition", ""),
        "contact_info": request.form.get("contact_info", "").strip(),
    }

    errors = []
    if not data["title"]:
        errors.append("Please add a title.")
    if data["price"] is None or data["price"] < 0:
        errors.append("Please enter a valid price (0 or more).")
    if data["category"] not in CATEGORIES:
        errors.append("Please choose a category.")
    if data["condition"] not in CONDITIONS:
        errors.append("Please choose a condition.")
    if not data["contact_info"]:
        errors.append("Please add contact info so buyers can reach you.")
    return data, errors


def delete_photo(filename):
    """Remove a listing's photo file from static/uploads (if it has one)."""
    if filename:
        path = os.path.join(UPLOAD_FOLDER, filename)
        if os.path.exists(path):
            os.remove(path)


def get_own_listing(conn, listing_id):
    """Get a listing that belongs to the logged-in user.
    404 if it doesn't exist, 403 (not allowed) if it's someone else's."""
    listing = conn.execute("SELECT * FROM listings WHERE id = ?", (listing_id,)).fetchone()
    if listing is None:
        conn.close()
        abort(404)
    if listing["user_id"] != session["user_id"]:
        conn.close()
        abort(403)
    return listing


@app.route("/sell", methods=["GET", "POST"])
def sell():
    # only verified sellers can get past this point
    blocked = require_verified_seller("/sell")
    if blocked:
        return blocked

    conn = get_db()
    user = conn.execute("SELECT * FROM users WHERE id = ?", (session["user_id"],)).fetchone()

    if request.method == "GET":
        conn.close()
        # start with the seller's email filled in as their contact info
        return render_template(
            "listing_form.html", form={"contact_info": user["email"]},
            categories=CATEGORIES, conditions=CONDITIONS,
        )

    # POST: read and check the form
    data, errors = read_listing_form()

    # only save the photo if everything else is OK
    photo = None
    if not errors:
        try:
            photo = save_photo(request.files.get("photo"))
        except ValueError as error:
            errors.append(str(error))

    if errors:
        conn.close()
        return render_template(
            "listing_form.html", errors=errors, form=request.form,
            categories=CATEGORIES, conditions=CONDITIONS,
        ), 400

    cur = conn.execute(
        """INSERT INTO listings (user_id, title, description, price, category, condition, photo, contact_info)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (user["id"], data["title"], data["description"], data["price"],
         data["category"], data["condition"], photo, data["contact_info"]),
    )
    conn.commit()
    conn.close()

    flash("Your listing is live!")
    return redirect(f"/listing/{cur.lastrowid}")


@app.route("/my-listings")
def my_listings():
    blocked = require_verified_seller("/my-listings")
    if blocked:
        return blocked

    conn = get_db()
    # all of this user's listings, available ones first, then newest first
    listings = conn.execute(
        """SELECT * FROM listings WHERE user_id = ?
           ORDER BY is_available DESC, created_at DESC, id DESC""",
        (session["user_id"],),
    ).fetchall()
    conn.close()
    return render_template("my_listings.html", listings=listings)


@app.route("/listing/<int:listing_id>/edit", methods=["GET", "POST"])
def edit_listing(listing_id):
    blocked = require_verified_seller(f"/listing/{listing_id}/edit")
    if blocked:
        return blocked

    conn = get_db()
    listing = get_own_listing(conn, listing_id)

    if request.method == "GET":
        conn.close()
        # same form as Sell, filled in with the current info
        return render_template(
            "listing_form.html", form=dict(listing), editing=True, photo=listing["photo"],
            categories=CATEGORIES, conditions=CONDITIONS,
        )

    data, errors = read_listing_form()

    # a new photo replaces the old one; no new photo keeps the old one
    photo = listing["photo"]
    if not errors:
        try:
            new_photo = save_photo(request.files.get("photo"))
            if new_photo:
                delete_photo(listing["photo"])
                photo = new_photo
        except ValueError as error:
            errors.append(str(error))

    if errors:
        conn.close()
        return render_template(
            "listing_form.html", errors=errors, form=request.form, editing=True, photo=listing["photo"],
            categories=CATEGORIES, conditions=CONDITIONS,
        ), 400

    conn.execute(
        """UPDATE listings
           SET title = ?, description = ?, price = ?, category = ?, condition = ?, photo = ?, contact_info = ?
           WHERE id = ?""",
        (data["title"], data["description"], data["price"], data["category"],
         data["condition"], photo, data["contact_info"], listing_id),
    )
    conn.commit()
    conn.close()

    flash("Your changes were saved.")
    return redirect("/my-listings")


@app.route("/listing/<int:listing_id>/toggle", methods=["POST"])
def toggle_sold(listing_id):
    blocked = require_verified_seller("/my-listings")
    if blocked:
        return blocked

    conn = get_db()
    listing = get_own_listing(conn, listing_id)
    new_value = 0 if listing["is_available"] else 1   # flip it
    conn.execute("UPDATE listings SET is_available = ? WHERE id = ?", (new_value, listing_id))
    conn.commit()
    conn.close()

    flash(f"\"{listing['title']}\" marked as {'available' if new_value else 'sold'}.")
    return redirect("/my-listings")


@app.route("/listing/<int:listing_id>/delete", methods=["POST"])
def delete_listing(listing_id):
    blocked = require_verified_seller("/my-listings")
    if blocked:
        return blocked

    conn = get_db()
    listing = get_own_listing(conn, listing_id)
    conn.execute("DELETE FROM listings WHERE id = ?", (listing_id,))
    conn.commit()
    conn.close()
    delete_photo(listing["photo"])

    flash(f"\"{listing['title']}\" was deleted.")
    return redirect("/my-listings")


@app.errorhandler(400)
def bad_request(error):
    # usually a missing/expired CSRF token, e.g. a form left open for a long time
    flash("That form expired. Please try again.")
    return redirect("/")


@app.errorhandler(413)
def file_too_large(error):
    flash("That photo is too big. Please choose one under 5 MB.")
    return redirect(request.path)


@app.errorhandler(403)
def not_allowed(error):
    return render_template("403.html"), 403


@app.errorhandler(404)
def page_not_found(error):
    return render_template("404.html"), 404


if __name__ == "__main__":
    app.run(debug=True, port=5001)
