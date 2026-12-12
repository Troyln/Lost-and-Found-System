import pytest
from models import User, Category, Item, Inquiry, SystemInfo


class TestUserModel:
    def test_create_user(self, app):
        with app.app_context():
            user = User(
                username="testuser",
                firstname="Test",
                lastname="User",
                email="test@example.com",
                type=0
            )
            user.set_password("password123")
            assert user.check_password("password123")
            assert not user.check_password("wrong")

    def test_admin_user(self, app):
        with app.app_context():
            admin = User.query.filter_by(username="testadmin").first()
            assert admin is not None
            assert admin.is_admin
            assert admin.check_password("testpass123")

    def test_unique_username(self, app):
        with app.app_context():
            from models import db
            user1 = User(
                username="uniqueuser",
                firstname="One",
                lastname="User",
                email="one@example.com"
            )
            user1.set_password("pass")
            db.session.add(user1)
            db.session.commit()

            user2 = User(
                username="uniqueuser",
                firstname="Two",
                lastname="User",
                email="two@example.com"
            )
            user2.set_password("pass")
            db.session.add(user2)
            with pytest.raises(Exception):
                db.session.commit()


class TestCategoryModel:
    def test_create_category(self, app):
        with app.app_context():
            from models import db
            cat = Category(name="Test Cat", description="Desc", status=1)
            db.session.add(cat)
            db.session.commit()
            assert cat.id is not None
            assert cat.name == "Test Cat"

    def test_category_relationship(self, app):
        with app.app_context():
            cat = Category.query.filter_by(name="Electronics").first()
            assert cat is not None
            items = cat.items
            assert len(items) >= 1


class TestItemModel:
    def test_create_item(self, app):
        with app.app_context():
            from models import db
            cat = Category.query.filter_by(name="Electronics").first()
            item = Item(
                category_id=cat.id,
                fullname="Finder",
                title="New Item",
                description="Description",
                contact="09123456789",
                status=1
            )
            db.session.add(item)
            db.session.commit()
            assert item.id is not None
            assert item.category_id == cat.id
            assert item.status == 1


class TestInquiryModel:
    def test_create_inquiry(self, app):
        with app.app_context():
            from models import db
            item = Item.query.first()
            inquiry = Inquiry(
                item_id=item.id,
                fullname="Inquirer",
                contact="09123456789",
                email="inq@example.com",
                message="Test message"
            )
            db.session.add(inquiry)
            db.session.commit()
            assert inquiry.id is not None
            assert inquiry.item_id == item.id


class TestSystemInfo:
    def test_get_set_system_info(self, app):
        with app.app_context():
            info = SystemInfo.get_system_info()
            assert "site_name" in info
            assert info["site_name"] == "Test System"

    def test_update_system_info(self, app):
        with app.app_context():
            SystemInfo.set_system_info({"site_name": "New Name"})
            info = SystemInfo.get_system_info()
            assert info["site_name"] == "New Name"
            assert info["name"] == "New Name"

    def test_seed_does_not_overwrite_updated_system_info(self, app):
        with app.app_context():
            SystemInfo.set_system_info({
                "site_name": "Persistent Name",
                "short_name": "Persistent",
                "contact_email": "persistent@example.com",
            })
            from models import seed_data
            seed_data()
            info = SystemInfo.get_system_info()
            assert info["site_name"] == "Persistent Name"
            assert info["name"] == "Persistent Name"
            assert info["short_name"] == "Persistent"
            assert info["contact_email"] == "persistent@example.com"


class TestDatabaseSeeding:
    def test_seed_data_exists(self, app):
        with app.app_context():
            assert User.query.filter_by(username="testadmin").first() is not None
            assert Category.query.filter_by(name="Electronics").first() is not None
            assert Item.query.first() is not None
            assert Inquiry.query.first() is not None
            info = SystemInfo.get_system_info()
            assert info["site_name"] == "Test System"