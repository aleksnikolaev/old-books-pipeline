"""Canonical text verification — compare OCR output against known liturgical texts.

Fetches canonical versions of well-known prayers, psalms, and hymns from
azbyka.ru and orthlib.info, then compares with format2 (modern Russian)
output. Generates a verification report and optionally patches format2
with canonical text where OCR diverged.

Step 5 from the original Eva OCR pipeline plan.
"""

import asyncio
import difflib
import json
import logging
import os
import re
import urllib.request
import urllib.error
from dataclasses import dataclass, field, asdict
from html.parser import HTMLParser
from typing import Optional

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Known canonical texts with source URLs
# ---------------------------------------------------------------------------

@dataclass
class CanonicalText:
    """A known liturgical text with its canonical modern Russian version."""
    id: str
    name: str
    source_url: str
    # Anchor patterns: if these phrases appear in format2, this text may be on the page
    anchor_phrases: list[str]
    # The canonical modern Russian text (loaded from cache or fetched)
    canonical: str = ""
    # CSS selector or text extraction hint for the source page
    extract_hint: str = ""


# Registry of known prayers/texts to verify against
CANONICAL_REGISTRY: list[dict] = [
    {
        "id": "trisagion",
        "name": "Трисвятое",
        "source_url": "https://azbyka.ru/molitvoslov/trisvyatoe.html",
        "anchor_phrases": ["Святый Боже", "Святой Боже", "Святый Крепкий", "Святой Крепкий"],
    },
    {
        "id": "otche_nash",
        "name": "Молитва Господня (Отче наш)",
        "source_url": "https://azbyka.ru/molitvoslov/molitva-gospodnya.html",
        "anchor_phrases": ["Отче наш", "Иже еси на небесех", "сущий на небесах", "хлеб наш насущный"],
    },
    {
        "id": "symbol_very",
        "name": "Символ веры",
        "source_url": "https://azbyka.ru/molitvoslov/simvol-very.html",
        "anchor_phrases": ["Верую во единого Бога", "Верую во единаго Бога"],
    },
    {
        "id": "bogoroditse_devo",
        "name": "Богородице Дево, радуйся",
        "source_url": "https://azbyka.ru/molitvoslov/bogorodice-devo-radujsya.html",
        "anchor_phrases": ["Богородице Дево, радуйся", "Богородице Дево радуйся"],
    },
    {
        "id": "psalm50",
        "name": "Псалом 50",
        "source_url": "https://azbyka.ru/biblia/ps50",
        "anchor_phrases": ["Помилуй мя, Боже", "Помилуй меня, Боже", "по велицей милости Твоей"],
    },
    {
        "id": "psalm90",
        "name": "Псалом 90",
        "source_url": "https://azbyka.ru/biblia/ps90",
        "anchor_phrases": ["Живый в помощи Вышняго", "Живущий под кровом", "в крове Бога Небеснаго"],
    },
    {
        "id": "psalm103",
        "name": "Псалом 103",
        "source_url": "https://azbyka.ru/biblia/ps103",
        "anchor_phrases": ["Благослови, душе моя, Господа", "Благослови, душа моя, Господа"],
    },
    {
        "id": "psalm1",
        "name": "Псалом 1",
        "source_url": "https://azbyka.ru/biblia/ps1",
        "anchor_phrases": ["Блажен муж", "иже не иде на совет нечестивых", "который не ходит на совет"],
    },
    {
        "id": "psalm6",
        "name": "Псалом 6",
        "source_url": "https://azbyka.ru/biblia/ps6",
        "anchor_phrases": ["Господи, да не яростию Твоею обличиши мене"],
    },
    {
        "id": "velicanie_bogorodicy",
        "name": "Достойно есть",
        "source_url": "https://azbyka.ru/molitvoslov/dostojno-est.html",
        "anchor_phrases": ["Достойно есть", "яко воистину блажити Тя", "как воистину"],
    },
    {
        "id": "pesn_bogorodicy",
        "name": "Песнь Пресвятой Богородице",
        "source_url": "https://azbyka.ru/molitvoslov/pesn-presvyatoj-bogorodice.html",
        "anchor_phrases": ["Богородице Дево, радуйся", "Благодатная Марие"],
    },
    {
        "id": "tropar_vozdvizheniyu",
        "name": "Тропарь Кресту",
        "source_url": "https://azbyka.ru/molitvoslov/tropar-krestu.html",
        "anchor_phrases": ["Спаси, Господи, люди Твоя"],
    },
    {
        "id": "psalm_119",
        "name": "Псалом 119",
        "source_url": "https://azbyka.ru/biblia/ps119",
        "anchor_phrases": ["Ко Господу, внегда скорбети ми", "К Господу воззвал я в скорби"],
    },
    {
        "id": "psalm_120",
        "name": "Псалом 120",
        "source_url": "https://azbyka.ru/biblia/ps120",
        "anchor_phrases": ["Возведох очи мои в горы", "Возвожу очи мои к горам"],
    },
    {
        "id": "psalm_133",
        "name": "Псалом 133",
        "source_url": "https://azbyka.ru/biblia/ps133",
        "anchor_phrases": ["Се ныне благословите Господа", "Благословите ныне Господа"],
    },
    {
        "id": "molitva_sv_duhu",
        "name": "Молитва Святому Духу (Царю Небесный)",
        "source_url": "https://azbyka.ru/molitvoslov/molitvy-svyatomu-duxu.html",
        "anchor_phrases": ["Царю Небесный", "Утешителю, Душе истины"],
    },
]


