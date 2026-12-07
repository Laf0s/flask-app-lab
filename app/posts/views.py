from flask import render_template, redirect, url_for, flash, request, abort
from flask_login import login_required, current_user
from app import db
from app.books.models import Book
from app.books.services import sanitize_html
from . import post_bp
from .models import Post, Tag, Comment
from .forms import PostForm, CommentForm


def _populate_post_choices(form: PostForm) -> None:
    books = db.session.scalars(db.select(Book).order_by(Book.title)).all()
    form.book_id.choices = [(0, "— Загальний пост (без прив'язки до книги) —")] + [
        (b.id, f"{b.title} ({b.author})") for b in books
    ]
    all_tags = db.session.scalars(db.select(Tag).order_by(Tag.id)).all()
    form.tags.choices = [(tag.id, tag.name) for tag in all_tags]


@post_bp.route("", strict_slashes=False)
def list_posts():
    page = request.args.get("page", 1, type=int)
    stmt = (
        db.select(Post)
        .where(Post.is_active.is_(True))
        .order_by(Post.posted.desc())
    )
    pagination = db.paginate(stmt, page=page, per_page=6, error_out=False)
    return render_template("posts.html", posts=pagination.items, pagination=pagination)


@post_bp.route("/create", methods=["GET", "POST"])
@login_required
def create_post():
    form = PostForm()
    _populate_post_choices(form)

    if request.method == "GET":
        preselected_book = request.args.get("book_id", 0, type=int)
        if preselected_book:
            form.book_id.data = preselected_book

    if form.validate_on_submit():
        selected_tags = (
            db.session.scalars(db.select(Tag).where(Tag.id.in_(form.tags.data))).all()
            if form.tags.data
            else []
        )
        new_post = Post(
            title=form.title.data.strip(),
            content=sanitize_html(form.content.data),
            is_active=form.is_active.data,
            posted=form.publish_date.data,
            category=form.category.data,
            user_id=current_user.id,
            book_id=form.book_id.data if form.book_id.data != 0 else None,
            tags=selected_tags
        )
        db.session.add(new_post)
        db.session.commit()
        flash("Публікацію успішно створено!", "success")
        if new_post.book_id:
            return redirect(url_for("books.detail_book", book_id=new_post.book_id))
        return redirect(url_for("posts.list_posts"))
    elif request.method == "POST":
        flash("Помилка валідації. Перевірте заповнені поля.", "danger")

    return render_template("add_post.html", form=form, title="Створити рецензію / пост")


@post_bp.route("/<int:id>", methods=["GET", "POST"])
def detail_post(id: int):
    post = db.get_or_404(Post, id)
    comment_form = CommentForm()

    if comment_form.validate_on_submit():
        if not current_user.is_authenticated:
            flash("Увійдіть, щоб залишати коментарі.", "warning")
            return redirect(url_for("users.login"))
        comment = Comment(
            body=comment_form.body.data.strip(),
            user_id=current_user.id,
            post_id=post.id
        )
        db.session.add(comment)
        db.session.commit()
        flash("Коментар додано!", "success")
        return redirect(url_for("posts.detail_post", id=post.id))

    return render_template("detail_post.html", post=post, comment_form=comment_form)


@post_bp.route("/<int:id>/update", methods=["GET", "POST"])
@login_required
def update_post(id: int):
    post = db.get_or_404(Post, id)
    if not current_user.is_admin and post.user_id != current_user.id:
        abort(403)

    form = PostForm(obj=post)
    _populate_post_choices(form)

    if request.method == "GET":
        form.publish_date.data = post.posted
        form.book_id.data = post.book_id or 0
        form.tags.data = [tag.id for tag in post.tags]

    if form.validate_on_submit():
        post.title = form.title.data.strip()
        post.content = sanitize_html(form.content.data)
        post.is_active = form.is_active.data
        post.category = form.category.data
        post.book_id = form.book_id.data if form.book_id.data != 0 else None
        if form.publish_date.data:
            post.posted = form.publish_date.data
        post.tags = (
            db.session.scalars(db.select(Tag).where(Tag.id.in_(form.tags.data))).all()
            if form.tags.data
            else []
        )
        db.session.commit()
        flash("Публікацію оновлено!", "success")
        return redirect(url_for("posts.detail_post", id=post.id))
    elif request.method == "POST":
        flash("Помилка при оновленні поста.", "danger")

    return render_template("add_post.html", form=form, title="Редагувати публікацію")


@post_bp.route("/<int:id>/delete", methods=["GET", "POST"])
@login_required
def delete_post(id: int):
    post = db.get_or_404(Post, id)
    if not current_user.is_admin and post.user_id != current_user.id:
        abort(403)

    if request.method == "POST":
        db.session.delete(post)
        db.session.commit()
        flash("Публікацію видалено!", "warning")
        return redirect(url_for("posts.list_posts"))

    return render_template("delete_confirm.html", post=post)


@post_bp.route("/comments/<int:comment_id>/delete", methods=["POST"])
@login_required
def delete_comment(comment_id: int):
    comment = db.get_or_404(Comment, comment_id)
    if not current_user.is_admin and comment.user_id != current_user.id:
        abort(403)
    post_id = comment.post_id
    db.session.delete(comment)
    db.session.commit()
    flash("Коментар видалено.", "info")
    return redirect(url_for("posts.detail_post", id=post_id))