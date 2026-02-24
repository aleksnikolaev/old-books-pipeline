"""Convert combined HTML to PDF using WeasyPrint.

Adapted from /project/old-books/html_to_pdf.py — parameterized for pipeline use.
"""

import os


def html_to_pdf(html_path: str, output_pdf: str, fonts_dir: str = "fonts") -> str:
    """Convert HTML file to PDF using WeasyPrint. Returns output path."""
    from weasyprint import HTML, CSS
    from weasyprint.text.fonts import FontConfiguration

    with open(html_path, 'r', encoding='utf-8') as f:
        html_content = f.read()

    font_config = FontConfiguration()

    # Register local fonts
    font_faces = []
    font_files = {
        "PT Serif": "PTSerif-Regular.ttf",
        "PT Serif Bold": "PTSerif-Bold.ttf",
        "PT Serif Italic": "PTSerif-Italic.ttf",
        "DejaVu Serif": "DejaVuSerif.ttf",
        "DejaVu Serif Bold": "DejaVuSerif-Bold.ttf",
        "DejaVu Serif Italic": "DejaVuSerif-Italic.ttf",
        "Ponomar": "Ponomar.ttf",
    }

    font_css_parts = []
    for font_name, font_file in font_files.items():
        font_path = os.path.join(os.path.abspath(fonts_dir), font_file)
        if os.path.exists(font_path):
            weight = "bold" if "Bold" in font_name else "normal"
            style = "italic" if "Italic" in font_name else "normal"
            family = font_name.replace(" Bold", "").replace(" Italic", "")
            font_css_parts.append(f'''
                @font-face {{
                    font-family: '{family}';
                    src: url('file://{font_path}') format('truetype');
                    font-weight: {weight};
                    font-style: {style};
                }}
            ''')

    font_css = CSS(string='\n'.join(font_css_parts), font_config=font_config) if font_css_parts else None

    # Remove Google Fonts imports (no network in PDF render)
    html_content = html_content.replace(
        "@import url('https://fonts.googleapis.com/css2?family=PT+Serif:ital,wght@0,400;0,700;1,400;1,700&display=swap');",
        ""
    )

    os.makedirs(os.path.dirname(output_pdf) or '.', exist_ok=True)

    stylesheets = [font_css] if font_css else []
    HTML(string=html_content).write_pdf(
        output_pdf,
        stylesheets=stylesheets,
        font_config=font_config,
    )

    return output_pdf
