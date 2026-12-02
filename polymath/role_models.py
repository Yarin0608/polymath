"""Role-model types.

Sixteen types in four families. A learner's type comes from the shape of their
scores, not the level: the two strongest areas decide the type, and a profile
whose scores sit close together is a Polymath. Every type lists historical role
models whose hand-set profiles produce that same type (checked in tests).

Profiles of historical figures are archetypes set by hand for this app, not
measurements. Scores run 0-100 on the six areas: Communication, Technology,
Fitness, People, Reasoning and Creativity.
"""

from .areas import AREA, AREAS, COMPARE_AREAS
from .scoring import pearson, stdev, mean

POLYMATH_SPREAD = 12  # max - min at or below this -> Polymath
TREND_STEP = 1.0      # average 7-day change that counts as rising or slipping

FAMILIES = {
    "builders": {"name": "Builders", "motto": "Make things work",
                 "desc": "Technology is one of their two strongest areas. They think in systems and prefer to build.",
                 "color": "#2A68B8"},
    "stewards": {"name": "Stewards", "motto": "Make resources count",
                 "desc": "Reasoning is one of their two strongest areas. They analyse, plan and allocate, and keep things sustainable.",
                 "color": "#1C8A60"},
    "voices": {"name": "Voices", "motto": "Move people",
               "desc": "Communication or People leads, paired with a people or creative strength.",
               "color": "#B26A12"},
    "pathfinders": {"name": "Pathfinders", "motto": "Go where others haven't",
                    "desc": "Fitness and physical drive, or breadth, set them apart. They learn by going out and trying.",
                    "color": "#B23A70"},
}

