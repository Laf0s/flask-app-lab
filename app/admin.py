from flask import redirect, url_for, request
from flask_admin import Admin, AdminIndexView
from flask_admin.contrib.sqla import ModelView
from flask_login import current_user


class SecureAdminIndexView(AdminIndexView):
    def is_accessible(self):
        return current_user.is_authenticated and current_user.is_admin

    def inaccessible_callback(self, name, **kwargs):
        if not current_user.is_authenticated:
            return redirect(url_for("users.login", next=request.url))
        from flask import abort
        abort(403)


class SecureModelView(ModelView):
    can_export = True
    page_size = 20

    def is_accessible(self):
        return current_user.is_authenticated and current_user.is_admin

    def inaccessible_callback(self, name, **kwargs):
        if not current_user.is_authenticated:
            return redirect(url_for("users.login", next=request.url))
        from flask import abort
        abort(403)


class UserAdminView(SecureModelView):
    column_list = ("id", "username", "email", "is_admin")
    column_searchable_list = ("username", "email")
    column_filters = ("is_admin",)
    form_excluded_columns = ("password", "posts", "comments", "added_books", "library_entries", "profile")


class BookAdminView(SecureModelView):
    column_list = ("id", "title", "author", "genre", "pages_total", "published_year", "isbn")
    column_searchable_list = ("title", "author", "isbn")
    column_filters = ("genre_id", "published_year")


class PostAdminView(SecureModelView):
    column_list = ("id", "title", "user", "book", "category", "is_active", "posted")
    column_searchable_list = ("title", "content")
    column_filters = ("category", "is_active")


def init_admin(app, db):
    from app.users.models import User, UserProfile
    from app.books.models import Book, Genre, UserBook
    from app.posts.models import Post, Tag, Comment

    admin = Admin(
        app,
        name="Book Diary Admin",
        index_view=SecureAdminIndexView(url="/admin", name="Панель"),
    )
    admin.add_view(UserAdminView(User, db.session, name="Користувачі"))
    admin.add_view(SecureModelView(UserProfile, db.session, name="Профілі (1:1)"))
    admin.add_view(BookAdminView(Book, db.session, name="Книги"))
    admin.add_view(SecureModelView(Genre, db.session, name="Жанри"))
    admin.add_view(SecureModelView(UserBook, db.session, name="Полиці читання (N:M)"))
    admin.add_view(PostAdminView(Post, db.session, name="Рецензії / Пости"))
    admin.add_view(SecureModelView(Tag, db.session, name="Теги"))
    admin.add_view(SecureModelView(Comment, db.session, name="Коментарі"))
    return admin