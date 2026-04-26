"""Build a single combined HTML file from translated text pages.

Uses content auto-detection to identify and render structured data
(calendars, Paschal tables, lunar ephemeris) as clean HTML tables.
Prose pages render with book-quality typography (PT Serif, drop caps, rubrics).
"""

import os
import logging
import html as html_mod

from app.book_common import (
    filter_meta_lines, is_month_header, is_section_start,
    is_red_line, is_table_line, strip_rubric_tags,
    process_rubric_tags_html, apply_red_inline_html,
)
from app.content_classifier import (
    ContentType, classify_all_pages, extract_structured_data,
    render_paschal_table_html, render_lunar_tables_html, render_colophon_html,
    render_calendar_html,
)

logger = logging.getLogger(__name__)


# ============================================================
# TOC
# ============================================================

REF_ANCHORS = {
    'Пасхалия': 'ref-paschal',
    'Лунное течение': 'ref-lunar',
    'Послесловие': 'ref-colophon',
}


def scan_toc(pages_data: list[tuple[int, str]]) -> list[tuple[int, str]]:
    """First pass: collect section titles for table of contents."""
    toc = []
    seen_titles = set()
    for page_num, text in pages_data:
        for line in text.split('\n'):
            line = line.strip()
            if not line:
                continue
            if is_month_header(line):
                continue
            if is_section_start(line):
                clean = strip_rubric_tags(line).strip()
                if clean.lower() in ('месяц', 'месяц.', 'месяца'):
                    continue
                # Skip duplicate titles (e.g. multiple TOC pages in Каноник)
                title_key = clean.lower()[:50]
                if title_key in seen_titles:
                    continue
                seen_titles.add(title_key)
                toc.append((page_num, clean))
    return toc


def build_toc_html(toc: list[tuple[int, str]]) -> str:
    items = []
    for page_num, title in toc:
        escaped = html_mod.escape(title)
        anchor = REF_ANCHORS.get(title, f's{page_num}')
        items.append(f'  <li><a href="#{anchor}">{escaped}</a></li>')
    return '\n'.join(items)


# ============================================================
# Page rendering (prose pages)
# ============================================================

def generate_page_content(page_num: int, text: str, section_ids: set) -> str:
    lines = text.split('\n')
    is_section = any(is_section_start(l.strip()) for l in lines if l.strip())
    body_parts = []
    first_body_para = False
    para_buf = []

    def flush_para():
        nonlocal first_body_para
        if not para_buf:
            return
        merged_raw = ' '.join(para_buf)
        merged_plain = strip_rubric_tags(merged_raw)
        merged_html = process_rubric_tags_html(merged_raw)
        merged_html = apply_red_inline_html(merged_html)

        if (first_body_para and len(merged_plain) > 25
                and merged_plain[0].isupper()
                and not is_table_line(para_buf[0])):
            first_char = html_mod.escape(merged_plain[0])
            esc_first = html_mod.escape(merged_plain[0])
            idx = merged_html.find(esc_first)
            if idx >= 0:
                rest_html = merged_html[:idx] + merged_html[idx + len(esc_first):]
            else:
                rest_html = merged_html
            body_parts.append(
                f'<p class="body-text clearfix">'
                f'<span class="dropcap">{first_char}</span>{rest_html}'
                f'</p>'
            )
            first_body_para = False
        else:
            body_parts.append(f'<p class="body-text">{merged_html}</p>')
            if first_body_para:
                first_body_para = False

        para_buf.clear()

    for line in lines:
        line = line.strip()
        if not line:
            flush_para()
            body_parts.append('<div class="spacer"></div>')
            continue

        line = line.replace('--', '\u2014')

        if is_month_header(line):
            flush_para()
            body_parts.append(f'<div class="month-header">{html_mod.escape(strip_rubric_tags(line))}</div>')
            continue

        if is_section_start(line):
            flush_para()
            clean = strip_rubric_tags(line).strip()
            anchor = ''
            if page_num in section_ids:
                anchor = f' id="s{page_num}"'
            body_parts.append(f'<div class="title"{anchor}>{html_mod.escape(clean)}</div>')
            first_body_para = True
            continue

        if is_red_line(line):
            flush_para()
            body_parts.append(f'<div class="rubric">{html_mod.escape(strip_rubric_tags(line))}</div>')
            continue

        if len(line) > 0 and is_table_line(line):
            flush_para()
            line_html = process_rubric_tags_html(line)
            line_html = apply_red_inline_html(line_html)
            body_parts.append(f'<div class="table-line">{line_html}</div>')
            continue

        para_buf.append(line)

    flush_para()

    ornament = ''
    if is_section:
        ornament = (
            '<div class="section-break"></div>\n'
            '<div class="ornament-top"><div class="deco">'
            '\u2766 \u273e \u2767 \u273f \u2766 \u273e \u2767 \u273f '
            '\u2766 \u273e \u2767 \u273f \u2766</div></div>\n'
        )

    content = '\n'.join(body_parts)
    return f'{ornament}{content}'


