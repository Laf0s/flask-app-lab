import os
import textwrap
from datetime import datetime, timedelta, timezone
from PIL import Image, ImageDraw, ImageFont

from app import create_app, db
from app.users.models import User, UserProfile
from app.books.models import Genre, Book, UserBook
from app.posts.models import Post, Tag, Comment, post_tags


FONT_CANDIDATES_BOLD = [
    "/usr/share/fonts/liberation-sans-fonts/LiberationSans-Bold.ttf",
    "/usr/share/fonts/liberation-serif-fonts/LiberationSerif-Bold.ttf",
    "/usr/share/fonts/google-noto-vf/NotoSans[wght].ttf",
    "/usr/share/fonts/dejavu-sans-fonts/DejaVuSans-Bold.ttf",
]

FONT_CANDIDATES_REGULAR = [
    "/usr/share/fonts/liberation-sans-fonts/LiberationSans-Regular.ttf",
    "/usr/share/fonts/google-noto-vf/NotoSans[wght].ttf",
    "/usr/share/fonts/dejavu-sans-fonts/DejaVuSans.ttf",
]

GENRE_PALETTES = {
    "programming-it": ((19, 41, 75), (37, 99, 235), (219, 234, 254)),
    "sci-fi-fantasy": ((49, 27, 88), (124, 58, 237), (237, 233, 254)),
    "detective-thriller": ((63, 22, 32), (190, 18, 60), (255, 228, 230)),
    "classics": ((27, 67, 50), (45, 106, 79), (216, 243, 220)),
    "science": ((12, 74, 110), (2, 132, 199), (224, 242, 254)),
    "psychology": ((120, 53, 15), (217, 119, 6), (254, 243, 199)),
}


