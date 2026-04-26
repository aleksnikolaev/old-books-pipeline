"""Vision AI OCR providers (Claude / OpenAI) — OCR + translation in one call."""

import asyncio
import base64
import os
from pathlib import Path

import httpx
import logging

import anthropic
import openai

from app.providers import OCRProvider, OCRResult
from app.book_classifier import BookType, get_prompt_for_book_type


FORMAT_SEPARATOR = "---FORMAT_SEPARATOR---"


def _load_prompt(book_type: BookType = BookType.GENERAL) -> str:
    return get_prompt_for_book_type(book_type)


def _encode_image(image_path: str) -> tuple[str, str]:
    """Read image and return (base64_data, media_type)."""
    ext = os.path.splitext(image_path)[1].lower()
    media_type = "image/jpeg" if ext in (".jpg", ".jpeg") else "image/png"
    with open(image_path, "rb") as f:
        data = base64.standard_b64encode(f.read()).decode("utf-8")
    return data, media_type


import re

# Lines to strip from AI output (headers, labels, markdown artifacts)
_JUNK_PATTERNS = [
    re.compile(r'^#{1,3}\s*(FORMAT|ФОРМАТ|Output|Выход)\s*\d*[:\s]', re.IGNORECASE),
    re.compile(r'^#{1,3}\s*(ТРАНСЛИТЕРАЦИЯ|ПЕРЕВОД|TRANSLITERATION|TRANSLATION)', re.IGNORECASE),
    re.compile(r'^\*\*(FORMAT|ФОРМАТ|ТРАНСЛИТЕРАЦИЯ|ПЕРЕВОД)', re.IGNORECASE),
]


def _clean_output(text: str) -> str:
    """Remove AI-generated headers and labels from output."""
    lines = text.split('\n')
    cleaned = []
    for line in lines:
        stripped = line.strip()
        if any(p.match(stripped) for p in _JUNK_PATTERNS):
            continue
        cleaned.append(line)
    return '\n'.join(cleaned).strip()


def _parse_response(text: str) -> tuple[str, str]:
    """Split response into format1 and format2."""
    if FORMAT_SEPARATOR in text:
        parts = text.split(FORMAT_SEPARATOR, 1)
        return _clean_output(parts[0]), _clean_output(parts[1])
    # Fallback: entire response is format2 (translated)
    return "", _clean_output(text)


class ClaudeVisionOCR(OCRProvider):
    """Claude Vision: OCR + translate in one call."""

    MAX_RETRIES = 3
    RETRY_BACKOFF = (5, 15, 30)

    def __init__(self, api_key: str, model: str = "claude-opus-4-20250514", book_type: BookType = BookType.GENERAL):
        self.client = anthropic.AsyncAnthropic(
            api_key=api_key,
            timeout=httpx.Timeout(180.0, connect=30.0),
        )
        self.model = model
        self.prompt = _load_prompt(book_type)
        self.book_type = book_type

    async def ocr_page(self, image_path: str) -> OCRResult:
        b64_data, media_type = _encode_image(image_path)

        last_error = None
        for attempt in range(self.MAX_RETRIES):
            try:
                response = await asyncio.wait_for(
                    self.client.messages.create(
                        model=self.model,
                        max_tokens=4096,
                        messages=[{
                            "role": "user",
                            "content": [
                                {
                                    "type": "image",
                                    "source": {
                                        "type": "base64",
                                        "media_type": media_type,
                                        "data": b64_data,
                                    },
                                },
                                {
                                    "type": "text",
                                    "text": self.prompt,
                                },
                            ],
                        }],
                    ),
                    timeout=180.0,
                )

                text = response.content[0].text
                format1, format2 = _parse_response(text)

                input_tokens = response.usage.input_tokens
                output_tokens = response.usage.output_tokens
                # Pricing per model (per 1M tokens)
                if "opus" in self.model:
                    cost = (input_tokens * 15.0 + output_tokens * 75.0) / 1_000_000
                else:  # sonnet
                    cost = (input_tokens * 3.0 + output_tokens * 15.0) / 1_000_000

                return OCRResult(format1=format1, format2=format2, cost=cost)

            except (asyncio.TimeoutError, anthropic.APITimeoutError, anthropic.APIConnectionError) as e:
                last_error = e
                if attempt < self.MAX_RETRIES - 1:
                    wait = self.RETRY_BACKOFF[attempt]
                    logging.getLogger(__name__).warning(
                        f"OCR attempt {attempt + 1} failed for {image_path}: {e}, retrying in {wait}s"
                    )
                    await asyncio.sleep(wait)
            except anthropic.RateLimitError as e:
                last_error = e
                if attempt < self.MAX_RETRIES - 1:
                    wait = self.RETRY_BACKOFF[attempt] * 2
                    logging.getLogger(__name__).warning(
                        f"Rate limited on {image_path}, waiting {wait}s"
                    )
                    await asyncio.sleep(wait)

        raise RuntimeError(f"OCR failed after {self.MAX_RETRIES} attempts for {image_path}: {last_error}")


class OpenAIVisionOCR(OCRProvider):
    """OpenAI GPT-4o Vision: OCR + translate in one call."""

    MAX_RETRIES = 3
    RETRY_BACKOFF = (5, 15, 30)

    def __init__(self, api_key: str, model: str = "gpt-4o", book_type: BookType = BookType.GENERAL):
        self.client = openai.AsyncOpenAI(api_key=api_key, timeout=httpx.Timeout(180.0, connect=30.0))
        self.model = model
        self.prompt = _load_prompt(book_type)
        self.book_type = book_type

    async def ocr_page(self, image_path: str) -> OCRResult:
        b64_data, media_type = _encode_image(image_path)

        last_error = None
        for attempt in range(self.MAX_RETRIES):
            try:
                response = await asyncio.wait_for(
                    self.client.chat.completions.create(
                        model=self.model,
                        max_tokens=4096,
                        messages=[{
                            "role": "user",
                            "content": [
                                {
                                    "type": "image_url",
                                    "image_url": {
                                        "url": f"data:{media_type};base64,{b64_data}",
                                        "detail": "high",
                                    },
                                },
                                {
                                    "type": "text",
                                    "text": self.prompt,
                                },
                            ],
                        }],
                    ),
                    timeout=180.0,
                )

                text = response.choices[0].message.content
                format1, format2 = _parse_response(text)

                usage = response.usage
                cost = (usage.prompt_tokens * 2.5 + usage.completion_tokens * 10.0) / 1_000_000

                return OCRResult(format1=format1, format2=format2, cost=cost)

            except (asyncio.TimeoutError, openai.APITimeoutError, openai.APIConnectionError) as e:
                last_error = e
                if attempt < self.MAX_RETRIES - 1:
                    wait = self.RETRY_BACKOFF[attempt]
                    logging.getLogger(__name__).warning(
                        f"OCR attempt {attempt + 1} failed for {image_path}: {e}, retrying in {wait}s"
                    )
                    await asyncio.sleep(wait)
            except openai.RateLimitError as e:
                last_error = e
                if attempt < self.MAX_RETRIES - 1:
                    wait = self.RETRY_BACKOFF[attempt] * 2
                    logging.getLogger(__name__).warning(
                        f"Rate limited on {image_path}, waiting {wait}s"
                    )
                    await asyncio.sleep(wait)

        raise RuntimeError(f"OCR failed after {self.MAX_RETRIES} attempts for {image_path}: {last_error}")
