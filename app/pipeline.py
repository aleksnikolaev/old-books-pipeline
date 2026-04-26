"""Pipeline orchestrator — quality-aware routing from PDF to translated PDF."""

import asyncio
import logging
import os
from pathlib import Path

from app.config import Quality, settings
from app.models import JobState, JobStatus
from app.providers import OCRProvider, TranslateProvider
from app.extract_pages import extract_pages
from app.build_html import build_combined_html
from app.html_to_pdf import html_to_pdf
from app.verify_canonical import verify_format2
from app.book_classifier import BookType, classify_book_from_dir, BOOK_TYPE_LABELS
from app.canonical_lookup import load_library, lookup_and_patch_dir
from app.modernize import modernize_dir

logger = logging.getLogger(__name__)

# Active job tracking (one at a time)
_active_job: str | None = None


def is_busy() -> bool:
    return _active_job is not None


def get_ocr_provider(quality: Quality, book_type: BookType = BookType.GENERAL) -> OCRProvider:
    """Create OCR provider based on quality profile and book type."""
    override = settings.ocr_provider

    if quality == Quality.MAXIMUM or override in ("claude_vision", "openai_vision"):
        if override == "openai_vision" and settings.openai_api_key:
            from app.ocr_vision import OpenAIVisionOCR
            return OpenAIVisionOCR(api_key=settings.openai_api_key, book_type=book_type)
        if settings.anthropic_api_key:
            from app.ocr_vision import ClaudeVisionOCR
            return ClaudeVisionOCR(api_key=settings.anthropic_api_key, book_type=book_type)
        if settings.openai_api_key:
            from app.ocr_vision import OpenAIVisionOCR
            return OpenAIVisionOCR(api_key=settings.openai_api_key, book_type=book_type)
        raise ValueError("No API key available for Vision OCR (need ANTHROPIC_API_KEY or OPENAI_API_KEY)")

    # standard / economy → Kraken (book_type not relevant for OCR, only for translation)
    from app.ocr_kraken import KrakenOCR
    return KrakenOCR(model_path=settings.kraken_model_path)


def get_translate_provider(quality: Quality, book_type: BookType = BookType.GENERAL) -> TranslateProvider | None:
    """Create translation provider based on quality profile. None for maximum (included in OCR)."""
    if quality == Quality.MAXIMUM:
        return None

    override = settings.translate_provider

    if override == "claude_sonnet" or (not override and quality == Quality.STANDARD):
        if settings.anthropic_api_key:
            from app.translate import ClaudeSonnetTranslator
            return ClaudeSonnetTranslator(api_key=settings.anthropic_api_key, book_type=book_type)
        # Fallback to OpenAI
        if settings.openai_api_key:
            from app.translate import OpenAIGPT4oTranslator
            return OpenAIGPT4oTranslator(api_key=settings.openai_api_key, book_type=book_type)

    if override == "gpt4o":
        from app.translate import OpenAIGPT4oTranslator
        return OpenAIGPT4oTranslator(api_key=settings.openai_api_key, book_type=book_type)

    if override == "claude_haiku":
        from app.translate import ClaudeHaikuTranslator
        return ClaudeHaikuTranslator(api_key=settings.anthropic_api_key, book_type=book_type)

    # economy default → GPT-4o mini
    if override == "gpt4o_mini" or (not override and quality == Quality.ECONOMY):
        if settings.openai_api_key:
            from app.translate import GPT4oMiniTranslator
            return GPT4oMiniTranslator(api_key=settings.openai_api_key, book_type=book_type)
        # Fallback to Claude Haiku
        if settings.anthropic_api_key:
            from app.translate import ClaudeHaikuTranslator
            return ClaudeHaikuTranslator(api_key=settings.anthropic_api_key, book_type=book_type)

    raise ValueError("No API key available for translation")


