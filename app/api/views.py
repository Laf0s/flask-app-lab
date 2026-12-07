from datetime import datetime, timezone
from flask import jsonify, request
from flask_login import current_user
from app import db
from app.books.models import Book, UserBook, SHELF_STATUSES
from app.books.services import search_google_books
from . import api_bp


def _auth_required_json():
    if not current_user.is_authenticated:
        return jsonify({"error": "Необхідна автентифікація"}), 401
    return None


@api_bp.route("/google-books", methods=["GET"])
def google_books_lookup():
    q = request.args.get("q", "", type=str).strip()
    if not q:
        return jsonify({"items": []}), 200
    items = search_google_books(q)
    return jsonify({"items": items}), 200


@api_bp.route("/books/<int:book_id>/shelf", methods=["POST"])
def update_shelf(book_id: int):
    auth_err = _auth_required_json()
    if auth_err:
        return auth_err

    book = db.session.get(Book, book_id)
    if not book:
        return jsonify({"error": "Книгу не знайдено"}), 404

    payload = request.get_json(silent=True) or {}
    status = payload.get("status", "")

    entry = db.session.scalar(
        db.select(UserBook).where(
            UserBook.user_id == current_user.id,
            UserBook.book_id == book.id,
        )
    )

    if status == "":
        if entry:
            db.session.delete(entry)
            db.session.commit()
        return jsonify({"message": "Книгу прибрано з полиці", "status": ""}), 200

    if status not in SHELF_STATUSES:
        return jsonify({"error": "Некоректний статус полиці"}), 400

    now = datetime.now(timezone.utc)
    if not entry:
        entry = UserBook(user_id=current_user.id, book_id=book.id, status=status)
        db.session.add(entry)
    else:
        entry.status = status

    if status == "reading" and not entry.started_at:
        entry.started_at = now
    elif status == "finished":
        entry.current_page = book.pages_total
        entry.finished_at = now

    db.session.commit()
    return jsonify({
        "message": "Полицю оновлено",
        "status": entry.status,
        "current_page": entry.current_page,
        "pages_total": book.pages_total,
        "progress_percent": entry.progress_percent,
    }), 200


@api_bp.route("/books/<int:book_id>/progress", methods=["PATCH"])
def update_progress(book_id: int):
    auth_err = _auth_required_json()
    if auth_err:
        return auth_err

    book = db.session.get(Book, book_id)
    if not book:
        return jsonify({"error": "Книгу не знайдено"}), 404

    payload = request.get_json(silent=True) or {}
    entry = db.session.scalar(
        db.select(UserBook).where(
            UserBook.user_id == current_user.id,
            UserBook.book_id == book.id,
        )
    )
    if not entry:
        entry = UserBook(user_id=current_user.id, book_id=book.id, status="reading")
        db.session.add(entry)

    now = datetime.now(timezone.utc)

    if "current_page" in payload:
        try:
            page = int(payload["current_page"])
        except (TypeError, ValueError):
            return jsonify({"error": "Некоректне значення сторінки"}), 400

        if page < 0 or page > book.pages_total:
            return jsonify({"error": f"Сторінка має бути від 0 до {book.pages_total}"}), 400

        entry.current_page = page
        if page >= book.pages_total:
            entry.status = "finished"
            entry.finished_at = now
        elif page > 0 and entry.status in ("want_to_read", "finished"):
            entry.status = "reading"
            if not entry.started_at:
                entry.started_at = now

    if "rating" in payload:
        raw_rating = payload["rating"]
        if raw_rating in (None, ""):
            entry.rating = None
        else:
            try:
                rating = int(raw_rating)
            except (TypeError, ValueError):
                return jsonify({"error": "Некоректна оцінка"}), 400
            if rating < 1 or rating > 5:
                return jsonify({"error": "Оцінка має бути від 1 до 5"}), 400
            entry.rating = rating

    if payload.get("toggle_favorite"):
        entry.is_favorite = not entry.is_favorite

    db.session.commit()
    return jsonify({
        "status": entry.status,
        "current_page": entry.current_page,
        "pages_total": book.pages_total,
        "progress_percent": entry.progress_percent,
        "rating": entry.rating,
        "is_favorite": entry.is_favorite,
    }), 200