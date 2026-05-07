import spacy

nlp = spacy.load("en_core_web_sm")

GENRE_KEYWORDS = {
    "fantasy": ["fantasy", "magic", "dragon", "dragons", "wizard", "wizards", "sword", "mythical"],
    "science fiction": ["sci-fi", "science fiction", "space", "alien", "aliens", "robot", "robots", "future"],
    "mystery": ["mystery", "detective", "murder", "crime", "whodunit"],
    "thriller": ["thriller", "suspense", "twist", "tense"],
    "romance": ["romance", "love", "relationship", "relationships"],
    "historical": ["historical", "history", "period", "past"],
    "adventure": ["adventure", "quest", "journey", "exploration"],
    "horror": ["horror", "scary", "ghost", "ghosts", "dark"],
    "young adult": ["young adult", "ya", "teen", "teenage"],
    "dystopian": ["dystopian", "apocalypse", "post-apocalyptic", "survival"]
}

POSITIVE_WORDS = {
    "like", "love", "enjoy", "prefer", "want", "interested", "favorite"
}

NEGATIVE_WORDS = {
    "dislike", "hate", "avoid", "boring", "don't like", "do not like"
}


def extract_preferences(message):
    """
    Extracts genres and keywords from the user's message.
    Returns a dictionary with:
    {
        "genres": [...],
        "keywords": [...],
        "sentiment": "positive" | "negative" | "neutral"
    }
    """
    message_lower = message.lower()
    doc = nlp(message_lower)

    found_genres = []
    for genre, keywords in GENRE_KEYWORDS.items():
        if any(kw in message_lower for kw in keywords):
            found_genres.append(genre)

    found_keywords = []
    for chunk in doc.noun_chunks:
        phrase = chunk.text.strip().lower()
        if len(phrase) > 2 and phrase not in found_keywords:
            found_keywords.append(phrase)

    # also add useful single nouns/adjectives
    for token in doc:
        if token.pos_ in ["NOUN", "PROPN", "ADJ"] and not token.is_stop:
            word = token.text.strip().lower()
            if len(word) > 2 and word not in found_keywords:
                found_keywords.append(word)

    sentiment = "neutral"

    if any(word in message_lower for word in NEGATIVE_WORDS):
        sentiment = "negative"
    elif any(word in message_lower for word in POSITIVE_WORDS):
        sentiment = "positive"

    return {
        "genres": list(set(found_genres)),
        "keywords": found_keywords[:8],
        "sentiment": sentiment
    }


def generate_chatbot_reply(message, preferences):
    """
    Creates a more natural chatbot response based on extracted preferences.
    """
    genres = preferences.get("genres", [])
    keywords = preferences.get("keywords", [])
    sentiment = preferences.get("sentiment", "neutral")

    message_lower = message.lower()

    # Greeting
    if any(word in message_lower for word in ["hi", "hello", "hey"]):
        return "Hi! Tell me what kinds of books you enjoy, and I’ll help refine your recommendations."

    # User asks for explanation
    if "why" in message_lower and "recommend" in message_lower:
        return "I recommend books by comparing your saved books, ratings, and chat preferences such as genres, authors, and themes."

    # User asks for help
    if "help" in message_lower:
        return (
            "You can tell me things like: 'I like fantasy and dragons', "
            "'I want mystery books', or 'I do not like romance.'"
        )

    # Positive preference response
    if sentiment == "positive":
        parts = []

        if genres:
            parts.append(f"I'll look for more {', '.join(genres)} books")

        if keywords:
            useful_keywords = [k for k in keywords if k not in genres][:3]
            if useful_keywords:
                parts.append(f"with themes like {', '.join(useful_keywords)}")

        if parts:
            return ". ".join(parts) + "."
        return "Got it! I’ll use that to improve your recommendations."

    # Negative preference response
    if sentiment == "negative":
        parts = []

        if genres:
            parts.append(f"I'll avoid recommending too many {', '.join(genres)} books")

        if keywords:
            useful_keywords = [k for k in keywords if k not in genres][:3]
            if useful_keywords:
                parts.append(f"and reduce themes like {', '.join(useful_keywords)}")

        if parts:
            return ". ".join(parts) + "."
        return "Got it! I’ll avoid those preferences in future recommendations."

    # Neutral but still has extracted preferences
    if genres or keywords:
        parts = []

        if genres:
            parts.append(f"I noticed you're interested in {', '.join(genres)}")

        useful_keywords = [k for k in keywords if k not in genres][:3]
        if useful_keywords:
            parts.append(f"and themes like {', '.join(useful_keywords)}")

        if parts:
            return ". ".join(parts) + ". I'll update your recommendations."
        return "Thanks! I’ve updated your preferences."

    # Fallback
    return "Tell me more about what kinds of books you like, such as genres, themes, or authors."