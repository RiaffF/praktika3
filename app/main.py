import os
import secrets
from fastapi import FastAPI, Request, Depends, Form, Query
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session, joinedload
from typing import Optional
from starlette.middleware.sessions import SessionMiddleware
from passlib.context import CryptContext
from app.database import engine, SessionLocal
from app import models
from datetime import date, timedelta

models.Base.metadata.create_all(bind=engine)

app = FastAPI(title="Сервис аренды книг")
app.add_middleware(SessionMiddleware, secret_key=os.getenv("SECRET_KEY") or secrets.token_hex(32))

templates = Jinja2Templates(directory="app/templates")
app.mount("/static", StaticFiles(directory="app/static"), name="static")

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_current_user(request: Request, db: Session):
    user_id = request.session.get("user_id")
    if not user_id:
        return None
    return db.query(models.Reader).filter(models.Reader.id == user_id).first()


def get_user_role_name(user: models.Reader) -> str:
    """Получить название роли пользователя из БД"""
    if user and user.role:
        return user.role.name
    return "user"


def require_user(request: Request, db: Session):
    user = get_current_user(request, db)
    if not user:
        return RedirectResponse(url="/", status_code=302)
    return user


def require_role(request: Request, db: Session, role: str):
    user = require_user(request, db)
    if isinstance(user, RedirectResponse):
        return user
    user_role = get_user_role_name(user)
    if user_role != role:
        return RedirectResponse(url="/", status_code=302)
    return user


def mark_overdue(db: Session):
    """Активные аренды с прошедшим сроком возврата получают статус overdue"""
    statuses = {s.name: s.id for s in db.query(models.RentalStatus).all()}
    db.query(models.Rental).filter(
        models.Rental.status_id == statuses["active"],
        models.Rental.actual_return.is_(None),
        models.Rental.planned_return < date.today()
    ).update({"status_id": statuses["overdue"]})
    db.commit()


def change_status(rental: models.Rental, new_status: models.RentalStatus):
    """Смена статуса с учётом возврата книг на полку"""
    if new_status.name == "completed":
        if not rental.actual_return:
            for rb in rental.rental_books:
                rb.book.available_copies += rb.quantity
            rental.actual_return = date.today()
    elif rental.status.name == "completed":
        # заказ вернули в работу: книги снова выданы
        for rb in rental.rental_books:
            if rb.book.available_copies < rb.quantity:
                raise ValueError(f"Недостаточно экземпляров: {rb.book.title}")
            rb.book.available_copies -= rb.quantity
        rental.actual_return = None
    rental.status = new_status


def render_error(request: Request, error: str, back_url: str = "/", status_code: int = 400):
    return templates.TemplateResponse(
        request, "error.html",
        {"request": request, "error": error, "back_url": back_url},
        status_code=status_code
    )


@app.get("/", response_class=HTMLResponse)
async def root(request: Request, db: Session = Depends(get_db)):
    if get_current_user(request, db):
        return RedirectResponse(url="/catalog", status_code=302)
    return templates.TemplateResponse(request, "login.html", {"request": request})


@app.post("/login", response_class=HTMLResponse)
async def login(
    request: Request,
    email: str = Form(...),
    password: str = Form(...),
    db: Session = Depends(get_db)
):
    try:
        user = db.query(models.Reader).filter(models.Reader.email == email).first()
        if not user:
            return templates.TemplateResponse(
                request, "login.html",
                {"request": request, "error": "Пользователь не найден"},
                status_code=200
            )
        if not verify_password(password, user.password_hash):
            return templates.TemplateResponse(
                request, "login.html",
                {"request": request, "error": "Неверный пароль"},
                status_code=200
            )
        request.session["user_id"] = user.id
        request.session["user_role"] = get_user_role_name(user)
        return RedirectResponse(url="/catalog", status_code=302)
    except Exception as e:
        return render_error(request, f"Ошибка авторизации: {str(e)}", "/")


@app.get("/logout")
async def logout(request: Request):
    request.session.clear()
    return RedirectResponse(url="/", status_code=302)


