import os
import uuid
import requests
import bleach
from PIL import Image, UnidentifiedImageError
from flask import current_app

ALLOWED_TAGS = [
    "p", "br", "strong", "em", "u", "ul", "ol", "li", "blockquote", "h3", "h4"
]


def sanitize_html(raw_html: str | None) -> str:
    if not raw_html:
        return ""
    return bleach.clean(raw_html, tags=ALLOWED_TAGS, strip=True)


def save_book_cover(image_file) -> str | None:
    if not image_file or not getattr(image_file, "filename", ""):
        return None

    upload_folder = current_app.config["UPLOAD_FOLDER"]
    os.makedirs(upload_folder, exist_ok=True)

    unique_filename = f"book_{uuid.uuid4().hex}.jpg"
    file_path = os.path.join(upload_folder, unique_filename)

    try:
        img = Image.open(image_file)
        if img.mode in ("RGBA", "P", "LA"):
            img = img.convert("RGB")
        img.thumbnail((600, 900))
        img.save(file_path, format="JPEG", quality=85, optimize=True)
    except (UnidentifiedImageError, OSError):
        return None

    return f"uploads/{unique_filename}"


def search_google_books(query: str, max_results: int = 6) -> list[dict]:
    if not query or not query.strip():
        return []

    url = "https://www.googleapis.com/books/v1/volumes"
    params = {"q": query.strip(), "maxResults": max_results}
    api_key = current_app.config.get("GOOGLE_BOOKS_API_KEY") or os.environ.get("GOOGLE_BOOKS_API_KEY")
    if api_key:
        params["key"] = api_key

    try:
        resp = requests.get(url, params=params, timeout=5)
        resp.raise_for_status()
        data = resp.json()
    except requests.RequestException:
        return []

    results = []
    for item in data.get("items", []):
        info = item.get("volumeInfo", {})
        isbn = None
        for identifier in info.get("industryIdentifiers", []):
            if identifier.get("type") in ("ISBN_13", "ISBN_10"):
                isbn = identifier.get("identifier")
                if identifier.get("type") == "ISBN_13":
                    break

        published_date = info.get("publishedDate", "")
        year = None
        if len(published_date) >= 4 and published_date[:4].isdigit():
            year = int(published_date[:4])

        authors = info.get("authors") or ["Невідомий автор"]
        results.append({
            "title": info.get("title", ""),
            "author": ", ".join(authors),
            "isbn": isbn or "",
            "pages_total": info.get("pageCount") or 100,
            "published_year": year,
            "description": info.get("description", ""),
        })

    return results