# ---------------------------------------------------------------------------
# HTML text extractor
# ---------------------------------------------------------------------------

class _TextExtractor(HTMLParser):
    """Simple HTML→text extractor. Strips tags, keeps text."""

    def __init__(self):
        super().__init__()
        self._parts: list[str] = []
        self._skip = False

    def handle_starttag(self, tag, attrs):
        if tag in ('script', 'style', 'nav', 'header', 'footer', 'aside'):
            self._skip = True
        if tag in ('br', 'p', 'div', 'li', 'tr', 'h1', 'h2', 'h3', 'h4'):
            self._parts.append('\n')

    def handle_endtag(self, tag):
        if tag in ('script', 'style', 'nav', 'header', 'footer', 'aside'):
            self._skip = False
        if tag in ('p', 'div', 'li', 'tr'):
            self._parts.append('\n')

    def handle_data(self, data):
        if not self._skip:
            self._parts.append(data)

    def get_text(self) -> str:
        return ''.join(self._parts)


def html_to_text(html_content: str) -> str:
    """Extract plain text from HTML."""
    extractor = _TextExtractor()
    extractor.feed(html_content)
    text = extractor.get_text()
    # Normalize whitespace
    text = re.sub(r'\n{3,}', '\n\n', text)
    return text.strip()


# ---------------------------------------------------------------------------
# Fetch + cache canonical texts
# ---------------------------------------------------------------------------

CACHE_DIR = os.path.join(os.path.dirname(__file__), '..', 'canonical_cache')


def _cache_path(text_id: str) -> str:
    os.makedirs(CACHE_DIR, exist_ok=True)
    return os.path.join(CACHE_DIR, f"{text_id}.txt")


def _fetch_url(url: str, timeout: int = 15) -> str:
    """Fetch URL content. Returns HTML string or empty on failure."""
    try:
        req = urllib.request.Request(url, headers={
            'User-Agent': 'Mozilla/5.0 (compatible; OldBooksPipeline/1.0)',
            'Accept': 'text/html,application/xhtml+xml',
            'Accept-Language': 'ru,en;q=0.5',
        })
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            charset = resp.headers.get_content_charset() or 'utf-8'
            return resp.read().decode(charset, errors='replace')
    except Exception as e:
        logger.warning(f"Failed to fetch {url}: {e}")
        return ""


def load_canonical(entry: dict) -> Optional[CanonicalText]:
    """Load a canonical text from cache or fetch from source."""
    text_id = entry["id"]
    cache_file = _cache_path(text_id)

    # Try cache first
    if os.path.exists(cache_file):
        with open(cache_file, 'r', encoding='utf-8') as f:
            cached = f.read().strip()
        if cached:
            return CanonicalText(
                id=text_id,
                name=entry["name"],
                source_url=entry["source_url"],
                anchor_phrases=entry["anchor_phrases"],
                canonical=cached,
            )

    # Fetch from source
    html_content = _fetch_url(entry["source_url"])
    if not html_content:
        return None

    text = html_to_text(html_content)
    if not text or len(text) < 20:
        logger.warning(f"Canonical text {text_id}: extracted text too short, skipping")
        return None

    # Save to cache
    with open(cache_file, 'w', encoding='utf-8') as f:
        f.write(text)

    return CanonicalText(
        id=text_id,
        name=entry["name"],
        source_url=entry["source_url"],
        anchor_phrases=entry["anchor_phrases"],
        canonical=text,
    )


def load_all_canonical() -> list[CanonicalText]:
    """Load all canonical texts from cache/network."""
    results = []
    for entry in CANONICAL_REGISTRY:
        ct = load_canonical(entry)
        if ct:
            results.append(ct)
        else:
            logger.warning(f"Could not load canonical text: {entry['name']}")
    return results


# ---------------------------------------------------------------------------
# Text matching and comparison
# ---------------------------------------------------------------------------

