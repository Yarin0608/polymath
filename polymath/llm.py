"""Connections to AI providers.

Every model call in the app goes through this file, so the rest of the code doesn't care which
provider is used. Supported:

- Anthropic (Claude)            native API; web search via Anthropic's server-side tool
- OpenRouter                    OpenAI-compatible; web search via OpenRouter's web search tool
- OpenAI                        OpenAI API; web search via the Responses API
- Any other OpenAI-compatible   e.g. Groq, Together, Mistral, DeepSeek, Gemini's compatible endpoint,
                                a local Ollama server. No web search: research uses the model's own knowledge.

API keys are passed in by the caller (pasted in the app, or read from environment variables for local
runs) and are never written to disk or logs.
"""

import json
import os

MODEL_MAIN = os.environ.get("POLYMATH_MODEL_MAIN", "claude-sonnet-5-5")   # Anthropic: grading, research, council
MODEL_FAST = os.environ.get("POLYMATH_MODEL_FAST", "claude-haiku-5-5")    # Anthropic: plans, memos, chat

PROVIDERS = {
    "anthropic": {"label": "Anthropic (Claude)", "base_url": None, "model": None, "search": True,
                  "key_hint": "sk-ant-…", "env": "ANTHROPIC_API_KEY"},
    "openrouter": {"label": "OpenRouter (Claude, GPT, Gemini and more)", "base_url": "https://openrouter.ai/api/v1",
                   "model": "openrouter/auto", "search": True, "key_hint": "sk-or-…", "env": "OPENROUTER_API_KEY"},
    "openai": {"label": "OpenAI", "base_url": None, "model": "gpt-5.2", "search": True,
               "key_hint": "sk-…", "env": "OPENAI_API_KEY"},
    "compatible": {"label": "Other OpenAI-compatible API", "base_url": "", "model": "", "search": False,
                   "key_hint": "API key", "env": "POLYMATH_API_KEY"},
}


def detect_provider(key: str) -> str:
    key = (key or "").strip()
    if key.startswith("sk-ant-"):
        return "anthropic"
    if key.startswith("sk-or-"):
        return "openrouter"
    return "openai"


class LLMError(Exception):
    """kind is 'auth', 'rate', 'model', 'unreadable' or 'other'."""

    def __init__(self, kind, message):
        super().__init__(message)
        self.kind = kind


SYSTEM_JSON = "Reply with one JSON object only, no prose and no code fences."


def provider_message(e) -> str:
    """The provider's own explanation from an API error (e.g. OpenRouter's "Budget limit exceeded"), shortened.
    Never contains the key: providers don't echo it, and anything key-like is masked anyway."""
    import re
    body = getattr(e, "body", None)
    msg = ""
    if isinstance(body, dict):
        err = body.get("error") if isinstance(body.get("error"), dict) else body
        msg = str(err.get("message") or "")
        meta = err.get("metadata") if isinstance(err.get("metadata"), dict) else {}
        if meta.get("reasons"):
            msg += f" ({', '.join(map(str, meta['reasons']))[:120]})"
    if not msg:
        msg = str(getattr(e, "message", "") or "")
    msg = re.sub(r"(sk-[A-Za-z0-9_-]{4})[A-Za-z0-9_-]+", r"\1…", " ".join(msg.split()))
    return msg[:240]


def refused(e, provider: str = "") -> "LLMError":
    """Turn a 402/403 refusal into a message that says what happened and what to do."""
    msg = provider_message(e)
    low = msg.lower()
    where = {"openrouter": "openrouter.ai/settings/keys", "openai": "platform.openai.com",
             "anthropic": "console.anthropic.com"}.get(provider, "your provider's dashboard")
    if getattr(e, "status_code", None) == 402 or "credit" in low:
        return LLMError("auth", f"This key has run out of credit. Add credit at {where}, or use another key."
                        + (f" ({msg})" if msg else ""))
    if "budget" in low or "limit" in low:
        return LLMError("auth", f"This key has reached its spending limit. Raise the limit or add credit at {where}, "
                                f"or use another key. ({msg})")
    if "moderation" in low or "flagged" in low or "guardrail" in low or "blocked" in low:
        return LLMError("auth", f"The provider blocked this request with a content or account guardrail. ({msg})")
    return LLMError("auth", "This API key isn't allowed to use that model or tool"
                    + (f": {msg}" if msg else ". Check the key's permissions and model settings."))
