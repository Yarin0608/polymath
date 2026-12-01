"""The six growth areas, their agents and the intensity settings."""

AREAS = ["comm", "soft", "phys", "lead", "fin", "crea"]

# kind decides the exercise type: quiz, writing (comm), idea round (crea),
# scenario (lead) or self-logged workout (phys).
AREA = {
    "comm": {"name": "Communication", "short": "Communication", "code": "COM",
             "agent": "Rhetoric coach", "method": "Rubric-graded writing", "kind": "comm", "color": "#B26A12"},
    "soft": {"name": "Software", "short": "Software", "code": "SOF",
             "agent": "Systems tutor", "method": "Adaptive quiz", "kind": "quiz", "color": "#2A68B8"},
    "phys": {"name": "Physical strength", "short": "Physical", "code": "PHY",
             "agent": "Strength coach", "method": "Self-logged workouts", "kind": "phys", "color": "#BC3B33"},
    "lead": {"name": "Leadership", "short": "Leadership", "code": "LEA",
             "agent": "Leadership mentor", "method": "Situational judgment test", "kind": "lead", "color": "#7444B8"},
    "fin": {"name": "Financial knowledge", "short": "Finance", "code": "FIN",
            "agent": "Finance tutor", "method": "Adaptive quiz", "kind": "quiz", "color": "#1C8A60"},
    "crea": {"name": "Creativity", "short": "Creativity", "code": "CRE",
             "agent": "Creativity coach", "method": "Alternative Uses Test", "kind": "crea", "color": "#B23A70"},
}

# offset: how many points above (+) or below (-) the learner's level tasks are pitched.
INTENSITY = {
    "light": {"label": "Light", "minutes": 15, "offset": -5, "goal": 40,
              "desc": "About 15 minutes a day. Tasks are pitched 5 points below your level."},
    "standard": {"label": "Standard", "minutes": 30, "offset": 5, "goal": 80,
                 "desc": "About 30 minutes a day. Tasks are pitched 5 points above your level."},
    "intense": {"label": "Intense", "minutes": 60, "offset": 12, "goal": 130,
                "desc": "About 60 minutes a day. Tasks are pitched 12 points above your level."},
}

MIN_AREAS = 3


def area_key_for(name: str):
    """Map a free-text area name from a model reply back to an area key."""
    n = (name or "").lower()
    stems = {"comm": "communic", "soft": "software", "phys": "physical", "lead": "leader",
             "fin": "financ", "crea": "creativ"}
    for key, stem in stems.items():
        if stem in n:
            return key
    return None
