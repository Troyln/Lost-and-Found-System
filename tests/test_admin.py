import pytest
from models import User, Category, Item, Inquiry


class TestAdminAuth:
    def test_login_page(self, client):
        response = client.get("/admin/login")
        assert response.status_code == 200
        assert b"Sign in" in response.data or b"Sign In" in response.data

    def test_login_valid(self, client):
        response = client.post("/admin/login", data={
            "username": "testadmin",
            "password": "testpass123"
        }, follow_redirects=True)
        assert response.status_code == 200
        assert b"Dashboard" in response.data or b"Welcome" in response.data

    def test_login_invalid(self, client):
        response = client.post("/admin/login", data={
            "username": "testadmin",
            "password": "wrongpass"
        })
        assert response.status_code == 200
        assert b"Invalid" in response.data or b"Incorrect" in response.data

    def test_logout(self, auth_admin_client):
        response = auth_admin_client.get("/admin/logout", follow_redirects=True)
        assert response.status_code == 200
        assert b"Sign in" in response.data or b"Sign In" in response.data

    def test_admin_required(self, client):
        # Create a non-admin user
        with client.application.app_context():
            from models import db
            staff = User(
                username="staff",
                firstname="Staff",
                lastname="User",
                email="staff@example.com",
                type=0
            )
            staff.set_password("staffpass")
            db.session.add(staff)
            db.session.commit()

        client.post("/admin/login", data={
            "username": "staff",
            "password": "staffpass"
        }, follow_redirects=True)

        response = client.get("/admin/users")
        assert response.status_code in (302, 403)
        # Should redirect or deny


class TestAdminDashboard:
    def test_dashboard(self, auth_admin_client):
        response = auth_admin_client.get("/admin/")
        assert response.status_code == 200
        assert b"Dashboard" in response.data
        assert b"Welcome to" not in response.data


class TestAdminItems:
    def test_items_list(self, auth_admin_client):
        response = auth_admin_client.get("/admin/items")
        assert response.status_code == 200
        assert b"Test Item" in response.data

    def test_item_view(self, auth_admin_client):
        response = auth_admin_client.get("/admin/items/1")
        assert response.status_code == 200
        assert b"Test Item" in response.data

    def test_item_new(self, auth_admin_client):
        response = auth_admin_client.get("/admin/items/new")
        assert response.status_code == 200

    def test_item_create(self, auth_admin_client):
        response = auth_admin_client.post("/admin/items/new", data={
            "category_id": "1",
            "fullname": "New Finder",
            "title": "New Item",
            "description": "New description",
            "contact": "09999999999",
            "status": "1"
        }, follow_redirects=True)
        assert response.status_code == 200
        assert b"New Item" in response.data

    def test_item_edit(self, auth_admin_client):
        response = auth_admin_client.get("/admin/items/1/edit")
        assert response.status_code == 200

    def test_item_update(self, auth_admin_client):
        response = auth_admin_client.post("/admin/items/1/edit", data={
            "category_id": "1",
            "fullname": "Updated Finder",
            "title": "Updated Item",
            "description": "Updated description",
            "contact": "09888888888",
            "status": "1"
        }, follow_redirects=True)
        assert response.status_code == 200
        assert b"Updated Item" in response.data

    def test_item_delete(self, auth_admin_client):
        with auth_admin_client.application.app_context():
            from models import db, Item
            item = Item(
                category_id=1,
                fullname="To Delete",
                title="Delete Me",
                description="Will be deleted",
                contact="09000000000",
                status=1
            )
            db.session.add(item)
            db.session.commit()
            item_id = item.id

        response = auth_admin_client.post(f"/admin/items/{item_id}/delete", follow_redirects=True)
        assert response.status_code == 200

        with auth_admin_client.application.app_context():
            from models import Item
            assert Item.query.get(item_id) is None


