// Sample Book Data
const books = [
  {
    title: "The Hobbit",
    author: "J.R.R. Tolkien",
    description: "A fantasy adventure about a hobbit's journey."
  },
  {
    title: "Dune",
    author: "Frank Herbert",
    description: "A science fiction epic set on a desert planet."
  },
  {
    title: "Pride and Prejudice",
    author: "Jane Austen",
    description: "A classic romance novel."
  }
];

// Render Books (Only if browse page exists)
if (document.getElementById("book-list")) {
  const bookList = document.getElementById("book-list");

  books.forEach(book => {
    const div = document.createElement("div");
    div.className = "book-card";
    div.innerHTML = `
      <h3>${book.title}</h3>
      <p><strong>Author:</strong> ${book.author}</p>
      <p>${book.description}</p>
    `;
    bookList.appendChild(div);
  });
}

// Chat Function
function sendMessage() {
  const input = document.getElementById("chat-input");
  const chatBox = document.getElementById("chat-box");

  const userMessage = input.value.trim();
  if (userMessage === "") return;

  chatBox.innerHTML += `<p><strong>You:</strong> ${userMessage}</p>`;

  let response = "Thanks for your message! Chat features coming soon.";

  if (userMessage.toLowerCase().includes("fantasy")) {
    response = "You might enjoy The Hobbit!";
  }
  if (userMessage.toLowerCase().includes("science")) {
    response = "You might enjoy Dune!";
  }

  chatBox.innerHTML += `<p><strong>BookFriend:</strong> ${response}</p>`;

  input.value = "";
}