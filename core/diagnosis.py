"""Misconception detection, PRD module AC-M1."""
from dataclasses import dataclass

MIN_SECONDS = 3  # faster answers are stored but are not evidence


@dataclass(frozen=True)
class Response:
    offers: frozenset          # misconception tags among the question's options
    chosen_tag: str | None     # tag of the chosen option, if any
    correct: bool
    seconds: float


def is_evidence(response: Response) -> bool:
    return response.seconds >= MIN_SECONDS


def diagnose(tag: str, responses: list[Response]) -> dict:
    """responses must be in time order."""
    chances = [r for r in responses if is_evidence(r) and tag in r.offers]
    shown = sum(r.chosen_tag == tag for r in chances)
    if shown == 0:
        state = "none"
    elif len(chances) >= 3 and all(r.correct for r in chances[-3:]):
        state = "resolved"
    elif len(chances) >= 2 and shown / len(chances) >= 0.6:
        state = "suspected"
    else:
        state = "watching"
    return {"status": state, "shown": shown, "chances": len(chances)}
