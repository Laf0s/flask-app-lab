from datetime import datetime, timezone
from typing import TYPE_CHECKING
from sqlalchemy import Integer, String, Text, Float, Boolean, DateTime, ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app import db

if TYPE_CHECKING:
    from app.users.models import User
    from app.posts.models import Post


SHELF_STATUSES = ("want_to_read", "reading", "finished")


class Genre(db.Model):
    __tablename__ = "genres"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    slug: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)

    books: Mapped[list["Book"]] = relationship(
        back_populates="genre",
        lazy="select"
    )

    def __repr__(self) -> str:
        return f"<Genre {self.name!r}>"


class Book(db.Model):
    __tablename__ = "books"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    author: Mapped[str] = mapped_column(String(150), nullable=False)
    isbn: Mapped[str | None] = mapped_column(String(20), unique=True, nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    pages_total: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    published_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    cover_image: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )

    genre_id: Mapped[int | None] = mapped_column(ForeignKey("genres.id"), nullable=True)
    genre: Mapped["Genre | None"] = relationship(back_populates="books")

    added_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    added_by: Mapped["User | None"] = relationship(back_populates="added_books")

    user_entries: Mapped[list["UserBook"]] = relationship(
        back_populates="book",
        cascade="all, delete-orphan"
    )
    reviews: Mapped[list["Post"]] = relationship(
        back_populates="book",
        cascade="all, delete-orphan"
    )

    @property
    def average_rating(self) -> float | None:
        ratings = [entry.rating for entry in self.user_entries if entry.rating is not None]
        if not ratings:
            return None
        return round(sum(ratings) / len(ratings), 2)

    def __repr__(self) -> str:
        return f"<Book(id={self.id}, title={self.title!r}, author={self.author!r})>"


class UserBook(db.Model):
    __tablename__ = "user_books"
    __table_args__ = (
        UniqueConstraint("user_id", "book_id", name="uq_user_book_pair"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    book_id: Mapped[int] = mapped_column(ForeignKey("books.id"), nullable=False)

    status: Mapped[str] = mapped_column(String(20), nullable=False, default="want_to_read")
    current_page: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    rating: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_favorite: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    user: Mapped["User"] = relationship(back_populates="library_entries")
    book: Mapped["Book"] = relationship(back_populates="user_entries")

    @property
    def progress_percent(self) -> int:
        if not self.book or self.book.pages_total <= 0:
            return 0
        pct = int((self.current_page / self.book.pages_total) * 100)
        return min(100, max(0, pct))

    def __repr__(self) -> str:
        return f"<UserBook(user_id={self.user_id}, book_id={self.book_id}, status={self.status!r})>"