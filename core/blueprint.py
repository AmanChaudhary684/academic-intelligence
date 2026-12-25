"""Blueprint check before publishing, PRD module AC-M4."""


def gaps(blueprint: dict, items: list[dict]) -> dict:
    """blueprint: {(competency, difficulty): marks}. Returns needed minus chosen for wrong cells."""
    chosen: dict = {}
    for item in items:
        cell = (item["competency"], item["difficulty"])
        chosen[cell] = chosen.get(cell, 0) + item["marks"]
    cells = set(blueprint) | set(chosen)
    return {c: blueprint.get(c, 0) - chosen.get(c, 0)
            for c in cells if blueprint.get(c, 0) != chosen.get(c, 0)}


def can_publish(blueprint: dict, items: list[dict], override_reason: str = "") -> bool:
    return not gaps(blueprint, items) or bool(override_reason.strip())
