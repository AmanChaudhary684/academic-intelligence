"""Application logic. Applies the rules in core/ to stored data; no web code here."""
from collections import Counter
from datetime import datetime, timezone

from sqlalchemy import select, update

from app.content import IDEAS
from app.db import (
    AssessmentItem,
    Competency,
    Attempt,
    Item,
    ItemOption,
    Learner,
    MasteryEvent,
    Response,
)
from core import diagnosis, marking, mastery


def now():
    """Current time in UTC without a timezone, which is how the database stores it."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def mark(db, item, answer):
    if item.kind == "numeric":
        if item.requires_exact_unit and answer["unit"] != item.unit:
            return False
        return marking.mark_numeric(
            answer["value"], answer["unit"],
            item.numeric_key, item.unit, item.tolerance
        )
    return db.get(ItemOption, (item.id, answer["option"])).is_correct


def add_evidence(db, learner_id, competency_id, evidence_id, kind, correct):
    """Record one piece of evidence. The same evidence_id is counted once."""
    mine = select(MasteryEvent).where(MasteryEvent.learner_id == learner_id)
    if db.scalar(mine.where(MasteryEvent.evidence_id == evidence_id)):
        return
    last = db.scalar(mine.where(MasteryEvent.competency_id == competency_id)
                     .order_by(MasteryEvent.id.desc()).limit(1))
    old = last.new_p if last else mastery.PRIOR
    db.add(MasteryEvent(learner_id=learner_id, competency_id=competency_id,
                        evidence_id=evidence_id, kind=kind,
                        old_p=old, new_p=mastery.update(old, correct)))


def counted_before(db, attempt, item_id):
    """True if an earlier submitted attempt already gave evidence from this question."""
    return db.scalar(select(Response.item_id).join(Attempt).where(
        Attempt.learner_id == attempt.learner_id, Attempt.id != attempt.id,
        Attempt.submitted_at.is_not(None), Response.item_id == item_id,
        Response.time_spent_s >= diagnosis.MIN_SECONDS).limit(1)) is not None


def submit(db, attempt):
    """Mark the saved answers and update mastery. Returns False if already submitted."""
    claimed = db.execute(update(Attempt)
                         .where(Attempt.id == attempt.id, Attempt.submitted_at.is_(None))
                         .values(submitted_at=now()))
    if claimed.rowcount != 1:
        return False
    responses = db.scalars(select(Response).where(Response.attempt_id == attempt.id)
                           .order_by(Response.answered_at, Response.item_id))
    for response in responses.all():
        item = db.get(Item, response.item_id)
        response.is_correct = mark(db, item, response.answer)
        # A repeated question shows memory as much as understanding: count it once.
        if (response.time_spent_s >= diagnosis.MIN_SECONDS
                and not counted_before(db, attempt, item.id)):
            add_evidence(db, attempt.learner_id, item.competency_id,
                         f"{attempt.id}:{item.id}", "question", response.is_correct)
    db.commit()
    return True


def diagnose_learner(db, learner_id):
    """Run the misconception rule over everything this learner has submitted."""
    offers, tags = {}, {}
    for option in db.scalars(select(ItemOption)):
        if option.misconception:
            offers.setdefault(option.item_id, set()).add(option.misconception)
            tags[option.item_id, option.label] = option.misconception
    responses = db.scalars(select(Response).join(Attempt)
                           .where(Attempt.learner_id == learner_id,
                                  Attempt.submitted_at.is_not(None))
                           .order_by(Attempt.submitted_at, Response.answered_at))
    history = [diagnosis.Response(
        offers=frozenset(offers.get(r.item_id, ())),
        chosen_tag=tags.get((r.item_id, r.answer.get("option"))),
        correct=r.is_correct,
        seconds=r.time_spent_s) for r in responses]
    return {code: diagnosis.diagnose(code, history) for code in IDEAS}



def result(db, attempt):
    """Calculate the score using only questions assigned to this assessment."""

    responses = db.scalars(
        select(Response).where(Response.attempt_id == attempt.id)
    ).all()

    assessment_items = db.scalars(
        select(AssessmentItem).where(
            AssessmentItem.assessment_id == attempt.assessment_id
        )
    ).all()

    marks_by_item = {
        row.item_id: row.marks
        for row in assessment_items
    }

    score = sum(
        marks_by_item.get(r.item_id, 0)
        for r in responses
        if r.is_correct
    )

    total = sum(row.marks for row in assessment_items)

    suspected = [
        {"code": code, "shown": d["shown"], "chances": d["chances"]}
        for code, d in diagnose_learner(db, attempt.learner_id).items()
        if d["status"] == "suspected"
    ]

    feedback = [
        IDEAS[s["code"]]["learner_message"]
        for s in suspected
    ]

    if any(r.time_spent_s < diagnosis.MIN_SECONDS for r in responses):
        feedback.append(
            "Some answers were very quick, so they did not count. Take your time."
        )

    if not feedback:
        feedback = [
            "All correct. Well done."
            if score == total
            else "Go through the questions you missed with your teacher."
        ]

    return {
        "attempt_id": attempt.id,
        "status": "marked",
        "score": score,
        "max": total,
        "suspected": suspected,
        "feedback": feedback,
    }



def mastery_for(db, learner_id):
    events = {}
    for event in db.scalars(select(MasteryEvent)
                            .where(MasteryEvent.learner_id == learner_id)
                            .order_by(MasteryEvent.id)):
        events.setdefault(event.competency_id, []).append(event)

    competencies = db.scalars(
        select(Competency).order_by(Competency.id)
    ).all()

    results = []
    for competency in competencies:
        rows = events.get(competency.id, [])
        p_known = rows[-1].new_p if rows else mastery.PRIOR
        results.append({
            "competency": competency.id,
            "name": competency.name,
            "p_known": round(p_known, 3),
            "status": mastery.status(
                p_known, len(rows),
                # A missed lab is evidence, but not a second way of showing mastery.
                len({r.kind for r in rows if not r.kind.endswith("_missed")})
            ),
            "evidence_count": len(rows),
        })

    return results


def suspected_ideas(db, learner_id):
    """Wrong ideas this learner currently shows, with the wording meant for them."""
    return [{"code": code, "learner_message": IDEAS[code]["learner_message"],
             "shown": d["shown"], "chances": d["chances"]}
            for code, d in diagnose_learner(db, learner_id).items()
            if d["status"] == "suspected"]


def class_learners(db, organization_id, class_id):
    """One row per learner, so a teacher can see who needs help with what."""
    learners = db.scalars(select(Learner).where(
        Learner.organization_id == organization_id, Learner.class_id == class_id)
        .order_by(Learner.roll_number)).all()
    submitted = set(db.scalars(select(Attempt.learner_id)
                               .where(Attempt.submitted_at.is_not(None))))
    labs = {}
    for learner_id, kind in db.execute(select(MasteryEvent.learner_id, MasteryEvent.kind)
                                       .where(MasteryEvent.kind.in_(("lab", "lab_missed")))):
        if kind == "lab" or learner_id not in labs:
            labs[learner_id] = "passed" if kind == "lab" else "not_yet"
    # Queries per learner: fine for one class, batch them if this gets slow.
    return {"class": class_id, "learners": [
        {"id": learner.id, "roll_number": learner.roll_number, "name": learner.name,
         "submitted": learner.id in submitted, "lab": labs.get(learner.id),
         "competencies": mastery_for(db, learner.id),
         "suspected": [s["code"] for s in suspected_ideas(db, learner.id)]}
        for learner in learners]}


def class_ideas(db, organization_id, class_id):
    """Counts of suspected wrong ideas, the teacher's main view."""
    learners = db.scalars(select(Learner.id).where(
        Learner.organization_id == organization_id, Learner.class_id == class_id)).all()
    # Queries per learner: fine for one class, batch them if this gets slow.
    counts = Counter(code for learner_id in learners
                     for code, d in diagnose_learner(db, learner_id).items()
                     if d["status"] == "suspected")
    evidence = db.execute(select(ItemOption.misconception, ItemOption.item_id).distinct()
                          .where(ItemOption.misconception.is_not(None))).all()
    return {"class": class_id, "learners": len(learners), "ideas": [
        {"code": code, "text": IDEAS[code]["text"], "suspected": count,
         "evidence_items": sorted(item for tag, item in evidence if tag == code)}
        for code, count in counts.most_common()]}
