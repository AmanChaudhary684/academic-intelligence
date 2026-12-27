"""Web API: routes and input checks. The logic is in app/service.py.

No sign-in yet, so use demo data only.
"""
import uuid
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import service
from app.db import (
    Assessment,
    AssessmentItem,
    Attempt,
    Base,
    Item,
    ItemOption,
    Learner,
    Response,
    engine,
)
from core import marking


@asynccontextmanager
async def lifespan(_app):
    Base.metadata.create_all(engine)
    yield


app = FastAPI(title="Academic Intelligence", lifespan=lifespan)


def get_db():
    with Session(engine) as db:
        yield db


Db = Annotated[Session, Depends(get_db)]


def error_body(code, message, fields=()):
    return {"error": {"code": code, "message": message, "fields": list(fields),
                      "request_id": f"req_{uuid.uuid4().hex[:8]}"}}


class ApiError(Exception):
    def __init__(self, status, code, message, **extra):
        self.status, self.body = status, {**error_body(code, message), **extra}


@app.exception_handler(ApiError)
def api_error(_request, exc):
    return JSONResponse(exc.body, exc.status)


@app.exception_handler(RequestValidationError)
def bad_request(_request, exc):
    fields = [{"name": ".".join(map(str, e["loc"][1:])), "problem": e["msg"]}
              for e in exc.errors()]
    return JSONResponse(error_body("BAD_REQUEST", "The request is not valid.", fields), 400)


def find(db, model, key):
    row = db.get(model, key)
    if row is None:
        raise ApiError(404, "NOT_FOUND", f"{model.__name__} not found.")
    return row


class AttemptIn(BaseModel):
    learner_id: str


class Answer(BaseModel):
    option: str | None = None
    value: float | None = Field(None, allow_inf_nan=False)
    unit: str | None = None


class ResponseIn(BaseModel):
    answer: Answer
    time_spent_s: float = Field(ge=0, le=3600)


@app.get("/")
def root():
    return {"message": "Welcome to Academic Intelligence"}


@app.get("/health")
def health():
    return {"status": "ok"}



@app.get("/api/v1/diagnostic")
def diagnostic(db: Db):
    """Return only questions assigned to the active diagnostic."""

    assessment = find(db, Assessment, "DIAG-01")

    if not assessment.is_active:
        raise ApiError(404, "NOT_FOUND", "Diagnostic is not available.")

    assigned_items = db.scalars(
        select(Item)
        .join(AssessmentItem, AssessmentItem.item_id == Item.id)
        .where(AssessmentItem.assessment_id == assessment.id)
        .order_by(AssessmentItem.position)
    ).all()

    options = db.scalars(
        select(ItemOption).order_by(ItemOption.label)
    ).all()

    return {
        "items": [
            {
                "id": item.id,
                "kind": item.kind,
                "stem": item.stem,
                "options": [
                    {"label": option.label, "text": option.body}
                    for option in options
                    if option.item_id == item.id
                ],
            }
            for item in assigned_items
        ]
    }




@app.post("/api/v1/attempts", status_code=201)
def start_attempt(body: AttemptIn, db: Db):
    find(db, Learner, body.learner_id)

    assessment = find(db, Assessment, "DIAG-01")

    if not assessment.is_active:
        raise ApiError(404, "NOT_FOUND", "Diagnostic is not available.")

    attempt = Attempt(
        id=str(uuid.uuid4()),
        learner_id=body.learner_id,
        assessment_id=assessment.id,
    )

    db.add(attempt)
    db.commit()

    return {"attempt_id": attempt.id}



@app.put("/api/v1/attempts/{attempt_id}/responses/{item_id}")
def save_response(attempt_id: str, item_id: str, body: ResponseIn, db: Db):
    attempt = find(db, Attempt, attempt_id)
    if attempt.submitted_at:
        raise ApiError(403, "ATTEMPT_CLOSED", "This attempt is already submitted.")
    item = find(db, Item, item_id)

    if db.get(AssessmentItem, (attempt.assessment_id, item_id)) is None:
        raise ApiError(
            422,
            "ITEM_NOT_IN_ASSESSMENT",
            "This question is not assigned to the current assessment.",
        )

    answer = body.answer
    if item.kind == "numeric":
        if answer.value is None or answer.unit not in marking.UNITS:
            raise ApiError(422, "INVALID_ANSWER", "Give a number and a known unit.")
    elif db.get(ItemOption, (item_id, answer.option or "")) is None:
        raise ApiError(422, "INVALID_ANSWER", "Choose one of the options.")
    db.merge(Response(attempt_id=attempt_id, item_id=item_id,
                      answer=answer.model_dump(exclude_none=True),
                      time_spent_s=body.time_spent_s, answered_at=service.now()))
    db.commit()
    return {"saved": True}


@app.post("/api/v1/attempts/{attempt_id}/submit")
def submit_attempt(attempt_id: str, db: Db):
    attempt = find(db, Attempt, attempt_id)
    if not service.submit(db, attempt):
        raise ApiError(409, "ALREADY_SUBMITTED", "This attempt is already submitted.",
                       result=service.result(db, attempt))
    return service.result(db, attempt)


@app.get("/api/v1/learners/{learner_id}/mastery")
def learner_mastery(learner_id: str, db: Db):
    find(db, Learner, learner_id)
    return {"learner_id": learner_id, "competencies": service.mastery_for(db, learner_id)}


@app.get("/api/v1/classes/{class_id}/ideas")
def ideas(class_id: str, db: Db):
    view = service.class_ideas(db, class_id)
    if not view["learners"]:
        raise ApiError(404, "NOT_FOUND", "Class not found.")
    return view