@app.get("/catalog", response_class=HTMLResponse)
async def catalog(
    request: Request,
    search: Optional[str] = Query(None),
    category_id: Optional[str] = Query(None),
    sort_by: str = Query("title"),
    sort_order: str = Query("asc"),
    db: Session = Depends(get_db)
):
    try:
        user = require_user(request, db)
        if isinstance(user, RedirectResponse):
            return user

        query = db.query(models.Book).options(
            joinedload(models.Book.author),
            joinedload(models.Book.category)
        )
        if search:
            query = query.filter(models.Book.title.ilike(f"%{search}%"))
        if category_id and category_id.strip():
            try:
                query = query.filter(models.Book.category_id == int(category_id))
            except ValueError:
                pass

        sort_column = getattr(models.Book, sort_by, models.Book.title)
        query = query.order_by(sort_column.desc() if sort_order.lower() == "desc" else sort_column.asc())

        return templates.TemplateResponse(
            request, "catalog.html",
            {
                "request": request, "user": user, "books": query.all(),
                "categories": db.query(models.Category).all(),
                "search": search, "category_id": category_id,
                "sort_by": sort_by, "sort_order": sort_order
            }
        )
    except Exception as e:
        return render_error(request, f"Ошибка загрузки каталога: {str(e)}", "/")


@app.post("/cart/add", response_class=HTMLResponse)
async def add_to_cart(
    request: Request,
    book_id: int = Form(...),
    quantity: int = Form(1),
    rental_days: int = Form(14),
    db: Session = Depends(get_db)
):
    try:
        user = get_current_user(request, db)
        if not user:
            return HTMLResponse("Ошибка авторизации", status_code=401)

        if quantity < 1:
            return HTMLResponse("<p style='color:red'>Количество должно быть больше 0</p>", status_code=400)

        if not 1 <= rental_days <= 30:
            return HTMLResponse("<p style='color:red'>Срок аренды: от 1 до 30 дней</p>", status_code=400)

        book = db.query(models.Book).filter(models.Book.id == book_id).first()
        if not book:
            return HTMLResponse("Книга не найдена", status_code=404)
        if book.available_copies < quantity:
            return HTMLResponse(f"<p style='color:red'>Недостаточно книг (доступно: {book.available_copies})</p>", status_code=400)

        cart_item = db.query(models.CartItem).filter(
            models.CartItem.reader_id == user.id,
            models.CartItem.book_id == book_id
        ).first()

        if cart_item:
            cart_item.quantity += quantity
            cart_item.rental_days = rental_days 
        else:
            db.add(models.CartItem(reader_id=user.id, book_id=book_id, quantity=quantity,rental_days=rental_days))

        book.available_copies -= quantity
        db.commit()
        return HTMLResponse(f"<p style='color:green'>Добавлено в корзину ({quantity} шт.)</p>")
    except Exception as e:
        db.rollback()
        return HTMLResponse(f"<p style='color:red'>Ошибка: {str(e)}</p>", status_code=500)


@app.post("/cart/remove/{item_id}", response_class=HTMLResponse)
async def remove_from_cart(request: Request, item_id: int, db: Session = Depends(get_db)):
    try:
        user = get_current_user(request, db)
        if not user:
            return HTMLResponse("Ошибка авторизации", status_code=401)

        cart_item = db.query(models.CartItem).filter(
            models.CartItem.id == item_id,
            models.CartItem.reader_id == user.id
        ).first()

        if not cart_item:
            return HTMLResponse("Элемент не найден", status_code=404)

        book = db.query(models.Book).filter(models.Book.id == cart_item.book_id).first()
        if book:
            book.available_copies += cart_item.quantity

        db.delete(cart_item)
        db.commit()
        return RedirectResponse(url="/cart", status_code=303)
    except Exception as e:
        db.rollback()
        return HTMLResponse(f"<p style='color:red'>Ошибка: {str(e)}</p>", status_code=500)


