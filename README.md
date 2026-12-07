# Lost and Found Information System (Python version)

Python / Flask / SQLite rewrite of the PHP + MySQL "Lost and Found Information System".
Same pages, same features, same look. **No XAMPP, no MySQL, no Apache needed.**

## Run it (Windows)

1. Install Python 3.9+ from python.org (tick **"Add Python to PATH"**).
2. Open a terminal inside this folder and run:

```
pip install -r requirements.txt
python app.py
```

3. Open in your browser:
   - Public site: http://127.0.0.1:5000
   - Admin site:  http://127.0.0.1:5000/admin

The database (`data/lfis.db`) is created automatically on first run with sample data.

## Default admin login

| Username | Password   |
|----------|------------|
| admin    | admin123   |

**Change this password** after the first login: Admin > Users > Edit.
Also set your own `SECRET_KEY` before putting the site online
(`set SECRET_KEY=some-long-random-text` on Windows before `python app.py`).

## Features

Public site: home page, browse items by category, search, item details,
post a found item (with photo, goes to "Pending" until approved), contact form.
When posting an item you can pick a category or simply type a new one (e.g. "ID") and it is created automatically.

Admin site: login/logout, dashboard with counts and banner slider,
items (add / edit / view / delete, Pending - Published - Claimed),
categories, messages (Unread / Read), users (Administrator / Staff),
editable Home page (rich text editor), system information
(name, logo, cover image, contact details, banners).
Staff accounts can manage items, categories, messages and pages;
only administrators can manage users and system information.

## Project layout

```
app.py          all routes + database code (this replaces the PHP "classes" folder)
templates/      HTML pages (Jinja2); templates/admin = management site
static/         CSS, JavaScript, Bootstrap, images and uploads
data/lfis.db    SQLite database (auto-created)
data/pages/     editable Home page content
```

## Differences from the PHP original

- MySQL replaced by SQLite (single file, nothing to install).
- Passwords use Werkzeug hashing; the default admin password is new (`admin123`).
- Extras: item search box, "Claimed" count on dashboard, unread messages count,
  banner upload/remove in System Information.
- Uploaded images keep their original format (PNG/JPG, max 8 MB).
