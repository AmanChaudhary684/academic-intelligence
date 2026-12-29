"""Sign-in, sessions, roles and the audit log (PRD sections 4, 12.2 and 15.1)."""
import hashlib
import secrets
from datetime import timedelta
from typing import Annotated

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import Cookie, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import AppUser, AuditEvent, AuthSession, engine
from app.errors import ApiError, request_id
from app.service import now

SESSION_LENGTH = timedelta(hours=10)
MAX_FAILURES, LOCK_WINDOW = 5, timedelta(minutes=15)

hasher = PasswordHasher()  # Argon2id by default
# Verified when the email is unknown, so both kinds of failure take about as long.
DUMMY_HASH = hasher.hash(secrets.token_urlsafe(16))


def get_db():
    with Session(engine) as db:
        yield db


Db = Annotated[Session, Depends(get_db)]


def audit(db, action, object_type, object_id, user=None, organization_id=None):
    """Add one audit row. The application never updates or deletes these."""
    db.add(AuditEvent(
        occurred_at=now(), action=action, object_type=object_type, object_id=object_id,
        actor_id=user.id if user else None,
        organization_id=user.organization_id if user else organization_id,
        request_id=request_id.get()))


def token_hash(token):
    """Only this hash is stored, so a leaked database holds no usable sessions."""
    return hashlib.sha256(token.encode()).hexdigest()


def is_locked(db, email):
    """True for 15 minutes after the 5th failure within 15 minutes."""
    times = db.scalars(select(AuditEvent.occurred_at)
                       .where(AuditEvent.action == "login.failed", AuditEvent.object_id == email)
                       .order_by(AuditEvent.occurred_at.desc())
                       .limit(MAX_FAILURES)).all()
    return (len(times) == MAX_FAILURES and times[0] - times[-1] <= LOCK_WINDOW
            and now() - times[0] < LOCK_WINDOW)


def sign_in(db, email, password):
    """Return (user, session token), or raise ApiError."""
    email = email.strip().lower()
    if is_locked(db, email):
        raise ApiError(423, "LOGIN_LOCKED", "Too many attempts. Try again in 15 minutes.")
    user = db.scalar(select(AppUser).where(AppUser.email == email))
    try:
        hasher.verify(user.password_hash if user else DUMMY_HASH, password)
        valid = user is not None and user.status == "active"
    except VerificationError:
        valid = False
    if not valid:
        audit(db, "login.failed", "email", email,
              organization_id=user.organization_id if user else None)
        db.commit()
        raise ApiError(401, "INVALID_LOGIN", "The email or password is wrong.")
    token = secrets.token_urlsafe(32)
    db.add(AuthSession(token_hash=token_hash(token), user_id=user.id,
                       expires_at=now() + SESSION_LENGTH))
    audit(db, "login.success", "app_user", user.id, user)
    db.commit()
    return user, token


def current_user(db: Db, session: Annotated[str | None, Cookie()] = None) -> AppUser:
    row = db.get(AuthSession, token_hash(session)) if session else None
    user = db.get(AppUser, row.user_id) if row and row.expires_at > now() else None
    if user is None or user.status != "active":
        raise ApiError(401, "NOT_SIGNED_IN", "Sign in to continue.")
    return user


User = Annotated[AppUser, Depends(current_user)]


def allow(*roles):
    """Dependency: the signed-in user must have one of these roles."""
    def check(db: Db, user: User):
        if not set(roles) & set(user.roles):
            audit(db, "access.denied", "role", ",".join(roles), user)
            db.commit()
            raise ApiError(403, "FORBIDDEN", "Your role does not allow this.")
        return user
    return Depends(check)
