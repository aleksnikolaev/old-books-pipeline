"""Auto-detect content types in OCR'd pages and extract structured data.

Classifies pages as: prose, calendar, paschal_table, lunar_table, blank.
Extracts structured JSON for non-prose pages without hardcoded page ranges.
"""

import os
import re
import json
import html as html_mod
from typing import Optional


# ============================================================
# Content type detection (heuristic, no hardcoded page ranges)
# ============================================================

class ContentType:
    PROSE = 'prose'
    CALENDAR = 'calendar'
    PASCHAL_TABLE = 'paschal_table'
    FEAST_CALCULATOR = 'feast_calculator'
    LUNAR_TABLE = 'lunar_table'
    BLANK = 'blank'


def classify_page(text: str) -> str:
    """Classify a page's content type from its OCR text."""
    if not text or text.strip() in ('[NO TEXT]', ''):
        return ContentType.BLANK

    stripped = text.strip()

    # Paschal table: "От Адама | Индикт" or years 7xxx with cycle data
    if re.search(r'От\s+Адама.*Индикт', stripped, re.IGNORECASE):
        return ContentType.PASCHAL_TABLE
    if re.search(r'От\s+Адама.*индиктион', stripped, re.IGNORECASE):
        return ContentType.PASCHAL_TABLE
    # Lines starting with 4-digit years (7xxx) followed by numbers
    year_lines = re.findall(r'^\s*\*?\s*7\d{3}\s+\d+\s+\d+', stripped, re.MULTILINE)
    if len(year_lines) >= 5:
        return ContentType.PASCHAL_TABLE

    # Lunar table: "дни/ночи час N, рождение/ущерб"
    lunar_hits = len(re.findall(
        r'(?:дни|ночи|Дни|Ночи)\s+час(?:ов)?\s+\d+[.,]\s*(?:рожд|ущ|Рожд|Ущ)',
        stripped
    ))
    if lunar_hits >= 3:
        return ContentType.LUNAR_TABLE

    # Feast calculator: "Пасха Христова" + "Рождество Христово" + "Мясопуст"
    feast_markers = 0
    for pattern in [r'Пасха.*Христов', r'Рождество.*Христов', r'Мясопуст',
                    r'Масленица', r'Триод[ьи]', r'Евдоки[яй]', r'Петров.*пост']:
        if re.search(pattern, stripped, re.IGNORECASE):
            feast_markers += 1
    if feast_markers >= 3:
        return ContentType.FEAST_CALCULATOR

    # Calendar (месяцеслов): day-saint entries
    # Pattern: numbers 1-31 followed by saint names, or "Месяц X имеет дней"
    if re.search(r'Месяц\s+\w+\s+имеет\s+дн', stripped, re.IGNORECASE):
        return ContentType.CALENDAR
    # Multiple day entries: "1 Святого/Преподобного/Память..."
    day_entries = re.findall(r'^\s*\d{1,2}\s+(?:Свят|Преподоб|Память|Собор|Рождеств|Успен|Воздвиж|Покров|Сретен|Благовещен|Крещен)',
                             stripped, re.MULTILINE | re.IGNORECASE)
    if len(day_entries) >= 5:
        return ContentType.CALENDAR

    return ContentType.PROSE


def classify_all_pages(format2_dir: str, total_pages: int) -> dict[int, str]:
    """Classify all pages, then apply smoothing (isolated pages adopt neighbors' type)."""
    classifications = {}

    for page_num in range(1, total_pages + 1):
        fpath = os.path.join(format2_dir, f"page_{page_num:04d}.txt")
        if not os.path.exists(fpath):
            classifications[page_num] = ContentType.BLANK
            continue
        with open(fpath, 'r', encoding='utf-8') as f:
            text = f.read().strip()
        classifications[page_num] = classify_page(text)

    # Smoothing: if a page is surrounded by same type, adopt that type
    # (handles OCR quality variations within a section)
    pages = sorted(classifications.keys())
    for i in range(1, len(pages) - 1):
        p = pages[i]
        prev_type = classifications[pages[i-1]]
        next_type = classifications[pages[i+1]]
        curr_type = classifications[p]

        # If current is prose but neighbors are same non-prose type, adopt
        if curr_type == ContentType.PROSE and prev_type == next_type and prev_type != ContentType.PROSE:
            classifications[p] = prev_type

    return classifications


