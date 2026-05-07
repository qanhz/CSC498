from flask import Flask, jsonify, request
from flask_cors import CORS
import sqlite3
import traceback
from chat_processor import extract_preferences, generate_chatbot_reply

app = Flask(__name__)
CORS(app)

BOOKS_DB = "books.db"
USERS_DB = "users.db"


# ------------------- Helper connections -------------------
def get_books_db():
    conn = sqlite3.connect(BOOKS_DB, timeout=10)
    conn.row_factory = sqlite3.Row
    return conn


def get_users_db():
    conn = sqlite3.connect(USERS_DB, timeout=10)
    conn.row_factory = sqlite3.Row
    return conn


# ------------------- Preference Rebuilder -------------------
def rebuild_user_preferences(user_id):
    conn = get_books_db()
    cursor = conn.cursor()

    # IMPORTANT:
    # Only clear positive preferences.
    # Do NOT clear negative_preferences because chat dislikes should stay.
    cursor.execute(
        "DELETE FROM positive_preferences WHERE user_id = ?",
        (user_id,)
    )

    def add_feature(table, feature_type, feature_name, weight=1):
        if not feature_name or not feature_name.strip():
            return

        feature_name = feature_name.strip().lower()

        cursor.execute(f"""
            INSERT INTO {table} (user_id, feature_type, feature_name, count)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(user_id, feature_type, feature_name)
            DO UPDATE SET count = count + ?
        """, (user_id, feature_type, feature_name, weight, weight))

    # 1. Last 20 saved books become positive preferences
    cursor.execute("""
        SELECT book_id FROM interactions
        WHERE user_id = ? AND interaction_type = 'save'
        ORDER BY timestamp DESC
        LIMIT 20
    """, (user_id,))

    saved_books = cursor.fetchall()

    for (book_id,) in saved_books:
        cursor.execute("""
            SELECT b.title,
                   GROUP_CONCAT(DISTINCT a.name) AS authors,
                   GROUP_CONCAT(DISTINCT g.name) AS genres
            FROM books b
            LEFT JOIN book_authors ba ON b.id = ba.book_id
            LEFT JOIN authors a ON ba.author_id = a.id
            LEFT JOIN book_genres bg ON b.id = bg.book_id
            LEFT JOIN genres g ON bg.genre_id = g.id
            WHERE b.id = ?
            GROUP BY b.id
        """, (book_id,))

        row = cursor.fetchone()

        if row:
            title, authors_str, genres_str = row

            if title:
                add_feature("positive_preferences", "title", title)

            if authors_str:
                for author in authors_str.split(","):
                    if author.strip():
                        add_feature("positive_preferences", "author", author.strip())

            if genres_str:
                for genre in genres_str.split(","):
                    if genre.strip():
                        add_feature("positive_preferences", "genre", genre.strip())

    # 2. Last 50 searches become positive ONLY if the sentence is not negative
    cursor.execute("""
        SELECT query FROM search_history
        WHERE user_id = ?
        ORDER BY timestamp DESC
        LIMIT 50
    """, (user_id,))

    searches = cursor.fetchall()

    for (query,) in searches:
        prefs = extract_preferences(query)
        sentiment = prefs.get("sentiment", "neutral")

        # Do not turn negative searches into positive preferences
        if sentiment == "negative":
            continue

        for genre in prefs.get("genres", []):
            add_feature("positive_preferences", "genre", genre, weight=2)

        for kw in prefs.get("keywords", []):
            add_feature("positive_preferences", "keyword", kw, weight=2)

    # 3. Ratings: high ratings positive, low ratings negative
    cursor.execute("""
        SELECT book_id, rating_value, timestamp
        FROM interactions
        WHERE user_id = ? 
          AND interaction_type = 'rating' 
          AND rating_value IS NOT NULL
        ORDER BY timestamp DESC
        LIMIT 100
    """, (user_id,))

    ratings = cursor.fetchall()
    latest_rating = {}

    for book_id, rating_value, ts in ratings:
        if book_id not in latest_rating or ts > latest_rating[book_id][1]:
            latest_rating[book_id] = (rating_value, ts)

    for book_id, (rating_value, _) in latest_rating.items():
        cursor.execute("""
            SELECT b.title,
                   GROUP_CONCAT(DISTINCT a.name) AS authors,
                   GROUP_CONCAT(DISTINCT g.name) AS genres
            FROM books b
            LEFT JOIN book_authors ba ON b.id = ba.book_id
            LEFT JOIN authors a ON ba.author_id = a.id
            LEFT JOIN book_genres bg ON b.id = bg.book_id
            LEFT JOIN genres g ON bg.genre_id = g.id
            WHERE b.id = ?
            GROUP BY b.id
        """, (book_id,))

        row = cursor.fetchone()

        if not row:
            continue

        title, authors_str, genres_str = row

        if rating_value >= 5:
            weight = 2
        elif rating_value == 4:
            weight = 1
        elif rating_value == 3:
            weight = 0
        elif rating_value == 2:
            weight = -1
        else:
            weight = -2

        if weight == 0:
            continue

        table = "positive_preferences" if weight > 0 else "negative_preferences"
        abs_weight = abs(weight)

        if title:
            add_feature(table, "title", title, abs_weight)

        if authors_str:
            for author in authors_str.split(","):
                if author.strip():
                    add_feature(table, "author", author.strip(), abs_weight)

        if genres_str:
            for genre in genres_str.split(","):
                if genre.strip():
                    add_feature(table, "genre", genre.strip(), abs_weight)

    conn.commit()
    conn.close()

    # ------------------- API Endpoints -------------------