@app.get("/cart", response_class=HTMLResponse)
async def cart(request: Request, db: Session = Depends(get_db)):
    try:
        user = require_user(request, db)
        if isinstance(user, RedirectResponse):
            return user
        cart_items = db.query(models.CartItem).filter(models.CartItem.reader_id == user.id).all()
        return templates.TemplateResponse(
            request, "cart.html",
            {"request": request, "user": user, "cart_items": cart_items}
        )
    except Exception as e:
        return render_error(request, f"Ошибка загрузки корзины: {str(e)}", "/")


@app.post("/cart/checkout", response_class=HTMLResponse)
async def checkout(request: Request, db: Session = Depends(get_db)):
    try:
        user = get_current_user(request, db)
        if not user:
            return HTMLResponse("Ошибка авторизации", status_code=401)

        cart_items = db.query(models.CartItem).filter(
            models.CartItem.reader_id == user.id
        ).all()
        
        if not cart_items:
            return HTMLResponse('<p style="color:red">Корзина пуста</p>')

        librarian = db.query(models.Librarian).first()
        if not librarian:
            return HTMLResponse('<p style="color:red">Нет библиотекаря</p>')

        active_status = db.query(models.RentalStatus).filter(
            models.RentalStatus.name == "active"
        ).first()
        if not active_status:
            return HTMLResponse('<p style="color:red">Нет статуса active</p>')

        total_price = 0
        for item in cart_items:
            book = db.query(models.Book).filter(models.Book.id == item.book_id).first()
            if book:
                # Цена = цена_книги * количество * срок_аренды
                item_price = float(book.rental_price) * item.quantity * item.rental_days
                total_price += item_price

        rental = models.Rental(
            reader_id=user.id,
            librarian_id=librarian.id,
            status_id=active_status.id,
            rental_date=date.today(),
            planned_return=date.today() + timedelta(days=max(i.rental_days for i in cart_items))
        )
        db.add(rental)
        db.flush()

        for item in cart_items:
            db.add(models.RentalBook(
                rental_id=rental.id,
                book_id=item.book_id,
                quantity=item.quantity
            ))
            db.delete(item)

        payment = models.Payment(
            rental_id=rental.id,
            type_id=1,  # rental
            amount=total_price,
            payment_date=date.today(),
            method_id=1  # card
        )
        db.add(payment)

        db.commit()
        
        return HTMLResponse(
            f'<p style="color:green">Заказ #{rental.id} оформлен!</p>'
            f'<p>Плановый возврат: {rental.planned_return}</p>'
            f'<p><b>Итого к оплате: {total_price:.2f} ₽</b></p>'
            f'<a href="/user/orders">Мои заказы</a>'
        )
    except Exception as e:
        db.rollback()
        return HTMLResponse(f"<p style='color:red'>Ошибка оформления: {str(e)}</p>", status_code=500)

@app.get("/user/orders", response_class=HTMLResponse)
async def user_orders(request: Request, db: Session = Depends(get_db)):
    try:
        user = require_user(request, db)
        if isinstance(user, RedirectResponse):
            return user
        mark_overdue(db)
        rentals = db.query(models.Rental).filter(
            models.Rental.reader_id == user.id
        ).order_by(models.Rental.rental_date.desc()).all()
        return templates.TemplateResponse(
            request, "user_orders.html",
            {"request": request, "user": user, "rentals": rentals}
        )
    except Exception as e:
        return render_error(request, f"Ошибка загрузки заказов: {str(e)}", "/")


@app.get("/admin/dashboard", response_class=HTMLResponse)
async def admin_dashboard(request: Request, db: Session = Depends(get_db)):
    try:
        user = require_role(request, db, "admin")
        if isinstance(user, RedirectResponse):
            return user
        mark_overdue(db)
        stats = {
            "books": db.query(models.Book).count(),
            "readers": db.query(models.Reader).count(),
            "rentals": db.query(models.Rental).count(),
            "active": db.query(models.Rental).join(models.RentalStatus).filter(models.RentalStatus.name == "active").count()
        }
        return templates.TemplateResponse(
            request, "admin/dashboard.html",
            {"request": request, "user": user, "stats": stats}
        )
    except Exception as e:
        return render_error(request, f"Ошибка панели: {str(e)}", "/")


