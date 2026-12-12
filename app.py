"""
Lost and Found Information System - Flask Application Factory
Blueprint-based modular architecture with CSRF protection, migrations, rate limiting.

Run:   python app.py          (development)
       gunicorn app:app       (production)

Open:  http://127.0.0.1:5000          (public site)
       http://127.0.0.1:5000/admin    (management site)
"""

import os
from datetime import datetime
from flask import Flask, session
from config import config
from extensions import init_extensions
from models import seed_data


def create_app(config_name=None, init_database=True):
    """Application factory."""
    config_name = config_name or os.environ.get("FLASK_CONFIG", "default")
    app = Flask(__name__)
    app.config.from_object(config[config_name])
    app.config.setdefault("PAGE_CONTENT_DIR", os.path.join(app.root_path, "data", "pages"))

    # Initialize extensions
    init_extensions(app)

    # Import models to register with SQLAlchemy
    from models import db, User, Category, Item, Inquiry, SystemInfo

    # Register blueprints
    from blueprints.public import public_bp
    from blueprints.admin import admin_bp
    app.register_blueprint(public_bp)
    app.register_blueprint(admin_bp, url_prefix="/admin")

    # Template helpers
    @app.template_global()
    def img(path):
        """Return URL for uploaded file with fallback to logo."""
        info = SystemInfo.get_system_info()
        if path:
            clean = path.split("?")[0]
            full = os.path.join(app.root_path, "static", clean)
            if os.path.isfile(full):
                return app.url_for("static", filename=path.split("?")[0]) + ("?" + path.split("?")[1] if "?" in path else "")
        return app.url_for("static", filename=info.get("logo", "logo.png").split("?")[0])

    @app.template_filter("dt")
    def fmt_dt(value):
        """Format datetime string."""
        if not value:
            return ""
        try:
            if isinstance(value, str):
                return value[:16].replace("T", " ")
            return value.strftime("%Y-%m-%d %H:%M")
        except Exception:
            return str(value)

    @app.template_filter("nl2br")
    def nl2br(value):
        """Convert newlines to <br> tags."""
        from markupsafe import Markup, escape
        return Markup("<br>".join(str(escape(value or "")).splitlines()))

    @app.context_processor
    def inject_globals():
        return {
            "info": SystemInfo.get_system_info(),
            "img": img,
            "current_user": User.query.get(session["uid"]) if "uid" in session else None,
            "year": datetime.now().year,
        }

    # Error handlers
    @app.errorhandler(404)
    def not_found(_e):
        from flask import render_template
        return render_template("404.html"), 404

    @app.errorhandler(413)
    def too_large(_e):
        from flask import flash, redirect, request
        flash("That file is too large (max 8 MB).", "danger")
        return redirect(request.referrer or app.url_for("public.home"))

    # Initialize database if requested
    if init_database:
        with app.app_context():
            db.create_all()
            seed_data()

    return app


# For direct execution
if __name__ == "__main__":
    from flask import session
    from datetime import datetime
    app = create_app()
    app.run(debug=True)