def normalize_for_compare(text: str) -> str:
    """Normalize text for fuzzy comparison."""
    text = re.sub(r'\[/?(?:rubric|рубрика)\]', '', text)
    text = re.sub(r'\s+', ' ', text)
    text = text.strip().lower()
    # Normalize common variations
    text = text.replace('ё', 'е')
    text = text.replace('–', '-').replace('—', '-')
    text = text.replace('«', '"').replace('»', '"')
    return text


def find_best_match(needle: str, haystack: str, min_length: int = 30) -> Optional[tuple[int, int, float]]:
    """Find the best matching substring in haystack for needle.

    Returns (start, end, ratio) or None if no good match found.
    """
    needle_norm = normalize_for_compare(needle)
    haystack_norm = normalize_for_compare(haystack)

    if len(needle_norm) < min_length:
        return None

    # Try exact substring first
    idx = haystack_norm.find(needle_norm[:60])
    if idx >= 0:
        # Found approximate location, extract a window
        window_end = min(len(haystack_norm), idx + len(needle_norm) + 100)
        window = haystack_norm[idx:window_end]
        ratio = difflib.SequenceMatcher(None, needle_norm[:200], window[:200]).ratio()
        return (idx, window_end, ratio)

    return None


@dataclass
class VerificationMatch:
    """A match between OCR output and canonical text."""
    canonical_id: str
    canonical_name: str
    page_num: int
    similarity: float  # 0.0 - 1.0
    ocr_excerpt: str  # first ~200 chars of OCR text
    canonical_excerpt: str  # first ~200 chars of canonical
    diff_lines: list[str] = field(default_factory=list)  # unified diff


@dataclass
class VerificationReport:
    """Full verification report for a job."""
    total_pages: int = 0
    pages_with_matches: int = 0
    matches: list[VerificationMatch] = field(default_factory=list)
    high_confidence: int = 0  # similarity >= 0.85
    needs_review: int = 0  # similarity 0.5 - 0.85
    no_match: int = 0  # similarity < 0.5 (false positive anchor)
    canonical_texts_loaded: int = 0
    errors: list[str] = field(default_factory=list)


def _extract_prayer_block(text: str, anchor: str, max_chars: int = 2000) -> str:
    """Extract a block of text starting from the anchor phrase."""
    norm_text = text.lower()
    norm_anchor = anchor.lower()
    idx = norm_text.find(norm_anchor)
    if idx < 0:
        return ""
    # Go back to start of paragraph
    para_start = text.rfind('\n\n', 0, idx)
    if para_start < 0:
        para_start = max(0, idx - 50)
    else:
        para_start += 2
    return text[para_start:para_start + max_chars]


def verify_page(page_text: str, canonical_texts: list[CanonicalText]) -> list[VerificationMatch]:
    """Check a single page's text against all canonical texts.

    Returns list of matches found on this page.
    """
    matches = []

    for ct in canonical_texts:
        # Check if any anchor phrase appears on this page
        page_lower = page_text.lower()
        found_anchor = None
        for phrase in ct.anchor_phrases:
            if phrase.lower() in page_lower:
                found_anchor = phrase
                break

        if not found_anchor:
            continue

        # Extract the OCR block around the anchor
        ocr_block = _extract_prayer_block(page_text, found_anchor)
        if not ocr_block or len(ocr_block.strip()) < 20:
            continue

        # Extract the canonical block around the same anchor
        canonical_block = _extract_prayer_block(ct.canonical, found_anchor)
        if not canonical_block:
            # Try with just the first anchor
            canonical_block = ct.canonical[:2000]

        # Compare
        ocr_norm = normalize_for_compare(ocr_block)
        can_norm = normalize_for_compare(canonical_block)

        # Use the shorter text length for comparison window
        compare_len = min(len(ocr_norm), len(can_norm), 500)
        if compare_len < 20:
            continue

        ratio = difflib.SequenceMatcher(
            None,
            ocr_norm[:compare_len],
            can_norm[:compare_len],
        ).ratio()

        # Generate diff for review
        ocr_lines = ocr_block[:1000].splitlines()
        can_lines = canonical_block[:1000].splitlines()
        diff = list(difflib.unified_diff(
            ocr_lines, can_lines,
            fromfile=f"OCR (format2)",
            tofile=f"Canonical ({ct.name})",
            lineterm="",
        ))

        matches.append(VerificationMatch(
            canonical_id=ct.id,
            canonical_name=ct.name,
            page_num=0,  # set by caller
            similarity=round(ratio, 3),
            ocr_excerpt=ocr_block[:200],
            canonical_excerpt=canonical_block[:200],
            diff_lines=diff[:50],  # limit diff size
        ))

    return matches


