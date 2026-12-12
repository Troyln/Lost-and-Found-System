"""Admin panel blueprint."""
from flask import (Blueprint, render_template, request, redirect, url_for,
                   flash, abort, session, send_file, current_app)
from functools import wraps
from datetime import datetime
import os
import io
import time
from werkzeug.utils import secure_filename

from models import (db, User, Category, Item, Inquiry, SystemInfo)
from forms import (LoginForm, ItemForm, CategoryForm, InquiryForm,
                   UserForm, SystemInfoForm, PageEditForm, DeleteForm)
from extensions import limiter
from blueprints.public import save_upload, resolve_category


def read_page(name):
    pages_dir = os.path.join(current_app.root_path, "data", "pages")
    p = os.path.join(pages_dir, f"{name}.html")
    return open(p, encoding="utf-8").read() if os.path.isfile(p) else ""

admin_bp = Blueprint("admin", __name__, template_folder="../../templates/admin")


def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "uid" not in session:
            flash("Please log in to access the admin panel.", "warning")
            return redirect(url_for("admin.login", next=request.url))
        return f(*args, **kwargs)
    return decorated_function


def admin_only(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        user = User.query.get(session.get("uid"))
        if not user or not user.is_admin:
            flash("Administrator access required.", "danger")
            return redirect(url_for("admin.home"))
        return f(*args, **kwargs)
    return decorated_function


@admin_bp.before_request
def load_user():
    if "uid" in session:
        request.current_user = User.query.get(session["uid"])
    else:
        request.current_user = None


@admin_bp.context_processor
def inject_info():
    return dict(info=SystemInfo.get_system_info())


@admin_bp.route("/login", methods=["GET", "POST"])
@limiter.limit("5 per minute")
def login():
    if "uid" in session:
        return redirect(url_for("admin.home"))
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(username=form.username.data).first()
        if user and user.check_password(form.password.data):
            session["uid"] = user.id
            session.permanent = True
            flash(f"Welcome back, {user.firstname}!", "success")
            next_url = request.args.get("next") or url_for("admin.home")
            return redirect(next_url)
        flash("Invalid username or password.", "danger")
    return render_template("login.html", form=form)


@admin_bp.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("admin.login"))


@admin_bp.route("/")
@login_required
def home():
    stats = {
        "total_items": Item.query.count(),
        "pending_items": Item.query.filter_by(status=0).count(),
        "published_items": Item.query.filter_by(status=1).count(),
        "claimed_items": Item.query.filter_by(status=2).count(),
        "total_categories": Category.query.count(),
        "total_inquiries": Inquiry.query.count(),
        "unread_inquiries": Inquiry.query.filter_by(status=0).count(),
        "total_users": User.query.count(),
    }
    recent_items = Item.query.order_by(Item.created_at.desc()).limit(5).all()
    recent_inquiries = Inquiry.query.order_by(Inquiry.created_at.desc()).limit(5).all()
    return render_template("dashboard.html", stats=stats, recent_items=recent_items,
                           recent_inquiries=recent_inquiries, page="home")


# --- Items ---
@admin_bp.route("/items")
@login_required
def items():
    page = request.args.get("page", 1, type=int)
    status_filter = request.args.get("status", type=int)
    query = Item.query.order_by(Item.created_at.desc())
    if status_filter is not None:
        query = query.filter_by(status=status_filter)
    pagination = query.paginate(page=page, per_page=20, error_out=False)
    return render_template("admin_items.html", pagination=pagination, status_filter=status_filter, page="items")


@admin_bp.route("/items/new", methods=["GET", "POST"])
@login_required
def item_new():
    form = ItemForm()
    form.category_id.choices = [(str(c.id), c.name) for c in Category.query.filter_by(status=1).order_by(Category.name).all()]
    if form.validate_on_submit():
        try:
            cat_id = resolve_category(form.category_id.data)
            item = Item(
                category_id=cat_id,
                fullname=form.fullname.data.strip(),
                title=form.title.data.strip(),
                description=form.description.data.strip(),
                contact=form.contact.data.strip(),
                status=form.status.data
            )
            db.session.add(item)
            db.session.flush()
            path = save_upload(form.image.data, "items", str(item.id))
            if path:
                item.image_path = path
            db.session.commit()
            flash("Item created successfully.", "success")
            return redirect(url_for("admin.items"))
        except ValueError as e:
            flash(str(e), "danger")
    return render_template("admin_item_form.html", form=form, item=None, page="items")