# pair: the two strongest areas (order does not matter). The Polymath has no pair.
TYPES = [
    {"id": "inventor", "family": "builders", "name": "The Inventor", "pair": ("soft", "crea"),
     "tagline": "Turns new ideas into working machines.",
     "desc": "Inventors pair technical skill with original thinking. They are happiest building something "
             "that did not exist before, and least patient with routine.",
     "strengths": ["Original solutions", "Technical depth", "Rapid prototyping"],
     "watch": "Ideas can stay unexplained or unfinished; practise explaining them."},
    {"id": "quant", "family": "builders", "name": "The Quant", "pair": ("soft", "fin"),
     "tagline": "Models the world in numbers and code.",
     "desc": "Quants combine programming with quantitative reasoning. They trust data, build models to test "
             "decisions, and spot errors others miss.",
     "strengths": ["Quantitative modelling", "Precision", "Systems thinking"],
     "watch": "Models can outrun the story; explain the 'so what' in plain words."},
    {"id": "translator", "family": "builders", "name": "The Translator", "pair": ("soft", "comm"),
     "tagline": "Explains technology so others can use it.",
     "desc": "Translators understand how systems work and can make others understand too. Teams rely on "
             "them to connect engineers with everyone else.",
     "strengths": ["Clear technical writing", "Teaching", "Bridging teams"],
     "watch": "Explaining can crowd out building; protect time for deep work."},
    {"id": "chief_engineer", "family": "builders", "name": "The Chief Engineer", "pair": ("soft", "lead"),
     "tagline": "Leads teams that build hard things.",
     "desc": "Chief Engineers combine technical judgment with the ability to organise people around it. "
             "They are trusted to make the call when a design must ship.",
     "strengths": ["Technical judgment", "Delegation", "Delivery under pressure"],
     "watch": "Can underweight cost; check the numbers before scaling."},

    {"id": "operator", "family": "stewards", "name": "The Operator", "pair": ("fin", "lead"),
     "tagline": "Runs organisations on numbers and discipline.",
     "desc": "Operators set targets, track costs and hold teams to them. They turn messy organisations "
             "into reliable ones.",
     "strengths": ["Cost discipline", "Clear accountability", "Execution"],
     "watch": "Efficiency can squeeze out new ideas; leave room for experiments."},
    {"id": "merchant", "family": "stewards", "name": "The Merchant", "pair": ("fin", "comm"),
     "tagline": "Sells ideas and makes them pay.",
     "desc": "Merchants reason clearly about value and can persuade others of it. They negotiate, pitch and explain "
             "the economics behind a decision.",
     "strengths": ["Persuasion", "Commercial sense", "Negotiation"],
     "watch": "Persuasion can outpace substance; keep technical depth growing."},
    {"id": "venturer", "family": "stewards", "name": "The Venturer", "pair": ("fin", "crea"),
     "tagline": "Finds the business inside a new idea.",
     "desc": "Venturers combine imagination with sharp reasoning about what will work and pay. They start things, test them "
             "cheaply, and back the ones that work.",
     "strengths": ["Spotting opportunities", "Resourcefulness", "Comfort with risk"],
     "watch": "New ventures need steady operators; build or borrow leadership."},
    {"id": "quartermaster", "family": "stewards", "name": "The Quartermaster", "pair": ("fin", "phys"),
     "tagline": "Keeps the mission supplied and on budget.",
     "desc": "Quartermasters combine stamina with careful planning and reasoning about resources. They make sure people have "
             "what they need, when they need it, at a cost that lasts.",
     "strengths": ["Logistics", "Endurance", "Contingency planning"],
     "watch": "Support roles can hide your ideas; speak up in planning."},

    {"id": "orator", "family": "voices", "name": "The Orator", "pair": ("lead", "comm"),
     "tagline": "Leads with words people remember.",
     "desc": "Orators set direction and explain it so that others want to follow. Their strength is turning "
             "a decision into a shared purpose.",
     "strengths": ["Public speaking", "Building coalitions", "Clarity of purpose"],
     "watch": "Words need numbers behind them; check the analysis."},
    {"id": "storyteller", "family": "voices", "name": "The Storyteller", "pair": ("comm", "crea"),
     "tagline": "Turns original ideas into words that stick.",
     "desc": "Storytellers notice what others miss and put it into memorable language. They teach, write "
             "and question better than they manage.",
     "strengths": ["Writing", "Original framing", "Asking good questions"],
     "watch": "Ideas can stay on the page; practise leading or building them."},
    {"id": "visionary", "family": "voices", "name": "The Visionary", "pair": ("lead", "crea"),
     "tagline": "Imagines the future and rallies a team to build it.",
     "desc": "Visionaries pair creative ambition with the will to lead. They set bold goals and push teams "
             "past what seemed possible.",
     "strengths": ["Bold goals", "Taste", "Mobilising teams"],
     "watch": "Vision can outrun budgets; partner with an Operator or a Quant."},
    {"id": "coach", "family": "voices", "name": "The Coach", "pair": ("comm", "phys"),
     "tagline": "Builds people through practice and feedback.",
     "desc": "Coaches combine physical discipline with clear instruction. They break skills into drills and "
             "keep people improving week after week.",
     "strengths": ["Teaching by doing", "Motivation", "Routine"],
     "watch": "Practice needs strategy; widen your analytical range."},

    {"id": "commander", "family": "pathfinders", "name": "The Commander", "pair": ("lead", "phys"),
     "tagline": "Leads from the front when conditions are hard.",
     "desc": "Commanders combine physical resilience with decisive leadership. They are at their best in a "
             "crisis, when a team needs calm direction.",
     "strengths": ["Decisiveness", "Resilience", "Crisis leadership"],
     "watch": "Command habits can silence dissent; invite ideas before deciding."},
    {"id": "field_engineer", "family": "pathfinders", "name": "The Field Engineer", "pair": ("soft", "phys"),
     "tagline": "Solves technical problems hands-on, in the real world.",
     "desc": "Field Engineers learn by building and testing, often in tough conditions. They trust "
             "experiments over theory.",
     "strengths": ["Hands-on problem solving", "Persistence", "Testing"],
     "watch": "Results can go unrecorded; write up what you learn."},
    {"id": "trailblazer", "family": "pathfinders", "name": "The Trailblazer", "pair": ("phys", "crea"),
     "tagline": "Goes first, then shows others the way.",
     "desc": "Trailblazers combine physical courage with imagination. They seek out new territory and turn "
             "the journey into something others can follow.",
     "strengths": ["Courage", "Curiosity", "Improvisation"],
     "watch": "Exploration needs planning; build your reasoning and money sense."},
    {"id": "polymath", "family": "pathfinders", "name": "The Polymath", "pair": None,
     "tagline": "Keeps many strengths in balance.",
     "desc": "Polymaths have no single dominant strength; their scores sit close together. They connect "
             "fields that specialists keep apart.",
     "strengths": ["Range", "Connecting fields", "Adaptability"],
     "watch": "Breadth can delay mastery; pick one area to push this month."},
]
TYPE = {t["id"]: t for t in TYPES}

