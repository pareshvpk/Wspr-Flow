import io
import json

import pytest

from backend import main, translation


@pytest.fixture
def database(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "DB_PATH", str(tmp_path / "test.db"))
    main.initialize()
    return 1


def test_consent_and_configuration_prevent_external_sharing(database, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "fake")
    monkeypatch.setattr(translation, "urlopen", lambda *a, **kw: pytest.fail("network called"))
    for consent in (False, None, 1):
        assert translation.generate(database, "Hindi", consent)["status"] == "unavailable"
    monkeypatch.delenv("GEMINI_API_KEY")
    assert translation.generate(database, "Hindi", True)["status"] == "unavailable"


def test_translation_is_only_a_candidate_with_complete_source(database, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "fake")
    response = {"candidates": [{"content": {"parts": [{"text": json.dumps({"title": "translated title", "content": "translated content"})}]}}]}
    monkeypatch.setattr(translation, "urlopen", lambda *a, **kw: io.BytesIO(json.dumps(response).encode()))
    result = translation.generate(database, "Hindi", True)
    assert result["status"] == "pending_review"
    assert result["source"] == {"id": database, "title": "Sample observation", "content": "This is a sample observation.", "language": "English"}
    assert result["translation"] == {"title": "translated title", "content": "translated content", "language": "Hindi"}
    candidate_id = result["id"]
    assert translation.get_candidate(candidate_id)["source"] == result["source"]
    assert translation.get_public(candidate_id) is None
    assert translation.search_public("translated", "Hindi") == []
    assert not translation.approve_contributor(candidate_id, 999)
    assert not translation.approve_reviewer(candidate_id, "qualified-reviewer", " ")
    assert translation.approve_reviewer(candidate_id, "qualified-reviewer", "Full source and meaning checked")
    assert translation.get_public(candidate_id) is None
    assert translation.approve_contributor(candidate_id, 1)
    assert translation.get_public(candidate_id)["content"] == "translated content"
    results = translation.search_public("translated", "Hindi")
    assert len(results) == 1
    assert results[0]["source"]["content"] == "This is a sample observation."
    assert results[0]["contributor_name"] == "SkillVault demo"
    assert translation.search_public("translated", "English") == []
    assert translation.search_public("missing", "Hindi") == []
    with main.db() as connection:
        connection.execute("UPDATE knowledge SET safety_restricted=1 WHERE id=?", (database,))
    assert translation.search_public("translated", "Hindi") == []
    with main.db() as connection:
        connection.execute("UPDATE knowledge SET safety_restricted=0,status='superseded' WHERE id=?", (database,))
    assert translation.search_public("translated", "Hindi") == []
    with main.db() as connection:
        connection.execute("UPDATE knowledge SET status='approved' WHERE id=?", (database,))
    assert translation.revoke_reviewer(candidate_id, "qualified-reviewer", "Needs revision")
    assert translation.get_public(candidate_id) is None
    assert translation.search_public("translated", "Hindi") == []
    assert translation.approve_reviewer(candidate_id, "qualified-reviewer", "Full source checked again")
    with main.db() as connection:
        translation.invalidate_source(connection, database)
        connection.execute("UPDATE knowledge SET safety_restricted=1 WHERE id=?", (database,))
        connection.execute("UPDATE knowledge SET safety_restricted=0 WHERE id=?", (database,))
    assert translation.get_public(candidate_id) is None
    history = translation.get_history(candidate_id)
    assert [event["action"] for event in history] == ["reviewer_approved", "contributor_approved", "reviewer_revoked", "reviewer_approved", "invalidated"]
    assert history[0]["rationale"] == "Full source and meaning checked"
    assert all(event["created_at"] for event in history)


def test_restricted_source_and_invalid_response_never_produce_candidate(database, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "fake")
    monkeypatch.setattr(translation, "urlopen", lambda *a, **kw: pytest.fail("network called"))
    with main.db() as connection:
        connection.execute("UPDATE knowledge SET safety_restricted=1 WHERE id=?", (database,))
    assert translation.generate(database, "Hindi", True)["status"] == "unavailable"


def test_source_restricted_during_network_request_cannot_revive_candidate(database, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "fake")
    def respond(*args, **kwargs):
        with main.db() as connection:
            translation.invalidate_source(connection, database)
            connection.execute("UPDATE knowledge SET safety_restricted=1 WHERE id=?", (database,))
            connection.execute("UPDATE knowledge SET safety_restricted=0 WHERE id=?", (database,))
        payload = {"candidates": [{"content": {"parts": [{"text": '{"title":"x","content":"y"}'}]}}]}
        return io.BytesIO(json.dumps(payload).encode())
    monkeypatch.setattr(translation, "urlopen", respond)
    assert translation.generate(database, "Hindi", True)["status"] == "unavailable"
    with main.db() as connection:
        connection.execute("UPDATE knowledge SET safety_restricted=0 WHERE id=?", (database,))
    for output in ('{"title":"x","content":"y","approved":true}', '{"title":"x","content":false}', '{"title":"x","content":" "}', 'invalid'):
        payload = {"candidates": [{"content": {"parts": [{"text": output}]}}]}
        monkeypatch.setattr(translation, "urlopen", lambda *a, payload=payload, **kw: io.BytesIO(json.dumps(payload).encode()))
        assert translation.generate(database, "Hindi", True)["status"] == "unavailable"
    monkeypatch.setattr(translation, "urlopen", lambda *a, **kw: (_ for _ in ()).throw(TimeoutError()))
    assert translation.generate(database, "Hindi", True)["status"] == "unavailable"