@admin_bp.route("/items/<int:item_id>")
@login_required
def item_view(item_id):
    item = Item.query.get_or_404(item_id)
    return render_template("admin_item_view.html", item=item, page="items")


@admin_bp.route("/items/<int:item_id>/edit", methods=["GET", "POST"])
@login_required
def item_edit(item_id):
    item = Item.query.get_or_404(item_id)
    form = ItemForm(obj=item)
    form.category_id.choices = [(str(c.id), c.name) for c in Category.query.filter_by(status=1).order_by(Category.name).all()]
    if form.validate_on_submit():
        try:
            item.category_id = resolve_category(form.category_id.data)
            item.fullname = form.fullname.data.strip()
            item.title = form.title.data.strip()
            item.description = form.description.data.strip()
            item.contact = form.contact.data.strip()
            item.status = form.status.data
            path = save_upload(form.image.data, "items", str(item.id))
            if path:
                item.image_path = path
            db.session.commit()
            flash("Item updated successfully.", "success")
            return redirect(url_for("admin.items"))
        except ValueError as e:
            db.session.rollback()
            flash(str(e), "danger")
    return render_template("admin_item_form.html", form=form, item=item, page="items")


@admin_bp.route("/items/<int:item_id>/delete", methods=["POST"])
@login_required
def item_delete(item_id):
    item = Item.query.get_or_404(item_id)
    db.session.delete(item)
    db.session.commit()
    flash("Item deleted.", "success")
    return redirect(url_for("admin.items"))


# --- Categories ---
@admin_bp.route("/categories")
@login_required
def categories():
    cats = Category.query.order_by(Category.name).all()
    return render_template("admin_categories.html", categories=cats, page="categories")


@admin_bp.route("/categories/new", methods=["GET", "POST"])
@login_required
def category_new():
    form = CategoryForm()
    if form.validate_on_submit():
        cat = Category(
            name=form.name.data.strip(),
            description=form.description.data.strip(),
            status=form.status.data
        )
        db.session.add(cat)
        db.session.commit()
        flash("Category created.", "success")
        return redirect(url_for("admin.categories"))
    return render_template("admin_category_form.html", form=form, category=None, page="categories")


@admin_bp.route("/categories/<int:cat_id>/edit", methods=["GET", "POST"])
@login_required
def category_edit(cat_id):
    cat = Category.query.get_or_404(cat_id)
    form = CategoryForm(obj=cat)
    form.obj = cat
    if form.validate_on_submit():
        cat.name = form.name.data.strip()
        cat.description = form.description.data.strip()
        cat.status = form.status.data
        db.session.commit()
        flash("Category updated.", "success")
        return redirect(url_for("admin.categories"))
    return render_template("admin_category_form.html", form=form, category=cat, page="categories")


@admin_bp.route("/categories/<int:cat_id>")
@login_required
def category_view(cat_id):
    cat = Category.query.get_or_404(cat_id)
    return render_template("admin_category_view.html", category=cat, page="categories")


@admin_bp.route("/categories/<int:cat_id>/delete", methods=["POST"])
@login_required
def category_delete(cat_id):
    cat = Category.query.get_or_404(cat_id)
    if cat.items:
        flash("Cannot delete category with associated items.", "danger")
    else:
        db.session.delete(cat)
        db.session.commit()
        flash("Category deleted.", "success")
    return redirect(url_for("admin.categories"))


# --- Inquiries ---
@admin_bp.route("/inquiries")
@login_required
def inquiries():
    page = request.args.get("page", 1, type=int)
    pagination = Inquiry.query.order_by(Inquiry.created_at.desc()).paginate(page=page, per_page=20, error_out=False)
    return render_template("admin_inquiries.html", pagination=pagination, page="inquiries")


