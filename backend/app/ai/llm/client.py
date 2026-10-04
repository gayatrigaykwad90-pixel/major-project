"""Minimal OpenAI-compatible chat client, enabled only when configured."""
from __future__ import annotations

import json
import os
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class LLMError(RuntimeError):
    pass


class LLMClient:
    def __init__(self, api_key: str | None = None, base_url: str | None = None, model: str | None = None, timeout: int = 30):
        self.api_key=api_key or os.getenv("LLM_API_KEY") or os.getenv("OPENAI_API_KEY")
        self.base_url=(base_url or os.getenv("LLM_BASE_URL") or "https://api.openai.com/v1").rstrip("/")
        self.model=model or os.getenv("LLM_MODEL", "gpt-4o-mini")
        self.timeout=timeout
    @property
    def configured(self): return bool(self.api_key)
    def chat(self, messages: list[dict[str,str]], temperature: float=0.0) -> str:
        if not self.configured:
            raise LLMError("LLM is not configured; set LLM_API_KEY to enable it")
        body=json.dumps({"model":self.model,"messages":messages,"temperature":temperature}).encode()
        req=Request(self.base_url+"/chat/completions",data=body,headers={"Authorization":f"Bearer {self.api_key}","Content-Type":"application/json"})
        try:
            with urlopen(req,timeout=self.timeout) as response:
                data=json.loads(response.read())
        except (HTTPError,URLError,TimeoutError) as exc:
            raise LLMError(f"LLM request failed: {exc}") from exc
        try:
            return data["choices"][0]["message"]["content"]
        except (KeyError,IndexError,TypeError) as exc:
            raise LLMError("LLM provider returned an unexpected response") from exc
