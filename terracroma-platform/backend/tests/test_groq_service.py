import io
import json
import sys
import urllib.error
from pathlib import Path
from unittest.mock import patch

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

class _FakeResponse:
    def __init__(self, payload):
        self.payload = json.dumps(payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self):
        return self.payload


def _http_error(status, detail="model access denied"):
    return urllib.error.HTTPError(
        url="https://api.groq.com/openai/v1/chat/completions",
        code=status,
        msg="request failed",
        hdrs=None,
        fp=io.BytesIO(json.dumps({"error": {"message": detail}}).encode("utf-8")),
    )


def _load_groq_service():
    from app.core.config import settings
    from app.services.groq_service import generate_grounded_response

    return settings, generate_grounded_response


def test_groq_returns_generated_text():
    settings, generate_grounded_response = _load_groq_service()
    with patch.object(settings, "GROQ_API_KEY", "test-key"), \
         patch("app.services.groq_service.urllib.request.urlopen", return_value=_FakeResponse({
             "choices": [{"message": {"content": "Grounded answer"}}],
         })):
        result = generate_grounded_response("question")

    assert result["used_llm"] is True
    assert result["text"] == "Grounded answer"
    assert result["error"] is None


def test_groq_permission_error_is_actionable_without_raw_response():
    settings, generate_grounded_response = _load_groq_service()
    with patch.object(settings, "GROQ_API_KEY", "test-key"), \
         patch("app.services.groq_service.urllib.request.urlopen", side_effect=_http_error(403)), \
         patch("app.services.groq_service.time.sleep"):
        result = generate_grounded_response("question")

    assert result["used_llm"] is False
    assert result["error"] == "GROQ_ACCESS_FORBIDDEN"
    assert "model access denied" in result["error_message"]


def test_groq_retries_rate_limit_then_succeeds():
    settings, generate_grounded_response = _load_groq_service()
    response = _FakeResponse({"choices": [{"message": {"content": "Recovered"}}]})
    with patch.object(settings, "GROQ_API_KEY", "test-key"), \
         patch("app.services.groq_service.urllib.request.urlopen", side_effect=[_http_error(429), response]), \
         patch("app.services.groq_service.time.sleep"):
        result = generate_grounded_response("question")

    assert result["used_llm"] is True
    assert result["text"] == "Recovered"


def test_groq_without_key_does_not_make_request():
    settings, generate_grounded_response = _load_groq_service()
    with patch.object(settings, "GROQ_API_KEY", ""), \
         patch("app.services.groq_service.urllib.request.urlopen") as urlopen:
        result = generate_grounded_response("question")

    assert result["error"] == "GROQ_API_KEY_NOT_CONFIGURED"
    urlopen.assert_not_called()


def test_groq_redacts_provider_echoed_api_key():
    settings, generate_grounded_response = _load_groq_service()
    secret = "gsk_test_123456789012345"
    with patch.object(settings, "GROQ_API_KEY", secret), \
         patch("app.services.groq_service.urllib.request.urlopen", side_effect=_http_error(403, f"denied: {secret}")):
        result = generate_grounded_response("question")

    assert secret not in result["error_message"]
    assert "[redacted]" in result["error_message"]
