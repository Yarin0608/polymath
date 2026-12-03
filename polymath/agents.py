"""The specialist agents and the orchestrator.

Each specialist is a prompt, a JSON schema for its daily plan, a validator and a
grading function. The orchestrator reads every specialist's memo and returns
bridging notes, cross-area challenges and one curriculum adjustment per area;
the next plan for that area must apply its adjustment.

Every function that calls a model takes `llm` (an llm.LLM). Offline estimates
are used when there is no key, so the app still works in demo mode.
"""

import random
import re

from .areas import AREA, INTENSITY, area_key_for, area_map, topic_kind
from .scoring import mean, sign
from . import state as st


def _s(x, n=400):
    return x.strip()[:n] if isinstance(x, str) and x.strip() else None


CJK = re.compile(r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]")


def word_count(text: str) -> int:
    """Words separated by spaces, with each Chinese or Japanese character counted as one word."""
    text = text or ""
    return len(CJK.findall(text)) + len(CJK.sub(" ", text).split())


# ---------------------------------------------------------------- daily plans

SCHEMAS = {
    "quiz": '{"reading":{"title":"...","summary":"...","body":"...","takeaway":"...","links":[{"title":"...","source":"site or publication","url":"https://..."}]},"quiz":[{"q":"...","type":"recall or application","options":["...","...","...","..."],"answer":0,"why":"one sentence"}],"applied_adjustment":"..."}\n'
            'Exactly 3 quiz items. "answer" is the index 0-3 of the correct option. At least one item is an '
            '"application" question: a short situation, two rewrites or a small case, asking which is better or what '
            'to do, not a definition. Write all four options of a question at a similar length (none more than about '
            'a third longer than the others) and make the wrong ones plausible, so length and wording give nothing away.',
    "comm": '{"reading":{"title":"...","summary":"...","body":"...","takeaway":"...","links":[{"title":"...","source":"site or publication","url":"https://..."}]},"prompt":{"task":"what to explain, written to follow the word Explain","audience":"who it is for","limit":80,"hint":"a short placeholder for the answer box that fits this task"},"applied_adjustment":"..."}\n'
            '"limit" is a word limit between 50 and 120. "hint" must match the task (if the task asks to open with empathy, the hint says so).',
    "crea": '{"reading":{"title":"...","summary":"...","body":"...","takeaway":"...","links":[{"title":"...","source":"site or publication","url":"https://..."}]},"prompt":{"object":"an everyday object with its article, e.g. a paper clip","task":"List as many unusual uses as you can."},"applied_adjustment":"..."}',
    "lead": '{"reading":{"title":"...","summary":"...","body":"...","takeaway":"...","links":[{"title":"...","source":"site or publication","url":"https://..."}]},"scenario":{"situation":"2-3 sentences describing a workplace dilemma","options":[{"text":"...","score":90}],"debrief":"2 sentences on why the best option works"},"applied_adjustment":"..."}\n'
            'Exactly 4 options. "score" is 0-100 as an experienced manager would rate the option; exactly one option scores 85 or more. Shuffle the order.',
    "practice": '{"reading":{"title":"...","summary":"...","body":"...","takeaway":"...","links":[{"title":"...","source":"site or publication","url":"https://..."}]},"drill":{"task":"one specific drill in one or two sentences","minutes":20,"check":"one sentence: how the learner can tell the drill went well"},"applied_adjustment":"..."}\n'
                '"minutes" is between 10 and 60 and suits the intensity. No medical advice.',
}

# Areas the learner adds use the same exercise formats, worded for any subject.
CUSTOM_SCHEMAS = {
    **SCHEMAS,
    "crea": '{"reading":{"title":"...","summary":"...","body":"...","takeaway":"...","links":[{"title":"...","source":"site or publication","url":"https://..."}]},"prompt":{"object":"the subject of the idea round, a few words","task":"one sentence telling the learner what kind of ideas to list"},"applied_adjustment":"..."}',
    "lead": SCHEMAS["lead"].replace("a workplace dilemma", "a realistic dilemma in this area")
                           .replace("an experienced manager", "an experienced practitioner of this area"),
}


CHART_PATTERNS = {"rising", "falling", "diminishing", "exponential", "cycle", "spike", "diverge", "plateau"}


def normalize_links(items, n=3) -> list:
    """Clean a model's list of further-reading links: http(s) only, no duplicates, tracking parameters removed."""
    out, seen = [], set()
    for x in items if isinstance(items, list) else []:
        if not isinstance(x, dict):
            continue
        url = _s(x.get("url"), 400)
        if not url or not re.match(r"^https?://[^\s/$.?#][^\s]*$", url):
            continue
        url = clean_url(url)
        if url in seen:
            continue
        seen.add(url)
        title = _s(x.get("title"), 140) or re.sub(r"^https?://(www\.)?", "", url).split("/")[0]
        source = _s(x.get("source"), 60) or re.sub(r"^https?://(www\.)?", "", url).split("/")[0]
        item = {"title": title, "source": source, "url": url}
        why = _s(x.get("why"), 240)
        level = (_s(x.get("level"), 20) or "").lower()
        if why:
            item["why"] = why
        if level in ("beginner", "intermediate", "advanced"):
            item["level"] = level
        try:
            mins = int(round(float(x.get("minutes"))))
            if 1 <= mins <= 120:
                item["minutes"] = mins
        except (TypeError, ValueError):
            pass
        out.append(item)
        if len(out) == n:
            break
    return out


# Sites often refuse automated requests (401/403/429, LinkedIn's 999) even though the page exists.
_BLOCKED_BUT_REAL = {401, 403, 429, 999}


def link_status(url: str, timeout: float = 4.0):
    """HTTP status of a URL, or None if it can't be reached at all."""
    import urllib.error
    import urllib.request
    headers = {"User-Agent": "Mozilla/5.0 (Polymath link check)"}
    for method in ("HEAD", "GET"):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, method=method, headers=headers),
                                        timeout=timeout) as resp:
                return resp.status
        except urllib.error.HTTPError as e:
            if method == "HEAD" and e.code in (405, 400, 501):
                continue   # some servers don't answer HEAD; try GET
            return e.code
        except Exception:
            return None
    return None