@app.get("/admin/orders", response_class=HTMLResponse)
async def admin_orders(request: Request, db: Session = Depends(get_db)):
    try:
        user = require_role(request, db, "admin")
        if isinstance(user, RedirectResponse):
            return user
        mark_overdue(db)
        return templates.TemplateResponse(
            request, "admin/orders.html",
            {
                "request": request, "user": user,
                "rentals": db.query(models.Rental).order_by(models.Rental.rental_date.desc()).all(),
                "statuses": db.query(models.RentalStatus).all()
            }
        )
    except Exception as e:
        return render_error(request, f"Ошибка загрузки заказов: {str(e)}", "/admin/dashboard")


@app.post("/admin/orders/{order_id}/status", response_class=HTMLResponse)
async def admin_update_order_status(request: Request, order_id: int, status_id: int = Form(...), db: Session = Depends(get_db)):
    try:
        user = require_role(request, db, "admin")
        if isinstance(user, RedirectResponse):
            return user
        rental = db.query(models.Rental).filter(models.Rental.id == order_id).first()
        if not rental:
            return render_error(request, f"Заказ #{order_id} не найден", "/admin/orders", 404)
        new_status = db.query(models.RentalStatus).filter(models.RentalStatus.id == status_id).first()
        if not new_status:
            return render_error(request, "Выбранный статус не существует", "/admin/orders", 400)
        change_status(rental, new_status)
        db.commit()
        return RedirectResponse(url="/admin/orders", status_code=302)
    except Exception as e:
        db.rollback()
        return render_error(request, f"Ошибка обновления статуса: {str(e)}", "/admin/orders")


@app.get("/admin/books/add", response_class=HTMLResponse)
async def add_book_page(request: Request, db: Session = Depends(get_db)):
    try:
        user = require_role(request, db, "admin")
        if isinstance(user, RedirectResponse):
            return user
        return templates.TemplateResponse(
            request, "admin/add_book.html",
            {
                "request": request, "user": user,
                "categories": db.query(models.Category).all(),
                "authors": db.query(models.Author).all()
            }
        )
    except Exception as e:
        return render_error(request, f"Ошибка: {str(e)}", "/admin/dashboard")


@app.post("/admin/books/add", response_class=HTMLResponse)
async def add_book(
    request: Request,
    title: str = Form(...),
    isbn: str = Form(...),
    author_name: str = Form(...),
    year: Optional[int] = Form(None),
    publisher: Optional[str] = Form(None),
    category_id: int = Form(...),
    total_copies: int = Form(1),
    rental_price: float = Form(100.0),
    db: Session = Depends(get_db)
):
    try:
        user = require_role(request, db, "admin")
        if isinstance(user, RedirectResponse):
            return user

        if db.query(models.Book).filter(models.Book.isbn == isbn).first():
            return render_error(request, f"Книга с ISBN {isbn} уже существует", "/admin/books/add")
        if not db.query(models.Category).filter(models.Category.id == category_id).first():
            return render_error(request, "Категория не существует", "/admin/books/add")
        if total_copies < 1:
            return render_error(request, "Количество должно быть больше 0", "/admin/books/add")
        if not author_name or not author_name.strip():
            return render_error(request, "Укажите автора", "/admin/books/add")

        author = db.query(models.Author).filter(
            models.Author.full_name == author_name.strip()
        ).first()
        if not author:
            author = models.Author(full_name=author_name.strip())
            db.add(author)
            db.flush()

        book = models.Book(
            title=title, isbn=isbn, year=year, publisher=publisher,
            category_id=category_id, author_id=author.id,
            total_copies=total_copies, available_copies=total_copies,
            rental_price=rental_price
        )
        db.add(book)
        db.commit()
        return templates.TemplateResponse(
            request, "admin/book_added.html",
            {"request": request, "book": book}
        )
    except Exception as e:
        db.rollback()
        return render_error(request, f"Ошибка добавления: {str(e)}", "/admin/books/add")


