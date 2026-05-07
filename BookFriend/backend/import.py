import sqlite3
import pandas as pd
import os

CSV_PATH = "data/books_dataset.csv"
DB_PATH = "books.db"

if os.path.exists(DB_PATH):
    os.remove(DB_PATH)
    print("Removed old books.db")

conn = sqlite3.connect(DB_PATH)
cursor = conn.cursor()

# ------------------- Create normalized tables -------------------
cursor.execute("""
CREATE TABLE books (
    id INTEGER PRIMARY KEY,
    title TEXT,
    rating REAL,
    pages INTEGER,
    publication_date TEXT,
    publisher TEXT
)
""")

cursor.execute("""
CREATE TABLE authors (
    id INTEGER PRIMARY KEY,
    name TEXT UNIQUE
)
""")

cursor.execute("""
CREATE TABLE genres (
    id INTEGER PRIMARY KEY,
    name TEXT UNIQUE
)
""")

cursor.execute("""
CREATE TABLE book_authors (
    book_id INTEGER,
    author_id INTEGER,
    PRIMARY KEY (book_id, author_id),
    FOREIGN KEY (book_id) REFERENCES books(id),
    FOREIGN KEY (author_id) REFERENCES authors(id)
)
""")

cursor.execute("""
CREATE TABLE book_genres (
    book_id INTEGER,
    genre_id INTEGER,
    PRIMARY KEY (book_id, genre_id),
    FOREIGN KEY (book_id) REFERENCES books(id),
    FOREIGN KEY (genre_id) REFERENCES genres(id)
)
""")

# Also create interactions and preference tables (as before)
cursor.execute("""
CREATE TABLE interactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    book_id INTEGER NOT NULL,
    interaction_type TEXT NOT NULL,
    rating_value INTEGER,
    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
)
""")

cursor.execute("""
CREATE TABLE positive_preferences (
    user_id INTEGER,
    feature_type TEXT,
    feature_name TEXT,
    count INTEGER,
    PRIMARY KEY (user_id, feature_type, feature_name)
)
""")

cursor.execute("""
CREATE TABLE negative_preferences (
    user_id INTEGER,
    feature_type TEXT,
    feature_name TEXT,
    count INTEGER,
    PRIMARY KEY (user_id, feature_type, feature_name)
)
""")

cursor.execute("""
CREATE TABLE search_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    query TEXT NOT NULL,
    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
)
""")

# Indexes for performance
cursor.execute("CREATE INDEX idx_interactions_user ON interactions(user_id)")
cursor.execute("CREATE INDEX idx_interactions_user_type ON interactions(user_id, interaction_type)")
cursor.execute("CREATE INDEX idx_search_user ON search_history(user_id)")
cursor.execute("CREATE INDEX idx_pref_user ON positive_preferences(user_id)")
cursor.execute("CREATE INDEX idx_neg_user ON negative_preferences(user_id)")

print("All tables created.")

# ------------------- Import data -------------------
df = pd.read_csv(CSV_PATH)
print(f"Loaded {len(df)} rows.")

# Helper to get or insert author
def get_or_create_author(name):
    if pd.isna(name) or not str(name).strip():
        return None
    name = str(name).strip()
    cursor.execute("INSERT OR IGNORE INTO authors (name) VALUES (?)", (name,))
    cursor.execute("SELECT id FROM authors WHERE name = ?", (name,))
    return cursor.fetchone()[0]

# Helper to get or insert genre
def get_or_create_genre(name):
    if pd.isna(name) or not str(name).strip():
        return None
    name = str(name).strip()
    cursor.execute("INSERT OR IGNORE INTO genres (name) VALUES (?)", (name,))
    cursor.execute("SELECT id FROM genres WHERE name = ?", (name,))
    return cursor.fetchone()[0]

for _, row in df.iterrows():
    title = row["Title"]
    author_raw = row["Author"]
    genre_raw = row["genres"]
    rating = row["average_rating"]
    pages = row["num_pages"]
    pub_date = row["publication_date"]
    publisher = row["publisher"]

    # Insert book
    cursor.execute("""
        INSERT INTO books (title, rating, pages, publication_date, publisher)
        VALUES (?, ?, ?, ?, ?)
    """, (title, rating, pages, pub_date, publisher))
    book_id = cursor.lastrowid

    # Handle author(s) – assume single author, but can split by comma if needed
    if pd.notna(author_raw):
        # If multiple authors separated by ';' or ',' , split
        authors = [a.strip() for a in str(author_raw).replace(';', ',').split(',')]
        for auth in authors:
            auth_id = get_or_create_author(auth)
            if auth_id:
                cursor.execute("INSERT OR IGNORE INTO book_authors (book_id, author_id) VALUES (?, ?)", (book_id, auth_id))

    # Handle genre(s) – can be multiple separated by commas
    if pd.notna(genre_raw):
        genres = [g.strip() for g in str(genre_raw).split(',')]
        for gen in genres:
            gen_id = get_or_create_genre(gen)
            if gen_id:
                cursor.execute("INSERT OR IGNORE INTO book_genres (book_id, genre_id) VALUES (?, ?)", (book_id, gen_id))

conn.commit()
print("Data imported.")

# Verify counts
cursor.execute("SELECT COUNT(*) FROM books")
print(f"Books: {cursor.fetchone()[0]}")
cursor.execute("SELECT COUNT(*) FROM authors")
print(f"Authors: {cursor.fetchone()[0]}")
cursor.execute("SELECT COUNT(*) FROM genres")
print(f"Genres: {cursor.fetchone()[0]}")

conn.close()
print("Database normalization complete.")