# ---------------------------------------------------------------------------
# Main verification entry point
# ---------------------------------------------------------------------------

async def verify_format2(
    format2_dir: str,
    total_pages: int,
    report_path: str,
    auto_patch: bool = False,
) -> VerificationReport:
    """Verify all format2 pages against canonical texts.

    Args:
        format2_dir: directory with page_XXXX.txt files (modern Russian)
        total_pages: total number of pages
        report_path: where to save the JSON report
        auto_patch: if True, replace OCR text with canonical where similarity > 0.7

    Returns:
        VerificationReport with all matches and stats
    """
    report = VerificationReport(total_pages=total_pages)

    # Load canonical texts
    logger.info("Loading canonical texts...")
    canonical_texts = load_all_canonical()
    report.canonical_texts_loaded = len(canonical_texts)
    logger.info(f"Loaded {len(canonical_texts)} canonical texts")

    if not canonical_texts:
        report.errors.append("No canonical texts could be loaded")
        return report

    pages_matched = set()

    for page_num in range(1, total_pages + 1):
        f2_path = os.path.join(format2_dir, f"page_{page_num:04d}.txt")
        if not os.path.exists(f2_path):
            continue

        with open(f2_path, 'r', encoding='utf-8') as f:
            page_text = f.read()

        if not page_text.strip():
            continue

        page_matches = verify_page(page_text, canonical_texts)

        for match in page_matches:
            match.page_num = page_num
            report.matches.append(match)
            pages_matched.add(page_num)

            from app.config import settings
            if match.similarity >= settings.verify_high_confidence:
                report.high_confidence += 1
            elif match.similarity >= settings.verify_needs_review:
                report.needs_review += 1
            else:
                report.no_match += 1

            # Auto-patch if enabled and good match
            if auto_patch and match.similarity >= settings.verify_auto_patch and match.similarity < settings.canonical_patch_threshold:
                _patch_page(f2_path, page_text, match, canonical_texts)

    report.pages_with_matches = len(pages_matched)

    # Save report
    report_dict = {
        "total_pages": report.total_pages,
        "pages_with_matches": report.pages_with_matches,
        "canonical_texts_loaded": report.canonical_texts_loaded,
        "high_confidence": report.high_confidence,
        "needs_review": report.needs_review,
        "no_match": report.no_match,
        "errors": report.errors,
        "matches": [
            {
                "canonical_id": m.canonical_id,
                "canonical_name": m.canonical_name,
                "page_num": m.page_num,
                "similarity": m.similarity,
                "ocr_excerpt": m.ocr_excerpt[:200],
                "canonical_excerpt": m.canonical_excerpt[:200],
                "diff_summary": m.diff_lines[:20],
            }
            for m in report.matches
        ],
    }

    os.makedirs(os.path.dirname(report_path) if os.path.dirname(report_path) else '.', exist_ok=True)
    with open(report_path, 'w', encoding='utf-8') as f:
        json.dump(report_dict, f, ensure_ascii=False, indent=2)

    logger.info(
        f"Verification complete: {report.pages_with_matches} pages matched, "
        f"{report.high_confidence} high confidence, "
        f"{report.needs_review} need review"
    )

    return report


def _patch_page(
    f2_path: str,
    page_text: str,
    match: VerificationMatch,
    canonical_texts: list[CanonicalText],
):
    """Replace OCR text with canonical version for a matched prayer block."""
    ct = next((c for c in canonical_texts if c.id == match.canonical_id), None)
    if not ct:
        return

    # Find the anchor in the page
    anchor = None
    page_lower = page_text.lower()
    for phrase in ct.anchor_phrases:
        if phrase.lower() in page_lower:
            anchor = phrase
            break
    if not anchor:
        return

    # Extract canonical block
    canonical_block = _extract_prayer_block(ct.canonical, anchor, max_chars=2000)
    if not canonical_block:
        return

    # Find the OCR block boundaries in the page
    idx = page_lower.find(anchor.lower())
    if idx < 0:
        return

    # Find paragraph boundaries
    para_start = page_text.rfind('\n\n', 0, idx)
    if para_start < 0:
        para_start = max(0, idx - 50)
    else:
        para_start += 2

    # End: find next double-newline or end of extracted block
    ocr_block = _extract_prayer_block(page_text, anchor)
    para_end = para_start + len(ocr_block)

    # Replace
    patched = page_text[:para_start] + canonical_block.strip() + page_text[para_end:]

    # Write back
    with open(f2_path, 'w', encoding='utf-8') as f:
        f.write(patched)

    logger.info(f"Patched {f2_path} with canonical {ct.name} (similarity was {match.similarity})")
