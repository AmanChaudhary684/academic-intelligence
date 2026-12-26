"""The 8-question diagnostic. Each tagged wrong option points to one wrong idea."""

IDEAS = {
    "MIS-01": {"text": "Current is used up", "learner_message": "Let's look at current again."},
    "MIS-02": {"text": "A bigger voltage changes the resistance",
               "learner_message": "Let's look at resistance again."},
    "GAP-04": {"text": "Cannot rearrange V = I × R",
               "learner_message": "Let's practise rearranging V = I × R."},
}


def choice(item_id, competency, stem, *options):
    """Each option is (text, is_correct, idea_code)."""
    return {"id": item_id, "competency_id": competency, "kind": "choice", "stem": stem,
            "options": [{"label": label, "body": body, "is_correct": ok, "misconception": tag}
                        for label, (body, ok, tag) in zip("ABC", options)]}


ITEMS = [
    choice("Q1", "ELE-01", "What is needed for a steady current to flow?",
           ("A closed path and a source of voltage", True, None),
           ("A battery, even if the path is broken", False, None),
           ("One wire from the battery to the bulb", False, None)),
    {"id": "Q2", "competency_id": "ELE-02", "kind": "numeric",
     "stem": "A current of 0.5 A flows through a 4 Ω resistor. What is the voltage across it?",
     "numeric_key": 2.0, "tolerance": 0.05, "unit": "V", "options": []},
    choice("Q3", "ELE-01", "Two identical bulbs are in series. "
                           "How does the current in the second compare with the first?",
           ("It is the same", True, None),
           ("It is less in the second bulb", False, "MIS-01"),
           ("It is more in the second bulb", False, None)),
    choice("Q4", "ELE-02", "The voltage across a resistor is doubled at constant temperature. "
                           "What happens to the current?",
           ("It doubles", True, None),
           ("It stays the same, because the resistance doubles", False, "MIS-02"),
           ("It halves", False, None)),
    choice("Q5", "ELE-02", "The voltage across a 10 Ω resistor is raised from 2 V to 4 V at "
                           "constant temperature. What is its resistance now?",
           ("20 Ω", False, "MIS-02"), ("10 Ω", True, None), ("5 Ω", False, None)),
    choice("Q6", "ELE-01", "An ammeter before a bulb reads 0.5 A. "
                           "What does an ammeter after the bulb read?",
           ("0.5 A", True, None), ("0 A", False, None), ("0.3 A", False, "MIS-01")),
    choice("Q7", "ELE-02", "V = 6 V and R = 3 Ω. What is the current?",
           ("18 A", False, "GAP-04"), ("2 A", True, None), ("0.5 A", False, "GAP-04")),
    choice("Q8", "ELE-02", "A resistor has 5 V across it and carries 0.2 A. "
                           "What is its resistance?",
           ("25 Ω", True, None), ("1 Ω", False, "GAP-04"), ("0.04 Ω", False, "GAP-04")),
]
