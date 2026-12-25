"""Worked examples from the PRD. Test IDs are the PRD's own."""
import unittest

from core import blueprint, lab, marking
from core.diagnosis import Response, diagnose
from core.mastery import MasteryState, status


def answer(tag_chosen=None, correct=False, seconds=30):
    return Response(frozenset({"MIS-01"}), tag_chosen, correct, seconds)


class PRDExamples(unittest.TestCase):
    def test_T01_mastery_sequence(self):
        state = MasteryState()
        seen = []
        for n, correct in enumerate([True, False, True, True]):
            state.apply(f"e{n}", "question", correct)
            seen.append(round(state.p, 3))
        self.assertEqual(seen, [0.710, 0.349, 0.751, 0.942])
        self.assertEqual(state.status, "nearly_there")  # only one kind of evidence so far
        state.apply("nb1", "notebook", True)
        self.assertEqual(state.status, "mastered")

    def test_T02_needs_four_pieces_of_evidence(self):
        self.assertEqual(status(0.95, 3, 2), "nearly_there")

    def test_T03_two_of_two_is_suspected(self):
        result = diagnose("MIS-01", [answer("MIS-01"), answer("MIS-01")])
        self.assertEqual(result, {"status": "suspected", "shown": 2, "chances": 2})

    def test_T04_one_wrong_answer_is_not_enough(self):
        self.assertEqual(diagnose("MIS-01", [answer("MIS-01")])["status"], "watching")

    def test_T05_very_fast_answer_is_not_evidence(self):
        result = diagnose("MIS-01", [answer("MIS-01", seconds=2), answer("MIS-01")])
        self.assertEqual(result["chances"], 1)

    def test_resolved_after_three_correct(self):
        responses = [answer("MIS-01"), answer("MIS-01")] + [answer(correct=True)] * 3
        self.assertEqual(diagnose("MIS-01", responses)["status"], "resolved")

    def test_T06_resistance_from_readings(self):
        readings = [(1, 0.10), (2, 0.21), (3, 0.29), (4, 0.41), (5, 0.50)]
        self.assertEqual(round(lab.fit_resistance(readings), 2), 9.94)

    def test_T07_outside_range(self):
        with self.assertRaises(lab.LabError) as ctx:
            lab.read_current(9, 10, seed=1, reading_no=1)
        self.assertEqual(ctx.exception.code, "OUT_OF_RANGE")

    def test_T08_changed_browser_value(self):
        server = lab.read_current(5, 10, seed=558210, reading_no=1)
        self.assertEqual(server, lab.read_current(5, 10, seed=558210, reading_no=1))
        with self.assertRaises(lab.LabError):
            lab.check_client_value(0.80, server)

    def test_T09_blueprint_gap(self):
        plan = {("ELE-02", "easy"): 10}
        items = [{"competency": "ELE-02", "difficulty": "easy", "marks": 7}]
        self.assertEqual(blueprint.gaps(plan, items), {("ELE-02", "easy"): 3})
        self.assertFalse(blueprint.can_publish(plan, items))

    def test_T10_numeric_tolerance(self):
        self.assertTrue(marking.mark_numeric(2.04, "Ω", 2.0, "Ω", 0.05))
        self.assertTrue(marking.mark_numeric(2.05, "Ω", 2.0, "Ω", 0.05))
        self.assertFalse(marking.mark_numeric(2.06, "Ω", 2.0, "Ω", 0.05))
        self.assertTrue(marking.mark_numeric(500, "mA", 0.5, "A", 0))
        self.assertFalse(marking.mark_numeric(5, "V", 5, "A", 0))

    def test_T11_duplicate_evidence(self):
        state = MasteryState()
        self.assertTrue(state.apply("e1", "question", True))
        self.assertFalse(state.apply("e1", "question", True))
        self.assertEqual(len(state.history), 1)


if __name__ == "__main__":
    unittest.main()