@admin_bp.route("/inquiries/<int:inq_id>")
@login_required
def inquiry_view(inq_id):
    inquiry = Inquiry.query.get_or_404(inq_id)
    if inquiry.status == 0:
        inquiry.status = 1
        db.session.commit()
    return render_template("admin_inquiry_view.html", inquiry=inquiry, page="inquiries")


@admin_bp.route("/inquiries/<int:inq_id>/delete", methods=["POST"])
@login_required
def inquiry_delete(inq_id):
    inquiry = Inquiry.query.get_or_404(inq_id)
    db.session.delete(inquiry)
    db.session.commit()
    flash("Inquiry deleted.", "success")
    return redirect(url_for("admin.inquiries"))


# --- Users ---
@admin_bp.route("/users")
@login_required
@admin_only
def users():
    user_list = User.query.order_by(User.created_at.desc()).all()
    return render_template("admin_users.html", users=user_list, page="users")


@admin_bp.route("/users/new", methods=["GET", "POST"])
@login_required
@admin_only
def user_new():
    form = UserForm()
    if form.validate_on_submit():
        user = User(
            username=form.username.data.strip(),
            firstname=form.firstname.data.strip(),
            lastname=form.lastname.data.strip(),
            email=form.email.data.strip(),
            type=form.type.data
        )
        if form.password.data:
            user.set_password(form.password.data)
        else:
            user.set_password("changeme123")
        db.session.add(user)
        db.session.commit()
        flash("User created.", "success")
        return redirect(url_for("admin.users"))
    return render_template("admin_user_form.html", form=form, user=None, page="users")


@admin_bp.route("/users/<int:user_id>/edit", methods=["GET", "POST"])
@login_required
@admin_only
def user_edit(user_id):
    user = User.query.get_or_404(user_id)
    form = UserForm(obj=user)
    form.obj = user
    if form.validate_on_submit():
        user.username = form.username.data.strip()
        user.firstname = form.firstname.data.strip()
        user.lastname = form.lastname.data.strip()
        user.email = form.email.data.strip()
        user.type = form.type.data
        if form.password.data:
            user.set_password(form.password.data)
        avatar = request.files.get("img")
        if avatar and avatar.filename:
            try:
                path = save_upload(avatar, "avatars", str(user.id))
                if path:
                    user.avatar = path
            except ValueError as e:
                flash(str(e), "danger")
                return render_template("admin_user_form.html", form=form, user=user, page="users")
        db.session.commit()
        flash("User updated.", "success")
        return redirect(url_for("admin.users"))
    return render_template("admin_user_form.html", form=form, user=user, page="users")


@admin_bp.route("/users/<int:user_id>/delete", methods=["POST"])
@login_required
@admin_only
def user_delete(user_id):
    user = User.query.get_or_404(user_id)
    if user.id == session["uid"]:
        flash("You cannot delete yourself.", "danger")
        return redirect(url_for("admin.users"))
    db.session.delete(user)
    db.session.commit()
    flash("User deleted.", "success")
    return redirect(url_for("admin.users"))


# --- Pages (Welcome) ---
@admin_bp.route("/pages/<name>", methods=["GET", "POST"])
@login_required
@admin_only
def page_edit(name):
    if name not in ["welcome"]:
        abort(404)
    pages_dir = os.path.join(current_app.root_path, "data", "pages")
    os.makedirs(pages_dir, exist_ok=True)
    file_path = os.path.join(pages_dir, f"{name}.html")

    form = PageEditForm()
    if request.method == "GET":
        if os.path.isfile(file_path):
            with open(file_path, encoding="utf-8") as f:
                form.content.data = f.read()
        else:
            form.content.data = ""

    if form.validate_on_submit():
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(form.content.data)
        flash(f"{name.title()} page updated.", "success")
        return redirect(url_for("admin.page_edit", name=name))

    page_map = {"welcome": "page_welcome"}
    return render_template("page_edit.html", form=form, name=name, page=page_map.get(name, "pages"))


