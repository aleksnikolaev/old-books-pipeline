"""Kraken OCR provider — offline, free Church Slavonic recognition."""

import asyncio
import logging
import os
from pathlib import Path

from app.providers import OCRProvider, OCRResult

logger = logging.getLogger(__name__)


class KrakenOCR(OCRProvider):
    """Kraken OCR with Church Slavonic model (offline, free)."""

    def __init__(self, model_path: str = "models/Cyr02full_best.mlmodel"):
        self.model_path = model_path
        self._model = None

    def _ensure_model(self):
        """Load Kraken model on first use."""
        if self._model is not None:
            return

        if not os.path.exists(self.model_path):
            logger.info("Downloading Kraken Church Slavonic model...")
            self._download_model()

        from kraken.lib.models import load_any
        logger.info(f"Loading Kraken model from {self.model_path}")
        self._model = load_any(self.model_path)
        logger.info("Kraken model loaded")

    def _download_model(self):
        """Download the Cyr02full model from Zenodo."""
        import urllib.request
        # Cyr02full_best — Church Slavonic + Old Russian model
        url = "https://zenodo.org/records/7755483/files/Cyr02full_best.mlmodel?download=1"
        os.makedirs(os.path.dirname(self.model_path) or ".", exist_ok=True)
        logger.info(f"Downloading {url} -> {self.model_path}")
        urllib.request.urlretrieve(url, self.model_path)
        logger.info("Download complete")

    async def ocr_page(self, image_path: str) -> OCRResult:
        """Run Kraken OCR on a page image. Returns format1 (Church Slavonic text)."""
        loop = asyncio.get_event_loop()
        text = await loop.run_in_executor(None, self._ocr_sync, image_path)
        # Kraken produces Church Slavonic text (format1).
        # format2 will be filled by TranslateProvider.
        return OCRResult(format1=text, format2="", cost=0.0)

    def _ocr_sync(self, image_path: str) -> str:
        """Synchronous OCR processing."""
        from PIL import Image
        from kraken import binarization, pageseg, rpred

        self._ensure_model()

        im = Image.open(image_path)

        # Binarize
        bw_im = binarization.nlbin(im)

        # Segment
        segments = pageseg.segment(bw_im)

        # Recognize
        pred = rpred.rpred(self._model, bw_im, segments)
        lines = [record.prediction for record in pred]

        return "\n".join(lines)
