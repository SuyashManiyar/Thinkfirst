"""Provider-agnostic LLM client. Configure it in .env (see .env.example)."""
import json
import time
import re
from functools import lru_cache

from django.conf import settings


class LLMError(RuntimeError):
    pass


class LLMClient:
    def __init__(self):
        self.api_key = settings.LLM_API_KEY
        self.base_url = settings.LLM_BASE_URL
        self.model = settings.LLM_MODEL
        mode = settings.LLM_MOCK
        self.mock = mode == "true" or (mode == "auto" and not self.api_key)
        self._client = None

    @property
    def client(self):
        if self._client is None:
            from openai import OpenAI

            self._client = OpenAI(api_key=self.api_key, base_url=self.base_url)
        return self._client

    def chat(self, messages, temperature=None, max_tokens=None):
        kwargs = dict(
            model=self.model,
            messages=messages,
            temperature=settings.LLM_TEMPERATURE if temperature is None else temperature,
            max_tokens=max_tokens or settings.LLM_MAX_TOKENS,
        )
        if settings.LLM_REASONING_EFFORT:
            kwargs["reasoning_effort"] = settings.LLM_REASONING_EFFORT
        for attempt in range(3):  # retry rate limits (429) and brief provider hiccups with a short backoff
            try:
                resp = self.client.chat.completions.create(**kwargs)
                break
            except Exception as exc:  # surface provider errors clearly in the UI
                status = getattr(exc, "status_code", None)
                if (attempt < 2 and status in (500, 502, 503, 504)) or (attempt < 1 and status == 429):
                    time.sleep(2 + 4 * attempt)
                    continue
                raise LLMError(f"LLM call failed: {exc}") from exc
        return (resp.choices[0].message.content or "").strip()


@lru_cache(maxsize=1)
def llm_client():
    return LLMClient()


def parse_json(text):
    """Extract the first JSON object or array from a model reply."""
    text = text.strip()
    fence = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if fence:
        text = fence.group(1).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    for open_c, close_c in (("{", "}"), ("[", "]")):
        start, end = text.find(open_c), text.rfind(close_c)
        if start != -1 and end > start:
            try:
                return json.loads(text[start : end + 1])
            except json.JSONDecodeError:
                continue
    raise LLMError("The model did not return valid JSON.")
