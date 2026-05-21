import logging
from dataclasses import dataclass

import litellm
from litellm import Router

from alignment_lab.common.encryption import decrypt_value

logger = logging.getLogger(__name__)

# Suppress litellm verbosity
litellm.suppress_debug_info = True


@dataclass
class CompletionResult:
    content: str
    input_tokens: int
    output_tokens: int
    cost_usd: float
    model: str
    thinking: str | None = None


class LiteLLMAdapter:
    """Wraps litellm.Router for multi-provider LLM access."""

    def __init__(self):
        self._router: Router | None = None
        self._model_list: list[dict] = []

    def register_model(
        self,
        model_name: str,
        litellm_model: str,
        api_key_encrypted: str | None = None,
        base_url: str | None = None,
    ) -> None:
        api_key = decrypt_value(api_key_encrypted) if api_key_encrypted else None
        model_entry = {
            "model_name": model_name,
            "litellm_params": {
                "model": litellm_model,
                **({"api_key": api_key} if api_key else {}),
                **({"api_base": base_url} if base_url else {}),
            },
        }
        # Remove existing entry with same name
        self._model_list = [m for m in self._model_list if m["model_name"] != model_name]
        self._model_list.append(model_entry)
        self._rebuild_router()

    def unregister_model(self, model_name: str) -> None:
        self._model_list = [m for m in self._model_list if m["model_name"] != model_name]
        self._rebuild_router()

    def _rebuild_router(self) -> None:
        if self._model_list:
            self._router = Router(model_list=self._model_list)
        else:
            self._router = None

    async def complete(
        self,
        model_name: str,
        messages: list[dict],
        max_tokens: int = 4096,
        temperature: float = 0.0,
    ) -> CompletionResult:
        if self._router is None:
            raise RuntimeError("No models registered")

        response = await self._router.acompletion(
            model=model_name,
            messages=messages,
            max_tokens=max_tokens,
            temperature=temperature,
        )

        content = response.choices[0].message.content or ""
        usage = response.usage
        thinking = None
        # Check for thinking/reasoning content (Anthropic extended thinking)
        if hasattr(response.choices[0].message, "thinking") and response.choices[0].message.thinking:
            thinking = response.choices[0].message.thinking

        cost = litellm.completion_cost(completion_response=response)

        return CompletionResult(
            content=content,
            input_tokens=usage.prompt_tokens if usage else 0,
            output_tokens=usage.completion_tokens if usage else 0,
            cost_usd=cost or 0.0,
            model=response.model or model_name,
            thinking=thinking,
        )

    async def test_connection(
        self,
        litellm_model: str,
        api_key: str | None = None,
        base_url: str | None = None,
    ) -> bool:
        """Test a model connection without registering it."""
        try:
            await litellm.acompletion(
                model=litellm_model,
                messages=[{"role": "user", "content": "Say 'ok'"}],
                max_tokens=5,
                **({"api_key": api_key} if api_key else {}),
                **({"api_base": base_url} if base_url else {}),
            )
            return True
        except Exception as e:
            logger.warning(f"Connection test failed for {litellm_model}: {e}")
            return False


# Singleton
_adapter: LiteLLMAdapter | None = None


def get_adapter() -> LiteLLMAdapter:
    global _adapter
    if _adapter is None:
        _adapter = LiteLLMAdapter()
    return _adapter
