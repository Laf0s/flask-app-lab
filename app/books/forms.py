from flask_wtf import FlaskForm
from flask_wtf.file import FileField, FileAllowed
from wtforms import StringField, TextAreaField, IntegerField, SelectField, SubmitField
from wtforms.validators import DataRequired, Length, NumberRange, Optional, ValidationError
from app import db
from .models import Book


class BookForm(FlaskForm):
    title = StringField(
        "Назва книги",
        validators=[
            DataRequired(message="Вкажіть назву книги."),
            Length(min=2, max=200, message="Від 2 до 200 символів."),
        ],
        render_kw={"placeholder": "Наприклад: Кобзар або Clean Code"},
    )
    author = StringField(
        "Автор",
        validators=[
            DataRequired(message="Вкажіть автора."),
            Length(min=2, max=150, message="Від 2 до 150 символів."),
        ],
        render_kw={"placeholder": "Ім'я та прізвище автора"},
    )
    isbn = StringField(
        "ISBN",
        validators=[Optional(), Length(max=20, message="Максимум 20 символів.")],
        render_kw={"placeholder": "9780132350884"},
    )
    genre_id = SelectField("Жанр", coerce=int, validators=[Optional()])
    pages_total = IntegerField(
        "Кількість сторінок",
        validators=[
            DataRequired(message="Вкажіть кількість сторінок."),
            NumberRange(min=1, max=20000, message="Від 1 до 20000 сторінок."),
        ],
        default=200,
    )
    published_year = IntegerField(
        "Рік видання",
        validators=[
            Optional(),
            NumberRange(min=1450, max=2030, message="Вкажіть коректний рік."),
        ],
        render_kw={"placeholder": "2024"},
    )
    description = TextAreaField(
        "Опис / анотація",
        validators=[Optional()],
        render_kw={"rows": 5, "id": "book-editor", "placeholder": "Короткий опис книги..."},
    )
    cover = FileField(
        "Обкладинка (JPG, PNG, WEBP)",
        validators=[
            FileAllowed(["jpg", "jpeg", "png", "webp"], "Дозволені лише зображення JPG, PNG або WEBP!")
        ],
    )
    submit = SubmitField("Зберегти книгу")

    def __init__(self, original_isbn: str | None = None, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.original_isbn = original_isbn

    def validate_isbn(self, field):
        if not field.data:
            return
        cleaned = field.data.strip()
        if self.original_isbn and cleaned == self.original_isbn:
            return
        exists = db.session.scalar(db.select(Book).where(Book.isbn == cleaned))
        if exists:
            raise ValidationError("Книга з таким ISBN вже є в каталозі.")