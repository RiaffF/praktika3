"""seed_data

Revision ID: e00dafd386da
Revises: 3d7602f9cee4
Create Date: 2026-12-24 18:41:06.680707

"""
from alembic import op
import sqlalchemy as sa

revision = 'seed_data'
down_revision = '3d7602f9cee4'
branch_labels = None
depends_on = None


def upgrade():

    op.execute("""
        INSERT INTO roles (id, name, description) VALUES
        (1, 'user', 'Обычный читатель'),
        (2, 'manager', 'Библиотекарь'),
        (3, 'admin', 'Администратор')
    """)
    
    op.execute("""
        INSERT INTO reader_statuses (id, name) VALUES
        (1, 'active'),
        (2, 'blocked')
    """)
    
    op.execute("""
        INSERT INTO rental_statuses (id, name) VALUES
        (1, 'active'),
        (2, 'completed'),
        (3, 'overdue')
    """)
    
    op.execute("""
        INSERT INTO payment_types (id, name) VALUES
        (1, 'rental'),
        (2, 'fine')
    """)
    
    op.execute("""
        INSERT INTO payment_methods (id, name) VALUES
        (1, 'card'),
        (2, 'cash'),
        (3, 'online')
    """)
    
    op.execute("""
        INSERT INTO categories (id, name, description) VALUES
        (1, 'Художественная', 'Художественная литература'),
        (2, 'Научная', 'Научная литература'),
        (3, 'Учебная', 'Учебные пособия')
    """)
    
    op.execute("""
        INSERT INTO authors (id, full_name, bio, country) VALUES
        (1, 'Толстой Л.Н.', 'Русский писатель', 'Россия'),
        (2, 'Хокинг С.', 'Британский физик', 'Великобритания'),
        (3, 'Булгаков М.А.', 'Русский писатель', 'Россия'),
        (4, 'Лутц М.', 'Американский программист', 'США'),
        (5, 'Мартин Р.', 'Американский программист', 'США')
    """)
    
    op.execute("""
        INSERT INTO librarians (id, full_name, position, phone, hire_date) VALUES
        (1, 'Петрова А.С.', 'Старший библиотекарь', '+7-495-123-4567', '2020-01-15'),
        (2, 'Сидоров В.И.', 'Библиотекарь', '+7-495-765-4321', '2021-03-10')
    """)
    
    op.execute("""
        INSERT INTO readers (id, status_id, role_id, full_name, birth_date, email, password_hash, reg_date) VALUES
        (1, 1, 1, 'Иванов Иван', '1990-05-15', 'ivanov@example.com', '$2b$12$sofXt5GKqjoFVUa0YK79veWCLrH0rYkZDQrHGIBFr6urlBvIzkpwq', '2026-12-01'),
        (2, 1, 1, 'Петрова Анна', '1985-08-22', 'petrova@example.com', '$2b$12$sofXt5GKqjoFVUa0YK79veWCLrH0rYkZDQrHGIBFr6urlBvIzkpwq', '2026-12-01'),
        (3, 1, 1, 'Сидоров Пётр', '1992-11-30', 'sidorov@example.com', '$2b$12$sofXt5GKqjoFVUa0YK79veWCLrH0rYkZDQrHGIBFr6urlBvIzkpwq', '2026-12-01'),
        (4, 1, 2, 'Менеджер Библиотеки', '1980-03-10', 'manager@library.ru', '$2b$12$sofXt5GKqjoFVUa0YK79veWCLrH0rYkZDQrHGIBFr6urlBvIzkpwq', '2026-12-01'),
        (5, 1, 3, 'Администратор Системы', '1975-07-01', 'admin@library.ru', '$2b$12$sofXt5GKqjoFVUa0YK79veWCLrH0rYkZDQrHGIBFr6urlBvIzkpwq', '2026-12-01')
    """)
    
    op.execute("""
        INSERT INTO reader_phones (id, reader_id, phone) VALUES
        (1, 1, '+7-495-111-2233'),
        (2, 1, '+7-903-222-3344'),
        (3, 2, '+7-495-333-4455'),
        (4, 3, '+7-495-555-6677')
    """)
    
    op.execute("""
        INSERT INTO books (id, title, isbn, author_id, category_id, year, publisher, total_copies, available_copies) VALUES
        (1, 'Война и мир', '978-5-17-001', 1, 1, 1869, 'Художественная литература', 5, 5),
        (2, 'Анна Каренина', '978-5-17-002', 1, 1, 1877, 'Художественная литература', 3, 3),
        (3, 'Краткая история времени', '978-5-17-003', 2, 2, 1988, 'Наука', 4, 4),
        (4, 'Мастер и Маргарита', '978-5-17-004', 3, 1, 1967, 'Художественная литература', 6, 6),
        (5, 'Python для начинающих', '978-5-17-005', 4, 3, 2020, 'Техническая литература', 10, 10),
        (6, 'Clean Code', '978-5-17-006', 5, 3, 2008, 'Техническая литература', 7, 7)
    """)
    
    op.execute("""
        INSERT INTO rentals (id, reader_id, librarian_id, status_id, rental_date, planned_return, actual_return) VALUES
        (101, 1, 1, 2, '2026-12-01', '2026-12-15', '2026-12-14'),
        (102, 2, 2, 1, '2026-12-02', '2026-12-16', NULL),
        (103, 1, 1, 3, '2026-12-03', '2026-12-17', '2026-12-20'),
        (104, 3, 2, 1, '2026-12-05', '2026-12-19', NULL)
    """)
    
    op.execute("""
        INSERT INTO rental_books (id, rental_id, book_id, quantity) VALUES
        (1, 101, 1, 1),
        (2, 101, 2, 1),
        (3, 102, 3, 1),
        (4, 103, 4, 2),
        (5, 104, 5, 1),
        (6, 104, 6, 1)
    """)
    
    op.execute("""
        INSERT INTO payments (id, rental_id, type_id, amount, payment_date, method_id) VALUES
        (1, 101, 1, 200.00, '2026-12-01', 1),
        (2, 102, 1, 150.00, '2026-12-02', 2),
        (3, 103, 1, 400.00, '2026-12-03', 1),
        (4, 104, 1, 300.00, '2026-12-05', 3)
    """)


def downgrade():
    op.execute("DELETE FROM payments")
    op.execute("DELETE FROM rental_books")
    op.execute("DELETE FROM rentals")
    op.execute("DELETE FROM books")
    op.execute("DELETE FROM reader_phones")
    op.execute("DELETE FROM readers")
    op.execute("DELETE FROM librarians")
    op.execute("DELETE FROM authors")
    op.execute("DELETE FROM categories")
    op.execute("DELETE FROM payment_methods")
    op.execute("DELETE FROM payment_types")
    op.execute("DELETE FROM rental_statuses")
    op.execute("DELETE FROM reader_statuses")
    op.execute("DELETE FROM roles")