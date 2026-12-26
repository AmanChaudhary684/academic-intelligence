"""Demo data: the 8 questions and the 38 learners of class 10-B in the PRD's case study.

    python -m app.seed           load into an empty database
    python -m app.seed --reset   wipe everything and load again
"""
import sys
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import service
from app.content import ITEMS
from app.db import Attempt, Base, Item, ItemOption, Learner, Response, engine

# (number of learners, the questions they get wrong and what they answer)
GROUPS = [
    (9, {"Q1": "B", "Q2": 8, "Q3": "B", "Q6": "C"}),   # current is used up
    (7, {"Q1": "B", "Q2": 8, "Q7": "A", "Q8": "B"}),   # cannot rearrange
    (6, {"Q4": "B", "Q5": "A"}),                       # voltage changes resistance
    (8, {}),
    (8, {"Q1": "C"}),
]
NAMES = {0: "Aarav", 9: "Diya", 22: "Imran"}  # learner number to name


def answer_for(item, wrong):
    if item["kind"] == "numeric":
        return {"value": wrong.get(item["id"], item["numeric_key"]), "unit": item["unit"]}
    correct = next(o["label"] for o in item["options"] if o["is_correct"])
    return {"option": wrong.get(item["id"], correct)}


def seed(reset=False):
    """Returns the id of Aarav, for trying the API."""
    if reset:
        Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        if db.scalar(select(Learner.id).limit(1)):
            sys.exit("Data already exists. Use --reset to wipe and load again.")
        for item in ITEMS:
            db.add(Item(**{k: v for k, v in item.items() if k != "options"}))
            db.flush()  # the question must exist before its options
            db.add_all(ItemOption(item_id=item["id"], **o) for o in item["options"])

        number, ids = 0, []
        for size, wrong in GROUPS:
            for _ in range(size):
                learner = Learner(id=str(uuid.uuid4()), class_id="10-B",
                                  name=NAMES.get(number, f"Learner {number + 1:02d}"))
                db.add(learner)
                db.flush()
                attempt = Attempt(id=str(uuid.uuid4()), learner_id=learner.id)
                db.add(attempt)
                db.flush()
                db.add_all(Response(attempt_id=attempt.id, item_id=item["id"],
                                    answer=answer_for(item, wrong), time_spent_s=30,
                                    answered_at=service.now()) for item in ITEMS)
                db.flush()
                service.submit(db, attempt)
                ids.append(learner.id)
                number += 1
    return ids[0]


if __name__ == "__main__":
    aarav = seed(reset="--reset" in sys.argv)
    print(f"Loaded 8 questions and 38 learners. Aarav's learner_id: {aarav}")
