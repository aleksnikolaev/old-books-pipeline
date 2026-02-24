"""Abstract base classes for OCR and Translation providers."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional


@dataclass
class OCRResult:
    """Result from OCR processing."""
    format1: str  # Church Slavonic transliteration
    format2: str  # Modern Russian translation
    cost: float = 0.0  # Estimated cost in USD


@dataclass
class TranslateResult:
    """Result from translation."""
    text: str  # Modern Russian
    cost: float = 0.0


class OCRProvider(ABC):
    """Abstract OCR provider."""

    @abstractmethod
    async def ocr_page(self, image_path: str) -> OCRResult:
        """Process a single page image and return OCR results."""
        ...


class TranslateProvider(ABC):
    """Abstract translation provider (Church Slavonic → Modern Russian)."""

    @abstractmethod
    async def translate(self, church_slavonic_text: str) -> TranslateResult:
        """Translate Church Slavonic text to modern Russian."""
        ...
