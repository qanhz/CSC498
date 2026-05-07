import sqlite3

conn = sqlite3.connect("users.db")
cursor = conn.cursor()

cursor.execute("""
CREATE TABLE users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    password TEXT NOT NULL,          -- plain text (demo only!)
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)
""")

# Insert a demo user (username: demo, password: demo)
cursor.execute("INSERT OR IGNORE INTO users (username, password) VALUES (?, ?)", ("demo", "demo"))

conn.commit()
conn.close()
print("Users table created with plain passwords. Demo user: demo / demo")