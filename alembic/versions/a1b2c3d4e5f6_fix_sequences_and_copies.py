"""fix sequences and available copies

Revision ID: a1b2c3d4e5f6
Revises: 75e059353764
"""
from alembic import op

revision = "a1b2c3d4e5f6"
down_revision = "75e059353764"
branch_labels = None
depends_on = None


def upgrade():
    # тестовые данные вставлены с готовыми id, поэтому сдвигаем счётчики
    for table in ("roles", "reader_statuses", "rental_statuses", "payment_types",
                  "payment_methods", "categories", "authors", "librarians",
                  "readers", "reader_phones", "books", "rentals",
                  "rental_books", "payments"):
        op.execute(
            f"SELECT setval(pg_get_serial_sequence('{table}', 'id'), "
            f"(SELECT COALESCE(MAX(id), 0) + 1 FROM {table}), false)"
        )
    # доступно = всего - выдано и не возвращено - лежит в корзинах
    op.execute("""
        UPDATE books b SET available_copies = GREATEST(0, b.total_copies
            - COALESCE((SELECT SUM(rb.quantity) FROM rental_books rb
                        JOIN rentals r ON r.id = rb.rental_id
                        WHERE rb.book_id = b.id AND r.actual_return IS NULL), 0)
            - COALESCE((SELECT SUM(c.quantity) FROM cart_items c
                        WHERE c.book_id = b.id), 0))
    """)


def downgrade():
    pass