# Historical role models (all deceased). v = hand-set profile over the six areas.
FIGURES = [
    {"name": "Ada Lovelace", "years": "1815–1852", "type": "inventor",
     "v": {"comm": 60, "soft": 95, "phys": 20, "lead": 30, "fin": 84, "crea": 85},
     "why": "Published the first algorithm written for a machine and saw computers as more than calculators."},
    {"name": "Nikola Tesla", "years": "1856–1943", "type": "inventor",
     "v": {"comm": 45, "soft": 90, "phys": 35, "lead": 30, "fin": 75, "crea": 95},
     "why": "Designed alternating-current motors and systems, often working ideas out in his head first."},
    {"name": "Leonardo da Vinci", "years": "1452–1519", "type": "inventor",
     "v": {"comm": 45, "soft": 85, "phys": 55, "lead": 30, "fin": 70, "crea": 100},
     "why": "Engineer and painter whose notebooks are full of machines; left many commissions unfinished."},
    {"name": "Albert Einstein", "years": "1879–1955", "type": "inventor",
     "v": {"comm": 65, "soft": 70, "phys": 30, "lead": 35, "fin": 70, "crea": 98},
     "why": "Reasoned through thought experiments and spent seven years reviewing technical patents."},
    {"name": "Charles Babbage", "years": "1791–1871", "type": "quant",
     "v": {"comm": 50, "soft": 92, "phys": 25, "lead": 35, "fin": 92, "crea": 70},
     "why": "Designed mechanical computers and wrote an economic study of manufacturing costs."},
    {"name": "John von Neumann", "years": "1903–1957", "type": "quant",
     "v": {"comm": 60, "soft": 97, "phys": 20, "lead": 50, "fin": 98, "crea": 80},
     "why": "Shaped modern computer architecture and co-founded game theory, the economics of strategy."},
    {"name": "Grace Hopper", "years": "1906–1992", "type": "translator",
     "v": {"comm": 88, "soft": 92, "phys": 35, "lead": 70, "fin": 82, "crea": 70},
     "why": "Built early compilers so programs could be written in English-like words, and explained computing vividly."},
    {"name": "Richard Feynman", "years": "1918–1988", "type": "translator",
     "v": {"comm": 92, "soft": 85, "phys": 45, "lead": 45, "fin": 85, "crea": 80},
     "why": "Ran a computing group at Los Alamos and became famous for explaining physics plainly."},
    {"name": "Isambard Kingdom Brunel", "years": "1806–1859", "type": "chief_engineer",
     "v": {"comm": 60, "soft": 90, "phys": 55, "lead": 88, "fin": 78, "crea": 75},
     "why": "Led the building of the Great Western Railway and the largest iron steamships of his time."},
    {"name": "Robert Noyce", "years": "1927–1990", "type": "chief_engineer",
     "v": {"comm": 65, "soft": 90, "phys": 40, "lead": 85, "fin": 78, "crea": 75},
     "why": "Co-invented the integrated circuit and co-founded Intel with an open management style."},
    {"name": "Andrew Carnegie", "years": "1835–1919", "type": "operator",
     "v": {"comm": 70, "soft": 45, "phys": 30, "lead": 85, "fin": 95, "crea": 50},
     "why": "Built a steel business on strict cost accounting and early adoption of new processes."},
    {"name": "Alfred P. Sloan", "years": "1875–1966", "type": "operator",
     "v": {"comm": 60, "soft": 50, "phys": 25, "lead": 92, "fin": 90, "crea": 45},
     "why": "Organised General Motors into divisions managed against financial targets."},
    {"name": "Benjamin Franklin", "years": "1706–1790", "type": "merchant",
     "v": {"comm": 90, "soft": 75, "phys": 50, "lead": 78, "fin": 88, "crea": 80},
     "why": "Printer, writer and diplomat who backed partner print shops across the colonies."},
    {"name": "Adam Smith", "years": "1723–1790", "type": "merchant",
     "v": {"comm": 85, "soft": 30, "phys": 25, "lead": 35, "fin": 95, "crea": 70},
     "why": "Lectured on rhetoric before writing The Wealth of Nations."},
    {"name": "Josiah Wedgwood", "years": "1730–1795", "type": "venturer",
     "v": {"comm": 70, "soft": 55, "phys": 35, "lead": 65, "fin": 88, "crea": 90},
     "why": "Developed new pottery glazes and pioneered cost accounting and catalogue marketing."},
    {"name": "Madam C. J. Walker", "years": "1867–1919", "type": "venturer",
     "v": {"comm": 78, "soft": 25, "phys": 40, "lead": 70, "fin": 85, "crea": 82},
     "why": "Created a hair-care product line and built a national network of sales agents."},
    {"name": "Nathanael Greene", "years": "1742–1786", "type": "quartermaster",
     "v": {"comm": 55, "soft": 30, "phys": 80, "lead": 75, "fin": 85, "crea": 45},
     "why": "Served as Quartermaster General of the Continental Army, keeping troops supplied."},
    {"name": "Montgomery C. Meigs", "years": "1816–1892", "type": "quartermaster",
     "v": {"comm": 50, "soft": 55, "phys": 70, "lead": 65, "fin": 88, "crea": 40},
     "why": "Ran Union Army supply as Quartermaster General during the American Civil War."},
    {"name": "Abraham Lincoln", "years": "1809–1865", "type": "orator",
     "v": {"comm": 95, "soft": 20, "phys": 70, "lead": 92, "fin": 78, "crea": 65},
     "why": "Led the Union through the Civil War with short, carefully written speeches."},
    {"name": "Frederick Douglass", "years": "1818–1895", "type": "orator",
     "v": {"comm": 97, "soft": 15, "phys": 65, "lead": 88, "fin": 68, "crea": 70},
     "why": "Escaped slavery and became one of the most influential orators and abolitionist leaders."},
    {"name": "Mark Twain", "years": "1835–1910", "type": "storyteller",
     "v": {"comm": 95, "soft": 30, "phys": 45, "lead": 40, "fin": 60, "crea": 92},
     "why": "Wrote and lectured with a humour that made hard subjects readable."},
    {"name": "Socrates", "years": "c. 470–399 BC", "type": "storyteller",
     "v": {"comm": 95, "soft": 10, "phys": 60, "lead": 55, "fin": 79, "crea": 80},
     "why": "Taught by questioning, and served as a foot soldier in three campaigns."},
    {"name": "Walt Disney", "years": "1901–1966", "type": "visionary",
     "v": {"comm": 80, "soft": 55, "phys": 35, "lead": 88, "fin": 62, "crea": 95},
     "why": "Grew a cartoon studio into feature films and theme parks by leading large creative teams."},
    {"name": "Steve Jobs", "years": "1955–2011", "type": "visionary",
     "v": {"comm": 88, "soft": 70, "phys": 35, "lead": 90, "fin": 68, "crea": 92},
     "why": "Led product teams to combine design and technology in consumer devices."},
    {"name": "John Wooden", "years": "1910–2010", "type": "coach",
     "v": {"comm": 90, "soft": 15, "phys": 85, "lead": 80, "fin": 60, "crea": 55},
     "why": "Coached UCLA basketball to ten national titles and taught a step-by-step 'Pyramid of Success'."},
    {"name": "Vince Lombardi", "years": "1913–1970", "type": "coach",
     "v": {"comm": 88, "soft": 15, "phys": 85, "lead": 82, "fin": 50, "crea": 45},
     "why": "Coached the Green Bay Packers to five championships through drill and clear standards."},
    {"name": "Zheng He", "years": "1371–1433", "type": "commander",
     "v": {"comm": 65, "soft": 60, "phys": 75, "lead": 95, "fin": 62, "crea": 45},
     "why": "Commanded seven Ming treasure voyages with fleets of hundreds of ships."},
    {"name": "Ernest Shackleton", "years": "1874–1922", "type": "commander",
     "v": {"comm": 80, "soft": 40, "phys": 92, "lead": 97, "fin": 58, "crea": 55},
     "why": "Brought all 28 men of the Endurance expedition home after their ship was crushed by ice."},
    {"name": "Marcus Aurelius", "years": "121–180", "type": "commander",
     "v": {"comm": 70, "soft": 20, "phys": 75, "lead": 95, "fin": 75, "crea": 40},
     "why": "Governed an empire through plague and war, and wrote the Meditations for himself."},
    {"name": "Wilbur and Orville Wright", "years": "1867–1912 / 1871–1948", "type": "field_engineer",
     "v": {"comm": 45, "soft": 90, "phys": 80, "lead": 40, "fin": 72, "crea": 75},
     "why": "Built and flew the first sustained powered aeroplane after hundreds of glider trials."},
    {"name": "George Stephenson", "years": "1781–1848", "type": "field_engineer",
     "v": {"comm": 40, "soft": 85, "phys": 85, "lead": 60, "fin": 58, "crea": 70},
     "why": "Began as a colliery worker and built locomotives for the first public steam railways."},
    {"name": "Amelia Earhart", "years": "1897–1937", "type": "trailblazer",
     "v": {"comm": 75, "soft": 45, "phys": 88, "lead": 55, "fin": 52, "crea": 80},
     "why": "First woman to fly solo across the Atlantic, and a public advocate for women in aviation."},
    {"name": "Jacques Cousteau", "years": "1910–1997", "type": "trailblazer",
     "v": {"comm": 78, "soft": 60, "phys": 88, "lead": 60, "fin": 62, "crea": 85},
     "why": "Co-developed the Aqua-Lung, then explored and filmed the oceans."},
    {"name": "Ibn Sina (Avicenna)", "years": "980–1037", "type": "polymath",
     "v": {"comm": 72, "soft": 70, "phys": 64, "lead": 68, "fin": 74, "crea": 74},
     "why": "Physician, philosopher and administrator whose medical encyclopaedia was taught for centuries."},
    {"name": "Hildegard of Bingen", "years": "1098–1179", "type": "polymath",
     "v": {"comm": 74, "soft": 62, "phys": 62, "lead": 70, "fin": 66, "crea": 74},
     "why": "Abbess who composed music, wrote on medicine and natural history, and advised rulers."},
]


