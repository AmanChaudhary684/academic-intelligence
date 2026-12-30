"""The web screens are served, and the two reads they rely on respect ownership."""
import unittest

from tests.support import ApiCase


class Web(ApiCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.teacher = cls.client_for("kavya@svn.example")

    def test_pages_are_served(self):
        client = self.client_for()
        page = client.get("/")
        self.assertEqual(page.status_code, 200)
        self.assertIn("text/html", page.headers["content-type"])
        self.assertIn("default-src 'self'", page.headers["content-security-policy"])
        for name in ("app.js", "styles.css"):
            self.assertEqual(client.get(f"/static/{name}").status_code, 200, name)

    def test_learner_sees_own_suspected_ideas(self):
        client = self.client_for("aarav@svn.example")
        learner_id = client.get("/api/v1/me").json()["learner_id"]
        data = client.get(f"/api/v1/learners/{learner_id}/mastery").json()
        self.assertEqual([s["code"] for s in data["suspected"]], ["MIS-01"])
        self.assertEqual(data["suspected"][0]["learner_message"],
                         "Let's look at current again.")

    def test_roster_agrees_with_class_view(self):
        roster = self.teacher.get("/api/v1/classes/10-B/learners").json()["learners"]
        self.assertEqual(len(roster), 38)
        self.assertEqual([r["roll_number"] for r in roster], list(range(1, 39)))
        ideas = self.teacher.get("/api/v1/classes/10-B/ideas").json()["ideas"]
        for idea in ideas:
            flagged = sum(idea["code"] in r["suspected"] for r in roster)
            self.assertEqual(flagged, idea["suspected"], idea["code"])

    def test_roster_is_only_for_the_class_teacher(self):
        path = "/api/v1/classes/10-B/learners"
        self.assertEqual(self.client_for().get(path).status_code, 401)
        self.assertEqual(self.client_for("aarav@svn.example").get(path).status_code, 403)
        self.assertEqual(self.client_for("meera@svn.example").get(path).status_code, 404)
        self.assertEqual(self.client_for("admin@svn.example").get(path).status_code, 403)


if __name__ == "__main__":
    unittest.main()