def check_links(links: list, status=None) -> list:
    """Keep links whose page exists. Model-suggested URLs can be wrong, so each is checked before it's shown."""
    if not links:
        return []
    status = status or link_status
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=min(6, len(links))) as pool:
        codes = list(pool.map(lambda x: status(x["url"]), links))
    return [x for x, c in zip(links, codes) if c is not None and (c < 400 or c in _BLOCKED_BUT_REAL)]


def search_link(title: str, topic: str | None = None) -> str:
    from urllib.parse import quote_plus
    return "https://www.google.com/search?q=" + quote_plus(" ".join(x for x in (title, topic) if x))


def level_for(score: float) -> str:
    return "beginner" if score < 35 else "intermediate" if score < 65 else "advanced"


ARTICLE_TIME = {"light": "under about 10 minutes each", "standard": "under about 20 minutes each",
                "intense": "longer, in-depth reads are fine"}
ARTICLE_LEVEL = {
    "beginner": "introductions that assume no background, explain terms and use plain examples",
    "intermediate": "practical guides that assume the basics and show how to apply them",
    "advanced": "in-depth pieces with nuance, trade-offs or evidence, not introductions",
}


def articles_prompt(s: dict, a: str, plan: dict) -> str:
    """Ask the area's agent to search the web and pick articles that fit this learner."""
    d, r, topic = area_map(s)[a], plan["reading"], plan.get("topic")
    score = st.score(s, a)
    level = level_for(score)
    goal = f" The learner's goal in this area: {d['focus']}." if d.get("focus") else ""
    return (
        f"You are the {d['agent']} agent in Polymath. Your learner just read today's note and needs further reading "
        "picked for them, not a list of search results.\n"
        f"Area: {d['name']}." + (f" Today's topic: {topic}." if topic else "") + goal + "\n"
        f"Today's note: {r['title']}. {r['summary']}\n"
        f"Learner: score {score:.0f}/100, so their level is {level}. Pick {ARTICLE_LEVEL[level]}. "
        f"Intensity: {s['intensity']}, so reading time {ARTICLE_TIME.get(s['intensity'], ARTICLE_TIME['standard'])}.\n"
        "Use web search, open the most promising results, and choose the two or three best articles on exactly "
        "this concept for this learner. Prefer reputable sources; avoid paywalls, sign-up walls, videos, forums, "
        "listicles and product pages. Only include pages you actually found.\n"
        "For each, say in one sentence why it fits this learner (level, what it adds beyond the note).\n"
        'Reply with only JSON: {"links":[{"title":"...","source":"site or publication","url":"https://...",'
        '"level":"beginner, intermediate or advanced","minutes":5,"why":"one sentence"}]}'
    )


def find_articles(llm, s: dict, a: str, plan: dict | None = None) -> list:
    """Articles the agent found with web search and judged right for the learner. Every link is checked."""
    from .llm import parse_json
    plan = plan or s["plans"][a]
    text, sources = llm.research(articles_prompt(s, a, plan), max_searches=4, max_tokens=2000)
    try:
        links = normalize_links(parse_json(text).get("links"))
    except Exception:
        links = []
    found_urls = {clean_url(x.get("url", "")) for x in sources or []}
    if found_urls:
        # Prefer pages the search actually returned; a URL the model wrote from memory is checked below anyway.
        links.sort(key=lambda x: x["url"] not in found_urls)
    return check_links(links)


def plan_prompt(s: dict, a: str, topic: str | None = None) -> str:
    from . import lessons
    A = area_map(s)
    d, I = A[a], INTENSITY[s["intensity"]]
    notes = st.recent_notes(s, a, 3)
    others = ", ".join(A[x]["name"] for x in s["selected"] if x != a)
    custom = bool(d.get("custom"))
    kind = topic_kind(a, topic) if not custom else d["kind"]
    extra = ""
    if topic:
        extra += (f"\nToday's topic: {topic}. Every task, the reading included, must be about this topic"
                  f" within {d['name']}.")
    if custom:
        extra += (f"\nThe learner added this area themselves. Their goal: {d['focus']}." if d.get("focus")
                  else "\nThe learner added this area themselves.")
        extra += " Keep every task specific to this area."
    if kind == "comm" and not topic:
        extra += (f"\nTake the topic to explain from {d['name']} itself." if custom else
                  f"\nTake the topic to explain from one of the learner's other areas ({others}), so writing practice reinforces them.")
    adj = s["adjustments"].get(a)
    if adj and not adj.get("applied"):
        extra += (f"\nThe agent council asked you to make this change: \"{adj['text']}\". Today's plan must apply it. "
                  'In "applied_adjustment", say in one sentence how the plan applies it.')
    else:
        extra += '\nSet "applied_adjustment" to an empty string.'
    return (
        f"You are the {d['agent']} agent in Polymath, an app that coaches one learner across several areas.\n"
        f"Area: {d['name']}. The learner's current score is {st.score(s, a):.1f} on a 0-100 scale (0 novice, 100 expert).\n"
        + (f"The learner has mastered level {st.level(s, a) - 1} of this area and is now on level {st.level(s, a)}: "
           "pitch everything clearly harder than a standard course, assume the fundamentals and test judgement on "
           "realistic, messy cases.\n" if st.level(s, a) > 1 else "") +
        f"Intensity: {I['label']}. Pitch today's tasks about {abs(I['offset'])} points "
        f"{'above' if I['offset'] > 0 else 'below'} the learner's level.\n"
        f"Recent activity: {' | '.join(notes) if notes else 'none'}.{extra}\n"
        "The reading teaches one concept. title: under 8 words. summary: under 45 words, the core idea. body: 120-200 "
        "words in two or three short paragraphs separated by a blank line, with a concrete example and how to apply it; "
        "it must add to the summary, not repeat it. takeaway: under 20 words. No URLs inside these fields.\n"
        f"links: two or three articles this learner ({level_for(st.score(s, a))}) could read next on exactly this "
        "concept, each with one sentence on why it fits them. Only give pages you are sure "
        "exist at that exact URL, preferably stable, well-known pages (Wikipedia, official documentation, Harvard "
        "Business Review, university or government sites, major publications). Never guess or build a URL; give "
        "fewer links rather than one you are unsure of.\n"
        + ("" if custom else lessons.history_prompt(s, a, st.day(s))) + "\n"
        'Also add "steps": three or four short steps (under 12 words each), in the order the learner would do them, '
        'for applying today\'s idea. If a simple chart shape genuinely illustrates the idea, add "chart": '
        '{"pattern": one of rising, falling, diminishing, exponential, cycle, spike, diverge, plateau, "statement": '
        '"one sentence linking that shape to the idea"}; otherwise leave chart out. Both feed a daily game.\n'

        f"Return only JSON in this shape:\n{(CUSTOM_SCHEMAS if (custom or topic) else SCHEMAS)[kind]}"
    )


