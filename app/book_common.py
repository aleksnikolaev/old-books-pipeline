"""Shared utilities for Church Slavonic book processing.

Single source of truth for meta-filtering, section detection,
rubric (red text) detection, and rubric tag processing.

Adapted from /project/old-books/book_common.py — parameterized for pipeline use.
"""

import re
import html as html_mod

# ---------------------------------------------------------------------------
# Meta-line patterns (OCR artifacts, not book content)
# ---------------------------------------------------------------------------
META_PATTERNS = [
    r'^\[NO TEXT\]$',
    r'^\[Страница\s',
    r'^\[Далее на странице\s',
    r'^\[рукопись\]',
    r'^СТРАНИЦА\s+\d+',
    r'^\d+\s*\[номер страницы\]',
]

# ---------------------------------------------------------------------------
# Section starts (chapter headings — red, bold, centered)
# ---------------------------------------------------------------------------
SECTION_STARTS = [
    # Horologion (Часослов) — daily cycle
    'Начало вечерни', 'Начало утрени', 'Начало повечерия',
    'Начало Часов', 'Начало полунощницы', 'Начало повечерницы',
    'Полунощница повседневная', 'Полунощница воскресная', 'Полунощница воскресна',
    'Час первый', 'Час третий', 'Час шестой', 'Час девятый',
    'Часъ первый', 'Часъ третій', 'Часъ шестой', 'Часъ девятый',
    'Великое повечерие', 'Малое повечерие',
    'Великое повечеріе', 'Малое повечеріе',
    'Начало повечерницы',
    # Calendar (месяцеслов)
    'Соборник', 'Месяц ',
    # Canonicon (Каноник) — canons
    'Канон ко ', 'Канон к ', 'Канон об ', 'Канон за ',
    'Канон на ', 'Канон при ',
    'Канон Пресвятой', 'Канон Честному', 'Канон Всемилостивому',
    'Канон Преображению', 'Канон Успению', 'Канон Покрову',
    'Канон Рождеству', 'Канон Вознесению',
    'Канон великомученику', 'Канон священномученику',
    'Канон преподобному', 'Канон святому', 'Канон святителю',
    'Канон бессребреникам', 'Канон князю',
    'Канон иконе', 'Канон Нерукотворенному',
    'Канон молебный', 'Канон покаянный',
    'Акафист ',
    'Служба и канон',
    'Правило ко Святому Причащению',
    # General
    'Молитва ', 'Молитвы ',
]

# ---------------------------------------------------------------------------
# Red text: whole-line patterns (liturgical rubrics)
# ---------------------------------------------------------------------------
RED_PATTERNS = [
    # Horologion
    r'^Начало\s+(вечерни|утрени|повечерия|полунощницы)',
    r'^Полунощница\s',
    r'^Час[ъ]?\s+(первый|третий|шестой|девятый)',
    r'^(Великое повечерие|Малое повечерие)',
    r'^Псалом[ъ]?\s+\d+',
    r'^(Священник|Иерей|Диакон)\s*[:.:]',
    r'^(Слава|Слава и ныне|И ныне)[.\s]*$',
    r'^(Слава, и ныне)[.\s]*$',
    r'^Аллилуия',
    r'^Трижды[.\s]*$',
    r'^(Поем|Читаем|Глаголем)\s',
    r'.*имеет\s+(дней|часов)',
    r'^(Водных|Дневных|Ночных)\s+часов',
    r'^а\s+если\s+високос',
    # Canonicon — structural labels (red in original)
    r'^Канон[ъ]?\s',
    r'^Песнь\s+\d+',
    r'^Ирмос[.\s:]+',
    r'^Тропарь[,.\s:]+',
    r'^Кондак[,.\s:]+',
    r'^Икос[,.\s:]+',
    r'^Седален[,.\s:]+',
    r'^Светилен[,.\s:]+',
    r'^Богородичен[,.\s:]+',
    r'^Троичен[,.\s:]+',
    r'^Припев[.\s:]+',
    r'^По\s+\d+-[йяе]\s+песни',
    r'^Акафист\s',
    r'^[Гг]лас\s+\d+',
    r'^Молитва[.\s:]*$',
    r'^Правило\s',
    r'^Оглавление[.\s]*$',
]

