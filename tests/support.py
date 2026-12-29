"""Shared setup for API tests."""
import itertools
import os
import unittest
import uuid

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.db import engine
from app.main import app
from app.seed import add_learner, seed

PASSWORD = os.environ["SEED_PASSWORD"]
rolls = itertools.count(1000)


class ApiCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        seed(reset=True)

    @classmethod
    def tearDownClass(cls):
        engine.dispose()

    @staticmethod
    def client_for(email=None, password=PASSWORD):
        # https, so the client sends the Secure cookie back.
        client = TestClient(app, base_url="https://testserver")
        if email:
            response = client.post("/api/v1/auth/login",
                                   json={"email": email, "password": password})
            assert response.status_code == 200, response.text
        return client

    @staticmethod
    def make_learner(class_id="TEST"):
        email = f"{uuid.uuid4().hex[:10]}@svn.example"
        with Session(engine) as db:
            learner = add_learner(db, email, "Test", class_id, next(rolls), PASSWORD)
            learner_id = learner.id
            db.commit()
        return learner_id, email