# --- System Information ---
@admin_bp.route("/system", methods=["GET", "POST"])
@login_required
@admin_only
def system():
    form = SystemInfoForm()
    info = SystemInfo.get_system_info()
    if request.method == "GET":
        form.site_name.data = info.get("site_name") or info.get("name", "")
        form.short_name.data = info.get("short_name", "")
        form.contact_email.data = info.get("contact_email", "")
        form.contact_phone.data = info.get("contact_phone", "")
        form.address.data = info.get("address", "")

    if form.validate_on_submit():
        logo_path = info.get("logo", "uploads/logo.png")
        cover_path = info.get("cover", "uploads/cover.png")
        if form.logo.data and getattr(form.logo.data, "filename", ""):
            try:
                uploaded = save_upload(form.logo.data, "", "logo")
                if uploaded:
                    logo_path = uploaded
            except ValueError as e:
                flash(str(e), "danger")
                return redirect(url_for("admin.system"))

        cover = request.files.get("cover")
        if cover and cover.filename:
            try:
                uploaded_cover = save_upload(cover, "", "cover")
                if uploaded_cover:
                    cover_path = uploaded_cover
            except ValueError as e:
                flash(str(e), "danger")
                return redirect(url_for("admin.system"))

        banners = request.files.getlist("banners")
        banner_dir = os.path.join(current_app.root_path, "static", "uploads", "banner")
        os.makedirs(banner_dir, exist_ok=True)
        for banner in banners:
            if not banner.filename:
                continue
            try:
                filename = secure_filename(banner.filename)
                name, ext = os.path.splitext(filename)
                ext = ext.lower()
                if ext.lstrip(".") not in current_app.config["ALLOWED_EXTENSIONS"]:
                    raise ValueError("Banner file type is invalid (use PNG or JPG).")
                banner_name = f"{name}_{int(time.time())}{ext}"
                banner.save(os.path.join(banner_dir, banner_name))
            except ValueError as e:
                flash(str(e), "danger")
                return redirect(url_for("admin.system"))

        data = {
            "site_name": form.site_name.data.strip(),
            "short_name": form.short_name.data.strip(),
            "logo": logo_path,
            "cover": cover_path,
            "contact_email": form.contact_email.data.strip(),
            "contact_phone": form.contact_phone.data.strip(),
            "address": form.address.data.strip(),
        }
        SystemInfo.set_system_info(data)
        flash("System information updated.", "success")
        return redirect(url_for("admin.system"))

    banner_dir = os.path.join(current_app.root_path, "static", "uploads", "banner")
    banners = sorted(os.listdir(banner_dir)) if os.path.isdir(banner_dir) else []
    return render_template("system.html", form=form, info=info, banners=banners, page="system")


@admin_bp.route("/system/banners/<path:name>/delete", methods=["POST"])
@login_required
@admin_only
def banner_delete(name):
    filename = secure_filename(name)
    banner_dir = os.path.join(current_app.root_path, "static", "uploads", "banner")
    path = os.path.join(banner_dir, filename)
    if filename and os.path.isfile(path):
        os.remove(path)
        flash("Banner deleted.", "success")
    else:
        flash("Banner not found.", "danger")
    return redirect(url_for("admin.system"))


# --- Reports ---
def export_excel(headers, rows, filename):
    from openpyxl import Workbook
    wb = Workbook()
    ws = wb.active
    ws.append(headers)
    for row in rows:
        ws.append(row)
    output = io.BytesIO()
    wb.save(output)
    output.seek(0)
    return send_file(output, download_name=filename, as_attachment=True,
                     mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


def export_pdf(headers, rows, title, filename):
    from reportlab.lib.pagesizes import letter, landscape
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer

    output = io.BytesIO()
    doc = SimpleDocTemplate(output, pagesize=landscape(letter), topMargin=30, bottomMargin=30)
    styles = getSampleStyleSheet()
    elements = []

    elements.append(Paragraph(title, styles["Title"]))
    elements.append(Paragraph(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}", styles["Normal"]))
    elements.append(Spacer(1, 12))

    data = [headers] + rows
    col_width = (720) / len(headers)
    table = Table(data, colWidths=[col_width] * len(headers), repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2c3e50")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("ALIGN", (0, 0), (-1, -1), "LEFT"),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f5f5f5")]),
    ]))
    elements.append(table)
    doc.build(elements)
    output.seek(0)
    return send_file(output, download_name=filename, as_attachment=True, mimetype="application/pdf")