@app.route("/books", methods=["GET"])
def get_books():

    conn = get_books_db()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT b.id,
               b.title,
               b.rating,
               GROUP_CONCAT(DISTINCT a.name) AS authors,
               GROUP_CONCAT(DISTINCT g.name) AS genres
        FROM books b
        LEFT JOIN book_authors ba ON b.id = ba.book_id
        LEFT JOIN authors a ON ba.author_id = a.id
        LEFT JOIN book_genres bg ON b.id = bg.book_id
        LEFT JOIN genres g ON bg.genre_id = g.id
        GROUP BY b.id
    """)

    rows = cursor.fetchall()
    conn.close()

    books = []

    for row in rows:
        books.append({
            "id": row[0],
            "title": row[1],
            "rating": float(row[2]) if row[2] is not None else 0.0,
            "author": row[3] or "Unknown",
            "genre": row[4] or "N/A"
        })

    return jsonify(books)


@app.route("/register", methods=["POST"])
def register():

    data = request.json

    username = data.get("username")
    password = data.get("password")

    if not username or not password:
        return jsonify({"error": "Username and password required"}), 400

    conn = get_users_db()

    try:
        existing = conn.execute(
            "SELECT id FROM users WHERE username = ?",
            (username,)
        ).fetchone()

        if existing:
            conn.close()
            return jsonify({"error": "Username already taken"}), 409

        conn.execute(
            "INSERT INTO users (username, password) VALUES (?, ?)",
            (username, password)
        )

        conn.commit()

        user = conn.execute(
            "SELECT id, username FROM users WHERE username = ?",
            (username,)
        ).fetchone()

        conn.close()

        return jsonify({
            "message": "Registered",
            "user_id": user["id"],
            "username": user["username"]
        }), 201

    except sqlite3.OperationalError as e:
        conn.close()

        return jsonify({
            "error": f"Database error: {str(e)}"
        }), 500


@app.route("/login", methods=["POST"])
def login():

    data = request.json

    username = data.get("username")
    password = data.get("password")

    if not username or not password:
        return jsonify({"error": "Username and password required"}), 400

    conn = get_users_db()

    user = conn.execute(
        "SELECT id, username, password FROM users WHERE username = ?",
        (username,)
    ).fetchone()

    conn.close()

    if not user or user["password"] != password:
        return jsonify({"error": "Invalid credentials"}), 401

    return jsonify({
        "message": "Login successful",
        "user_id": user["id"],
        "username": user["username"]
    })


@app.route("/check_auth", methods=["GET"])
def check_auth():

    user_id = request.args.get("user_id")

    if not user_id:
        return jsonify({"authenticated": False})

    conn = get_users_db()

    user = conn.execute(
        "SELECT id FROM users WHERE id = ?",
        (user_id,)
    ).fetchone()

    conn.close()

    return jsonify({
        "authenticated": user is not None
    })


@app.route("/saved_books", methods=["GET"])
def get_saved_books():

    user_id = request.args.get("user_id")

    if not user_id:
        return jsonify([])

    conn = get_books_db()

    rows = conn.execute("""
        SELECT book_id
        FROM interactions
        WHERE user_id = ?
          AND interaction_type = 'save'
    """, (user_id,)).fetchall()

    conn.close()

    return jsonify([row["book_id"] for row in rows])


@app.route("/user_ratings", methods=["GET"])
def get_user_ratings():

    user_id = request.args.get("user_id")

    if not user_id:
        return jsonify({})

    conn = get_books_db()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT book_id, rating_value
        FROM interactions
        WHERE user_id = ?
          AND interaction_type = 'rating'
          AND rating_value IS NOT NULL
        GROUP BY book_id
        HAVING timestamp = MAX(timestamp)
    """, (user_id,))

    rows = cursor.fetchall()
    conn.close()

    ratings = {row[0]: row[1] for row in rows}

    return jsonify(ratings)


