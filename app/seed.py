
"""Demo data: 40 questions, an 8-question diagnostic and 38 learners.

    python -m app.seed           load into an empty database
    python -m app.seed --reset   wipe everything and load again
"""

import sys
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import service
from app.competencies import COMPETENCIES
from app.question_bank import ITEMS, DIAGNOSTIC_ITEMS
from app.db import (
    Assessment,
    AssessmentItem,
    Attempt,
    Base,
    Competency,
    Item,
    ItemOption,
    Learner,
    Response,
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


def seed(reset=False):
    """Create demo data and return Aarav's learner ID."""

    if reset:
        Base.metadata.drop_all(engine)

    Base.metadata.create_all(engine)

    with Session(engine) as db:

        if db.scalar(select(Learner.id).limit(1)):
            sys.exit(
                "Data already exists. Use --reset to wipe and load again."
            )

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

                learner = Learner(
                    id=str(uuid.uuid4()),
                    class_id="10-B",
                    name=NAMES.get(
                        number,
                        f"Learner {number + 1:02d}",
                    ),
                )

                db.add(learner)
                db.flush()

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


if __name__ == "__main__":
    aarav = seed(reset="--reset" in sys.argv)

    print("Loaded 40 questions across 6 competencies.")
    print("Created DIAG-01 with 8 questions.")
    print("Created 38 learners in class 10-B.")
    print(f"Aarav's learner_id: {aarav}")
