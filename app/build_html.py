"""Build a single combined HTML file from translated text pages.

Adapted from /project/old-books/build_combined_html.py — parameterized for pipeline use.
Uses PT Serif (Google Fonts) for readable book typography.
"""

import os
import html as html_mod

from app.book_common import (
    filter_meta_lines, is_month_header, is_section_start,
    is_red_line, is_table_line, strip_rubric_tags,
    process_rubric_tags_html, apply_red_inline_html,
)


def scan_toc(pages_data: list[tuple[int, str]]) -> list[tuple[int, str]]:
    """First pass: collect section titles for table of contents."""
    toc = []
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
                toc.append((page_num, clean))
    return toc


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
        ornament = '<div class="section-break"></div>\n<div class="ornament-top"><div class="deco">\u2766 \u273e \u2767 \u273f \u2766 \u273e \u2767 \u273f \u2766 \u273e \u2767 \u273f \u2766</div></div>\n'

    content = '\n'.join(body_parts)
    return f'{ornament}{content}'


def build_toc_html(toc: list[tuple[int, str]]) -> str:
    items = []
    for page_num, title in toc:
        escaped = html_mod.escape(title)
        items.append(f'  <li><a href="#s{page_num}">{escaped}</a></li>')
    return '\n'.join(items)


def build_combined_html(
    format2_dir: str,
    output_path: str,
    total_pages: int,
    title: str = "Часослов",
    subtitle: str = "Перевод на современный русский язык",
) -> str:
    """Build combined book-quality HTML. Returns output path."""
    # First pass: read all pages
    pages_data = []
    for page_num in range(1, total_pages + 1):
        fpath = os.path.join(format2_dir, f"page_{page_num:04d}.txt")
        if not os.path.exists(fpath):
            continue
        with open(fpath, 'r', encoding='utf-8') as f:
            text = f.read().strip()
        text = filter_meta_lines(text)
        if not text:
            continue
        pages_data.append((page_num, text))

    # Scan TOC
    toc = scan_toc(pages_data)
    section_ids = {page_num for page_num, _ in toc}

    # Second pass: generate pages
    pages = []
    for i, (page_num, text) in enumerate(pages_data):
        pages.append(generate_page_content(page_num, text, section_ids))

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
    -webkit-hyphens: auto;
    hyphens: auto;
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

  .page-marker {{
    text-align: right;
    font-size: 11px;
    color: #aaa;
    margin: 6px 0 10px 0;
    border-bottom: 1px dotted #ddd;
    padding-bottom: 4px;
  }}

  .spacer {{ height: 6px; }}

  .clearfix {{
    page-break-inside: avoid;
  }}
  .clearfix::after {{
    content: "";
    display: table;
    clear: both;
  }}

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

    return output_path