@app.route("/interaction", methods=["POST"])
def log_interaction():

    data = request.json

    user_id = data.get("user_id")
    book_id = data.get("book_id")
    interaction_type = data.get("interaction_type")
    rating_value = data.get("rating_value")

    if not all([user_id, book_id, interaction_type]):
        return jsonify({"error": "Missing fields"}), 400

    conn = get_books_db()

    if interaction_type == "save":

        existing = conn.execute("""
            SELECT id
            FROM interactions
            WHERE user_id = ?
              AND book_id = ?
              AND interaction_type = 'save'
        """, (user_id, book_id)).fetchone()

        if existing:

            conn.execute(
                "DELETE FROM interactions WHERE id = ?",
                (existing["id"],)
            )

            interaction_type = "unsave"

        else:

            conn.execute("""
                INSERT INTO interactions
                (user_id, book_id, interaction_type)
                VALUES (?, ?, ?)
            """, (user_id, book_id, "save"))

    elif interaction_type == "rating":

        conn.execute("""
            INSERT INTO interactions
            (user_id, book_id, interaction_type, rating_value)
            VALUES (?, ?, ?, ?)
        """, (user_id, book_id, "rating", rating_value))

    else:

        conn.execute("""
            INSERT INTO interactions
            (user_id, book_id, interaction_type)
            VALUES (?, ?, ?)
        """, (user_id, book_id, interaction_type))

    conn.commit()
    conn.close()

    if interaction_type in ("rating", "save", "unsave"):
        rebuild_user_preferences(user_id)

    return jsonify({"status": "logged"})

