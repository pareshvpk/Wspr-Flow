import os
import tempfile
import unittest
from unittest.mock import patch

from fastapi import HTTPException
from pydantic import ValidationError

from backend import main
from backend import review


class SafetyTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.old_path = main.DB_PATH
        main.DB_PATH = os.path.join(self.directory.name, "test.db")
        main.initialize()
        self.contributor = main.create_contributor(main.Contributor(name="A", profession="Carpenter", experience="10 years", consent=True))

    def tearDown(self):
        main.DB_PATH = self.old_path
        self.directory.cleanup()

    def test_contributor_capture_requires_explicit_consent(self):
        payload = {"name": "Private", "profession": "Trade", "experience": "Years"}
        for body in (payload, {**payload, "consent": 1}):
            with self.assertRaises(ValidationError):
                main.Contributor(**body)
        with self.assertRaises(HTTPException):
            main.create_contributor(main.Contributor(**payload, consent=False))
        with main.db() as connection:
            self.assertEqual(connection.execute("SELECT count(*) FROM contributors WHERE name='Private'").fetchone()[0], 0)
        response = main.create_contributor(main.Contributor(**payload, consent=True))
        self.assertNotIn("consent", response)

    def test_consent_approval_and_restriction(self):
        with self.assertRaises(HTTPException):
            main.create_session(main.Session(contributor_id=self.contributor["id"], language="English", consent=False))
        session = main.create_session(main.Session(contributor_id=self.contributor["id"], language="English", consent=True))
        for text in ("Wood grain", "The grain is visible.", "A darker grain is visible.", "None", "Unknown", "Observe", "Take care"):
            result = main.add_message(session["id"], main.Message(text=text), session["token"])
        draft = result["draft"]
        self.assertEqual(main.list_knowledge(q="grain")["items"], [])
        with self.assertRaises(HTTPException):
            main.publish(session["id"], main.Publication(draft=main.Draft(**draft), approved=False), session["token"])
        published = main.publish(session["id"], main.Publication(draft=main.Draft(**draft), approved=True), session["token"])
        self.assertEqual(main.list_knowledge(q="grain")["items"], [])
        self.assertEqual(review.show(published["id"])["source_transcript"], draft["content"])
        with self.assertRaises(ValueError):
            review.decide(published["id"], "approve", " ", "Reviewed")
        self.assertEqual(main.list_knowledge(q="grain")["items"], [])
        review.decide(published["id"], "approve", "Qualified reviewer", "Reviewed contribution")
        self.assertEqual(main.list_knowledge(q="grain")["items"][0]["id"], published["id"])
        self.assertEqual(main.knowledge_detail(published["id"])["content"], draft["content"])
        self.assertEqual(main.learner_query(main.LearnerQuery(question="grain"))["sources"][0]["id"], published["id"])
        review.decide(published["id"], "restrict", "Qualified reviewer", "Needs another review")
        self.assertEqual(main.list_knowledge(q="grain")["items"], [])
        with self.assertRaises(HTTPException):
            main.knowledge_detail(published["id"])
        with patch("backend.interview.answer", return_value="No approved information found."):
            self.assertEqual(main.learner_query(main.LearnerQuery(question="grain"))["sources"], [])
        with main.db() as connection:
            decisions = connection.execute("SELECT decision FROM safety_reviews WHERE knowledge_id=? ORDER BY id", (published["id"],)).fetchall()
        self.assertEqual([row[0] for row in decisions], ["approve", "restrict"])

    def test_review_cannot_release_a_draft(self):
        session = main.create_session(main.Session(contributor_id=self.contributor["id"], language="English", consent=True))
        for text in ("Wood grain", "Visible grain", "A darker grain is visible", "None", "Unknown", "Observe", "Take care"):
            main.add_message(session["id"], main.Message(text=text), session["token"])
        with main.db() as connection:
            draft_id = connection.execute("SELECT id FROM knowledge WHERE session_id=? AND status='draft'", (session["id"],)).fetchone()[0]
        with self.assertRaises(ValueError):
            review.decide(draft_id, "approve", "Reviewer", "Reviewed")
        self.assertEqual(main.list_knowledge(q="grain")["items"], [])

    def test_session_token_is_required_and_stored_as_hash(self):
        session = main.create_session(main.Session(contributor_id=self.contributor["id"], language="English", consent=True))
        for token in (None, "wrong"):
            with self.assertRaises(HTTPException) as error:
                main.add_message(session["id"], main.Message(text="private"), token)
            self.assertEqual(error.exception.status_code, 403)
        with main.db() as connection:
            stored = connection.execute("SELECT token_hash FROM sessions WHERE id=?", (session["id"],)).fetchone()[0]
            self.assertNotEqual(stored, session["token"])
            self.assertEqual(connection.execute("SELECT count(*) FROM messages WHERE session_id=?", (session["id"],)).fetchone()[0], 0)
        main.add_message(session["id"], main.Message(text="private"), session["token"])

    def test_provider_receives_only_visible_sources_and_explicit_consent(self):
        response = {"answer": None, "status": "keyless", "reason": None}
        with patch("backend.provider.enhance_answer", return_value=response) as provider:
            main.learner_query(main.LearnerQuery(question="sample"))
            self.assertFalse(provider.call_args.args[2])
            self.assertEqual(provider.call_args.args[1][0]["title"], "Sample observation")

    def test_expert_followup_requires_separate_consent_and_uses_same_field(self):
        session = main.create_session(main.Session(contributor_id=self.contributor["id"], language="English", consent=True))
        with patch("backend.provider.select_follow_up", return_value="What else did you observe?") as provider:
            main.add_message(session["id"], main.Message(text="Problem"), session["token"])
            provider.assert_not_called()
            result = main.add_message(session["id"], main.Message(text="Vibration", external_ai_consent=True), session["token"])
            self.assertIn("What else did you observe?", provider.call_args.args[1])
            self.assertEqual(result["reply"], "What else did you observe?")
            self.assertEqual(result["mode"], "enhanced")

    def test_enhanced_retrieval_can_select_approved_record_without_keyword_match(self):
        with patch("backend.provider.enabled", return_value=True), patch(
            "backend.provider.enhance_answer",
            return_value={"answer": "Sample observation\nThis is a sample observation.",
                          "status": "enhanced", "reason": None, "indices": [0]},
        ) as provider:
            result = main.learner_query(main.LearnerQuery(question="different wording", external_ai_consent=True))
        self.assertEqual(result["sources"][0]["title"], "Sample observation")
        self.assertTrue(provider.call_args.args[2])

    def test_correction_does_not_leave_stale_structured_metadata(self):
        session = main.create_session(main.Session(contributor_id=self.contributor["id"], language="English", consent=True))
        for text in ("Problem", "Symptoms", "Observation", "Tools", "Cause", "Procedure", "Precaution", "Correction"):
            result = main.add_message(session["id"], main.Message(text=text), session["token"])
        draft = main.Draft(**result["draft"])
        publication = main.Publication(draft=draft, approved=True)
        with self.assertRaises(HTTPException):
            main.publish(session["id"], publication, "wrong")
        published = main.publish(session["id"], publication, session["token"])
        metadata = review.show(published["id"])
        self.assertIn("Correction", metadata["source_transcript"])
        self.assertEqual(metadata["problem"], "")

    def test_direct_correction_withdraws_prior_version_and_requires_reapproval(self):
        session = main.create_session(main.Session(contributor_id=self.contributor["id"], language="English", consent=True))
        for text in ("Wood grain", "Visible grain", "Darker grain", "None", "Unknown", "Observe", "Take care"):
            result = main.add_message(session["id"], main.Message(text=text), session["token"])
        published = main.publish(session["id"], main.Publication(draft=main.Draft(**result["draft"]), approved=True), session["token"])
        review.decide(published["id"], "approve", "Reviewer", "Reviewed")
        with self.assertRaises(HTTPException):
            main.correct_message(session["id"], main.Correction(message_index=1, text="Pale grain"), "wrong")
        result = main.correct_message(session["id"], main.Correction(message_index=1, text="Pale grain"), session["token"])
        self.assertEqual(main.list_knowledge(q="grain")["items"], [])
        with self.assertRaises(HTTPException):
            main.knowledge_detail(published["id"])
        with self.assertRaises(ValueError):
            review.decide(published["id"], "approve", "Reviewer", "Old version")
        with self.assertRaises(HTTPException):
            main.correction_history(session["id"], "wrong")
        history = main.correction_history(session["id"], session["token"])["items"]
        self.assertEqual([(item["message_index"], item["previous_text"], item["text"]) for item in history], [(1, "Visible grain", "Pale grain")])
        self.assertIn("Pale grain", result["draft"]["content"])
        with self.assertRaises(HTTPException):
            main.publish(session["id"], main.Publication(draft=main.Draft(**result["draft"]), approved=False), session["token"])
        revised = main.publish(session["id"], main.Publication(draft=main.Draft(**result["draft"]), approved=True), session["token"])
        self.assertEqual(main.list_knowledge(q="grain")["items"], [])
        review.decide(revised["id"], "approve", "Reviewer", "Reviewed correction")
        self.assertEqual(main.list_knowledge(q="grain")["items"][0]["content"], result["draft"]["content"])
        with main.db() as connection:
            self.assertEqual(connection.execute("SELECT count(*) FROM safety_reviews WHERE knowledge_id=?", (published["id"],)).fetchone()[0], 1)
            old = connection.execute("SELECT content, status FROM knowledge WHERE id=?", (published["id"],)).fetchone()
            self.assertIn("Visible grain", old["content"])
            self.assertEqual(old["status"], "superseded")

    def test_metadata_and_category_only_visible_after_review(self):
        session = main.create_session(main.Session(contributor_id=self.contributor["id"], language="English", consent=True))
        for text in ("Wood grain", "Visible grain", "Darker grain", "None", "Unknown", "Observe", "Take care"):
            result = main.add_message(session["id"], main.Message(text=text), session["token"])
        draft = main.Draft(**result["draft"])
        draft.category = "Wood grain"
        published = main.publish(session["id"], main.Publication(draft=draft, approved=True), session["token"])
        self.assertEqual(main.list_knowledge(category="wood grain")["items"], [])
        review.decide(published["id"], "approve", "Reviewer", "Reviewed")
        items = main.list_knowledge(category="wood grain")["items"]
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["source_transcript"], draft.content)
        self.assertEqual(items[0]["symptoms"], "Visible grain")
        self.assertTrue(items[0]["published_at"])
        self.assertEqual(main.knowledge_detail(published["id"]), items[0])
        self.assertEqual(main.list_knowledge(category="other")["items"], [])
        review.decide(published["id"], "restrict", "Reviewer", "Recheck")
        self.assertEqual(main.list_knowledge(category="wood grain")["items"], [])
        with self.assertRaises(HTTPException):
            main.knowledge_detail(published["id"])


if __name__ == "__main__":
    unittest.main()
