from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base

SQLALCHEMY_DATABASE_URL = "postgresql+psycopg2://postgres:admin@localhost:5432/library_rental"

engine = create_engine(SQLALCHEMY_DATABASE_URL)
Base = declarative_base()
