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

@pytest.fixture
def db_client():
    """Клиент, все изменения которого в базе откатываются после теста"""
    connection = engine.connect()
    transaction = connection.begin()
    session = Session(bind=connection, join_transaction_mode="create_savepoint")
    app.dependency_overrides[get_db] = lambda: session
    yield TestClient(app), session
    app.dependency_overrides.clear()
    session.close()
    transaction.rollback()
    connection.close()


def test_checkout_and_return(db_client):
    test_client, db = db_client
    test_client.post("/login", data={"email": "ivanov@example.com", "password": "12345"})
    book = db.get(Book, 1)
    before = book.available_copies

    test_client.post("/cart/add", data={"book_id": 1, "quantity": 1, "rental_days": 10})
    response = test_client.post("/cart/checkout")
    assert "оформлен" in response.text
    assert book.available_copies == before - 1

    rental = db.query(Rental).order_by(Rental.id.desc()).first()
    assert rental.planned_return == date.today() + timedelta(days=10)

    test_client.post("/login", data={"email": "manager@library.ru", "password": "12345"})
    test_client.post(f"/manager/orders/{rental.id}/status", data={"status_id": 2})
    assert book.available_copies == before


def test_remove_from_cart(db_client):
    test_client, db = db_client
    test_client.post("/login", data={"email": "ivanov@example.com", "password": "12345"})
    test_client.post("/cart/add", data={"book_id": 1})
    item = db.query(CartItem).order_by(CartItem.id.desc()).first()
    response = test_client.post(f"/cart/remove/{item.id}", follow_redirects=False)
    assert response.status_code == 303