# ============================================================
# Main builder
# ============================================================

# CSS for the complete book layout
EXTRA_CSS = """
  /* === Reference tables (пасхалия, лунные) === */
  .ref-note {
    font-size: 15px;
    color: #555;
    line-height: 1.6;
    margin: 8px 0;
    text-align: justify;
  }
  .ref-table {
    width: 100%;
    border-collapse: collapse;
    margin: 12px 0 24px 0;
    font-size: 14px;
    line-height: 1.4;
  }
  .ref-table thead th {
    background: #3a3a5c;
    color: #fff;
    font-weight: bold;
    padding: 6px 8px;
    text-align: center;
    font-size: 13px;
    letter-spacing: 0.5px;
  }
  .ref-table tbody tr {
    border-bottom: 1px solid #e0d8c8;
  }
  .ref-table tbody tr:nth-child(even) {
    background: #f8f6f2;
  }
  .ref-table tbody td {
    padding: 4px 8px;
    vertical-align: top;
  }
  .ref-num {
    text-align: center;
    font-variant-numeric: tabular-nums;
  }
  .ref-letter {
    text-align: center;
    font-weight: bold;
    color: #8b1a1a;
  }
  .ref-leap {
    background: #f0e8d8 !important;
  }
  .ref-new td:last-child {
    color: #2a6e2a;
    font-weight: bold;
  }
  .ref-wane td:last-child {
    color: #8b6914;
  }
  .lunar-table {
    max-width: 500px;
    margin-left: auto;
    margin-right: auto;
  }

  /* === Calendar table (месяцеслов) === */
  .cal-table {
    width: 100%;
    border-collapse: collapse;
    margin: 12px 0 24px 0;
    font-size: 15px;
    line-height: 1.5;
  }
  .cal-table thead th {
    background: #8b1a1a;
    color: #fff;
    font-weight: bold;
    padding: 6px 10px;
    text-align: left;
    font-size: 14px;
    letter-spacing: 1px;
  }
  .cal-table thead th:first-child {
    width: 45px;
    text-align: center;
  }
  .cal-table thead th:last-child {
    width: 130px;
    text-align: center;
  }
  .cal-table tbody tr {
    border-bottom: 1px solid #e0d8c8;
  }
  .cal-table tbody tr:nth-child(even) {
    background: #f8f4ec;
  }
  .cal-table tbody tr.rank-great {
    background: #fdf0e8;
  }
  .cal-table tbody tr.rank-mid {
    background: #f9f5e0;
  }
  .cal-day {
    text-align: center;
    font-weight: bold;
    color: #8b1a1a;
    padding: 5px 8px;
    vertical-align: top;
    font-size: 16px;
  }
  .cal-saints {
    padding: 5px 10px;
    vertical-align: top;
  }
  .cal-type {
    text-align: center;
    padding: 5px 8px;
    vertical-align: top;
    font-size: 13px;
  }
  .cal-rank {
    display: inline-block;
    padding: 2px 8px;
    border-radius: 3px;
    font-size: 12px;
  }
  .rank-great .cal-rank {
    background: #b22222;
    color: #fff;
  }
  .rank-mid .cal-rank {
    background: #d4a017;
    color: #fff;
  }
  .rank-small .cal-rank {
    background: #8a9a68;
    color: #fff;
  }
"""


