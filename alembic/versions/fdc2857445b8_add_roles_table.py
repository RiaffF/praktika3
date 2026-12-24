"""add roles table

Revision ID: fdc2857445b8
Revises: 02ed5230e2bf
Create Date: 2026-12-24 16:40:44.148238

"""
from alembic import op
import sqlalchemy as sa

revision = 'fdc2857445b8'
down_revision = '02ed5230e2bf'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('roles',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(length=50), nullable=False),
        sa.Column('description', sa.String(length=200), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('name')
    )
    
    op.execute("""
        INSERT INTO roles (name, description) VALUES
        ('user', 'Обычный читатель'),
        ('manager', 'Библиотекарь'),
        ('admin', 'Администратор')
    """)
    
    op.add_column('readers', sa.Column('role_id', sa.Integer(), nullable=True))
    
    op.execute("""
        UPDATE readers SET role_id = 3 WHERE email = 'admin@library.ru';
        UPDATE readers SET role_id = 2 WHERE email = 'manager@library.ru';
        UPDATE readers SET role_id = 1 WHERE role_id IS NULL;
    """)
    
    op.alter_column('readers', 'role_id',
        existing_type=sa.Integer(),
        nullable=False,
        server_default='1'
    )
    
    op.create_foreign_key('readers_role_id_fkey', 'readers', 'roles',
        ['role_id'], ['id'])


def downgrade():
    op.drop_constraint('readers_role_id_fkey', 'readers', type_='foreignkey')
    op.drop_column('readers', 'role_id')
    op.drop_table('roles')
