const API_BASE = "http://127.0.0.1:5000";

// Get user ID from localStorage
let userId = localStorage.getItem("bookfriend_user_id");
const isLoginPage = window.location.pathname.includes("login.html");

if (!userId && !isLoginPage) {
    window.location.href = "login.html";
}
function enableEnter(inputId) {
    const input = document.getElementById(inputId);
    if (!input) return;

    input.addEventListener("keydown", function (event) {
        if (event.key === "Enter") {
            event.preventDefault();

            if (inputId === "chat-input") {
                sendMessage();
            } else if (inputId === "search-input") {
                searchBook();
            }
        }
    });
}

// Verify auth with backend
async function verifyAuth() {
    if (!userId) return false;
    try {
        const res = await fetch(`${API_BASE}/check_auth?user_id=${userId}`);
        const data = await res.json();
        if (!data.authenticated) {
            localStorage.clear();
            window.location.href = "login.html";
            return false;
        }
        return true;
    } catch (err) {
        console.warn("Auth check failed", err);
        return true;
    }
}

if (!isLoginPage) verifyAuth();

// Show/hide login/logout buttons
document.addEventListener("DOMContentLoaded", () => {
    const loginBtn = document.getElementById("login-btn");
    const logoutBtn = document.getElementById("logout-btn");
    if (userId) {
        if (loginBtn) loginBtn.style.display = "none";
        if (logoutBtn) logoutBtn.style.display = "inline-block";
    } else {
        if (loginBtn) loginBtn.style.display = "inline-block";
        if (logoutBtn) logoutBtn.style.display = "none";
    }
    if (logoutBtn) {
        logoutBtn.addEventListener("click", () => {
            localStorage.clear();
            window.location.href = "login.html";
        });
    }
});

// Search function
async function searchBook() {
    const input = document.getElementById("search-input");
    const query = input.value.trim();
    if (query === "") {
        alert("Please enter a book title or author.");
        return;
    }
    // Log search
    try {
        await fetch(`${API_BASE}/log_search`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ user_id: userId, query: query })
        });
    } catch (err) {
        console.warn("Search logging failed", err);
    }
    localStorage.setItem("bookSearch", query);
    window.location.href = "browse.html";
}

if (document.getElementById("search-input")) enableEnter("search-input");
if (document.getElementById("chat-input")) enableEnter("chat-input");

function updateNavbarButtons() {
    const userId = localStorage.getItem("bookfriend_user_id");
    const loginBtn = document.getElementById("login-btn");
    const logoutBtn = document.getElementById("logout-btn");
    
    if (userId) {
        // User is logged in
        if (loginBtn) loginBtn.style.display = "none";
        if (logoutBtn) {
            logoutBtn.style.display = "inline-block";
            // Remove any old event listeners to avoid duplicates
            const newLogoutBtn = logoutBtn.cloneNode(true);
            logoutBtn.parentNode.replaceChild(newLogoutBtn, logoutBtn);
            newLogoutBtn.addEventListener("click", () => {
                localStorage.removeItem("bookfriend_user_id");
                localStorage.removeItem("bookfriend_username");
                window.location.href = "login.html";
            });
        }
    } else {
        // User is logged out
        if (loginBtn) loginBtn.style.display = "inline-block";
        if (logoutBtn) logoutBtn.style.display = "none";
    }
}

// Run when page loads
document.addEventListener("DOMContentLoaded", () => {
    updateNavbarButtons();
    
    // Also run after any potential async login (like from login.html redirect)
    // But login.html already redirects, so this is enough.
});

// Chat function
async function sendMessage() {
    const input = document.getElementById("chat-input");
    const chatBox = document.getElementById("chat-box");
    const userMessage = input.value.trim();
    if (userMessage === "") return;
    chatBox.innerHTML += `<div class="message-row user"><p><strong>You:</strong> ${userMessage}</p></div>`;
    try {
        const res = await fetch(`${API_BASE}/chat`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ user_id: userId, message: userMessage })
        });
        const data = await res.json();
        chatBox.innerHTML += `<div class="message-row bot"><p><strong>BookFriend:</strong> ${data.reply}</p></div>`;
        if (document.getElementById("recommendations-list")) loadRecommendations();
    } catch (err) {
        chatBox.innerHTML += `<div class="message-row bot"><p><strong>BookFriend:</strong> Connection error.</p></div>`;
    }
    input.value = "";
    chatBox.scrollTop = chatBox.scrollHeight;
}