def normalize_plan(a: str, j: dict, kind: str | None = None):
    """Validate a model's plan. Returns a clean plan dict or None. kind defaults to the core area's kind."""
    if not isinstance(j, dict):
        return None
    r = j.get("reading") or {}
    reading = {"title": _s(r.get("title"), 90), "summary": _s(r.get("summary"), 420), "takeaway": _s(r.get("takeaway"), 220)}
    if not all(reading.values()):
        return None
    body = _s(r.get("body"), 1800)
    if body:
        reading["body"] = body
    links = normalize_links(r.get("links"))
    if links:
        reading["links"] = links
    plan = {"reading": reading, "applied_adjustment": _s(j.get("applied_adjustment"), 300) or ""}
    steps = [_s(str(x), 90) for x in j.get("steps") or [] if _s(str(x))] if isinstance(j.get("steps"), list) else []
    if 3 <= len(steps) <= 6 and len(set(steps)) == len(steps):
        plan["steps"] = steps
    ch = j.get("chart") if isinstance(j.get("chart"), dict) else {}
    if str(ch.get("pattern", "")).lower() in CHART_PATTERNS and _s(ch.get("statement")):
        plan["chart"] = {"pattern": str(ch["pattern"]).lower(), "statement": _s(ch["statement"], 200)}
    plan["skill"] = _s(j.get("skill"), 60) or ""
    plan["review"] = j.get("review") is True or str(j.get("review")).lower() == "true"
    plan["review_of"] = _s(j.get("review_of"), 120) or "" if plan["review"] else ""
    kind = kind or AREA[a]["kind"]
    if kind == "quiz":
        items = j.get("quiz")
        if not isinstance(items, list) or len(items) < 3:
            return None
        quiz = []
        for q in items[:3]:
            opts = q.get("options") if isinstance(q, dict) else None
            try:
                ans = int(q.get("answer"))
            except (TypeError, ValueError):
                return None
            if not _s(q.get("q")) or not isinstance(opts, list) or len(opts) != 4 or not all(_s(str(o)) for o in opts) or not 0 <= ans <= 3:
                return None
            qtype = "application" if str(q.get("type", "")).lower().startswith("app") else "recall"
            quiz.append(shuffle_options({"q": _s(q["q"], 300), "type": qtype, "options": [_s(str(o), 200) for o in opts],
                                         "answer": ans, "why": _s(q.get("why"), 300) or ""}))
        plan["quiz"] = quiz
    elif kind == "comm":
        p = j.get("prompt") or {}
        task, audience = _s(p.get("task"), 200), _s(p.get("audience"), 120)
        if not task or not audience:
            return None
        try:
            limit = int(round(float(p.get("limit"))))
        except (TypeError, ValueError):
            limit = 80
        if not 40 <= limit <= 150:
            limit = 80
        task = re.sub(r"^explain\s+", "", task, flags=re.I).rstrip(".")
        plan["prompt"] = {"task": task, "audience": audience, "limit": limit}
        if _s(p.get("hint")):
            plan["prompt"]["hint"] = _s(p["hint"], 120)
    elif kind == "crea":
        p = j.get("prompt") or {}
        obj = _s(p.get("object"), 80)
        if not obj:
            return None
        plan["prompt"] = {"object": obj, "task": _s(p.get("task"), 160) or "List as many unusual uses as you can."}
    elif kind == "lead":
        sc = j.get("scenario") or {}
        situation = _s(sc.get("situation"), 600)
        opts = sc.get("options")
        if not situation or not isinstance(opts, list) or len(opts) != 4:
            return None
        options = []
        for o in opts:
            try:
                options.append({"text": _s(o.get("text"), 260), "score": max(0, min(100, int(round(float(o.get("score"))))))})
            except (TypeError, ValueError, AttributeError):
                return None
        if not all(o["text"] for o in options):
            return None
        random.Random(situation).shuffle(options)
        plan["scenario"] = {"situation": situation, "options": options, "debrief": _s(sc.get("debrief"), 420) or ""}
    elif kind == "practice":
        dr = j.get("drill") or {}
        task = _s(dr.get("task"), 300)
        if not task:
            return None
        try:
            minutes = int(round(float(dr.get("minutes"))))
        except (TypeError, ValueError):
            minutes = 20
        plan["drill"] = {"task": task, "minutes": minutes if 5 <= minutes <= 90 else 20,
                         "check": _s(dr.get("check"), 200) or ""}
    return plan


def shuffle_options(q: dict) -> dict:
    """Put a question's options in random order, keeping track of the right one."""
    order = list(range(len(q["options"])))
    random.Random(q["q"] + "|".join(q["options"])).shuffle(order)
    return {**q, "options": [q["options"][i] for i in order], "answer": order.index(q["answer"])}


def answer_is_longest(q: dict) -> bool:
    """True when the right option is clearly the longest, a giveaway test-takers learn to exploit."""
    right = len(q["options"][q["answer"]])
    others = [len(o) for i, o in enumerate(q["options"]) if i != q["answer"]]
    return bool(others) and right > 1.15 * max(others) and right - max(others) >= 4


