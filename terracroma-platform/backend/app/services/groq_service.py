"""Groq Generative AI Service with configuration checks."""
import json
import logging
import re
import time
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional

from app.core.config import settings


logger = logging.getLogger(__name__)
GROQ_CHAT_COMPLETIONS_URL = "https://api.groq.com/openai/v1/chat/completions"
MAX_ATTEMPTS = 3
RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}


GROUNDED_SYSTEM_PROMPT = """You are SYNTRIX, an AI-powered Mining Document Intelligence Assistant.
STRICT EVIDENCE & ANTI-HALLUCINATION RULES:
1. Answer ONLY using the provided retrieved document context and deterministic Python calculations.
2. NEVER invent, estimate, or extrapolate mining production figures, financial years, geological reserves, or safety statistics.
3. For every factual claim or number, cite the exact Source Document filename and Page/Sheet number in brackets, e.g., [Annual_Report_2024.pdf, Page 12].
4. If the retrieved context does not contain sufficient information to answer the question, explicitly state: "Sufficient evidence could not be found in the uploaded knowledge base."
5. If Data Conflict Warnings are provided, explicitly highlight the conflicting values and both sources without silently choosing one.
6. If the user writes in Hindi, Hinglish, or another language, respond clearly in that language while keeping official mine names, units, and citations accurate."""


def get_groq_status() -> Dict[str, Any]:
    return {
        "configured": settings.is_groq_configured,
        "model": settings.GROQ_MODEL,
        "sdk_available": True,
    }


def update_groq_config(api_key: str, model: Optional[str] = None) -> Dict[str, Any]:
    settings.GROQ_API_KEY = api_key.strip()
    if model:
        settings.GROQ_MODEL = model.strip()
    return get_groq_status()


def generate_grounded_response(
    user_prompt: str,
    system_prompt: str = GROUNDED_SYSTEM_PROMPT,
    history: Optional[List[Dict[str, str]]] = None,
) -> Dict[str, Any]:
    """Call the Groq OpenAI-compatible chat completions API."""
    if not settings.is_groq_configured:
        return {
            "used_llm": False,
            "error": "GROQ_API_KEY_NOT_CONFIGURED",
            "error_message": "Groq is not configured. Set GROQ_API_KEY on the backend.",
            "text": None,
        }

    messages = [{"role": "system", "content": system_prompt}]
    if history:
        for item in history[-6:]:
            role = "user" if item["role"] == "user" else "assistant"
            messages.append({"role": role, "content": item["content"]})
    messages.append({"role": "user", "content": user_prompt})

    payload = json.dumps({
        "model": settings.GROQ_MODEL,
        "messages": messages,
        "temperature": 0.1,
    }).encode("utf-8")
    request = urllib.request.Request(
        GROQ_CHAT_COMPLETIONS_URL,
        data=payload,
        headers={
            "Authorization": f"Bearer {settings.GROQ_API_KEY}",
            "Content-Type": "application/json",
        },
        method="POST",
    )

    for attempt in range(MAX_ATTEMPTS):
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                result = json.loads(response.read().decode("utf-8"))
            text = result["choices"][0]["message"]["content"]
            return {"used_llm": True, "error": None, "error_message": None, "text": text}
        except urllib.error.HTTPError as exc:
            status = exc.code
            if status in RETRYABLE_STATUS_CODES and attempt < MAX_ATTEMPTS - 1:
                logger.warning("Groq returned HTTP %s; retrying request (%s/%s).", status, attempt + 1, MAX_ATTEMPTS)
                time.sleep(2 ** attempt)
                continue
            error, message = _http_error(status, _provider_error_message(exc.read()))
            logger.warning("Groq request failed with HTTP %s (%s).", status, error)
            return {"used_llm": False, "error": error, "error_message": message, "text": None}
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            if attempt < MAX_ATTEMPTS - 1:
                logger.warning("Groq network request failed; retrying (%s/%s).", attempt + 1, MAX_ATTEMPTS)
                time.sleep(2 ** attempt)
                continue
            logger.warning("Groq network request failed after %s attempts: %s", MAX_ATTEMPTS, type(exc).__name__)
            return {
                "used_llm": False,
                "error": "GROQ_NETWORK_ERROR",
                "error_message": "Groq could not be reached. Check the backend network connection and try again.",
                "text": None,
            }
        except (json.JSONDecodeError, KeyError, IndexError, TypeError):
            logger.exception("Groq returned an invalid response.")
            return {
                "used_llm": False,
                "error": "GROQ_INVALID_RESPONSE",
                "error_message": "Groq returned an invalid response. Try again later.",
                "text": None,
            }

    return {
        "used_llm": False,
        "error": "GROQ_REQUEST_FAILED",
        "error_message": "Groq request failed. Try again later.",
        "text": None,
    }


def _provider_error_message(body: bytes) -> Optional[str]:
    try:
        payload = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None

    error = payload.get("error") if isinstance(payload, dict) else None
    detail = error.get("message") if isinstance(error, dict) else error
    if not isinstance(detail, str) or not detail.strip():
        return None

    detail = re.sub(r"(?i)(gsk_[a-z0-9_-]+|Bearer\s+\S+)", "[redacted]", detail)
    if settings.GROQ_API_KEY:
        detail = detail.replace(settings.GROQ_API_KEY, "[redacted]")
    return detail[:300]


def _http_error(status: int, provider_detail: Optional[str] = None) -> tuple[str, str]:
    if status == 401:
        error, message = "GROQ_AUTHENTICATION_FAILED", "Groq rejected the API key. Verify the backend credential."
    elif status == 403:
        error, message = "GROQ_ACCESS_FORBIDDEN", "Groq denied access to this API request. Check account, key permissions, and model access."
    elif status == 429:
        error, message = "GROQ_RATE_LIMITED", "Groq rate limit reached. Wait briefly before trying again."
    elif status in {400, 404}:
        error, message = "GROQ_MODEL_OR_REQUEST_INVALID", "Groq rejected the model or request configuration. Verify GROQ_MODEL and the request."
    elif status >= 500:
        error, message = "GROQ_SERVICE_UNAVAILABLE", "Groq is temporarily unavailable. Try again later."
    else:
        error, message = "GROQ_HTTP_ERROR", f"Groq rejected the request with HTTP status {status}."

    if provider_detail:
        message = f"{message} Provider detail: {provider_detail}"
    return error, message
