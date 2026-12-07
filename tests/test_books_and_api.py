import unittest
from unittest.mock import patch
from app import create_app, db
from app.users.models import User, UserProfile
from app.books.models import Book, Genre, UserBook
from app.posts.models import Post, Comment


class BookDiaryTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app("test")
        self.app_context = self.app.app_context()
        self.app_context.push()
        db.create_all()
        self.client = self.app.test_client()

        self.genre = Genre(name="Програмування", slug="programming")
        db.session.add(self.genre)

        self.user = User(username="reader1", email="reader1@example.com", password="", is_admin=False)
        self.user.set_password("password123")
        self.user.profile = UserProfile(yearly_goal=10)

        self.admin = User(username="adminuser", email="admin@example.com", password="", is_admin=True)
        self.admin.set_password("adminpass123")
        self.admin.profile = UserProfile(yearly_goal=20)

        db.session.add_all([self.user, self.admin])
        db.session.commit()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.app_context.pop()

    def _login(self, email: str, password: str):
        return self.client.post(
            "/users/login",
            data={"email": email, "password": password},
            follow_redirects=True,
        )

    def test_add_book_and_catalog_search(self):
        self._login("reader1@example.com", "password123")

        res = self.client.post(
            "/books/add",
            data={
                "title": "Clean Code",
                "author": "Robert Martin",
                "isbn": "9780132350884",
                "genre_id": self.genre.id,
                "pages_total": 464,
                "published_year": 2008,
                "description": "<p>Handbook of Agile Software Craftsmanship</p><script>alert(1)</script>",
            },
            follow_redirects=True,
        )
        self.assertEqual(res.status_code, 200)
        html = res.get_data(as_text=True)
        self.assertIn("Clean Code", html)
        self.assertNotIn("<script>", html)

        book = db.session.scalar(db.select(Book).where(Book.isbn == "9780132350884"))
        self.assertIsNotNone(book)

        entry = db.session.scalar(
            db.select(UserBook).where(UserBook.user_id == self.user.id, UserBook.book_id == book.id)
        )
        self.assertIsNotNone(entry)
        self.assertEqual(entry.status, "want_to_read")

        res_search = self.client.get("/books?q=Martin")
        self.assertEqual(res_search.status_code, 200)
        self.assertIn("Clean Code", res_search.get_data(as_text=True))

    def test_rest_api_shelf_and_progress(self):
        book = Book(title="Fluent Python", author="Luciano Ramalho", pages_total=500, genre_id=self.genre.id)
        db.session.add(book)
        db.session.commit()

        unauth = self.client.post(f"/api/books/{book.id}/shelf", json={"status": "reading"})
        self.assertEqual(unauth.status_code, 401)

        self._login("reader1@example.com", "password123")

        r1 = self.client.post(f"/api/books/{book.id}/shelf", json={"status": "reading"})
        self.assertEqual(r1.status_code, 200)
        self.assertEqual(r1.get_json()["status"], "reading")

        r2 = self.client.patch(f"/api/books/{book.id}/progress", json={"current_page": 250, "rating": 5})
        self.assertEqual(r2.status_code, 200)
        data2 = r2.get_json()
        self.assertEqual(data2["progress_percent"], 50)
        self.assertEqual(data2["rating"], 5)

        r3 = self.client.patch(f"/api/books/{book.id}/progress", json={"current_page": 500})
        self.assertEqual(r3.status_code, 200)
        self.assertEqual(r3.get_json()["status"], "finished")

    @patch("app.books.services.requests.get")
    def test_google_books_api_endpoint(self, mock_get):
        mock_get.return_value.status_code = 200
        mock_get.return_value.json.return_value = {
            "items": [
                {
                    "volumeInfo": {
                        "title": "Design Patterns",
                        "authors": ["Erich Gamma"],
                        "publishedDate": "1994-10-31",
                        "pageCount": 395,
                        "industryIdentifiers": [{"type": "ISBN_13", "identifier": "9780201633610"}],
                    }
                }
            ]
        }

        res = self.client.get("/api/google-books?q=Design+Patterns")
        self.assertEqual(res.status_code, 200)
        items = res.get_json()["items"]
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["title"], "Design Patterns")

    def test_admin_and_owner_access_control(self):
        book = Book(title="Admin Book", author="Author", pages_total=120, added_by_id=self.admin.id)
        db.session.add(book)
        db.session.commit()

        self._login("reader1@example.com", "password123")
        res_admin_denied = self.client.get("/admin/")
        self.assertEqual(res_admin_denied.status_code, 403)

        res_edit_denied = self.client.post(f"/books/{book.id}/delete")
        self.assertEqual(res_edit_denied.status_code, 403)

        # Адміністратор має доступ
        self.client.get("/users/logout")
        self._login("admin@example.com", "adminpass123")
        res_admin_ok = self.client.get("/admin/")
        self.assertEqual(res_admin_ok.status_code, 200)

    def test_book_review_and_comment(self):
        book = Book(title="Dune", author="Frank Herbert", pages_total=700)
        db.session.add(book)
        db.session.commit()

        self._login("reader1@example.com", "password123")
        res_post = self.client.post(
            "/posts/create",
            data={
                "title": "Чудова наукова фантастика",
                "book_id": book.id,
                "content": "<p>Атмосферний світ Арракіса.</p>",
                "category": "publication",
                "is_active": True,
            },
            follow_redirects=True,
        )
        self.assertEqual(res_post.status_code, 200)
        post = db.session.scalar(db.select(Post).where(Post.book_id == book.id))
        self.assertIsNotNone(post)

        res_comment = self.client.post(
            f"/posts/{post.id}",
            data={"body": "Повністю погоджуюсь із рецензією!"},
            follow_redirects=True,
        )
        self.assertEqual(res_comment.status_code, 200)
        self.assertEqual(db.session.query(Comment).count(), 1)

        comment = db.session.scalar(db.select(Comment))
        res_del = self.client.post(
            f"/posts/comments/{comment.id}/delete",
            follow_redirects=True,
        )
        self.assertEqual(res_del.status_code, 200)
        self.assertEqual(db.session.query(Comment).count(), 0)

    def test_account_profile_update_and_reading_stats(self):
        book = Book(title="1984", author="George Orwell", pages_total=328, genre_id=self.genre.id)
        db.session.add(book)
        db.session.flush()
        db.session.add(
            UserBook(user_id=self.user.id, book_id=book.id, status="finished", current_page=328, rating=5)
        )
        db.session.commit()

        self._login("reader1@example.com", "password123")
        res_update = self.client.post(
            "/users/account",
            data={
                "bio": "Люблю наукову фантастику",
                "favorite_genre": "Фантастика",
                "yearly_goal": 20,
            },
            follow_redirects=True,
        )
        self.assertEqual(res_update.status_code, 200)
        html = res_update.get_data(as_text=True)
        self.assertIn("shelvesChart", html)
        self.assertIn("328", html)

        db.session.refresh(self.user.profile)
        self.assertEqual(self.user.profile.yearly_goal, 20)
        self.assertEqual(self.user.profile.favorite_genre, "Фантастика")


if __name__ == "__main__":
    unittest.main()