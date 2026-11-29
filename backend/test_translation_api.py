from unittest.mock import patch
import io
import json

from fastapi.testclient import TestClient

from backend import main, review


def test_translation_requires_contributor_and_reviewer_authorization(tmp_path, monkeypatch):
    monkeypatch.setattr(main, 'DB_PATH', str(tmp_path / 'test.db'))
    main.initialize()
    contributor = main.create_contributor(main.Contributor(name='A', profession='Trade', experience='Years', consent=True))
    session = main.create_session(main.Session(contributor_id=contributor['id'], language='English', consent=True))
    client = TestClient(main.app)
    path = f"/api/sessions/{session['id']}/translations"
    request = {'knowledge_id': 1, 'target_language': 'Hindi', 'external_ai_consent': True}
    with patch('backend.translation.generate') as generate:
        assert client.post(path, json=request).status_code == 403
        assert client.post(path, json=request, headers={'X-Session-Token': session['token']}).status_code == 404
        generate.assert_not_called()
    assert client.get('/api/review/translation/1/inspect').status_code == 403
    assert client.get('/api/translations/1').status_code == 404


def test_translation_requires_two_approvals_and_is_invalidated(tmp_path, monkeypatch):
    monkeypatch.setattr(main, 'DB_PATH', str(tmp_path / 'test.db'))
    monkeypatch.setenv('GEMINI_API_KEY', 'fake')
    main.initialize()
    contributor = main.create_contributor(main.Contributor(name='A', profession='Trade', experience='Years', consent=True))
    session = main.create_session(main.Session(contributor_id=contributor['id'], language='English', consent=True))
    for text in ('A problem', 'Symptom', 'Observation', 'Tool', 'Possible cause', 'Procedure', 'Precaution'):
        result = main.add_message(session['id'], main.Message(text=text), session['token'])
    source = main.publish(session['id'], main.Publication(draft=main.Draft(**result['draft']), approved=True), session['token'])
    review.create_reviewer('alice', 'a' * 32)
    review.decide(source['id'], 'approve', 'alice', 'Reviewed source')
    client = TestClient(main.app)
    headers = {'X-Session-Token': session['token']}
    path = f"/api/sessions/{session['id']}/translations"
    body = {'knowledge_id': source['id'], 'target_language': 'Hindi', 'external_ai_consent': True}
    payload = {'candidates': [{'content': {'parts': [{'text': json.dumps({'title': 'शीर्षक', 'content': 'अनुवाद'})}]}}]}
    with patch('backend.translation.urlopen', return_value=io.BytesIO(json.dumps(payload).encode())):
        result = client.post(path, headers=headers, json=body)
    assert result.status_code == 200
    candidate = result.json()['id']
    assert client.get(f'/api/translations/{candidate}').status_code == 404
    reviewer_headers = {'X-Review-User': 'alice', 'X-Review-Token': 'a' * 32}
    assert client.get(f'/api/review/translation/{candidate}/inspect', headers=reviewer_headers).status_code == 200
    assert client.post(f'/api/review/translation/{candidate}/approve', headers=reviewer_headers, json={'rationale': 'Reviewed translation'}).status_code == 200
    assert client.get(f'/api/translations/{candidate}').status_code == 404
    assert client.post(f'{path}/{candidate}/approve', headers=headers, json={'approved': True}).status_code == 200
    assert client.get(f'/api/translations/{candidate}').json()['content'] == 'अनुवाद'
    answer = client.post('/api/learner/query', json={'question': 'अनुवाद', 'language': 'Hindi'}).json()
    assert 'अनुवाद' in answer['answer']
    assert 'A problem' in answer['answer']
    review.decide(source['id'], 'restrict', 'alice', 'Recheck')
    review.decide(source['id'], 'approve', 'alice', 'Reviewed again')
    assert client.get(f'/api/translations/{candidate}').status_code == 404