class TestAdminCategories:
    def test_categories_list(self, auth_admin_client):
        response = auth_admin_client.get("/admin/categories")
        assert response.status_code == 200
        assert b"Electronics" in response.data

    def test_category_new(self, auth_admin_client):
        response = auth_admin_client.get("/admin/categories/new")
        assert response.status_code == 200

    def test_category_create(self, auth_admin_client):
        response = auth_admin_client.post("/admin/categories/new", data={
            "name": "New Category",
            "description": "Test category",
            "status": "1"
        }, follow_redirects=True)
        assert response.status_code == 200
        assert b"New Category" in response.data

    def test_category_duplicate(self, auth_admin_client):
        response = auth_admin_client.post("/admin/categories/new", data={
            "name": "Electronics",
            "description": "Duplicate",
            "status": "1"
        })
        assert response.status_code == 200
        assert b"already exists" in response.data.lower() or b"duplicate" in response.data.lower()


class TestAdminInquiries:
    def test_inquiries_list(self, auth_admin_client):
        response = auth_admin_client.get("/admin/inquiries")
        assert response.status_code == 200
        assert b"Test Inquirer" in response.data

    def test_inquiry_view(self, auth_admin_client):
        response = auth_admin_client.get("/admin/inquiries/1")
        assert response.status_code == 200
        assert b"Test Inquirer" in response.data


class TestAdminUsers:
    def test_users_list(self, auth_admin_client):
        response = auth_admin_client.get("/admin/users")
        assert response.status_code == 200
        assert b"testadmin" in response.data

    def test_user_new(self, auth_admin_client):
        response = auth_admin_client.get("/admin/users/new")
        assert response.status_code == 200

    def test_user_create(self, auth_admin_client):
        response = auth_admin_client.post("/admin/users/new", data={
            "username": "newuser",
            "firstname": "New",
            "lastname": "User",
            "email": "newuser@example.com",
            "password": "newpass123",
            "confirm_password": "newpass123",
            "type": "0"
        }, follow_redirects=True)
        assert response.status_code == 200
        assert b"newuser" in response.data

    def test_user_cannot_delete_self(self, auth_admin_client):
        response = auth_admin_client.post("/admin/users/1/delete", follow_redirects=True)
        assert response.status_code == 200
        assert b"cannot delete yourself" in response.data.lower() or b"own account" in response.data.lower()


class TestAdminPages:
    def test_welcome_page_edit(self, auth_admin_client):
        response = auth_admin_client.get("/admin/pages/welcome")
        assert response.status_code == 200

    def test_welcome_page_update(self, auth_admin_client):
        response = auth_admin_client.post("/admin/pages/welcome", data={
            "content": "<p>Updated welcome content</p>"
        }, follow_redirects=True)
        assert response.status_code == 200


class TestAdminSystem:
    def test_system_page(self, auth_admin_client):
        response = auth_admin_client.get("/admin/system")
        assert response.status_code == 200
        assert b"System Information" in response.data

    def test_system_update(self, auth_admin_client):
        response = auth_admin_client.post("/admin/system", data={
            "site_name": "Updated System",
            "short_name": "US",
            "logo": "logo.png",
            "contact_email": "updated@example.com",
            "contact_phone": "",
            "address": ""
        }, follow_redirects=True)
        assert response.status_code == 200


class TestAdminReports:
    def test_claimed_report(self, auth_admin_client):
        response = auth_admin_client.get("/admin/reports/claimed")
        assert response.status_code == 200

    def test_lost_report(self, auth_admin_client):
        response = auth_admin_client.get("/admin/reports/lost")
        assert response.status_code == 200

    def test_claimed_export_excel(self, auth_admin_client):
        response = auth_admin_client.get("/admin/reports/claimed/export/excel")
        assert response.status_code == 200
        assert response.content_type == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

    def test_claimed_export_pdf(self, auth_admin_client):
        response = auth_admin_client.get("/admin/reports/claimed/export/pdf")
        assert response.status_code == 200
        assert response.content_type == "application/pdf"

    def test_lost_export_excel(self, auth_admin_client):
        response = auth_admin_client.get("/admin/reports/lost/export/excel")
        assert response.status_code == 200
        assert response.content_type == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

    def test_lost_export_pdf(self, auth_admin_client):
        response = auth_admin_client.get("/admin/reports/lost/export/pdf")
        assert response.status_code == 200
        assert response.content_type == "application/pdf"