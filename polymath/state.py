"""Learner state: a plain dict so it can live in a Streamlit session, a JSON file or SQLite.

Shape:
  name, selected (area keys), intensity, streak, xp, xp_today,
  custom_areas: {key: area info} for areas the learner added (keys start with "x-")
  rated: area keys the learner has given a starting level
  history: [{"day": int, "s": {area: score}}]   last entry is today; every entry has every area
  log: [{"day", "domain", "text"}]
  plans: {area: plan}, plan_history: {area: [older plans]}
  done: {area: {"read": bool, "ex": result or None}}
  adjustments: {area: {"text", "day", "applied"}}
  council: report or None, puzzle: {...} or None, chats: {area: [{"role","text"}]}
"""

import copy
import random

from .areas import (REMOVED_AREAS, AREAS, CUSTOM_COLORS, DEFAULT_TOPICS, DEFAULT_WEIGHT, INTENSITY, MAX_WEIGHT, TOPICS, all_keys,
                    clean_name, custom_key, make_custom_area, ordered, pick_topic)
from . import lessons as lessons_mod
from .content import DEMO_LOG, SAMPLE_PLANS, custom_sample_plan
from .scoring import clamp, expected, round1, update

VERSION = 4   # 4: Fitness removed
START_SCORE = 50   # every area starts here: the middle of the 0-100 scale

DEMO_START = {"comm": 48, "soft": 36, "lead": 43, "fin": 57, "crea": 49}
DEMO_END = {"comm": 61, "soft": 47, "lead": 49, "fin": 70, "crea": 57}


def _base(name, selected, intensity):
    return {
        "version": VERSION, "name": name, "selected": list(selected), "intensity": intensity,
        "streak": 0, "xp": 0, "xp_today": 0, "history": [], "log": [],
        "plans": {a: copy.deepcopy(SAMPLE_PLANS[a]) for a in AREAS},
        "plan_history": {a: [] for a in AREAS},
        "done": {}, "adjustments": {}, "council": None, "puzzle": None, "chats": {},
        "people": [], "compare_with": None, "pinned": [], "custom_areas": {}, "rated": list(selected),
        "topics": {a: {t: DEFAULT_WEIGHT for t in DEFAULT_TOPICS[a]} for a in AREAS},
        "own_topics": {a: [] for a in AREAS}, "topic_counts": {a: {} for a in AREAS},
        "topic_scores": {a: {} for a in AREAS},
        "lessons": {},   # area: [{"title", "idea", "skill", "review", "day", "date"}], see lessons.py
        "demo": False,
    }


def new_learner(name: str, selected: list, intensity: str, ratings: dict | None = None, custom=None, topics=None,
                own_topics=None) -> dict:
    """A new learner. Every area starts at START_SCORE (the middle of the scale) and moves with graded work.

    selected: core area keys. ratings: optional starting scores by area, used by tests and imports.
    custom: [{"name", "focus", "kind", "rating"}] for areas a learner added in an earlier version."""
    ratings = ratings or {}
    s = _base(name, selected, intensity)
    s["history"] = [{"day": 1, "s": {a: float(ratings.get(a, START_SCORE)) for a in AREAS}}]
    s["rated"] = list(AREAS)
    for c in custom or []:
        add_custom_area(s, c["name"], c.get("focus", ""), c["kind"], c.get("rating", 50))
    for a, ws in (topics or {}).items():
        if a in AREAS:
            s["topics"][a] = {t: int(w) for t, w in ws.items() if int(w) > 0}
    for a, names in (own_topics or {}).items():
        if a in AREAS:
            s["own_topics"][a] = [clean_name(n) for n in names if clean_name(n)]
    return s


# ---------- topics inside an area

def topic_weights(s, a) -> dict:
    return s.get("topics", {}).get(a, {})