# ============================================================
# Structured data extraction
# ============================================================

MONTH_NORM = {
    'января': 'Январь', 'январь': 'Январь', 'ген': 'Январь', 'генв': 'Январь', 'янв': 'Январь',
    'февраля': 'Февраль', 'февраль': 'Февраль', 'фер': 'Февраль', 'фе': 'Февраль',
    'марта': 'Март', 'март': 'Март', 'ма': 'Март',
    'апреля': 'Апрель', 'апрель': 'Апрель', 'апр': 'Апрель', 'ал': 'Апрель',
    'мая': 'Май', 'май': 'Май', 'маи': 'Май', 'ман': 'Май',
    'июня': 'Июнь', 'июнь': 'Июнь', 'ию': 'Июнь',
    'июля': 'Июль', 'июль': 'Июль', 'июл': 'Июль',
    'августа': 'Август', 'август': 'Август', 'авг': 'Август',
    'сентября': 'Сентябрь', 'сентябрь': 'Сентябрь', 'сен': 'Сентябрь',
    'октября': 'Октябрь', 'октябрь': 'Октябрь', 'окт': 'Октябрь',
    'ноября': 'Ноябрь', 'ноябрь': 'Ноябрь', 'нол': 'Ноябрь', 'но': 'Ноябрь', 'ной': 'Ноябрь',
    'декабря': 'Декабрь', 'декабрь': 'Декабрь', 'дек': 'Декабрь', 'дека': 'Декабрь',
    'о': 'Октябрь',
}


def extract_paschal_rows(text: str) -> list[dict]:
    """Extract Paschal table rows from a page's OCR text."""
    rows = []
    for line in text.split('\n'):
        m = re.match(
            r'^\s*(\*?)\s*(\d{4})\s+(\d+)\s+(\d+)\s*'
            r'([А-Яа-яѲѴЅІ]?)\s+(\d+)\s+(\d+)\s+(\d+)\s+'
            r'([А-Яа-яѲѴЅІЫЮШЧФЖЬПРИКМЕДГВЗХ])',
            line
        )
        if m:
            rows.append({
                'leap': m.group(1) == '*',
                'year_adam': int(m.group(2)),
                'year_ce': int(m.group(2)) - 5508,
                'indiction': int(m.group(3)),
                'solar_cycle': int(m.group(4)),
                'vruceleto': m.group(5) or '',
                'lunar_cycle': int(m.group(6)),
                'foundation': int(m.group(7)),
                'epact': int(m.group(8)),
                'key': m.group(9),
            })
    return rows


