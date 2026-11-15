"""Ollama-compatible LLM client for AI Coach, with OpenAI fallback."""

from __future__ import annotations

import json
import os
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class LLMError(RuntimeError):
    pass


class CoachUnavailable(RuntimeError):
    """The LLM provider is not configured or did not return valid output."""


# ---------------------------------------------------------------------------
# Helper: send a POST request and return the raw response text
# ---------------------------------------------------------------------------


def _post(url: str, body: dict | str, timeout: int) -> str:
    """POST *body* (JSON dict or encoded string) to *url* and return the
    response text.  Raises ``LLMError`` on network problems or non-200 status."""
    if isinstance(body, dict):
        encoded = json.dumps(body).encode("utf-8")
    else:
        encoded = body.encode("utf-8")

    req = Request(url, data=encoded, headers={"Content-Type": "application/json"})
    try:
        with urlopen(req, timeout=timeout) as resp:
            return resp.read().decode("utf-8")
    except HTTPError as exc:
        body_txt = exc.read().decode("utf-8") if exc.fp else ""
        raise LLMError(f"LLM HTTP error {exc.code}: {body_txt}") from exc
    except URLError as exc:
        raise LLMError(f"LLM network error: {exc}") from exc
    except TimeoutError:
        raise LLMError("LLM request timed out") from None


def _ollama_chat(
    base_url: str,
    model: str,
    messages: list[dict[str, str]],
    *,
    temperature: float = 0.2,
    num_ctx: int = 4096,
    num_predict: int = 512,
    timeout: int = 120,
) -> str:
    import json
    from urllib.error import HTTPError, URLError
    from urllib.request import Request, urlopen

    url = base_url.rstrip("/") + "/api/chat"
    payload = {
        "model": model,
        "messages": messages,
        "options": {
            "temperature": temperature,
            "num_ctx": num_ctx,
            "num_predict": num_predict,
        },
        "stream": False,
    }

    req = Request(
        url, data=json.dumps(payload).encode("utf-8"), headers={"Content-Type": "application/json"}
    )
    try:
        with urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8")
    except (HTTPError, URLError, TimeoutError) as exc:
        raise RuntimeError(f"Ollama request failed: {exc}") from exc

    try:
        data = json.loads(raw)
        return data["message"]["content"]
    except (json.JSONDecodeError, KeyError) as err:
        raise RuntimeError("Ollama returned unexpected response") from err


def _openai_chat(
    base_url: str,
    api_key: str,
    model: str,
    messages: list[dict[str, str]],
    *,
    temperature: float = 0.2,
    timeout: int = 120,
) -> str:
    import json
    from urllib.request import Request, urlopen

    url = base_url.rstrip("/") + "/chat/completions"
    body = json.dumps({"model": model, "messages": messages, "temperature": temperature}).encode()

    req = Request(
        url,
        data=body,
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
    )
    try:
        with urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read())
        return data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as err:
        raise RuntimeError("OpenAI-compatible provider returned unexpected response") from err