def topic_table(s, a):
    """Every topic in an area that is chosen or has been practised: weight, sessions, score and change."""
    ws = topic_weights(s, a)
    scores = s.get("topic_scores", {}).get(a, {})
    rows = []
    for t in list(ws) + [t for t in scores if t not in ws]:
        sc = scores.get(t)
        rows.append({"topic": t, "weight": ws.get(t, 0), "sessions": sc["sessions"] if sc else 0,
                     "score": round1(sc["score"]) if sc else None,
                     "change": round1(sc["score"] - sc["first"]) if sc else None})
    return sorted(rows, key=lambda r: (r["score"] is None, -(r["score"] or 0), -r["weight"]))


def move_custom_area_to_topic(s, key, area):
    """Turn an area added in an earlier version into a topic of one of the five areas, keeping its score."""
    info = s["custom_areas"].get(key)
    if not info or area not in AREAS:
        return None
    name = add_own_topic(s, area, info["name"])
    first = s["history"][0]["s"].get(key, score(s, key))
    sessions = sum(1 for l in s["log"] if l["domain"] == key)
    s.setdefault("topic_scores", {}).setdefault(area, {})[name] = {
        "score": score(s, key), "first": first, "sessions": sessions, "last_day": day(s)}
    remove_custom_area(s, key)
    return name


def set_topic_weight(s, a, topic, weight):
    """0 removes the topic from training; 1-5 sets how often it comes up relative to the others."""
    w = max(0, min(MAX_WEIGHT, int(weight)))
    ws = s["topics"].setdefault(a, {})
    if w:
        ws[topic] = w
    else:
        ws.pop(topic, None)


def add_own_topic(s, a, name, weight=DEFAULT_WEIGHT):
    name = clean_name(name)
    if not name:
        return None
    own = s["own_topics"].setdefault(a, [])
    if name.lower() not in {t.lower() for t in TOPICS.get(a, []) + own}:
        own.append(name)
    set_topic_weight(s, a, name, weight)
    return name


def next_topic(s, a):
    """Today's topic for an area, chosen so topics come up in proportion to their weights."""
    return pick_topic(topic_weights(s, a), s.get("topic_counts", {}).get(a, {}))


def add_custom_area(s: dict, name: str, focus: str, kind: str, rating: float) -> str:
    """Add an area the learner chose, select it, and give it a flat history at its starting level."""
    key = custom_key(name, set(all_keys(s)))
    used = {v["color"] for v in s["custom_areas"].values()}
    free = next((i for i, c in enumerate(CUSTOM_COLORS) if c not in used), len(used))
    info = make_custom_area(name, focus, kind, free, day(s) if s["history"] else 1)
    s["custom_areas"][key] = info
    v = float(clamp(rating, 0, 100))
    for h in s["history"]:
        h["s"][key] = v
    s["plans"][key] = custom_sample_plan(info)
    s["plan_history"][key] = []
    s["selected"] = ordered(s, s["selected"] + [key])
    s["rated"] = ordered(s, s.get("rated", []) + [key])
    return key


def remove_custom_area(s: dict, key: str):
    """Delete an area the learner added, with its scores, plans and log."""
    if key not in s["custom_areas"]:
        return
    del s["custom_areas"][key]
    for h in s["history"]:
        h["s"].pop(key, None)
    for k in ("plans", "plan_history", "done", "adjustments", "chats"):
        s[k].pop(key, None)
    s["selected"] = [a for a in s["selected"] if a != key]
    s["rated"] = [a for a in s.get("rated", []) if a != key]
    s["log"] = [l for l in s["log"] if l["domain"] != key]
    if s.get("puzzle") and s["puzzle"].get("area") == key:
        s["puzzle"] = None


def set_start_level(s: dict, a: str, rating: float):
    """Set the starting level of an area that was never rated. Its history was a placeholder, so it is replaced."""
    v = float(clamp(rating, 0, 100))
    for h in s["history"]:
        h["s"][a] = v
    s["rated"] = ordered(s, s.get("rated", []) + [a])


