# init_db.py: creates the db file (if it doesn't exist) and applies the schema
# app.py runs this automatically on startup; you can also run it yourself: python3 init_db.py

import os
import sqlite3

# marketplace.db lives in the project folder, no matter where you run the code from
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "marketplace.db")


def create_tables():
    """Create the users and listings tables if they don't exist yet (safe to run any time)."""
    # connect to db file (create if it does not exist)
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    # user accounts table
    cur.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        first_name TEXT NOT NULL,
        last_name TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        is_verified INTEGER DEFAULT 0,
        verification_code TEXT
    )
    """)

    # listings table (each listing belongs to a user)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS listings (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        title TEXT NOT NULL,
        description TEXT,
        price REAL NOT NULL,
        category TEXT NOT NULL,
        condition TEXT,
        photo TEXT,
        contact_info TEXT NOT NULL,
        is_available INTEGER DEFAULT 1,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id)
    )
    """)

    # save changes and close the connection
    conn.commit()
    conn.close()


if __name__ == "__main__":
    create_tables()
    print("DB creation complete")