def build_combined_html(
    format2_dir: str,
    output_path: str,
    total_pages: int,
    title: str = "КНИГА",
    subtitle: str = "Перевод на современный русский язык",
    calendar_data: dict = None,
) -> str:
    """Build combined book-quality HTML with auto-detected content types.

    Args:
        format2_dir: Directory with page_XXXX.txt files (Format 2 = translation)
        output_path: Where to write the HTML
        total_pages: Total number of pages
        title: Book title for title page
        subtitle: Subtitle for title page
        calendar_data: Pre-extracted calendar JSON (optional, for AI-extracted calendars)
    """
    # Step 1: Classify all pages
    logger.info(f"Classifying {total_pages} pages...")
    classifications = classify_all_pages(format2_dir, total_pages)

    # Log classification summary
    type_counts = {}
    for t in classifications.values():
        type_counts[t] = type_counts.get(t, 0) + 1
    logger.info(f"Classification: {type_counts}")

    # Step 2: Extract structured data from non-prose pages
    logger.info("Extracting structured data...")
    structured = extract_structured_data(format2_dir, classifications)
    logger.info(
        f"Extracted: {len(structured['paschal_tables'])} paschal rows, "
        f"{len(structured['lunar_ephemeris'])} lunar cycles, "
        f"colophon={'yes' if structured['colophon'] else 'no'}"
    )

    # Step 3: Read prose pages
    pages_data = []
    for page_num in range(1, total_pages + 1):
        ct = classifications.get(page_num, ContentType.BLANK)
        if ct != ContentType.PROSE:
            continue
        fpath = os.path.join(format2_dir, f"page_{page_num:04d}.txt")
        if not os.path.exists(fpath):
            continue
        with open(fpath, 'r', encoding='utf-8') as f:
            text = f.read().strip()
        text = filter_meta_lines(text)
        if not text:
            continue
        pages_data.append((page_num, text))

    # Step 4: Build TOC from prose pages
    toc = scan_toc(pages_data)
    section_ids = {page_num for page_num, _ in toc}

    # Step 5: Generate prose page HTML
    pages = []
    for page_num, text in pages_data:
        pages.append(generate_page_content(page_num, text, section_ids))

    # Step 6: Append structured sections
    if structured.get('calendar'):
        toc.append((0, 'Соборник'))
        pages.append(render_calendar_html(structured['calendar']))
        logger.info(f"Calendar: {len(structured['calendar'])} months rendered")

    if structured['paschal_tables']:
        toc.append((0, 'Пасхалия'))
        pages.append(render_paschal_table_html(structured['paschal_tables']))

    if structured['lunar_ephemeris']:
        toc.append((0, 'Лунное течение'))
        pages.append(render_lunar_tables_html(structured['lunar_ephemeris']))

    if structured['colophon']:
        toc.append((0, 'Послесловие'))
        pages.append(render_colophon_html(structured['colophon']))

    # Step 7: Build final HTML
    toc_html = build_toc_html(toc)
    all_pages = '\n'.join(pages)

    escaped_title = html_mod.escape(title)
    escaped_subtitle = html_mod.escape(subtitle)

    combined_html = f'''<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="UTF-8">
<title>{escaped_title} — {escaped_subtitle}</title>
<style>
  @page {{
    size: A4;
    margin: 25mm 30mm 25mm 30mm;
  }}

  * {{ margin: 0; padding: 0; box-sizing: border-box; }}

  body {{
    font-family: 'PT Serif', Georgia, 'Times New Roman', serif;
    font-size: 18px;
    line-height: 1.7;
    color: #1a1a1a;
    background: #faf6ef;
    max-width: 150mm;
    margin: 0 auto;
    padding: 20mm 30mm;
    -webkit-hyphens: none;
    hyphens: none;
  }}

  .title-page {{
    text-align: center;
    padding-top: 60mm;
    page-break-after: always;
  }}
  .title-page h1 {{
    font-family: 'PT Serif', serif;
    font-size: 40px;
    color: #8b1a1a;
    letter-spacing: 4px;
    margin-bottom: 14px;
    line-height: 1.3;
  }}
  .title-page .subtitle {{
    font-size: 18px;
    color: #555;
    margin-bottom: 30px;
    font-style: italic;
  }}
  .title-page .year {{
    font-size: 16px;
    color: #888;
    margin-top: 80mm;
  }}
  .title-page .ornament {{
    font-size: 32px;
    color: #8b1a1a;
    letter-spacing: 8px;
    margin: 24px 0;
  }}

  .toc {{
    page-break-after: always;
  }}
  .toc h2 {{
    font-family: 'PT Serif', serif;
    font-size: 26px;
    color: #8b1a1a;
    text-align: center;
    margin-bottom: 24px;
    letter-spacing: 2px;
  }}
  .toc ul {{
    list-style: none;
    padding: 0;
  }}
  .toc li {{
    font-size: 16px;
    line-height: 2.2;
    border-bottom: 1px dotted #ccc;
    padding: 2px 0;
  }}
  .toc li a {{
    color: #1a1a1a;
    text-decoration: none;
  }}
  .toc li a:hover {{
    color: #8b1a1a;
  }}

  .ornament-top {{
    text-align: center;
    margin-bottom: 10px;
    padding: 10px 12px;
    border: 3px double #8b1a1a;
    background: linear-gradient(to bottom, #f5f0e5, #ede6d8);
  }}
  .ornament-top .deco {{
    font-size: 22px;
    letter-spacing: 6px;
    color: #8b1a1a;
    line-height: 1;
  }}

  .section-break {{
    page-break-before: always;
  }}

  .title {{
    font-family: 'PT Serif', serif;
    font-size: 28px;
    font-weight: bold;
    color: #b22222;
    text-align: center;
    margin: 16px 0 12px 0;
    letter-spacing: 2px;
    line-height: 1.3;
  }}

  .month-header {{
    font-family: 'PT Serif', serif;
    font-size: 19px;
    font-weight: bold;
    color: #b22222;
    text-align: center;
    margin: 14px 0 6px 0;
    line-height: 1.5;
  }}

  .rubric {{
    color: #b22222;
    font-size: 16px;
    text-align: center;
    margin-bottom: 2px;
    line-height: 1.5;
  }}

  .body-text {{
    color: #1a1a1a;
    font-size: 18px;
    text-align: justify;
    margin-bottom: 6px;
    line-height: 1.7;
    orphans: 2;
    widows: 2;
  }}

  .spacer + .body-text {{
    text-indent: 1.5em;
  }}
  .title + .body-text,
  .ornament-top + .body-text,
  .month-header + .body-text,
  .rubric + .body-text {{
    text-indent: 0;
  }}

  .table-line {{
    font-size: 16px;
    color: #444;
    margin-bottom: 2px;
    line-height: 1.5;
    letter-spacing: 4px;
  }}

  .dropcap {{
    float: left;
    font-family: 'PT Serif', serif;
    font-size: 56px;
    line-height: 0.78;
    color: #b22222;
    padding-right: 5px;
    margin-top: 0px;
    font-weight: bold;
  }}

  .red {{ color: #b22222; }}

  .spacer {{ height: 6px; }}

  .clearfix {{
    page-break-inside: avoid;
  }}
  .clearfix::after {{
    content: "";
    display: table;
    clear: both;
  }}

{EXTRA_CSS}

  @media print {{
    body {{
      padding: 0;
      max-width: none;
      background: white;
    }}
    .toc li a {{
      color: #1a1a1a;
    }}
  }}
</style>
</head>
<body>

<div class="title-page">
  <div class="ornament">\u2766 \u273e \u2767 \u273f \u2766</div>
  <h1>{escaped_title.upper()}</h1>
  <div class="subtitle">{escaped_subtitle}</div>
  <div class="ornament">\u2766 \u273e \u2767 \u273f \u2766</div>
  <div class="year">2026</div>
</div>

<div class="toc">
  <h2>СОДЕРЖАНИЕ</h2>
  <ul>
{toc_html}
  </ul>
</div>

{all_pages}
</body>
</html>'''

    os.makedirs(os.path.dirname(output_path) or '.', exist_ok=True)
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(combined_html)

    logger.info(f"HTML built: {output_path} ({os.path.getsize(output_path) / 1024:.0f} KB)")
    return output_path
