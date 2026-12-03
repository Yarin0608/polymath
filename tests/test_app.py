"""Run the Streamlit app headless, in demo mode and with a stand-in for Claude."""

import copy
import json

import pytest
from streamlit.testing.v1 import AppTest

import polymath.auth
import polymath.llm
from polymath import agents
from polymath import state as S
from polymath.areas import AREAS, TOPICS
from polymath.content import SAMPLE_PLANS


class FakeLLM:
    """Returns well-formed replies so the live code paths can be tested without a key."""
    provider = "anthropic"
    can_search = True

    def __init__(self, *a, **k):
        self.calls = []

    def text(self, prompt, **k):
        self.calls.append(prompt)
        return "The data shows steady progress. The Reasoning tutor could supply topics."

    def json(self, prompt, **k):
        self.calls.append(prompt)
        if "orchestrator" in prompt:
            return {"bridges": [{"areas": ["Reasoning", "Communication"], "insight": "Knows more than they can explain.",
                                 "challenge": "Write an 80-word stock pitch."}],
                    "adjustments": {"Communication": "Use finance topics for writing.", "Reasoning": "Harder questions on cash flow.",
                                    "Creativity": "Frame idea rounds around business problems.", "Technology": "Data structures first.",
                                    "People": "Ask for a written rationale."},
                    "trajectory": "Heading toward an operator-investor shape.", "focus": ["Technology: x", "Communication: y", "Reasoning: z"]}
        if "The other coaches wrote" in prompt:
            return {"replies": [{"to": "Communication", "text": "Use real company cases in your writing tasks."},
                                {"to": "Creativity", "text": "Run an idea round before my next task."}]}
        if '"drill"' in prompt:
            return {"reading": {"title": "Easy pace", "summary": "Most runs should be conversational.", "takeaway": "Slow down."},
                    "drill": {"task": "Run 20 minutes at a talking pace.", "minutes": 20, "check": "You can speak in sentences."},
                    "applied_adjustment": ""}
        if "grading a short written explanation" in prompt:
            return {"clarity": 4, "structure": 3, "concision": 5, "accuracy": 4, "feedback": "Good.", "better_opening": "Cash pays bills."}
        if "Alternative Uses" in prompt:
            return {"valid": 3, "originality": [1, 2, 0], "categories": 3, "feedback": "Nice range.", "most_original": "boat anchor"}
        if "Area: Japanese." in prompt:
            return {"reading": {"title": "Keigo basics", "summary": "Polite forms change verbs and nouns.",
                                "takeaway": "Use desu and masu with clients."},
                    "quiz": [{"q": f"Question {i}", "options": ["a", "b", "c", "d"], "answer": i % 4, "why": "Because."}
                             for i in range(3)], "applied_adjustment": ""}
        if "matching puzzle" in prompt:
            return {"title": "Match the terms", "pairs": [["A", "first"], ["B", "second"], ["C", "third"], ["D", "fourth"]]}
        for key, plan in SAMPLE_PLANS.items():
            if f"Area: {__import__('polymath.areas', fromlist=['AREA']).AREA[key]['name']}." in prompt:
                p = copy.deepcopy(plan)
                p["reading"]["title"] = "Agent-written " + p["reading"]["title"]
                p["applied_adjustment"] = "Applied the council's request." if "council asked you" in prompt else ""
                return p
        return {}

    def research(self, prompt, **k):
        self.calls.append(prompt)
        if "picked for them" in prompt:
            return (json.dumps({"links": [{"title": "Found article", "source": "Example", "url": "https://example.com/found",
                                           "level": "Intermediate", "minutes": 8, "why": "Shows the idea with worked examples."},
                                          {"title": "Dead page", "source": "Example", "url": "https://example.com/404"}]}),
                    [{"url": "https://example.com/found", "title": "Found article"}])
        return (json.dumps({"name": "Lisa Su", "years": "1969–", "known_for": "CEO of AMD.",
                            "ratings": {"Communication": {"score": 70, "evidence": "Gives clear product keynotes."},
                                        "Technology": {"score": 92, "evidence": "Semiconductor device engineer by training."},
                                        "People": {"score": 88, "evidence": "Led AMD's turnaround."},
                                        "Reasoning": {"score": 85, "evidence": "Focused AMD on high-performance chips."},
                                        "Creativity": {"score": 62, "evidence": "Strategic more than inventive."}},
                            "confidence": "high"}),
                [{"url": "https://example.com/a", "title": "Source A"}])

    def check(self):
        return None


def run(at, timeout=30):
    at.run(timeout=timeout)
    assert not at.exception, [e.value for e in at.exception]
    return at


def settle(at):
    """Wait for the background plan builder, then rerun so finished plans are merged and shown."""
    from polymath import builder
    assert builder.wait_all(15)
    return run(at)


def open_step(at, k):
    """Open one step of the Today checklist (only the open step's card is drawn)."""
    at.session_state["open_step"] = k
    return run(at)


def new_app(skip_onboarding=True):
    """The app as a returning visitor sees it (demo learner), or as a first-time visitor (area picker)."""
    at = AppTest.from_file("../app.py", default_timeout=30)
    if skip_onboarding:
        at.session_state["onboarding"] = False
    return at


def no_keys(monkeypatch):
    for v in ("ANTHROPIC_API_KEY", "OPENROUTER_API_KEY", "OPENAI_API_KEY", "POLYMATH_API_KEY"):
        monkeypatch.delenv(v, raising=False)


