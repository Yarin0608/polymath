"""The daily game: a short visual exercise built from the day's readings, so it changes every day.

Four types, tried in a daily rotation; a type is skipped when today's readings don't give it enough to work with:

- sort:  drag each takeaway from today's readings to the coach who taught it
- order: drag the steps for applying one of today's ideas into the right order
- label: drag step labels onto the numbered boxes of a flow diagram
- chart: pick the chart whose shape matches one of today's ideas

Tiles are dragged, so an option that has been placed is no longer among the choices. The game earns XP and
moves one area's score in full, even if that area's task is already done (it doesn't use the area's daily task).
"""

import math
import random

from .areas import area_map

TYPES = ["sort", "order", "label", "chart"]
LABELS = {"sort": "Sort the takeaways", "order": "Put the steps in order", "label": "Label the diagram",
          "chart": "Match the chart"}
PATTERNS = {
    "rising": "Rises steadily", "falling": "Falls steadily", "diminishing": "Rises fast, then levels off",
    "exponential": "Slow, then shoots up", "cycle": "Goes up and down in cycles", "spike": "Flat with one sharp spike",
    "diverge": "Two lines pull apart", "plateau": "Climbs, then stays flat",
}
MAX_XP = 30


def _short(text: str, n: int = 90) -> str:
    text = " ".join((text or "").split())
    return text if len(text) <= n else text[: n - 1].rsplit(" ", 1)[0] + "…"


def _unique(texts: list) -> list:
    """Tiles are identified by their text, so make repeated texts distinct."""
    seen, out = {}, []
    for t in texts:
        seen[t] = seen.get(t, 0) + 1
        out.append(t if seen[t] == 1 else f"{t} ({seen[t]})")
    return out


def _sort(s, plans, rng, day):
    areas = [a for a in plans if (plans[a].get("reading") or {}).get("takeaway")]
    if len(areas) < 3:
        return None
    A = area_map(s)
    texts = _unique([_short(plans[a]["reading"]["takeaway"]) for a in areas])
    tiles = [{"text": t, "answer": A[a]["name"]} for t, a in zip(texts, areas)]
    rng.shuffle(tiles)
    credit = s["selected"][day % len(s["selected"])]
    return {"type": "sort", "title": "Which coach taught this?", "area": credit,
            "prompt": "Drag each takeaway from today's readings to the coach who taught it.",
            "tiles": tiles, "groups": [A[a]["name"] for a in areas]}


def _with_steps(plans, rng):
    cands = [a for a in plans if 3 <= len(plans[a].get("steps") or []) <= 6]
    return rng.choice(cands) if cands else None


def _order(s, plans, rng, day):
    a = _with_steps(plans, rng)
    if not a:
        return None
    steps = _unique([_short(x, 70) for x in plans[a]["steps"]])
    shuffled = steps[:]
    while shuffled == steps:
        rng.shuffle(shuffled)
    return {"type": "order", "title": plans[a]["reading"]["title"], "area": a, "steps": steps, "shuffled": shuffled,
            "prompt": f"From today's {area_map(s)[a]['name']} reading: drag the steps into the order you'd do them."}


def _label(s, plans, rng, day):
    a = _with_steps(plans, rng)
    if not a:
        return None
    steps = _unique([_short(x, 50) for x in plans[a]["steps"]])
    tiles = steps[:]
    while tiles == steps:
        rng.shuffle(tiles)
    return {"type": "label", "title": plans[a]["reading"]["title"], "area": a, "steps": steps, "tiles": tiles,
            "prompt": f"The diagram shows the flow from today's {area_map(s)[a]['name']} reading. Drag each label "
                      "onto its numbered box."}


def _chart(s, plans, rng, day):
    cands = [a for a in plans if (plans[a].get("chart") or {}).get("pattern") in PATTERNS]
    if not cands:
        return None
    a = rng.choice(cands)
    right = plans[a]["chart"]["pattern"]
    others = [p for p in PATTERNS if p != right]
    rng.shuffle(others)
    options = [right] + others[:3]
    rng.shuffle(options)
    return {"type": "chart", "title": plans[a]["reading"]["title"], "area": a, "options": options, "answer": right,
            "statement": plans[a]["chart"]["statement"],
            "prompt": "Which chart has the shape of this idea from today's reading?"}


BUILDERS = {"sort": _sort, "order": _order, "label": _label, "chart": _chart}


def build(s: dict, day: int):
    """Today's game, or None if the readings can't support any type. Rotates the starting type by day."""
    plans = {a: s["plans"][a] for a in s["selected"] if a in s["plans"]}
    rng = random.Random(f"{day}-" + "|".join(p["reading"]["title"] for p in plans.values()))
    for i in range(len(TYPES)):
        t = TYPES[(day + i) % len(TYPES)]
        g = BUILDERS[t](s, plans, rng, day)
        if g:
            return {"day": day, "result": None, **g}
    return None


def score(game: dict, answer) -> dict:
    """Grade an answer. answer: sort -> {group: [tile texts]}; order -> [step texts]; label -> {box number: [texts]};
    chart -> chosen pattern. Returns {"performance": 0-100, "right": n, "total": n, "marks": [...]}."""
    t = game["type"]
    if t == "sort":
        where = {x: g for g, xs in answer.items() for x in xs}
        marks = [{"text": x["text"], "ok": where.get(x["text"]) == x["answer"], "answer": x["answer"]}
                 for x in game["tiles"]]
    elif t == "order":
        marks = [{"text": x, "ok": i < len(answer) and answer[i] == x, "answer": f"step {i + 1}"}
                 for i, x in enumerate(game["steps"])]
    elif t == "label":
        marks = [{"text": x, "ok": answer.get(str(i + 1), []) == [x], "answer": f"box {i + 1}"}
                 for i, x in enumerate(game["steps"])]
    else:
        marks = [{"text": PATTERNS[game["answer"]], "ok": answer == game["answer"], "answer": PATTERNS[game["answer"]]}]
    right = sum(m["ok"] for m in marks)
    return {"performance": round(100 * right / len(marks)), "right": right, "total": len(marks), "marks": marks}


def xp_for(performance: float) -> int:
    return 10 + round((MAX_XP - 10) * performance / 100)


def pattern_series(pattern: str, n: int = 12):
    """Points for a small chart of a pattern: a list of (name, ys) series."""
    x = range(n)
    if pattern == "rising":
        return [("", [10 + 6 * i for i in x])]
    if pattern == "falling":
        return [("", [80 - 6 * i for i in x])]
    if pattern == "diminishing":
        return [("", [80 * (1 - math.exp(-i / 2.5)) for i in x])]
    if pattern == "exponential":
        return [("", [2 * math.exp(i / 3) for i in x])]
    if pattern == "cycle":
        return [("", [50 + 30 * math.sin(i / 1.6) for i in x])]
    if pattern == "spike":
        return [("", [20 if i != 7 else 90 for i in x])]
    if pattern == "diverge":
        return [("a", [30 + 5 * i for i in x]), ("b", [30 - 2 * i for i in x])]
    return [("", [min(70, 10 + 12 * i) for i in x])]   # plateau