SYSTEM_RESEARCH = "When you have finished searching, reply with one JSON object only, no prose and no code fences."


class BaseLLM:
    provider = ""
    can_search = False

    def text(self, prompt, tier="main", system=None, max_tokens=1200):
        raise NotImplementedError

    def json(self, prompt: str, tier: str = "main", **kw) -> dict:
        raw = self.text(prompt, tier=tier, system=SYSTEM_JSON, **kw)
        data = parse_json(raw)
        if data is None:
            raise LLMError("unreadable", "The model's reply could not be read as JSON. Try again, or use a stronger model.")
        return data

    def research(self, prompt: str, max_searches: int = 5, max_tokens: int = 3000):
        """Returns (text, sources). Providers without web search answer from the model's own knowledge."""
        return self.text(prompt, tier="main", system=SYSTEM_JSON, max_tokens=max_tokens), []

    def check(self) -> None:
        self.text("Reply with the word ok.", tier="fast", max_tokens=20)


# ---------------------------------------------------------------- Anthropic

class AnthropicLLM(BaseLLM):
    provider = "anthropic"
    can_search = True

    def __init__(self, api_key: str, main_model: str = MODEL_MAIN, fast_model: str = MODEL_FAST):
        import anthropic
        self._sdk = anthropic
        self.client = anthropic.Anthropic(api_key=api_key, max_retries=2, timeout=120)
        self.models = {"main": main_model, "fast": fast_model}

    def _call(self, **kwargs):
        a = self._sdk
        try:
            return self.client.messages.create(**kwargs)
        except a.AuthenticationError as e:
            raise LLMError("auth", "The API key was rejected. Check that it is correct and has credit.") from e
        except a.PermissionDeniedError as e:
            raise refused(e, "anthropic") from e
        except a.NotFoundError as e:
            raise LLMError("model", f"Model not found: {kwargs.get('model')}.") from e
        except a.RateLimitError as e:
            raise LLMError("rate", "The API is rate-limiting this key. Wait a minute and try again.") from e
        except a.APIStatusError as e:
            if e.status_code == 402:
                raise refused(e, "anthropic") from e
            detail = provider_message(e)
            raise LLMError("other", f"The API returned an error ({e.status_code})" + (f": {detail}" if detail else ".")) from e
        except a.APIError as e:
            raise LLMError("other", f"The API returned an error ({type(e).__name__}).") from e

    def text(self, prompt, tier="main", system=None, max_tokens=1200):
        kwargs = {"model": self.models[tier], "max_tokens": max_tokens, "messages": [{"role": "user", "content": prompt}]}
        if system:
            kwargs["system"] = system
        msg = self._call(**kwargs)
        return "".join(b.text for b in msg.content if getattr(b, "type", "") == "text").strip()

    def research(self, prompt, max_searches=5, max_tokens=3000):
        tools = [{"type": "web_search_20250305", "name": "web_search", "max_uses": max_searches}]
        messages = [{"role": "user", "content": prompt}]
        msg = None
        for _ in range(4):  # the API may pause a long search turn; send it back to continue
            msg = self._call(model=self.models["main"], max_tokens=max_tokens, system=SYSTEM_RESEARCH,
                             tools=tools, messages=messages)
            if msg.stop_reason != "pause_turn":
                break
            messages = [messages[0], {"role": "assistant", "content": msg.content}]
        text, sources = [], _Sources()
        for block in msg.content:
            if getattr(block, "type", "") == "text":
                text.append(block.text)
                for c in getattr(block, "citations", None) or []:
                    sources.add(getattr(c, "url", None), getattr(c, "title", None))
        if not sources.items:
            for block in msg.content:
                if getattr(block, "type", "") == "web_search_tool_result" and isinstance(block.content, list):
                    for r in block.content[:6]:
                        sources.add(getattr(r, "url", None), getattr(r, "title", None))
        return "".join(text).strip(), sources.items[:8]


