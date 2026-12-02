"""The six core growth areas, their topics, areas a learner added earlier, agents and intensity."""

import hashlib
import re

AREAS = ["comm", "soft", "phys", "lead", "fin", "crea"]
# Areas used to compare with public figures. Fitness is left out: public figures rarely have documented fitness records.
COMPARE_AREAS = [a for a in AREAS if a != "phys"]

# Six fixed, broad areas. Internal keys stay the same as earlier versions so saved progress still loads.
# kind decides the exercise type: quiz, writing (comm), idea round (crea), scenario (lead) or
# self-logged workout (phys). A topic can switch an area to a self-logged practice (see TOPIC_KIND).
AREA = {
    "comm": {"name": "Communication", "short": "Communication", "code": "COM",
             "agent": "Rhetoric coach", "method": "Rubric-graded writing", "kind": "comm", "color": "#B26A12",
             "about": "writing, speaking, explaining and languages"},
    "soft": {"name": "Technology", "short": "Technology", "code": "TEC",
             "agent": "Technology tutor", "method": "Adaptive quiz", "kind": "quiz", "color": "#2A68B8",
             "about": "coding, data, AI and digital tools"},
    "phys": {"name": "Fitness", "short": "Fitness", "code": "FIT",
             "agent": "Fitness coach", "method": "Self-logged workouts", "kind": "phys", "color": "#BC3B33",
             "about": "strength, endurance, mobility and recovery"},
    "lead": {"name": "People", "short": "People", "code": "PEO",
             "agent": "People mentor", "method": "Situational judgment test", "kind": "lead", "color": "#7444B8",
             "about": "leadership, teamwork, persuasion and relationships"},
    "fin": {"name": "Reasoning", "short": "Reasoning", "code": "REA",
            "agent": "Reasoning tutor", "method": "Adaptive quiz", "kind": "quiz", "color": "#1C8A60",
            "about": "logic, numbers, decisions and money"},
    "crea": {"name": "Creativity", "short": "Creativity", "code": "CRE",
             "agent": "Creativity coach", "method": "Idea round", "kind": "crea", "color": "#B23A70",
             "about": "ideas, design and making things"},
}

# Topics a learner can pick inside each area. Each area keeps its exercise format; the topic decides
# what the agent writes about. Learners can add their own topics too (e.g. Japanese under Communication).
TOPICS = {
    "comm": ["Clear writing", "Public speaking", "Storytelling", "Explaining technical ideas", "Business emails",
             "Presentations", "Debate and argument", "Active listening", "Interviewing", "Editing for concision",
             "Writing for social media", "Cross-cultural communication"],
    "soft": ["Python", "Data analysis", "SQL and databases", "AI and machine learning", "Web development",
             "Algorithms", "Git and developer tools", "Spreadsheets and automation", "Cybersecurity basics",
             "Cloud and DevOps", "System design", "Working with AI tools"],
    "phys": ["Strength training", "Bodyweight training", "Core strength", "Running", "Cycling", "Swimming",
             "HIIT", "Mobility and flexibility", "Yoga", "Posture", "Walking", "Sleep and recovery"],
    "lead": ["Leading a team", "Giving feedback", "Negotiation", "Conflict resolution", "Delegation", "Networking",
             "Running meetings", "Persuasion and influence", "Coaching others", "Hiring and interviewing",
             "Managing up", "Teamwork"],
    "fin": ["Logic and arguments", "Probability and statistics", "Estimation", "Decision making",
            "Cognitive biases", "Personal finance", "Corporate finance", "Investing", "Economics",
            "Reading data and charts", "Mental math", "Game theory"],
    "crea": ["Idea generation", "Design thinking", "Visual design", "Creative writing", "Product ideas",
             "Problem reframing", "Brainstorming", "Drawing and sketching", "Photography", "Music",
             "Humour", "Innovation strategy"],
}

# Fitness topics that aren't about strength reps use a timed, self-logged practice instead of the
# push-up/plank/squat log.
STRENGTH_TOPICS = {"Strength training", "Bodyweight training", "Core strength"}

MAX_WEIGHT = 5        # tap a topic bubble to cycle its weight 1..5, then off
DEFAULT_WEIGHT = 3
MAX_OWN_TOPICS = 6    # topics a learner can add to one area
DEFAULT_TOPICS = {"comm": ["Clear writing", "Presentations"], "soft": ["Python", "Data analysis"],
                  "phys": ["Strength training", "Running"], "lead": ["Giving feedback", "Negotiation"],
                  "fin": ["Decision making", "Corporate finance"], "crea": ["Idea generation", "Product ideas"]}


def topic_kind(a: str, topic: str | None) -> str:
    """The exercise format for a topic: the area's own, except non-strength fitness topics."""
    kind = AREA[a]["kind"] if a in AREA else None
    if a == "phys" and topic and topic not in STRENGTH_TOPICS:
        return "practice"
    return kind


def next_weight(w: int) -> int:
    """Tapping a bubble: off -> 1 -> 2 ... -> 5 -> off."""
    return 0 if w >= MAX_WEIGHT else w + 1


