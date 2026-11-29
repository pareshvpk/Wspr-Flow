import io
import json
from urllib.error import HTTPError

from backend import provider


SOURCES = [{"title": "Motor", "content": "Maybe a bearing. Stop before checking."},
           {"title": "Other", "content": "Keep clear."}]


def test_no_network_without_separate_consent_or_key(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "key")
    monkeypatch.setattr(provider, "urlopen", lambda *a, **kw: (_ for _ in ()).throw(AssertionError("network")))
    assert provider.enhance_answer("question", SOURCES)["status"] == "keyless"
    monkeypatch.delenv("GEMINI_API_KEY")
    assert provider.enhance_answer("question", SOURCES, True)["status"] == "fallback"


def test_only_full_selected_source_is_returned(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "key")
    payload = {"candidates": [{"content": {"parts": [{"text": '{"indices": [0]}'}]}}]}
    monkeypatch.setattr(provider, "urlopen", lambda *a, **kw: io.BytesIO(json.dumps(payload).encode()))
    result = provider.enhance_answer("question", SOURCES, True)
    assert result == {"answer": "Motor\nMaybe a bearing. Stop before checking.", "status": "enhanced", "reason": None, "indices": [0]}


def test_invalid_or_unavailable_provider_falls_back(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "key")
    for response in ['{"indices": [2]}', '{"indices": [true]}', '{"answer": "invented"}']:
        payload = {"candidates": [{"content": {"parts": [{"text": response}]}}]}
        monkeypatch.setattr(provider, "urlopen", lambda *a, **kw: io.BytesIO(json.dumps(payload).encode()))
        assert provider.enhance_answer("question", SOURCES, True)["status"] == "fallback"
    monkeypatch.setattr(provider, "urlopen", lambda *a, **kw: (_ for _ in ()).throw(HTTPError("url", 429, "rate", {}, None)))
    assert provider.enhance_answer("question", SOURCES, True)["status"] == "fallback"


def test_follow_up_requires_explicit_contributor_consent(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "key")
    monkeypatch.setattr(provider, "urlopen", lambda *a, **kw: (_ for _ in ()).throw(AssertionError("network")))
    for consent in (False, None, 1):
        assert provider.select_follow_up(["private"], ["What happened?"], consent) is None
    monkeypatch.delenv("GEMINI_API_KEY")
    assert provider.select_follow_up(["private"], ["What happened?"], True) is None


def test_follow_up_only_returns_predefined_prompt_and_falls_back(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "key")
    options = ["What happened?", "What did you observe?"]
    def reply(value):
        payload = {"candidates": [{"content": {"parts": [{"text": value}]}}]}
        return io.BytesIO(json.dumps(payload).encode())
    monkeypatch.setattr(provider, "urlopen", lambda *a, **kw: reply('{"index": 1, "question": "invented"}'))
    assert provider.select_follow_up(["expert observation"], options, True) == options[1]
    for value in ('{"index": true}', '{"index": 2}', '{"question": "invented"}', 'invalid'):
        monkeypatch.setattr(provider, "urlopen", lambda *a, value=value, **kw: reply(value))
        assert provider.select_follow_up(["expert observation"], options, True) is None
    monkeypatch.setattr(provider, "urlopen", lambda *a, **kw: (_ for _ in ()).throw(TimeoutError()))
    assert provider.select_follow_up(["expert observation"], options, True) is None
