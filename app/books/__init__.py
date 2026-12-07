from flask import Blueprint

books_bp = Blueprint(
    "books",
    __name__,
    template_folder="templates/books",
    url_prefix="/books"
)

from . import views