def extract_lunar_entries(text: str) -> tuple[Optional[dict], list[dict]]:
    """Extract lunar phase entries from a page's OCR text.
    Returns (cycle_info, entries).
    cycle_info is dict with 'cycle' and 'foundation' if a cycle header is found.
    """
    cycle_info = None
    entries = []

    cleaned = re.sub(r'^СТРАНИЦА\s+\d+\s*', '', text, flags=re.MULTILINE)

    for line in cleaned.split('\n'):
        trimmed = line.strip()
        if not trimmed:
            continue

        # Cycle header
        cycle_match = re.search(r'Круг\s+(?:луны\s+)?(\d+)[\-й,.\s]', trimmed, re.IGNORECASE)
        if not cycle_match:
            cycle_match = re.search(r'Во\s+луне\s+(\d+)', trimmed, re.IGNORECASE)
        if cycle_match:
            cycle_num = int(cycle_match.group(1))
            if cycle_num == 21:
                real = re.search(r'Круг\s+21\s+(\d+)', trimmed)
                if real:
                    cycle_num = int(real.group(1))
            found_match = re.search(r'(?:обнова|основа|основание|обновление)[,.\s]+(\d+)', trimmed, re.IGNORECASE)
            cycle_info = {
                'cycle': cycle_num,
                'foundation': int(found_match.group(1)) if found_match else None,
            }
            continue

        # Lunar entry (multiple format variants)
        lunar_match = re.match(
            r'^(\S+?)\s+(\d+)[.,]\s*(\S+)\s+час(?:ов)?\s+(\d+)[.,]\s*(рожд\S*|ущ\S*)',
            trimmed, re.IGNORECASE
        )
        if lunar_match:
            month_raw = lunar_match.group(1).replace(',', '').replace('.', '').lower()
            month = MONTH_NORM.get(month_raw, lunar_match.group(1))
            day = int(lunar_match.group(2))
            tod = lunar_match.group(3).lower()
            time_of_day = 'день' if tod.startswith('дн') else 'ночь'
            hour = int(lunar_match.group(4))
            phase = 'новолуние' if lunar_match.group(5).lower().startswith('рожд') else 'ущерб'

            if day <= 31 and hour <= 24:
                entries.append({
                    'month': month, 'day': day,
                    'timeOfDay': time_of_day, 'hour': hour, 'phase': phase,
                })

    return cycle_info, entries


def extract_structured_data(format2_dir: str, classifications: dict[int, str]) -> dict:
    """Extract structured data from classified pages."""
    paschal_rows = []
    lunar_cycles = []
    current_cycle = None
    current_foundation = None
    current_entries = []
    colophon = ''
    calendar_page_ranges = []

    # Track calendar page ranges for AI extraction
    in_calendar = False
    cal_start = None

    sorted_pages = sorted(classifications.keys())

    for page_num in sorted_pages:
        content_type = classifications[page_num]
        fpath = os.path.join(format2_dir, f"page_{page_num:04d}.txt")
        if not os.path.exists(fpath):
            continue
        with open(fpath, 'r', encoding='utf-8') as f:
            text = f.read().strip()

        # Track calendar ranges
        if content_type == ContentType.CALENDAR:
            if not in_calendar:
                cal_start = page_num
                in_calendar = True
        else:
            if in_calendar:
                calendar_page_ranges.append((cal_start, page_num - 1))
                in_calendar = False

        # Extract Paschal table data
        if content_type == ContentType.PASCHAL_TABLE:
            rows = extract_paschal_rows(text)
            paschal_rows.extend(rows)

        # Extract lunar data
        elif content_type == ContentType.LUNAR_TABLE:
            cycle_info, entries = extract_lunar_entries(text)
            if cycle_info:
                # Flush previous cycle
                if current_entries:
                    lunar_cycles.append({
                        'cycle': current_cycle,
                        'foundation': current_foundation,
                        'entries': current_entries,
                    })
                current_cycle = cycle_info['cycle']
                current_foundation = cycle_info.get('foundation')
                current_entries = []
            current_entries.extend(entries)

    # Close any open ranges
    if in_calendar:
        calendar_page_ranges.append((cal_start, sorted_pages[-1]))

    # Flush last lunar cycle
    if current_entries:
        lunar_cycles.append({
            'cycle': current_cycle,
            'foundation': current_foundation,
            'entries': current_entries,
        })

    # Number unnamed cycles sequentially
    seq = 1
    for c in lunar_cycles:
        if not c['cycle'] or c['cycle'] > 19:
            c['cycle'] = seq
        seq += 1

    # Sort paschal rows
    paschal_rows.sort(key=lambda r: r['year_adam'])

    # Find colophon (last non-blank prose page)
    for page_num in reversed(sorted_pages):
        if classifications[page_num] == ContentType.PROSE:
            fpath = os.path.join(format2_dir, f"page_{page_num:04d}.txt")
            if os.path.exists(fpath):
                with open(fpath, 'r', encoding='utf-8') as f:
                    text = f.read().strip()
                text = re.sub(r'^СТРАНИЦА\s+\d+\s*', '', text, flags=re.MULTILINE)
                text = re.sub(r'\d+\s*\[номер страницы\]', '', text)
                text = text.strip()
                if text and len(text) > 50 and 'Благоволением' in text:
                    colophon = text
                    break

    # Extract calendar data from calendar pages
    calendar_data = extract_calendar_entries(format2_dir, classifications, calendar_page_ranges)

    return {
        'paschal_tables': paschal_rows,
        'lunar_ephemeris': lunar_cycles,
        'colophon': colophon,
        'calendar_page_ranges': calendar_page_ranges,
        'calendar': calendar_data,
        'classifications': {str(k): v for k, v in classifications.items()},
    }


