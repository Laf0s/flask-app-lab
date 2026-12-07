document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll(".js-shelf-select").forEach((select) => {
    select.addEventListener("change", async () => {
      const bookId = select.dataset.bookId;
      const resp = await fetch(`/api/books/${bookId}/shelf`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ status: select.value }),
      });
      if (!resp.ok) {
        alert("Помилка оновлення полиці.");
        return;
      }
      const data = await resp.json();
      updateProgressUI(bookId, data);
    });
  });

  document.querySelectorAll(".js-save-progress").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const bookId = btn.dataset.bookId;
      const input = document.getElementById(`page-input-${bookId}`);
      if (!input) return;

      const resp = await fetch(`/api/books/${bookId}/progress`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ current_page: Number(input.value) }),
      });
      const data = await resp.json();
      if (!resp.ok) {
        alert(data.error || "Помилка оновлення сторінок.");
        return;
      }
      updateProgressUI(bookId, data);
    });
  });

  document.querySelectorAll(".js-rating-select").forEach((select) => {
    select.addEventListener("change", async () => {
      const bookId = select.dataset.bookId;
      const resp = await fetch(`/api/books/${bookId}/progress`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ rating: select.value }),
      });
      if (!resp.ok) alert("Помилка збереження оцінки.");
    });
  });

  document.querySelectorAll(".js-fav-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const bookId = btn.dataset.bookId;
      const resp = await fetch(`/api/books/${bookId}/progress`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ toggle_favorite: true }),
      });
      if (!resp.ok) return;
      const data = await resp.json();
      btn.classList.toggle("btn-warning", data.is_favorite);
      btn.classList.toggle("btn-outline-warning", !data.is_favorite);
    });
  });
});

function updateProgressUI(bookId, data) {
  if (typeof data.progress_percent === "number") {
    const bar = document.getElementById(`bar-${bookId}`);
    if (bar) bar.style.width = `${data.progress_percent}%`;

    const pctLabel = document.getElementById(`pct-label-${bookId}`);
    if (pctLabel) {
      pctLabel.textContent = pctLabel.textContent.startsWith("Прогрес:")
        ? `Прогрес: ${data.progress_percent}%`
        : `${data.progress_percent}%`;
    }
  }
  if (typeof data.current_page === "number" && typeof data.pages_total === "number") {
    const pagesLabel = document.getElementById(`pages-label-${bookId}`);
    if (pagesLabel) pagesLabel.textContent = `${data.current_page} / ${data.pages_total}`;

    const input = document.getElementById(`page-input-${bookId}`);
    if (input) input.value = data.current_page;
  }
}