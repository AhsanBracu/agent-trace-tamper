"""Send text to the OpenAI Responses API with Python's standard library.

Requests use verified HTTPS and set store=False to disable storage for
later retrieval. OpenAI's separate abuse-monitoring retention may apply.
"""

import http.client
import json
import os
import ssl


class OpenAIClientError(RuntimeError):
    """The request failed or the API did not return completed text."""


def send_prompt(prompt: str, *, model: str, timeout: float = 60.0) -> str:
    """Send one prompt using OPENAI_API_KEY and return the generated text.

    The model must be available to your API project. The timeout is in
    seconds and applies to socket operations.
    """
    if not isinstance(prompt, str) or not prompt.strip():
        raise ValueError("prompt must be a non-empty string")
    if not isinstance(model, str) or not model.strip():
        raise ValueError("model must be a non-empty string")

    api_key = os.environ.get("OPENAI_API_KEY", "").strip()
    if not api_key:
        raise OpenAIClientError("Set the OPENAI_API_KEY environment variable.")
    if not api_key.isascii() or any(not 33 <= ord(char) <= 126 for char in api_key):
        raise OpenAIClientError("OPENAI_API_KEY contains invalid characters.")

    body = json.dumps({"model": model, "input": prompt, "store": False}).encode("utf-8")
    try:
        connection = http.client.HTTPSConnection(
            "api.openai.com", timeout=timeout, context=ssl.create_default_context()
        )
        try:
            connection.request(
                "POST",
                "/v1/responses",
                body=body,
                headers={
                    "Authorization": "Bearer " + api_key,
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                },
            )
            with connection.getresponse() as response:
                if not 200 <= response.status < 300:
                    raise OpenAIClientError(f"OpenAI API returned HTTP {response.status}.")
                raw = response.read()
        finally:
            connection.close()
    except (OSError, http.client.HTTPException):
        raise OpenAIClientError("Could not complete the HTTPS request to OpenAI.") from None

    try:
        data = json.loads(raw)
        if data["status"] != "completed":
            raise OpenAIClientError("The OpenAI response did not complete.")
        parts = [
            part["text"]
            for item in data["output"]
            if item["type"] == "message" and item.get("role") == "assistant"
            for part in item["content"]
            if part["type"] == "output_text"
        ]
        answer = "".join(parts)
    except (ValueError, KeyError, TypeError, AttributeError):
        raise OpenAIClientError("OpenAI returned an unexpected response format.") from None

    if not answer:
        raise OpenAIClientError("The OpenAI response contained no generated text.")
    return answer
