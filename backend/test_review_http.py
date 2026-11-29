import os
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend import main, review


class ReviewHttpTests(unittest.TestCase):
    def test_reviewer_access_and_visibility(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(main, "DB_PATH", os.path.join(directory, "test.db")):
            main.initialize()
            contributor = main.create_contributor(main.Contributor(name="A", profession="Trade", experience="Years", consent=True))
            session = main.create_session(main.Session(contributor_id=contributor["id"], language="English", consent=True))
            for text in ("Unique subject", "Symptoms", "Observation", "Tools", "Cause", "Procedure", "Precaution"):
                result = main.add_message(session["id"], main.Message(text=text), session["token"])
            published = main.publish(session["id"], main.Publication(draft=main.Draft(**result["draft"]), approved=True), session["token"])
            other = main.create_session(main.Session(contributor_id=contributor["id"], language="English", consent=True))
            for text in ("Draft", "Symptoms", "Observation", "Tools", "Cause", "Procedure", "Precaution"):
                main.add_message(other["id"], main.Message(text=text), other["token"])
            with main.db() as connection:
                draft_id = connection.execute("SELECT id FROM knowledge WHERE session_id=? AND status='draft'", (other["id"],)).fetchone()[0]
            path = f"/api/review/{published['id']}"
            client = TestClient(main.app)
            token = "a" * 32
            headers = {"X-Review-User": "alice", "X-Review-Token": token}
            self.assertEqual(client.get(path, headers=headers).status_code, 403)
            review.create_reviewer("alice", token)
            review.create_reviewer("bob", "b" * 32)
            for invalid in ({}, {"X-Review-User": "bob", "X-Review-Token": token},
                            {"X-Review-User": "alice", "X-Review-Token": "wrong"}):
                response = client.post(path + "/approve", headers=invalid, json={"rationale": "Reviewed"})
                self.assertEqual(response.status_code, 403)
                self.assertEqual(response.headers["cache-control"], "no-store")
            self.assertEqual(main.list_knowledge(q="Unique")["items"], [])
            self.assertEqual(client.get(path, headers=headers).status_code, 200)
            self.assertEqual(client.post(f"/api/review/{draft_id}/approve", headers=headers, json={"rationale": "Reviewed"}).status_code, 404)
            self.assertEqual(client.post(path + "/approve", headers=headers, json={"rationale": "Reviewed"}).status_code, 200)
            self.assertEqual(main.list_knowledge(q="Unique")["items"][0]["id"], published["id"])
            self.assertEqual(client.post(path + "/restrict", headers={"X-Review-User": "bob", "X-Review-Token": "b" * 32}, json={"rationale": "Recheck"}).status_code, 200)
            self.assertEqual(main.list_knowledge(q="Unique")["items"], [])
            with main.db() as connection:
                reviewers = connection.execute("SELECT reviewer FROM safety_reviews WHERE knowledge_id=?", (published["id"],)).fetchall()
                credential = connection.execute("SELECT * FROM reviewers WHERE username='alice'").fetchone()
            self.assertEqual([row[0] for row in reviewers], ["alice", "bob"])
            self.assertNotIn(token, tuple(credential))
            with main.db() as connection:
                connection.execute("UPDATE reviewers SET active=0 WHERE username=?", ("alice",))
            self.assertEqual(client.get(path, headers=headers).status_code, 403)
            with patch.dict(os.environ, {"SKILLVAULT_REVIEW_TOKEN": token, "SKILLVAULT_REVIEWER": "alice"}):
                self.assertEqual(client.get(path, headers={"X-Review-Token": token}).status_code, 403)
            with self.assertRaises(ValueError):
                review.create_reviewer("alice", "c" * 32)
            with self.assertRaises(ValueError):
                review.create_reviewer("new", "short")



if __name__ == "__main__":
    unittest.main()
