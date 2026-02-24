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

logger = logging.getLogger(__name__)

# Active job tracking (one at a time)
_active_job: str | None = None


def is_busy() -> bool:
    return _active_job is not None


def get_ocr_provider(quality: Quality) -> OCRProvider:
    """Create OCR provider based on quality profile."""
    override = settings.ocr_provider

    if quality == Quality.MAXIMUM or override in ("claude_vision", "openai_vision"):
        if override == "openai_vision" and settings.openai_api_key:
            from app.ocr_vision import OpenAIVisionOCR
            return OpenAIVisionOCR(api_key=settings.openai_api_key)
        if settings.anthropic_api_key:
            from app.ocr_vision import ClaudeVisionOCR
            return ClaudeVisionOCR(api_key=settings.anthropic_api_key)
        if settings.openai_api_key:
            from app.ocr_vision import OpenAIVisionOCR
            return OpenAIVisionOCR(api_key=settings.openai_api_key)
        raise ValueError("No API key available for Vision OCR (need ANTHROPIC_API_KEY or OPENAI_API_KEY)")

    # standard / economy → Kraken
    from app.ocr_kraken import KrakenOCR
    return KrakenOCR(model_path=settings.kraken_model_path)


def get_translate_provider(quality: Quality) -> TranslateProvider | None:
    """Create translation provider based on quality profile. None for maximum (included in OCR)."""
    if quality == Quality.MAXIMUM:
        return None

    override = settings.translate_provider

    if override == "claude_sonnet" or (not override and quality == Quality.STANDARD):
        if settings.anthropic_api_key:
            from app.translate import ClaudeSonnetTranslator
            return ClaudeSonnetTranslator(api_key=settings.anthropic_api_key)
        # Fallback to OpenAI
        if settings.openai_api_key:
            from app.translate import OpenAIGPT4oTranslator
            return OpenAIGPT4oTranslator(api_key=settings.openai_api_key)

    if override == "gpt4o":
        from app.translate import OpenAIGPT4oTranslator
        return OpenAIGPT4oTranslator(api_key=settings.openai_api_key)

    if override == "claude_haiku":
        from app.translate import ClaudeHaikuTranslator
        return ClaudeHaikuTranslator(api_key=settings.anthropic_api_key)

    # economy default → GPT-4o mini
    if override == "gpt4o_mini" or (not override and quality == Quality.ECONOMY):
        if settings.openai_api_key:
            from app.translate import GPT4oMiniTranslator
            return GPT4oMiniTranslator(api_key=settings.openai_api_key)
        # Fallback to Claude Haiku
        if settings.anthropic_api_key:
            from app.translate import ClaudeHaikuTranslator
            return ClaudeHaikuTranslator(api_key=settings.anthropic_api_key)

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

        # Step 2: OCR
        job.status = JobStatus.OCR
        job.step = "Running OCR..."
        job.save(settings.jobs_dir)

        ocr_provider = get_ocr_provider(quality)
        translator = get_translate_provider(quality)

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
                    # Write error marker so page can be retried
                    raise

        # Process pages with concurrency control
        tasks = [process_page(p) for p in range(1, total_pages + 1)]
        await asyncio.gather(*tasks, return_exceptions=True)

        logger.info(f"Job {job.job_id}: OCR complete, cost=${total_cost:.4f}")

        # Step 3: Build HTML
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

        # Step 4: Build PDF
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