def type_id_for(scores: dict, areas: list) -> str:
    """Type from the two strongest of the given areas, or Polymath if scores sit close together."""
    vals = [scores[a] for a in areas]
    if max(vals) - min(vals) <= POLYMATH_SPREAD:
        return "polymath"
    order = sorted(areas, key=lambda a: (-scores[a], AREAS.index(a)))
    top = set(order[:2])
    for t in TYPES:
        if t["pair"] and set(t["pair"]) == top:
            return t["id"]
    return "polymath"


def code_for(type_id: str) -> str:
    t = TYPE[type_id]
    if not t["pair"]:
        return "ALL"
    a, b = sorted(t["pair"], key=AREAS.index)
    return f"{AREA[a]['code']}·{AREA[b]['code']}"


def trajectory(history: list, areas: list, days: int = 7) -> dict:
    """Average change over the last `days` days: Rising, Steady or Slipping."""
    now = history[-1]["s"]
    then = history[max(0, len(history) - 1 - days)]["s"]
    change = mean([now[a] - then[a] for a in areas])
    if change >= TREND_STEP:
        return {"label": "Rising", "suffix": "R", "change": change}
    if change <= -TREND_STEP:
        return {"label": "Slipping", "suffix": "D", "change": change}
    return {"label": "Steady", "suffix": "S", "change": change}


