# Old Books Pipeline

OCR and translation pipeline for scanned Church Slavonic books — turns page images of pre-reform Cyrillic print into transliterated text, modern Russian, and a typeset PDF.

Built for early printed books set in *poluustav* (semi-uncial), where general-purpose OCR fails: ligatures, titlo abbreviations, superscript letters, red-line rubrics, and letter-numerals that are not Arabic digits.

## Why not just run Tesseract

Pre-reform Cyrillic breaks the usual assumptions:

- **Titlo abbreviations** — words contract under a diacritic and must be expanded from context, not read glyph by glyph.
- **Letter-numerals** — numbers are written with letters (аi, вi …), so a naive reader turns dates and page references into nonsense words.
- **Rubrication** — red lines carry structure (section starts, liturgical directions). Losing colour loses the document outline.
- **Layout** — calendar tables and running headers must not be merged into flowing paragraphs.

The pipeline handles these as explicit stages rather than hoping a single OCR pass gets them right.

## Pipeline

```
PDF ──▶ page extraction (PyMuPDF, 200 DPI)
     ──▶ book classification          # what kind of book is this
     ──▶ OCR                          # Kraken (local model) or a vision model
     ──▶ content classification       # headings, rubrics, tables, body text
     ──▶ canonical verification       # match against known texts, patch high-confidence hits
     ──▶ translation / modernization  # to contemporary Russian
     ──▶ HTML build ──▶ PDF (WeasyPrint)
```

Each stage is a module under `app/`. Pages are processed concurrently (`max_concurrency`, default 5) with timeout and backoff retry on provider calls.

### OCR backends

| Backend | Use |
|---|---|
| **Kraken** | Local segmentation + recognition, no API cost. Model path via `KRAKEN_MODEL_PATH`. |
| **Vision model** | Claude or OpenAI vision, driven by prompts in `app/prompts/`. Higher accuracy on damaged scans. |

Backend selection follows the quality profile (`economy` / `standard` / `maximum`) and the detected book type; either can be pinned with `OCR_PROVIDER` / `TRANSLATE_PROVIDER`.

### Canonical verification

Liturgical books repeat texts that already exist in established editions. `verify_canonical.py` matches each OCR'd page against a reference library and reports a confidence score; above `canonical_patch_threshold` (0.95) the OCR output is patched from the reference, between 0.50 and 0.85 the page is flagged for review.

`canonical_library.json` in this repo is a **10-page sample** (pages 2–11) so the verification path runs out of the box. Point `CANONICAL_LIBRARY_PATH` at your own library to use it for real — same schema: `id`, `name`, `incipit`, `full_text`, `source_page`.

## Output

Three renderings of the same source:

1. **Transliteration** — Church Slavonic set in the Ponomar typeface, bundled in `fonts/`.
2. **Modern Russian** — translated and modernized, DejaVu Serif.
3. **Book layout** — A4, title page, table of contents, drop caps, red rubrics, hyphenation, orphan/widow control.

## Quickstart

```bash
git clone https://github.com/aleksnikolaev/old-books-pipeline.git
cd old-books-pipeline
cp .env.example .env      # add at least one provider key
docker compose up -d
```

Open `http://localhost:8080` — upload a PDF, watch stage progress, download results.

Without Docker:

```bash
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8080
```

## API

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/api/upload` | Upload a PDF, start a job |
| `POST` | `/api/process` | Process a file already on the server |
| `GET` | `/api/status/{job_id}` | Stage, progress, running cost |
| `GET` | `/api/jobs` | All jobs |
| `POST` | `/api/retry/{job_id}` | Retry a failed job |
| `POST` | `/api/cancel/{job_id}` | Cancel a running job |
| `GET` | `/api/verification/{job_id}` | Per-page canonical match report |
| `GET` | `/api/download/{job_id}` | Output bundle |
| `GET` | `/api/profiles` | Available quality profiles |

`/api/process` only accepts paths under `allowed_paths` (path traversal guard).

## Configuration

Everything lives in `.env` — see `.env.example`. Notable settings in `app/config.py`:

- `DEFAULT_QUALITY` — `economy` | `standard` | `maximum`
- `MAX_CONCURRENCY` — parallel page workers (default 5)
- `EXTRACT_DPI` — page rasterization DPI (default 200)
- `API_TIMEOUT`, `MAX_RETRIES`, `RETRY_BACKOFF` — provider call resilience
- Canonical thresholds — `canonical_match_threshold`, `canonical_patch_threshold`, `verify_*`

Per-model pricing is declared in `config.py`, so job cost is computed from the model actually used rather than a hardcoded rate.

## Deployment

`deploy.sh` provisions a single host; `systemd/old-books-pipeline.service` runs it as a unit. The compose file caps memory at 2 GB and mounts `jobs/` and `models/` as volumes.

Run it behind a reverse proxy or bind to loopback — there is no authentication on the endpoints.

## Notes

- WeasyPrint is pinned to `60.2` with `pydyf==0.10.0`. Later versions break PDF writing — the reason is recorded in `requirements.txt`.
- Kraken models are downloaded on first run into `models/`, which is gitignored.
- A 479-page book at `standard` quality is a multi-hour job; the UI is built around long-running work, not request/response.

## Claude plugin

The reading rules are also packaged as a plugin for Claude, without the service: attach a page image and get a transliteration and a translation. See [`plugins/church-slavonic-reader`](plugins/church-slavonic-reader/README.md).

## Fonts

Bundled in `fonts/`, each under its own licence — the MIT licence of this repository does not apply to them.

| Font | Used for | Author | Licence |
|---|---|---|---|
| **Ponomar** 1.302 | Church Slavonic transliteration | Aleksandr Andreev, Nikita Simmons and others — [Slavonic Computing Initiative](https://sci.ponomar.net/) | SIL Open Font License 1.1 — [`fonts/OFL-Ponomar.txt`](fonts/OFL-Ponomar.txt) |
| **DejaVu Serif** | Modern Russian output | DejaVu Fonts project, from Bitstream Vera | [`fonts/LICENSE-DejaVu.txt`](fonts/LICENSE-DejaVu.txt) |

Ponomar is the reason the transliterated output is readable at all: it carries the pre-reform glyph set, titlo diacritics and letter-numerals that general-purpose Cyrillic faces lack. Upstream: [slavonic/ponomar](https://github.com/slavonic/ponomar), [typiconman/fonts-cu](https://github.com/typiconman/fonts-cu).

## License

MIT — see [LICENSE](LICENSE).
