"""LLM translation providers: Church Slavonic → Modern Russian."""

from pathlib import Path

import anthropic
import openai

from app.providers import TranslateProvider, TranslateResult
from app.book_classifier import BookType, get_translate_prompt_for_book_type


def _load_prompt(book_type: BookType = BookType.GENERAL) -> str:
    return get_translate_prompt_for_book_type(book_type)


class ClaudeSonnetTranslator(TranslateProvider):
    """Claude Sonnet for high-quality translation."""

    def __init__(self, api_key: str, model: str = "claude-sonnet-4-20250514", book_type: BookType = BookType.GENERAL):
        self.client = anthropic.AsyncAnthropic(api_key=api_key)
        self.model = model
        self.system_prompt = _load_prompt(book_type)

    async def translate(self, church_slavonic_text: str) -> TranslateResult:
        response = await self.client.messages.create(
            model=self.model,
            max_tokens=4096,
            system=self.system_prompt,
            messages=[{
                "role": "user",
                "content": church_slavonic_text,
            }],
        )

        text = response.content[0].text
        cost = (response.usage.input_tokens * 3.0 + response.usage.output_tokens * 15.0) / 1_000_000
        return TranslateResult(text=text, cost=cost)


class ClaudeHaikuTranslator(TranslateProvider):
    """Claude Haiku for economy translation."""

    def __init__(self, api_key: str, model: str = "claude-haiku-4-5-20251001", book_type: BookType = BookType.GENERAL):
        self.client = anthropic.AsyncAnthropic(api_key=api_key)
        self.model = model
        self.system_prompt = _load_prompt(book_type)

    async def translate(self, church_slavonic_text: str) -> TranslateResult:
        response = await self.client.messages.create(
            model=self.model,
            max_tokens=4096,
            system=self.system_prompt,
            messages=[{
                "role": "user",
                "content": church_slavonic_text,
            }],
        )

        text = response.content[0].text
        cost = (response.usage.input_tokens * 0.80 + response.usage.output_tokens * 4.0) / 1_000_000
        return TranslateResult(text=text, cost=cost)


class OpenAIGPT4oTranslator(TranslateProvider):
    """GPT-4o for standard-quality translation."""

    def __init__(self, api_key: str, model: str = "gpt-4o", book_type: BookType = BookType.GENERAL):
        self.client = openai.AsyncOpenAI(api_key=api_key)
        self.model = model
        self.system_prompt = _load_prompt(book_type)

    async def translate(self, church_slavonic_text: str) -> TranslateResult:
        response = await self.client.chat.completions.create(
            model=self.model,
            max_tokens=4096,
            messages=[
                {"role": "system", "content": self.system_prompt},
                {"role": "user", "content": church_slavonic_text},
            ],
        )

        text = response.choices[0].message.content
        usage = response.usage
        cost = (usage.prompt_tokens * 2.5 + usage.completion_tokens * 10.0) / 1_000_000
        return TranslateResult(text=text, cost=cost)


class GPT4oMiniTranslator(TranslateProvider):
    """GPT-4o mini for economy translation."""

    def __init__(self, api_key: str, model: str = "gpt-4o-mini", book_type: BookType = BookType.GENERAL):
        self.client = openai.AsyncOpenAI(api_key=api_key)
        self.model = model
        self.system_prompt = _load_prompt(book_type)

    async def translate(self, church_slavonic_text: str) -> TranslateResult:
        response = await self.client.chat.completions.create(
            model=self.model,
            max_tokens=4096,
            messages=[
                {"role": "system", "content": self.system_prompt},
                {"role": "user", "content": church_slavonic_text},
            ],
        )

        text = response.choices[0].message.content
        usage = response.usage
        cost = (usage.prompt_tokens * 0.15 + usage.completion_tokens * 0.60) / 1_000_000
        return TranslateResult(text=text, cost=cost)