def longest_answer_rate(questions: list) -> float:
    """Share of questions whose right answer is the single longest option. Should stay at or under about 30%."""
    if not questions:
        return 0.0
    hits = 0
    for q in questions:
        lens = [len(o) for o in q["options"]]
        right = lens[q["answer"]]
        hits += right == max(lens) and lens.count(right) == 1
    return hits / len(questions)


def plan_problems(s: dict, a: str, plan: dict) -> list:
    """Quality problems that make a plan worth asking for again: a repeated lesson, or a quiz whose answers
    can be guessed from option length, or one with no application question."""
    from . import lessons
    probs = []
    rep = lessons.find_repeat(s, a, plan, st.day(s)) if a in lessons.CURRICULUM else None
    if rep:
        probs.append(f'The reading repeats an earlier lesson ("{rep["title"]}", Day {rep["day"]}). Teach a different '
                     'idea from the current skill, or mark it as a review with a harder, applied exercise.')
    quiz = plan.get("quiz") or []
    if quiz:
        if sum(answer_is_longest(q) for q in quiz) >= 2:
            probs.append("In most questions the correct option is clearly the longest. Write all four options at a "
                         "similar length.")
        if not any(q.get("type") == "application" for q in quiz):
            probs.append('No question is an "application" question. Make at least one ask which of two approaches '
                         "or rewrites is better, or what to do in a short situation.")
    return probs


def generate_plan(llm, s: dict, a: str, topic: str | None = None, articles: bool = True, attempts: int = 3):
    """Ask the area's agent for a new plan on the next topic in rotation. Returns the plan, or None.

    A draft with quality problems (see plan_problems) is sent back with the problems listed, up to `attempts`
    drafts in all. If the last draft still repeats an earlier lesson, it is labelled as a review rather than
    shown as new. With a provider that can search the web, the agent then searches for further reading picked
    for the learner's level and intensity; otherwise the links it suggested while planning are kept if they open."""
    from . import lessons
    d = area_map(s)[a]
    if topic is None and not d.get("custom"):
        topic = st.next_topic(s, a)
    kind = d["kind"] if d.get("custom") else topic_kind(a, topic)
    plan, fix = None, ""
    for _ in range(max(1, attempts)):
        j = llm.json(plan_prompt(s, a, topic) + fix, tier="fast", max_tokens=2400)
        draft = normalize_plan(a, j, kind)
        if not draft:
            continue
        plan = draft
        probs = plan_problems(s, a, plan)
        if not probs:
            break
        fix = "\nYour last draft had these problems. Fix them in a new draft:\n- " + "\n- ".join(probs)
    if plan and a in lessons.CURRICULUM:
        rep = lessons.find_repeat(s, a, plan, st.day(s))
        if rep:
            plan["review"], plan["review_of"] = True, rep["title"]
        sk = lessons.skill_for(s, a)
        plan["skill"] = plan.get("skill") or sk["skill"]
        plan["skill_pos"] = f"{sk['lesson']} of {lessons.LESSONS_PER_SKILL}" if not plan["review"] else ""
    if plan and articles and getattr(llm, "can_search", False):
        if topic:
            plan["topic"] = topic
        try:
            found = find_articles(llm, s, a, plan)
        except Exception:
            found = []
        if found:
            plan["reading"]["links"] = found
            plan["reading"]["searched"] = True
    if plan and plan["reading"].get("links") and not plan["reading"].get("searched"):
        plan["reading"]["links"] = check_links(plan["reading"]["links"])
    if plan:
        plan["kind"] = kind
        if topic:
            plan["topic"] = topic
    return plan


# ---------------------------------------------------------------- grading

def comm_prompt(p, text, wc, agent="Rhetoric coach"):
    return (
        f"You are the {agent} agent in Polymath, grading a short written explanation.\n"
        f"Task given to the learner: Explain {p['task']} to {p['audience']} in {p['limit']} words or fewer.\n"
        f'The learner\'s answer has {wc} words:\n"""\n{text}\n"""\n'
        "Score each criterion from 1 to 5:\n"
        "- relevance: does it answer this exact task for this audience, using the specifics of the prompt? Generic "
        "text that could answer many prompts scores 1-2; off-topic text scores 1.\n"
        "- clarity: would the stated audience understand it?\n"
        "- structure: is it organised the way the task asks (for most tasks, the main point first)?\n"
        "- concision: within the limit and free of filler? Over the limit caps this at 3; more than 50% over caps it at 1.\n"
        "- accuracy: is the content correct?\n"
        "A generic or off-topic answer (relevance 1-2) can't score above 2 on clarity or accuracy.\n"
        'Return only JSON: {"relevance":1,"clarity":1,"structure":1,"concision":1,"accuracy":1,'
        '"feedback":"two sentences specific to this answer","better_opening":"a rewritten first sentence that does what the task asks"}'
    )


def valid_comm(j):
    if not isinstance(j, dict):
        return None
    out = {}
    for k in WRITING_CRITERIA:
        try:
            v = int(round(float(j.get(k))))
        except (TypeError, ValueError):
            if k == "relevance":   # older graders didn't return it
                v = 3
            else:
                return None
        if not 1 <= v <= 5:
            return None
        out[k] = v
    if out["relevance"] <= 2:      # a generic or off-topic answer can't be clear or accurate about the task
        out["clarity"], out["accuracy"] = min(out["clarity"], 2), min(out["accuracy"], 2)
    out["feedback"] = _s(j.get("feedback"), 500) or ""
    out["better_opening"] = _s(j.get("better_opening"), 300) or ""
    return out


WRITING_CRITERIA = ("relevance", "clarity", "structure", "concision", "accuracy")
_GENERIC = set("""thing things stuff important really very good great basically generally overall many lot lots
various key aspects aspect""".split())


def task_overlap(p, text) -> float:
    """Share of the task's content words the answer uses: a rough offline check that it addresses this prompt."""
    from .lessons import _words
    task = _words(f"{p['task']} {p['audience']}")
    return len(task & _words(text)) / len(task) if task else 1.0


