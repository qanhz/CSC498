// API_BASE and userId are defined in script.js (loaded first)
const savedContainer = document.getElementById("saved-list");
let savedBooks = [];         // full book objects
let currentPage = 1;
const itemsPerPage = 10;
let userRatings = {};        // book_id -> rating

// ------------------- Load user ratings -------------------
async function loadUserRatings() {
    try {
        const res = await fetch(`${API_BASE}/user_ratings?user_id=${userId}`);
        userRatings = await res.json();
    } catch (err) {
        console.error("Failed to load ratings", err);
    }
}

// ------------------- Toggle Save/Unsave (remove from list if unsaved) -------------------
async function toggleSave(bookId, buttonElement, cardElement) {
    try {
        const res = await fetch(`${API_BASE}/interaction`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ user_id: userId, book_id: bookId, interaction_type: "save" })
        });
        if (res.ok) {
            // Remove this book from the local array and re-render
            savedBooks = savedBooks.filter(book => book.id !== bookId);
            // If current page becomes empty and not first page, go to previous page
            const totalPages = Math.ceil(savedBooks.length / itemsPerPage);
            if (currentPage > totalPages && currentPage > 1) {
                currentPage--;
            }
            renderBooksForCurrentPage();
            renderPagination();
        }
    } catch (err) {
        console.error("Unsave failed", err);
    }
}

// ------------------- Rate a book -------------------
async function rateBook(bookId, selectElement) {
    const rating = parseInt(selectElement.value, 10);
    if (isNaN(rating) || rating < 1 || rating > 5) return;
    try {
        await fetch(`${API_BASE}/interaction`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ user_id: userId, book_id: bookId, interaction_type: "rating", rating_value: rating })
        });
        userRatings[bookId] = rating;
        // Optionally refresh the page to show updated rating (already updated locally)
        // Re-render same page to update dropdown selection
        renderBooksForCurrentPage();
    } catch (err) {
        console.error("Rating failed", err);
    }
}

// ------------------- Display saved books (same card style as browse) -------------------
function displayBooks(booksToShow) {
    if (!savedContainer) return;
    savedContainer.innerHTML = "";
    if (booksToShow.length === 0) {
        savedContainer.innerHTML = "<p>No saved books found.</p>";
        return;
    }
    booksToShow.forEach(book => {
        const currentRating = userRatings[book.id] || "";
        const div = document.createElement("div");
        div.className = "book-card";
        div.innerHTML = `
            <h3>${escapeHtml(book.title)}</h3>
            <p><strong>Author:</strong> ${escapeHtml(book.author)}</p>
            <p><strong>Genre:</strong> ${escapeHtml(book.genre) || "N/A"}</p>
            <p><strong>Rating:</strong> ${book.rating ? book.rating.toFixed(1) : "N/A"}</p>
            <div class="book-actions">
                <button class="unsave-btn" data-id="${book.id}">💔 Unsave</button>
                <select class="rating-select" data-id="${book.id}">
                    <option value="">Rate ★</option>
                    <option value="1" ${currentRating === 1 ? "selected" : ""}>⭐ 1 star</option>
                    <option value="2" ${currentRating === 2 ? "selected" : ""}>⭐ 2 stars</option>
                    <option value="3" ${currentRating === 3 ? "selected" : ""}>⭐ 3 stars</option>
                    <option value="4" ${currentRating === 4 ? "selected" : ""}>⭐ 4 stars</option>
                    <option value="5" ${currentRating === 5 ? "selected" : ""}>⭐ 5 stars</option>
                </select>
            </div>
        `;
        savedContainer.appendChild(div);
    });
    // Attach events
    document.querySelectorAll(".unsave-btn").forEach(btn => {
        const id = parseInt(btn.dataset.id);
        const card = btn.closest(".book-card");
        btn.onclick = () => toggleSave(id, btn, card);
    });
    document.querySelectorAll(".rating-select").forEach(sel => {
        const id = parseInt(sel.dataset.id);
        sel.onchange = () => rateBook(id, sel);
    });
}