def describe(scores: dict, areas: list, history: list | None = None) -> dict:
    """Everything the type page needs for one learner."""
    tid = type_id_for(scores, areas)
    t = TYPE[tid]
    order = sorted(areas, key=lambda a: (-scores[a], AREAS.index(a)))
    out = {
        "type": t, "family": FAMILIES[t["family"]], "code": code_for(tid),
        "order": order, "growth_edge": order[-1],
        "spread": max(scores[a] for a in areas) - min(scores[a] for a in areas),
        "role_models": [f for f in FIGURES if f["type"] == tid],
    }
    # Close call: third area within 3 points of the second means the type could flip.
    if tid != "polymath" and len(order) >= 3 and scores[order[1]] - scores[order[2]] <= 3:
        alt = type_id_for({**scores, order[1]: scores[order[2]] - 0.01, order[2]: scores[order[1]]}, areas)
        out["close_to"] = TYPE[alt] if alt != tid else None
    else:
        out["close_to"] = None
    if history:
        tr = trajectory(history, areas)
        out["trajectory"] = tr
        out["full_code"] = f"{out['code']}-{tr['suffix']}"
        first = history[0]["s"]
        out["first_type"] = TYPE[type_id_for(first, areas)]
    return out


def figure_matches(scores: dict, areas: list) -> list:
    """All role models ranked by shape similarity (Pearson r mapped to 0-100%)."""
    u = [scores[a] for a in areas]
    flat = stdev(u) < 0.5
    out = []
    for f in FIGURES:
        r = 0.0 if flat else pearson(u, [f["v"][a] for a in areas])
        out.append({**f, "r": r, "pct": round((r + 1) / 2 * 100)})
    return sorted(out, key=lambda m: -m["r"])