def demo_learner() -> dict:
    """30 simulated days from fixed start and end scores with small daily noise (seed 1710)."""
    rng = random.Random(1710)
    s = _base("Demo learner", list(AREAS), "standard")
    s.update(streak=30, xp=2140, demo=True, log=copy.deepcopy(DEMO_LOG), rated=list(AREAS))
    for d in range(1, 31):
        t = (d - 1) / 29
        e = 1 - (1 - t) ** 1.5
        scores = {}
        for a in AREAS:
            v = DEMO_START[a] + (DEMO_END[a] - DEMO_START[a]) * e
            if 1 < d < 30:
                v += (rng.random() - 0.5) * 3
            scores[a] = round1(v)
        s["history"].append({"day": d, "s": scores})
    s["history"].append({"day": 31, "s": dict(s["history"][-1]["s"])})
    # Example topic scores: the first topic a little ahead of its area, the second a little behind.
    for i, a in enumerate(AREAS):
        for j, (t, off, n) in enumerate(zip(DEFAULT_TOPICS[a], (3.5, -4.0), (9, 6))):
            first = DEMO_START[a] + (2.0 if j == 0 else -1.0)
            s["topic_scores"][a][t] = {"score": round1(score(s, a) + off), "first": round1(first),
                                       "sessions": n, "last_day": 30 - i % 3}
            s["topic_counts"][a][t] = n
    return s


def today(s):
    return s["history"][-1]


def day(s):
    return today(s)["day"]


def score(s, a):
    return today(s)["s"][a]


def first_score(s, a):
    return s["history"][0]["s"][a]


def days_ago(s, a, n):
    return s["history"][max(0, len(s["history"]) - 1 - n)]["s"][a]


def done(s, a):
    return s["done"].setdefault(a, {"read": False, "ex": None})


def recent_notes(s, a, n=3):
    return [f"Day {l['day']}: {l['text']}" for l in s["log"] if l["domain"] == a][-n:]


def add_xp(s, n):
    s["xp"] += n
    s["xp_today"] += n


MASTERY = 95        # a score this high marks the area mastered and moves it up a level
LEVEL_START = 50    # where the score restarts on the new, harder level
EXTRA_WEIGHT = 0.5  # each extra graded task in an area on the same day counts half as much as the one before


def level(s, a) -> int:
    return (s.get("levels") or {}).get(a, 1)


def rating(s, a, v=None) -> float:
    """A level-adjusted score on the 0-100 scale used for comparisons: level k at score x is x + 50(k-1),
    capped at 100. A mastered area therefore counts as 100 next to role models."""
    v = score(s, a) if v is None else v
    return min(100.0, v + (LEVEL_START * (level(s, a) - 1) if a in AREAS else 0))


def ratings(s) -> dict:
    return {a: rating(s, a, v) for a, v in today(s)["s"].items()}


def scored_count(s, a) -> int:
    t = s.get("scored_today") or {}
    return t.get("counts", {}).get(a, 0) if t.get("day") == day(s) else 0


def counts_today(s, a) -> bool:
    """True if the next graded task in area a is the first today, so it counts in full."""
    return scored_count(s, a) == 0


def task_weight(s, a) -> float:
    return EXTRA_WEIGHT ** scored_count(s, a)


