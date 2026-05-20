import asyncio


class LLMUnavailableError(RuntimeError):
    """Raised when the external LLM provider is unavailable."""


async def call_external_llm(prompt: str, fail: bool = False, delay_seconds: float = 0.1) -> str:
    await asyncio.sleep(delay_seconds)
    if fail:
        raise LLMUnavailableError("external LLM provider timed out")
    return f"LLM summary for: {prompt}"
