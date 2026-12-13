"""Minimal, privacy-minded client for OpenAI's Responses API (standard library only).

Usage as a library::

    from openai_client import OpenAIClient

    client = OpenAIClient()                     # reads OPENAI_API_KEY from the environment
    print(client.ask("Summarise this text: ..."))

Usage from the shell (the prompt is read from stdin, never from argv, so it
does not show up in `ps` output or shell history)::

    echo "Explain TCP slow start" | python3 openai_client.py
    python3 openai_client.py --model gpt-5 --instructions "Be brief" < prompt.txt

Privacy measures:
  * ``store`` is sent as ``false`` by default, so OpenAI does not keep the
    response for later retrieval via the API or dashboard.
  * The API key is read from the environment (or passed explicitly); it is
    never logged, and ``repr()`` of the client masks it.
  * Prompts and responses are never logged or written to disk by this module.
  * Error messages include the API's error text but not the prompt.
  * TLS certificate verification uses the system defaults and cannot be
    switched off. Proxy environment variables are ignored unless
    ``use_env_proxies=True``.
"""

from __future__ import annotations

import argparse
import json
import os
import random
import ssl
import sys
import time
import urllib.error
import urllib.request
from typing import Any, Dict, Iterable, List, Optional, Union

__all__ = ["OpenAIClient", "OpenAIError", "ask"]

API_URL = "https://api.openai.com/v1/responses"
DEFAULT_MODEL = os.environ.get("OPENAI_MODEL", "gpt-5")
DEFAULT_TIMEOUT = 120.0
RETRY_STATUSES = frozenset({408, 409, 429, 500, 502, 503, 504})


class OpenAIError(Exception):
    """Raised when the API returns an error or an unusable response."""

    def __init__(self, message: str, status: Optional[int] = None,
                 error_type: Optional[str] = None, code: Optional[str] = None):
        super().__init__(message)
        self.status = status
        self.error_type = error_type
        self.code = code


class OpenAIClient:
    """Small client for ``POST /v1/responses``."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        *,
        model: str = DEFAULT_MODEL,
        base_url: str = API_URL,
        timeout: float = DEFAULT_TIMEOUT,
        max_retries: int = 3,
        store: bool = False,
        organization: Optional[str] = None,
        project: Optional[str] = None,
        use_env_proxies: bool = False,
    ):
        key = api_key or os.environ.get("OPENAI_API_KEY")
        if not key:
            raise OpenAIError("No API key: pass api_key or set OPENAI_API_KEY.")
        if not base_url.startswith("https://"):
            raise OpenAIError("base_url must use https:// so prompts are encrypted in transit.")
        self._api_key = key
        self.model = model
        self.base_url = base_url
        self.timeout = timeout
        self.max_retries = max(0, int(max_retries))
        self.store = store
        self.organization = organization or os.environ.get("OPENAI_ORG_ID")
        self.project = project or os.environ.get("OPENAI_PROJECT_ID")

        handlers: List[urllib.request.BaseHandler] = [
            urllib.request.HTTPSHandler(context=ssl.create_default_context())
        ]
        if not use_env_proxies:
            handlers.append(urllib.request.ProxyHandler({}))
        self._opener = urllib.request.build_opener(*handlers)

    def __repr__(self) -> str:
        return (f"OpenAIClient(model={self.model!r}, base_url={self.base_url!r}, "
                f"store={self.store!r}, api_key='sk-...{self._api_key[-4:]}')")

    # ------------------------------------------------------------------ API

    def create_response(
        self,
        input: Union[str, List[Dict[str, Any]]],
        *,
        model: Optional[str] = None,
        instructions: Optional[str] = None,
        max_output_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
        store: Optional[bool] = None,
        **extra: Any,
    ) -> Dict[str, Any]:
        """Send a request and return the raw JSON response as a dict.

        ``input`` may be a plain string or a list of input items
        (e.g. ``[{"role": "user", "content": "hi"}]``). Any other Responses
        API parameter can be passed through ``extra``.
        """
        body: Dict[str, Any] = {
            "model": model or self.model,
            "input": input,
            "store": self.store if store is None else store,
        }
        if instructions is not None:
            body["instructions"] = instructions
        if max_output_tokens is not None:
            body["max_output_tokens"] = max_output_tokens
        if temperature is not None:
            body["temperature"] = temperature
        body.update(extra)

        response = self._post(body)
        if response.get("status") == "failed":
            err = response.get("error") or {}
            raise OpenAIError(err.get("message", "Response failed."),
                              code=err.get("code"))
        return response

    def ask(self, prompt: str, **kwargs: Any) -> str:
        """Send a text prompt and return the model's text output."""
        response = self.create_response(prompt, **kwargs)
        text = extract_text(response)
        if not text and response.get("status") == "incomplete":
            reason = (response.get("incomplete_details") or {}).get("reason", "unknown")
            raise OpenAIError(f"Response incomplete ({reason}) with no text output.")
        return text

    # ------------------------------------------------------------ transport

    def _headers(self) -> Dict[str, str]:
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "openai-client-stdlib/1.0",
        }
        if self.organization:
            headers["OpenAI-Organization"] = self.organization
        if self.project:
            headers["OpenAI-Project"] = self.project
        return headers

    def _post(self, body: Dict[str, Any]) -> Dict[str, Any]:
        data = json.dumps(body).encode("utf-8")
        attempt = 0
        while True:
            request = urllib.request.Request(
                self.base_url, data=data, headers=self._headers(), method="POST")
            try:
                with self._opener.open(request, timeout=self.timeout) as resp:
                    return _decode_json(resp.read())
            except urllib.error.HTTPError as exc:
                status = exc.code
                payload = exc.read()
                retry_after = exc.headers.get("Retry-After") if exc.headers else None
                if status in RETRY_STATUSES and attempt < self.max_retries:
                    self._sleep(attempt, retry_after)
                    attempt += 1
                    continue
                raise _http_error(status, payload) from None
            except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
                if attempt < self.max_retries:
                    self._sleep(attempt, None)
                    attempt += 1
                    continue
                reason = getattr(exc, "reason", exc)
                raise OpenAIError(f"Network error: {reason}") from None

    @staticmethod
    def _sleep(attempt: int, retry_after: Optional[str]) -> None:
        delay: Optional[float] = None
        if retry_after:
            try:
                delay = float(retry_after)
            except ValueError:
                delay = None
        if delay is None:
            delay = min(30.0, 0.5 * (2 ** attempt)) + random.uniform(0, 0.25)
        time.sleep(min(delay, 60.0))


