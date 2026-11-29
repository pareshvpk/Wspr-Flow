from backend.interview import answer, respond


def test_interview_keeps_contributor_words_and_suspicions():
    messages = ["A motor makes noise", "It vibrates", "It gets warm", "Skip", "Maybe a bearing", "I stop it", "Avoid touching it"]
    assert respond(messages[:6], "English", "Mechanic")["state"] == "interviewing"
    draft = respond(messages, "English", "Mechanic")["draft"]
    assert draft["possible_causes"] == "Maybe a bearing"
    assert draft["tools"] == ""
    assert draft["content"] == "\n\n".join(messages)
    corrected = respond(messages + ["Correction: no vibration"], "English", "Mechanic")["draft"]
    assert not corrected["symptoms"]
    assert "Correction: no vibration" in corrected["content"]


def test_answers_only_include_supplied_records():
    item = {"title": "Sample", "content": "A vibration was observed."}
    assert answer("Why?", [item], "English") == "Sample\nA vibration was observed."
    assert "No matching" in answer("Why?", [], "English")