def pick_topic(weights: dict, counts: dict):
    """The topic furthest behind its share: over time each topic comes up in proportion to its weight."""
    live = {t: w for t, w in (weights or {}).items() if w > 0}
    if not live:
        return None
    counts = counts or {}
    return min(live, key=lambda t: ((counts.get(t, 0) + 1) / live[t], counts.get(t, 0)))


# offset: how many points above (+) or below (-) the learner's level tasks are pitched.
INTENSITY = {
    "light": {"label": "Light", "minutes": 15, "offset": -5, "goal": 40,
              "desc": "About 15 minutes a day. Tasks are pitched 5 points below your level."},
    "standard": {"label": "Standard", "minutes": 30, "offset": 5, "goal": 80,
                 "desc": "About 30 minutes a day. Tasks are pitched 5 points above your level."},
    "intense": {"label": "Intense", "minutes": 60, "offset": 12, "goal": 130,
                "desc": "About 60 minutes a day. Tasks are pitched 12 points above your level."},
}

MIN_AREAS = 3      # areas a learner trains, core and own together
MIN_CORE = 3       # core areas needed for a role-model type and role-model matching
MAX_CUSTOM = 4     # areas a learner can add themselves

# Exercise formats a learner can choose for an area they add. Each maps to an
# exercise the app already knows how to show and grade, plus a self-logged practice.
CUSTOM_KINDS = {
    "quiz": {"label": "Quiz", "method": "Adaptive quiz",
             "desc": "Three multiple-choice questions a day. Suits knowledge: a language's grammar, history, music theory."},
    "comm": {"label": "Written answer", "method": "Rubric-graded writing",
             "desc": "Explain something within a word limit; graded on clarity, structure, concision and accuracy."},
    "lead": {"label": "Scenario", "method": "Situational judgment test",
             "desc": "Choose the best response to a realistic situation. Suits people skills: negotiation, sales, parenting."},
    "crea": {"label": "Idea round", "method": "Timed idea round",
             "desc": "List as many ideas as you can in two minutes; scored on number, originality and variety."},
    "practice": {"label": "Practice log", "method": "Self-logged practice",
                 "desc": "One specific drill with a time target; you log the minutes and rate how it went. "
                         "Suits hands-on skills: an instrument, a sport, drawing."},
}

CUSTOM_COLORS = ["#0E7C86", "#8A6D1F", "#3D5A99", "#9C4A1A", "#5B6B2F", "#7A3E65"]


def _slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:24]


def custom_key(name: str, taken) -> str:
    """A stable key for an area the learner adds, e.g. x-japanese; names in other scripts get a short hash."""
    base = "x-" + (_slug(name) or hashlib.sha1(name.encode()).hexdigest()[:8])
    key, i = base, 2
    while key in taken:
        key, i = f"{base}-{i}", i + 1
    return key


def clean_name(name: str) -> str:
    """Area names go into prompts and JSON templates, so drop quotes and brackets and cap the length."""
    return " ".join(re.sub(r"[\"{}\[\]<>\\]", "", name or "").split())[:28]


def make_custom_area(name: str, focus: str, kind: str, index: int, day: int) -> dict:
    name = clean_name(name)
    return {"name": name, "short": name if len(name) <= 16 else name[:15] + "…",
            "code": (_slug(name).replace("-", "")[:3] or name[:2]).upper(),
            "agent": f"{name} coach", "method": CUSTOM_KINDS[kind]["method"], "kind": kind,
            "color": CUSTOM_COLORS[index % len(CUSTOM_COLORS)], "focus": " ".join((focus or "").split())[:160],
            "custom": True, "added_day": day}


def area_map(s: dict) -> dict:
    """Every area this learner can use: the six core areas plus the ones they added."""
    return {**AREA, **(s.get("custom_areas") or {})}


def all_keys(s: dict) -> list:
    return AREAS + [k for k in (s.get("custom_areas") or {}) if k not in AREA]


def ordered(s: dict, keys) -> list:
    """Core areas in their fixed order, then the learner's own areas in the order they were added."""
    keys = set(keys)
    return [k for k in all_keys(s) if k in keys]


def core_of(keys) -> list:
    return [k for k in keys if k in AREA]


def name_taken(s: dict, name: str, extra=()) -> bool:
    n = clean_name(name).lower()
    names = {v["name"].lower() for v in area_map(s).values()} | {v["short"].lower() for v in AREA.values()}
    return n in names or n in {x.lower() for x in extra}


def area_key_for(name: str, custom: dict | None = None):
    """Map a free-text area name from a model reply back to an area key.

    The learner's own areas are matched by exact name first, so an added area such as
    "Business communication" isn't mistaken for the core Communication area."""
    n = " ".join((name or "").split()).lower()
    custom = custom or {}
    for key, info in list(custom.items()) + list(AREA.items()):
        if n == info["name"].lower():
            return key
    for key, info in custom.items():
        if re.search(r"(?<!\w)" + re.escape(info["name"].lower()) + r"(?!\w)", n):
            return key
    stems = {"comm": ["communic"], "soft": ["technolog", "software"], "phys": ["fitness", "physical"],
             "lead": ["people", "leader"], "fin": ["reasoning", "financ"], "crea": ["creativ"]}
    for key, words in stems.items():
        if any(w in n for w in words):
            return key
    return None