@admin_bp.route("/reports/claimed")
@login_required
def claimed_report():
    page = request.args.get("page", 1, type=int)
    query = Item.query.filter_by(status=2).order_by(Item.updated_at.desc())
    pagination = query.paginate(page=page, per_page=20, error_out=False)
    return render_template("claimed_report.html", pagination=pagination, page="reports")


@admin_bp.route("/reports/claimed/export/excel")
@login_required
def claimed_export_excel():
    items = Item.query.filter_by(status=2).order_by(Item.updated_at.desc()).all()
    headers = ["ID", "Title", "Category", "Finder", "Contact", "Date Found", "Date Claimed", "Description"]
    rows = [[
        i.id, i.title, i.category.name if i.category else "N/A", i.fullname,
        i.contact, i.created_at.strftime("%Y-%m-%d"),
        i.updated_at.strftime("%Y-%m-%d") if i.updated_at != i.created_at else "",
        i.description[:200]
    ] for i in items]
    return export_excel(headers, rows, "claimed_items_report.xlsx")


@admin_bp.route("/reports/claimed/export/pdf")
@login_required
def claimed_export_pdf():
    items = Item.query.filter_by(status=2).order_by(Item.updated_at.desc()).all()
    headers = ["ID", "Title", "Category", "Finder", "Contact", "Date Found", "Date Claimed"]
    rows = [[
        i.id, i.title, i.category.name if i.category else "N/A", i.fullname,
        i.contact, i.created_at.strftime("%Y-%m-%d"),
        i.updated_at.strftime("%Y-%m-%d") if i.updated_at != i.created_at else ""
    ] for i in items]
    return export_pdf(headers, rows, "Claimed Items Report", "claimed_items_report.pdf")


@admin_bp.route("/reports/lost")
@login_required
def lost_report():
    page = request.args.get("page", 1, type=int)
    query = Item.query.filter(Item.status.in_([0, 1])).order_by(Item.created_at.desc())
    pagination = query.paginate(page=page, per_page=20, error_out=False)
    return render_template("lost_report.html", pagination=pagination, page="reports")


@admin_bp.route("/reports/lost/export/excel")
@login_required
def lost_export_excel():
    items = Item.query.filter(Item.status.in_([0, 1])).order_by(Item.created_at.desc()).all()
    headers = ["ID", "Title", "Category", "Finder", "Contact", "Status", "Date Reported", "Description"]
    rows = [[
        i.id, i.title, i.category.name if i.category else "N/A", i.fullname,
        i.contact, {0: "Pending", 1: "Published", 2: "Claimed"}.get(i.status, "Unknown"),
        i.created_at.strftime("%Y-%m-%d"), i.description[:200]
    ] for i in items]
    return export_excel(headers, rows, "lost_items_report.xlsx")


@admin_bp.route("/reports/lost/export/pdf")
@login_required
def lost_export_pdf():
    items = Item.query.filter(Item.status.in_([0, 1])).order_by(Item.created_at.desc()).all()
    headers = ["ID", "Title", "Category", "Finder", "Contact", "Status", "Date Reported"]
    rows = [[
        i.id, i.title, i.category.name if i.category else "N/A", i.fullname,
        i.contact, {0: "Pending", 1: "Published", 2: "Claimed"}.get(i.status, "Unknown"),
        i.created_at.strftime("%Y-%m-%d")
    ] for i in items]
    return export_pdf(headers, rows, "Lost Items Report", "lost_items_report.pdf")