def button(at, label):
    return [b for b in at.button if b.label == label][0]


def test_demo_mode_renders_all_tabs(monkeypatch):
    for _v in ("ANTHROPIC_API_KEY", "OPENROUTER_API_KEY", "OPENAI_API_KEY", "POLYMATH_API_KEY"):
        monkeypatch.delenv(_v, raising=False)
    at = run(new_app())
    assert len(at.tabs) == 6
    md = " ".join(m.value for m in at.markdown)
    assert "The Merchant" in md and "All 11 types" in md


def test_demo_quiz_and_close_day(monkeypatch):
    for _v in ("ANTHROPIC_API_KEY", "OPENROUTER_API_KEY", "OPENAI_API_KEY", "POLYMATH_API_KEY"):
        monkeypatch.delenv(_v, raising=False)
    at = open_step(run(new_app()), "fin")
    radios = [r for r in at.radio if r.key and r.key.startswith("q-fin-")]
    assert len(radios) == 3
    for r, ans in zip(radios, [0, 1, 1]):
        r.set_value(ans)
    [b for b in at.button if b.label == "Check answers" and "quiz-fin-" in (b.key or "")][0].click()
    run(at)
    learner = at.session_state["learner"]
    assert learner["log"][-1]["domain"] == "fin" and "3/3" in learner["log"][-1]["text"]
    [b for b in at.button if b.label.startswith("Close out Day")][0].click()
    run(at)
    assert at.session_state["learner"]["history"][-1]["day"] == 32


