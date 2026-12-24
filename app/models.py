from datetime import datetime
from sqlalchemy import Column, Integer, String, Numeric, Text, ForeignKey, DateTime, Date
from sqlalchemy.orm import relationship
from app.database import Base

class ReaderStatus(Base):
    __tablename__ = "reader_statuses"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(50), unique=True, nullable=False)

class RentalStatus(Base):
    __tablename__ = "rental_statuses"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(50), unique=True, nullable=False)

class PaymentType(Base):
    __tablename__ = "payment_types"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(50), unique=True, nullable=False)

class PaymentMethod(Base):
    __tablename__ = "payment_methods"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(50), unique=True, nullable=False)


class Reader(Base):
    __tablename__ = "readers"
    id = Column(Integer, primary_key=True, index=True)
    status_id = Column(Integer, ForeignKey("reader_statuses.id"), nullable=False, default=1)
    full_name = Column(String(150), nullable=False)
    birth_date = Column(Date, nullable=True)
    email = Column(String(100), unique=True, nullable=False)
    password_hash = Column(String(255), nullable=True)
    reg_date = Column(Date, default=datetime.utcnow)

    status = relationship("ReaderStatus")
    phones = relationship("ReaderPhone", back_populates="reader")
    rentals = relationship("Rental", back_populates="reader")
    reviews = relationship("Review", back_populates="reader")
    cart_items = relationship("CartItem", back_populates="reader")

class ReaderPhone(Base):
    __tablename__ = "reader_phones"
    id = Column(Integer, primary_key=True, index=True)
    reader_id = Column(Integer, ForeignKey("readers.id"), nullable=False)
    phone = Column(String(20), nullable=False)

    reader = relationship("Reader", back_populates="phones")

class Category(Base):
    __tablename__ = "categories"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), unique=True, nullable=False)
    description = Column(Text, nullable=True)

class Author(Base):
    __tablename__ = "authors"
    id = Column(Integer, primary_key=True, index=True)
    full_name = Column(String(150), nullable=False)
    bio = Column(Text, nullable=True)
    country = Column(String(100), nullable=True)


class Book(Base):
    __tablename__ = "books"
    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(200), nullable=False)
    isbn = Column(String(20), unique=True, nullable=False)
    year = Column(Integer, nullable=True)
    publisher = Column(String(150), nullable=True)
    category_id = Column(Integer, ForeignKey("categories.id"), nullable=False)
    total_copies = Column(Integer, nullable=False, default=1)
    available_copies = Column(Integer, nullable=False, default=1)

    category = relationship("Category")
    authors = relationship("BookAuthor", back_populates="book")
    rental_items = relationship("RentalBook", back_populates="book")
    reviews = relationship("Review", back_populates="book")
    cart_items = relationship("CartItem", back_populates="book")

class BookAuthor(Base):
    __tablename__ = "book_authors"
    id = Column(Integer, primary_key=True, index=True)
    book_id = Column(Integer, ForeignKey("books.id"), nullable=False)
    author_id = Column(Integer, ForeignKey("authors.id"), nullable=False)

    book = relationship("Book", back_populates="authors")
    author = relationship("Author")


class Librarian(Base):
    __tablename__ = "librarians"
    id = Column(Integer, primary_key=True, index=True)
    full_name = Column(String(150), nullable=False)
    position = Column(String(100), nullable=False)
    phone = Column(String(20), nullable=True)
    hire_date = Column(Date, nullable=True)

class Rental(Base):
    __tablename__ = "rentals"
    id = Column(Integer, primary_key=True, index=True)
    reader_id = Column(Integer, ForeignKey("readers.id"), nullable=False)
    librarian_id = Column(Integer, ForeignKey("librarians.id"), nullable=False)
    status_id = Column(Integer, ForeignKey("rental_statuses.id"), nullable=False)
    rental_date = Column(Date, default=datetime.utcnow)
    planned_return = Column(Date, nullable=False)
    actual_return = Column(Date, nullable=True)

    reader = relationship("Reader", back_populates="rentals")
    librarian = relationship("Librarian")
    status = relationship("RentalStatus")
    items = relationship("RentalBook", back_populates="rental")
    payments = relationship("Payment", back_populates="rental")

class RentalBook(Base):
    __tablename__ = "rental_books"
    id = Column(Integer, primary_key=True, index=True)
    rental_id = Column(Integer, ForeignKey("rentals.id"), nullable=False)
    book_id = Column(Integer, ForeignKey("books.id"), nullable=False)
    quantity = Column(Integer, nullable=False, default=1)

    rental = relationship("Rental", back_populates="items")
    book = relationship("Book", back_populates="rental_items")

class Payment(Base):
    __tablename__ = "payments"
    id = Column(Integer, primary_key=True, index=True)
    rental_id = Column(Integer, ForeignKey("rentals.id"), nullable=False)
    type_id = Column(Integer, ForeignKey("payment_types.id"), nullable=False) 
    amount = Column(Numeric(10, 2), nullable=False)
    payment_date = Column(Date, default=datetime.utcnow)
    method_id = Column(Integer, ForeignKey("payment_methods.id"), nullable=False)  

    rental = relationship("Rental", back_populates="payments")
    type = relationship("PaymentType") 
    method = relationship("PaymentMethod")


class Review(Base):
    __tablename__ = "reviews"
    id = Column(Integer, primary_key=True, index=True)
    reader_id = Column(Integer, ForeignKey("readers.id"), nullable=False)
    book_id = Column(Integer, ForeignKey("books.id"), nullable=False)
    rating = Column(Integer, nullable=False)
    comment = Column(Text, nullable=True)
    review_date = Column(Date, default=datetime.utcnow)

    reader = relationship("Reader", back_populates="reviews")
    book = relationship("Book", back_populates="reviews")

class CartItem(Base):
    __tablename__ = "cart_items"
    id = Column(Integer, primary_key=True, index=True)
    reader_id = Column(Integer, ForeignKey("readers.id"), nullable=False)
    book_id = Column(Integer, ForeignKey("books.id"), nullable=False)
    quantity = Column(Integer, nullable=False, default=1)

    reader = relationship("Reader", back_populates="cart_items")
    book = relationship("Book", back_populates="cart_items")