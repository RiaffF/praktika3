"""raw data to normalized

Revision ID: 17670b43910c
Revises: f51101a357fc
Create Date: 2026-12-23 17:24:26.765339

"""
from datetime import datetime
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.orm import Session

from app.models import (
    ReaderStatus, RentalStatus, PaymentType, PaymentMethod,
    Reader, ReaderPhone, Category, Author, Book, BookAuthor,
    Librarian, Rental, RentalBook, Payment
)

# revision identifiers, used by Alembic.
revision: str = '17670b43910c'
down_revision: Union[str, Sequence[str], None] = 'f51101a357fc'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

RAW_DATA = [
    {
        "RentalID": 101,
        "RentalDate": "01.12.2026",
        "Reader": "Иванов Иван",
        "ReaderPhone": "+7-495-111-2233; +7-903-222-3344",
        "BookTitle": "Война и мир; Анна Каренина",
        "BookAuthor": "Толстой Л.Н.; Толстой Л.Н.",
        "BookISBN": "978-5-17-001; 978-5-17-002",
        "BookCategory": "Художественная; Художественная",
        "Qty": "1; 1",
        "PlannedReturn": "15.12.2026",
        "ActualReturn": "14.12.2026",
        "Status": "Завершена",
        "PaymentMethod": "Карта",
        "PaymentSum": "200",
        "Librarian": "Петрова А.С."
    },
    {
        "RentalID": 102,
        "RentalDate": "02.12.2026",
        "Reader": "Петрова Анна",
        "ReaderPhone": "+7-495-333-4455",
        "BookTitle": "Краткая история времени",
        "BookAuthor": "Хокинг С.",
        "BookISBN": "978-5-17-003",
        "BookCategory": "Научная",
        "Qty": "1",
        "PlannedReturn": "16.12.2026",
        "ActualReturn": "-",
        "Status": "Активна",
        "PaymentMethod": "Наличные",
        "PaymentSum": "150",
        "Librarian": "Сидоров В.И."
    },
    {
        "RentalID": 103, 
        "RentalDate": "03.12.2026",
        "Reader": "Иванов Иван",
        "ReaderPhone": "+7-495-111-2233; +7-903-222-3344",
        "BookTitle": "Мастер и Маргарита",
        "BookAuthor": "Булгаков М.А.",
        "BookISBN": "978-5-17-004",
        "BookCategory": "Художественная",
        "Qty": "2",
        "PlannedReturn": "17.12.2026",
        "ActualReturn": "20.12.2026",
        "Status": "Просрочена",
        "PaymentMethod": "Карта",
        "PaymentSum": "400",
        "Librarian": "Петрова А.С."
    },
    {
        "RentalID": 104,
        "RentalDate": "05.12.2026",
        "Reader": "Сидоров Пётр",
        "ReaderPhone": "+7-495-555-6677",
        "BookTitle": "Python для начинающих; Clean Code",
        "BookAuthor": "Лутц М.; Мартин Р.",
        "BookISBN": "978-5-17-005; 978-5-17-006",
        "BookCategory": "Учебная; Учебная",
        "Qty": "1; 1",
        "PlannedReturn": "19.12.2026",
        "ActualReturn": "-",
        "Status": "Активна",
        "PaymentMethod": "Онлайн",
        "PaymentSum": "300",
        "Librarian": "Сидоров В.И."
    }
]