@app.get("/admin/books/{book_id}/edit", response_class=HTMLResponse)
async def edit_book_page(request: Request, book_id: int, db: Session = Depends(get_db)):
    try:
        user = require_role(request, db, "admin")
        if isinstance(user, RedirectResponse):
            return user
        book = db.query(models.Book).filter(models.Book.id == book_id).first()
        if not book:
            return render_error(request, "Книга не найдена", "/catalog", 404)
        return templates.TemplateResponse(
            request, "admin/edit_book.html",
            {
                "request": request, "user": user, "book": book,
                "categories": db.query(models.Category).all(),
                "authors": db.query(models.Author).all()
            }
        )
    except Exception as e:
        return render_error(request, f"Ошибка: {str(e)}", "/admin/dashboard")


@app.post("/admin/books/{book_id}/update", response_class=HTMLResponse)
async def update_book(
    request: Request, book_id: int,
    title: str = Form(...), isbn: str = Form(...),
    author_name: str = Form(...),
    year: Optional[int] = Form(None),
    publisher: Optional[str] = Form(None),
    category_id: int = Form(...),
    total_copies: int = Form(...),
    rental_price: float = Form(100.0),
    db: Session = Depends(get_db)
):
    try:
        user = require_role(request, db, "admin")
        if isinstance(user, RedirectResponse):
            return user
        book = db.query(models.Book).filter(models.Book.id == book_id).first()
        if not book:
            return render_error(request, "Книга не найдена", "/catalog", 404)
        if total_copies < book.total_copies - book.available_copies:
            return render_error(
                request,
                f"Нельзя установить меньше {book.total_copies - book.available_copies} (уже выдано)",
                f"/admin/books/{book_id}/edit"
            )
        if not author_name or not author_name.strip():
            return render_error(request, "Укажите автора", f"/admin/books/{book_id}/edit")

        # Найти или создать автора
        author = db.query(models.Author).filter(
            models.Author.full_name == author_name.strip()
        ).first()
        if not author:
            author = models.Author(full_name=author_name.strip())
            db.add(author)
            db.flush()

        diff = total_copies - book.total_copies
        book.title = title
        book.isbn = isbn
        book.year = year
        book.publisher = publisher
        book.category_id = category_id
        book.author_id = author.id
        book.total_copies = total_copies
        book.available_copies = book.available_copies + diff
        book.rental_price = rental_price

        db.commit()
        return templates.TemplateResponse(
            request, "admin/book_updated.html",
            {"request": request, "book": book}
        )
    except Exception as e:
        db.rollback()
        return render_error(request, f"Ошибка обновления: {str(e)}", f"/admin/books/{book_id}/edit")


@app.get("/manager/orders", response_class=HTMLResponse)
async def manager_orders(request: Request, db: Session = Depends(get_db)):
    try:
        user = require_role(request, db, "manager")
        if isinstance(user, RedirectResponse):
            return user
        mark_overdue(db)
        return templates.TemplateResponse(
            request, "manager/orders.html",
            {
                "request": request, "user": user,
                "rentals": db.query(models.Rental).order_by(models.Rental.rental_date.desc()).all(),
                "statuses": db.query(models.RentalStatus).all()
            }
        )
    except Exception as e:
        return render_error(request, f"Ошибка загрузки заказов: {str(e)}", "/")


@app.post("/manager/orders/{order_id}/status", response_class=HTMLResponse)
async def manager_update_order_status(request: Request, order_id: int, status_id: int = Form(...), db: Session = Depends(get_db)):
    try:
        user = require_role(request, db, "manager")
        if isinstance(user, RedirectResponse):
            return user
        rental = db.query(models.Rental).filter(models.Rental.id == order_id).first()
        if not rental:
            return render_error(request, f"Заказ #{order_id} не найден", "/manager/orders", 404)
        new_status = db.query(models.RentalStatus).filter(models.RentalStatus.id == status_id).first()
        if not new_status:
            return render_error(request, "Выбранный статус не существует", "/manager/orders", 400)
        change_status(rental, new_status)
        db.commit()
        return RedirectResponse(url="/manager/orders", status_code=302)
    except Exception as e:
        db.rollback()
        return render_error(request, f"Ошибка обновления статуса: {str(e)}", "/manager/orders")