def offline_comm(p, text, wc):
    sentences = [x.strip() for x in re.split(r"[.!?]+", text) if x.strip()]
    avg_len = wc / max(1, len(sentences))
    over = max(0, wc - p["limit"])
    concision = 5 if over == 0 else 4 if over <= 10 else 3 if over <= 25 else 2 if over <= p["limit"] / 2 else 1
    clarity = 4 if avg_len <= 18 else 3 if avg_len <= 26 else 2
    structure = 4 if word_count(sentences[0] if sentences else "") <= 22 else 3
    ov = task_overlap(p, text)
    relevance = 1 if ov < 0.15 else 2 if ov < 0.3 else 3 if ov < 0.5 else 4
    accuracy = 3 if relevance > 2 else 2
    if relevance <= 2:
        clarity = min(clarity, 2)
    return {"relevance": relevance, "clarity": clarity, "structure": structure, "concision": concision,
            "accuracy": accuracy,
            "feedback": f"Estimated from length, sentence structure and how much of the task it addresses "
                        f"({round(ov * 100)}% of the task's key words): average sentence {round(avg_len)} words. "
                        "Accuracy isn't checked offline.",
            "better_opening": ""}


def grade_writing(llm, p, text, agent="Rhetoric coach"):
    """Returns (result, mode). mode is 'live' or 'offline'."""
    wc = word_count(text)
    if llm:
        r = valid_comm(llm.json(comm_prompt(p, text, wc, agent), tier="main", max_tokens=600))
        if r:
            return r, "live"
    return offline_comm(p, text, wc), "offline"


def comm_performance(r):
    keys = [k for k in WRITING_CRITERIA if k in r]
    return sum(r[k] for k in keys) / (5 * len(keys)) * 100


def aut_prompt(p, ideas, agent="Creativity coach"):
    lines = "\n".join(f"{i + 1}. {x}" for i, x in enumerate(ideas))
    return (
        f"You are the {agent} agent in Polymath, scoring a timed idea round in the Alternative Uses format.\n"
        f"Task: {p['task']} Subject: {p['object']}. The learner's ideas, one per line:\n{lines}\n"
        "Score four things:\n"
        "- valid: how many ideas are real, distinct answers to this task (off-topic or repeated ideas don't count)\n"
        "- categories: how many distinct kinds of idea there are (variety)\n"
        "- originality: for each idea, 0 = common answer, 1 = uncommon, 2 = rare and clever\n"
        "- detail: for each idea, 0 = a bare word or two, 1 = says what it does, 2 = says how or why it works\n"
        'Return only JSON: {"valid":0,"categories":0,"originality":[one integer per idea, in order],'
        '"detail":[one integer per idea, in order],"reasons":{"ideas":"one line","variety":"one line",'
        '"originality":"one line","detail":"one line"},"feedback":"one or two sentences",'
        '"most_original":"the most original idea, copied"}'
    )


def valid_aut(j, n):
    if not isinstance(j, dict) or not isinstance(j.get("originality"), list):
        return None

    def to_int(v, default):
        try:
            return int(round(float(v)))
        except (TypeError, ValueError):
            return default
    orig = [max(0, min(2, to_int(v, 0))) for v in j["originality"][:n]]
    detail = [max(0, min(2, to_int(v, 0))) for v in (j.get("detail") or [])[:n]] if isinstance(j.get("detail"), list) else []
    reasons = j.get("reasons") if isinstance(j.get("reasons"), dict) else {}
    return {"valid": max(0, min(n, to_int(j.get("valid"), n))), "originality": orig, "detail": detail,
            "categories": max(1, min(n, to_int(j.get("categories"), 1))),
            "reasons": {k: _s(reasons.get(k), 200) or "" for k in ("ideas", "variety", "originality", "detail")},
            "feedback": _s(j.get("feedback"), 400) or "", "most_original": _s(j.get("most_original"), 200) or ""}


COMMON_USES = ["hold", "paper", "bookmark", "lock", "pick", "reset", "sim", "hook", "clean", "jewel",
               "earring", "zip", "hang", "fasten", "clip", "pin", "key"]


def offline_aut(p, ideas):
    orig = [0 if any(w in x.lower() for w in COMMON_USES) else 1 for x in ideas]
    firsts = {x.lower().split()[0] for x in ideas if x.split()}
    detail = [2 if len(x.split()) >= 8 else 1 if len(x.split()) >= 4 else 0 for x in ideas]
    return {"valid": len(ideas), "originality": orig, "detail": detail,
            "categories": max(1, min(len(firsts), len(ideas))), "reasons": {},
            "feedback": "Estimated offline: originality only checks a short list of common answers, categories are "
                        "approximated from each idea's first word, and detail from each idea's length.",
            "most_original": ""}


def score_ideas(llm, p, ideas, agent="Creativity coach"):
    if llm:
        r = valid_aut(llm.json(aut_prompt(p, ideas, agent), tier="main", max_tokens=700), len(ideas))
        if r:
            return r, "live"
    return offline_aut(p, ideas), "offline"


# The idea-round rubric, shown before the round and as a scorecard after it.
AUT_RUBRIC = [("ideas", "Number of ideas", "valid, distinct ideas, up to 12", 30),
              ("variety", "Variety", "different kinds of idea, up to 6", 20),
              ("originality", "Originality", "how unusual each idea is, 0 to 2", 30),
              ("detail", "Detail", "how far each idea says what it does and how, 0 to 2", 20)]


def aut_parts(r) -> dict:
    """Each rubric part as a 0-1 fraction."""
    detail = r.get("detail")
    return {"ideas": min(r["valid"] / 12, 1), "variety": min(r["categories"] / 6, 1),
            "originality": mean(r["originality"]) / 2 if r["originality"] else 0,
            "detail": (mean(detail) / 2 if detail else 0.5)}