# ---------------------------------------------------------------- compare with a chosen person

def builtin_people():
    """Built-in role models in the same shape as researched people."""
    return [{"id": "b-" + f["name"].lower().replace(" ", "-"), "name": f["name"], "years": f["years"],
             "known_for": f["why"], "v": dict(f["v"]), "evidence": {}, "confidence": "archetype",
             "sources": [], "custom": False, "type": f["type"]} for f in FIGURES]


def rated_areas(person: dict) -> list:
    return [a for a in COMPARE_AREAS if person["v"].get(a) is not None]


def person_type(person: dict):
    """The person's type from the areas they could be rated on (needs at least 3)."""
    if person.get("type"):
        return TYPE[person["type"]]
    areas = rated_areas(person)
    if len(areas) < 3:
        return None
    return TYPE[type_id_for(person["v"], areas)]


def compare(user_scores: dict, person: dict, selected: list) -> dict:
    """How close a learner is to a person, on the areas both have: shape match and level gaps."""
    areas = [a for a in selected if a != "phys" and person["v"].get(a) is not None]
    out = {"areas": areas, "enough": len(areas) >= 3}
    if not out["enough"]:
        return out
    u = [user_scores[a] for a in areas]
    p = [person["v"][a] for a in areas]
    flat = stdev(u) < 0.5 or stdev(p) < 0.5
    r = 0.0 if flat else pearson(u, p)
    gaps = {a: round(person["v"][a] - user_scores[a], 1) for a in areas}
    out.update({
        "shape_pct": round((r + 1) / 2 * 100), "r": r,
        "avg_gap": round(mean([abs(g) for g in gaps.values()]), 1), "gaps": gaps,
        "closest": min(areas, key=lambda a: abs(gaps[a])),
        "biggest": max(areas, key=lambda a: gaps[a]),
        "ahead": [a for a in areas if gaps[a] < 0],
    })
    return out
