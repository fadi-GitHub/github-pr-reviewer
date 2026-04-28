from __future__ import annotations

from openai import OpenAI


class LLMSummarizer:
    """Thin wrapper around the OpenAI client.

    If no API key is available the wrapper degrades gracefully: it returns a
    helpful error message instead of raising, so the MCP tools that don't need
    an LLM keep working.
    """

    def __init__(self, api_key: str | None, default_model: str = "gpt-4o-mini") -> None:
        self._client: OpenAI | None = None
        if api_key:
            try:
                self._client = OpenAI(api_key=api_key)
            except Exception:
                self._client = None
        self._default_model = default_model

    def is_ready(self) -> bool:
        return self._client is not None

    def complete(
        self,
        system_prompt: str,
        user_message: str,
        model: str | None = None,
        temperature: float = 0.2,
    ) -> str:
        if self._client is None:
            return (
                "OPENAI_API_KEY is not configured. Set it in your environment or "
                ".env file to enable LLM summarization."
            )
        resp = self._client.chat.completions.create(
            model=model or self._default_model,
            temperature=temperature,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message},
            ],
        )
        return resp.choices[0].message.content or "(empty response)"