@app.route("/chat", methods=["POST"])
def chat():

    data = request.json

    user_id = data.get("user_id")
    message = data.get("message")

    if not user_id or not message:
        return jsonify({"error": "Missing user_id or message"}), 400

    msg_lower = message.lower()

    # ------------------- Explain recommendation logic -------------------

    # ------------------- Explain recommendation logic -------------------

    explain_phrases = [
        "why do you recommend",
        "why recommend",
        "why this",
        "explain recommendation",
        "explain this",
        "why do i see"
        "why"
        "explain"
    ]

    if any(phrase in msg_lower for phrase in explain_phrases):

        conn = get_books_db()
        cursor = conn.cursor()

        # Positive preferences
        cursor.execute("""
            SELECT feature_type, feature_name, count
            FROM positive_preferences
            WHERE user_id = ?
            ORDER BY count DESC
        """, (user_id,))

        positives = cursor.fetchall()

        # Negative preferences
        cursor.execute("""
            SELECT feature_type, feature_name, count
            FROM negative_preferences
            WHERE user_id = ?
            ORDER BY count DESC
        """, (user_id,))

        negatives = cursor.fetchall()

        conn.close()

        # Build disliked lookup
        disliked_lookup = {
            row["feature_name"]: row["count"]
            for row in negatives
            if row["feature_type"] == "genre"
        }

        liked_genres = []

        # Keep only genres with positive net score
        for row in positives:

            if row["feature_type"] != "genre":
                continue

            genre = row["feature_name"]
            pos_score = row["count"]

            neg_score = disliked_lookup.get(genre, 0)

            net_score = pos_score - neg_score

            if net_score > 0:
                liked_genres.append(
                    f"{genre} (+{net_score})"
                )

        disliked_genres = []

        for genre, score in disliked_lookup.items():

            if score > 0:
                disliked_genres.append(
                    f"{genre} (-{score})"
                )

        reply_parts = []

        if liked_genres:
            reply_parts.append(
                "I recommend books based on genres you like: "
                + ", ".join(liked_genres)
                + "."
            )

        if disliked_genres:
            reply_parts.append(
                "I lower or avoid genres you dislike: "
                + ", ".join(disliked_genres)
                + "."
            )

        if not reply_parts:
            reply_parts.append(
                "I do not have enough preference data yet."
            )

        return jsonify({
            "reply": " ".join(reply_parts)
        })

    remove_keywords = [
        "remove dislike",
        "like again",
        "re-enable",
        "reenable"
    ]

    if any(kw in msg_lower for kw in remove_keywords):

        known_genres = [
            "fantasy",
            "mystery",
            "romance",
            "horror",
            "thriller",
            "science fiction",
            "historical",
            "adventure",
            "dystopian"
        ]

        found_genre = None

        for genre in known_genres:
            if genre in msg_lower:
                found_genre = genre
                break

        if found_genre:

            conn = get_books_db()

            conn.execute("""
                DELETE FROM negative_preferences
                WHERE user_id = ?
                  AND feature_type = 'genre'
                  AND feature_name = ?
            """, (user_id, found_genre.lower()))

            conn.commit()
            conn.close()

            return jsonify({
                "reply": f"✅ I will recommend {found_genre} books again."
            })

        return jsonify({
            "reply": "Which genre would you like to re-enable?"
        })

    # ------------------- Extract preferences -------------------

    prefs = extract_preferences(message)

    sentiment = prefs.get("sentiment", "neutral")
    genres = prefs.get("genres", [])
    keywords = prefs.get("keywords", [])

    # ------------------- NEGATIVE MESSAGE -------------------

    if sentiment == "negative":

        conn = get_books_db()
        cursor = conn.cursor()

        # Remove positive genre scores
        for genre in genres:

            cursor.execute("""
                DELETE FROM positive_preferences
                WHERE user_id = ?
                  AND feature_type = 'genre'
                  AND feature_name = ?
            """, (user_id, genre.lower()))

            # Add negative preference
            cursor.execute("""
                INSERT INTO negative_preferences
                (user_id, feature_type, feature_name, count)
                VALUES (?, 'genre', ?, 2)

                ON CONFLICT(user_id, feature_type, feature_name)
                DO UPDATE SET count = 2
            """, (user_id, genre.lower()))

        # Remove positive keyword scores
        for kw in keywords[:5]:

            cursor.execute("""
                DELETE FROM positive_preferences
                WHERE user_id = ?
                  AND feature_type = 'keyword'
                  AND feature_name = ?
            """, (user_id, kw.lower()))

            cursor.execute("""
                INSERT INTO negative_preferences
                (user_id, feature_type, feature_name, count)
                VALUES (?, 'keyword', ?, 2)

                ON CONFLICT(user_id, feature_type, feature_name)
                DO UPDATE SET count = 2
            """, (user_id, kw.lower()))

        conn.commit()
        conn.close()

        if genres:
            reply = (
                f"✅ I will avoid recommending "
                f"{', '.join(genres)} books."
            )

        elif keywords:
            reply = (
                f"✅ I will avoid themes like "
                f"{', '.join(keywords[:3])}."
            )

        else:
            reply = "✅ I'll remember that preference."

        return jsonify({"reply": reply})

    # ------------------- POSITIVE / NEUTRAL -------------------

    conn = get_books_db()

    conn.execute("""
        INSERT INTO search_history (user_id, query)
        VALUES (?, ?)
    """, (user_id, message))

    conn.commit()
    conn.close()

    rebuild_user_preferences(user_id)

    if genres or keywords:
        # If user says they like a genre now, remove old dislike
        conn = get_books_db()
        cursor = conn.cursor()
        for genre in genres:
            cursor.execute("""
                DELETE FROM negative_preferences
                WHERE user_id = ?
                AND feature_type = 'genre'
                AND feature_name = ?
            """, (user_id, genre.lower()))

        conn.commit()
        conn.close()
        matched_books = search_books_by_features(
            genres,
            keywords,
            user_id=user_id,
            limit=5
        )

        if matched_books:

            reply = "Here are some books you might like:\n"

            for i, book in enumerate(matched_books, 1):

                raw_genre = book["genre"]

                if ";" in raw_genre:
                    display_genre = raw_genre.split(";")[0].strip()

                elif "," in raw_genre:
                    display_genre = raw_genre.split(",")[0].strip()

                else:
                    display_genre = raw_genre[:40]

                reply += (
                    f"{i}. *{book['title']}* "
                    f"by {book['author']} "
                    f"(Genre: {display_genre}, "
                    f"Rating: {book['rating']})\n"
                )

        else:

            reply = (
                "Sorry, I couldn't find matching books."
            )

    else:

        reply = (
            "Tell me what kind of books you like."
        )

    return jsonify({"reply": reply})


