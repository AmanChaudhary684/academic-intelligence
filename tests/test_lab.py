"""The Ohm's law lab, and the rules that stop mastery being inflated."""
import unittest

from tests.support import ApiCase

# Correct answers to the five diagnostic questions on voltage and resistance.
ELE02_CORRECT = {"Q2": {"value": 2, "unit": "V"}, "Q4": {"option": "A"},
                 "Q5": {"option": "B"}, "Q7": {"option": "B"}, "Q8": {"option": "A"}}
VOLTAGES = (1, 2, 3, 4, 5)


class Lab(ApiCase):
    def new_learner(self):
        learner_id, email = self.make_learner()
        return learner_id, self.client_for(email)

    def start(self, client, query=""):
        return client.post(f"/api/v1/lab/sessions{query}").json()

    def read(self, client, session_id, voltage):
        return client.post(f"/api/v1/lab/sessions/{session_id}/readings",
                           json={"voltage": voltage})

    def answer(self, client, session_id, resistance):
        return client.post(f"/api/v1/lab/sessions/{session_id}/submit",
                           json={"resistance": resistance})

    def do_lab(self, client, right=True):
        """Work out R from the readings, as a learner would."""
        session_id = self.start(client)["session_id"]
        rows = [self.read(client, session_id, v).json() for v in VOLTAGES]
        fitted = (sum(r["voltage"] * r["current"] for r in rows)
                  / sum(r["current"] ** 2 for r in rows))
        return self.answer(client, session_id, fitted if right else fitted * 3).json()

    def diagnostic(self, client):
        attempt = client.post("/api/v1/attempts").json()["attempt_id"]
        for item, answer in ELE02_CORRECT.items():
            client.put(f"/api/v1/attempts/{attempt}/responses/{item}",
                       json={"answer": answer, "time_spent_s": 30})
        return client.post(f"/api/v1/attempts/{attempt}/submit").json()

    def ohms_law(self, client, learner_id):
        data = client.get(f"/api/v1/learners/{learner_id}/mastery").json()
        return next(c for c in data["competencies"] if c["competency"] == "ELE-02")

    def test_resistance_is_not_sent_before_submitting(self):
        _, client = self.new_learner()
        session = self.start(client)
        reading = self.read(client, session["session_id"], 3).json()
        self.assertNotIn("resistance", str(session) + str(reading))

    def test_session_resumes_until_a_new_one_is_asked_for(self):
        _, client = self.new_learner()
        first = self.start(client)["session_id"]
        self.read(client, first, 2)
        resumed = self.start(client)
        self.assertEqual((resumed["session_id"], len(resumed["readings"])), (first, 1))
        self.assertNotEqual(self.start(client, "?new=true")["session_id"], first)

    def test_limits_on_readings_and_submitting(self):
        _, client = self.new_learner()
        session_id = self.start(client)["session_id"]
        outside = self.read(client, session_id, 9)
        self.assertEqual(outside.json()["error"]["code"], "OUT_OF_RANGE")
        self.read(client, session_id, 2)
        early = self.answer(client, session_id, 10)
        self.assertEqual(early.json()["error"]["code"], "TOO_FEW_READINGS")
        for _ in range(19):
            self.read(client, session_id, 2)
        self.assertEqual(self.read(client, session_id, 2).json()["error"]["code"],
                         "TOO_MANY_READINGS")

    def test_only_the_owner_can_use_a_session(self):
        _, owner = self.new_learner()
        _, other = self.new_learner()
        session_id = self.start(owner)["session_id"]
        self.assertEqual(self.read(other, session_id, 2).status_code, 404)
        self.assertEqual(self.answer(other, session_id, 10).status_code, 404)
        teacher = self.client_for("kavya@svn.example")
        self.assertEqual(teacher.post("/api/v1/lab/sessions").status_code, 403)

    def test_mastery_needs_a_passed_lab_not_just_an_attempted_one(self):
        learner_id, client = self.new_learner()
        self.diagnostic(client)
        self.assertEqual(self.ohms_law(client, learner_id)["status"], "nearly_there")
        self.assertFalse(self.do_lab(client, right=False)["correct"])
        self.assertEqual(self.ohms_law(client, learner_id)["status"], "nearly_there")
        self.assertTrue(self.do_lab(client)["correct"])
        self.assertEqual(self.ohms_law(client, learner_id)["status"], "mastered")

    def test_repeating_does_not_add_evidence(self):
        learner_id, client = self.new_learner()
        self.diagnostic(client)
        self.do_lab(client)
        before = self.ohms_law(client, learner_id)
        self.do_lab(client)
        self.assertEqual(self.diagnostic(client)["score"], 5)
        self.assertEqual(self.ohms_law(client, learner_id), before)
        self.assertEqual(before["evidence_count"], 6)

    def test_submitted_session_is_closed(self):
        _, client = self.new_learner()
        session_id = self.start(client)["session_id"]
        for voltage in VOLTAGES:
            self.read(client, session_id, voltage)
        self.assertEqual(self.answer(client, session_id, 1).status_code, 200)
        self.assertEqual(self.answer(client, session_id, 1).status_code, 409)
        self.assertEqual(self.read(client, session_id, 2).status_code, 409)

    def test_teacher_sees_who_passed_the_lab(self):
        learner_id, email = self.make_learner("10-B")
        self.do_lab(self.client_for(email))
        teacher = self.client_for("kavya@svn.example")
        rows = teacher.get("/api/v1/classes/10-B/learners").json()["learners"]
        self.assertEqual(next(r for r in rows if r["id"] == learner_id)["lab"], "passed")


if __name__ == "__main__":
    unittest.main()
