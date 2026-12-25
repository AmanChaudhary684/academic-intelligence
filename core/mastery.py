"""Mastery estimate (Bayesian knowledge tracing), PRD module AC-M5."""
from dataclasses import dataclass, field

PRIOR, LEARN, GUESS, SLIP = 0.30, 0.15, 0.20, 0.10


def update(p: float, correct: bool) -> float:
    """Return the new probability that the learner knows the competency."""
    if correct:
        q = p * (1 - SLIP) / (p * (1 - SLIP) + (1 - p) * GUESS)
    else:
        q = p * SLIP / (p * SLIP + (1 - p) * (1 - GUESS))
    return q + (1 - q) * LEARN


def status(p: float, count: int, kinds: int) -> str:
    if count == 0:
        return "not_started"
    if p >= 0.90 and count >= 4 and kinds >= 2:
        return "mastered"
    if p >= 0.70:
        return "nearly_there"
    return "developing"


@dataclass
class MasteryState:
    p: float = PRIOR
    history: list = field(default_factory=list)  # (evidence_id, kind, old_p, new_p)

    def apply(self, evidence_id: str, kind: str, correct: bool) -> bool:
        """Apply one piece of evidence. A repeated evidence_id is ignored."""
        if any(h[0] == evidence_id for h in self.history):
            return False
        old = self.p
        self.p = update(old, correct)
        self.history.append((evidence_id, kind, old, self.p))
        return True

    @property
    def status(self) -> str:
        return status(self.p, len(self.history), len({h[1] for h in self.history}))
