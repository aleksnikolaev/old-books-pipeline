"""Kraken OCR provider — offline, free Church Slavonic recognition."""

import asyncio
import logging
import os
import threading
from pathlib import Path

from app.providers import OCRProvider, OCRResult

logger = logging.getLogger(__name__)


class KrakenOCR(OCRProvider):
    """Kraken OCR with Church Slavonic model + baseline segmentation (offline, free).

    Processes pages sequentially to avoid OOM on low-RAM servers.
    Models are loaded once and reused (singleton pattern with thread lock).
    """

    def __init__(
        self,
        model_path: str = "models/Cyr02full_best.mlmodel",
        seg_model_path: str = "models/blla.mlmodel",
    ):
        self.model_path = model_path
        self.seg_model_path = seg_model_path
        self._rec_model = None
        self._seg_model = None
        self._lock = threading.Lock()
        self._loaded = False

    def _ensure_models(self):
        """Load recognition and segmentation models once (thread-safe)."""
        if self._loaded:
            return

        with self._lock:
            if self._loaded:
                return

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

            self._loaded = True
            logger.info("Kraken models loaded (singleton)")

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
        import gc
        from PIL import Image
        from kraken import blla, rpred

        self._ensure_models()

        im = Image.open(image_path)

        # Baseline segmentation
        baseline_seg = blla.segment(im, model=self._seg_model)

        # Recognize
        pred = rpred.rpred(self._rec_model, im, baseline_seg)
        lines = [record.prediction for record in pred]

        # Free image memory
        im.close()
        gc.collect()

        return "\n".join(lines)