def test_live_paths_with_fake_llm(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-not-real")
    monkeypatch.setattr(polymath.llm, "make_llm", lambda *a, **k: FakeLLM())
    at = run(new_app())
    # Council issues adjustments
    [b for b in at.button if b.label == "Convene the council"][0].click()
    run(at)
    L = at.session_state["learner"]
    assert L["council"]["adjustments"]["fin"] == "Harder questions on cash flow."
    assert L["adjustments"]["comm"]["applied"] is False
    # Next plans must apply them
    [b for b in at.button if b.label == "Generate today's plan with agents"][0].click()
    settle(run(at))
    L = at.session_state["learner"]
    assert L["plans"]["fin"]["reading"]["title"].startswith("Agent-written")
    assert L["adjustments"]["fin"]["applied"] is True
    assert len(L["plan_history"]["fin"]) == 1
    # Graded writing
    open_step(at, "comm")
    ta = [t for t in at.text_area if t.key and t.key.startswith("t-comm-")][0]
    ta.set_value("Cash flow shows the money a company actually keeps. Profit can include sales not yet paid. "
                 "So cash tells you whether bills can be paid.")
    [b for b in at.button if b.label == "Grade with Rhetoric coach"][0].click()
    run(at)
    res = at.session_state["learner"]["done"]["comm"]["ex"]
    assert res["mode"] == "live" and res["clarity"] == 4


def test_compare_tab_research_and_gap_button(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-not-real")
    monkeypatch.setattr(polymath.llm, "make_llm", lambda *a, **k: FakeLLM())
    at = run(new_app())
    sb = [s for s in at.selectbox if s.label == "Compare with"][0]
    assert "b-" in sb.value  # starts on the closest built-in role model
    [t for t in at.text_input if t.label == "Public figure's name"][0].set_value("Lisa Su")
    [b for b in at.button if b.label == "Research and rate"][0].click()
    run(at)
    L = at.session_state["learner"]
    assert L["people"][0]["name"] == "Lisa Su" and L["compare_with"] == "p-lisa-su"
    assert "phys" not in L["people"][0]["v"] and L["people"][0]["sources"]
    md = " ".join(m.value for m in at.markdown)
    assert "Lisa Su" in md and "Source A" in md
    gap_btn = [b for b in at.button if b.label.startswith("Ask the ")][0]
    gap_btn.click()
    run(at)
    adj = at.session_state["learner"]["adjustments"]
    assert any("Lisa Su" in v["text"] for v in adj.values())


def test_featured_people_cards_and_pins(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-not-real")
    fake = FakeLLM()
    monkeypatch.setattr(polymath.llm, "make_llm", lambda *a, **k: fake)
    at = run(new_app())
    # Ten pre-researched people, each a card that jumps to that person without any research call.
    cards = [b for b in at.button if b.key and b.key.startswith("go-f-")]
    assert len(cards) == 10
    [b for b in at.button if b.key == "go-f-elon-musk"][0].click()
    run(at)
    assert at.session_state["learner"]["compare_with"] == "f-elon-musk" and not any("research agent" in c for c in fake.calls)
    assert not any(r == "Fitness" for d in at.dataframe if "Gap" in d.value for r in d.value["Area"])
    # Typing a pre-researched name jumps there too, without spending a research call.
    [t for t in at.text_input if t.label == "Public figure's name"][0].set_value("morris chang")
    [b for b in at.button if b.label == "Research and rate"][0].click()
    run(at)
    assert at.session_state["learner"]["compare_with"] == "f-morris-chang" and not any("research agent" in c for c in fake.calls)
    # Pin Musk: he moves to the front of the cards and the menu.
    [b for b in at.button if b.key == "pin-f-elon-musk"][0].click()
    run(at)
    L = at.session_state["learner"]
    assert L["pinned"] == ["f-elon-musk"]
    keys = [b.key for b in at.button if b.key and b.key.startswith("go-")]
    assert keys[0] == "go-f-elon-musk"
    sb = [s for s in at.selectbox if s.label == "Compare with"][0]
    assert sb.options[0].startswith("📌 Elon Musk")
    [b for b in at.button if b.key == "pin-f-elon-musk"][0].click()
    run(at)
    assert at.session_state["learner"]["pinned"] == []
    # Pin the person on screen with the button beside the summary.
    [b for b in at.button if b.key == "pin-current"][0].click()
    run(at)
    assert at.session_state["learner"]["pinned"] == ["f-morris-chang"]


def test_old_research_of_a_featured_person_moves_to_the_stored_profile(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-not-real")
    monkeypatch.setattr(polymath.llm, "make_llm", lambda *a, **k: FakeLLM())
    at = new_app()
    run(at)
    L = at.session_state["learner"]
    L["people"] = [{"id": "p-morris-chang", "name": "Morris Chang", "years": "1931–", "known_for": "x",
                    "v": {"comm": 85, "soft": 88, "phys": None, "lead": 90, "fin": 90, "crea": 86},
                    "evidence": {}, "confidence": "high", "sources": [], "custom": True}]
    L["compare_with"] = "p-morris-chang"
    run(at)
    assert at.session_state["learner"]["compare_with"] == "f-morris-chang"
    sb = [s for s in at.selectbox if s.label == "Compare with"][0]
    assert sum("Morris Chang" in o for o in sb.options) == 1


def test_sign_in_button_when_google_is_configured(monkeypatch):
    for _v in ("ANTHROPIC_API_KEY", "OPENROUTER_API_KEY", "OPENAI_API_KEY", "POLYMATH_API_KEY"):
        monkeypatch.delenv(_v, raising=False)
    at = new_app()
    at.secrets["auth"] = {"redirect_uri": "http://localhost:8501/oauth2callback", "cookie_secret": "x",
                          "google": {"client_id": "x", "client_secret": "x",
                                     "server_metadata_url": "https://accounts.google.com/.well-known/openid-configuration"}}
    run(at)
    assert any(b.label == "Sign in with Google" for b in at.button)


def test_pasted_openrouter_key_selects_openrouter(monkeypatch):
    for v in ("ANTHROPIC_API_KEY", "OPENROUTER_API_KEY", "OPENAI_API_KEY", "POLYMATH_API_KEY"):
        monkeypatch.delenv(v, raising=False)
    seen = {}

    def fake_make(provider, key, model=None, base_url=None):
        seen.update(provider=provider, model=model)
        f = FakeLLM()
        f.provider, f.can_search = provider, provider != "compatible"
        return f
    monkeypatch.setattr(polymath.llm, "make_llm", fake_make)
    at = run(new_app())
    [t for t in at.text_input if t.key == "api_key"][0].set_value("sk-or-test")
    run(at)
    run(at)  # second run picks up the prefilled model field
    assert seen["provider"] == "openrouter"
    assert any(t.key == "model_name" and t.value == "openrouter/auto" for t in at.text_input)
    assert any("OpenRouter" in s.value for s in at.success)


def click(at, key):
    at.button(key=key).click()
    return run(at)


def walk_to_topics(at, name="Yarin"):
    """Start screen → name → the first area's topic bubbles, for a visitor who isn't signed in."""
    click(at, "ob-begin")
    at.text_input(key="ob-name").set_value(name)
    return click(at, "ob-next")


def pick_topics(at, first=None):
    """Pick the first topic in every remaining area (and optionally set the first area's topics yourself)."""
    while at.session_state["ob"]["step"] == "topics":
        a = AREAS[at.session_state["ob"]["ti"]]
        if not at.session_state["ob"]["topics"].get(a):
            click(at, f"bub-ob-{a}-0")
        click(at, "ob-next")


def finish_setup(at, intensity="standard"):
    """Skip the placement test, pick an intensity, skip the key if asked, and start."""
    if at.session_state["ob"]["step"] == "placement":
        click(at, "opt-plc-no")
    click(at, f"opt-int-{intensity}")
    if at.session_state["ob"]["step"] == "key":
        click(at, "ob-skip")
    assert at.session_state["ob"]["step"] == "ready"
    return click(at, "ob-next")


def test_first_visit_shows_start_screen_then_demo(monkeypatch):
    no_keys(monkeypatch)
    at = run(new_app(skip_onboarding=False))
    assert len(at.tabs) == 0
    assert [b.key for b in at.button if b.key and b.key.startswith("ob-")][:2] == ["ob-begin", "ob-demo"]
    click(at, "ob-demo")
    assert len(at.tabs) == 6 and at.session_state["learner"]["demo"]


def test_topic_bubbles_one_area_per_screen_with_weights_and_own_topic(monkeypatch):
    no_keys(monkeypatch)
    at = walk_to_topics(run(new_app(skip_onboarding=False)))
    o = lambda: at.session_state["ob"]
    assert o()["step"] == "topics" and o()["ti"] == 0
    keys = {b.key for b in at.button if b.key and b.key.startswith("bub-ob-comm-")}
    assert len(keys) == len(TOPICS["comm"]) + 1  # ten-plus topics and the add bubble
    assert at.button(key="ob-next").disabled
    click(at, "bub-ob-comm-1")                      # Public speaking: 1 dot
    click(at, "bub-ob-comm-1")                      # 2 dots
    for _ in range(3):
        click(at, "bub-ob-comm-0")                  # Clear writing: 3 dots
    for _ in range(6):
        click(at, "bub-ob-comm-5")                  # 1..5 then off again
    assert o()["topics"]["comm"] == {"Public speaking": 2, "Clear writing": 3}
    assert at.button(key="bub-ob-comm-0").label == "Clear writing ●●●"
    # Add your own topic under Communication
    click(at, "bub-ob-comm-add")
    assert o()["step"] == "own_topic"
    at.text_input(key="ob-own-topic").set_value("Japanese")
    click(at, "ob-next")
    assert o()["step"] == "topics" and o()["own"]["comm"] == ["Japanese"]
    assert at.button(key=f"bub-ob-comm-{len(TOPICS['comm'])}").label == "Japanese ●●●"
    assert any("Your mix" in c.value and "Japanese" in c.value for c in at.caption)
    click(at, "ob-next")
    assert o()["ti"] == 1  # next area: Technology
    pick_topics(at)
    assert o()["step"] == "placement"
    assert any("quick test" in m.value for m in at.markdown)
    click(at, "opt-plc-no")                         # skip the test: everything starts at 50
    click(at, "opt-int-light")
    assert o()["step"] == "key"
    click(at, "ob-skip")
    click(at, "ob-next")
    L = at.session_state["learner"]
    assert L["selected"] == AREAS and L["intensity"] == "light"
    assert L["topics"]["comm"] == {"Public speaking": 2, "Clear writing": 3, "Japanese": 3}
    assert L["own_topics"]["comm"] == ["Japanese"] and L["topics"]["soft"] == {TOPICS["soft"][0]: 1}
    assert all(L["history"][0]["s"][a] == 50 for a in AREAS)
    assert len(at.tabs) == 6
    assert not any("No type yet" in m.value for m in at.markdown)


def test_back_buttons_keep_answers(monkeypatch):
    no_keys(monkeypatch)
    at = walk_to_topics(run(new_app(skip_onboarding=False)))
    click(at, "bub-ob-comm-2")
    click(at, "ob-next")
    click(at, "ob-back")
    assert at.session_state["ob"]["ti"] == 0 and at.button(key="bub-ob-comm-2").label.endswith("●")
    pick_topics(at)
    click(at, "opt-plc-yes")
    click(at, "opt-q-1")
    click(at, "ob-back")
    assert at.session_state["ob"]["qi"] == 0 and at.button(key="opt-q-1").label.startswith("✓")
    click(at, "ob-back")
    assert at.session_state["ob"]["step"] == "placement"
    click(at, "ob-back")
    assert at.session_state["ob"]["step"] == "topics" and at.session_state["ob"]["ti"] == 4


def test_key_screen_connects_for_this_session(monkeypatch):
    no_keys(monkeypatch)
    monkeypatch.setattr(polymath.llm, "make_llm", lambda *a, **k: FakeLLM())
    at = walk_to_topics(run(new_app(skip_onboarding=False)))
    pick_topics(at)
    click(at, "opt-plc-no")
    click(at, "opt-int-standard")
    at.text_input(key="ob-key").set_value("sk-ant-api03-test-key-1111")
    click(at, "ob-next")
    assert at.session_state["ob"]["step"] == "ready" and at.session_state["api_key"] == "sk-ant-api03-test-key-1111"
    click(at, "ob-next")
    assert any("Live agents on" in s.value for s in at.success)


def test_live_tasks_follow_the_chosen_topics(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-not-real")
    fake = FakeLLM()
    monkeypatch.setattr(polymath.llm, "make_llm", lambda *a, **k: fake)
    at = walk_to_topics(run(new_app(skip_onboarding=False)))
    click(at, "bub-ob-comm-add")
    at.text_input(key="ob-own-topic").set_value("Japanese")
    click(at, "ob-next")
    click(at, "ob-next")
    while at.session_state["ob"]["step"] == "topics":
        a = AREAS[at.session_state["ob"]["ti"]]
        click(at, f"bub-ob-{a}-{TOPICS['lead'].index('Negotiation') if a == 'lead' else 0}")
        click(at, "ob-next")
    finish_setup(at)  # live, so there is no key screen
    settle(at)        # the coaches build Day 1 in the background
    L = at.session_state["learner"]
    assert L["plans"]["comm"]["topic"] == "Japanese" and L["plans"]["lead"]["topic"] in ("Negotiation", "Giving feedback")
    assert L["plans"]["lead"]["kind"] == "lead" and "phys" not in L["plans"]
    assert any("Today's topic: Japanese" in p for p in fake.calls)
    assert L["topic_counts"]["comm"] == {"Japanese": 1}
    assert "Topic · Japanese" in " ".join(m.value for m in open_step(at, "comm").markdown)
    assert f"Topic · {L['plans']['lead']['topic']}" in " ".join(m.value for m in open_step(at, "lead").markdown)


def test_login_screen_when_google_is_set_up(monkeypatch):
    no_keys(monkeypatch)
    at = new_app(skip_onboarding=False)
    at.secrets["auth"] = AUTH_SECRETS
    run(at)
    assert at.button(key="ob-google").label == "Continue with Google"
    assert at.button(key="ob-demo") and at.button(key="ob-guest")


def test_signed_in_user_skips_to_areas_or_to_today(monkeypatch, tmp_path):
    from polymath import store
    db = tmp_path / "p.db"
    signed_in_app(monkeypatch, db)  # sets up the signed-in user, database and secret
    at2 = AppTest.from_file("../app.py", default_timeout=30)
    at2.secrets["auth"] = AUTH_SECRETS
    run(at2)
    assert at2.session_state["ob"]["step"] == "topics"  # no start screen, no name question
    assert any("Hi Yarin" in m.value and "work on in Communication" in m.value for m in at2.markdown)
    # Someone with saved progress goes straight to today's training
    learner = S.new_learner("Yarin", ["comm", "fin", "lead"], "standard", {})
    store.save(learner, "yarin@example.com")
    at3 = AppTest.from_file("../app.py", default_timeout=30)
    at3.secrets["auth"] = AUTH_SECRETS
    run(at3)
    assert len(at3.tabs) == 6 and not at3.session_state["onboarding"]


def test_setup_edits_topics_and_weights(monkeypatch):
    no_keys(monkeypatch)
    at = run(new_app())
    L = at.session_state["learner"]
    first = TOPICS["comm"][0]
    before = L["topics"]["comm"].get(first, 0)
    click(at, "bub-s-comm-0")
    assert at.session_state["learner"]["topics"]["comm"].get(first, 0) == (before + 1 if before < 5 else 0)
    at.text_input(key="own-topic-comm").set_value("Japanese")
    button(at, "Add").click()
    run(at)
    assert at.session_state["learner"]["own_topics"]["comm"] == ["Japanese"]
    assert at.session_state["learner"]["topics"]["comm"]["Japanese"] == 3
    # The last topic in an area can't be removed
    at.session_state["learner"]["topics"]["comm"] = {first: 5}
    run(at)
    click(at, "bub-s-comm-0")
    assert at.session_state["learner"]["topics"]["comm"] == {first: 5}
    assert any("at least one topic" in w.value for w in at.warning)


def test_council_coaches_reply_to_each_other(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-not-real")
    monkeypatch.setattr(polymath.llm, "make_llm", lambda *a, **k: FakeLLM())
    at = run(new_app())
    button(at, "Convene the council").click()
    run(at)
    rep = at.session_state["learner"]["council"]
    assert rep["replies"] and all(r["from"] != r["to"] for r in rep["replies"])
    assert {r["to"] for r in rep["replies"]} <= {"comm", "crea"}
    assert any("Coaches' replies" in m.value for m in at.markdown)


def test_areas_added_in_an_earlier_version_can_be_deleted(monkeypatch):
    no_keys(monkeypatch)
    at = new_app()
    learner = S.demo_learner()
    S.add_custom_area(learner, "Guitar", "", "practice", 20)
    at.session_state["learner"] = learner
    run(at)
    assert any("Areas you added earlier" in m.value for m in at.markdown)
    button(at, "Delete Guitar").click()
    run(at)
    assert "x-guitar" not in at.session_state["learner"]["custom_areas"]


AUTH_SECRETS = {"redirect_uri": "http://localhost:8501/oauth2callback", "cookie_secret": "x",
                "google": {"client_id": "x", "client_secret": "x",
                           "server_metadata_url": "https://accounts.google.com/.well-known/openid-configuration"}}


def signed_in_app(monkeypatch, db, email="yarin@example.com"):
    """A visit by a signed-in Google user, with a local database and an encryption secret set."""
    no_keys(monkeypatch)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("POLYMATH_DB_PATH", str(db))
    monkeypatch.setenv("POLYMATH_ENCRYPTION_KEY", "k" * 48)
    monkeypatch.setattr(polymath.auth, "user", lambda: {"email": email, "name": "Yarin"})
    monkeypatch.setattr(polymath.llm, "make_llm", lambda *a, **k: FakeLLM())
    at = new_app()
    at.secrets["auth"] = AUTH_SECRETS
    return at


def test_signed_in_user_saves_key_and_it_is_used_on_the_next_visit(monkeypatch, tmp_path):
    from polymath import store
    db = tmp_path / "p.db"
    at = run(signed_in_app(monkeypatch, db))
    assert not any(b.label == "Save key to my account" for b in at.button)  # nothing pasted yet
    [t for t in at.text_input if t.key == "api_key"][0].set_value("sk-ant-api03-test-key-9876")
    run(at)
    button(at, "Save key to my account").click()
    run(at)
    token = store.load_key("yarin@example.com")
    assert token and "test-key" not in token
    assert at.session_state["api_key"] == ""  # the key no longer sits in the page
    assert any("Saved to your account" in m.value and "sk-ant-…9876" in m.value for m in at.markdown)

    # Next visit: no key pasted, the saved one is used
    at2 = run(signed_in_app(monkeypatch, db))
    assert any("Live agents on" in s.value for s in at2.success)
    assert at2.session_state["_saved_key"]["key"] == "sk-ant-api03-test-key-9876"

    # Another account can't use it
    at3 = run(signed_in_app(monkeypatch, db, email="someone@else.com"))
    assert not any("Live agents on" in s.value for s in at3.success)

    monkeypatch.setattr(polymath.auth, "user", lambda: {"email": "yarin@example.com", "name": "Yarin"})
    button(at2, "Delete saved key").click()
    run(at2)
    assert store.load_key("yarin@example.com") is None
    assert not any("Live agents on" in s.value for s in at2.success)


def test_save_key_hidden_without_encryption_secret(monkeypatch, tmp_path):
    at = signed_in_app(monkeypatch, tmp_path / "p.db")
    monkeypatch.delenv("POLYMATH_ENCRYPTION_KEY")
    run(at)
    [t for t in at.text_input if t.key == "api_key"][0].set_value("sk-ant-api03-test-key-9876")
    run(at)
    assert not any(b.label == "Save key to my account" for b in at.button)
    assert any("isn't set up" in c.value for c in at.caption)


def test_privacy_page_opens_without_signing_in(monkeypatch):
    no_keys(monkeypatch)
    at = new_app(skip_onboarding=False)
    at.query_params["page"] = "privacy"
    run(at)
    assert any("What we get from Google" in m.value for m in at.markdown) and len(at.tabs) == 0


def test_delete_my_data_removes_progress_and_key(monkeypatch, tmp_path):
    from polymath import store, vault
    db = tmp_path / "p.db"
    at = signed_in_app(monkeypatch, db)
    store.save(S.new_learner("Yarin", ["comm", "fin", "lead"], "standard", {}), "yarin@example.com")
    store.save_key("yarin@example.com", vault.seal("yarin@example.com", {"provider": "anthropic", "key": "sk-ant-x-1234567"}))
    run(at)
    button(at, "Delete everything, key included").click()
    run(at)
    assert store.load("yarin@example.com") is None and store.load_key("yarin@example.com") is None
    assert at.session_state["onboarding"]


def test_delete_progress_but_keep_the_key(monkeypatch, tmp_path):
    from polymath import store, vault
    db = tmp_path / "p.db"
    at = signed_in_app(monkeypatch, db)
    store.save(S.new_learner("Yarin", ["comm", "fin", "lead"], "standard", {}), "yarin@example.com")
    store.save_key("yarin@example.com", vault.seal("yarin@example.com", {"provider": "anthropic", "key": "sk-ant-x-1234567"}))
    run(at)
    button(at, "Delete my progress, keep my key").click()
    run(at)
    assert store.load("yarin@example.com") is None
    assert store.load_key("yarin@example.com")                       # the encrypted key is still saved
    assert at.session_state["onboarding"] and at.session_state["_saved_key"]
    assert any("still on your account" in t.value for t in at.toast)
    run(at)
    assert store.load("yarin@example.com") is None                  # nothing is saved again until setup is done


def test_radar_shows_six_areas_and_topics_have_their_own_scores(monkeypatch):
    no_keys(monkeypatch)
    at = new_app()
    learner = S.demo_learner()
    S.add_custom_area(learner, "Japanese", "", "quiz", 30)
    at.session_state["learner"] = learner
    run(at)
    figs = [json.loads(c.proto.spec) for c in at.get("plotly_chart")]
    radar_fig = next(f for f in figs if f["data"][-1].get("name", "").startswith("Today"))  # Progress radar
    assert set(radar_fig["data"][-1]["theta"][:5]) == {"Communication", "Technology", "People", "Reasoning",
                                                     "Creativity"} and "Japanese" not in radar_fig["data"][-1]["theta"]
    assert "Fitness" not in json.dumps(figs)
    assert any("Inside each area" in m.value for m in at.markdown)
    # Move the old area into Communication as a topic; its score comes along
    at.selectbox(key="move-to-x-japanese").set_value("comm")
    button(at, "Move as a topic").click()
    run(at)
    L = at.session_state["learner"]
    assert "x-japanese" not in L["custom_areas"] and L["topic_scores"]["comm"]["Japanese"]["score"] == 30


def test_finishing_a_task_scores_its_topic(monkeypatch):
    s = S.new_learner("Y", AREAS, "standard", {"fin": 50})
    s["plans"]["fin"]["topic"] = "Investing"
    S.apply_activity(s, "fin", 100, "Quiz 3/3", 20)
    ts = s["topic_scores"]["fin"]["Investing"]
    assert ts["first"] == 50 and ts["score"] > 50 and ts["sessions"] == 1
    assert S.topic_table(s, "fin")[0]["topic"] == "Investing"


def test_reading_shows_longer_note_links_and_web_search(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-not-real")
    fake = FakeLLM()
    fake.can_search = True
    monkeypatch.setattr(polymath.llm, "make_llm", lambda *a, **k: fake)
    monkeypatch.setattr(agents, "link_status", lambda url, timeout=4.0: 404 if url.endswith("404") else 200)
    at = run(new_app())
    html_ = " ".join(m.value for m in at.markdown)
    assert "Put the conclusion and the request in the first two sentences" in html_   # longer note
    assert "hbr.org/2016/11/how-to-write-email-with-military-precision" in html_          # stored link
    assert "Search the web for" not in html_          # only a fallback when there are no articles
    btn = [b for b in at.button if b.label == "Find articles for my level"][0]
    area = btn.key.split("-")[1]
    btn.click()
    run(at)
    r = at.session_state["learner"]["plans"][area]["reading"]
    assert [x["url"] for x in r["links"]] == ["https://example.com/found"] and r["searched"]
    assert r["links"][0]["level"] == "intermediate" and r["links"][0]["why"]
    html_ = " ".join(m.value for m in at.markdown)
    assert "Picked for you" in html_ and "Shows the idea with worked examples." in html_ and "~8 min" in html_
    assert not [b for b in at.button if b.key == btn.key]   # searched once per note


def test_new_plans_come_with_articles_for_the_learners_level(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-not-real")
    fake = FakeLLM()
    fake.can_search = True
    monkeypatch.setattr(polymath.llm, "make_llm", lambda *a, **k: fake)
    monkeypatch.setattr(agents, "link_status", lambda url, timeout=4.0: 404 if url.endswith("404") else 200)
    at = run(new_app())
    [b for b in at.button if b.label == "Generate today's plan with agents"][0].click()
    settle(run(at))
    L = at.session_state["learner"]
    searches = [c for c in fake.calls if "picked for them" in c]
    assert len(searches) == len(L["selected"])
    assert any("advanced" in c or "intermediate" in c or "beginner" in c for c in searches)
    for a in L["selected"]:
        r = L["plans"][a]["reading"]
        assert r["searched"] and r["links"][0]["url"] == "https://example.com/found"


def test_day_night_switch_keeps_the_session(monkeypatch):
    no_keys(monkeypatch)
    at = run(new_app())
    toggle = [w for w in at.get("button_group") if w.label == "Appearance"][0]
    assert toggle.value == ["Day"] or toggle.value == "Day"
    at.session_state["learner"]["name"] = "Kept"
    toggle.set_value("Night").run()
    html_ = [h.proto.body for h in at.get("html")]
    assert any("stActiveTheme-" in h and "'Dark'" in h and "restore" in h for h in html_)
    token = next(h.split("searchParams.set('restore', '")[1].split("'")[0] for h in html_ if "restore" in h)
    # After the reload, a new session picks the parked state back up.
    at2 = new_app()
    at2.query_params["restore"] = token
    run(at2)
    assert at2.session_state["learner"]["name"] == "Kept"
    assert "restore" not in at2.query_params


def test_placement_test_sets_starting_scores(monkeypatch):
    from polymath.placement import PLACEMENT
    no_keys(monkeypatch)
    at = walk_to_topics(run(new_app(skip_onboarding=False)))
    pick_topics(at)
    click(at, "opt-plc-yes")
    seen = []
    # Everything right in Reasoning, nothing right in Creativity, easy + medium right elsewhere.
    while at.session_state["ob"]["step"] == "test":
        q = PLACEMENT[at.session_state["ob"]["qi"]]
        seen.append(q["area"])
        if q["area"] == "crea":
            click(at, "ob-q-skip")
        elif q["area"] == "fin" or q["level"] != "hard":
            click(at, f"opt-q-{q['answer']}")
        else:
            click(at, f"opt-q-{(q['answer'] + 1) % len(q['options'])}")
    assert len(seen) == len(PLACEMENT) == 15
    assert at.session_state["ob"]["step"] == "test_result"
    start = at.session_state["ob"]["start"]
    assert start == {"comm": 50, "soft": 50, "lead": 50, "fin": 70, "crea": 30}
    click(at, "ob-next")
    finish_setup(at)
    L = at.session_state["learner"]
    assert L["history"][0]["s"] == {a: float(v) for a, v in start.items()}



def test_today_is_a_checklist_with_one_step_open(monkeypatch):
    no_keys(monkeypatch)
    at = run(new_app())
    steps = [b for b in at.button if b.key and b.key.startswith("step-")]
    assert [b.key for b in steps] == ["step-comm", "step-soft", "step-lead", "step-fin", "step-crea", "step-game"]
    assert any("0 of 6 done" in m.value for m in at.markdown)
    assert len([e for e in at.expander if e.label.startswith("Read ·")]) == 1      # only the open card is drawn
    [b for b in at.button if b.key == "step-fin"][0].click()
    run(at)
    assert [r for r in at.radio if r.key and r.key.startswith("q-fin-")] and not [r for r in at.radio if r.key and r.key.startswith("l-")]
    [b for b in at.button if b.key == "step-fin"][0].click()            # tapping the open step folds it
    run(at)
    assert not [r for r in at.radio if r.key and r.key.startswith("q-fin-")]


def test_closing_a_day_builds_the_next_day_in_the_background(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-not-real")
    monkeypatch.setattr(polymath.llm, "make_llm", lambda *a, **k: FakeLLM())
    at = run(new_app())
    old_title = at.session_state["learner"]["plans"]["fin"]["reading"]["title"]
    [b for b in at.button if b.label.startswith("Close out Day")][0].click()
    run(at)
    L = at.session_state["learner"]
    assert S.day(L) == 32
    settle(at)
    L = at.session_state["learner"]
    assert all(L["plan_day"][a] == 32 for a in L["selected"])
    assert L["plans"]["fin"]["reading"]["title"] != old_title
    assert any("1 of 6 done" in m.value or "0 of 6 done" in m.value for m in at.markdown)


def test_score_message_after_a_task(monkeypatch):
    no_keys(monkeypatch)
    at = open_step(run(new_app()), "fin")
    for r, ans in zip([r for r in at.radio if r.key and r.key.startswith("q-fin-")],
                      [q["answer"] for q in at.session_state["learner"]["plans"]["fin"]["quiz"]]):
        r.set_value(ans)
    [b for b in at.button if b.label == "Check answers"][0].click()
    run(at)
    toasts = [t.value for t in at.toast]
    assert any("**Reasoning**" in t and ":green[" in t and "expected" in t for t in toasts)
    assert [b for b in at.button if b.key == "next-fin"]



def test_daily_game_is_visual_and_counts_even_when_the_area_is_done(monkeypatch):
    import streamlit_sortables
    no_keys(monkeypatch)
    at = open_step(run(new_app()), "game")
    g = at.session_state["learner"]["game"]
    md = " ".join(m.value for m in at.markdown) + " ".join(c.value for c in at.caption)
    assert "counts in full even if" in md and g["day"] == 31
    a = g["area"]
    S.done(at.session_state["learner"], a)["ex"] = {"detail": "done"}        # the area's own task is already done
    before = at.session_state["learner"]["history"][-1]["s"][a]
    if g["type"] == "chart":
        click(at, f"game-31-chart-pick-{g['options'].index(g['answer'])}")
    else:
        if g["type"] == "sort":
            answer = [{"header": "Takeaways", "items": []}] + [
                {"header": grp, "items": [t["text"] for t in g["tiles"] if t["answer"] == grp]} for grp in g["groups"]]
        elif g["type"] == "order":
            answer = g["steps"]
        else:
            answer = [{"header": "Labels", "items": []}] + [{"header": f"Box {i + 1}", "items": [x]}
                                                           for i, x in enumerate(g["steps"])]
        monkeypatch.setattr(streamlit_sortables, "sort_items", lambda *args, **k: answer)
        run(at)
        click(at, f"game-31-{g['type']}-check")
    L = at.session_state["learner"]
    assert L["game"]["result"]["performance"] == 100 and L["history"][-1]["s"][a] > before
    assert any(":green[" in t.value for t in at.toast)



def test_missed_quiz_questions_come_back_for_review(monkeypatch):
    no_keys(monkeypatch)
    at = open_step(run(new_app()), "fin")
    quiz = at.session_state["learner"]["plans"]["fin"]["quiz"]
    for r, q in zip([r for r in at.radio if r.key and r.key.startswith("q-fin-")], quiz):
        r.set_value((q["answer"] + 1) % 4)                       # all wrong
    [b for b in at.button if b.label == "Check answers"][0].click()
    run(at)
    assert len(at.session_state["learner"]["mistakes"]) == 3
    [b for b in at.button if b.label.startswith("Close out Day")][0].click()
    run(at)
    assert [b for b in at.button if b.key == "step-review"]
    at = open_step(at, "review")
    for r in [r for r in at.radio if r.key and r.key.startswith("rv-")]:
        m = next(m for m in at.session_state["learner"]["mistakes"] if f"rv-{m['id']}" == r.key)
        r.set_value(m["answer"])
    [b for b in at.button if b.label == "Check answers"][0].click()
    run(at)
    ms = at.session_state["learner"]["mistakes"]
    assert all(m["stage"] == 1 and m["due"] == m["missed"] + 3 for m in ms)
    assert any("✅" in m.value for m in at.markdown)



def test_small_fixes(monkeypatch):
    no_keys(monkeypatch)
    at = run(new_app())
    L = at.session_state["learner"]
    # XP today shows the goal in the label, so 180 over an 80 goal reads clearly
    assert any(m.label == "XP today" for m in at.metric) and any("Goal " in (p.proto.text or "") for p in at.get("progress"))
    # Markdown links in a reading summary render as links
    L["plans"]["comm"]["reading"]["summary"] = "See [the guide](https://example.com/guide) first."
    L["plans"]["comm"]["prompt"]["hint"] = "Open with empathy for the reader."
    L["adjustments"]["comm"] = {"text": "Close the gap with Oprah.", "day": 30, "applied": False}
    run(at)
    md = " ".join(m.value for m in at.markdown)
    assert "<a href='https://example.com/guide'" in md and "[the guide]" not in md
    assert [t for t in at.text_area if t.placeholder == "Open with empathy for the reader."]
    assert "Close the gap with Oprah." in " ".join(c.value for c in at.caption)
    # the council note shows on the day it is first seen, not every day after
    [b for b in at.button if b.label.startswith("Close out Day")][0].click()
    run(at)
    assert "Close the gap with Oprah." not in " ".join(c.value for c in at.caption)
    assert at.toast and not any(" 1 days" in t.value for t in at.toast)


def test_charts_fit_small_screens(monkeypatch):
    no_keys(monkeypatch)
    at = run(new_app())
    figs = [json.loads(c.proto.spec) for c in at.get("plotly_chart")]
    line = next(f for f in figs if f["layout"].get("yaxis", {}).get("title", {}).get("text") == "Score")
    assert line["layout"]["yaxis"]["range"] == [0, 105] and line["layout"]["legend"]["orientation"] == "h"
    assert line["layout"]["legend"]["y"] < 0
    radar_ = next(f for f in figs if "polar" in f["layout"])
    assert radar_["layout"]["margin"]["l"] >= 40 and radar_["layout"]["polar"]["domain"]["x"][0] >= 0.15


def test_config_hides_developer_chrome():
    import tomllib
    cfg = tomllib.load(open(__import__("pathlib").Path(__file__).parent.parent / ".streamlit" / "config.toml", "rb"))
    assert cfg["client"]["toolbarMode"] == "minimal" and cfg["theme"]["font"] == "sans-serif"
    assert cfg["theme"]["light"]["borderColor"] and cfg["theme"]["dark"]["borderColor"]
