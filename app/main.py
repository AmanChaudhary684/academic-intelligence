"""Web API: routes, input checks and who may see what.

Learning logic is in app/service.py; sign-in and roles are in app/auth.py.
"""
import os
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated
from urllib.parse import urlsplit

from fastapi import APIRouter, Cookie, Depends, FastAPI, Request, UploadFile
from fastapi import Response as HttpResponse
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy import select

from app import imports, labs, service
from app.auth import (SESSION_LENGTH, Db, User, allow, audit, current_user, sign_in,
                      token_hash)
from app.db import (
    AppUser,
    Assessment,
    AssessmentItem,
    Attempt,
    AuthSession,
    Base,
    Item,
    ItemOption,
    LabSession,
    Learner,
    Organization,
    Response,
    TeacherClass,
    engine,
)
from app.errors import ApiError, error_body, request_id
from core import lab, marking

# Set COOKIE_SECURE=0 only for a browser that refuses Secure cookies on localhost.
SECURE_COOKIE = os.getenv("COOKIE_SECURE", "1") != "0"
STATIC = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(_app):
    Base.metadata.create_all(engine)
    yield


app = FastAPI(title="Academic Intelligence", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.middleware("http")
async def request_checks(request: Request, call_next):
    request_id.set(f"req_{uuid.uuid4().hex[:8]}")
    origin = request.headers.get("origin")
    # CSRF: a browser names the calling site on writes, and it must be this one.
    if (request.method not in ("GET", "HEAD", "OPTIONS") and origin
            and urlsplit(origin).netloc != request.headers.get("host")):
        return JSONResponse(
            error_body("BAD_ORIGIN", "Requests from another site are refused."), 403)
    return await call_next(request)


@app.exception_handler(ApiError)
def api_error(_request, exc):
    return JSONResponse(exc.body, exc.status)


@app.exception_handler(RequestValidationError)
def bad_request(_request, exc):
    fields = [{"name": ".".join(map(str, e["loc"][1:])), "problem": e["msg"]}
              for e in exc.errors()]
    return JSONResponse(error_body("BAD_REQUEST", "The request is not valid.", fields), 400)


@app.exception_handler(lab.LabError)
def lab_error(_request, exc):
    return JSONResponse(error_body(exc.code, str(exc)), 422)


public = APIRouter(prefix="/api/v1")
# Deny by default: every route on this router needs a signed-in user.
api = APIRouter(prefix="/api/v1", dependencies=[Depends(current_user)])

LearnerUser = Annotated[AppUser, allow("learner")]
TeacherUser = Annotated[AppUser, allow("teacher")]
AdminUser = Annotated[AppUser, allow("administrator")]
LearnerOrTeacher = Annotated[AppUser, allow("learner", "teacher")]


# ---- What a user may see ----

def not_found(db, user, kind, key):
    """Same answer for "does not exist" and "not yours". Refusals are audited."""
    audit(db, "access.denied", kind, key, user)
    db.commit()
    raise ApiError(404, "NOT_FOUND", f"{kind.capitalize()} not found.")


def my_learner(db, user):
    learner = db.scalar(select(Learner).where(Learner.user_id == user.id))
    if learner is None:
        not_found(db, user, "learner", user.id)
    return learner


def own_attempt(db, user, attempt_id):
    attempt = db.get(Attempt, attempt_id)
    if attempt is None or attempt.learner_id != my_learner(db, user).id:
        not_found(db, user, "attempt", attempt_id)
    return attempt


def teaches(db, user, class_id):
    return "teacher" in user.roles and db.get(TeacherClass, (user.id, class_id)) is not None


def open_diagnostic(db, user):
    assessment = db.get(Assessment, "DIAG-01")
    if assessment is None or not assessment.is_active:
        raise ApiError(404, "NOT_FOUND", "Diagnostic is not available.")
    early = assessment.opens_at and assessment.opens_at > service.now()
    if early and "teacher" not in user.roles:
        raise ApiError(403, "NOT_OPEN_YET", "This assessment is not open yet.")
    return assessment


# ---- Sign-in ----

class LoginIn(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(max_length=128)


def describe(db, user):
    organization = db.get(Organization, user.organization_id)
    info = {"id": user.id, "name": user.full_name, "roles": user.roles,
            "organization": {"id": organization.id, "name": organization.name}}
    if "teacher" in user.roles:
        info["classes"] = db.scalars(select(TeacherClass.class_id)
                                     .where(TeacherClass.teacher_id == user.id)).all()
    if "learner" in user.roles:
        info["learner_id"] = db.scalar(select(Learner.id).where(Learner.user_id == user.id))
    return info


@public.post("/auth/login")
def login(body: LoginIn, response: HttpResponse, db: Db):
    user, token = sign_in(db, body.email, body.password)
    response.set_cookie("session", token, max_age=int(SESSION_LENGTH.total_seconds()),
                        httponly=True, secure=SECURE_COOKIE, samesite="strict")
    return {"user": describe(db, user)}


@api.post("/auth/logout")
def logout(response: HttpResponse, db: Db, user: User, session: Annotated[str, Cookie()]):
    db.delete(db.get(AuthSession, token_hash(session)))
    audit(db, "logout", "app_user", user.id, user)
    db.commit()
    response.delete_cookie("session")
    return {"signed_out": True}


@api.get("/me")
def me(db: Db, user: User):
    return describe(db, user)


# ---- Learning ----

class Answer(BaseModel):
    option: str | None = None
    value: float | None = Field(None, allow_inf_nan=False)
    unit: str | None = None


class ResponseIn(BaseModel):
    answer: Answer
    time_spent_s: float = Field(ge=0, le=3600)


@app.get("/", include_in_schema=False)
def root():
    """The web screens. They use the same API as everyone else."""
    return FileResponse(STATIC / "index.html", headers={
        "Content-Security-Policy": "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'"})


@app.get("/health")
def health():
    return {"status": "ok"}


@api.get("/diagnostic")
def diagnostic(db: Db, user: LearnerOrTeacher):
    """Questions assigned to the diagnostic. Keys and idea codes are never sent."""
    assessment = open_diagnostic(db, user)
    assigned_items = db.scalars(
        select(Item)
        .join(AssessmentItem, AssessmentItem.item_id == Item.id)
        .where(AssessmentItem.assessment_id == assessment.id)
        .order_by(AssessmentItem.position)
    ).all()
    options = db.scalars(select(ItemOption).order_by(ItemOption.label)).all()
    return {"items": [
        {"id": item.id, "kind": item.kind, "stem": item.stem,
         "options": [{"label": o.label, "text": o.body}
                     for o in options if o.item_id == item.id]}
        for item in assigned_items]}


@api.post("/attempts", status_code=201)
def start_attempt(db: Db, user: LearnerUser):
    assessment = open_diagnostic(db, user)
    # The learner comes from the session, never from the request.
    attempt = Attempt(id=str(uuid.uuid4()), learner_id=my_learner(db, user).id,
                      assessment_id=assessment.id)
    db.add(attempt)
    db.commit()
    return {"attempt_id": attempt.id}


@api.put("/attempts/{attempt_id}/responses/{item_id}")
def save_response(attempt_id: str, item_id: str, body: ResponseIn, db: Db, user: LearnerUser):
    attempt = own_attempt(db, user, attempt_id)
    if attempt.submitted_at:
        raise ApiError(403, "ATTEMPT_CLOSED", "This attempt is already submitted.")
    item = db.get(Item, item_id)
    if item is None:
        raise ApiError(404, "NOT_FOUND", "Item not found.")
    if db.get(AssessmentItem, (attempt.assessment_id, item_id)) is None:
        raise ApiError(422, "ITEM_NOT_IN_ASSESSMENT",
                       "This question is not assigned to the current assessment.")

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


@api.post("/attempts/{attempt_id}/submit")
def submit_attempt(attempt_id: str, db: Db, user: LearnerUser):
    attempt = own_attempt(db, user, attempt_id)
    if not service.submit(db, attempt):
        raise ApiError(409, "ALREADY_SUBMITTED", "This attempt is already submitted.",
                       result=service.result(db, attempt))
    audit(db, "attempt.submitted", "attempt", attempt.id, user)
    db.commit()
    return service.result(db, attempt)


@api.get("/learners/{learner_id}/mastery")
def learner_mastery(learner_id: str, db: Db, user: LearnerOrTeacher):
    learner = db.get(Learner, learner_id)
    visible = (learner is not None
               and learner.organization_id == user.organization_id
               and (learner.user_id == user.id or teaches(db, user, learner.class_id)))
    if not visible:
        not_found(db, user, "learner", learner_id)
    return {"learner_id": learner_id, "competencies": service.mastery_for(db, learner_id),
            "suspected": service.suspected_ideas(db, learner_id)}


@api.get("/classes/{class_id}/ideas")
def ideas(class_id: str, db: Db, user: TeacherUser):
    if not teaches(db, user, class_id):
        not_found(db, user, "class", class_id)
    return service.class_ideas(db, user.organization_id, class_id)


@api.get("/classes/{class_id}/learners")
def class_learners(class_id: str, db: Db, user: TeacherUser):
    if not teaches(db, user, class_id):
        not_found(db, user, "class", class_id)
    return service.class_learners(db, user.organization_id, class_id)


# ---- Ohm's law lab ----

class ReadingIn(BaseModel):
    voltage: float = Field(allow_inf_nan=False)


class LabAnswerIn(BaseModel):
    resistance: float = Field(gt=0, le=1_000_000, allow_inf_nan=False)


def open_lab(db, user, session_id):
    session = db.get(LabSession, session_id)
    if session is None or session.learner_id != my_learner(db, user).id:
        not_found(db, user, "lab", session_id)
    if session.submitted_at:
        raise ApiError(409, "ALREADY_SUBMITTED", "This lab is already submitted.")
    return session


@api.post("/lab/sessions")
def start_lab(db: Db, user: LearnerUser, new: bool = False):
    session = labs.open_session(db, my_learner(db, user).id, new)
    db.commit()
    return labs.describe(db, session)


@api.post("/lab/sessions/{session_id}/readings", status_code=201)
def lab_reading(session_id: str, body: ReadingIn, db: Db, user: LearnerUser):
    reading = labs.take_reading(db, open_lab(db, user, session_id), body.voltage)
    db.commit()
    return reading


@api.post("/lab/sessions/{session_id}/submit")
def submit_lab(session_id: str, body: LabAnswerIn, db: Db, user: LearnerUser):
    result = labs.submit(db, open_lab(db, user, session_id), body.resistance)
    audit(db, "lab.submitted", "lab", session_id, user)
    db.commit()
    return result


# ---- Administration ----

@api.post("/admin/class-imports")
def class_import(file: UploadFile, db: Db, user: AdminUser, confirm: bool = False):
    """Preview by default. Send confirm=true to create the accounts."""
    return imports.import_class(db, user, file.file.read(), confirm)


app.include_router(public)
app.include_router(api)