@app.route("/recommendations", methods=["GET"])
def recommendations():

    user_id = request.args.get("user_id")

    if not user_id:
        return jsonify({"error": "Missing user_id"}), 400

    recs = get_recommendations(user_id)

    return jsonify(recs)


# ------------------- Recommendation Engine -------------------

def get_recommendations(user_id, top_n=5):

    try:

        conn = get_books_db()
        cursor = conn.cursor()

        # ------------------- Disliked genres -------------------

        cursor.execute("""
            SELECT feature_name
            FROM negative_preferences
            WHERE user_id = ?
              AND feature_type = 'genre'
        """, (user_id,))

        disliked = [
            row[0].lower()
            for row in cursor.fetchall()
        ]

        # ------------------- Genre exclusion SQL -------------------

        if disliked:

            like_conditions = " OR ".join(
                ["LOWER(g.name) LIKE ?" for _ in disliked]
            )

            exclusion_sql = f"""
                AND b.id NOT IN (
                    SELECT bg.book_id
                    FROM book_genres bg
                    JOIN genres g
                    ON bg.genre_id = g.id
                    WHERE {like_conditions}
                )
            """

        else:

            exclusion_sql = ""

        # ------------------- Get books -------------------

        query = f"""
            SELECT b.id,
                   b.title,
                   b.rating,
                   GROUP_CONCAT(DISTINCT a.name) AS authors,
                   GROUP_CONCAT(DISTINCT g.name) AS genres

            FROM books b

            LEFT JOIN book_authors ba
            ON b.id = ba.book_id

            LEFT JOIN authors a
            ON ba.author_id = a.id

            LEFT JOIN book_genres bg
            ON b.id = bg.book_id

            LEFT JOIN genres g
            ON bg.genre_id = g.id

            WHERE 1=1
            {exclusion_sql}

            GROUP BY b.id
        """

        if disliked:
            cursor.execute(
                query,
                [f"%{d}%" for d in disliked]
            )
        else:
            cursor.execute(query)

        all_books = cursor.fetchall()
        # ------------------- Exclude already rated/saved -------------------

        cursor.execute("""
            SELECT DISTINCT book_id
            FROM interactions
            WHERE user_id = ?
              AND interaction_type IN ('rating', 'save')
        """, (user_id,))

        excluded = {row[0] for row in cursor.fetchall()}

        # ------------------- Get preferences -------------------

        cursor.execute("""
            SELECT feature_type, feature_name, count
            FROM positive_preferences
            WHERE user_id = ?
        """, (user_id,))

        pos = cursor.fetchall()

        cursor.execute("""
            SELECT feature_type, feature_name, count
            FROM negative_preferences
            WHERE user_id = ?
        """, (user_id,))

        neg = cursor.fetchall()

        # ------------------- Fallback -------------------

        if not pos and not neg and not disliked:

            candidates = [
                b for b in all_books
                if b[0] not in excluded
            ][:top_n]

            recommendations = []

            for b in candidates:
                recommendations.append({
                    "id": b[0],
                    "title": b[1],
                    "author": b[3] or "Unknown",
                    "genre": b[4] or "N/A",
                    "rating": float(b[2] or 0),
                    "similarity": 0.0,
                    "reason": "Popular pick"
                })

            conn.close()
            return recommendations

        # ------------------- Score books -------------------

        scores = []

        for book in all_books:

            bid, title, rating, authors_str, genres_str = book

            if bid in excluded:
                continue

            author_set = (
                set(a.strip().lower() for a in authors_str.split(","))
                if authors_str else set()
            )

            genre_set = (
                set(g.strip().lower() for g in genres_str.split(","))
                if genres_str else set()
            )

            title_lower = (title or "").lower()
            author_text = (authors_str or "").lower()
            genre_text = (genres_str or "").lower()

            score = 0.0

            # Positive score
            for ftype, fname, cnt in pos:

                fname_lower = fname.lower()

                if ftype == "genre" and fname_lower in genre_set:
                    score += cnt * 1.0

                elif ftype == "author" and fname_lower in author_set:
                    score += cnt * 1.5

                elif ftype == "title" and fname_lower == title_lower:
                    score += cnt * 2.0

                elif ftype == "keyword" and (
                    fname_lower in title_lower
                    or fname_lower in author_text
                    or fname_lower in genre_text
                ):
                    score += cnt * 0.8

            # Negative score
            for ftype, fname, cnt in neg:

                fname_lower = fname.lower()

                if ftype == "genre" and fname_lower in genre_text:
                    score -= cnt * 3.0

                elif ftype == "author" and fname_lower in author_set:
                    score -= cnt * 1.5

                elif ftype == "title" and fname_lower == title_lower:
                    score -= cnt * 2.0

                elif ftype == "keyword" and (
                    fname_lower in title_lower
                    or fname_lower in author_text
                    or fname_lower in genre_text
                ):
                    score -= cnt * 0.8

            scores.append((
                bid,
                title,
                rating,
                authors_str,
                genres_str,
                score
            ))

        # ------------------- Sort recommendations -------------------

        scores.sort(
            key=lambda x: x[5],
            reverse=True
        )

        top = scores[:top_n]

        recommendations = []

        for bid, title, rating, authors_str, genres_str, score in top:

            if score > 0:
                reason = "Matches your likes"
            elif score < 0:
                reason = "Lower due to dislikes"
            else:
                reason = "Neutral"

            recommendations.append({
                "id": bid,
                "title": title,
                "author": authors_str or "Unknown",
                "genre": genres_str or "N/A",
                "rating": float(rating or 0),
                "similarity": score,
                "reason": reason
            })

        conn.close()
        return recommendations

    except Exception:
        print("Error in get_recommendations:")
        print(traceback.format_exc())
        return []


