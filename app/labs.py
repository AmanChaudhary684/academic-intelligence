"""Virtual Ohm's law lab: applies the rules in core/lab.py to stored sessions.

The resistance stays on the server until the learner has submitted an answer."""
import secrets
import uuid

from sqlalchemy import select, update

from app import service
from app.db import LabReading, LabSession
from app.errors import ApiError
from core import lab

RESISTORS = (5, 8, 10, 12, 15, 20)  # ohms
MAX_READINGS = 20
TOLERANCE = 0.05                    # share of the value the learner's readings give
COMPETENCY = "ELE-02"


def readings_of(db, session_id):
    rows = db.scalars(select(LabReading).where(LabReading.session_id == session_id)
                      .order_by(LabReading.reading_no))
    return [{"reading_no": r.reading_no, "voltage": r.voltage, "current": r.current}
            for r in rows]


def describe(db, session):
    return {"session_id": session.id, "v_min": lab.V_MIN, "v_max": lab.V_MAX,
            "max_readings": MAX_READINGS, "readings": readings_of(db, session.id)}


def open_session(db, learner_id, new=False):
    """Resume the latest unfinished session, or start one with a new resistor."""
    if not new:
        session = db.scalar(select(LabSession)
                            .where(LabSession.learner_id == learner_id,
                                   LabSession.submitted_at.is_(None))
                            .order_by(LabSession.started_at.desc()).limit(1))
        if session:
            return session
    session = LabSession(id=str(uuid.uuid4()), learner_id=learner_id,
                         resistance=secrets.choice(RESISTORS),
                         seed=secrets.randbelow(2**31), started_at=service.now())
    db.add(session)
    db.flush()
    return session


def take_reading(db, session, voltage):
    voltage = round(voltage, 1)
    number = len(readings_of(db, session.id)) + 1
    if number > MAX_READINGS:
        raise ApiError(422, "TOO_MANY_READINGS",
                       "The table is full. Submit your answer or start again.")
    current = lab.read_current(voltage, session.resistance, session.seed, number)
    db.add(LabReading(session_id=session.id, reading_no=number,
                      voltage=voltage, current=current))
    return {"reading_no": number, "voltage": voltage, "current": current}


def submit(db, session, estimate):
    pairs = [(r["voltage"], r["current"]) for r in readings_of(db, session.id)]
    lab.check_submittable(pairs)
    measured = lab.fit_resistance(pairs)
    claimed = db.execute(update(LabSession)
                         .where(LabSession.id == session.id, LabSession.submitted_at.is_(None))
                         .values(submitted_at=service.now()))
    if claimed.rowcount != 1:
        raise ApiError(409, "ALREADY_SUBMITTED", "This lab is already submitted.")
    correct = abs(estimate - measured) <= TOLERANCE * measured
    # One "passed" and one "missed" per learner at most, so repeating cannot inflate mastery.
    kind = "lab" if correct else "lab_missed"
    service.add_evidence(db, session.learner_id, COMPETENCY,
                         f"{kind}:{COMPETENCY}", kind, correct)
    return {"correct": correct, "estimate": estimate,
            "measured_resistance": round(measured, 2)}