# ---------------------------------------------------------------- helpers

def extract_text(response: Dict[str, Any]) -> str:
    """Concatenate all ``output_text`` parts of the assistant's message items."""
    if isinstance(response.get("output_text"), str):
        return response["output_text"]
    parts: List[str] = []
    for item in _as_list(response.get("output")):
        if item.get("type") != "message":
            continue
        for content in _as_list(item.get("content")):
            if content.get("type") == "output_text":
                parts.append(content.get("text", ""))
            elif content.get("type") == "refusal":
                raise OpenAIError(f"Model refused: {content.get('refusal', '')}")
    return "".join(parts)


def _as_list(value: Any) -> Iterable[Dict[str, Any]]:
    return [v for v in value if isinstance(v, dict)] if isinstance(value, list) else []


def _decode_json(raw: bytes) -> Dict[str, Any]:
    try:
        value = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise OpenAIError("API returned a non-JSON response.") from None
    if not isinstance(value, dict):
        raise OpenAIError("API returned an unexpected JSON value.")
    return value


def _http_error(status: int, payload: bytes) -> OpenAIError:
    message, error_type, code = f"HTTP {status}", None, None
    try:
        err = json.loads(payload.decode("utf-8")).get("error") or {}
        message = f"HTTP {status}: {err.get('message') or 'error'}"
        error_type, code = err.get("type"), err.get("code")
    except Exception:
        pass
    return OpenAIError(message, status=status, error_type=error_type, code=code)


def ask(prompt: str, **kwargs: Any) -> str:
    """One-shot convenience: ``ask("hello", model="gpt-5")``."""
    client_keys = {"api_key", "base_url", "timeout", "max_retries", "organization",
                   "project", "use_env_proxies"}
    client_kwargs = {k: kwargs.pop(k) for k in list(kwargs) if k in client_keys}
    return OpenAIClient(**client_kwargs).ask(prompt, **kwargs)


# -------------------------------------------------------------------- CLI

def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Send a prompt (read from stdin) to the OpenAI Responses API.")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--instructions", help="System/developer instructions.")
    parser.add_argument("--max-output-tokens", type=int)
    parser.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT)
    parser.add_argument("--store", action="store_true",
                        help="Let OpenAI store the response (off by default).")
    args = parser.parse_args(argv)

    if sys.stdin.isatty():
        print("Enter prompt, then Ctrl-D:", file=sys.stderr)
    prompt = sys.stdin.read()
    if not prompt.strip():
        print("error: empty prompt", file=sys.stderr)
        return 2

    try:
        client = OpenAIClient(model=args.model, timeout=args.timeout, store=args.store)
        print(client.ask(prompt, instructions=args.instructions,
                         max_output_tokens=args.max_output_tokens))
    except OpenAIError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
