from datetime import datetime
from flask_wtf import FlaskForm
from wtforms import StringField, TextAreaField, BooleanField, DateTimeLocalField, SelectField, SubmitField, SelectMultipleField
from wtforms.validators import DataRequired, Length, Optional

CATEGORY_CHOICES = [
    ("publication", "Рецензія / Публікація"),
    ("news", "Новини літератури"),
    ("tech", "Добірки та нотатки"),
    ("other", "Інше")
]


class PostForm(FlaskForm):
    title = StringField(
        "Заголовок рецензії / поста",
        validators=[
            DataRequired(message="Заголовок є обов'язковим."),
            Length(min=2, max=150, message="Мінімум 2 символи.")
        ],
        render_kw={"placeholder": "Наприклад: Враження від прочитання..."}
    )
    book_id = SelectField("Книга (необов'язково)", coerce=int, validators=[Optional()])
    content = TextAreaField(
        "Зміст",
        validators=[DataRequired(message="Текст поста не може бути порожнім.")],
        render_kw={"rows": 6, "id": "post-editor", "placeholder": "Текст рецензії або публікації..."}
    )
    is_active = BooleanField("Активний пост", default=True)
    publish_date = DateTimeLocalField(
        "Дата публікації",
        format="%Y-%m-%dT%H:%M",
        default=datetime.now
    )
    category = SelectField(
        "Категорія",
        choices=CATEGORY_CHOICES,
        validators=[DataRequired(message="Оберіть категорію.")]
    )
    tags = SelectMultipleField(
        "Теги",
        coerce=int,
        render_kw={"size": 4}
    )
    submit = SubmitField("Зберегти")


class CommentForm(FlaskForm):
    body = TextAreaField(
        "Коментар",
        validators=[
            DataRequired(message="Введіть текст коментаря."),
            Length(min=2, max=1000, message="Від 2 до 1000 символів.")
        ],
        render_kw={"rows": 3, "placeholder": "Поділіться думками щодо рецензії..."}
    )
    submit = SubmitField("Додати коментар")