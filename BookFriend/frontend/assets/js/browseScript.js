const bookList = document.getElementById("book-list");
const recDiv = document.getElementById("recommendations-list");
const searchTerm = localStorage.getItem("bookSearch") || "";

let allBooks = [];
let currentPage = 1;
const itemsPerPage = 10;
let savedBooks = new Set();
let userRatings = {};

// ------------------- Load user data (saved books + ratings) -------------------
async function loadUserData() {
    try {
        const savedRes = await fetch(`${API_BASE}/saved_books?user_id=${userId}`);
        const savedData = await savedRes.json();
        savedBooks.clear();
        savedData.forEach(id => savedBooks.add(id));

        const ratingRes = await fetch(`${API_BASE}/user_ratings?user_id=${userId}`);
        userRatings = await ratingRes.json();
    } catch (err) {
        console.error("Failed to load user data", err);
    }
}

// ------------------- Toggle Save/Unsave -------------------
async function toggleSave(bookId, buttonElement) {
    try {
        const res = await fetch(`${API_BASE}/interaction`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ user_id: userId, book_id: bookId, interaction_type: "save" })
        });
        if (res.ok) {
            if (savedBooks.has(bookId)) {
                savedBooks.delete(bookId);
                buttonElement.textContent = "❤️ Save";
            } else {
                savedBooks.add(bookId);
                buttonElement.textContent = "💔 Unsave";
            }
        }
    } catch (err) {
        console.error("Save/unsave failed", err);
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
    } catch (err) {
        console.error("Rating failed", err);
    }
}