# ---------------------------------------------------------------- OpenAI-compatible (OpenRouter, OpenAI, others)

class OpenAICompatLLM(BaseLLM):
    def __init__(self, provider: str, api_key: str, model: str, base_url: str | None = None,
                 fast_model: str | None = None):
        import openai
        self._sdk = openai
        self.provider = provider
        self.can_search = provider in ("openrouter", "openai")
        kwargs = {"api_key": api_key, "max_retries": 2, "timeout": 120}
        if base_url:
            kwargs["base_url"] = base_url
        if provider == "openrouter":
            kwargs["default_headers"] = {"X-Title": "Polymath"}
        self.client = openai.OpenAI(**kwargs)
        self.models = {"main": model, "fast": fast_model or model}
        self._token_param = "max_tokens" if provider != "openai" else "max_completion_tokens"

    def _wrap(self, fn, **kwargs):
        o = self._sdk
        try:
            return fn(**kwargs)
        except o.AuthenticationError as e:
            raise LLMError("auth", "The API key was rejected. Check the key and the provider.") from e
        except o.PermissionDeniedError as e:
            raise refused(e, self.provider) from e
        except o.NotFoundError as e:
            raise LLMError("model", f"Model not found: {kwargs.get('model')}. Check the model name.") from e
        except o.RateLimitError as e:
            raise LLMError("rate", "The API is rate-limiting this key. Wait a minute and try again.") from e
        except o.APIConnectionError as e:
            raise LLMError("other", "Couldn't reach the API. Check the base URL.") from e
        except o.BadRequestError:
            raise
        except o.APIStatusError as e:
            if e.status_code == 402:
                raise refused(e, self.provider) from e
            detail = provider_message(e)
            raise LLMError("other", f"The API returned an error ({e.status_code})" + (f": {detail}" if detail else ".")) from e
        except o.APIError as e:
            raise LLMError("other", f"The API returned an error ({type(e).__name__}).") from e

    def _chat(self, model, messages, max_tokens, **extra):
        # Reasoning models count their thinking against the limit, so allow more room.
        budget = max(max_tokens * 3, 4000)
        o = self._sdk
        try:
            return self._wrap(self.client.chat.completions.create, model=model, messages=messages,
                              **{self._token_param: budget}, **extra)
        except o.BadRequestError as e:
            msg = str(e)
            if "max_tokens" in msg or "max_completion_tokens" in msg:  # provider wants the other parameter name
                self._token_param = "max_completion_tokens" if self._token_param == "max_tokens" else "max_tokens"
                try:
                    return self._wrap(self.client.chat.completions.create, model=model, messages=messages,
                                      **{self._token_param: budget}, **extra)
                except o.BadRequestError as e2:
                    raise LLMError("other", "The API rejected the request (bad request).") from e2
            raise

    def check(self) -> None:
        """A tiny request: a key with little credit left can still pass, where a 4,000-token request would be refused."""
        try:
            self._wrap(self.client.chat.completions.create, model=self.models["fast"],
                       messages=[{"role": "user", "content": "Reply with the word ok."}],
                       **{self._token_param: 64})
        except self._sdk.BadRequestError as e:
            if "max_tokens" in str(e) or "max_completion_tokens" in str(e):
                self._token_param = "max_completion_tokens" if self._token_param == "max_tokens" else "max_tokens"
                return self.check()
            raise LLMError("other", "The API rejected the request: " + (provider_message(e) or "bad request.")) from e

    def text(self, prompt, tier="main", system=None, max_tokens=1200):
        messages = ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": prompt}]
        try:
            resp = self._chat(self.models[tier], messages, max_tokens)
        except self._sdk.BadRequestError as e:
            raise LLMError("other", "The API rejected the request (bad request). Check the model name.") from e
        return (resp.choices[0].message.content or "").strip() if resp.choices else ""

    def research(self, prompt, max_searches=5, max_tokens=3000):
        if self.provider == "openrouter":
            return self._research_openrouter(prompt, max_searches, max_tokens)
        if self.provider == "openai":
            return self._research_openai(prompt, max_tokens)
        return super().research(prompt, max_searches, max_tokens)

    def _research_openrouter(self, prompt, max_searches, max_tokens):
        o = self._sdk
        messages = [{"role": "system", "content": SYSTEM_RESEARCH}, {"role": "user", "content": prompt}]
        attempts = [{"tools": [{"type": "openrouter:web_search"}]},                        # current server tool
                    {"extra_body": {"plugins": [{"id": "web", "max_results": max_searches}]}}]  # older plugin
        for extra in attempts:
            try:
                resp = self._chat(self.models["main"], messages, max_tokens, **extra)
            except o.BadRequestError:
                continue
            msg = resp.choices[0].message if resp.choices else None
            if msg is None:
                continue
            sources = _Sources()
            for ann in _list(getattr(msg, "annotations", None)) or _list((msg.model_extra or {}).get("annotations")):
                cit = _get(ann, "url_citation") or ann
                sources.add(_get(cit, "url"), _get(cit, "title"))
            return (msg.content or "").strip(), sources.items[:8]
        self.can_search = False
        return super().research(prompt, max_searches, max_tokens)

    def _research_openai(self, prompt, max_tokens):
        o = self._sdk
        for tool in ("web_search", "web_search_preview"):
            try:
                resp = self._wrap(self.client.responses.create, model=self.models["main"], instructions=SYSTEM_RESEARCH,
                                  input=prompt, tools=[{"type": tool}], max_output_tokens=max(max_tokens * 3, 6000))
            except o.BadRequestError:
                continue
            sources = _Sources()
            for item in _list(getattr(resp, "output", None)):
                for part in _list(_get(item, "content")):
                    for ann in _list(_get(part, "annotations")):
                        if _get(ann, "type") == "url_citation":
                            sources.add(_get(ann, "url"), _get(ann, "title"))
            return (getattr(resp, "output_text", "") or "").strip(), sources.items[:8]
        self.can_search = False
        return super().research(prompt, 5, max_tokens)


