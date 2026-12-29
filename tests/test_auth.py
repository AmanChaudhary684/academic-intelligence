"""Sign-in, roles, ownership, audit log and class import. T-numbers are the PRD's."""
import unittest
import uuid
from datetime import timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.auth import hasher, token_hash
from app.db import (AppUser, Assessment, AuditEvent, AuthSession, Organization,
                    TeacherClass, engine)
from app.main import app
from app.service import now
from tests.support import PASSWORD, ApiCase


def rows(statement):
    with Session(engine) as db:
        return db.scalars(statement).all()


def change(statement):
    with Session(engine) as db:
        db.execute(statement)
        db.commit()


def events(action):
    return rows(select(AuditEvent).where(AuditEvent.action == action))


class SignIn(ApiCase):
    def login(self, email, password=PASSWORD, **headers):
        return self.client_for().post("/api/v1/auth/login", headers=headers,
                                      json={"email": email, "password": password})

    def test_every_route_needs_sign_in(self):
        client, checked = self.client_for(), 0
        for path, methods in app.openapi()["paths"].items():
            if path.startswith("/api/v1") and path != "/api/v1/auth/login":
                for method in methods:
                    url = path.replace("{", "").replace("}", "")
                    self.assertEqual(client.request(method, url).status_code, 401, path)
                    checked += 1
        self.assertGreaterEqual(checked, 9)

    def test_wrong_password_and_unknown_email_look_the_same(self):
        _, email = self.make_learner()
        a, b = self.login(email, "wrong"), self.login("nobody@svn.example", "wrong")
        self.assertEqual((a.status_code, b.status_code), (401, 401))
        self.assertEqual(a.json()["error"]["message"], b.json()["error"]["message"])

    def test_five_failures_lock_the_email_for_15_minutes(self):
        _, email = self.make_learner()
        for _ in range(5):
            self.assertEqual(self.login(email, "wrong").status_code, 401)
        self.assertEqual(self.login(email).status_code, 423)
        change(update(AuditEvent).where(AuditEvent.object_id == email)
               .values(occurred_at=now() - timedelta(minutes=16)))
        self.assertEqual(self.login(email).status_code, 200)

    def test_cookie_is_protected_and_only_its_hash_is_stored(self):
        _, email = self.make_learner()
        response = self.login(email)
        cookie = response.headers["set-cookie"].lower()
        for flag in ("httponly", "secure", "samesite=strict"):
            self.assertIn(flag, cookie)
        token = response.cookies["session"]
        stored = [s.token_hash for s in rows(select(AuthSession))]
        self.assertIn(token_hash(token), stored)
        self.assertNotIn(token, stored)

    def test_logout_expiry_and_disabled_account_end_access(self):
        _, email = self.make_learner()
        client = self.client_for(email)
        token = client.cookies["session"]
        self.assertEqual(client.post("/api/v1/auth/logout").status_code, 200)
        client.cookies.set("session", token)
        self.assertEqual(client.get("/api/v1/me").status_code, 401)

        client = self.client_for(email)
        change(update(AuthSession).values(expires_at=now() - timedelta(seconds=1))
               .where(AuthSession.token_hash == token_hash(client.cookies["session"])))
        self.assertEqual(client.get("/api/v1/me").status_code, 401)

        client = self.client_for(email)
        change(update(AppUser).where(AppUser.email == email).values(status="disabled"))
        self.assertEqual(client.get("/api/v1/me").status_code, 401)

    def test_write_from_another_site_is_refused(self):
        _, email = self.make_learner()
        self.assertEqual(self.login(email, origin="https://evil.example").status_code, 403)
        self.assertEqual(self.login(email, origin="https://testserver").status_code, 200)