def apply_activity(s, a, performance, text, xp, daily_slot=True):
    """Score a finished exercise. performance is 0-100. Returns the score change.

    The first graded task in an area each day counts in full; each extra one counts half as much as the one
    before, so extra practice helps without letting regenerated tasks grind the score up. daily_slot=False is
    for the daily game: it is one a day on its own, so it always counts in full and doesn't affect the others.
    s["last_event"] keeps the details for the score message."""
    weight = task_weight(s, a) if daily_slot else 1.0
    if daily_slot:
        t = s.get("scored_today") or {}
        if t.get("day") != day(s):
            t = {"day": day(s), "counts": {}}
        t["counts"][a] = t["counts"].get(a, 0) + 1
        s["scored_today"] = t
    offset = INTENSITY[s["intensity"]]["offset"]
    before = score(s, a)
    new, delta = update(before, performance, offset, weight)
    mastered = None
    if a in AREAS and new >= MASTERY:
        mastered = level(s, a)
        s.setdefault("levels", {})[a] = mastered + 1
        s.setdefault("mastered", {}).setdefault(a, []).append({"day": day(s), "level": mastered})
        new = float(LEVEL_START)
    today(s)["s"][a] = new
    topic = (s["plans"].get(a) or {}).get("topic")
    if topic and a in AREAS:
        # A topic has its own score, starting from the area's score the first time it is practised.
        ts = s.setdefault("topic_scores", {}).setdefault(a, {}).setdefault(
            topic, {"score": before, "first": before, "sessions": 0, "last_day": day(s)})
        ts["score"], _ = update(ts["score"], performance, offset, weight)
        ts["sessions"] += 1
        ts["last_day"] = day(s)
    note = f" ×{weight:g}" if weight < 1 else ""
    s["log"].append({"day": day(s), "domain": a, "text": f"{text} ({delta:+.1f}{note})"})
    if mastered:
        s["log"].append({"day": day(s), "domain": a, "text": f"Mastered level {mastered}; now on level {mastered + 1}"})
    add_xp(s, xp)
    s["last_event"] = {"area": a, "delta": delta, "before": before, "new": new, "performance": performance,
                       "expected": round(expected(offset) * 100), "weight": weight, "mastered": mastered,
                       "intensity": s["intensity"]}
    return delta


def why_text(ev: dict) -> str:
    """One line on why a score moved, for the message after a task."""
    if ev.get("mastered"):
        return (f"You reached {MASTERY}, so this area is mastered at level {ev['mastered']}. It moves to level "
                f"{ev['mastered'] + 1}, with harder tasks, starting at {LEVEL_START}.")
    perf, exp = round(ev["performance"]), ev["expected"]
    base = (f"You scored {perf}% where {exp}% is expected at {ev['intensity']} intensity"
            + (", so the score rose." if perf > exp else ", so the score dropped." if perf < exp else "."))
    if ev["delta"] == 0 and perf != exp:
        base = f"You scored {perf}% where {exp}% is expected, but the change is too small to show at this level."
    if ev["weight"] < 1:
        base += f" Extra practice today counts at {ev['weight']:g}× weight."
    elif ev["delta"] > 0 and ev["before"] >= 80:
        base += " Gains shrink near the top."
    return base


# ---------------------------------------------------------------- review of mistakes
REVIEW_DAYS = (1, 3, 7)   # a missed question comes back this many days after it was missed
MAX_REVIEW = 5            # at most this many review questions a day


def add_mistake(s, a, q, source):
    """Save a question the learner got wrong. q: {"q", "options", "answer", "why"}."""
    items = s.setdefault("mistakes", [])
    if any(m["q"] == q["q"] and not m["done"] for m in items):
        return
    items.append({"id": f"{day(s)}-{len(items)}", "area": a, "q": q["q"], "options": list(q["options"]),
                  "answer": q["answer"], "why": q.get("why", ""), "source": source, "missed": day(s),
                  "due": day(s) + REVIEW_DAYS[0], "stage": 0, "done": False})
    s["mistakes"] = [m for m in items if not m["done"]][-60:] + [m for m in items if m["done"]][-40:]


def due_mistakes(s):
    return [m for m in s.get("mistakes", []) if not m["done"] and m["due"] <= day(s)][:MAX_REVIEW]