def aut_reasons(r) -> dict:
    """One line per rubric part: the grader's reason, or one built from the numbers."""
    parts, given = aut_parts(r), r.get("reasons") or {}
    built = {"ideas": f"{r['valid']} valid ideas out of the 12 that earn full marks.",
             "variety": f"{r['categories']} different kinds of idea; 6 earns full marks.",
             "originality": f"Average originality {parts['originality'] * 2:.1f} of 2.",
             "detail": (f"Average detail {parts['detail'] * 2:.1f} of 2." if r.get("detail")
                        else "Not scored for this round, so counted as half.")}
    return {k: given.get(k) or built[k] for k in built}


def aut_performance(r):
    parts = aut_parts(r)
    return sum(parts[k] * w for k, _, _, w in AUT_RUBRIC), parts["originality"]


def practice_performance(minutes, target, quality):
    """Self-logged practice: half for doing the time, half for how well it went (1-5)."""
    return min(minutes / max(1, target), 1) * 50 + (max(1, min(5, quality)) - 1) / 4 * 50


# ---------------------------------------------------------------- coach dialogue

def coach_reply(llm, s, a, question):
    """Short follow-up dialogue with an area's coach about today's exercise."""
    d = area_map(s)[a]
    plan = s["plans"][a]
    res = st.done(s, a).get("ex") or {}
    history = s["chats"].get(a, [])[-6:]
    convo = "\n".join(f"{m['role'].title()}: {m['text']}" for m in history)
    prompt = (
        f"You are the {d['agent']} agent in Polymath. The learner just finished today's {d['name']} exercise.\n"
        f"Today's reading: {plan['reading']['title']}. Result: {res.get('detail', 'not finished')}.\n"
        f"Conversation so far:\n{convo or '(none)'}\n"
        f"Learner: {question}\n"
        "Reply in at most 80 words, specific to this exercise. End with one short practice suggestion."
    )
    return llm.text(prompt, tier="fast", max_tokens=300)


# ---------------------------------------------------------------- daily puzzle (mini game)

def puzzle_prompt(s, a):
    return (
        f"You are the {AREA[a]['agent']} agent in Polymath. Make a matching puzzle for a learner whose "
        f"{AREA[a]['name']} score is {st.score(s, a):.1f} out of 100.\n"
        "Give exactly 4 terms with a one-line meaning each (under 14 words). Terms must be distinct and the meanings "
        "must not repeat words from their term.\n"
        'Return only JSON: {"title":"Match the ... terms","pairs":[["term","meaning"],["term","meaning"],["term","meaning"],["term","meaning"]]}'
    )


def normalize_puzzle(j):
    if not isinstance(j, dict):
        return None
    pairs = j.get("pairs")
    if not isinstance(pairs, list) or len(pairs) < 4:
        return None
    clean = []
    for p in pairs[:4]:
        if not isinstance(p, (list, tuple)) or len(p) != 2:
            return None
        t, m = _s(str(p[0]), 60), _s(str(p[1]), 160)
        if not t or not m:
            return None
        clean.append([t, m])
    if len({t for t, _ in clean}) < 4 or len({m for _, m in clean}) < 4:
        return None
    return {"title": _s(j.get("title"), 80) or "Match the terms", "pairs": clean}


# ---------------------------------------------------------------- research a person to compare with

PERSON_AREAS = {"comm": "Communication (writing, speaking, explaining)",
                "soft": "Technology (hands-on technical and engineering work they personally did)",
                "lead": "People (leadership, teamwork, persuasion)",
                "fin": "Reasoning (logic, numbers, decisions, money)",
                "crea": "Creativity (original ideas and work)"}
MIN_SPREAD = 25   # points between a person's strongest and weakest rated area


def person_prompt(name: str, can_search: bool = True, custom: dict | None = None) -> str:
    """custom: the learner's own areas from an earlier version, rated alongside the core areas."""
    custom = custom or {}
    areas = "\n".join([f"- {v}" for v in PERSON_AREAS.values()] +
                      [f"- {c['name']}" + (f" ({c['focus']})" if c.get("focus") else "") for c in custom.values()])
    extra_json = "".join(f',"{c["name"]}":{{"score":0,"evidence":"..."}}' for c in custom.values())
    how = ("Use web search to find evidence from this person's documented public work, then rate them."
           if can_search else
           "You have no web search: rate them from what you reliably know about their documented public work, "
           "and set confidence to low where you are unsure.")
    return (
        "You are Polymath's research agent. A learner wants to compare their skill profile with "
        f'"{name}". {how}\n'
        "Rules:\n"
        "- Only rate well-known public figures, living or historical, from their documented public work and "
        "achievements. If the name is a private individual, a minor, or you can't find reliable public information, "
        'return {"error": "one short sentence explaining why"}.\n'
        "- If the name could mean several people, rate the most widely known one and say who in known_for.\n"
        "- Use nothing about health, family, private life or other personal matters.\n"
        "How to score. The scores must show this person's shape, not how famous they are:\n"
        "- Score each area against the best people in history in that area, not against other famous people. "
        "Being world-famous or rich does not make someone strong in every area.\n"
        "- Scale, 0-100: 95+ = among the best ever in that area; 80 = clearly outstanding; 65 = strong; "
        "50 = a competent professional; 35 = little documented skill. Reference points: Communication 95+ = "
        "Lincoln, Churchill; Technology 95+ = von Neumann, Linus Torvalds; People 95+ = Mandela, Eisenhower; "
        "Reasoning 95+ = Warren Buffett, Kahneman; Creativity 95+ = Leonardo da Vinci, Picasso.\n"
        "- Rate what the person did themselves. A founder or executive is not strong in Technology unless they did "
        "technical work, and is not strong in Creativity just because their company made new products.\n"
        "- First rank the areas from this person's strongest to weakest using the evidence, then score them in "
        f"that order. Strongest and weakest must be at least {MIN_SPREAD} points apart, no two areas may have the "
        "same score, and at most two areas may be 85 or above.\n"
        "- Use null only when there is no public evidence at all for an area.\n"
        f"Areas:\n{areas}\n"
        "Reply with only this JSON object:\n"
        '{"name":"name as commonly known","years":"birth year–death year, or birth year– if living",'
        '"known_for":"one sentence","ratings":{"Communication":{"score":0,"evidence":"one sentence of evidence"},'
        '"Technology":{"score":0,"evidence":"..."},'
        '"People":{"score":0,"evidence":"..."},"Reasoning":{"score":0,"evidence":"..."},'
        '"Creativity":{"score":0,"evidence":"..."}' + extra_json + '},"confidence":"low, medium or high"}'
    )