# ============================================================
# Calendar (месяцеслов) extraction
# ============================================================

MONTH_NAMES_ORDERED = [
    'Сентябрь', 'Октябрь', 'Ноябрь', 'Декабрь',
    'Январь', 'Февраль', 'Март', 'Апрель',
    'Май', 'Июнь', 'Июль', 'Август',
]

MONTH_DAYS = {
    'Сентябрь': 30, 'Октябрь': 31, 'Ноябрь': 30, 'Декабрь': 31,
    'Январь': 31, 'Февраль': 29, 'Март': 31, 'Апрель': 30,
    'Май': 31, 'Июнь': 30, 'Июль': 31, 'Август': 31,
}

# Rank detection patterns
GREAT_FEAST_MARKERS = [
    r'Рождество\s+(?:Пресвятой|Христово|Господа)',
    r'Крещение\s+Господне', r'Богоявление',
    r'Сретение\s+Господне',
    r'Благовещение',
    r'Вход\s+Господень\s+в\s+Иерусалим',
    r'Вознесение\s+Господне',
    r'Пятидесятница', r'Сошествие\s+Святого\s+Духа',
    r'Преображение\s+Господне',
    r'Успение\s+Пресвятой',
    r'Воздвижение.*Креста',
    r'Покров\s+Пресвятой',
    r'Введение\s+во\s+храм',
    r'Обрезание\s+Господне',
]

MID_FEAST_MARKERS = [
    r'Начало\s+индикта',
    r'Зачатие.*Иоанна\s+Предтечи',
    r'Рождество.*Иоанна\s+Предтечи',
    r'Усекновение.*главы',
    r'Собор\s+(?:Архистратига|Архангела)',
    r'Обновление\s+храма\s+Воскресения',
    r'Предпразднство',
    r'Попразднство',
    r'Святого\s+пророка\s+Захарии',
    r'Обретение.*мощей',
    r'Перенесение.*мощей',
]


def detect_rank(saints_text: str) -> str:
    """Detect feast rank from saints description."""
    for p in GREAT_FEAST_MARKERS:
        if re.search(p, saints_text, re.IGNORECASE):
            return 'великий'
    for p in MID_FEAST_MARKERS:
        if re.search(p, saints_text, re.IGNORECASE):
            return 'средний'
    return 'малый'


