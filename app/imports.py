"""Class list import from CSV (PRD sections 5.1 and 16): preview first, then confirm."""
import csv
import io
import secrets
import uuid

from sqlalchemy import select

from app.auth import audit, hasher
from app.db import AppUser, Learner
from app.errors import ApiError

COLUMNS = ("roll_number", "name", "class_id", "email")
MAX_BYTES, MAX_ROWS = 1_000_000, 200


def read_rows(data):
    if len(data) > MAX_BYTES:
        raise ApiError(422, "BAD_FILE", "The file is larger than 1 MB.")
    try:
        reader = csv.DictReader(io.StringIO(data.decode("utf-8-sig")))
        columns, rows = reader.fieldnames or [], list(reader)
    except (UnicodeDecodeError, csv.Error):
        raise ApiError(422, "BAD_FILE", "Save the file as a UTF-8 CSV.") from None
    if not set(COLUMNS) <= set(columns):
        raise ApiError(422, "BAD_FILE", f"The first row must name: {', '.join(COLUMNS)}.")
    if len(rows) > MAX_ROWS:
        raise ApiError(422, "BAD_FILE", f"Import at most {MAX_ROWS} rows at a time.")
    return rows


def check_rows(db, organization_id, rows):
    """Split the rows into those ready to import and those with a problem."""
    emails = set(db.scalars(select(AppUser.email)))
    rolls = {tuple(r) for r in db.execute(
        select(Learner.class_id, Learner.roll_number)
        .where(Learner.organization_id == organization_id))}
    ready, problems = [], []
    for line, raw in enumerate(rows, start=2):  # line 1 holds the column names
        row = {column: (raw.get(column) or "").strip() for column in COLUMNS}
        row["email"] = row["email"].lower()
        roll = row["roll_number"]
        if not all(row.values()):
            problem = "a value is missing"
        elif not (roll.isascii() and roll.isdigit() and 0 < int(roll) < 100000):
            problem = "roll number must be a positive number"
        elif "@" not in row["email"]:
            problem = "email is not valid"
        elif row["email"] in emails:
            problem = "email is already used"
        elif (row["class_id"], int(roll)) in rolls:
            problem = f"roll number {roll} already exists in {row['class_id']}"
        else:
            emails.add(row["email"])
            rolls.add((row["class_id"], int(roll)))
            ready.append(row)
            continue
        problems.append({"row": line, "problem": problem})
    return ready, problems


def import_class(db, admin, data, confirm):
    rows = read_rows(data)
    ready, problems = check_rows(db, admin.organization_id, rows)
    report = {"total": len(rows), "ready": len(ready), "problems": problems, "imported": 0}
    if not confirm:
        return report

    accounts = []
    for row in ready:
        password = secrets.token_urlsafe(9)
        user = AppUser(id=str(uuid.uuid4()), organization_id=admin.organization_id,
                       email=row["email"], full_name=row["name"],
                       password_hash=hasher.hash(password), roles=["learner"])
        db.add(user)
        db.flush()
        db.add(Learner(id=str(uuid.uuid4()), organization_id=admin.organization_id,
                       user_id=user.id, name=row["name"], class_id=row["class_id"],
                       roll_number=int(row["roll_number"])))
        accounts.append({"email": row["email"], "temporary_password": password})
    audit(db, "class.imported", "learner", f"{len(ready)} rows", admin)
    db.commit()
    # The passwords are shown only in this response; only their hashes are stored.
    return {**report, "imported": len(ready), "accounts": accounts}
