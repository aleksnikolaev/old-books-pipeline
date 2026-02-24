"""Kraken OCR provider — offline, free Church Slavonic recognition."""

import asyncio
import logging
import os
from pathlib import Path

from app.providers import OCRProvider, OCRResult

logger = logging.getLogger(__name__)


class KrakenOCR(OCRProvider):
    """Kraken OCR with Church Slavonic model + baseline segmentation (offline, free)."""

    def __init__(
        self,
        model_path: str = "models/Cyr02full_best.mlmodel",
        seg_model_path: str = "models/blla.mlmodel",
    ):
        self.model_path = model_path
        self.seg_model_path = seg_model_path
        self._rec_model = None
        self._seg_model = None

    def _ensure_models(self):
        """Load recognition and segmentation models on first use."""
        if self._rec_model is not None:
            return

        # Download if missing
        if not os.path.exists(self.model_path):
            self._download_file(
                "https://zenodo.org/records/7755483/files/Cyr02full_best.mlmodel?download=1",
                self.model_path,
            )
        if not os.path.exists(self.seg_model_path):
            self._download_file(
                "https://zenodo.org/records/14602569/files/blla.mlmodel?download=1",
                self.seg_model_path,
            )

        from kraken.lib.models import load_any
        from kraken.lib.vgsl import TorchVGSLModel

        logger.info(f"Loading segmentation model: {self.seg_model_path}")
        self._seg_model = TorchVGSLModel.load_model(self.seg_model_path)

        logger.info(f"Loading recognition model: {self.model_path}")
        self._rec_model = load_any(self.model_path)

        logger.info("Kraken models loaded")

    def _download_file(self, url: str, path: str):
        """Download a file from URL."""
        import urllib.request
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        logger.info(f"Downloading {url} -> {path}")
        urllib.request.urlretrieve(url, path)
        logger.info("Download complete")

    async def ocr_page(self, image_path: str) -> OCRResult:
        """Run Kraken OCR on a page image. Returns format1 (Church Slavonic text)."""
        loop = asyncio.get_event_loop()
        text = await loop.run_in_executor(None, self._ocr_sync, image_path)
        return OCRResult(format1=text, format2="", cost=0.0)

    def _ocr_sync(self, image_path: str) -> str:
        """Synchronous OCR processing with baseline segmentation."""
        from PIL import Image
        from kraken import blla, rpred

        self._ensure_models()

        im = Image.open(image_path)

        # Baseline segmentation (NOT legacy pageseg which gives bbox)
        baseline_seg = blla.segment(im, model=self._seg_model)

        # Recognize using baseline segmentation
        pred = rpred.rpred(self._rec_model, im, baseline_seg)
        lines = [record.prediction for record in pred]

        return "\n".join(lines)