// ------------------- Pagination (exactly same as browse) -------------------
function renderPagination() {
    const paginationDiv = document.getElementById("pagination-controls");
    if (!paginationDiv) return;
    const totalPages = Math.ceil(savedBooks.length / itemsPerPage);
    if (totalPages <= 1) {
        paginationDiv.innerHTML = "";
        return;
    }
    const maxVisible = 10;
    let startPage = Math.max(1, currentPage - Math.floor(maxVisible / 2));
    let endPage = startPage + maxVisible - 1;
    if (endPage > totalPages) {
        endPage = totalPages;
        startPage = Math.max(1, endPage - maxVisible + 1);
    }
    let html = `<ul class="pagination">`;
    html += `<li class="page-item ${currentPage === 1 ? 'disabled' : ''}">
                <a class="page-link" href="#" data-page="prev">«</a>
             </li>`;
    if (startPage > 1) {
        html += `<li class="page-item"><a class="page-link" href="#" data-page="1">1</a></li>`;
        if (startPage > 2) html += `<li class="page-item disabled"><span class="page-link">...</span></li>`;
    }
    for (let i = startPage; i <= endPage; i++) {
        html += `<li class="page-item ${i === currentPage ? 'active' : ''}">
                    <a class="page-link" href="#" data-page="${i}">${i}</a>
                 </li>`;
    }
    if (endPage < totalPages) {
        if (endPage < totalPages - 1) html += `<li class="page-item disabled"><span class="page-link">...</span></li>`;
        html += `<li class="page-item"><a class="page-link" href="#" data-page="${totalPages}">${totalPages}</a></li>`;
    }
    html += `<li class="page-item ${currentPage === totalPages ? 'disabled' : ''}">
                <a class="page-link" href="#" data-page="next">»</a>
             </li>`;
    html += `</ul>`;
    paginationDiv.innerHTML = html;

    paginationDiv.querySelectorAll(".page-link").forEach(link => {
        link.addEventListener("click", (e) => {
            e.preventDefault();
            const pageVal = link.getAttribute("data-page");
            let newPage = currentPage;
            if (pageVal === "prev") newPage = currentPage - 1;
            else if (pageVal === "next") newPage = currentPage + 1;
            else newPage = parseInt(pageVal, 10);
            if (newPage >= 1 && newPage <= totalPages) {
                currentPage = newPage;
                renderBooksForCurrentPage();
                renderPagination();
            }
        });
    });
}

function renderBooksForCurrentPage() {
    if (!savedBooks.length) {
        savedContainer.innerHTML = "<p>No saved books found.</p>";
        return;
    }
    const start = (currentPage - 1) * itemsPerPage;
    const end = start + itemsPerPage;
    const pageBooks = savedBooks.slice(start, end);
    displayBooks(pageBooks);
}

// ------------------- Load saved books from backend -------------------
async function loadSavedBooks() {
    try {
        const res = await fetch(`${API_BASE}/saved_books?user_id=${userId}`);
        const savedIds = await res.json();
        if (savedIds.length === 0) {
            savedBooks = [];
            savedContainer.innerHTML = "<p>You haven't saved any books yet.</p>";
            return;
        }
        // Fetch full book details for these IDs
        const booksRes = await fetch(`${API_BASE}/books`);
        const allBooks = await booksRes.json();
        savedBooks = allBooks.filter(book => savedIds.includes(book.id));
        // Sort by title or id (optional)
        savedBooks.sort((a,b) => a.title.localeCompare(b.title));
        currentPage = 1;
        renderBooksForCurrentPage();
        renderPagination();
    } catch (err) {
        console.error(err);
        savedContainer.innerHTML = "<p>Could not load saved books. Is backend running?</p>";
    }
}

// Helper
function escapeHtml(str) {
    if (!str) return "";
    return str.replace(/[&<>]/g, function(m) {
        if (m === '&') return '&amp;';
        if (m === '<') return '&lt;';
        if (m === '>') return '&gt;';
        return m;
    });
}

// Initialization
async function init() {
    await loadUserRatings();
    await loadSavedBooks();
}
init();
