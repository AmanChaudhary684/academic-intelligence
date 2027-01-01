
"""Demo data: 40 questions, an 8-question diagnostic and 38 learners.

    python -m app.seed           load into an empty database
    python -m app.seed --reset   wipe everything and load again
    python -m app.seed --if-empty   load only if there is no data (used on each deploy start)
"""

import os
import secrets
import sys
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import service
from app.auth import hasher
from app.competencies import COMPETENCIES
from app.question_bank import ITEMS, DIAGNOSTIC_ITEMS
from app.db import (
    AppUser,
    Assessment,
    AssessmentItem,
    Attempt,
    Base,
    Competency,
    Item,
    ItemOption,
    Learner,
    Organization,
    Response,
    TeacherClass,
    engine,
)


# Number of learners and their deliberately incorrect answers.
GROUPS = [
    (9, {"Q1": "B", "Q2": 8, "Q3": "B", "Q6": "C"}),
    (7, {"Q1": "B", "Q2": 8, "Q7": "A", "Q8": "B"}),
    (6, {"Q4": "B", "Q5": "A"}),
    (8, {}),
    (8, {"Q1": "C"}),
]

ORG_ID = "org-svn"

NAMES = {
    0: "Aarav",
    9: "Diya",
    22: "Imran",
}


def answer_for(item, wrong):
    """Return a learner's answer for one diagnostic question."""

    if item["kind"] == "numeric":
        return {
            "value": wrong.get(item["id"], item["numeric_key"]),
            "unit": item["unit"],
        }

    correct = next(
        option["label"]
        for option in item["options"]
        if option["is_correct"]
    )

    return {"option": wrong.get(item["id"], correct)}


def add_user(db, email, full_name, role, password):
    user = AppUser(id=str(uuid.uuid4()), organization_id=ORG_ID, email=email,
                   full_name=full_name, password_hash=hasher.hash(password), roles=[role])
    db.add(user)
    db.flush()
    return user


def add_learner(db, email, name, class_id, roll_number, password):
    user = add_user(db, email, name, "learner", password)
    learner = Learner(id=str(uuid.uuid4()), organization_id=ORG_ID, user_id=user.id,
                      name=name, class_id=class_id, roll_number=roll_number)
    db.add(learner)
    db.flush()
    return learner


def seed(reset=False, password=None):
    """Create demo data and return Aarav's learner ID.

    Every demo account gets the same password: the argument, or SEED_PASSWORD."""
    password = password or os.getenv("SEED_PASSWORD")
    if not password:
        sys.exit("Set SEED_PASSWORD to the password for the demo accounts.")

    if reset:
        Base.metadata.drop_all(engine)

    Base.metadata.create_all(engine)

    with Session(engine) as db:

        if db.scalar(select(Learner.id).limit(1)):
            sys.exit(
                "Data already exists. Use --reset to wipe and load again."
            )

        # 0. The school, its administrator and two teachers.
        db.add(Organization(id=ORG_ID, name="Saraswati Vidya Niketan"))
        db.flush()
        add_user(db, "admin@svn.example", "Admin", "administrator", password)
        for email, name, class_id in (("kavya@svn.example", "Kavya Iyer", "10-B"),
                                      ("meera@svn.example", "Meera Rao", "9-A")):
            teacher = add_user(db, email, name, "teacher", password)
            db.add(TeacherClass(teacher_id=teacher.id, class_id=class_id))
        # A second class, so that access between classes can be tested.
        for roll in (1, 2, 3):
            add_learner(db, f"9a{roll}@svn.example", f"Learner 9A-{roll}", "9-A",
                        roll, password)

        # 1. Insert six competencies.
        db.add_all(
            Competency(**competency)
            for competency in COMPETENCIES
        )
        db.flush()

        # 2. Insert all 40 questions and their options.
        for item in ITEMS:
            item_data = {
                key: value
                for key, value in item.items()
                if key != "options"
            }

            db.add(Item(**item_data))
            db.flush()

            db.add_all(
                ItemOption(item_id=item["id"], **option)
                for option in item["options"]
            )

        db.flush()

        # 3. Create the initial 8-question diagnostic.
        assessment = Assessment(
            id="DIAG-01",
            title="Electricity Diagnostic Assessment",
            description=(
                "An 8-question diagnostic covering basic electricity "
                "concepts and Ohm's law."
            ),
            is_active=True,
        )

        db.add(assessment)
        db.flush()

        db.add_all(
            AssessmentItem(
                assessment_id="DIAG-01",
                item_id=item["id"],
                position=position,
                marks=item["marks"],
            )
            for position, item in enumerate(DIAGNOSTIC_ITEMS, start=1)
        )

        db.flush()

        # 4. Create 38 learners and their diagnostic attempts.
        number = 0
        learner_ids = []

        for size, wrong in GROUPS:
            for _ in range(size):

                name = NAMES.get(number, f"Learner {number + 1:02d}")
                login = name.lower() if number in NAMES else f"learner{number + 1:02d}"
                learner = add_learner(db, f"{login}@svn.example", name, "10-B",
                                      number + 1, password)

                attempt = Attempt(
                    id=str(uuid.uuid4()),
                    learner_id=learner.id,
                    assessment_id="DIAG-01",
                )

                db.add(attempt)
                db.flush()

                # Only the eight assigned diagnostic questions
                # are answered by each demo learner.
                db.add_all(
                    Response(
                        attempt_id=attempt.id,
                        item_id=item["id"],
                        answer=answer_for(item, wrong),
                        time_spent_s=30,
                        answered_at=service.now(),
                    )
                    for item in DIAGNOSTIC_ITEMS
                )

                db.flush()
                service.submit(db, attempt)

                learner_ids.append(learner.id)
                number += 1

    return learner_ids[0]


def has_data():
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        return db.scalar(select(Learner.id).limit(1)) is not None


if __name__ == "__main__":
    if "--if-empty" in sys.argv and has_data():
        print("Data is already loaded. Nothing changed.")
        sys.exit(0)
    seed(reset="--reset" in sys.argv)

    print("Loaded 40 questions across 6 competencies.")
    print("Created DIAG-01 with 8 questions.")
    print("Created 38 learners in class 10-B.")
    print("Sign in with SEED_PASSWORD as:")
    print("  teacher  kavya@svn.example (10-B), meera@svn.example (9-A)")
    print("  learner  aarav@svn.example")
    print("  admin    admin@svn.example")