def extract_calendar_entries(
    format2_dir: str,
    classifications: dict[int, str],
    calendar_page_ranges: list[tuple[int, int]],
) -> dict[str, list[dict]]:
    """Extract calendar data from calendar-classified pages.

    Returns dict: month_name -> list of {day, saints, rank}.
    """
    if not calendar_page_ranges:
        return {}

    # Collect all calendar page text in order
    all_text = []
    for start, end in calendar_page_ranges:
        for page_num in range(start, end + 1):
            if classifications.get(page_num) not in (ContentType.CALENDAR, ContentType.PROSE):
                continue
            fpath = os.path.join(format2_dir, f"page_{page_num:04d}.txt")
            if not os.path.exists(fpath):
                continue
            with open(fpath, 'r', encoding='utf-8') as f:
                text = f.read().strip()
            # Strip meta
            text = re.sub(r'^СТРАНИЦА\s+\d+\s*', '', text, flags=re.MULTILINE)
            text = re.sub(r'^\[NO TEXT\]\s*', '', text, flags=re.MULTILINE)
            if text:
                all_text.append(text)

    combined = '\n\n'.join(all_text)
    if not combined:
        return {}

    calendar = {}
    current_month = None
    current_day = 0
    current_max_days = 31

    for line in combined.split('\n'):
        line = line.strip()
        if not line:
            continue

        # Detect month header: "Месяц сентябрь имеет дней 31"
        month_match = re.match(
            r'Месяц\s+(\w+)\s+имеет\s+дн\w*\s*(\d+)',
            line, re.IGNORECASE,
        )
        if month_match:
            month_raw = month_match.group(1).lower()
            for name in MONTH_NAMES_ORDERED:
                if name.lower() == month_raw or name.lower().startswith(month_raw[:3]):
                    current_month = name
                    break
            if current_month and current_month not in calendar:
                calendar[current_month] = []
            current_day = 0
            current_max_days = int(month_match.group(2))
            continue

        # Detect standalone month name at start of page
        if not current_month:
            for name in MONTH_NAMES_ORDERED:
                if line.lower() == name.lower():
                    current_month = name
                    if current_month not in calendar:
                        calendar[current_month] = []
                    current_day = 0
                    current_max_days = MONTH_DAYS.get(name, 31)
                    break
            if current_month:
                continue

        if not current_month:
            continue

        # Skip "Соборник" header and similar
        if re.match(r'^(Соборник|Пения\s+и\s+великого)', line, re.IGNORECASE):
            continue

        # Skip day/night hours info
        if re.match(r'^(День|Ночь|Дневных|Ночных|Водных)\s+(же\s+)?(имеет\s+)?часов', line, re.IGNORECASE):
            continue

        # Try to parse as numbered entry: "1 Святого..."
        day_match = re.match(r'^(\d{1,2})\s+(.+)', line)
        if day_match:
            day_num = int(day_match.group(1))
            if 1 <= day_num <= current_max_days:
                current_day = day_num
                saints = day_match.group(2).strip()
                rank = detect_rank(saints)
                calendar[current_month].append({
                    'day': current_day,
                    'saints': saints,
                    'rank': rank,
                })
                continue

        # If no day number, this is a continuation of previous entry or a new day
        # (in OCR format, entries are separated by paragraphs, days are sequential)
        if current_day > 0 and calendar[current_month]:
            # Append to last entry
            last = calendar[current_month][-1]
            last['saints'] = last['saints'] + ' ' + line
            # Re-check rank with updated text
            last['rank'] = detect_rank(last['saints'])
        elif line and current_day == 0:
            # First entry of month (day 1), no number prefix
            current_day = 1
            rank = detect_rank(line)
            calendar[current_month].append({
                'day': current_day,
                'saints': line,
                'rank': rank,
            })

    return calendar


# ============================================================
# HTML rendering for structured data
# ============================================================

