import os

import pytest

from app import app as wsgi_app
from models import Item, Category, Inquiry


class TestPublicRoutes:
    def test_wsgi_app_entrypoint(self):
        response = wsgi_app.test_client().get("/")
        assert response.status_code == 200

    def test_home_page(self, client):
        response = client.get("/")
        assert response.status_code == 200
        assert b"Welcome" in response.data or b"Lost" in response.data

    def test_home_page_displays_saved_welcome_content(self, client, app):
        page_path = os.path.join(app.config["PAGE_CONTENT_DIR"], "welcome.html")
        with open(page_path, "w", encoding="utf-8") as page:
            page.write("<p>Welcome page test content</p>")

        response = client.get("/")

        assert response.status_code == 200
        assert b"Welcome page test content" in response.data

    def test_items_page(self, client):
        response = client.get("/items")
        assert response.status_code == 200
        assert b"Test Item" in response.data

    def test_items_filter_by_category(self, client):
        response = client.get("/items?cid=1")
        assert response.status_code == 200
        assert b"Test Item" in response.data

    def test_items_search(self, client):
        response = client.get("/items?q=Test")
        assert response.status_code == 200
        assert b"Test Item" in response.data

    def test_item_view(self, client):
        response = client.get("/items/1")
        assert response.status_code == 200
        assert b"Test Item" in response.data

    def test_item_view_404(self, client):
        response = client.get("/items/999")
        assert response.status_code == 404

    def test_found_page_get(self, client):
        response = client.get("/found")
        assert response.status_code == 200
        assert b"Report" in response.data or b"Found" in response.data

    def test_found_post_valid(self, client):
        response = client.post("/found", data={
            "category_id": "1",
            "fullname": "John Doe",
            "title": "Found Phone",
            "description": "Found an iPhone at the library",
            "contact": "09123456789"
        }, follow_redirects=True)
        assert response.status_code == 200
        assert b"success" in response.data.lower() or b"submitted" in response.data.lower()

    def test_found_post_new_category(self, client):
        response = client.post("/found", data={
            "category_id": "new:Accessories",
            "fullname": "Jane Doe",
            "title": "Found Headphones",
            "description": "Found headphones at cafe",
            "contact": "09876543210"
        }, follow_redirects=True)
        assert response.status_code == 200

    def test_found_post_invalid_category(self, client):
        response = client.post("/found", data={
            "category_id": "999",
            "fullname": "Jane Doe",
            "title": "Found Headphones",
            "description": "Found headphones at cafe",
            "contact": "09876543210"
        })
        assert response.status_code == 200
        assert b"choose or type" in response.data.lower() or b"invalid" in response.data.lower()

    def test_contact_page_get(self, client):
        response = client.get("/contact")
        assert response.status_code == 200
        assert b"Contact" in response.data

    def test_contact_post_valid(self, client):
        response = client.post("/contact", data={
            "fullname": "John Doe",
            "contact": "09123456789",
            "email": "john@example.com",
            "message": "Hello, this is a test message."
        }, follow_redirects=True)
        assert response.status_code == 200
        assert b"success" in response.data.lower() or b"sent" in response.data.lower()


class TestPublicRateLimiting:
    def test_found_rate_limit(self, client):
        for i in range(12):
            response = client.post("/found", data={
                "category_id": "1",
                "fullname": f"User {i}",
                "title": f"Item {i}",
                "description": f"Description {i}",
                "contact": "09123456789"
            })
            if i >= 10:
                assert response.status_code == 429

    def test_contact_rate_limit(self, client):
        for i in range(7):
            response = client.post("/contact", data={
                "fullname": f"User {i}",
                "contact": "09123456789",
                "email": f"user{i}@example.com",
                "message": f"Message {i}"
            })
            if i >= 5:
                assert response.status_code == 429