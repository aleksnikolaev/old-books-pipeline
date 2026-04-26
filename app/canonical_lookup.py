"""Canonical text lookup — match OCR output against local reference library.

Instead of translating each page from scratch, identify which known prayer/text
it is and substitute the canonical modern Russian version.

The reference library is built from accepted client deliverables (e.g., the
Часослов format2 files that the client approved).
"""

import difflib
import json
import logging
import os
import re
from dataclasses import dataclass, field
from typing import Optional

logger = logging.getLogger(__name__)


@dataclass
class CanonicalEntry:
    """A chunk of canonical text with its incipit (first words) for matching."""
    id: str
    name: str
    incipit: str           # first ~50 words, normalized, for fuzzy matching
    full_text: str         # the canonical modern Russian text
    source_page: int = 0   # page number in the reference book


@dataclass
class LookupResult:
    """Result of a canonical lookup for one page."""
    matched: bool = False
    canonical_id: str = ""
    canonical_name: str = ""
    similarity: float = 0.0
    canonical_text: str = ""
    source_page: int = 0


# ---------------------------------------------------------------------------
# Normalization
# ---------------------------------------------------------------------------

def normalize(text: str) -> str:
    """Normalize text for comparison: lowercase, strip rubrics, collapse whitespace."""
    text = re.sub(r'\[/?(?:rubric|рубрика)\]', '', text)
    text = re.sub(r'\s+', ' ', text)
    text = text.strip().lower()
    text = text.replace('ё', 'е')
    text = text.replace('–', '-').replace('—', '-')
    return text


def extract_incipit(text: str, words: int = 40) -> str:
    """Extract first N meaningful words from text (skip rubrics, blanks)."""
    clean = re.sub(r'\[/?(?:rubric|рубрика)\]', '', text)
    clean = re.sub(r'^\s*(ПОВЕЧЕРНИЦА|МОЛИТВЫ|По всех днях|НАЧАЛО|ПРАВИЛО|ОГЛАВЛЕНИЕ)\.?\s*', '', clean, flags=re.IGNORECASE)
    clean = re.sub(r'\s+', ' ', clean).strip()
    word_list = clean.split()
    return ' '.join(word_list[:words])


# ---------------------------------------------------------------------------
# Build reference library from format2 directory
# ---------------------------------------------------------------------------

def build_library(format2_dir: str, total_pages: int) -> list[CanonicalEntry]:
    """Build a canonical text library from an accepted format2 directory.

    Each page becomes one entry in the library.
    """
    library = []

    for page_num in range(1, total_pages + 1):
        fpath = os.path.join(format2_dir, f"page_{page_num:04d}.txt")
        if not os.path.exists(fpath):
            continue
        with open(fpath, 'r', encoding='utf-8') as f:
            text = f.read().strip()

        if not text or text == '[NO TEXT]' or len(text) < 30:
            continue

        incipit = extract_incipit(text)
        if len(incipit) < 10:
            continue

        entry = CanonicalEntry(
            id=f"ref_p{page_num:04d}",
            name=f"Reference page {page_num}",
            incipit=normalize(incipit),
            full_text=text,
            source_page=page_num,
        )
        library.append(entry)

    return library


def save_library(library: list[CanonicalEntry], path: str):
    """Save library to JSON for caching."""
    data = []
    for entry in library:
        data.append({
            'id': entry.id,
            'name': entry.name,
            'incipit': entry.incipit,
            'full_text': entry.full_text,
            'source_page': entry.source_page,
        })
    os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False)
    logger.info(f"Saved canonical library: {len(library)} entries to {path}")


def load_library(path: str) -> list[CanonicalEntry]:
    """Load library from JSON cache."""
    if not os.path.exists(path):
        return []
    with open(path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    library = []
    for item in data:
        library.append(CanonicalEntry(
            id=item['id'],
            name=item.get('name', ''),
            incipit=item['incipit'],
            full_text=item['full_text'],
            source_page=item.get('source_page', 0),
        ))
    return library


# ---------------------------------------------------------------------------
# Lookup: match OCR page against library
# ---------------------------------------------------------------------------

def lookup_page(page_text: str, library: list[CanonicalEntry],
                threshold: float = None) -> LookupResult:
    """Find the best matching canonical entry for a page of OCR text.

    Args:
        page_text: The OCR'd format2 text of one page.
        library: The canonical reference library.
        threshold: Minimum similarity ratio to consider a match.

    Returns:
        LookupResult with best match (or matched=False if none found).
    """
    from app.config import settings
    if threshold is None:
        threshold = settings.canonical_match_threshold

    page_incipit = normalize(extract_incipit(page_text))

    if len(page_incipit) < 10:
        return LookupResult()

    best_match = None
    best_ratio = 0.0

    for entry in library:
        # Quick length check — skip if incipits are wildly different lengths
        len_ratio = len(page_incipit) / max(len(entry.incipit), 1)
        if len_ratio < 0.3 or len_ratio > 3.0:
            continue

        # Compare incipits (first ~40 words)
        compare_len = min(len(page_incipit), len(entry.incipit), 300)
        ratio = difflib.SequenceMatcher(
            None,
            page_incipit[:compare_len],
            entry.incipit[:compare_len],
        ).ratio()

        if ratio > best_ratio:
            best_ratio = ratio
            best_match = entry

    if best_match and best_ratio >= threshold:
        return LookupResult(
            matched=True,
            canonical_id=best_match.id,
            canonical_name=best_match.name,
            similarity=round(best_ratio, 3),
            canonical_text=best_match.full_text,
            source_page=best_match.source_page,
        )

    return LookupResult()


def lookup_and_patch_dir(
    format2_dir: str,
    total_pages: int,
    library: list[CanonicalEntry],
    threshold: float = None,
) -> dict:
    """Run canonical lookup on all pages and patch matches.

    Returns stats dict with counts.
    """
    from app.config import settings
    if threshold is None:
        threshold = settings.canonical_match_threshold

    stats = {'total': 0, 'matched': 0, 'patched': 0, 'skipped': 0}

    for page_num in range(1, total_pages + 1):
        f2_path = os.path.join(format2_dir, f"page_{page_num:04d}.txt")
        if not os.path.exists(f2_path):
            continue

        with open(f2_path, 'r', encoding='utf-8') as f:
            page_text = f.read()

        if not page_text.strip() or page_text.strip() == '[NO TEXT]':
            continue

        stats['total'] += 1

        result = lookup_page(page_text, library, threshold)

        if result.matched:
            stats['matched'] += 1

            # Only patch if similarity < threshold (if already near-perfect, don't touch)
            if result.similarity < settings.canonical_patch_threshold:
                with open(f2_path, 'w', encoding='utf-8') as f:
                    f.write(result.canonical_text)
                stats['patched'] += 1
                logger.info(
                    f"Page {page_num}: matched {result.canonical_name} "
                    f"(sim={result.similarity}), patched from ref page {result.source_page}"
                )
            else:
                stats['skipped'] += 1
                logger.debug(
                    f"Page {page_num}: matched {result.canonical_name} "
                    f"(sim={result.similarity}), already good — skipped"
                )
        else:
            logger.debug(f"Page {page_num}: no canonical match found")

    logger.info(
        f"Canonical lookup: {stats['matched']}/{stats['total']} pages matched, "
        f"{stats['patched']} patched, {stats['skipped']} already good"
    )
    return stats
