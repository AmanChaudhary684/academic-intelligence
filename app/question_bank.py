from app.content import ITEMS as ORIGINAL_ITEMS
from copy import deepcopy
"""Additional questions for the 40-question electricity bank."""

def choice(item_id, competency, stem, options, difficulty="medium", marks=1):
    return {
        "id": item_id,
        "competency_id": competency,
        "kind": "choice",
        "stem": stem,
        "difficulty": difficulty,
        "marks": marks,
        "numeric_key": None,
        "tolerance": None,
        "unit": None,
        "options": [
            {
                "label": label,
                "body": option[0],
                "is_correct": option[1],
                "misconception": option[2] if len(option) > 2 else None,
            }
            for label, option in zip("ABC", options)
        ],
    }


def numeric(item_id, competency, stem, key, unit,
            tolerance=0.05, difficulty="medium", marks=1,
            requires_exact_unit=False):
    return {
        "id": item_id,
        "competency_id": competency,
        "kind": "numeric",
        "stem": stem,
        "difficulty": difficulty,
        "marks": marks,
        "numeric_key": key,
        "tolerance": tolerance,
        "unit": unit,
        "requires_exact_unit": requires_exact_unit,
        "options": [],
    }


EXTRA_ITEMS = [

    # ELE-01: Electric Circuits and Current (4 questions)

    choice("Q9", "ELE-01",
           "What happens when an open switch in a simple circuit is closed?",
           [
                ("The battery stops producing voltage", False, "MIS-07"),
                ("The resistance always becomes zero", False, "MIS-04"),
                ("The circuit is completed and current can flow", True, None),
            ], "easy"),

    choice("Q10", "ELE-01",
           "Which device provides electrical energy in a simple battery circuit?",
           [
                ("A resistor", False, "MIS-07"),
                ("A battery", True, None),
                ("A switch", False, "MIS-07"),
           ], "easy"),

    choice("Q11", "ELE-01",
           "What is the SI unit of electric current?",
           [
                ("Volt", False, "MIS-03"),
                ("Ohm", False, "MIS-03"),
                ("Ampere", True, None),
           ], "easy"),

    choice("Q12", "ELE-01",
           "What is the likely result of a break in a series circuit?",
           [
                ("Current increases in every component", False, "MIS-04"),
                ("The battery voltage becomes zero", False, "MIS-07"),
                ("Current stops throughout the circuit", True, None),
            ], "medium"),

    # ELE-02: Voltage, Resistance and Ohm's Law (2 questions)

    numeric("Q13", "ELE-02",
            "A 12 V supply is connected across a 6 ohm resistor. "
            "Calculate the current.",
            2.0, "A", difficulty="easy"),

    numeric("Q14", "ELE-02",
            "A resistor has 9 V across it and carries 0.3 A. "
            "Calculate its resistance.",
            30.0, "Ω", difficulty="medium"),

    # ELE-03: Series and Parallel Circuits (7 questions)

    choice("Q15", "ELE-03",
           "Two resistors of 4 ohm and 6 ohm are connected in series. "
           "What is their total resistance?",
           [
               ("2 ohm", False, "MIS-04"),
               ("10 ohm", True, None),
               ("24 ohm", False, "MIS-04"),
           ], "easy"),

    choice("Q16", "ELE-03",
           "In a parallel circuit, what is the same across each branch?",
           [
               ("Current", False, "MIS-04"),
               ("Resistance", False, "MIS-04"),
               ("Voltage", True, None),
           ], "medium"),

    numeric("Q17", "ELE-03",
            "Two parallel branches carry currents of 2 A and 3 A. "
            "What is the total current supplied?",
            5.0, "A", difficulty="easy"),

    choice("Q18", "ELE-03",
           "A 12 V supply is connected to two equal resistors in series. "
           "What is the voltage across each resistor?",
           [
               ("6 V", True, None),
               ("12 V", False, "MIS-04"),
               ("24 V", False, "MIS-04"),
           ], "medium"),

    numeric("Q19", "ELE-03",
            "Two identical 10 ohm resistors are connected in parallel. "
            "What is their equivalent resistance?",
            5.0, "Ω", difficulty="hard", marks=2),

    choice("Q20", "ELE-03",
           "Three resistors are connected in series. Which statement "
           "about their current is correct?",
           [
               ("Current is highest through the largest resistor", False, "MIS-04"),
               ("Current is the same through all three", True, None),
               ("Current is divided equally between branches", False, "MIS-04"),
           ], "medium"),

    choice("Q21", "ELE-03",
           "If one branch of a parallel circuit is disconnected, "
           "what happens to the other working branches?",
           [
               ("All branches must stop working", False, "MIS-04"),
               ("Their voltage must become zero", False, "MIS-04"),
               ("They can continue to operate", True, None),
           ], "medium"),

    # ELE-04: Electrical Power and Energy (6 questions)

    choice("Q22", "ELE-04",
       "A device operates at 10 V and draws 2 A. "
       "Calculate its electrical power.",
       [
           ("5 W", False, "MIS-05"),
           ("20 W", True, None),
           ("12 W", False, "MIS-05"),
       ], "easy"),

    choice("Q23", "ELE-04",
           "Which formula can be used to calculate electrical power?",
           [
               ("P = V + I", False, "MIS-05"),
               ("P = V × I", True, None),
               ("P = R ÷ I", False, "MIS-05"),
           ], "easy"),

    choice("Q24", "ELE-04",
           "Which unit is commonly used to measure electrical energy "
           "consumed by households?",
           [
               ("Ampere", False, "MIS-03"),
               ("Ohm", False, "MIS-03"),
               ("Kilowatt-hour", True, None),
           ], "easy"),

    choice("Q25", "ELE-04",
       "A 100 W lamp operates for 2 hours. "
       "How much energy does it consume in Wh?",
       [
           ("100 Wh", False, "MIS-05"),
           ("200 Wh", True, None),
           ("50 Wh", False, "MIS-05"),
       ], "medium"),

    choice("Q26", "ELE-04",
           "A 60 W bulb and a 100 W bulb operate at their rated voltage. "
           "Which uses more energy in the same amount of time?",
           [
               ("The 60 W bulb", False, "MIS-05"),
               ("The 100 W bulb", True, None),
               ("Both always use equal energy", False, "MIS-05"),
           ], "medium"),

    choice("Q27", "ELE-04",
       "A 2 kW heater operates for 3 hours. "
       "Calculate the energy consumed in kWh.",
       [
           ("5 kWh", False, "MIS-05"),
           ("9 kWh", False, "MIS-05"),
           ("6 kWh", True, None),
       ], "hard", marks=2),

    # ELE-05: Measuring Electrical Quantities (6 questions)

    choice("Q28", "ELE-05",
           "How should an ammeter be connected to measure current "
           "through a component?",
           [
               ("In parallel", False, "MIS-06"),
               ("In series", True, None),
               ("Across the battery only", False, "MIS-06"),
           ], "easy"),

    choice("Q29", "ELE-05",
           "How should a voltmeter be connected to measure voltage "
           "across a resistor?",
           [
               ("In series", False, "MIS-06"),
               ("In place of the battery", False, "MIS-06"),
               ("In parallel", True, None),
           ], "easy"),

    choice("Q30", "ELE-05",
           "Why should an ideal ammeter have very low resistance?",
           [
               ("To minimise its effect on circuit current", True, None),
               ("To stop all current flowing", False, "MIS-06"),
               ("To increase the supply voltage", False, "MIS-06"),
           ], "medium"),

    choice("Q31", "ELE-05",
           "Why should an ideal voltmeter have very high resistance?",
           [
               ("To draw negligible current from the circuit", True, None),
               ("To increase current through the resistor", False, "MIS-06"),
               ("To replace the power supply", False, "MIS-06"),
           ], "medium"),

    numeric("Q32", "ELE-05",
        "A voltmeter displays 2500 mV. Express this reading in V.",
        2.5, "V", tolerance=0.01, difficulty="easy",
        requires_exact_unit=True),

    numeric("Q33", "ELE-05",
        "An ammeter displays 750 mA. Express this reading in A.",
        0.75, "A", tolerance=0.01, difficulty="medium",
        requires_exact_unit=True),

    # ELE-06: Circuit Problem-Solving and Applications (7 questions)

    choice("Q34", "ELE-06",
           "What is the main purpose of a fuse in an electrical circuit?",
           [
               ("To protect against excessive current", True, None),
               ("To increase the supply voltage", False, "MIS-07"),
               ("To store electrical energy", False, "MIS-07"),
           ], "easy"),

    choice("Q35", "ELE-06",
           "Why are household electrical appliances generally connected "
           "in parallel?",
           [
               ("Each appliance can operate independently", True, None),
               ("Every appliance receives a different frequency", False, "MIS-04"),
               ("The total supply voltage becomes zero", False, "MIS-04"),
           ], "medium"),

    numeric("Q36", "ELE-06",
            "A 24 V supply is connected to a device drawing 3 A. "
            "Calculate its resistance.",
            8.0, "Ω", difficulty="medium"),

    choice("Q37", "ELE-06",
           "A bulb does not glow even though the battery is working. "
           "Which is a possible circuit fault?",
           [
               ("A broken connection in the circuit", True, None),
               ("A correctly closed switch", False, "MIS-07"),
               ("A complete conducting path", False, "MIS-07"),
           ], "easy"),

    numeric("Q38", "ELE-06",
            "A 4 ohm resistor and a 2 ohm resistor are connected in series "
            "to a 12 V supply. Calculate the circuit current.",
            2.0, "A", difficulty="hard", marks=2),

    choice("Q39", "ELE-06",
           "Which change would reduce the current through a fixed "
           "resistor connected to a constant-voltage supply?",
           [
               ("Increase the resistance", True, None),
               ("Decrease the resistance", False, "MIS-09"),
               ("Increase the supply voltage", False, "MIS-09"),
           ], "medium"),

    choice("Q40", "ELE-06",
           "Which action is safest before inspecting a household "
           "electrical circuit?",
           [
               ("Disconnect the power supply", True, None),
               ("Touch exposed wires to check for current", False, "MIS-08"),
               ("Pour water near the circuit", False, "MIS-08"),
           ], "easy"),
]


DIAGNOSTIC_ITEMS = deepcopy(ORIGINAL_ITEMS)

for item in DIAGNOSTIC_ITEMS:
    item.setdefault("difficulty", "medium")
    item.setdefault("marks", 1)

ITEMS = DIAGNOSTIC_ITEMS + EXTRA_ITEMS