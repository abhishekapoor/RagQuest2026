import time
from google import genai
from google.genai import types

from app.config import GEMINI_API_KEY, GEMINI_MODEL, logger

_CLIENT: genai.Client | None = None


class LLMUnavailableError(RuntimeError):
    """Raised when Gemini API is unconfigured or fails after retries."""


def get_genai_client() -> genai.Client:
    global _CLIENT
    if not GEMINI_API_KEY:
        raise LLMUnavailableError("GEMINI_API_KEY is not configured.")
    if _CLIENT is None:
        _CLIENT = genai.Client(api_key=GEMINI_API_KEY)
    return _CLIENT


def generate_text(
    prompt: str,
    model: str | None = None,
    temperature: float | None = None,
    response_mime_type: str | None = None,
    max_retries: int = 3,
    base_delay: float = 1.0,
) -> str:
    """
    Call Gemini with exponential backoff on transient errors / rate limits.
    """
    client = get_genai_client()
    target_model = model or GEMINI_MODEL

    config_kwargs = {}
    if temperature is not None:
        config_kwargs["temperature"] = temperature
    if response_mime_type is not None:
        config_kwargs["response_mime_type"] = response_mime_type
    config = types.GenerateContentConfig(**config_kwargs) if config_kwargs else None

    last_exc: Exception | None = None
    for attempt in range(1, max_retries + 1):
        try:
            kwargs = {"model": target_model, "contents": prompt}
            if config is not None:
                kwargs["config"] = config
            response = client.models.generate_content(**kwargs)
            text = (response.text or "").strip()
            if not text:
                raise ValueError("Gemini returned an empty response")
            return text
        except Exception as exc:
            last_exc = exc
            msg = str(exc).lower()
            is_retryable = any(
                token in msg
                for token in ("429", "rate", "quota", "resource_exhausted", "503", "500", "timeout", "unavailable", "connection")
            )
            logger.warning(
                "Gemini call failed (attempt %d/%d, retryable=%s): %s",
                attempt,
                max_retries,
                is_retryable,
                exc,
            )
            if not is_retryable or attempt == max_retries:
                break
            time.sleep(base_delay * (2 ** (attempt - 1)))

    raise LLMUnavailableError(f"Gemini request failed: {last_exc}") from last_exc