# ---------------------------------------------------------------------------
# Red text: inline phrases (within normal black lines)
# ---------------------------------------------------------------------------
RED_INLINE = [
    'Святой Боже, Святой Крепкий, Святой Безсмертный, помилуй нас',
    'Святый Боже, Святый Крепкий, Святый Безсмертный, помилуй нас',
    'Слава Отцу и Сыну и Святому Духу',
    'и ныне и всегда и во веки веков',
    'и ныне и присно и во веки веков',
    'Пресвятая Троица, помилуй нас',
    'Господи, помилуй',
    'Придите, поклонимся',
    'Приидите, поклонимся',
]


# ===== Filtering =====

def is_meta_line(line):
    """Check if line is an OCR meta-marker (not actual book content)."""
    stripped = line.strip()
    if not stripped:
        return False
    for pat in META_PATTERNS:
        if re.match(pat, stripped):
            return True
    return False


def filter_meta_lines(text):
    """Remove meta-marker lines and everything after manuscript annotations."""
    lines = text.split('\n')
    cleaned = []
    for l in lines:
        if l.strip().startswith('[Далее на странице'):
            break
        if not is_meta_line(l):
            cleaned.append(l)
    return '\n'.join(cleaned).strip()


# ===== Detection =====

def is_month_header(line):
    """Check if line is a calendar month header."""
    stripped = line.strip()
    if re.match(r'^Месяц\s+.*имеет\s+дн', stripped, re.IGNORECASE):
        return True
    if re.match(r'^Месяц\s+сей\s+имеет', stripped, re.IGNORECASE):
        return True
    return False


def is_section_start(line):
    """Check if line is a chapter/section heading."""
    stripped = line.strip().rstrip('.')
    for s in SECTION_STARTS:
        if stripped.lower().startswith(s.lower()):
            return True
    return False


def is_red_line(line):
    """Check if entire line should be red (liturgical rubric)."""
    stripped = line.strip()
    for pat in RED_PATTERNS:
        if re.match(pat, stripped, re.IGNORECASE):
            return True
    return False


def is_table_line(line):
    """Check if line looks like a table, numbered list, or letter sequence."""
    if not line:
        return False
    if line[0].isdigit() or line.startswith('*') or '|' in line:
        return True
    parts = line.split()
    if len(parts) >= 3 and all(len(p) <= 2 for p in parts):
        return True
    return False


def strip_rubric_tags(text):
    """Remove [rubric]/[рубрика] tag markers, return plain text."""
    return re.sub(r'\[/?(?:rubric|рубрика)\]', '', text)


# ===== HTML helpers =====

def process_rubric_tags_html(line):
    """Convert [rubric]/[рубрика] tags to red spans, escape the rest for HTML."""
    parts = re.split(r'(\[(?:rubric|рубрика)\].*?\[/(?:rubric|рубрика)\])', line, flags=re.DOTALL)
    result = []
    for part in parts:
        m = re.match(r'\[(?:rubric|рубрика)\](.*?)\[/(?:rubric|рубрика)\]', part, re.DOTALL)
        if m:
            inner = html_mod.escape(m.group(1))
            result.append(f'<span class="red">{inner}</span>')
        else:
            result.append(html_mod.escape(part))
    return ''.join(result)


def apply_red_inline_html(line_html):
    """Wrap known liturgical phrases in red spans (operates on already-escaped HTML)."""
    for phrase in RED_INLINE:
        escaped = html_mod.escape(phrase)
        if escaped in line_html and f'class="red">{escaped}' not in line_html:
            line_html = line_html.replace(escaped, f'<span class="red">{escaped}</span>')
    return line_html
