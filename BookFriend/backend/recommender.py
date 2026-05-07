import sqlite3
import pandas as pd

def get_recommendations(user_id, books_db="books.db", top_n=5):
    conn = sqlite3.connect(books_db)

    # Load all books
    books_df = pd.read_sql_query("SELECT id, title, author, genre, rating FROM books", conn)
    if books_df.empty:
        conn.close()
        return []

    # Load positive and negative preferences
    pos_df = pd.read_sql_query(
        "SELECT feature_type, feature_name, count FROM positive_preferences WHERE user_id = ?",
        conn, params=(user_id,)
    )
    neg_df = pd.read_sql_query(
        "SELECT feature_type, feature_name, count FROM negative_preferences WHERE user_id = ?",
        conn, params=(user_id,)
    )

    # If no preferences at all, return first few books as fallback
    if pos_df.empty and neg_df.empty:
        sample = books_df.head(top_n).to_dict('records')
        for book in sample:
            book['reason'] = "Popular pick"
            # Ensure rating is float
            book['rating'] = float(book['rating']) if book['rating'] is not None else 0.0
        conn.close()
        return sample

    # Calculate net score for each book
    scores = {}
    for _, book in books_df.iterrows():
        score = 0.0
        # Positive contributions
        for _, row in pos_df.iterrows():
            ftype = row['feature_type']
            fname = row['feature_name']
            count = row['count']
            if ftype == 'genre' and fname == (book['genre'] or '').lower():
                score += count * 1.0
            elif ftype == 'author' and fname == (book['author'] or '').lower():
                score += count * 1.5
            elif ftype == 'title' and fname == (book['title'] or '').lower():
                score += count * 2.0
            elif ftype == 'keyword' and fname in (book['title'] + ' ' + book['author']).lower():
                score += count * 0.8
        # Negative contributions
        for _, row in neg_df.iterrows():
            ftype = row['feature_type']
            fname = row['feature_name']
            count = row['count']
            if ftype == 'genre' and fname == (book['genre'] or '').lower():
                score -= count * 1.0
            elif ftype == 'author' and fname == (book['author'] or '').lower():
                score -= count * 1.5
            elif ftype == 'title' and fname == (book['title'] or '').lower():
                score -= count * 2.0
            elif ftype == 'keyword' and fname in (book['title'] + ' ' + book['author']).lower():
                score -= count * 0.8
        scores[book['id']] = score

    # Sort books by score descending
    books_df['score'] = books_df['id'].map(scores)
    sorted_books = books_df.sort_values('score', ascending=False).head(top_n)

    recommendations = []
    for _, book in sorted_books.iterrows():
        score = book['score']
        if score > 0:
            reason = f"Matches your likes (score {score:.1f})"
        elif score < 0:
            reason = "Lower because you disliked similar books"
        else:
            reason = "Neutral recommendation"
        # Rating handling
        try:
            rating_val = float(book['rating']) if book['rating'] is not None else 0.0
        except (ValueError, TypeError):
            rating_val = 0.0
        recommendations.append({
            "id": int(book['id']),
            "title": book['title'],
            "author": book['author'],
            "genre": book['genre'],
            "rating": rating_val,
            "similarity": float(score),
            "reason": reason
        })
    conn.close()
    return recommendations