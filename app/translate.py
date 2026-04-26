"""LLM translation providers: Church Slavonic → Modern Russian."""

from pathlib import Path

import anthropic
import openai

from app.config import get_pricing, settings
from app.providers import TranslateProvider, TranslateResult
from app.book_classifier import BookType, get_translate_prompt_for_book_type


def _load_prompt(book_type: BookType = BookType.GENERAL) -> str:
	return get_translate_prompt_for_book_type(book_type)


def _calculate_cost(model: str, input_tokens: int, output_tokens: int) -> float:
	"""Calculate cost using centralized pricing from config."""
	input_price, output_price = get_pricing(model)
	return (input_tokens * input_price + output_tokens * output_price) / 1_000_000


class ClaudeSonnetTranslator(TranslateProvider):
	"""Claude Sonnet for high-quality translation."""

	def __init__(self, api_key: str, model: str = None, book_type: BookType = BookType.GENERAL):
		self.model = model or settings.claude_sonnet_model
		self.client = anthropic.AsyncAnthropic(api_key=api_key)
		self.system_prompt = _load_prompt(book_type)

	async def translate(self, church_slavonic_text: str) -> TranslateResult:
		response = await self.client.messages.create(
			model=self.model,
			max_tokens=settings.max_tokens,
			system=self.system_prompt,
			messages=[{
				"role": "user",
				"content": church_slavonic_text,
			}],
		)

		text = response.content[0].text
		cost = _calculate_cost(self.model, response.usage.input_tokens, response.usage.output_tokens)
		return TranslateResult(text=text, cost=cost)


class ClaudeHaikuTranslator(TranslateProvider):
	"""Claude Haiku for economy translation."""

	def __init__(self, api_key: str, model: str = None, book_type: BookType = BookType.GENERAL):
		self.model = model or settings.claude_haiku_model
		self.client = anthropic.AsyncAnthropic(api_key=api_key)
		self.system_prompt = _load_prompt(book_type)

	async def translate(self, church_slavonic_text: str) -> TranslateResult:
		response = await self.client.messages.create(
			model=self.model,
			max_tokens=settings.max_tokens,
			system=self.system_prompt,
			messages=[{
				"role": "user",
				"content": church_slavonic_text,
			}],
		)

		text = response.content[0].text
		cost = _calculate_cost(self.model, response.usage.input_tokens, response.usage.output_tokens)
		return TranslateResult(text=text, cost=cost)


class OpenAIGPT4oTranslator(TranslateProvider):
	"""GPT-4o for standard-quality translation."""

	def __init__(self, api_key: str, model: str = None, book_type: BookType = BookType.GENERAL):
		self.model = model or settings.openai_translate_model
		self.client = openai.AsyncOpenAI(api_key=api_key)
		self.system_prompt = _load_prompt(book_type)

	async def translate(self, church_slavonic_text: str) -> TranslateResult:
		response = await self.client.chat.completions.create(
			model=self.model,
			max_tokens=settings.max_tokens,
			messages=[
				{"role": "system", "content": self.system_prompt},
				{"role": "user", "content": church_slavonic_text},
			],
		)

		text = response.choices[0].message.content
		cost = _calculate_cost(self.model, response.usage.prompt_tokens, response.usage.completion_tokens)
		return TranslateResult(text=text, cost=cost)


class GPT4oMiniTranslator(TranslateProvider):
	"""GPT-4o mini for economy translation."""

	def __init__(self, api_key: str, model: str = None, book_type: BookType = BookType.GENERAL):
		self.model = model or settings.openai_economy_model
		self.client = openai.AsyncOpenAI(api_key=api_key)
		self.system_prompt = _load_prompt(book_type)

	async def translate(self, church_slavonic_text: str) -> TranslateResult:
		response = await self.client.chat.completions.create(
			model=self.model,
			max_tokens=settings.max_tokens,
			messages=[
				{"role": "system", "content": self.system_prompt},
				{"role": "user", "content": church_slavonic_text},
			],
		)

		text = response.choices[0].message.content
		cost = _calculate_cost(self.model, response.usage.prompt_tokens, response.usage.completion_tokens)
		return TranslateResult(text=text, cost=cost)
