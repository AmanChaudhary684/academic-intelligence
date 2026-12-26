# Academic Intelligence

An AI-powered personalized learning platform designed to help teachers identify learning gaps, understand student misconceptions, and deliver targeted learning experiences.

## Current Status

The core rules are connected to an API with a database.

Implemented:
- Answer marking, mastery tracking and misconception detection through the API
- An 8-question diagnostic and demo data for a class of 38
- Teacher view of suspected wrong ideas
- Ohm's law lab model and assessment blueprint checks (core logic only, no API yet)

Not built yet: sign-in and roles, React frontend, lab screens, lesson drafts, deployment.

**There is no sign-in yet, so use demo data only.**

## Technology Stack

- Python, FastAPI, SQLAlchemy
- SQLite locally, PostgreSQL through `DATABASE_URL`
- React (planned)

## Run Locally

Requirements: Python 3.10 or later.

    pip install -r requirements.txt
    python -m app.seed
    uvicorn app.main:app --reload

Open http://127.0.0.1:8000/docs to try the API. The seed command prints a learner ID to use.
`python -m app.seed --reset` wipes the database and loads the demo data again.

## Run the Tests

    python -m unittest -v

The API tests use a temporary database. To run them on PostgreSQL, set `TEST_DATABASE_URL`
to an empty test database, because the tests wipe it.

## Project Goal

Help learners build competency through evidence-based assessment, personalized feedback, interactive practice, and measurable learning progress.