def upgrade() -> None:
    bind = op.get_bind()
    session = Session(bind=bind)

    def ensure_lookup_record(model, **kwargs):
        instance = session.query(model).filter_by(**kwargs).first()
        if not instance:
            instance = model(**kwargs)
            session.add(instance)
            session.flush()
        return instance

    status_active = ensure_lookup_record(ReaderStatus, name="active")
    rental_active = ensure_lookup_record(RentalStatus, name="active")
    rental_completed = ensure_lookup_record(RentalStatus, name="completed")
    rental_overdue = ensure_lookup_record(RentalStatus, name="overdue")
    pay_type_rental = ensure_lookup_record(PaymentType, name="rental")
    pay_method_card = ensure_lookup_record(PaymentMethod, name="card")
    pay_method_cash = ensure_lookup_record(PaymentMethod, name="cash")
    pay_method_online = ensure_lookup_record(PaymentMethod, name="online")

    for row in RAW_DATA:
        reader_email = f"{row['Reader'].split()[0].lower()}@example.com"
        
        reader = session.query(Reader).filter_by(email=reader_email).first()
        if not reader:
            reader = Reader(
                full_name=row["Reader"],
                email=reader_email,
                status_id=status_active.id,
                reg_date=datetime.strptime(row["RentalDate"], "%d.%m.%Y").date()
            )
            session.add(reader)
            session.flush()

        phones = [p.strip() for p in row["ReaderPhone"].split(";")]
        for ph in phones:
            phone_obj = session.query(ReaderPhone).filter_by(phone=ph).first()
            if not phone_obj:
                session.add(ReaderPhone(reader_id=reader.id, phone=ph))

        librarian = session.query(Librarian).filter_by(full_name=row["Librarian"]).first()
        if not librarian:
            librarian = Librarian(
                full_name=row["Librarian"],
                position="Библиотекарь",  # <-- Обязательно указываем, иначе будет ошибка NOT NULL
                hire_date=datetime.strptime(row["RentalDate"], "%d.%m.%Y").date()
            )
            session.add(librarian)
            session.flush()

        status_map = {
            "Завершена": rental_completed.id,
            "Активна": rental_active.id,
            "Просрочена": rental_overdue.id
        }
        actual_return_date = None
        if row["ActualReturn"] and row["ActualReturn"] != "-":
            actual_return_date = datetime.strptime(row["ActualReturn"], "%d.%m.%Y").date()

        rental = Rental(
            reader_id=reader.id,
            librarian_id=librarian.id,
            status_id=status_map.get(row["Status"], rental_active.id),
            rental_date=datetime.strptime(row["RentalDate"], "%d.%m.%Y").date(),
            planned_return=datetime.strptime(row["PlannedReturn"], "%d.%m.%Y").date(),
            actual_return=actual_return_date
        )
        session.add(rental)
        session.flush()

        titles = [t.strip() for t in row["BookTitle"].split(";")]
        authors_names = [a.strip() for a in row["BookAuthor"].split(";")]
        isbns = [i.strip() for i in row["BookISBN"].split(";")]
        categories = [c.strip() for c in row["BookCategory"].split(";")]
        qtys = [int(q.strip()) for q in row["Qty"].split(";")]

        for title, author_name, isbn, cat_name, qty in zip(titles, authors_names, isbns, categories, qtys):
            category = ensure_lookup_record(Category, name=cat_name)
            author = ensure_lookup_record(Author, full_name=author_name)

            book = session.query(Book).filter_by(isbn=isbn).first()
            if not book:
                book = Book(
                    title=title,
                    isbn=isbn,
                    category_id=category.id,
                    total_copies=5,
                    available_copies=5
                )
                session.add(book)
                session.flush()
                session.add(BookAuthor(book_id=book.id, author_id=author.id))

            session.add(RentalBook(rental_id=rental.id, book_id=book.id, quantity=qty))

        method_map = {
            "Карта": pay_method_card.id,
            "Наличные": pay_method_cash.id,
            "Онлайн": pay_method_online.id
        }
        session.add(Payment(
            rental_id=rental.id,
            type_id=pay_type_rental.id,
            amount=float(row["PaymentSum"]),
            payment_date=datetime.strptime(row["RentalDate"], "%d.%m.%Y").date(),
            method_id=method_map.get(row["PaymentMethod"], pay_method_card.id)
        ))

    session.commit()

def downgrade() -> None:
    op.execute("TRUNCATE TABLE payments, rental_books, rentals, book_authors, books, authors, categories, librarians, reader_phones, readers, payment_methods, payment_types, rental_statuses, reader_statuses RESTART IDENTITY CASCADE;")