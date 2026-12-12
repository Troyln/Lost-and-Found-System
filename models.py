from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
from extensions import db

class User(db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    firstname = db.Column(db.String(50), nullable=False)
    lastname = db.Column(db.String(50), nullable=False)
    email = db.Column(db.String(100), unique=True, nullable=False)
    type = db.Column(db.Integer, default=0)  # 1 = admin, 0 = staff
    avatar = db.Column(db.String(255), default="avatar.png")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    @property
    def is_admin(self):
        return self.type == 1


class Category(db.Model):
    __tablename__ = "categories"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    description = db.Column(db.Text, default="")
    status = db.Column(db.Integer, default=1)  # 1 = active, 0 = inactive
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    items = db.relationship("Item", backref="category", lazy=True)

    def __repr__(self):
        return f"<Category {self.name}>"


class Item(db.Model):
    __tablename__ = "items"
    id = db.Column(db.Integer, primary_key=True)
    category_id = db.Column(db.Integer, db.ForeignKey("categories.id"), nullable=False)
    fullname = db.Column(db.String(100), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=False)
    contact = db.Column(db.String(200), nullable=False)
    image_path = db.Column(db.String(255), default="")
    status = db.Column(db.Integer, default=0)  # 0 = pending, 1 = published, 2 = claimed
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    inquiries = db.relationship("Inquiry", backref="item", lazy=True)

    def __repr__(self):
        return f"<Item {self.title}>"


class Inquiry(db.Model):
    __tablename__ = "inquiries"
    id = db.Column(db.Integer, primary_key=True)
    item_id = db.Column(db.Integer, db.ForeignKey("items.id"), nullable=True)
    fullname = db.Column(db.String(100), nullable=False)
    contact = db.Column(db.String(200), nullable=False)
    email = db.Column(db.String(100), nullable=False)
    message = db.Column(db.Text, nullable=False)
    status = db.Column(db.Integer, default=0)  # 0 = new, 1 = read, 2 = replied
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f"<Inquiry {self.id} for Item {self.item_id}>"


class SystemInfo(db.Model):
    __tablename__ = "system_info"
    key = db.Column(db.String(50), primary_key=True)
    value = db.Column(db.Text, default="")
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    @staticmethod
    def get_system_info():
        rows = SystemInfo.query.all()
        info = {row.key: row.value for row in rows}
        if info.get("site_name"):
            info["name"] = info["site_name"]
        elif info.get("name"):
            info["site_name"] = info["name"]
        return info

    @staticmethod
    def set_system_info(data):
        if "site_name" in data:
            data = dict(data)
            data["name"] = data["site_name"]
        elif "name" in data:
            data = dict(data)
            data["site_name"] = data["name"]
        for key, value in data.items():
            row = SystemInfo.query.get(key)
            if row:
                row.value = value
            else:
                row = SystemInfo(key=key, value=value)
                db.session.add(row)
        db.session.commit()


def seed_data():
    LOREM = ("Lorem ipsum dolor sit amet, consectetur adipiscing elit. Donec id est enim. "
             "Fusce malesuada dapibus lobortis. Maecenas commodo cursus ante, a efficitur lorem ultrices a.")

    if not Category.query.first():
        cats = [
            Category(name="Mobile Phones", description=LOREM, status=1),
            Category(name="Keys", description=LOREM, status=1),
            Category(name="Watches", description=LOREM, status=1),
        ]
        db.session.add_all(cats)
        db.session.flush()

    if not Item.query.first():
        items = [
            Item(
                id=1, category_id=2, fullname="Mark Cooper",
                title="Found Keys at Central Park", description=LOREM, contact="09123564789",
                image_path="uploads/items/1.png", status=1
            ),
            Item(
                id=3, category_id=1, fullname="Claire Blake",
                title="Found an Android Phone @ Restaurant Parking Lot", description=LOREM, contact="09123654897",
                image_path="uploads/items/3.png", status=1
            ),
            Item(
                id=5, category_id=3, fullname="Samantha Lou",
                title="Found a Watch left @ Room 101", description=LOREM, contact="09457778988",
                image_path="uploads/items/5.png", status=1
            ),
            Item(
                id=6, category_id=1, fullname="Wilson Smith",
                title="Found Something @ The Mall", description=LOREM, contact="09123564789",
                image_path=None, status=0
            ),
        ]
        db.session.add_all(items)

    if not Inquiry.query.first():
        inquiry = Inquiry(
            fullname="Jane Doe", contact="09123546788", email="jdoe@mail.com",
            message="Vestibulum suscipit felis at magna congue gravida. Quisque interdum eu odio sed vulputate.", status=1
        )
        db.session.add(inquiry)

    if not User.query.filter_by(username="admin").first():
        admin = User(
            username="admin",
            firstname="Administrator",
            lastname="Admin",
            email="admin@example.com",
            type=1,
        )
        admin.set_password("admin123")
        db.session.add(admin)

    sys_info = {
        "name": "Lost and Found Information System",
        "short_name": "Python - LFIS",
        "logo": "uploads/logo.png",
        "cover": "uploads/cover.png",
        "contact_email": "info@simpleorganization.org",
        "contact_phone": "903-436-9356",
        "address": "4226 Florence Street, Arlington, Texas, 76011",
    }
    # Only seed values that do not already exist. Repeated application
    # startup must not overwrite administrator changes.
    for key, value in sys_info.items():
        if SystemInfo.query.get(key) is None:
            db.session.add(SystemInfo(key=key, value=value))

    db.session.commit()