class Access(ApiCase):
    def test_T12_learner_cannot_open_another_learners_work(self):
        owner_id, owner = self.make_learner()
        _, other = self.make_learner()
        attempt = self.client_for(owner).post("/api/v1/attempts").json()["attempt_id"]
        intruder = self.client_for(other)
        answer = {"answer": {"option": "A"}, "time_spent_s": 9}
        for response in (
                intruder.put(f"/api/v1/attempts/{attempt}/responses/Q1", json=answer),
                intruder.post(f"/api/v1/attempts/{attempt}/submit"),
                intruder.get(f"/api/v1/learners/{owner_id}/mastery")):
            self.assertEqual(response.status_code, 404)
        self.assertIn(attempt, [e.object_id for e in events("access.denied")])

    def test_T13_teacher_cannot_open_an_unassigned_class(self):
        kavya = self.client_for("kavya@svn.example")
        meera = self.client_for("meera@svn.example")
        self.assertEqual(kavya.get("/api/v1/classes/9-A/ideas").status_code, 404)
        self.assertEqual(meera.get("/api/v1/classes/10-B/ideas").status_code, 404)
        self.assertEqual(meera.get("/api/v1/classes/9-A/ideas").json()["learners"], 3)
        mine = kavya.get("/api/v1/me").json()
        self.assertEqual(mine["classes"], ["10-B"])
        aarav = self.client_for("aarav@svn.example").get("/api/v1/me").json()["learner_id"]
        self.assertEqual(kavya.get(f"/api/v1/learners/{aarav}/mastery").status_code, 200)
        self.assertEqual(meera.get(f"/api/v1/learners/{aarav}/mastery").status_code, 404)
        self.assertIn("9-A", [e.object_id for e in events("access.denied")])

    def test_wrong_role_is_403(self):
        _, email = self.make_learner()
        learner = self.client_for(email)
        teacher = self.client_for("kavya@svn.example")
        admin = self.client_for("admin@svn.example")
        self.assertEqual(learner.get("/api/v1/classes/10-B/ideas").status_code, 403)
        self.assertEqual(teacher.post("/api/v1/attempts").status_code, 403)
        self.assertEqual(admin.get("/api/v1/diagnostic").status_code, 403)
        upload = {"file": ("x.csv", b"", "text/csv")}
        self.assertEqual(
            teacher.post("/api/v1/admin/class-imports", files=upload).status_code, 403)

    def test_T14_paper_is_hidden_before_opening_time(self):
        _, email = self.make_learner()
        learner = self.client_for(email)
        change(update(Assessment).values(opens_at=now() + timedelta(hours=1)))
        try:
            response = learner.get("/api/v1/diagnostic")
            self.assertEqual(response.status_code, 403)
            self.assertEqual(response.json()["error"]["code"], "NOT_OPEN_YET")
            self.assertNotIn("stem", response.text)
            self.assertEqual(learner.post("/api/v1/attempts").status_code, 403)
        finally:
            change(update(Assessment).values(opens_at=None))

    def test_another_organisation_sees_nothing(self):
        with Session(engine) as db:
            db.add(Organization(id="org-other", name="Other School"))
            db.flush()
            db.add(AppUser(id="t-other", organization_id="org-other",
                           email="t@other.example", full_name="Other",
                           password_hash=hasher.hash(PASSWORD), roles=["teacher"]))
            db.flush()
            db.add(TeacherClass(teacher_id="t-other", class_id="10-B"))
            db.commit()
        other = self.client_for("t@other.example")
        self.assertEqual(other.get("/api/v1/classes/10-B/ideas").json()["learners"], 0)
        aarav = self.client_for("aarav@svn.example").get("/api/v1/me").json()["learner_id"]
        self.assertEqual(other.get(f"/api/v1/learners/{aarav}/mastery").status_code, 404)

    def test_submit_is_audited(self):
        _, email = self.make_learner()
        learner = self.client_for(email)
        attempt = learner.post("/api/v1/attempts").json()["attempt_id"]
        learner.post(f"/api/v1/attempts/{attempt}/submit")
        self.assertIn(attempt, [e.object_id for e in events("attempt.submitted")])


class ClassImport(ApiCase):
    def upload(self, text, confirm=False):
        admin = self.client_for("admin@svn.example")
        return admin.post("/api/v1/admin/class-imports", params={"confirm": confirm},
                          files={"file": ("class.csv", text.encode(), "text/csv")})

    def test_preview_then_import(self):
        new = f"{uuid.uuid4().hex[:8]}@svn.example"
        text = ("roll_number,name,class_id,email\n"
                f"4,New Learner,9-A,{new}\n"
                "1,Same Roll,9-A,same@svn.example\n"
                "5,Bad Email,9-A,nothing\n"
                "6,Used Email,9-A,aarav@svn.example\n")
        preview = self.upload(text).json()
        self.assertEqual((preview["ready"], preview["imported"]), (1, 0))
        self.assertEqual([p["row"] for p in preview["problems"]], [3, 4, 5])
        self.assertEqual(rows(select(AppUser).where(AppUser.email == new)), [])

        done = self.upload(text, confirm=True).json()
        self.assertEqual(done["imported"], 1)
        self.client_for(new, done["accounts"][0]["temporary_password"])
        self.assertTrue(events("class.imported"))

    def test_wrong_columns_are_refused(self):
        self.assertEqual(self.upload("name,class\nA,9-A\n").status_code, 422)


if __name__ == "__main__":
    unittest.main()
