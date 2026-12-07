"""
Lost and Found Information System  -  Python / Flask / SQLite version

Run:   python app.py
Open:  http://127.0.0.1:5000          (public site)
       http://127.0.0.1:5000/admin    (management site)
"""
import os
import sqlite3
import time
from datetime import datetime
from functools import wraps

from flask import (Flask, abort, flash, g, redirect, render_template, request,
                   send_from_directory, session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DB_PATH = os.path.join(BASE_DIR, "data", "lfis.db")
PAGES_DIR = os.path.join(BASE_DIR, "data", "pages")
UPLOAD_DIR = os.path.join(BASE_DIR, "static", "uploads")
ALLOWED_EXT = {"png", "jpg", "jpeg"}

app = Flask(__name__)
# Change this to any long random string before putting the site online.
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "change-me-please-1234567890")
app.config["MAX_CONTENT_LENGTH"] = 8 * 1024 * 1024  # 8 MB uploads


# --------------------------------------------------------------------------
# Database helpers
# --------------------------------------------------------------------------
SCHEMA = """
CREATE TABLE IF NOT EXISTS category_list (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    status INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
    updated_at TEXT
);
CREATE TABLE IF NOT EXISTS item_list (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    category_id INTEGER NOT NULL,
    fullname TEXT NOT NULL,
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    contact TEXT NOT NULL,
    image_path TEXT,
    status INTEGER NOT NULL DEFAULT 0,      -- 0 pending, 1 published, 2 claimed
    created_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
    updated_at TEXT
);
CREATE TABLE IF NOT EXISTS inquiry_list (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    fullname TEXT NOT NULL,
    contact TEXT NOT NULL,
    email TEXT NOT NULL,
    message TEXT NOT NULL,
    status INTEGER NOT NULL DEFAULT 0,      -- 0 unread, 1 read
    created_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);
CREATE TABLE IF NOT EXISTS system_info (
    meta_field TEXT PRIMARY KEY,
    meta_value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    firstname TEXT NOT NULL,
    middlename TEXT,
    lastname TEXT NOT NULL,
    username TEXT NOT NULL UNIQUE,
    password TEXT NOT NULL,
    avatar TEXT,
    last_login TEXT,
    type INTEGER NOT NULL DEFAULT 2,        -- 1 administrator, 2 staff
    created_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);
"""

