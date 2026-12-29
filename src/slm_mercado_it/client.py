"""Cliente mínimo de la API de chat compatible con OpenAI (vLLM, llama.cpp)."""

from dataclasses import dataclass

import httpx


@dataclass(frozen=True)
class Completion:
    content: str
    finish_reason: str
    input_tokens: int
    output_tokens: int


class ChatClient:
    def __init__(self, base_url: str, model: str, api_key: str | None = None, timeout: float = 600):
        headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
        self.model = model
        self._http = httpx.Client(base_url=base_url.rstrip("/") + "/", headers=headers, timeout=timeout)

    def complete(self, messages: list[dict], schema: dict, max_tokens: int = 2048) -> Completion:
        response = self._http.post(
            "chat/completions",
            json={
                "model": self.model,
                "messages": messages,
                "temperature": 0,
                "max_tokens": max_tokens,
                # No guided_json: vLLM lo quitó en la 0.12. response_format vale para vLLM y llama.cpp
                "response_format": {
                    "type": "json_schema",
                    "json_schema": {"name": "extraction", "strict": True, "schema": schema},
                },
                # Sin razonamiento previo en los modelos que lo traen (Qwen3); los demás lo ignoran
                "chat_template_kwargs": {"enable_thinking": False},
            },
        )
        if response.is_error:
            raise httpx.HTTPStatusError(
                f"HTTP {response.status_code}: {response.text[:500]}",
                request=response.request,
                response=response,
            )
        body = response.json()
        choice, usage = body["choices"][0], body.get("usage") or {}
        return Completion(
            content=choice["message"]["content"] or "",
            finish_reason=choice["finish_reason"],
            input_tokens=usage.get("prompt_tokens", 0),
            output_tokens=usage.get("completion_tokens", 0),
        )