def review_answer(s, m, correct: bool):
    """Right: the question comes back at the next interval (1, then 3, then 7 days after it was missed), then
    retires. Wrong: the clock restarts from today."""
    m["last"] = day(s)
    if correct:
        m["stage"] += 1
        if m["stage"] >= len(REVIEW_DAYS):
            m["done"] = True
        else:
            m["due"] = m["missed"] + REVIEW_DAYS[m["stage"]]
    else:
        m.update(missed=day(s), stage=0, due=day(s) + REVIEW_DAYS[0])


def starter_plan(s, a):
    """The built-in sample tasks for an area, used when there is no AI key."""
    if a in SAMPLE_PLANS:
        return SAMPLE_PLANS[a]
    return custom_sample_plan(s["custom_areas"][a])


def set_plan(s, a, plan):
    """Replace an area's plan, keeping the old one for before/after comparison."""
    old = s["plans"].get(a)
    if old:
        s["plan_history"].setdefault(a, []).append({"day": day(s), "plan": old})
        s["plan_history"][a] = s["plan_history"][a][-10:]
    s["plans"][a] = plan
    s.setdefault("plan_day", {})[a] = day(s)
    lessons_mod.record(s, a, plan, day(s))
    if plan.get("topic"):
        counts = s.setdefault("topic_counts", {}).setdefault(a, {})
        counts[plan["topic"]] = counts.get(plan["topic"], 0) + 1
    s["done"][a] = {"read": False, "ex": None}
    s["chats"].pop(a, None)
    adj = s["adjustments"].get(a)
    if adj and not adj.get("applied") and plan.get("applied_adjustment"):
        adj["applied"] = True
        adj["applied_day"] = day(s)


def close_day(s):
    did = s["xp_today"] > 0
    s["streak"] = s["streak"] + 1 if did else 0
    s["history"].append({"day": day(s) + 1, "s": dict(today(s)["s"])})
    s["xp_today"] = 0
    s["done"] = {}
    s["chats"] = {}
    s["puzzle"] = None
    return did


def drop_removed_areas(s):
    """Remove areas the app no longer has (Fitness) from a saved learner."""
    for a in REMOVED_AREAS:
        for k in ("plans", "plan_history", "done", "adjustments", "chats", "topics", "own_topics",
                  "topic_counts", "topic_scores"):
            if isinstance(s.get(k), dict):
                s[k].pop(a, None)
        for k in ("selected", "rated"):
            if isinstance(s.get(k), list):
                s[k] = [x for x in s[k] if x != a]
        for h in s.get("history") or []:
            h.get("s", {}).pop(a, None)
        s["log"] = [e for e in s.get("log") or [] if e.get("domain") != a]
        if isinstance(s.get("council"), dict):
            for k in ("memos", "adjustments"):
                if isinstance(s["council"].get(k), dict):
                    s["council"][k].pop(a, None)
            if isinstance(s["council"].get("replies"), list):
                s["council"]["replies"] = [r for r in s["council"]["replies"]
                                           if a not in (r.get("from"), r.get("to"))]


def ensure_shape(s):
    """Fill keys missing from older saved files and repair anything a hand-edited file could break."""
    drop_removed_areas(s)
    if "lessons" not in s and s.get("history"):
        lessons_mod.backfill(s)
    if "rated" not in s:
        s["rated"] = list(AREAS) + list(s.get("custom_areas") or {})  # files before version 3 rated every area
    base = _base(s.get("name", "Learner"), s.get("selected", AREAS[:3]), s.get("intensity", "standard"))
    for k, v in base.items():
        s.setdefault(k, v)
    for a in AREAS:
        s["plans"].setdefault(a, copy.deepcopy(SAMPLE_PLANS[a]))
    for k, info in s["custom_areas"].items():
        s["plans"].setdefault(k, custom_sample_plan(info))
    keys = all_keys(s)
    for h in s["history"]:
        for a in keys:
            h["s"].setdefault(a, 50.0)
    s["selected"] = ordered(s, [a for a in s["selected"] if a in keys])
    s["version"] = VERSION
    return s
