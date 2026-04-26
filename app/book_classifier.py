"""Auto-detect liturgical book type from OCR'd first pages.

Classifies into: horologion, canonicon, psalter, menaion, octoechos,
trebnik, sluzhebnik, general (unknown).

Detection uses text from the first N pages (title page, TOC, first content).
"""

import os
import re
from enum import Enum


class BookType(str, Enum):
    HOROLOGION = "horologion"    # Часослов
    CANONICON = "canonicon"       # Каноник
    PSALTER = "psalter"           # Псалтирь
    MENAION = "menaion"           # Минея
    OCTOECHOS = "octoechos"      # Октоих
    TREBNIK = "trebnik"           # Требник
    SLUZHEBNIK = "sluzhebnik"    # Служебник
    GENERAL = "general"           # Неопределённый тип


# Detection patterns: (regex, book_type, weight)
# Higher weight = stronger signal
TITLE_PATTERNS = [
    (r'Часослов', BookType.HOROLOGION, 10),
    (r'Каноник', BookType.CANONICON, 10),
    (r'Псалтирь|Псалтир', BookType.PSALTER, 10),
    (r'Минея|Мине[яи]', BookType.MENAION, 10),
    (r'Октоих|Октои', BookType.OCTOECHOS, 10),
    (r'Требник', BookType.TREBNIK, 10),
    (r'Служебник', BookType.SLUZHEBNIK, 10),
]

CONTENT_PATTERNS = [
    # Horologion (Часослов) — daily cycle services
    (r'Начало\s+вечерни', BookType.HOROLOGION, 3),
    (r'Начало\s+утрени', BookType.HOROLOGION, 3),
    (r'Начало\s+повечерия', BookType.HOROLOGION, 3),
    (r'Полунощница', BookType.HOROLOGION, 2),
    (r'Час\s+(первый|третий|шестой|девятый)', BookType.HOROLOGION, 3),
    (r'Повечерие', BookType.HOROLOGION, 3),
    (r'на\s+сон\s+грядущим', BookType.HOROLOGION, 3),

    # Canonicon (Каноник) — collection of canons
    (r'Канон\s+к[оеа]\s', BookType.CANONICON, 3),
    (r'Канон\s+(Пресвятой|Честному|Всемилостивому|Преображению|Успению|Покрову)', BookType.CANONICON, 3),
    (r'Канон\s+(ко\s+Святому|преподобн|великомучени|священномучени|бессребрени)', BookType.CANONICON, 3),
    (r'Канон\s+(об\s+усопших|при\s+нашествии|за\s+болящего|на\s+исход)', BookType.CANONICON, 3),
    (r'Канон\s+Ангел[уа]', BookType.CANONICON, 3),
    (r'Канон\s+.*[Лл]ист\s+\d+', BookType.CANONICON, 5),  # "Канон... Лист 42"
    (r'Акафист', BookType.CANONICON, 2),
    (r'Песнь\s+\d', BookType.CANONICON, 1),
    (r'Ирмос', BookType.CANONICON, 1),

    # Psalter (Псалтирь) — 150 psalms
    (r'Кафизма\s+\d', BookType.PSALTER, 5),
    (r'Псалом\s+\d{1,3}', BookType.PSALTER, 1),

    # Menaion (Минея) — saints by month
    (r'Месяц\s+\w+\s+имеет\s+дн', BookType.MENAION, 5),
    (r'Месяцеслов', BookType.MENAION, 5),

    # Octoechos (Октоих) — 8 tones
    (r'Глас\s+\d', BookType.OCTOECHOS, 1),

    # Trebnik — occasional services
    (r'Чин\s+(крещения|венчания|погребения|елеосвящения)', BookType.TREBNIK, 5),
    (r'Молебное\s+пение', BookType.TREBNIK, 3),
    (r'Панихида', BookType.TREBNIK, 3),

    # Sluzhebnik — divine liturgy
    (r'Божественная\s+литургия', BookType.SLUZHEBNIK, 5),
    (r'Проскомидия', BookType.SLUZHEBNIK, 3),
    (r'Литургия\s+.*Златоуст', BookType.SLUZHEBNIK, 5),
]


BOOK_TYPE_LABELS = {
    BookType.HOROLOGION: "Часослов (Book of Hours)",
    BookType.CANONICON: "Каноник (Canon Collection)",
    BookType.PSALTER: "Псалтирь (Psalter)",
    BookType.MENAION: "Минея (Menaion)",
    BookType.OCTOECHOS: "Октоих (Octoechos)",
    BookType.TREBNIK: "Требник (Euchologion)",
    BookType.SLUZHEBNIK: "Служебник (Service Book)",
    BookType.GENERAL: "Богослужебная книга (Liturgical Book)",
}


def classify_book(pages_text: list[str]) -> tuple[BookType, dict[str, int]]:
    """Classify book type from first N pages of OCR text.

    Args:
        pages_text: List of text strings from first pages (typically 3-5).

    Returns:
        (book_type, scores_dict) where scores_dict shows all type scores.
    """
    combined = '\n'.join(pages_text)
    scores: dict[str, int] = {t.value: 0 for t in BookType if t != BookType.GENERAL}

    # Check title patterns (strongest signal)
    for pattern, btype, weight in TITLE_PATTERNS:
        if re.search(pattern, combined, re.IGNORECASE):
            scores[btype.value] += weight

    # Check content patterns
    for pattern, btype, weight in CONTENT_PATTERNS:
        matches = re.findall(pattern, combined, re.IGNORECASE)
        scores[btype.value] += weight * len(matches)

    # Find winner
    if not any(scores.values()):
        return BookType.GENERAL, scores

    best_type = max(scores, key=lambda k: scores[k])
    if scores[best_type] < 3:
        return BookType.GENERAL, scores

    return BookType(best_type), scores


def classify_book_from_dir(format2_dir: str, total_pages: int, sample_pages: int = 5) -> BookType:
    """Classify book type from format2 text files.

    Reads first `sample_pages` pages from format2_dir.
    """
    pages_text = []
    for i in range(1, min(total_pages + 1, sample_pages + 1)):
        fpath = os.path.join(format2_dir, f"page_{i:04d}.txt")
        if os.path.exists(fpath):
            with open(fpath, 'r', encoding='utf-8') as f:
                pages_text.append(f.read())

    book_type, scores = classify_book(pages_text)
    return book_type


def get_prompt_for_book_type(book_type: BookType) -> str:
    """Load the appropriate OCR prompt for this book type."""
    prompts_dir = os.path.join(os.path.dirname(__file__), "prompts")

    # Type-specific prompt if exists
    specific = os.path.join(prompts_dir, f"ocr_vision_{book_type.value}.md")
    if os.path.exists(specific):
        with open(specific, 'r', encoding='utf-8') as f:
            return f.read()

    # Fallback to generic
    generic = os.path.join(prompts_dir, "ocr_vision.md")
    with open(generic, 'r', encoding='utf-8') as f:
        return f.read()


def get_translate_prompt_for_book_type(book_type: BookType) -> str:
    """Load the appropriate translation prompt for this book type."""
    prompts_dir = os.path.join(os.path.dirname(__file__), "prompts")

    specific = os.path.join(prompts_dir, f"translate_{book_type.value}.md")
    if os.path.exists(specific):
        with open(specific, 'r', encoding='utf-8') as f:
            return f.read()

    generic = os.path.join(prompts_dir, "translate.md")
    with open(generic, 'r', encoding='utf-8') as f:
        return f.read()
