"""Vision AI OCR providers (Claude / OpenAI) — OCR + translation in one call."""

import asyncio
import base64
import os
from pathlib import Path

import anthropic
import openai

from app.providers import OCRProvider, OCRResult


PROMPT_PATH = Path(__file__).parent / "prompts" / "ocr_vision.md"
FORMAT_SEPARATOR = "---FORMAT_SEPARATOR---"


def _load_prompt() -> str:
    return PROMPT_PATH.read_text(encoding="utf-8")


def _encode_image(image_path: str) -> tuple[str, str]:
    """Read image and return (base64_data, media_type)."""
    ext = os.path.splitext(image_path)[1].lower()
    media_type = "image/jpeg" if ext in (".jpg", ".jpeg") else "image/png"
    with open(image_path, "rb") as f:
        data = base64.standard_b64encode(f.read()).decode("utf-8")
    return data, media_type


def _parse_response(text: str) -> tuple[str, str]:
    """Split response into format1 and format2."""
    if FORMAT_SEPARATOR in text:
        parts = text.split(FORMAT_SEPARATOR, 1)
        return parts[0].strip(), parts[1].strip()
    # Fallback: entire response is format2 (translated)
    return "", text.strip()


class ClaudeVisionOCR(OCRProvider):
    """Claude Vision: OCR + translate in one call."""

    def __init__(self, api_key: str, model: str = "claude-sonnet-4-20250514"):
        self.client = anthropic.AsyncAnthropic(api_key=api_key)
        self.model = model
        self.prompt = _load_prompt()

    async def ocr_page(self, image_path: str) -> OCRResult:
        b64_data, media_type = _encode_image(image_path)

        response = await self.client.messages.create(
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
        )

        text = response.content[0].text
        format1, format2 = _parse_response(text)

        # Estimate cost (Claude Sonnet: ~$3/M input, $15/M output)
        input_tokens = response.usage.input_tokens
        output_tokens = response.usage.output_tokens
        cost = (input_tokens * 3.0 + output_tokens * 15.0) / 1_000_000

        return OCRResult(format1=format1, format2=format2, cost=cost)


class OpenAIVisionOCR(OCRProvider):
    """OpenAI GPT-4o Vision: OCR + translate in one call."""

    def __init__(self, api_key: str, model: str = "gpt-4o"):
        self.client = openai.AsyncOpenAI(api_key=api_key)
        self.model = model
        self.prompt = _load_prompt()

    async def ocr_page(self, image_path: str) -> OCRResult:
        b64_data, media_type = _encode_image(image_path)

        response = await self.client.chat.completions.create(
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
        )

        text = response.choices[0].message.content
        format1, format2 = _parse_response(text)

        # Estimate cost (GPT-4o: ~$2.50/M input, $10/M output)
        usage = response.usage
        cost = (usage.prompt_tokens * 2.5 + usage.completion_tokens * 10.0) / 1_000_000

        return OCRResult(format1=format1, format2=format2, cost=cost)
