# Spartan Marketplace

A buy-and-sell website for the SJSU community, built with Python (Flask) and SQLite for CS 122 Project.

Anyone can browse, search, and filter listings and contact sellers without an account.
Only users who verify an @sjsu.edu email address can post items. Payment and pickup are
arranged directly between buyer and seller, ideally at SJSU.

**Team:** Shakshi Sharma, Cristal Herrera

## Features

- Browse listings with live search, category/condition/price filters, and sorting
- Listing details page with the seller's contact info
- Sign up with an @sjsu.edu email, verified with a 6-digit code sent by email
- Log in / log out, returning users to the page they were trying to reach
- Sell an item with an optional photo upload
- My Listings: edit, delete, and mark items as sold or available
- Sellers can only change their own listings
- Clear pages for missing listings, not-allowed actions, and form errors
- Security: hashed passwords, CSRF protection on every form, parameterized SQL queries

## Running it on your computer

You need Python 3.10 or newer.

1. **Get the code and go into the folder**
   ```
   git clone https://github.com/shakshiHub/CS-122-Proj.git
   cd CS-122-Proj
   ```

2. **Create a virtual environment and install the packages**
   ```
   python3 -m venv venv
   source venv/bin/activate        # Windows: venv\Scripts\activate
   pip install -r requirements.txt
   ```

3. **Start the site**
   ```
   python3 app.py
   ```
   Open http://127.0.0.1:5001 in your browser.

   The first time it runs, the app creates the database and fills it with 30 sample listings.

**Test account:** `test.seller@sjsu.edu` (already verified, owns the sample listings).

## Signing up and the verification code

When you sign up with an @sjsu.edu email, the site asks for a 6-digit verification code.
**The code is printed in the terminal where `app.py` is running**, like this:

```
*** Verification code for you@sjsu.edu: xxxxxx ***
```

Copy it into the Verify Email page. No email setup is needed for this.

## Optional: the .env file

Everything works without a `.env` file. It's only needed for:

- **Emailing the codes too** (the code is always printed in the terminal as well)
- **Your own secret key** for signing login cookies (a built-in development key is used otherwise)

To set it up, copy the example and fill it in:
```
cp .env.example .env            # Windows: copy .env.example .env
```
- `SECRET_KEY`: any long random string, e.g. from
  `python3 -c "import secrets; print(secrets.token_hex(32))"`
- `EMAIL_ADDRESS` / `EMAIL_APP_PASSWORD`: a Gmail address and a Google app password.
  Turn on 2-Step Verification for the account, then create the app password at
  https://myaccount.google.com/apppasswords.

`.env` is private and listed in `.gitignore`, so it never goes to GitHub.

## Project structure

```
app.py            Flask app: every page (route) and the rules for who can do what
init_db.py        Creates the database tables (app.py runs this automatically)
pilot_db.py       Adds the test seller and sample listings (app.py runs this automatically)
requirements.txt  Python packages to install
.env.example      Template for the private .env settings file
templates/        HTML pages (Jinja templates); base.html is the shared header/footer
static/           style.css, search.js (live search), and sample photos
```