// ------------------- Display books -------------------
function displayBooks(booksToShow) {
    if (!bookList) return;
    bookList.innerHTML = "";
    if (booksToShow.length === 0) {
        bookList.innerHTML = "<p>No books found.</p>";
        return;
    }
    booksToShow.forEach(book => {
        const isSaved = savedBooks.has(book.id);
        const currentRating = userRatings[book.id] || "";
        const div = document.createElement("div");
        div.className = "book-card";
        div.innerHTML = `
            <h3>${escapeHtml(book.title)}</h3>
            <p><strong>Author:</strong> ${escapeHtml(book.author)}</p>
            <p><strong>Genre:</strong> ${escapeHtml(book.genre) || "N/A"}</p>
            <p><strong>Rating:</strong> ${book.rating ? book.rating.toFixed(1) : "N/A"}</p>
            <div class="book-actions">
                <button type = "button" class="save-btn" data-id="${book.id}">${isSaved ? "💔 Unsave" : "❤️ Save"}</button>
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
        bookList.appendChild(div);
    });
    // Attach events
    document.querySelectorAll(".save-btn").forEach(btn => {
        const id = parseInt(btn.dataset.id);
        btn.onclick = () => toggleSave(id, btn);
    });
    document.querySelectorAll(".rating-select").forEach(sel => {
        const id = parseInt(sel.dataset.id);
        sel.onchange = () => rateBook(id, sel);
    });
}

// ------------------- Pagination -------------------
function renderPagination(totalBooks) {
    const paginationDiv = document.getElementById("pagination-controls");
    if (!paginationDiv) return;
    const totalPages = Math.ceil(totalBooks / itemsPerPage);
    if (totalPages <= 1) {
        paginationDiv.innerHTML = "";
        return;
    }

    const maxVisible = 10;          // show at most 10 page numbers
    let startPage = Math.max(1, currentPage - Math.floor(maxVisible / 2));
    let endPage = startPage + maxVisible - 1;
    if (endPage > totalPages) {
        endPage = totalPages;
        startPage = Math.max(1, endPage - maxVisible + 1);
    }

    let html = `<ul class="pagination">`;
    // Previous button
    html += `<li class="page-item ${currentPage === 1 ? 'disabled' : ''}">
                <a class="page-link" href="#" data-page="prev">«</a>
             </li>`;

    // First page (if not included in visible range)
    if (startPage > 1) {
        html += `<li class="page-item"><a class="page-link" href="#" data-page="1">1</a></li>`;
        if (startPage > 2) {
            html += `<li class="page-item disabled"><span class="page-link">...</span></li>`;
        }
    }

    // Visible page numbers
    for (let i = startPage; i <= endPage; i++) {
        html += `<li class="page-item ${i === currentPage ? 'active' : ''}">
                    <a class="page-link" href="#" data-page="${i}">${i}</a>
                 </li>`;
    }

    // Last page (if not included)
    if (endPage < totalPages) {
        if (endPage < totalPages - 1) {
            html += `<li class="page-item disabled"><span class="page-link">...</span></li>`;
        }
        html += `<li class="page-item"><a class="page-link" href="#" data-page="${totalPages}">${totalPages}</a></li>`;
    }

    // Next button
    html += `<li class="page-item ${currentPage === totalPages ? 'disabled' : ''}">
                <a class="page-link" href="#" data-page="next">»</a>
             </li>`;
    html += `</ul>`;
    paginationDiv.innerHTML = html;

    // Attach click handlers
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
                renderPagination(totalBooks);
            }
        });
    });
}

function renderBooksForCurrentPage() {
    if (!allBooks.length) return;
    const start = (currentPage - 1) * itemsPerPage;
    const end = start + itemsPerPage;
    const pageBooks = allBooks.slice(start, end);
    displayBooks(pageBooks);
}

// ------------------- Load recommendations -------------------
async function loadRecommendations() {
    if (!recDiv) return;
    recDiv.innerHTML = "<p>Loading recommendations...</p>";
    try {
        const res = await fetch(`${API_BASE}/recommendations?user_id=${userId}`);
        const recs = await res.json();
        if (!recs.length) {
            recDiv.innerHTML = "<p>No recommendations yet. Try saving a book or chatting!</p>";
            return;
        }
        recDiv.innerHTML = "";
        recs.forEach(book => {
            const isSaved = savedBooks.has(book.id);
            const currentRating = userRatings[book.id] || "";
            const card = document.createElement("div");
            card.className = "book-card";
            card.innerHTML = `
                <h3>${escapeHtml(book.title)}</h3>
                <p><strong>Author:</strong> ${escapeHtml(book.author)}</p>
                <p><strong>Genre:</strong> ${escapeHtml(book.genre) || "N/A"}</p>
                <p><strong>Rating:</strong> ${book.rating ? book.rating.toFixed(1) : "N/A"}</p>
                <p><em>Why? ${escapeHtml(book.reason)}</em></p>
                <div class="book-actions">
                    <button class="rec-save-btn" data-id="${book.id}">${isSaved ? "💔 Unsave" : "❤️ Save"}</button>
                    <select class="rec-rating-select" data-id="${book.id}">
                        <option value="">Rate ★</option>
                        <option value="1" ${currentRating === 1 ? "selected" : ""}>⭐ 1 star</option>
                        <option value="2" ${currentRating === 2 ? "selected" : ""}>⭐ 2 stars</option>
                        <option value="3" ${currentRating === 3 ? "selected" : ""}>⭐ 3 stars</option>
                        <option value="4" ${currentRating === 4 ? "selected" : ""}>⭐ 4 stars</option>
                        <option value="5" ${currentRating === 5 ? "selected" : ""}>⭐ 5 stars</option>
                    </select>
                </div>
            `;
            recDiv.appendChild(card);
        });
        // Attach events for recommendation cards
        document.querySelectorAll("#recommendations-list .rec-save-btn").forEach(btn => {
            const id = parseInt(btn.dataset.id);
            btn.onclick = () => toggleSave(id, btn);
        });
        document.querySelectorAll("#recommendations-list .rec-rating-select").forEach(sel => {
            const id = parseInt(sel.dataset.id);
            sel.onchange = () => rateBook(id, sel);
        });
    } catch (err) {
        recDiv.innerHTML = "<p>Could not load recommendations. Is backend running?</p>";
        console.error(err);
    }
}

// ------------------- Helper -------------------
function escapeHtml(str) {
    if (!str) return "";
    return str.replace(/[&<>]/g, function(m) {
        if (m === '&') return '&amp;';
        if (m === '<') return '&lt;';
        if (m === '>') return '&gt;';
        return m;
    });
}

// ------------------- Initialization -------------------
async function init() {
    await loadUserData();
    try {
        const res = await fetch(`${API_BASE}/books`);
        let data = await res.json();
        if (searchTerm) {
            data = data.filter(book =>
                book.title.toLowerCase().includes(searchTerm.toLowerCase()) ||
                book.author.toLowerCase().includes(searchTerm.toLowerCase())
            );
            localStorage.removeItem("bookSearch");
        }
        allBooks = data;
        currentPage = 1;
        renderBooksForCurrentPage();
        renderPagination(allBooks.length);
        const recSection = document.querySelector(".recommendations-section");
        if (recSection) recSection.style.display = "block";
        loadRecommendations();
    } catch (err) {
        console.error(err);
        if (bookList) bookList.innerHTML = "<p>Could not load books. Make sure backend is running.</p>";
    }
}
init();
