"""Post-processing: convert Church Slavonic forms to modern Russian.

Applied after OCR/translation and canonical lookup to ensure consistent
modern Russian output. Handles the ~40% of pages that canonical lookup
doesn't match.
"""

import re
import logging

logger = logging.getLogger(__name__)

# Church Slavonic → Modern Russian word replacements
# Ordered: longer patterns first to avoid partial matches
WORD_REPLACEMENTS = [
    # Verb forms
    (r'\bглаголет\b', 'говорит'),
    (r'\bглаголем\b', 'говорим'),
    (r'\bглаголя\b', 'говоря'),
    (r'\bглаголати\b', 'говорить'),
    (r'\bрече\b', 'сказал'),
    (r'\bведати\b', 'знать'),
    (r'\bсотвори\b', 'сотвори'),  # keep liturgical
    (r'\bпомози\b', 'помоги'),
    (r'\bдаждь\b', 'дай'),
    (r'\bподаждь\b', 'подай'),
    (r'\bвоздаждь\b', 'воздай'),
    (r'\bпосли\b', 'пошли'),
    (r'\bнаставь\b', 'наставь'),  # already modern
    (r'\bотверзи\b', 'открой'),
    # "еси" only when standalone (not part of other words)
    (r'\bеси\b', 'есть'),
    # Pronouns
    (r'\b[Мм]я\b', lambda m: 'Меня' if m.group()[0].isupper() else 'меня'),
    (r'\b[Мм]и\b(?!\w)', lambda m: 'Мне' if m.group()[0].isupper() else 'мне'),
    (r'\b[Тт]я\b', lambda m: 'Тебя' if m.group()[0].isupper() else 'тебя'),
    (r'\b[Тт]и\b(?!\w)', lambda m: 'Тебе' if m.group()[0].isupper() else 'тебе'),
    # Conjunctions / particles
    (r'\bяже\b', 'которые'),
    (r'\bиже\b', 'который'),
    (r'\bяко\b', 'ибо'),
    (r'\bаще\b', 'если'),
    (r'\bубо\b', 'же'),
    (r'\bзане\b', 'ибо'),
    (r'\bпонеже\b', 'потому что'),
    (r'\bсице\b', 'так'),
    (r'\bтако\b', 'так'),
    (r'\bкако\b', 'как'),
    (r'\bвкупе\b', 'вместе'),
    # Adverbs / prepositions
    (r'\bидеже\b', 'где'),
    (r'\bотнюдуже\b', 'откуда'),
    (r'\bдоколе\b', 'доколе'),  # keep
    (r'\bприсно\b', 'всегда'),
    (r'\bвыну\b', 'всегда'),
    (r'\bнесть\b', 'нет'),
    # Adjective endings
    (r'(\w)аго\b', r'\1ого'),  # святаго → святого
    (r'(\w)яго\b', r'\1его'),  # великаго → великого (approximation)
    # Noun endings
    (r'\bград\b', 'город'),
    # "стани" → "стань"
    (r'\bстани\b', 'стань'),
]

# Patterns to NOT touch (inside [rubric] tags, liturgical formulas)
PRESERVE_PATTERNS = [
    r'\[rubric\].*?\[/rubric\]',
    r'во веки веков',
    r'ныне и присно',
    r'Слава Отцу и Сыну',
]


def modernize_text(text: str) -> str:
    """Convert Church Slavonic forms to modern Russian.

    Preserves [rubric] tags and well-known liturgical formulas.
    """
    if not text or len(text) < 10:
        return text

    # Extract and protect rubric tags and formulas
    protected = {}
    counter = [0]

    def protect(match):
        key = f'\x00PROTECT{counter[0]}\x00'
        protected[key] = match.group(0)
        counter[0] += 1
        return key

    result = text
    for pattern in PRESERVE_PATTERNS:
        result = re.sub(pattern, protect, result)

    # Apply replacements
    for pattern, replacement in WORD_REPLACEMENTS:
        if callable(replacement):
            result = re.sub(pattern, replacement, result)
        else:
            result = re.sub(pattern, replacement, result)

    # Restore protected sections
    for key, original in protected.items():
        result = result.replace(key, original)

    # Strip U+FFFD replacement characters
    result = result.replace('\ufffd', '')

    return result


def modernize_dir(format2_dir: str, total_pages: int) -> int:
    """Apply modernization to all format2 files in a directory.

    Returns number of pages modified.
    """
    import os

    modified = 0
    for page_num in range(1, total_pages + 1):
        fpath = os.path.join(format2_dir, f"page_{page_num:04d}.txt")
        if not os.path.exists(fpath):
            continue

        with open(fpath, 'r', encoding='utf-8') as f:
            original = f.read()

        modernized = modernize_text(original)

        if modernized != original:
            with open(fpath, 'w', encoding='utf-8') as f:
                f.write(modernized)
            modified += 1

    logger.info(f"Modernized {modified}/{total_pages} pages")
    return modified
