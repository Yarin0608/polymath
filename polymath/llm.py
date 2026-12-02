"""Thin wrapper around the Anthropic Messages API.

The API key is passed in by the caller (pasted in the app, or read from the
ANTHROPIC_API_KEY environment variable for local runs and evaluation scripts).
It is never written to disk or logs.
"""

import json
import os

MODEL_MAIN = os.environ.get("POLYMATH_MODEL_MAIN", "claude-sonnet-5-5")   # grading, council
MODEL_FAST = os.environ.get("POLYMATH_MODEL_FAST", "claude-haiku-5-5")    # daily plans, memos, chat


class LLMError(Exception):
    """kind is 'auth', 'rate', 'unreadable' or 'other'."""

    def __init__(self, kind, message):
        super().__init__(message)
        self.kind = kind


class LLM:
    def __init__(self, api_key: str, main_model: str = MODEL_MAIN, fast_model: str = MODEL_FAST):
        import anthropic
        self._anthropic = anthropic
        self.client = anthropic.Anthropic(api_key=api_key, max_retries=2, timeout=90)
        self.models = {"main": main_model, "fast": fast_model}

    def text(self, prompt: str, tier: str = "main", system: str | None = None,
             max_tokens: int = 1200, temperature: float | None = None) -> str:
        kwargs = {"model": self.models[tier], "max_tokens": max_tokens,
                  "messages": [{"role": "user", "content": prompt}]}
        if system:
            kwargs["system"] = system
        if temperature is not None:
            kwargs["temperature"] = temperature
        a = self._anthropic
        try:
            msg = self.client.messages.create(**kwargs)
        except a.AuthenticationError as e:
            raise LLMError("auth", "The API key was rejected. Check that it is correct and has credit.") from e
        except a.PermissionDeniedError as e:
            raise LLMError("auth", "This API key isn't allowed to use the model.") from e
        except a.RateLimitError as e:
            raise LLMError("rate", "The API is rate-limiting this key. Wait a minute and try again.") from e
        except a.APIError as e:
            raise LLMError("other", f"The API returned an error ({type(e).__name__}).") from e
        return "".join(b.text for b in msg.content if getattr(b, "type", "") == "text").strip()

    def json(self, prompt: str, tier: str = "main", **kw) -> dict:
        system = "Reply with one JSON object only, no prose and no code fences."
        raw = self.text(prompt, tier=tier, system=system, **kw)
        data = parse_json(raw)
        if data is None:
            raise LLMError("unreadable", "The model's reply could not be read as JSON.")
        return data

    def research(self, prompt: str, max_searches: int = 5, max_tokens: int = 3000):
        """Let the model search the web, then answer. Returns (text, sources).

        Uses Anthropic's server-side web search tool; each search is billed to the key's account.
        """
        a = self._anthropic
        tools = [{"type": "web_search_20250305", "name": "web_search", "max_uses": max_searches}]
        messages = [{"role": "user", "content": prompt}]
        system = "When you have finished searching, reply with one JSON object only, no prose and no code fences."
        msg = None
        for _ in range(4):  # the API may pause a long search turn; send it back to continue
            try:
                msg = self.client.messages.create(model=self.models["main"], max_tokens=max_tokens, system=system,
                                                  tools=tools, messages=messages)
            except a.AuthenticationError as e:
                raise LLMError("auth", "The API key was rejected. Check that it is correct and has credit.") from e
            except a.PermissionDeniedError as e:
                raise LLMError("auth", "This API key isn't allowed to use web search or the model.") from e
            except a.RateLimitError as e:
                raise LLMError("rate", "The API is rate-limiting this key. Wait a minute and try again.") from e
            except a.APIError as e:
                raise LLMError("other", f"The API returned an error ({type(e).__name__}).") from e
            if msg.stop_reason != "pause_turn":
                break
            messages = [messages[0], {"role": "assistant", "content": msg.content}]
        text, sources, seen = [], [], set()
        for block in msg.content:
            btype = getattr(block, "type", "")
            if btype == "text":
                text.append(block.text)
                for c in getattr(block, "citations", None) or []:
                    url = getattr(c, "url", None)
                    if url and url not in seen:
                        seen.add(url)
                        sources.append({"url": url, "title": getattr(c, "title", None) or url})
        if not sources:  # fall back to the search results themselves
            for block in msg.content:
                if getattr(block, "type", "") == "web_search_tool_result" and isinstance(block.content, list):
                    for r in block.content[:6]:
                        url = getattr(r, "url", None)
                        if url and url not in seen:
                            seen.add(url)
                            sources.append({"url": url, "title": getattr(r, "title", None) or url})
        return "".join(text).strip(), sources[:8]

    def check(self) -> None:
        """Cheap call to confirm the key works."""
        self.text("Reply with the word ok.", tier="fast", max_tokens=5)


def parse_json(text: str):
    if not text:
        return None
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        return None
    try:
        data = json.loads(text[start:end + 1])
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) else None