class LLMClient:
    """Minimal LLM client supporting Ollama and OpenAI-compatible backends.

    Configuration precedence (environment variables):

    *Ollama mode* (no API key required):
        - ``OLLAMA_BASE_URL``  – default ``http://localhost:11434``
        - ``OLLAMA_MODEL``     – default ``qwen3:4b``
        - ``OLLAMA_TIMEOUT``   – default ``120`` seconds
        - ``OLLAMA_TEMPERATURE`` – default ``0.2``
        - ``OLLAMA_NUM_CTX``   – default ``4096``
        - ``OLLAMA_NUM_PREDICT`` – default ``512``

    *OpenAI-compatible mode* (requires ``LLM_API_KEY`` or ``OPENAI_API_KEY``):
        - ``LLM_BASE_URL``   – default ``https://api.openai.com/v1``
        - ``LLM_MODEL``      – default ``gpt-4o-mini``
        - ``LLM_API_KEY``    – primary key
        - ``OPENAI_API_KEY`` – fallback key
    """

    def __init__(
        self,
        *,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str | None = None,
        timeout: int | None = None,
    ):
        # ---- Ollama mode ----
        self._ollama_base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
        self._ollama_model = os.getenv("OLLAMA_MODEL", "qwen3:4b")
        self._ollama_timeout = int(os.getenv("OLLAMA_TIMEOUT", "120"))
        self._ollama_temperature = float(os.getenv("OLLAMA_TEMPERATURE", "0.2"))
        self._ollama_num_ctx = int(os.getenv("OLLAMA_NUM_CTX", "4096"))
        self._ollama_num_predict = int(os.getenv("OLLAMA_NUM_PREDICT", "512"))

        # ---- OpenAI-compatible mode ----
        self._openai_api_key = api_key or os.getenv("LLM_API_KEY") or os.getenv("OPENAI_API_KEY")
        self._openai_base_url = (
            base_url or os.getenv("LLM_BASE_URL") or "https://api.openai.com/v1"
        ).rstrip("/")
        self._openai_model = model or os.getenv("LLM_MODEL", "gpt-4o-mini")
        self._openai_timeout = (
            timeout if timeout is not None else int(os.getenv("LLM_TIMEOUT", "120"))
        )

        # ---- Choose mode: Ollama takes precedence when no OpenAI key is present ----
        self._configured = bool(self._ollama_base_url) or bool(self._openai_api_key)
        self._using_ollama = bool(self._ollama_base_url) and not bool(self._openai_api_key)

    @property
    def configured(self) -> bool:
        return self._configured

    def chat(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float | None = None,
    ) -> str:
        """Send *messages* to the selected LLM and return the assistant content.

        The ``temperature`` argument overrides the default only when
        explicitly supplied; otherwise the client‑level default is used.
        """
        if not self.configured:
            raise CoachUnavailable("LLM is not configured; set OLLAMA_BASE_URL or LLM_API_KEY")

        if self._using_ollama:
            _temp = temperature if temperature is not None else self._ollama_temperature
            return _ollama_chat(
                base_url=self._ollama_base_url,
                model=self._ollama_model,
                messages=messages,
                temperature=_temp,
                num_ctx=self._ollama_num_ctx,
                num_predict=self._ollama_num_predict,
                timeout=self._ollama_timeout,
            )

        if not self._openai_api_key:
            raise CoachUnavailable("LLM is not configured; set LLM_API_KEY or OPENAI_API_KEY")

        _temp = temperature if temperature is not None else 0.2
        return _openai_chat(
            base_url=self._openai_base_url,
            api_key=self._openai_api_key,
            model=self._openai_model,
            messages=messages,
            temperature=_temp,
            timeout=self._openai_timeout,
        )

    def chat_with_options(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float | None = None,
        num_ctx: int | None = None,
        num_predict: int | None = None,
    ) -> str:
        """Chat with explicit per-call overrides for context window and output limit.

        Useful when the caller wants to tweak those without touching the
        .env file.
        """
        if not self.configured:
            raise CoachUnavailable("LLM is not configured")

        if self._using_ollama:
            _temp = temperature if temperature is not None else self._ollama_temperature
            _ctx = num_ctx if num_ctx is not None else self._ollama_num_ctx
            _pred = num_predict if num_predict is not None else self._ollama_num_predict
            return _ollama_chat(
                base_url=self._ollama_base_url,
                model=self._ollama_model,
                messages=messages,
                temperature=_temp,
                num_ctx=_ctx,
                num_predict=_pred,
                timeout=self._ollama_timeout,
            )
        else:
            _temp = temperature if temperature is not None else 0.2
            if not self._openai_api_key:
                raise CoachUnavailable("LLM is not configured")
            return _openai_chat(
                base_url=self._openai_base_url,
                api_key=self._openai_api_key,
                model=self._openai_model,
                messages=messages,
                temperature=_temp,
                timeout=self._openai_timeout,
            )
