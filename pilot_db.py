# pilot_db.py: create pilot listings for testing
# app.py runs this automatically on startup; you can also run it yourself: python3 pilot_db.py

import os
import shutil
import sqlite3
from werkzeug.security import generate_password_hash

from init_db import DB_PATH

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SAMPLES_FOLDER = os.path.join(BASE_DIR, "static", "samples")  # sample photos (on GitHub)
UPLOADS_FOLDER = os.path.join(BASE_DIR, "static", "uploads")  # photos the site shows

# sample listings: (title, description, price, category, condition, is_available, photo)
SAMPLE_LISTINGS = [
    ("Calculus Textbook", "Some highlighting.", 40.00, "Textbooks", "Good", 1, "textbook.jpg"),
    ("Mini Fridge", "Works great, fits under a desk.", 60.00, "Furniture", "Like New", 1, "fridge.png"),
    ("TI-84 Calculator", "Comes with batteries.", 55.00, "Electronics", "Good", 1, "calculator.jpg"),
    ("Desk Lamp", "LED, adjustable brightness.", 15.00, "Furniture", "Fair", 1, "lamp.jpg"),
    ("SJSU Hoodie", "Size M, worn a few times.", 20.00, "Clothing", "Like New", 1, "sjsu_hoodie.png"),
    ("Office Chair", "Black. Good condition.", 35.00, "Furniture", "Good", 1, "chair.jpg"),
    ("Intro to Psychology Textbook", "OpenStax edition, no writing inside.", 25.00, "Textbooks", "Like New", 1, "psych_txtbook.png"),
    ("Wireless Earbuds", "Bluetooth, comes with charging case. Battery lasts about 4 hours.", 30.00, "Electronics", "Good", 1, "airpods.png"),
    ("27-inch Monitor", "1080p, includes HDMI cable. Great for a dorm setup.", 90.00, "Electronics", "Like New", 1, "monitor.webp"),
    ("Bookshelf", "3 shelves, wooden. You pick up, easy to carry.", 25.00, "Furniture", "Fair", 1, "bookshelf.webp"),
    ("Spartans Football T-Shirt", "Size L, brand new with tags.", 12.00, "Clothing", "New", 1, "football_shirt.png"),
    ("Rain Jacket", "Size S, waterproof, yellow.", 22.00, "Clothing", "Good", 1, "rainjacket.jpg"),
    ("Graphing Paper Notebooks (3-pack)", "Never used, still in the plastic.", 6.00, "Other", "New", 1, "graph_notebook.png"),
    ("Electric Kettle", "1L, boils water fast. Perfect for tea or instant noodles.", 10.00, "Other", "Good", 1, "kettle.png"),
    ("Bike Lock", "U-lock with 1 key.", 15.00, "Other", "Fair", 1, "bike_lock.png"),
    ("Linear Algebra Textbook", "A few notes in pencil.", 35.00, "Textbooks", "Good", 1, "algebra_txtb.jpeg"),
    ("CS 46B Java Textbook", "Big Java, late objects. Clean pages.", 30.00, "Textbooks", "Like New", 1, "java_txtb.jpeg"),
    ("Physics Lab Manual", "For PHYS 50, never filled in.", 8.00, "Textbooks", "New", 1, "physics_manual.jpeg"),
    ("Mechanical Keyboard", "RGB backlight, blue switches. Very clicky.", 45.00, "Electronics", "Good", 1, "keyboard.jpeg"),
    ("Phone Charger (USB-C)", "Fast charging, 6 ft cable.", 7.00, "Electronics", "Like New", 1, "charger.webp"),
    ("Portable Speaker", "Bluetooth, waterproof, about 10 hours of battery.", 25.00, "Electronics", "Good", 1, "portable.jpeg"),
    ("Desk Organizer", "Wooden, holds pens, sticky notes, and a phone.", 9.00, "Furniture", "Like New", 1, "desk_org.jpeg"),
    ("Bean Bag Chair", "Gray, comfy, a little worn on one side.", 30.00, "Furniture", "Fair", 1, "bean_bag_chair.jpeg"),
    ("Full-Length Mirror", "Can hang on a door or lean on a wall.", 20.00, "Furniture", "Good", 1, "mirror.jpg"),
    ("SJSU Baseball Cap", "Blue and gold, adjustable strap.", 10.00, "Clothing", "Like New", 1, "cap.jpg"),
    ("Winter Beanie", "Gold knit, one size fits all.", 5.00, "Clothing", "New", 1, "beanie.jpeg"),
    ("Denim Jacket", "Size M, classic light wash.", 28.00, "Clothing", "Good", 1, "denim_jacket.png"),
    ("Yoga Mat", "Purple, non-slip, includes carrying strap.", 12.00, "Other", "Good", 1, "mat.jpeg"),
    ("Mini Rice Cooker", "3 cups, easy to clean. Great for dorms.", 15.00, "Other", "Like New", 1, "rice_cooker.jpeg"),
    ("Scientific Calculator", "Casio fx-115ES, allowed on most exams.", 12.00, "Electronics", "Good", 1, "calc.png"),
]


def copy_sample_photos():
    """Copy the sample photos from static/samples into static/uploads (skips any that are missing)."""
    os.makedirs(UPLOADS_FOLDER, exist_ok=True)
    for listing in SAMPLE_LISTINGS:
        photo = listing[-1]
        if photo:
            sample_path = os.path.join(SAMPLES_FOLDER, photo)
            upload_path = os.path.join(UPLOADS_FOLDER, photo)
            if os.path.exists(sample_path) and not os.path.exists(upload_path):
                shutil.copy(sample_path, upload_path)


def add_sample_data():
    """Add the test seller and sample listings. Returns False if they're already there."""
    copy_sample_photos()

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    # dont add again if sample data already exists
    cur.execute("SELECT id FROM users WHERE email = ?", ("test.seller@sjsu.edu",))
    if cur.fetchone():
        conn.close()
        return False

    # add a fake verified seller
    cur.execute(
        """INSERT INTO users (first_name, last_name, email, password_hash, is_verified)
           VALUES (?, ?, ?, ?, ?)""",
        ("Sammy", "Spartan", "test.seller@sjsu.edu", generate_password_hash("password123"), 1),
    )
    seller_id = cur.lastrowid  # the id the db gave this user

    for title, description, price, category, condition, is_available, photo in SAMPLE_LISTINGS:
        # if a sample photo file is missing, show "No photo" instead of a broken image
        if photo and not os.path.exists(os.path.join(SAMPLES_FOLDER, photo)):
            print(f"Photo not found, skipping: {photo}")
            photo = None
        cur.execute(
            """INSERT INTO listings
               (user_id, title, description, price, category, condition, photo, contact_info, is_available)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (seller_id, title, description, price, category, condition, photo, "test.seller@sjsu.edu", is_available),
        )

    conn.commit()
    conn.close()
    return True


if __name__ == "__main__":
    if add_sample_data():
        print(f"Added 1 user and {len(SAMPLE_LISTINGS)} listings")
    else:
        print("Sample data already added, nothing to do")