LOREM = ("Lorem ipsum dolor sit amet, consectetur adipiscing elit. Donec id est enim. "
         "Fusce malesuada dapibus lobortis. Maecenas commodo cursus ante, a efficitur lorem ultrices a.")


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(_exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def q(sql, args=(), one=False):
    cur = get_db().execute(sql, args)
    rows = cur.fetchall()
    return (rows[0] if rows else None) if one else rows


def execute(sql, args=()):
    db = get_db()
    cur = db.execute(sql, args)
    db.commit()
    return cur.lastrowid


def init_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    os.makedirs(os.path.join(UPLOAD_DIR, "items"), exist_ok=True)
    os.makedirs(os.path.join(UPLOAD_DIR, "avatars"), exist_ok=True)
    os.makedirs(os.path.join(UPLOAD_DIR, "banner"), exist_ok=True)
    db = sqlite3.connect(DB_PATH)
    db.executescript(SCHEMA)
    if db.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
        # ----- first run: seed starter data -----
        info = {
            "name": "Lost and Found Information System",
            "short_name": "Python - LFIS",
            "logo": "uploads/logo.png",
            "cover": "uploads/cover.png",
            "phone": "903-436-9356",
            "mobile": "0917-351-8047",
            "email": "info@simpleorganization.org",
            "address": "4226 Florence Street, Arlington, Texas, 76011",
        }
        db.executemany("INSERT INTO system_info VALUES (?,?)", info.items())
        db.executemany("INSERT INTO category_list (name, description) VALUES (?,?)",
                       [("Mobile Phones", LOREM), ("Keys", LOREM), ("Watches", LOREM)])
        # ids 1, 3, 5, 6 match the sample photos in static/uploads/items/
        db.executemany(
            "INSERT INTO item_list (id, category_id, fullname, title, description, contact, image_path, status) "
            "VALUES (?,?,?,?,?,?,?,?)",
            [(1, 2, "Mark Cooper", "Found Keys at Central Park", LOREM, "09123564789", "uploads/items/1.png", 1),
             (3, 1, "Claire Blake", "Found an Android Phone @ Restaurant Parking Lot", LOREM, "09123654897", "uploads/items/3.png", 1),
             (5, 3, "Samantha Lou", "Found a Watch left @ Room 101", LOREM, "09457778988", "uploads/items/5.png", 1),
             (6, 1, "Wilson Smith", "Found Something @ The Mall", LOREM, "09123564789", None, 0)])
        db.execute("INSERT INTO inquiry_list (fullname, contact, email, message, status) VALUES (?,?,?,?,?)",
                   ("Jane Doe", "09123546788", "jdoe@mail.com",
                    "Vestibulum suscipit felis at magna congue gravida. Quisque interdum eu odio sed vulputate.", 1))
        db.execute("INSERT INTO users (firstname, middlename, lastname, username, password, avatar, type) "
                   "VALUES (?,?,?,?,?,?,?)",
                   ("Administrator", "", "Admin", "admin", generate_password_hash("admin123"),
                    "uploads/avatars/1.png", 1))
        db.commit()
    db.close()


# --------------------------------------------------------------------------
# Template helpers
# --------------------------------------------------------------------------
def system_info():
    return {r["meta_field"]: r["meta_value"] for r in q("SELECT * FROM system_info")}


def static_file(path):
    """Return a URL for an uploaded file, falling back to the logo (like validate_image in PHP)."""
    info = system_info()
    if path:
        clean = path.split("?")[0]
        if os.path.isfile(os.path.join(BASE_DIR, "static", clean)):
            return url_for("static", filename=path.split("?")[0]) + ("?" + path.split("?")[1] if "?" in path else "")
    return url_for("static", filename=info.get("logo", "uploads/logo.png").split("?")[0])


@app.context_processor
def inject_globals():
    return {
        "info": system_info(),
        "img": static_file,
        "current_user": q("SELECT * FROM users WHERE id=?", (session["uid"],), one=True) if "uid" in session else None,
        "year": datetime.now().year,
    }


@app.template_filter("dt")
def fmt_dt(value):
    try:
        return datetime.strptime(value[:19], "%Y-%m-%d %H:%M:%S").strftime("%Y-%m-%d %I:%M %p")
    except Exception:
        return value or ""


@app.template_filter("nl2br")
def nl2br(value):
    from markupsafe import Markup, escape
    return Markup("<br>".join(str(escape(value or "")).splitlines()))


def allowed(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXT


def save_upload(file, folder, name_base):
    """Save an uploaded image. Returns the relative path (with cache-busting ?v=) or None."""
    if not file or not file.filename:
        return None
    if not allowed(file.filename):
        raise ValueError("Image file type is invalid (use PNG or JPG).")
    ext = file.filename.rsplit(".", 1)[1].lower()
    rel = f"uploads/{folder}/{name_base}.{ext}"
    full = os.path.join(BASE_DIR, "static", rel)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    # remove an older file with another extension
    for e in ALLOWED_EXT:
        old = os.path.join(BASE_DIR, "static", f"uploads/{folder}/{name_base}.{e}")
        if os.path.isfile(old):
            os.remove(old)
    file.save(full)
    return f"{rel}?v={int(time.time())}"


def resolve_category(value):
    """The category field sends either an existing id, or 'new:<name>' when the user typed a new category."""
    value = (value or "").strip()
    if value.startswith("new:"):
        name = value[4:].strip()
        if not name:
            raise ValueError("Please choose or type a category.")
        existing = q("SELECT id FROM category_list WHERE lower(name)=lower(?)", (name,), one=True)
        if existing:
            return existing["id"]
        return execute("INSERT INTO category_list (name, description, status) VALUES (?,?,1)", (name, ""))
    if value.isdigit() and q("SELECT id FROM category_list WHERE id=?", (int(value),), one=True):
        return int(value)
    raise ValueError("Please choose or type a category.")


def read_page(name):
    p = os.path.join(PAGES_DIR, f"{name}.html")
    return open(p, encoding="utf-8").read() if os.path.isfile(p) else ""


# --------------------------------------------------------------------------
# PUBLIC SITE
# --------------------------------------------------------------------------
@app.route("/")
def home():
    return render_template("public/home.html", content=read_page("welcome"), page="home")


@app.route("/items")
def items():
    categories = q("SELECT * FROM category_list WHERE status=1")
    cid = request.args.get("cid", type=int)
    cat = q("SELECT * FROM category_list WHERE id=?", (cid,), one=True) if cid else None
    search = request.args.get("q", "").strip()
    sql, args = "SELECT * FROM item_list WHERE status=1", []
    if cat:
        sql += " AND category_id=?"
        args.append(cat["id"])
    if search:
        sql += " AND (title LIKE ? OR description LIKE ?)"
        args += [f"%{search}%", f"%{search}%"]
    rows = q(sql + " ORDER BY title ASC", args)
    return render_template("public/items.html", categories=categories, cat=cat, rows=rows,
                           search=search, page="items")


@app.route("/items/<int:item_id>")
def item_view(item_id):
    row = q("SELECT i.*, COALESCE(c.name,'N/A') AS category FROM item_list i "
            "LEFT JOIN category_list c ON c.id=i.category_id WHERE i.id=?", (item_id,), one=True)
    if not row:
        abort(404)
    return render_template("public/item_view.html", r=row, page="items")


@app.route("/found", methods=["GET", "POST"])
def found():
    categories = q("SELECT * FROM category_list WHERE status=1 ORDER BY name")
    if request.method == "POST":
        f = request.form
        try:
            iid = execute("INSERT INTO item_list (category_id, fullname, title, description, contact, status) "
                          "VALUES (?,?,?,?,?,0)",
                          (resolve_category(f["category_id"]), f["fullname"].strip(), f["title"].strip(),
                           f["description"].strip(), f["contact"].strip()))
            path = save_upload(request.files.get("image"), "items", str(iid))
            if path:
                execute("UPDATE item_list SET image_path=? WHERE id=?", (path, iid))
            flash("Found Item Data successfully submitted. We'll review your submitted details first "
                  "before publishing it to the public.", "success")
            return redirect(url_for("found"))
        except ValueError as e:
            flash(str(e), "danger")
    return render_template("public/found.html", categories=categories, page="found")


@app.route("/contact", methods=["GET", "POST"])
def contact():
    if request.method == "POST":
        f = request.form
        execute("INSERT INTO inquiry_list (fullname, contact, email, message) VALUES (?,?,?,?)",
                (f["fullname"].strip(), f["contact"].strip(), f["email"].strip(), f["message"].strip()))
        flash("Your message has been sent successfully. We will reach out using your contact "
              "information as soon as we see your message. Thank you!", "success")
        return redirect(url_for("contact"))
    return render_template("public/contact.html", page="contact")


# --------------------------------------------------------------------------
# ADMIN: auth
# --------------------------------------------------------------------------
def login_required(view):
    @wraps(view)
    def wrapper(*a, **kw):
        if "uid" not in session:
            return redirect(url_for("admin_login"))
        return view(*a, **kw)
    return wrapper


def admin_only(view):
    @wraps(view)
    def wrapper(*a, **kw):
        user = q("SELECT type FROM users WHERE id=?", (session.get("uid"),), one=True)
        if not user or user["type"] != 1:
            flash("Access denied. Administrators only.", "danger")
            return redirect(url_for("admin_home"))
        return view(*a, **kw)
    return wrapper


@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if "uid" in session:
        return redirect(url_for("admin_home"))
    if request.method == "POST":
        user = q("SELECT * FROM users WHERE username=?", (request.form.get("username", "").strip(),), one=True)
        if user and check_password_hash(user["password"], request.form.get("password", "")):
            session["uid"] = user["id"]
            execute("UPDATE users SET last_login=datetime('now','localtime') WHERE id=?", (user["id"],))
            return redirect(url_for("admin_home"))
        flash("Incorrect username or password", "danger")
    return render_template("admin/login.html")


@app.route("/admin/logout")
def admin_logout():
    session.clear()
    return redirect(url_for("admin_login"))


# --------------------------------------------------------------------------
# ADMIN: dashboard
# --------------------------------------------------------------------------
@app.route("/admin/")
@login_required
def admin_home():
    count = lambda sql: q(sql, one=True)[0]
    stats = {
        "cat_active": count("SELECT COUNT(*) FROM category_list WHERE status=1"),
        "cat_inactive": count("SELECT COUNT(*) FROM category_list WHERE status=0"),
        "item_pending": count("SELECT COUNT(*) FROM item_list WHERE status=0"),
        "item_published": count("SELECT COUNT(*) FROM item_list WHERE status=1"),
        "item_claimed": count("SELECT COUNT(*) FROM item_list WHERE status=2"),
        "unread": count("SELECT COUNT(*) FROM inquiry_list WHERE status=0"),
    }
    banner_dir = os.path.join(UPLOAD_DIR, "banner")
    banners = sorted(os.listdir(banner_dir)) if os.path.isdir(banner_dir) else []
    return render_template("admin/home.html", stats=stats, banners=banners, page="home", title="Dashboard")


# --------------------------------------------------------------------------
# ADMIN: items
# --------------------------------------------------------------------------
@app.route("/admin/items")
@login_required
def admin_items():
    rows = q("SELECT i.*, COALESCE(c.name,'N/A') AS category FROM item_list i "
             "LEFT JOIN category_list c ON c.id=i.category_id ORDER BY i.created_at DESC")
    return render_template("admin/items.html", rows=rows, page="items", title="Items")


@app.route("/admin/items/<int:item_id>")
@login_required
def admin_item_view(item_id):
    row = q("SELECT i.*, COALESCE(c.name,'N/A') AS category FROM item_list i "
            "LEFT JOIN category_list c ON c.id=i.category_id WHERE i.id=?", (item_id,), one=True)
    if not row:
        abort(404)
    return render_template("admin/item_view.html", r=row, page="items", title="View Item")


@app.route("/admin/items/new", methods=["GET", "POST"])
@app.route("/admin/items/<int:item_id>/edit", methods=["GET", "POST"])
@login_required
def admin_item_form(item_id=None):
    row = q("SELECT * FROM item_list WHERE id=?", (item_id,), one=True) if item_id else None
    if item_id and not row:
        abort(404)
    categories = q("SELECT * FROM category_list WHERE status=1 ORDER BY name")
    if request.method == "POST":
        f = request.form
        try:
            vals = (resolve_category(f["category_id"]), f["fullname"].strip(), f["title"].strip(),
                    f["description"].strip(), f["contact"].strip(), f.get("status", 0))
            if item_id:
                execute("UPDATE item_list SET category_id=?, fullname=?, title=?, description=?, contact=?, status=?, "
                        "updated_at=datetime('now','localtime') WHERE id=?", vals + (item_id,))
                iid = item_id
                flash("Item Data has been updated successfully.", "success")
            else:
                iid = execute("INSERT INTO item_list (category_id, fullname, title, description, contact, status) "
                              "VALUES (?,?,?,?,?,?)", vals)
                flash("New Item Data has been saved successfully.", "success")
            path = save_upload(request.files.get("image"), "items", str(iid))
            if path:
                execute("UPDATE item_list SET image_path=? WHERE id=?", (path, iid))
            return redirect(url_for("admin_item_view", item_id=iid))
        except ValueError as e:
            flash(str(e), "danger")
    return render_template("admin/item_form.html", r=row, categories=categories, page="items",
                           title="Update Item" if row else "New Item")


@app.route("/admin/items/<int:item_id>/delete", methods=["POST"])
@login_required
def admin_item_delete(item_id):
    execute("DELETE FROM item_list WHERE id=?", (item_id,))
    flash("Item Data successfully deleted.", "success")
    return redirect(url_for("admin_items"))


# --------------------------------------------------------------------------
# ADMIN: categories
# --------------------------------------------------------------------------
@app.route("/admin/categories")
@login_required
def admin_categories():
    rows = q("SELECT * FROM category_list ORDER BY created_at DESC")
    return render_template("admin/categories.html", rows=rows, page="categories", title="Categories")


@app.route("/admin/categories/<int:cid>")
@login_required
def admin_category_view(cid):
    row = q("SELECT * FROM category_list WHERE id=?", (cid,), one=True)
    if not row:
        abort(404)
    return render_template("admin/category_view.html", r=row, page="categories", title="View Category")


@app.route("/admin/categories/new", methods=["GET", "POST"])
@app.route("/admin/categories/<int:cid>/edit", methods=["GET", "POST"])
@login_required
def admin_category_form(cid=None):
    row = q("SELECT * FROM category_list WHERE id=?", (cid,), one=True) if cid else None
    if cid and not row:
        abort(404)
    if request.method == "POST":
        name = request.form["name"].strip()
        dup = q("SELECT id FROM category_list WHERE name=? AND id != ?", (name, cid or 0), one=True)
        if dup:
            flash("Category name already exists.", "danger")
        else:
            vals = (name, request.form.get("description", "").strip(), request.form.get("status", 1))
            if cid:
                execute("UPDATE category_list SET name=?, description=?, status=?, "
                        "updated_at=datetime('now','localtime') WHERE id=?", vals + (cid,))
                flash("Category successfully updated.", "success")
            else:
                cid = execute("INSERT INTO category_list (name, description, status) VALUES (?,?,?)", vals)
                flash("New Category successfully saved.", "success")
            return redirect(url_for("admin_category_view", cid=cid))
    return render_template("admin/category_form.html", r=row, page="categories",
                           title="Update Category" if row else "New Category")


@app.route("/admin/categories/<int:cid>/delete", methods=["POST"])
@login_required
def admin_category_delete(cid):
    execute("DELETE FROM category_list WHERE id=?", (cid,))
    flash("Category successfully deleted.", "success")
    return redirect(url_for("admin_categories"))


# --------------------------------------------------------------------------
# ADMIN: inquiries (messages)
# --------------------------------------------------------------------------
@app.route("/admin/inquiries")
@login_required
def admin_inquiries():
    rows = q("SELECT * FROM inquiry_list ORDER BY status ASC, created_at DESC")
    return render_template("admin/inquiries.html", rows=rows, page="inquiries", title="Messages")


@app.route("/admin/inquiries/<int:iid>")
@login_required
def admin_inquiry_view(iid):
    row = q("SELECT * FROM inquiry_list WHERE id=?", (iid,), one=True)
    if not row:
        abort(404)
    execute("UPDATE inquiry_list SET status=1 WHERE id=?", (iid,))
    return render_template("admin/inquiry_view.html", r=row, page="inquiries", title="Message")


@app.route("/admin/inquiries/<int:iid>/delete", methods=["POST"])
@login_required
def admin_inquiry_delete(iid):
    execute("DELETE FROM inquiry_list WHERE id=?", (iid,))
    flash("Inquiry successfully deleted.", "success")
    return redirect(url_for("admin_inquiries"))


# --------------------------------------------------------------------------
# ADMIN: users
# --------------------------------------------------------------------------
@app.route("/admin/users")
@login_required
@admin_only
def admin_users():
    rows = q("SELECT * FROM users ORDER BY firstname, lastname")
    return render_template("admin/users.html", rows=rows, page="users", title="Users")


@app.route("/admin/users/new", methods=["GET", "POST"])
@app.route("/admin/users/<int:uid>/edit", methods=["GET", "POST"])
@login_required
@admin_only
def admin_user_form(uid=None):
    row = q("SELECT * FROM users WHERE id=?", (uid,), one=True) if uid else None
    if uid and not row:
        abort(404)
    if request.method == "POST":
        f = request.form
        username = f["username"].strip()
        if q("SELECT id FROM users WHERE username=? AND id != ?", (username, uid or 0), one=True):
            flash("Username already exists.", "danger")
        elif not uid and not f.get("password"):
            flash("Password is required for a new user.", "danger")
        else:
            try:
                if uid:
                    execute("UPDATE users SET firstname=?, middlename=?, lastname=?, username=?, type=? WHERE id=?",
                            (f["firstname"].strip(), f.get("middlename", "").strip(), f["lastname"].strip(),
                             username, f["type"], uid))
                    if f.get("password"):
                        execute("UPDATE users SET password=? WHERE id=?", (generate_password_hash(f["password"]), uid))
                    flash("User Details successfully updated.", "success")
                else:
                    uid = execute("INSERT INTO users (firstname, middlename, lastname, username, password, type) "
                                  "VALUES (?,?,?,?,?,?)",
                                  (f["firstname"].strip(), f.get("middlename", "").strip(), f["lastname"].strip(),
                                   username, generate_password_hash(f["password"]), f["type"]))
                    flash("User Details successfully saved.", "success")
                path = save_upload(request.files.get("img"), "avatars", str(uid))
                if path:
                    execute("UPDATE users SET avatar=? WHERE id=?", (path, uid))
                return redirect(url_for("admin_users"))
            except ValueError as e:
                flash(str(e), "danger")
    return render_template("admin/user_form.html", r=row, page="users",
                           title="Update User" if row else "New User")


@app.route("/admin/users/<int:uid>/delete", methods=["POST"])
@login_required
@admin_only
def admin_user_delete(uid):
    if uid == session["uid"]:
        flash("You cannot delete your own account.", "danger")
    else:
        execute("DELETE FROM users WHERE id=?", (uid,))
        flash("User successfully deleted.", "success")
    return redirect(url_for("admin_users"))


# --------------------------------------------------------------------------
# ADMIN: pages + system information
# --------------------------------------------------------------------------
@app.route("/admin/pages/<name>", methods=["GET", "POST"])
@login_required
def admin_page_edit(name):
    if name != "welcome":
        abort(404)
    if request.method == "POST":
        os.makedirs(PAGES_DIR, exist_ok=True)
        with open(os.path.join(PAGES_DIR, f"{name}.html"), "w", encoding="utf-8") as fh:
            fh.write(request.form.get("content", ""))
        flash("Page Content has been updated successfully.", "success")
        return redirect(url_for("admin_page_edit", name=name))
    return render_template("admin/page_edit.html", name=name, content=read_page(name),
                           page=f"page_{name}", title=f"{name.title()} Page")


@app.route("/admin/system", methods=["GET", "POST"])
@login_required
@admin_only
def admin_system():
    if request.method == "POST":
        for key in ("name", "short_name", "phone", "mobile", "email", "address"):
            if key in request.form:
                execute("INSERT INTO system_info (meta_field, meta_value) VALUES (?,?) "
                        "ON CONFLICT(meta_field) DO UPDATE SET meta_value=excluded.meta_value",
                        (key, request.form[key].strip()))
        try:
            for field, folder, base in (("logo", "", "logo"), ("cover", "", "cover")):
                file = request.files.get(field)
                if file and file.filename:
                    if not allowed(file.filename):
                        raise ValueError("Image file type is invalid (use PNG or JPG).")
                    ext = file.filename.rsplit(".", 1)[1].lower()
                    rel = f"uploads/{base}.{ext}"
                    file.save(os.path.join(BASE_DIR, "static", rel))
                    execute("INSERT INTO system_info (meta_field, meta_value) VALUES (?,?) "
                            "ON CONFLICT(meta_field) DO UPDATE SET meta_value=excluded.meta_value",
                            (field, f"{rel}?v={int(time.time())}"))
            for file in request.files.getlist("banners"):
                if file and file.filename:
                    if not allowed(file.filename):
                        raise ValueError("Banner image type is invalid (use PNG or JPG).")
                    ext = file.filename.rsplit(".", 1)[1].lower()
                    file.save(os.path.join(UPLOAD_DIR, "banner", f"banner-{int(time.time()*1000)}.{ext}"))
            flash("System Information successfully updated.", "success")
        except ValueError as e:
            flash(str(e), "danger")
        return redirect(url_for("admin_system"))
    banner_dir = os.path.join(UPLOAD_DIR, "banner")
    banners = sorted(os.listdir(banner_dir)) if os.path.isdir(banner_dir) else []
    return render_template("admin/system.html", banners=banners, page="system", title="System Information")


@app.route("/admin/banner/<name>/delete", methods=["POST"])
@login_required
@admin_only
def admin_banner_delete(name):
    p = os.path.join(UPLOAD_DIR, "banner", os.path.basename(name))
    if os.path.isfile(p):
        os.remove(p)
        flash("Banner image removed.", "success")
    return redirect(url_for("admin_system"))


@app.errorhandler(404)
def not_found(_e):
    return render_template("404.html"), 404


@app.errorhandler(413)
def too_large(_e):
    flash("That file is too large (max 8 MB).", "danger")
    return redirect(request.referrer or url_for("home"))


init_db()

if __name__ == "__main__":
    app.run(debug=True)