def spread_out(v: dict, keys: list, min_spread: int = MIN_SPREAD) -> bool:
    """Stretch flat ratings around their mean so the gap between strongest and weakest is at least min_spread.

    The order of the areas never changes. Used when a model ignores the spread rule and rates everyone
    80-90 everywhere, which hides the person's shape. Returns True when it changed anything."""
    vals = [v[k] for k in keys if v.get(k) is not None]
    if len(vals) < 3:
        return False
    lo, hi = min(vals), max(vals)
    if hi - lo >= min_spread or hi == lo:
        return False
    m, f = mean(vals), min_spread / (hi - lo)
    new = {k: m + (v[k] - m) * f for k in keys if v.get(k) is not None}
    shift = min(0, 100 - max(new.values())) or max(0, -min(new.values()))  # stay inside 0-100
    for k, x in new.items():
        v[k] = max(0, min(100, int(round(x + shift))))
    return True


class PersonError(Exception):
    pass


MD_LINK = re.compile(r"\(?\[([^\]]+)\]\((https?://[^)\s]+)\)\)?")
BARE_URL = re.compile(r"\(?https?://[^\s)]+\)?")


def clean_url(url: str) -> str:
    """Drop tracking parameters such as utm_source=openai that some providers add to citations."""
    url = re.sub(r"([?&])utm_[a-z]+=[^&#]*&?", r"\1", url)
    url = re.sub(r"[?&]+(#|$)", r"\1", url)
    return url


def strip_links(text: str):
    """Plain text without inline citations, plus the links that were in it.

    Some providers write citations into the text as Markdown, e.g. "([sec.gov](https://...))". The cards
    show plain text, so the links move to the sources list instead."""
    found = []

    def keep(m):
        found.append({"title": m.group(1), "url": clean_url(m.group(2))})
        return ""

    text = MD_LINK.sub(keep, text or "")

    def keep_bare(m):
        found.append({"title": "", "url": clean_url(m.group(0).strip("()"))})
        return ""

    text = BARE_URL.sub(keep_bare, text)
    text = re.sub(r"\s+([.,;:])", r"\1", " ".join(text.split()))
    return text.strip(), found


def normalize_person(j, sources=None, day=None, custom=None):
    """Validate a researched profile. Raises PersonError with a readable reason if it can't be used."""
    if not isinstance(j, dict):
        raise PersonError("The research agent's answer couldn't be read.")
    if j.get("error"):
        raise PersonError(_s(str(j["error"]), 300) or "The research agent declined to rate this name.")
    name = _s(j.get("name"), 80)
    ratings = j.get("ratings")
    if not name or not isinstance(ratings, dict):
        raise PersonError("The research agent's answer was incomplete.")
    v, evidence = {}, {}
    for label, item in ratings.items():
        k = area_key_for(label, custom)
        if not k:
            continue
        item = item if isinstance(item, dict) else {"score": item}
        score = item.get("score")
        try:
            v[k] = None if score is None else max(0, min(100, int(round(float(score)))))
        except (TypeError, ValueError):
            v[k] = None
        evidence[k] = _s(item.get("evidence"), 900) or ""
    for a in list(AREA) + list(custom or {}):
        v.setdefault(a, None)
        evidence.setdefault(a, "")
    if sum(x is not None for x in v.values()) < 3:
        raise PersonError("There wasn't enough public evidence to rate at least three areas.")
    conf = (_s(j.get("confidence"), 10) or "medium").lower()
    p = {"id": "p-" + re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-"), "name": name,
         "years": _s(j.get("years"), 30) or "", "known_for": _s(j.get("known_for"), 900) or "",
         "v": v, "evidence": evidence, "confidence": conf if conf in ("low", "medium", "high") else "medium",
         "sources": (sources or [])[:8], "researched_day": day, "custom": True}
    p["stretched"] = spread_out(p["v"], list(PERSON_AREAS))
    found = []
    p["known_for"], links = strip_links(p["known_for"])
    p["known_for"] = p["known_for"][:300]
    found += links
    for a in p["evidence"]:
        p["evidence"][a], links = strip_links(p["evidence"][a])
        p["evidence"][a] = p["evidence"][a][:300]
        found += links
    seen = {clean_url(x.get("url", "")) for x in p["sources"]}
    p["sources"] = [{**x, "url": clean_url(x.get("url", ""))} for x in p["sources"]]
    for x in found:
        if x["url"] not in seen:
            seen.add(x["url"])
            p["sources"].append(x)
    p["sources"] = p["sources"][:10]
    return p


def research_person(llm, name, day=None, custom=None):
    """Rate a public figure on the five core areas and the learner's own, using web search where offered."""
    from .llm import parse_json
    can_search = getattr(llm, "can_search", False)
    text, sources = llm.research(person_prompt(name, can_search, custom))
    p = normalize_person(parse_json(text), sources, day, custom)
    p["method"] = "web search" if (sources or getattr(llm, "can_search", False)) else "model knowledge"
    p["provider"] = getattr(llm, "provider", "")
    return p


# ---------------------------------------------------------------- council

def memo_prompt(s, a):
    A = area_map(s)
    d = A[a]
    others = ", ".join(f"{A[x]['agent']} ({A[x]['name']})" for x in s["selected"] if x != a)
    notes = st.recent_notes(s, a, 4)
    return (
        f"You are the {d['agent']} agent in Polymath's agent council. Write a memo of exactly two sentences to the "
        f"other agents about the learner's {d['name']}.\n"
        f"Data: score {st.score(s, a):.1f} on 0-100 (Day 1: {st.first_score(s, a):.1f}; change over the last 7 days: "
        f"{sign(st.score(s, a) - st.days_ago(s, a, 7))}). Recent activity: {' | '.join(notes) if notes else 'none'}.\n"
        f"The other agents are: {others}.\n"
        "Sentence 1: what the data shows. Sentence 2: how one named other agent could help this area. Plain text only, no greeting."
    )