def _load_font(candidates: list[str], size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for path in candidates:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def generate_book_cover(
    upload_folder: str,
    filename: str,
    title: str,
    author: str,
    genre_name: str,
    genre_slug: str,
    year: int | None,
) -> str:
    os.makedirs(upload_folder, exist_ok=True)
    bg_dark, accent, light_tint = GENRE_PALETTES.get(
        genre_slug, ((30, 41, 59), (59, 130, 246), (226, 232, 240))
    )

    width, height = 480, 720
    img = Image.new("RGB", (width, height), bg_dark)
    draw = ImageDraw.Draw(img)

    # Subtle vertical gradient effect
    for y in range(height):
        ratio = y / height
        r = int(bg_dark[0] * (1 - ratio * 0.35) + accent[0] * (ratio * 0.35))
        g = int(bg_dark[1] * (1 - ratio * 0.35) + accent[1] * (ratio * 0.35))
        b = int(bg_dark[2] * (1 - ratio * 0.35) + accent[2] * (ratio * 0.35))
        draw.line([(0, y), (width, y)], fill=(r, g, b))

    # Book spine accent bar and decorative frame
    draw.rectangle([0, 0, 24, height], fill=accent)
    draw.rectangle([42, 42, width - 32, height - 42], outline=light_tint, width=2)
    draw.rectangle([58, 120, 140, 126], fill=light_tint)

    font_badge = _load_font(FONT_CANDIDATES_REGULAR, 18)
    font_title = _load_font(FONT_CANDIDATES_BOLD, 34)
    font_author = _load_font(FONT_CANDIDATES_REGULAR, 24)
    font_footer = _load_font(FONT_CANDIDATES_REGULAR, 18)

    # Genre label
    draw.text((58, 76), genre_name.upper(), fill=light_tint, font=font_badge)

    # Wrapped title
    wrapped_title = textwrap.wrap(title, width=18)[:5]
    y_cursor = 165
    for line in wrapped_title:
        draw.text((58, y_cursor), line, fill=(255, 255, 255), font=font_title)
        y_cursor += 46

    # Author
    wrapped_author = textwrap.wrap(author, width=24)[:2]
    y_author = max(y_cursor + 34, 470)
    for line in wrapped_author:
        draw.text((58, y_author), line, fill=light_tint, font=font_author)
        y_author += 32

    # Footer with brand and year
    draw.line([(58, height - 110), (width - 54, height - 110)], fill=light_tint, width=1)
    footer_text = f"BOOK DIARY  •  {year}" if year else "BOOK DIARY"
    draw.text((58, height - 90), footer_text, fill=light_tint, font=font_footer)

    out_path = os.path.join(upload_folder, filename)
    img.save(out_path, format="JPEG", quality=88, optimize=True)
    return f"uploads/{filename}"


def seed_database():
    app = create_app("dev")
    app.config["SQLALCHEMY_ECHO"] = False
    with app.app_context():
        db.engine.echo = False
        # Clean old generated book covers (keep any product uploads untouched)
        upload_folder = app.config["UPLOAD_FOLDER"]
        os.makedirs(upload_folder, exist_ok=True)
        for fname in os.listdir(upload_folder):
            if fname.startswith("seed_cover_") and fname.endswith(".jpg"):
                os.remove(os.path.join(upload_folder, fname))

        # Clear Book Diary tables in dependency order
        db.session.execute(db.delete(Comment))
        db.session.execute(post_tags.delete())
        db.session.execute(db.delete(Post))
        db.session.execute(db.delete(UserBook))
        db.session.execute(db.delete(Book))
        db.session.execute(db.delete(Genre))
        db.session.execute(db.delete(Tag))
        db.session.execute(db.delete(UserProfile))
        db.session.execute(db.delete(User))
        db.session.commit()

        # 1. Users + 1:1 UserProfiles
        users_spec = [
            {
                "username": "andrii_admin",
                "email": "admin@bookdiary.ua",
                "password": "Admin123!",
                "is_admin": True,
                "bio": "Студент групи ІПЗ-33. Захоплююся бекенд-архітектурою, Python, науковою фантастикою та якісною технічною літературою.",
                "favorite_genre": "Програмування та ІТ",
                "yearly_goal": 20,
            },
            {
                "username": "olena_reader",
                "email": "olena@bookdiary.ua",
                "password": "Reader123!",
                "is_admin": False,
                "bio": "Люблю класичні детективи, українську прозу ХХ століття та психологічні трилери за чашкою кави.",
                "favorite_genre": "Детективи та трилери",
                "yearly_goal": 15,
            },
            {
                "username": "maksym_dev",
                "email": "maksym@bookdiary.ua",
                "password": "Reader123!",
                "is_admin": False,
                "bio": "Python-розробник. Читаю книги про розподілені системи, чистий код та іноді науково-популярну літературу.",
                "favorite_genre": "Програмування та ІТ",
                "yearly_goal": 12,
            },
            {
                "username": "sofiia_books",
                "email": "sofiia@bookdiary.ua",
                "password": "Reader123!",
                "is_admin": False,
                "bio": "Веду читацький щоденник вже 3 роки. Обожнюю антиутопії, наукову фантастику та нон-фікшн про звички.",
                "favorite_genre": "Фантастика та фентезі",
                "yearly_goal": 18,
            },
        ]

        users = {}
        for spec in users_spec:
            u = User(
                username=spec["username"],
                email=spec["email"],
                password="",
                is_admin=spec["is_admin"],
            )
            u.set_password(spec["password"])
            u.profile = UserProfile(
                bio=spec["bio"],
                favorite_genre=spec["favorite_genre"],
                yearly_goal=spec["yearly_goal"],
            )
            db.session.add(u)
            users[spec["username"]] = u
        db.session.flush()

        # 2. Genres (6)
        genres_spec = [
            ("Програмування та ІТ", "programming-it"),
            ("Фантастика та фентезі", "sci-fi-fantasy"),
            ("Детективи та трилери", "detective-thriller"),
            ("Класична література", "classics"),
            ("Наукова література", "science"),
            ("Психологія та саморозвиток", "psychology"),
        ]
        genres = {}
        for name, slug in genres_spec:
            g = Genre(name=name, slug=slug)
            db.session.add(g)
            genres[slug] = g
        db.session.flush()

        # 3. Books (12) with Pillow-generated covers
        now = datetime.now(timezone.utc)
        books_spec = [
            {
                "key": "clean_code",
                "title": "Clean Code",
                "author": "Robert C. Martin",
                "isbn": "9780132350884",
                "genre": "programming-it",
                "pages_total": 464,
                "published_year": 2008,
                "added_by": "andrii_admin",
                "description": (
                    "<p>Класичний посібник із написання зрозумілого, підтримуваного та охайного коду. "
                    "Роберт Мартін детально розбирає іменування, функції, обробку помилок, модульні тести "
                    "та рефакторинг на практичних прикладах.</p>"
                ),
            },
            {
                "key": "fluent_python",
                "title": "Fluent Python",
                "author": "Luciano Ramalho",
                "isbn": "9781492056355",
                "genre": "programming-it",
                "pages_total": 792,
                "published_year": 2022,
                "added_by": "maksym_dev",
                "description": (
                    "<p>Глибоке занурення в ідіоматичний Python: модель даних, декоратори, генератори, "
                    "асинхронне програмування та метапрограмування для досвідчених розробників.</p>"
                ),
            },
            {
                "key": "ddia",
                "title": "Designing Data-Intensive Applications",
                "author": "Martin Kleppmann",
                "isbn": "9781449373320",
                "genre": "programming-it",
                "pages_total": 616,
                "published_year": 2017,
                "added_by": "andrii_admin",
                "description": (
                    "<p>Фундаментальна книга про архітектуру сучасних систем обробки даних: "
                    "реплікацію, партиціонування, транзакції, узгодженість та потокову обробку.</p>"
                ),
            },
            {
                "key": "dune",
                "title": "Дюна (Dune)",
                "author": "Френк Герберт",
                "isbn": "9786171231948",
                "genre": "sci-fi-fantasy",
                "pages_total": 656,
                "published_year": 1965,
                "added_by": "andrii_admin",
                "description": (
                    "<p>Епічна науково-фантастична сага про пустельну планету Арракіс — єдине джерело "
                    "найціннішої речовини у Всесвіті. Історія політики, екології, зради та дорослішання Пола Атріда.</p>"
                ),
            },
            {
                "key": "1984",
                "title": "1984",
                "author": "Джордж Орвелл",
                "isbn": "9780451524935",
                "genre": "sci-fi-fantasy",
                "pages_total": 328,
                "published_year": 1949,
                "added_by": "sofiia_books",
                "description": (
                    "<p>Культовий роман-антиутопія про тоталітарне суспільство, контроль над інформацією, "
                    "новомову та спробу Вінстона Сміта зберегти власну свободу думки.</p>"
                ),
            },
            {
                "key": "orient_express",
                "title": "Убивство у «Східному експресі»",
                "author": "Аґата Крісті",
                "isbn": "9786171260924",
                "genre": "detective-thriller",
                "pages_total": 288,
                "published_year": 1934,
                "added_by": "olena_reader",
                "description": (
                    "<p>Легендарний детектив Еркюль Пуаро розслідує загадкове вбивство в заблокованому "
                    "сніговими заметами розкішному потязі, де кожен пасажир має власну таємницю.</p>"
                ),
            },
            {
                "key": "silence_lambs",
                "title": "Мовчання ягнят",
                "author": "Томас Гарріс",
                "isbn": "9780312924584",
                "genre": "detective-thriller",
                "pages_total": 368,
                "published_year": 1988,
                "added_by": "olena_reader",
                "description": (
                    "<p>Напружений психологічний трилер про молоду стажерку ФБР Кларис Старлінґ, "
                    "яка звертається по допомогу до геніального й небезпечного доктора Ганнібала Лектера.</p>"
                ),
            },
            {
                "key": "tini",
                "title": "Тіні забутих предків",
                "author": "Михайло Коцюбинський",
                "isbn": "9789660382145",
                "genre": "classics",
                "pages_total": 240,
                "published_year": 1911,
                "added_by": "olena_reader",
                "description": (
                    "<p>Поетична повість про кохання Івана та Марічки на тлі містичної краси Карпат, "
                    "давніх гуцульських традицій та нерозривного зв'язку людини з природою.</p>"
                ),
            },
            {
                "key": "misto",
                "title": "Місто",
                "author": "Валер'ян Підмогильний",
                "isbn": "9786175851432",
                "genre": "classics",
                "pages_total": 312,
                "published_year": 1928,
                "added_by": "andrii_admin",
                "description": (
                    "<p>Перший український урбаністичний роман про Степана Радченка, який приїжджає до Києва "
                    "підкорювати велике місто й переживає глибоку внутрішню трансформацію.</p>"
                ),
            },
            {
                "key": "sapiens",
                "title": "Sapiens: Людина розумна",
                "author": "Ювал Ной Харарі",
                "isbn": "9786171215313",
                "genre": "science",
                "pages_total": 544,
                "published_year": 2011,
                "added_by": "maksym_dev",
                "description": (
                    "<p>Захопливий погляд на історію людства від когнітивної революції до сучасності: "
                    "як спільні міфи, гроші, наука та технології сформували наш світ.</p>"
                ),
            },
            {
                "key": "brief_history",
                "title": "Коротка історія часу",
                "author": "Стівен Гокінг",
                "isbn": "9786171204614",
                "genre": "science",
                "pages_total": 256,
                "published_year": 1988,
                "added_by": "sofiia_books",
                "description": (
                    "<p>Доступна й натхненна розповідь про походження Всесвіту, чорні діри, "
                    "природу простору-часу та пошук єдиної теорії фізики.</p>"
                ),
            },
            {
                "key": "atomic_habits",
                "title": "Атомні звички (Atomic Habits)",
                "author": "Джеймс Клір",
                "isbn": "9780735211292",
                "genre": "psychology",
                "pages_total": 320,
                "published_year": 2018,
                "added_by": "sofiia_books",
                "description": (
                    "<p>Практична система формування корисних звичок та відмови від шкідливих через "
                    "маленькі щоденні покращення на 1%, що дають вражаючий результат у довгостроковій перспективі.</p>"
                ),
            },
        ]

        books = {}
        for idx, spec in enumerate(books_spec):
            genre_obj = genres[spec["genre"]]
            cover_rel = generate_book_cover(
                upload_folder=upload_folder,
                filename=f"seed_cover_{spec['key']}.jpg",
                title=spec["title"],
                author=spec["author"],
                genre_name=genre_obj.name,
                genre_slug=genre_obj.slug,
                year=spec["published_year"],
            )
            book = Book(
                title=spec["title"],
                author=spec["author"],
                isbn=spec["isbn"],
                genre_id=genre_obj.id,
                pages_total=spec["pages_total"],
                published_year=spec["published_year"],
                description=spec["description"],
                cover_image=cover_rel,
                added_by_id=users[spec["added_by"]].id,
                created_at=now - timedelta(days=30 - idx * 2),
            )
            db.session.add(book)
            books[spec["key"]] = book
        db.session.flush()

        # 4. UserBook (N:M shelves with rich statuses, progress, ratings, favorites)
        shelves_spec = [
            # andrii_admin (8 books: 4 finished, 2 reading, 2 want_to_read)
            ("andrii_admin", "clean_code", "finished", 464, 5, True),
            ("andrii_admin", "dune", "finished", 656, 5, True),
            ("andrii_admin", "1984", "finished", 328, 5, True),
            ("andrii_admin", "misto", "finished", 312, 4, False),
            ("andrii_admin", "ddia", "reading", 340, None, True),
            ("andrii_admin", "fluent_python", "reading", 285, None, False),
            ("andrii_admin", "sapiens", "want_to_read", 0, None, False),
            ("andrii_admin", "atomic_habits", "want_to_read", 0, None, False),

            # olena_reader (6 books: 3 finished, 2 reading, 1 want_to_read)
            ("olena_reader", "orient_express", "finished", 288, 5, True),
            ("olena_reader", "tini", "finished", 240, 5, True),
            ("olena_reader", "1984", "finished", 328, 4, False),
            ("olena_reader", "silence_lambs", "reading", 210, None, True),
            ("olena_reader", "misto", "reading", 145, None, False),
            ("olena_reader", "dune", "want_to_read", 0, None, False),

            # maksym_dev (5 books: 3 finished, 1 reading, 1 want_to_read)
            ("maksym_dev", "fluent_python", "finished", 792, 5, True),
            ("maksym_dev", "clean_code", "finished", 464, 4, False),
            ("maksym_dev", "sapiens", "finished", 544, 5, True),
            ("maksym_dev", "ddia", "reading", 412, None, True),
            ("maksym_dev", "brief_history", "want_to_read", 0, None, False),

            # sofiia_books (6 books: 3 finished, 2 reading, 1 want_to_read)
            ("sofiia_books", "atomic_habits", "finished", 320, 5, True),
            ("sofiia_books", "1984", "finished", 328, 5, True),
            ("sofiia_books", "brief_history", "finished", 256, 4, False),
            ("sofiia_books", "dune", "reading", 420, None, True),
            ("sofiia_books", "orient_express", "reading", 110, None, False),
            ("sofiia_books", "tini", "want_to_read", 0, None, False),
        ]

        for idx, (uname, bkey, status, page, rating, is_fav) in enumerate(shelves_spec):
            entry = UserBook(
                user_id=users[uname].id,
                book_id=books[bkey].id,
                status=status,
                current_page=page,
                rating=rating,
                is_favorite=is_fav,
                started_at=now - timedelta(days=20 + idx) if status in ("reading", "finished") else None,
                finished_at=now - timedelta(days=idx + 1) if status == "finished" else None,
                updated_at=now - timedelta(hours=idx * 5),
            )
            db.session.add(entry)

        # 5. Tags (6)
        tag_names = ["рецензія", "must-read", "програмування", "класика", "детектив", "фантастика"]
        tags = {}
        for tname in tag_names:
            t = Tag(name=tname)
            db.session.add(t)
            tags[tname] = t
        db.session.flush()

        # 6. Reviews (7 Posts linked to Books) + Comments (2-3 per review)
        reviews_spec = [
            {
                "title": "Чому «Clean Code» залишається актуальним для кожного розробника",
                "user": "andrii_admin",
                "book": "clean_code",
                "category": "publication",
                "tags": ["рецензія", "програмування", "must-read"],
                "days_ago": 10,
                "content": (
                    "<p>Навіть попри те, що приклади у книзі написані на Java, принципи "
                    "<strong>чистого коду</strong> чудово переносяться на Python, Flask та будь-який інший стек.</p>"
                    "<blockquote>«Чистий код читається так само легко, як добре написана проза.»</blockquote>"
                    "<ul><li>Короткі функції з єдиною відповідальністю</li>"
                    "<li>Зрозумілі імена змінних без зайвих коментарів</li>"
                    "<li>Системний підхід до модульного тестування</li></ul>"
                    "<p>Однозначно рекомендую всім студентам ІПЗ перед початком командних проєктів.</p>"
                ),
                "comments": [
                    ("maksym_dev", "Повністю згоден! Після прочитання почав зовсім інакше структурувати сервіси та тести."),
                    ("olena_reader", "Цікаво описано, навіть для тих, хто тільки починає знайомство з програмуванням."),
                ],
            },
            {
                "title": "Арракіс, інтриги та масштабність: враження від «Дюни»",
                "user": "andrii_admin",
                "book": "dune",
                "category": "publication",
                "tags": ["рецензія", "фантастика", "must-read"],
                "days_ago": 8,
                "content": (
                    "<p><strong>«Дюна» Френка Герберта</strong> — це не просто космічна опера, а глибокий "
                    "роман про владу, ресурси та відповідальність лідера. Світ Арракіса продуманий до найменших деталей.</p>"
                    "<p>Перші сто сторінок вимагають уважності через велику кількість термінів, "
                    "проте далі відірватися майже неможливо.</p>"
                ),
                "comments": [
                    ("sofiia_books", "Зараз саме на 420-й сторінці — атмосфера пустелі передана неймовірно!"),
                    ("maksym_dev", "Одна з найкращих науково-фантастичних книг, що я читав."),
                    ("olena_reader", "Додала собі у список «Хочу прочитати» після цієї рецензії."),
                ],
            },
            {
                "title": "Класика детективу: «Убивство у Східному експресі»",
                "user": "olena_reader",
                "book": "orient_express",
                "category": "publication",
                "tags": ["рецензія", "детектив", "класика"],
                "days_ago": 7,
                "content": (
                    "<p>Аґата Крісті майстерно тримає інтригу в замкненому просторі потяга. "
                    "Кожен допит Еркюля Пуаро відкриває новий штрих до картини, а фінальна розв'язка "
                    "змушує переосмислити поняття справедливості.</p>"
                    "<p>Ідеальна книга для затишного зимового вечора — читається на одному диханні.</p>"
                ),
                "comments": [
                    ("sofiia_books", "Почала читати вчора ввечері, вже маю дві власні версії хто вбивця!"),
                    ("andrii_admin", "Фінал там справді легендарний, класика жанру."),
                ],
            },
            {
                "title": "Fluent Python: як писати код у стилі Pythonic",
                "user": "maksym_dev",
                "book": "fluent_python",
                "category": "tech",
                "tags": ["програмування", "must-read"],
                "days_ago": 6,
                "content": (
                    "<p>Це не підручник для початківців, а справжня енциклопедія для тих, хто хоче "
                    "розуміти, як Python працює «під капотом». Найцінніші розділи для мене — "
                    "<strong>протоколи, дескриптори, декоратори та asyncio</strong>.</p>"
                    "<p>Книга велика за обсягом (майже 800 сторінок), але її зручно читати поступово, "
                    "відразу закріплюючи приклади в коді.</p>"
                ),
                "comments": [
                    ("andrii_admin", "Саме зараз читаю розділ про модель даних — дуже допомагає в розумінні SQLAlchemy."),
                    ("sofiia_books", "Обсяг вражає, але по відгуках бачу, що книга варта кожної сторінки."),
                ],
            },
            {
                "title": "«1984» Джорджа Орвелла — книга, яка не втрачає актуальності",
                "user": "sofiia_books",
                "book": "1984",
                "category": "publication",
                "tags": ["рецензія", "фантастика", "класика"],
                "days_ago": 5,
                "content": (
                    "<p>Перечитуючи <strong>«1984»</strong> у 2026 році, особливо гостро відчуваєш, "
                    "наскільки точно Орвелл показав механізми пропаганди, підміни понять та контролю над пам'яттю.</p>"
                    "<blockquote>«Хто керує минулим — той керує майбутнім.»</blockquote>"
                    "<p>Сильний, тривожний і водночас необхідний твір для осмислення цінності свободи.</p>"
                ),
                "comments": [
                    ("olena_reader", "Після фіналу ще кілька днів ходила під враженням."),
                    ("andrii_admin", "Абсолютний must-read, поставив 5 із 5 без вагань."),
                ],
            },
            {
                "title": "«Атомні звички»: система маленьких кроків, яка реально працює",
                "user": "sofiia_books",
                "book": "atomic_habits",
                "category": "tech",
                "tags": ["рецензія", "must-read"],
                "days_ago": 3,
                "content": (
                    "<p>Джеймс Клір не дає абстрактних мотиваційних гасел, а пропонує чітку модель "
                    "з чотирьох законів зміни поведінки: <em>зробити очевидним, привабливим, легким і приємним</em>.</p>"
                    "<p>Завдяки правилу «2 хвилин» я виробила звичку читати щонайменше 20 сторінок щодня "
                    "і фіксувати прогрес у Book Diary.</p>"
                ),
                "comments": [
                    ("andrii_admin", "Чудова ідея поєднувати правило 20 сторінок із трекером прогресу тут на сайті!"),
                    ("maksym_dev", "Також застосовую принцип середовища — тримаю книгу на робочому столі."),
                ],
            },
            {
                "title": "Урбаністичний Київ у романі Валер'яна Підмогильного «Місто»",
                "user": "andrii_admin",
                "book": "misto",
                "category": "publication",
                "tags": ["рецензія", "класика"],
                "days_ago": 1,
                "content": (
                    "<p><strong>«Місто»</strong> приємно дивує своєю сучасністю та психологічною глибиною. "
                    "Степан Радченко — не ідеалізований герой, а жива, суперечлива людина з амбіціями та слабкостями.</p>"
                    "<p>Описи Києва 1920-х років створюють дуже яскраву атмосферу, а мова роману читається легко й виразно.</p>"
                ),
                "comments": [
                    ("olena_reader", "Читаю зараз — дуже подобається, як змінюється сприйняття міста героєм."),
                    ("sofiia_books", "Український модернізм 20-х років справді вартий більшої уваги!"),
                ],
            },
        ]

        for rspec in reviews_spec:
            post = Post(
                title=rspec["title"],
                content=rspec["content"],
                category=rspec["category"],
                is_active=True,
                posted=now - timedelta(days=rspec["days_ago"]),
                user_id=users[rspec["user"]].id,
                book_id=books[rspec["book"]].id,
                tags=[tags[t] for t in rspec["tags"]],
            )
            db.session.add(post)
            db.session.flush()

            for c_idx, (c_user, c_body) in enumerate(rspec["comments"]):
                db.session.add(
                    Comment(
                        body=c_body,
                        user_id=users[c_user].id,
                        post_id=post.id,
                        created_at=now - timedelta(days=rspec["days_ago"] - 0.5) + timedelta(hours=c_idx * 3),
                    )
                )

        db.session.commit()

        print("=" * 60)
        print("Базу даних Book Diary успішно очищено та наповнено!")
        print(f"  Користувачів: {db.session.query(User).count()} (профілів: {db.session.query(UserProfile).count()})")
        print(f"  Жанрів:       {db.session.query(Genre).count()}")
        print(f"  Книг:         {db.session.query(Book).count()}")
        print(f"  Записів полиць (UserBook): {db.session.query(UserBook).count()}")
        print(f"  Рецензій (Post):           {db.session.query(Post).count()}")
        print(f"  Тегів (Tag):               {db.session.query(Tag).count()}")
        print(f"  Коментарів (Comment):      {db.session.query(Comment).count()}")
        print("-" * 60)
        print("Облікові дані для входу:")
        print("  [ADMIN]  email: admin@bookdiary.ua  | пароль: Admin123!  (username: andrii_admin)")
        print("  [USER 1] email: olena@bookdiary.ua  | пароль: Reader123! (username: olena_reader)")
        print("  [USER 2] email: maksym@bookdiary.ua | пароль: Reader123! (username: maksym_dev)")
        print("  [USER 3] email: sofiia@bookdiary.ua | пароль: Reader123! (username: sofiia_books)")
        print("=" * 60)


if __name__ == "__main__":
    seed_database()