async def run_pipeline(job: JobState):
    """Run the full pipeline for a job."""
    global _active_job
    _active_job = job.job_id

    job_dir = os.path.join(settings.jobs_dir, job.job_id)
    pages_dir = os.path.join(job_dir, "pages")
    format1_dir = os.path.join(job_dir, "format1")
    format2_dir = os.path.join(job_dir, "format2")
    pdf_path = os.path.join(job_dir, "input.pdf")
    html_path = os.path.join(job_dir, "output.html")
    output_pdf = os.path.join(job_dir, "output.pdf")

    os.makedirs(format1_dir, exist_ok=True)
    os.makedirs(format2_dir, exist_ok=True)

    quality = Quality(job.quality)

    try:
        # Step 1: Extract pages (skip if already done — resume support)
        existing_pages = [f for f in os.listdir(pages_dir) if f.endswith('.jpg')] if os.path.exists(pages_dir) else []
        if existing_pages:
            total_pages = len(existing_pages)
            logger.info(f"Job {job.job_id}: reusing {total_pages} extracted pages")
        else:
            job.status = JobStatus.EXTRACTING
            job.step = "Extracting pages from PDF..."
            job.save(settings.jobs_dir)
            total_pages = await extract_pages(pdf_path, pages_dir)
            logger.info(f"Job {job.job_id}: extracted {total_pages} pages")

        job.total_pages = total_pages
        job.save(settings.jobs_dir)

        # Step 2: Book type detection
        # First pass: OCR first 3 pages with generic prompt to classify book type
        book_type = BookType.GENERAL
        generic_ocr = get_ocr_provider(quality, BookType.GENERAL)
        sample_pages = min(total_pages, 5)

        job.status = JobStatus.OCR
        job.step = "Detecting book type..."
        job.save(settings.jobs_dir)

        for p in range(1, sample_pages + 1):
            f2_path = os.path.join(format2_dir, f"page_{p:04d}.txt")
            if os.path.exists(f2_path) and os.path.getsize(f2_path) > 0:
                continue
            image_path = os.path.join(pages_dir, f"page_{p:04d}.jpg")
            if not os.path.exists(image_path):
                continue
            try:
                ocr_result = await generic_ocr.ocr_page(image_path)
                if ocr_result.format1:
                    f1_path = os.path.join(format1_dir, f"page_{p:04d}.txt")
                    with open(f1_path, 'w', encoding='utf-8') as f:
                        f.write(ocr_result.format1)
                if ocr_result.format2:
                    with open(f2_path, 'w', encoding='utf-8') as f:
                        f.write(ocr_result.format2)
                job.current_page = p
                job.estimated_cost = ocr_result.cost
                job.save(settings.jobs_dir)
            except Exception as e:
                logger.warning(f"Job {job.job_id}: sample page {p} failed: {e}")

        # Use saved book_type if resuming, otherwise classify
        if job.book_type and job.book_type != "general":
            book_type = BookType(job.book_type)
            logger.info(f"Job {job.job_id}: resumed with book type = {book_type.value}")
        else:
            book_type = classify_book_from_dir(format2_dir, total_pages)
            job.book_type = book_type.value
            job.save(settings.jobs_dir)
        logger.info(f"Job {job.job_id}: book type = {book_type.value} ({BOOK_TYPE_LABELS[book_type]})")

        # Step 3: OCR remaining pages with type-specific prompt
        job.step = f"OCR ({BOOK_TYPE_LABELS[book_type]})..."
        job.save(settings.jobs_dir)

        ocr_provider = get_ocr_provider(quality, book_type)
        translator = get_translate_provider(quality, book_type)

        # Kraken OCR = CPU-bound, sequential to avoid OOM.
        # Vision AI = I/O-bound, can parallelize.
        from app.ocr_kraken import KrakenOCR
        is_local_ocr = isinstance(ocr_provider, KrakenOCR)
        max_concurrent = 1 if is_local_ocr else settings.max_concurrency
        semaphore = asyncio.Semaphore(max_concurrent)
        total_cost = 0.0

        async def process_page(page_num: int):
            nonlocal total_cost

            f1_path = os.path.join(format1_dir, f"page_{page_num:04d}.txt")
            f2_path = os.path.join(format2_dir, f"page_{page_num:04d}.txt")

            # Skip if already processed (resume support)
            if os.path.exists(f2_path) and os.path.getsize(f2_path) > 0:
                return

            image_path = os.path.join(pages_dir, f"page_{page_num:04d}.jpg")
            if not os.path.exists(image_path):
                return

            async with semaphore:
                try:
                    # OCR
                    logger.info(f"Job {job.job_id}: OCR page {page_num}/{total_pages}")
                    ocr_result = await ocr_provider.ocr_page(image_path)
                    total_cost += ocr_result.cost

                    # Save format1
                    if ocr_result.format1:
                        with open(f1_path, 'w', encoding='utf-8') as f:
                            f.write(ocr_result.format1)

                    # Update progress after OCR (before translation)
                    job.current_page = page_num
                    job.estimated_cost = total_cost
                    job.save(settings.jobs_dir)

                    # Translate if needed (standard/economy)
                    if translator and ocr_result.format1 and not ocr_result.format2:
                        job.status = JobStatus.TRANSLATING
                        translate_result = await translator.translate(ocr_result.format1)
                        total_cost += translate_result.cost
                        with open(f2_path, 'w', encoding='utf-8') as f:
                            f.write(translate_result.text)
                        job.estimated_cost = total_cost
                        job.save(settings.jobs_dir)
                    elif ocr_result.format2:
                        # Vision AI: format2 already included
                        with open(f2_path, 'w', encoding='utf-8') as f:
                            f.write(ocr_result.format2)

                except Exception as e:
                    logger.error(f"Job {job.job_id}: page {page_num} failed: {e}")

        # Process pages in batches to avoid creating thousands of coroutines
        batch_size = max_concurrent * 4
        failed_pages = []
        for batch_start in range(1, total_pages + 1, batch_size):
            batch_end = min(batch_start + batch_size, total_pages + 1)
            tasks = [process_page(p) for p in range(batch_start, batch_end)]
            results = await asyncio.gather(*tasks, return_exceptions=True)
            for i, result in enumerate(results):
                if isinstance(result, Exception):
                    failed_pages.append(batch_start + i)

        if failed_pages:
            logger.warning(f"Job {job.job_id}: {len(failed_pages)} pages failed: {failed_pages[:20]}...")

        logger.info(f"Job {job.job_id}: OCR complete, cost=${total_cost:.4f}")

        # Step 3a: Canonical lookup — replace OCR text with known canonical versions
        job.step = "Matching against canonical text library..."
        job.save(settings.jobs_dir)

        canonical_lib = load_library(settings.canonical_library_path)
        if canonical_lib:
            lookup_stats = lookup_and_patch_dir(
                format2_dir=format2_dir,
                total_pages=total_pages,
                library=canonical_lib,
                threshold=0.55,
            )
            logger.info(
                f"Job {job.job_id}: canonical lookup — "
                f"{lookup_stats['matched']}/{lookup_stats['total']} matched, "
                f"{lookup_stats['patched']} patched"
            )
        else:
            logger.info(f"Job {job.job_id}: no canonical library found, skipping lookup")

        # Step 3b: Modernize — convert remaining Church Slavonic forms to modern Russian
        job.step = "Modernizing to contemporary Russian..."
        job.save(settings.jobs_dir)

        modernized_count = modernize_dir(format2_dir, total_pages)
        logger.info(f"Job {job.job_id}: modernized {modernized_count} pages")

        # Step 3c: Verify against canonical texts (azbyka.ru, orthlib.info)
        job.status = JobStatus.VERIFYING
        job.step = "Verifying against canonical liturgical texts..."
        job.save(settings.jobs_dir)

        verify_report_path = os.path.join(job_dir, "verification_report.json")
        try:
            verify_report = await verify_format2(
                format2_dir=format2_dir,
                total_pages=total_pages,
                report_path=verify_report_path,
                auto_patch=True,
            )
            logger.info(
                f"Job {job.job_id}: verification done — "
                f"{verify_report.pages_with_matches} pages matched, "
                f"{verify_report.high_confidence} high confidence, "
                f"{verify_report.needs_review} need review"
            )
        except Exception as e:
            logger.warning(f"Job {job.job_id}: verification failed (non-fatal): {e}")
            # Verification is non-fatal — continue to HTML build

        # Step 4: Build HTML
        job.status = JobStatus.BUILDING_HTML
        job.step = "Building book HTML..."
        job.save(settings.jobs_dir)

        build_combined_html(
            format2_dir=format2_dir,
            output_path=html_path,
            total_pages=total_pages,
            title=job.title,
        )
        logger.info(f"Job {job.job_id}: HTML built")

        # Step 5: Build PDF
        job.status = JobStatus.BUILDING_PDF
        job.step = "Rendering PDF..."
        job.save(settings.jobs_dir)

        loop = asyncio.get_event_loop()
        await loop.run_in_executor(
            None,
            html_to_pdf,
            html_path,
            output_pdf,
            settings.fonts_dir,
        )
        logger.info(f"Job {job.job_id}: PDF built")

        # Done
        job.status = JobStatus.DONE
        job.step = "Complete"
        job.estimated_cost = total_cost
        job.save(settings.jobs_dir)
        logger.info(f"Job {job.job_id}: DONE (cost=${total_cost:.4f})")

    except Exception as e:
        logger.exception(f"Job {job.job_id}: pipeline error")
        job.status = JobStatus.ERROR
        job.error = str(e)
        job.step = "Error"
        job.save(settings.jobs_dir)

    finally:
        _active_job = None
