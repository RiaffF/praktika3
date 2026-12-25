import pytest
from datetime import date, timedelta
from sqlalchemy.orm import Session
from fastapi.testclient import TestClient
from app.main import app, get_db, hash_password, verify_password
from app.database import engine
from app.models import Book, CartItem, Rental

client = TestClient(app)


def test_unit_cart_total_calculation():
    book1 = Book(id=1, title="Война и мир", isbn="111",
                 total_copies=5, available_copies=5)
    book2 = Book(id=2, title="Анна Каренина", isbn="222",
                 total_copies=3, available_copies=3)

    book1.price = 500
    book2.price = 400

    items = [
        CartItem(book=book1, quantity=2),
        CartItem(book=book2, quantity=3)
    ]

    total = sum(item.book.price * item.quantity for item in items)
    assert total == 2200


def test_unit_password_hashing():
    password = "my_secret_password"
    hashed = hash_password(password)

    assert hashed != password
    assert verify_password(password, hashed) is True
    assert verify_password("wrong_password", hashed) is False


def test_unit_book_availability():
    book = Book(
        id=1, title="Тестовая книга", isbn="123",
        total_copies=5, available_copies=2
    )

    assert book.available_copies > 0
    assert book.available_copies < book.total_copies
    assert book.total_copies - book.available_copies == 3


def test_blackbox_main_page_loads():
    response = client.get("/")
    assert response.status_code == 200
    assert "Авторизация" in response.text


def test_blackbox_login_with_wrong_credentials():
    response = client.post("/login", data={
        "email": "nobody@example.com",
        "password": "anything"
    })
    assert response.status_code == 200
    assert "не найден" in response.text.lower()


def test_blackbox_catalog_requires_auth():
    response = client.get("/catalog", follow_redirects=False)
    assert response.status_code == 302
    location = response.headers.get("location", "")
    assert location == "/"