# ------------------- Search Books By Features -------------------

def search_books_by_features(genres, keywords, user_id=None, limit=5):

    conn = get_books_db()
    cursor = conn.cursor()

    # Get disliked genres first
    disliked = []

    if user_id:
        cursor.execute("""
            SELECT feature_name
            FROM negative_preferences
            WHERE user_id = ?
              AND feature_type = 'genre'
        """, (user_id,))

        disliked = [
            row[0].lower()
            for row in cursor.fetchall()
        ]

    cursor.execute("""
        SELECT b.id,
               b.title,
               b.rating,
               GROUP_CONCAT(DISTINCT a.name) AS authors,
               GROUP_CONCAT(DISTINCT g.name) AS genres

        FROM books b

        LEFT JOIN book_authors ba
        ON b.id = ba.book_id

        LEFT JOIN authors a
        ON ba.author_id = a.id

        LEFT JOIN book_genres bg
        ON b.id = bg.book_id

        LEFT JOIN genres g
        ON bg.genre_id = g.id

        GROUP BY b.id
    """)

    all_books = cursor.fetchall()

    excluded_ids = set()

    if user_id:

        cursor.execute("""
            SELECT DISTINCT book_id
            FROM interactions
            WHERE user_id = ?
              AND interaction_type IN ('rating', 'save')
        """, (user_id,))

        excluded_ids = {
            row[0]
            for row in cursor.fetchall()
        }

    genres_lower = [
        g.lower()
        for g in genres
        if g
    ]

    keywords_lower = [
        k.lower()
        for k in keywords
        if k
    ]

    results = []

    for book in all_books:

        bid, title, rating, authors_str, genres_str = book

        if bid in excluded_ids:
            continue

        genre_text = (genres_str or "").lower()

        # Hard skip disliked genres
        if any(d in genre_text for d in disliked):
            continue

        author_set = (
            set(a.strip().lower() for a in authors_str.split(","))
            if authors_str else set()
        )

        genre_set = (
            set(g.strip().lower() for g in genres_str.split(","))
            if genres_str else set()
        )

        title_lower = (title or "").lower()

        score = 0.0

        for g in genres_lower:
            if g in genre_text:
                score += 1.0

        for kw in keywords_lower:
            if (
                kw in title_lower
                or kw in author_set
                or kw in genre_text
            ):
                score += 0.8

        for kw in keywords_lower:
            if kw in author_set:
                score += 0.5

        if score > 0:
            results.append((
                score,
                bid,
                title,
                rating,
                authors_str,
                genres_str
            ))

    results.sort(
        key=lambda x: x[0],
        reverse=True
    )

    top = results[:limit]

    books = []

    for score, bid, title, rating, authors_str, genres_str in top:

        books.append({
            "id": bid,
            "title": title,
            "author": authors_str or "Unknown",
            "genre": genres_str or "N/A",
            "rating": float(rating or 0),
            "score": score
        })

    conn.close()
    return books
    
def save_chat_message(user_id, sender, message):
    conn = get_books_db()
    conn.execute("""
        INSERT INTO chat_history (user_id, sender, message)
        VALUES (?, ?, ?)
    """, (user_id, sender, message))
    conn.commit()
    conn.close()

if __name__ == "__main__":
    app.run(
        debug=True,
        host="0.0.0.0",
        port=5000
    )

