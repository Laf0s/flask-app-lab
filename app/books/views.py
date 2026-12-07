from flask import render_template, redirect, url_for, flash, request, abort
from flask_login import login_required, current_user
from sqlalchemy import or_
from app import db
from app.posts.models import Post
from . import books_bp
from .models import Book, Genre, UserBook
from .forms import BookForm
from .services import save_book_cover, sanitize_html

DEFAULT_GENRES = [
    ("Фантастика та фентезі", "sci-fi-fantasy"),
    ("Детективи та трилери", "detective-thriller"),
    ("Програмування та ІТ", "programming-it"),
    ("Наукова література", "science"),
    ("Художня проза", "fiction"),
    ("Психологія та саморозвиток", "psychology"),
]


def ensure_default_genres() -> list[Genre]:
    genres = db.session.scalars(db.select(Genre).order_by(Genre.name)).all()
    if not genres:
        for name, slug in DEFAULT_GENRES:
            db.session.add(Genre(name=name, slug=slug))
        db.session.commit()
        genres = db.session.scalars(db.select(Genre).order_by(Genre.name)).all()
    return genres


def _populate_genre_choices(form: BookForm) -> None:
    genres = ensure_default_genres()
    form.genre_id.choices = [(0, "— Без жанру —")] + [(g.id, g.name) for g in genres]


@books_bp.route("", strict_slashes=False)
def catalog():
    genres = ensure_default_genres()
    page = request.args.get("page", 1, type=int)
    q = request.args.get("q", "", type=str).strip()
    genre_id = request.args.get("genre", 0, type=int)
    sort = request.args.get("sort", "newest", type=str)

    stmt = db.select(Book)

    if q:
        pattern = f"%{q}%"
        stmt = stmt.where(
            or_(
                Book.title.ilike(pattern),
                Book.author.ilike(pattern),
                Book.isbn.ilike(pattern),
            )
        )

    if genre_id:
        stmt = stmt.where(Book.genre_id == genre_id)

    if sort == "title":
        stmt = stmt.order_by(Book.title.asc())
    elif sort == "pages":
        stmt = stmt.order_by(Book.pages_total.desc())
    else:
        stmt = stmt.order_by(Book.created_at.desc())

    pagination = db.paginate(stmt, page=page, per_page=6, error_out=False)

    user_books_map = {}
    if current_user.is_authenticated and pagination.items:
        book_ids = [b.id for b in pagination.items]
        entries = db.session.scalars(
            db.select(UserBook).where(
                UserBook.user_id == current_user.id,
                UserBook.book_id.in_(book_ids),
            )
        ).all()
        user_books_map = {e.book_id: e for e in entries}

    return render_template(
        "catalog.html",
        pagination=pagination,
        books=pagination.items,
        genres=genres,
        user_books_map=user_books_map,
        q=q,
        selected_genre=genre_id,
        sort=sort,
    )


@books_bp.route("/my-library")
@login_required
def my_library():
    status_filter = request.args.get("status", "all", type=str)
    stmt = (
        db.select(UserBook)
        .where(UserBook.user_id == current_user.id)
        .order_by(UserBook.updated_at.desc())
    )
    if status_filter in ("want_to_read", "reading", "finished"):
        stmt = stmt.where(UserBook.status == status_filter)
    elif status_filter == "favorites":
        stmt = stmt.where(UserBook.is_favorite.is_(True))

    entries = db.session.scalars(stmt).all()
    return render_template("my_library.html", entries=entries, status_filter=status_filter)


@books_bp.route("/<int:book_id>")
def detail_book(book_id: int):
    book = db.get_or_404(Book, book_id)
    user_entry = None
    if current_user.is_authenticated:
        user_entry = db.session.scalar(
            db.select(UserBook).where(
                UserBook.user_id == current_user.id,
                UserBook.book_id == book.id,
            )
        )

    reviews = db.session.scalars(
        db.select(Post)
        .where(Post.book_id == book.id, Post.is_active.is_(True))
        .order_by(Post.posted.desc())
    ).all()

    return render_template(
        "detail_book.html",
        book=book,
        user_entry=user_entry,
        reviews=reviews,
    )


@books_bp.route("/add", methods=["GET", "POST"])
@login_required
def add_book():
    form = BookForm()
    _populate_genre_choices(form)

    if form.validate_on_submit():
        cover_path = save_book_cover(form.cover.data)
        isbn_val = form.isbn.data.strip() if form.isbn.data and form.isbn.data.strip() else None

        book = Book(
            title=form.title.data.strip(),
            author=form.author.data.strip(),
            isbn=isbn_val,
            genre_id=form.genre_id.data if form.genre_id.data != 0 else None,
            pages_total=form.pages_total.data,
            published_year=form.published_year.data,
            description=sanitize_html(form.description.data),
            cover_image=cover_path,
            added_by_id=current_user.id,
        )
        db.session.add(book)
        db.session.flush()

        db.session.add(
            UserBook(user_id=current_user.id, book_id=book.id, status="want_to_read")
        )
        db.session.commit()
        flash(f"Книгу «{book.title}» додано до каталогу та вашої бібліотеки!", "success")
        return redirect(url_for("books.detail_book", book_id=book.id))

    return render_template("book_form.html", form=form, title="Додати книгу", book=None)


@books_bp.route("/<int:book_id>/edit", methods=["GET", "POST"])
@login_required
def edit_book(book_id: int):
    book = db.get_or_404(Book, book_id)
    if not current_user.is_admin and book.added_by_id != current_user.id:
        abort(403)

    form = BookForm(original_isbn=book.isbn, obj=book)
    _populate_genre_choices(form)

    if request.method == "GET":
        form.genre_id.data = book.genre_id or 0

    if form.validate_on_submit():
        book.title = form.title.data.strip()
        book.author = form.author.data.strip()
        book.isbn = form.isbn.data.strip() if form.isbn.data and form.isbn.data.strip() else None
        book.genre_id = form.genre_id.data if form.genre_id.data != 0 else None
        book.pages_total = form.pages_total.data
        book.published_year = form.published_year.data
        book.description = sanitize_html(form.description.data)

        new_cover = save_book_cover(form.cover.data)
        if new_cover:
            book.cover_image = new_cover

        db.session.commit()
        flash("Інформацію про книгу оновлено!", "success")
        return redirect(url_for("books.detail_book", book_id=book.id))

    return render_template("book_form.html", form=form, title=f"Редагування: {book.title}", book=book)


@books_bp.route("/<int:book_id>/delete", methods=["POST"])
@login_required
def delete_book(book_id: int):
    book = db.get_or_404(Book, book_id)
    if not current_user.is_admin and book.added_by_id != current_user.id:
        abort(403)

    db.session.delete(book)
    db.session.commit()
    flash("Книгу видалено з каталогу.", "warning")
    return redirect(url_for("books.catalog"))