"""The flow from an answer to mastery, feedback and the class view."""
import os
import tempfile
import unittest
import uuid

# Always a throwaway database: seeding wipes it. TEST_DATABASE_URL overrides.
os.environ["DATABASE_URL"] = os.getenv(
    "TEST_DATABASE_URL", "sqlite:///" + os.path.join(tempfile.mkdtemp(), "test.db"))

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.service import mark
from app.db import Competency, Item, Learner, engine
from app.main import app
from app.seed import seed
from core import mastery
from app.content import IDEAS
from app.question_bank import ITEMS


class ApiFlow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        seed(reset=True)
        cls.client = TestClient(app)

    @classmethod
    def tearDownClass(cls):
        engine.dispose()

    def new_attempt(self):
        """A fresh learner outside 10-B, so tests do not affect each other."""
        learner_id = str(uuid.uuid4())
        with Session(engine) as db:
            db.add(Learner(id=learner_id, name="Test", class_id="TEST"))
            db.commit()
        response = self.client.post("/api/v1/attempts", json={"learner_id": learner_id})
        return learner_id, response.json()["attempt_id"]

    def save(self, attempt_id, item_id, seconds=30, **answer):
        return self.client.put(f"/api/v1/attempts/{attempt_id}/responses/{item_id}",
                               json={"answer": answer, "time_spent_s": seconds})

    def submit(self, attempt_id):
        return self.client.post(f"/api/v1/attempts/{attempt_id}/submit")

    def mastery_of(self, learner_id):
        return self.client.get(f"/api/v1/learners/{learner_id}/mastery").json()["competencies"]

    def test_questions_do_not_leak_answers(self):
        text = self.client.get("/api/v1/diagnostic").text
        for secret in ("is_correct", "misconception", "MIS-01", "numeric_key"):
            self.assertNotIn(secret, text)


    def test_question_bank_contains_40_questions(self):
        with Session(engine) as db:
            questions = db.scalars(select(Item.id)).all()

        self.assertEqual(len(questions), 40)
        self.assertEqual(len(set(questions)), 40)

    def test_question_bank_misconception_tags_are_valid(self):
        tagged_wrong_options = 0

        for item in ITEMS:
            if item["id"] in {f"Q{i}" for i in range(1, 9)}:
                continue

            for option in item["options"]:
                tag = option.get("misconception")

                if option["is_correct"]:
                    self.assertIsNone(
                        tag,
                        f"{item['id']} correct option has a misconception tag"
                    )
                else:
                    self.assertIsNotNone(
                        tag,
                        f"{item['id']} wrong option is missing a misconception tag"
                    )
                    self.assertIn(
                        tag,
                        IDEAS,
                        f"{item['id']} uses undefined tag {tag}"
                    )
                    tagged_wrong_options += 1

        self.assertGreater(tagged_wrong_options, 0)

    def test_exact_unit_questions_reject_converted_units(self):
        with Session(engine) as db:
            q32 = db.get(Item, "Q32")
            q33 = db.get(Item, "Q33")
            q2 = db.get(Item, "Q2")

            # Q32 requires V, not mV.
            self.assertTrue(mark(db, q32, {"value": 2.5, "unit": "V"}))
            self.assertFalse(mark(db, q32, {"value": 2500, "unit": "mV"}))

            # Q33 requires A, not mA.
            self.assertTrue(mark(db, q33, {"value": 0.75, "unit": "A"}))
            self.assertFalse(mark(db, q33, {"value": 750, "unit": "mA"}))

            # Other numeric questions must still support unit conversion.
            self.assertTrue(mark(db, q2, {"value": 2000, "unit": "mV"}))

    def test_six_competencies_are_seeded(self):
        with Session(engine) as db:
            competencies = db.scalars(select(Competency.id)).all()

        self.assertEqual(len(competencies), 6)

    def test_diagnostic_contains_only_eight_questions(self):
        response = self.client.get("/api/v1/diagnostic")

        self.assertEqual(response.status_code, 200)

        items = response.json()["items"]
        self.assertEqual(len(items), 8)
        self.assertEqual(
            [item["id"] for item in items],
            [f"Q{i}" for i in range(1, 9)],
        )

    def test_question_outside_diagnostic_is_rejected(self):
        _, attempt_id = self.new_attempt()

        response = self.save(attempt_id, "Q9", option="A")

        self.assertEqual(response.status_code, 422)
        self.assertEqual(
            response.json()["error"]["code"],
            "ITEM_NOT_IN_ASSESSMENT",
        )


    def test_class_view_matches_case_study(self):
        view = self.client.get("/api/v1/classes/10-B/ideas").json()
        self.assertEqual(view["learners"], 38)
        self.assertEqual({i["code"]: i["suspected"] for i in view["ideas"]},
                         {"MIS-01": 9, "GAP-04": 7, "MIS-02": 6})

    def test_answers_to_feedback_and_mastery(self):
        learner_id, attempt_id = self.new_attempt()
        self.save(attempt_id, "Q3", option="B")
        self.save(attempt_id, "Q6", option="C")
        result = self.submit(attempt_id).json()
        self.assertEqual((result["score"], result["max"]), (0, 8))
        self.assertEqual(result["suspected"], [{"code": "MIS-01", "shown": 2, "chances": 2}])
        self.assertEqual(result["feedback"], ["Let's look at current again."])
        expected = mastery.update(mastery.update(mastery.PRIOR, False), False)
        self.assertEqual(self.mastery_of(learner_id)[0]["p_known"], round(expected, 3))

    def test_second_submit_changes_nothing(self):
        learner_id, attempt_id = self.new_attempt()
        self.save(attempt_id, "Q2", value=2000, unit="mV")
        self.assertEqual(self.submit(attempt_id).json()["score"], 1)
        again = self.submit(attempt_id)
        self.assertEqual(again.status_code, 409)
        self.assertEqual(again.json()["result"]["score"], 1)
        self.assertEqual(
            sum(c["evidence_count"] for c in self.mastery_of(learner_id)), 1
        )
        self.assertEqual(self.save(attempt_id, "Q1", option="A").status_code, 403)

    def test_very_fast_answer_is_not_evidence(self):
        learner_id, attempt_id = self.new_attempt()
        self.save(attempt_id, "Q3", seconds=2, option="B")
        self.submit(attempt_id)
        competencies = self.mastery_of(learner_id)
        self.assertEqual(len(competencies), 6)
        self.assertTrue(all(c["status"] == "not_started" for c in competencies))
        self.assertTrue(all(c["evidence_count"] == 0 for c in competencies))

    def test_new_learner_has_six_not_started_competencies(self):
        learner_id, _ = self.new_attempt()

        competencies = self.mastery_of(learner_id)

        self.assertEqual(len(competencies), 6)
        self.assertEqual(
            {c["status"] for c in competencies},
            {"not_started"},
        )
        self.assertTrue(
            all(c["evidence_count"] == 0 for c in competencies)
        )
        self.assertTrue(
            all(c["p_known"] == mastery.PRIOR for c in competencies)
        )

    def test_bad_answers_are_refused(self):
        _, attempt_id = self.new_attempt()
        self.assertEqual(self.save(attempt_id, "Q1", option="Z").status_code, 422)
        self.assertEqual(self.save(attempt_id, "Q2", value=2, unit="kg").status_code, 422)
        self.assertEqual(self.save(attempt_id, "Q1", seconds=-1, option="A").status_code, 400)
        self.assertEqual(self.save(attempt_id, "Q99", option="A").status_code, 404)


if __name__ == "__main__":
    unittest.main()