def review_prompt(s, a, memos):
    """One coach reads the others' memos and replies to the one or two that matter most for its own area."""
    A = area_map(s)
    d = A[a]
    lines = "\n".join(f"- {A[x]['agent']} ({A[x]['name']}): {memos.get(x, 'no memo')}" for x in s["selected"] if x != a)
    return (
        f"You are the {d['agent']} agent ({d['name']}) in Polymath's agent council. Your own memo: {memos.get(a, '')}\n"
        f"The other coaches wrote:\n{lines}\n"
        "Reply to the one or two memos that matter most for your area: agree, push back or suggest how you can work "
        "together, in one or two sentences each, addressed to that coach. Be specific to this learner.\n"
        f"Use these area names exactly for \"to\": {', '.join(A[x]['name'] for x in s['selected'] if x != a)}.\n"
        'Return only JSON: {"replies":[{"to":"Area name","text":"..."}]}'
    )


def normalize_replies(j, a, selected, custom=None):
    out = []
    for r in ((j or {}).get("replies") or [])[:2] if isinstance(j, dict) else []:
        if not isinstance(r, dict):
            continue
        to = area_key_for(str(r.get("to", "")), custom)
        text = _s(r.get("text"), 400)
        if to in selected and to != a and text:
            out.append({"from": a, "to": to, "text": text})
    return out


def council_prompt(s, memos, type_info, replies=None):
    A = area_map(s)
    names = [A[a]["name"] for a in s["selected"]]
    scores = "; ".join(f"{A[a]['name']} {st.score(s, a):.1f} (start: {st.first_score(s, a):.1f})" for a in s["selected"])
    memo_lines = "\n".join(f"- {A[a]['agent']} ({A[a]['name']}): {memos.get(a, 'no memo')}" for a in s["selected"])
    reply_lines = "\n".join(f"- {A[r['from']]['agent']} to {A[r['to']]['agent']}: {r['text']}" for r in replies or [])
    type_line = (f"Role-model type (from the two strongest core areas): {type_info['type']['name']} ({type_info['code']}), "
                 f"trajectory {type_info.get('trajectory', {}).get('label', 'unknown')}.\n" if type_info else
                 "Role-model type: none yet (it needs three of the five core areas).\n")
    return (
        "You are the orchestrator of Polymath's agent council. Your job is to connect what the specialist agents see "
        "and change next week's training.\n"
        f"Specialist memos:\n{memo_lines}\n"
        + (f"Replies between the coaches:\n{reply_lines}\n" if replies else "") +
        f"Scores today: {scores}.\n"
        f"{type_line}"
        "1. Find the two most useful connections between areas. For each, give the insight in one or two sentences "
        "and one concrete cross-area challenge the learner can finish in under 20 minutes.\n"
        "2. For EVERY area, give one curriculum adjustment: a specific instruction to that area's agent for its next "
        "plans (topic, difficulty or format), in one sentence.\n"
        "3. In two sentences, describe where the learner's profile is heading and the kinds of roles that shape tends "
        "to suit, as a possibility rather than a prescription.\n"
        "4. Name three focus items for next week, each starting with the area name.\n"
        f"Use these area names exactly: {', '.join(names)}.\n"
        'Return only JSON: {"bridges":[{"areas":["Area A","Area B"],"insight":"...","challenge":"..."}],'
        '"adjustments":{"Area name":"instruction"},"trajectory":"...","focus":["...","...","..."]}'
    )


def normalize_council(j, selected, custom=None):
    if not isinstance(j, dict):
        return None
    bridges = []
    for b in (j.get("bridges") or [])[:3]:
        if not isinstance(b, dict):
            continue
        ins, ch = _s(b.get("insight"), 500), _s(b.get("challenge"), 400)
        if ins and ch:
            areas = [_s(str(x), 40) for x in (b.get("areas") or [])[:3] if _s(str(x), 40)]
            bridges.append({"areas": areas, "insight": ins, "challenge": ch})
    adjustments = {}
    raw = j.get("adjustments") or {}
    if isinstance(raw, dict):
        for name, text in raw.items():
            k = area_key_for(name, custom)
            if k in selected and _s(text, 300):
                adjustments[k] = _s(text, 300)
    focus = [_s(str(x), 200) for x in (j.get("focus") or [])[:4] if _s(str(x), 200)]
    trajectory = _s(j.get("trajectory"), 700) or ""
    if not bridges and not trajectory:
        return None
    return {"bridges": bridges, "adjustments": adjustments, "trajectory": trajectory, "focus": focus}


def run_council(llm, s, type_info, progress=None):
    """Memos from each specialist, then the orchestrator. Stores the report and the adjustments on the learner."""
    memos = {}
    A = area_map(s)
    for a in s["selected"]:
        if progress:
            progress(f"{A[a]['agent']} is writing its memo…")
        memos[a] = llm.text(memo_prompt(s, a), tier="fast", max_tokens=300)
    replies = []
    for a in s["selected"]:
        if progress:
            progress(f"{A[a]['agent']} is reading the other coaches' memos…")
        try:
            replies += normalize_replies(llm.json(review_prompt(s, a, memos), tier="fast", max_tokens=500),
                                         a, s["selected"], s.get("custom_areas"))
        except Exception:  # a missing reply shouldn't stop the council
            pass
    if progress:
        progress("The orchestrator is reading the memos and replies…")
    rep = normalize_council(llm.json(council_prompt(s, memos, type_info, replies), tier="main", max_tokens=1800),
                            s["selected"], s.get("custom_areas"))
    report = {"day": st.day(s), "memos": memos, "replies": replies,
              **(rep or {"bridges": [], "adjustments": {}, "trajectory": "", "focus": []})}
    s["council"] = report
    for a, text in report["adjustments"].items():
        s["adjustments"][a] = {"text": text, "day": st.day(s), "applied": False}
    return report, rep is not None