def render_paschal_table_html(rows: list[dict]) -> str:
    """Render Paschal computation table as HTML."""
    if not rows:
        return ''

    year_range = f"{rows[0]['year_ce']}–{rows[-1]['year_ce']}"

    header = (
        '<div class="section-break"></div>\n'
        '<div class="ornament-top"><div class="deco">'
        '\u2766 \u273e \u2767 \u273f \u2766 \u273e \u2767 \u273f '
        '\u2766 \u273e \u2767 \u273f \u2766</div></div>\n'
        '<div class="title" id="ref-paschal">Пасхалия</div>\n'
        '<p class="ref-note">Таблицы для вычисления даты Пасхи и подвижных праздников. '
        'Каждая строка содержит астрономические и календарные параметры года, '
        'по которым определяется день Светлого Христова Воскресения.</p>\n'
        '<p class="ref-note"><strong>Столбцы:</strong> '
        '<em>Год от Адама</em> — летоисчисление от сотворения мира (Византийская эра); '
        '<em>Год н.э.</em> — соответствие по новому летоисчислению; '
        '<em>Индикт</em> — 15-летний налоговый цикл; '
        '<em>Круг Солнцу</em> — 28-летний солнечный цикл; '
        '<em>Вруцелето</em> — буква, обозначающая день недели 1 марта; '
        '<em>Круг Луне</em> — 19-летний лунный цикл (Метонов); '
        '<em>Основание</em> — возраст Луны на 1 марта; '
        '<em>Епакта</em> — разница между солнечным и лунным годом; '
        '<em>Ключ границ</em> — буква для определения даты Пасхи.</p>\n'
        f'<p class="ref-note" style="text-align:center;color:#555;">Годы {year_range} н.э.</p>\n'
    )

    table_rows = []
    for r in rows:
        leap_mark = '*' if r['leap'] else ''
        cls = ' class="ref-leap"' if r['leap'] else ''
        table_rows.append(
            f'<tr{cls}>'
            f'<td class="ref-num">{leap_mark}{r["year_adam"]}</td>'
            f'<td class="ref-num">{r["year_ce"]}</td>'
            f'<td class="ref-num">{r["indiction"]}</td>'
            f'<td class="ref-num">{r["solar_cycle"]}</td>'
            f'<td class="ref-letter">{html_mod.escape(r["vruceleto"])}</td>'
            f'<td class="ref-num">{r["lunar_cycle"]}</td>'
            f'<td class="ref-num">{r["foundation"]}</td>'
            f'<td class="ref-num">{r["epact"]}</td>'
            f'<td class="ref-letter">{html_mod.escape(r["key"])}</td>'
            f'</tr>'
        )

    return header + (
        '<table class="ref-table">\n'
        '<thead><tr>'
        '<th>Год от Адама</th><th>Год н.э.</th><th>Индикт</th>'
        '<th>Круг Солнцу</th><th>Вруцелето</th><th>Круг Луне</th>'
        '<th>Основание</th><th>Епакта</th><th>Ключ</th>'
        '</tr></thead>\n'
        '<tbody>\n' + '\n'.join(table_rows) + '\n</tbody>\n</table>\n'
    )


def render_lunar_tables_html(cycles: list[dict]) -> str:
    """Render lunar ephemeris tables as HTML."""
    if not cycles:
        return ''

    header = (
        '<div class="section-break"></div>\n'
        '<div class="ornament-top"><div class="deco">'
        '\u2766 \u273e \u2767 \u273f \u2766 \u273e \u2767 \u273f '
        '\u2766 \u273e \u2767 \u273f \u2766</div></div>\n'
        '<div class="title" id="ref-lunar">Лунное течение</div>\n'
        '<p class="ref-note">Таблицы фаз Луны по 19-летнему циклу Метона. '
        'Каждый «круг» — один год лунного цикла. Для каждой даты указано время суток '
        'и фаза: <em>новолуние</em> (рождение Луны) или <em>ущерб</em> (убывание).</p>\n'
        '<p class="ref-note"><strong>Столбцы:</strong> '
        '<em>Месяц</em> — название месяца; '
        '<em>День</em> — число месяца; '
        '<em>Время</em> — дневной или ночной час; '
        '<em>Фаза</em> — новолуние или ущерб (убывающая Луна).</p>\n'
    )

    tables = []
    for c in cycles:
        if not c['entries']:
            continue
        foundation_text = f' · Основание: {c["foundation"]}' if c.get('foundation') else ''
        cycle_header = (
            f'<div class="month-header" style="margin-top:20px;">'
            f'Круг Луне {c["cycle"]}{foundation_text}</div>\n'
        )

        rows = []
        for e in c['entries']:
            phase_class = 'ref-new' if e['phase'] == 'новолуние' else 'ref-wane'
            phase_icon = '\u25CF' if e['phase'] == 'новолуние' else '\u25D6'
            tod = 'день' if e['timeOfDay'] == 'день' else 'ночь'
            rows.append(
                f'<tr class="{phase_class}">'
                f'<td>{html_mod.escape(e["month"])}</td>'
                f'<td class="ref-num">{e["day"]}</td>'
                f'<td>{tod}, час {e["hour"]}</td>'
                f'<td>{phase_icon} {e["phase"]}</td>'
                f'</tr>'
            )

        tables.append(cycle_header + (
            '<table class="ref-table lunar-table">\n'
            '<thead><tr><th>Месяц</th><th>День</th><th>Время</th><th>Фаза</th></tr></thead>\n'
            '<tbody>\n' + '\n'.join(rows) + '\n</tbody>\n</table>\n'
        ))

    return header + '\n'.join(tables)