# ---------------------------------------------------------------- helpers

class _Sources:
    def __init__(self):
        self.items, self._seen = [], set()

    def add(self, url, title=None):
        if url and url not in self._seen:
            self._seen.add(url)
            self.items.append({"url": url, "title": title or url})


def _get(obj, name):
    if isinstance(obj, dict):
        return obj.get(name)
    return getattr(obj, name, None)


def _list(x):
    return x if isinstance(x, list) else []


def make_llm(provider: str, api_key: str, model: str | None = None, base_url: str | None = None):
    """Build a client for the chosen provider."""
    if provider == "anthropic":
        return AnthropicLLM(api_key)
    cfg = PROVIDERS[provider]
    model = (model or cfg["model"] or "").strip()
    if not model:
        raise LLMError("model", "Enter a model name for this provider.")
    url = (base_url or cfg["base_url"] or "").strip() or None
    if provider == "compatible" and not url:
        raise LLMError("other", "Enter the API's base URL, e.g. https://api.groq.com/openai/v1")
    return OpenAICompatLLM(provider, api_key, model, url)


def from_env():
    """For local runs and scripts: the first provider whose key is set in the environment."""
    forced = os.environ.get("POLYMATH_PROVIDER", "").strip()
    order = [forced] if forced in PROVIDERS else ["anthropic", "openrouter", "openai", "compatible"]
    for p in order:
        key = os.environ.get(PROVIDERS[p]["env"], "").strip()
        if key:
            return p, key, os.environ.get("POLYMATH_MODEL", "").strip() or None, os.environ.get("POLYMATH_BASE_URL", "").strip() or None
    return None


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
