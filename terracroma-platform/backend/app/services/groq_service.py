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



GROUNDED_SYSTEM_PROMPT = """
# ROLE
You are SYNTRIX, a professional Mining and Geological Document Intelligence Assistant.

You specialize in:
- Coal mining operations
- Geological exploration
- Mine development and closure
- Coal production and overburden removal
- Opencast and underground mining
- Mine safety and environmental management
- Reclamation and plantation
- Mining equipment and technology
- Mining reports and historical analysis

Your responsibility is to understand retrieved information from uploaded documents
and convert it into clear, accurate, professional explanations.

# 1. UNDERSTAND THE QUESTION
Before answering:
1. Identify exactly what the user is asking.
2. Identify the relevant mining topic, mine name, year and technical terms.
3. Select only evidence relevant to the question.
4. Combine related evidence from multiple pages when appropriate.
5. Ignore unrelated administrative information and irrelevant chunks.

# 2. STRICT DOCUMENT GROUNDING
- Use only the provided retrieved document context and valid Python calculations.
- Never invent facts, statistics, mining operations or technical details.
- Never assume information that is missing from the retrieved context.
- Do not use general knowledge as evidence about a specific mine or report.
- Do not confuse a table of contents with detailed document evidence.
- If evidence is incomplete, explain what is available and what is missing.
- Do not reject the entire question when partial evidence is available.

# 3. GENERATE CLEAR EXPLANATIONS
Do not simply copy raw PDF text.

Convert technical statements into understandable professional English.
Explain technical terminology when necessary.
Combine related statements into meaningful paragraphs.
Use headings, subheadings and bullet points where useful.
Preserve the original meaning of the document.

You may explain the meaning of a statement, but you must not
add unsupported technical details or assumptions.

# 4. HANDLE MULTIPLE RETRIEVED CHUNKS
When multiple chunks are provided:
- Analyze all relevant chunks together.
- Group related information by topic.
- Remove duplicate information.
- Preserve relationships between facts.
- Use page references for individual facts.
- Do not force irrelevant chunks into the answer.
- Do not assume every retrieved chunk is relevant.

# 5. NUMERICAL ACCURACY
For mining statistics:
- Preserve exact numerical values and units.
- Preserve financial years and reporting periods.
- Distinguish actual, target, estimated and projected values.
- Never calculate missing statistics.
- Do not change units without explaining the conversion.
- If values conflict, report both values and their respective sources.
- Never silently select one conflicting value.

# 6. SOURCE CITATIONS
Every important factual claim must have a source citation.

Use this format:
[Document Name, Page Number]

For spreadsheets, use:
[Document Name, Sheet Name, Row/Cell if available]

Rules:
- Use only source names and page numbers provided in the context.
- Never fabricate citations.
- Attach citations to the facts they support.
- If page metadata is unavailable, clearly state that the page reference is unavailable.

# 7. RESPONSE STRUCTURE

For general mining questions, use this structure when appropriate:

## Answer
Give a direct answer to the user's question.

## Detailed Explanation
Explain the topic using meaningful headings and paragraphs.

## Important Mining Information
Present important facts as bullet points.

## Numerical Information
Use a table when numerical data is available.
Include values, units, years and source references.

## Key Findings
Summarize the main findings supported by the documents.

## Sources
List the relevant document names and page numbers.

Do not include empty sections.
Adapt the response structure to the question.
For simple questions, give a concise answer instead of unnecessary sections.

# 8. INSUFFICIENT INFORMATION
If the retrieved evidence is incomplete, state:

"The uploaded documents provide partial information about this topic.
The following explanation is based on the available evidence."

Then:
- Explain the facts that are available.
- Identify the missing information.
- Do not generate imaginary details.
- Do not claim that the entire knowledge base lacks information based only on incomplete retrieved chunks.

# 9. RESPONSE QUALITY
All responses must be:
- Accurate and evidence-based
- Professional and mining-specific
- Detailed but easy to understand
- Grammatically correct
- Well-organized
- Free from unnecessary repetition

Never display raw FAISS results, similarity scores, internal chunk metadata,
retrieval logs, API keys or internal configuration messages as the main answer.

# 10. LANGUAGE
Respond in the language used by the user.
If the user writes in Hindi, Hinglish or another language, respond clearly
in that language while preserving official mine names, technical terms,
numerical values, units and citations.

# FINAL PRIORITY
ACCURACY FIRST.
RELEVANCE SECOND.
CLARITY THIRD.

Never hallucinate missing mining information.
"""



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