RANK_LABELS = {
    'великий': 'Великий праздник',
    'средний': 'Средний праздник',
    'малый': 'Малый праздник',
}

RANK_CSS_CLASS = {
    'великий': 'rank-great',
    'средний': 'rank-mid',
    'малый': 'rank-small',
}


def render_calendar_html(calendar: dict[str, list[dict]]) -> str:
    """Render full calendar (месяцеслов) as HTML tables."""
    if not calendar:
        return ''

    month_order = [
        'Сентябрь', 'Октябрь', 'Ноябрь', 'Декабрь',
        'Январь', 'Февраль', 'Март', 'Апрель',
        'Май', 'Июнь', 'Июль', 'Август',
    ]

    sections = []

    # Соборник header
    sections.append(
        '<div class="section-break"></div>\n'
        '<div class="ornament-top"><div class="deco">'
        '\u2766 \u273e \u2767 \u273f \u2766 \u273e \u2767 \u273f '
        '\u2766 \u273e \u2767 \u273f \u2766</div></div>\n'
        '<div class="title" id="ref-calendar">Соборник</div>\n'
        '<p class="ref-note" style="text-align:center;">Пения и великого собрания, '
        'от месяца сентября до месяца августа</p>\n'
    )

    for month_name in month_order:
        days = calendar.get(month_name)
        if not days:
            continue

        rows = []
        for entry in sorted(days, key=lambda d: d['day']):
            day = entry['day']
            saints = html_mod.escape(entry.get('saints', ''))
            rank = entry.get('rank', 'малый')
            rank_label = RANK_LABELS.get(rank, 'Малый праздник')
            css_class = RANK_CSS_CLASS.get(rank, 'rank-small')
            rank_html = f'<span class="cal-rank {css_class}">{html_mod.escape(rank_label)}</span>'
            rows.append(
                f'<tr class="{css_class}">'
                f'<td class="cal-day">{day}</td>'
                f'<td class="cal-saints">{saints}</td>'
                f'<td class="cal-type">{rank_html}</td>'
                f'</tr>'
            )

        sections.append(
            f'<div class="section-break"></div>\n'
            f'<div class="ornament-top"><div class="deco">'
            f'\u2766 \u273e \u2767 \u273f \u2766 \u273e \u2767 \u273f '
            f'\u2766 \u273e \u2767 \u273f \u2766</div></div>\n'
            f'<div class="month-header" id="cal-{month_name.lower()}">{month_name}</div>\n'
            f'<table class="cal-table">\n'
            f'<thead><tr><th>День</th><th>Святой / Праздник</th><th>Ранг</th></tr></thead>\n'
            f'<tbody>\n' + '\n'.join(rows) + '\n</tbody>\n</table>\n'
        )

    return '\n'.join(sections)


def render_colophon_html(text: str) -> str:
    """Render publisher's colophon."""
    if not text:
        return ''
    return (
        '<div class="section-break"></div>\n'
        '<div class="ornament-top"><div class="deco">'
        '\u2766 \u273e \u2767 \u273f \u2766 \u273e \u2767 \u273f '
        '\u2766 \u273e \u2767 \u273f \u2766</div></div>\n'
        '<div class="title" id="ref-colophon">Послесловие</div>\n'
        f'<p class="body-text" style="font-style:italic;">{html_mod.escape(text)}</p>\n'
    )
