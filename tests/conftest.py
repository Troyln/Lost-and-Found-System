import pytest
import tempfile
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

previous_flask_config = os.environ.get("FLASK_CONFIG")
os.environ["FLASK_CONFIG"] = "testing"
from app import create_app
if previous_flask_config is None:
    os.environ.pop("FLASK_CONFIG", None)
else:
    os.environ["FLASK_CONFIG"] = previous_flask_config
from models import db, User, Category, Item, Inquiry, SystemInfo


@pytest.fixture
def app(tmp_path):
    """Create application for testing."""
    db_fd, db_path = tempfile.mkstemp(suffix=".db")
    os.close(db_fd)

    app = create_app("testing", init_database=False)
    app.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{db_path}"
    app.config["WTF_CSRF_ENABLED"] = False
    app.config["PAGE_CONTENT_DIR"] = str(tmp_path / "pages")
    os.makedirs(app.config["PAGE_CONTENT_DIR"])

    with app.app_context():
        db.create_all()
        # Seed minimal data
        cat = Category(name="Electronics", description="Test", status=1)
        db.session.add(cat)
        db.session.flush()

        admin = User(
            username="testadmin",
            firstname="Test",
            lastname="Admin",
            email="testadmin@example.com",
            type=1
        )
        admin.set_password("testpass123")
        db.session.add(admin)

        item = Item(
            category_id=cat.id,
            fullname="Test Finder",
            title="Test Item",
            description="Test description",
            contact="09123456789",
            status=1
        )
        db.session.add(item)
        db.session.flush()

        inquiry = Inquiry(
            item_id=item.id,
            fullname="Test Inquirer",
            contact="09123456789",
            email="inquirer@example.com",
            message="Test message"
        )
        db.session.add(inquiry)

        sys_info = {
            "site_name": "Test System",
            "short_name": "TS",
            "logo": "logo.png",
            "contact_email": "test@example.com",
            "contact_phone": "",
            "address": "",
        }
        SystemInfo.set_system_info(sys_info)

        db.session.commit()

        yield app

    os.unlink(db_path)


@pytest.fixture
def client(app):
    """Test client."""
    return app.test_client()


@pytest.fixture
def auth_admin_client(client):
    """Authenticated admin client."""
    with client.session_transaction() as sess:
        # We'll log in via the login route
        pass

    response = client.post("/admin/login", data={
        "username": "testadmin",
        "password": "testpass123"
    }, follow_redirects=True)
    assert response.status_code == 200
    return client