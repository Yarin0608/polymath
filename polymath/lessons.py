"""Lesson history and the four-week skill plan for each area, so coaches don't reteach the same idea.

Each area has seven skills taught in order, four lessons each: 28 lessons, about four weeks at one lesson a
day. After the last skill the cycle starts again at a harder level. Every real lesson (not the starter
samples) is recorded with its title, main idea, skill, app day and calendar date. Coaches see the last 30
days of lessons and are told to move on to the next idea in the current skill; a lesson that comes back on
purpose is marked "review" and must apply the idea in a harder exercise.
"""

import datetime
import difflib
import re

CURRICULUM = {
    "comm": ["Bottom line first", "Structure", "Audience", "Persuasion", "Giving feedback", "Storytelling",
             "Difficult conversations"],
    "soft": ["Core concepts", "Reading code", "Debugging", "Working with data", "Automation",
             "Systems and architecture", "Security and privacy"],
    "lead": ["Listening", "Giving feedback", "Delegation", "Running meetings", "Handling conflict", "Influence",
             "Coaching others"],
    "fin": ["Estimation", "Structured problem solving", "Ratios and growth", "Probability", "Logic and fallacies",
            "Decisions under uncertainty", "Unit economics"],
    "crea": ["Generating many ideas", "Working with constraints", "Analogies", "Reframing problems",
             "Combining ideas", "Prototyping", "Telling the story of an idea"],
}
LESSONS_PER_SKILL = 4
HISTORY_DAYS = 30

_STOP = set("""a an and are as at be by for from how in into is it its of on or that the this to use using with
your you why what when who which than then their them they our we can do does not more most""".split())


def lessons(s: dict, a: str) -> list:
    return s.setdefault("lessons", {}).setdefault(a, [])


def skill_for(s: dict, a: str) -> dict | None:
    """The skill the next lesson in area a should teach. None for areas without a curriculum."""
    plan = CURRICULUM.get(a)
    if not plan:
        return None
    n = sum(1 for x in lessons(s, a) if not x.get("review"))
    i = (n // LESSONS_PER_SKILL) % len(plan)
    return {"skill": plan[i], "index": i, "lesson": n % LESSONS_PER_SKILL + 1,
            "cycle": n // (LESSONS_PER_SKILL * len(plan)) + 1, "plan": plan}


def recent(s: dict, a: str, today_day: int, days: int = HISTORY_DAYS) -> list:
    return [x for x in lessons(s, a) if x.get("day", 0) > today_day - days]


def is_sample(plan: dict) -> bool:
    """Built-in sample and starter tasks aren't lessons a coach taught."""
    from .content import SAMPLE_PLANS
    title = (plan.get("reading") or {}).get("title")
    return bool(plan.get("starter") or plan.get("pending")
                or any(title == p["reading"]["title"] for p in SAMPLE_PLANS.values()))


def record(s: dict, a: str, plan: dict, today_day: int):
    """Add a plan's lesson to the area's history. Starter and placeholder plans aren't lessons."""
    if a not in CURRICULUM or is_sample(plan):
        return
    r = plan.get("reading") or {}
    if not r.get("title"):
        return
    lessons(s, a).append({"title": r["title"], "idea": r.get("summary", ""), "skill": plan.get("skill", ""),
                          "review": bool(plan.get("review")), "day": today_day,
                          "date": datetime.date.today().isoformat()})
    s["lessons"][a] = s["lessons"][a][-120:]


def backfill(s: dict):
    """Build a history for learners saved before lessons were recorded, from their past and current plans."""
    if s.get("lessons"):
        return
    s["lessons"] = {}
    for a in CURRICULUM:
        past = [(h.get("day", 0), h.get("plan") or {}) for h in (s.get("plan_history") or {}).get(a, [])]
        cur = (s.get("plans") or {}).get(a)
        if cur:
            past.append((s["history"][-1]["day"] if s.get("history") else 1, cur))
        for d, p in past:
            if not is_sample(p) and (p.get("reading") or {}).get("title"):
                lessons(s, a).append({"title": p["reading"]["title"], "idea": p["reading"].get("summary", ""),
                                      "skill": p.get("skill", ""), "review": bool(p.get("review")), "day": d,
                                      "date": ""})


def history_prompt(s: dict, a: str, today_day: int) -> str:
    """Prompt text: the curriculum position and the lessons already taught."""
    sk = skill_for(s, a)
    if not sk:
        return ""
    past = recent(s, a, today_day)
    lines = "\n".join(f"- Day {x['day']}: {x['title']}: {x['idea'][:160]}" for x in past[-30:]) or "- none yet"
    level = "" if sk["cycle"] == 1 else f" This is pass {sk['cycle']} through the plan, so teach at a harder level than before."
    return (
        f"\nFour-week plan for this area, one skill at a time, {LESSONS_PER_SKILL} lessons each: "
        + " → ".join(sk["plan"]) + "."
        f"\nToday is lesson {sk['lesson']} of {LESSONS_PER_SKILL} on \"{sk['skill']}\".{level} Teach one new idea "
        "within this skill."
        f"\nLessons this learner already had in the last {HISTORY_DAYS} days:\n{lines}\n"
        "Do not reteach any idea in that list, even under a new title. If you deliberately bring an earlier idea "
        'back because the learner needs it, set "review" to true, put the earlier title in "review_of", and make '
        "the exercise harder: apply the idea to a new, more demanding situation instead of recalling it.\n"
        'Add these fields to the JSON: "skill": the skill this lesson teaches, "review": true or false, '
        '"review_of": the earlier lesson title or an empty string.'
    )


def _words(text: str) -> set:
    out = set()
    for w in re.findall(r"[a-z0-9]+", (text or "").lower()):
        if w in _STOP or len(w) < 3:
            continue
        for suf in ("ing", "ed", "es", "s"):
            if w.endswith(suf) and len(w) - len(suf) >= 4:
                w = w[: -len(suf)]
                break
        out.add(w)
    return out


def _jaccard(x: set, y: set) -> float:
    return len(x & y) / len(x | y) if x and y else 0.0


def similarity(t1: str, i1: str, t2: str, i2: str) -> float:
    """0-1: how close two lessons are, from their titles and main ideas."""
    tj = _jaccard(_words(t1), _words(t2))
    seq = difflib.SequenceMatcher(None, (t1 or "").lower(), (t2 or "").lower()).ratio()
    ij = _jaccard(_words(i1), _words(i2))
    return max(tj, seq if seq >= 0.85 else 0.0, ij * 1.25, 0.55 * tj + 0.6 * ij)


TOO_CLOSE = 0.45


def find_repeat(s: dict, a: str, plan: dict, today_day: int):
    """The earlier lesson a new plan repeats, or None. Lessons marked as a review are allowed."""
    if plan.get("review"):
        return None
    r = plan.get("reading") or {}
    best, best_sim = None, 0.0
    for x in recent(s, a, today_day):
        sim = similarity(r.get("title", ""), r.get("summary", ""), x["title"], x.get("idea", ""))
        if sim > best_sim:
            best, best_sim = x, sim
    return best if best_sim >= TOO_CLOSE else None
