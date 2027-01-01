# Academic Intelligence

An AI-powered personalized learning platform designed to help teachers identify learning gaps, understand student misconceptions, and deliver targeted learning experiences.

## Current Status

Implemented:
- Marking, mastery tracking and misconception detection through the API
- 40 questions, 6 competencies, an 8-question diagnostic, 38 demo learners
- Sign-in, roles (learner, teacher, administrator), ownership checks, audit log
- Class list import from CSV
- Web screens: sign-in, learner diagnostic, learner progress, teacher class view
- Ohm's law lab: server-computed readings, voltage and current graph, lab evidence
- Blueprint check (core logic only, no API yet)

Not built yet: administrator screens, lesson drafts, reports.

## Technology Stack

- Python, FastAPI, SQLAlchemy
- SQLite locally, PostgreSQL through `DATABASE_URL`
- HTML, CSS and JavaScript frontend, no build step

## Run Locally

Requirements: Python 3.10 or later.

    pip install -r requirements.txt
    export SEED_PASSWORD="choose-a-password"      # PowerShell: $env:SEED_PASSWORD="..."
    python -m app.seed --reset                    # wipes the database
    uvicorn app.main:app --reload

Open http://127.0.0.1:8000 and sign in. The API reference is at http://127.0.0.1:8000/docs.

| Account | Role |
|---|---|
| kavya@svn.example | Teacher, class 10-B |
| meera@svn.example | Teacher, class 9-A |
| aarav@svn.example | Learner, class 10-B |
| admin@svn.example | Administrator |

All demo accounts use `SEED_PASSWORD`. If your browser does not keep the cookie on
localhost, set `COOKIE_SECURE=0`. Never set that on a deployed server.

## Deploy on Render

`render.yaml` creates a free web service and a free PostgreSQL database.

1. In the Render dashboard choose **New > Blueprint** and select this repository.
2. Enter a strong `SEED_PASSWORD` when asked. Every demo account uses it.
3. Apply, wait for the deploy to finish, and open the service URL.

The demo data loads on the first start only. A free service sleeps after 15 minutes
without traffic and takes about a minute to wake. A free database expires 30 days
after it is created. If the first start fails part way, delete the database and
create it again.

## How Mastery Is Earned

- Only a learner's first answer to each question counts, so retakes do not raise the estimate.
- The lab adds at most one passed and one missed result per learner.
- "Mastered" needs an estimate of at least 90%, four results, and both questions and a passed lab.

## Class Import

`POST /api/v1/admin/class-imports` takes a CSV with the columns
`roll_number,name,class_id,email`. It previews first; add `confirm=true` to create accounts.

## Run the Tests

    python -m unittest -v

All tests also pass on PostgreSQL 16. To run them on PostgreSQL, set `TEST_DATABASE_URL` to an empty test database,
because the tests wipe it.

## Known Limitations

- The diagnostic covers only the first two of the six competencies.
- Organisations are separated in the application, not yet by PostgreSQL row-level security.
- No request rate limit beyond the sign-in lock.
- The application never edits audit rows, but the database does not yet forbid it.
- Imported learners are not asked to change their temporary password.
- A newly imported class has no teacher until one is assigned in the database.
- Questions and lessons are shared across organisations.

## Project Goal

Help learners build competency through evidence-based assessment, personalized feedback, interactive practice, and measurable learning progress.
