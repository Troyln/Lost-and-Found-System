"""Public site blueprint."""
from flask import (Blueprint, render_template, request, redirect, url_for,
                   flash, abort, current_app)
from werkzeug.utils import secure_filename
import os
import time

from models import db, Category, Item, Inquiry, SystemInfo
from forms import ItemForm, InquiryForm
from extensions import limiter

public_bp = Blueprint("public", __name__, template_folder="../../templates/public")


def allowed_file(filename):
    return "." in filename and \
           filename.rsplit(".", 1)[1].lower() in current_app.config["ALLOWED_EXTENSIONS"]


def save_upload(file, folder, name_base):
    """Save an uploaded image. Returns the relative path (with cache-busting ?v=) or None."""
    if not file or not file.filename:
        return None
    if not allowed_file(file.filename):
        raise ValueError("Image file type is invalid (use PNG or JPG).")
    ext = file.filename.rsplit(".", 1)[1].lower()
    folder_part = f"{folder}/" if folder else ""
    rel = f"uploads/{folder_part}{name_base}.{ext}"
    full = os.path.join(current_app.root_path, "static", rel)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    # remove an older file with another extension
    for e in current_app.config["ALLOWED_EXTENSIONS"]:
        old = os.path.join(current_app.root_path, "static", f"uploads/{folder}/{name_base}.{e}")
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
        existing = Category.query.filter(db.func.lower(Category.name) == name.lower()).first()
        if existing:
            return existing.id
        cat = Category(name=name, description="", status=1)
        db.session.add(cat)
        db.session.flush()
        return cat.id
    if value.isdigit() and Category.query.get(int(value)):
        return int(value)
    raise ValueError("Please choose or type a category.")


def read_page(name):
    pages_dir = os.path.join(current_app.root_path, "data", "pages")
    p = os.path.join(pages_dir, f"{name}.html")
    return open(p, encoding="utf-8").read() if os.path.isfile(p) else ""


@public_bp.route("/")
def home():
    # Get recent published items for welcome page
    recent_items = Item.query.filter_by(status=1).order_by(Item.created_at.desc()).limit(5).all()
    return render_template("home.html", content=read_page("welcome"), page="home", items=recent_items)


@public_bp.route("/items")
def items():
    categories = Category.query.filter_by(status=1).all()
    cid = request.args.get("cid", type=int)
    cat = Category.query.get(cid) if cid else None
    search = request.args.get("q", "").strip()

    query = Item.query.filter_by(status=1)
    if cat:
        query = query.filter_by(category_id=cat.id)
    if search:
        query = query.filter(
            db.or_(
                Item.title.ilike(f"%{search}%"),
                Item.description.ilike(f"%{search}%")
            )
        )
    rows = query.order_by(Item.title.asc()).all()
    return render_template("items.html", categories=categories, cat=cat, rows=rows,
                           search=search, page="items")


@public_bp.route("/items/<int:item_id>")
def item_view(item_id):
    row = db.session.query(Item, Category.name.label("category_name")).\
        outerjoin(Category, Category.id == Item.category_id).\
        filter(Item.id == item_id).first()
    if not row:
        abort(404)
    item, category_name = row
    item.category_name = category_name or "N/A"
    return render_template("item_view.html", r=item, page="items")


@public_bp.route("/found", methods=["GET", "POST"])
@limiter.limit("10 per hour")
def found():
    categories = Category.query.filter_by(status=1).order_by(Category.name).all()
    form = ItemForm()
    form.category_id.choices = [(str(c.id), c.name) for c in categories]
    form.category_id.choices.insert(0, ("", "Select Category"))

    if form.validate_on_submit():
        try:
            cat_id = resolve_category(form.category_id.data)
            item = Item(
                category_id=cat_id,
                fullname=form.fullname.data.strip(),
                title=form.title.data.strip(),
                description=form.description.data.strip(),
                contact=form.contact.data.strip(),
                status=0  # pending
            )
            db.session.add(item)
            db.session.flush()

            path = save_upload(form.image.data, "items", str(item.id))
            if path:
                item.image_path = path
            db.session.commit()

            flash("Found Item Data successfully submitted. We'll review your submitted details first "
                  "before publishing it to the public.", "success")
            return redirect(url_for("public.found"))
        except ValueError as e:
            flash(str(e), "danger")
    elif request.method == "POST":
        # Form validation failed - errors will be shown via form.errors
        pass

    return render_template("found.html", categories=categories, form=form, page="found")


@public_bp.route("/contact", methods=["GET", "POST"])
@limiter.limit("5 per hour")
def contact():
    form = InquiryForm()
    if form.validate_on_submit():
        inquiry = Inquiry(
            fullname=form.fullname.data.strip(),
            contact=form.contact.data.strip(),
            email=form.email.data.strip(),
            message=form.message.data.strip()
        )
        db.session.add(inquiry)
        db.session.commit()
        flash("Your message has been sent successfully. We will reach out using your contact "
              "information as soon as we see your message. Thank you!", "success")
        return redirect(url_for("public.contact"))
    return render_template("contact.html", form=form, page="contact")


@public_bp.route("/about")
def about():
    return render_template("about.html", page="about")