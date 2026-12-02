"""Run the Streamlit app headless, in demo mode and with a stand-in for Claude."""

import copy
import json

import pytest
from streamlit.testing.v1 import AppTest

import polymath.auth
import polymath.llm
from polymath import state as S
from polymath.areas import AREAS
from polymath.content import SAMPLE_PLANS


class FakeLLM:
    """Returns well-formed replies so the live code paths can be tested without a key."""
    provider = "anthropic"
    can_search = True

    def __init__(self, *a, **k):
        self.calls = []

    def text(self, prompt, **k):
        self.calls.append(prompt)
        return "The data shows steady progress. The Finance tutor could supply topics."

    def json(self, prompt, **k):
        self.calls.append(prompt)
        if "orchestrator" in prompt:
            return {"bridges": [{"areas": ["Financial knowledge", "Communication"], "insight": "Knows more than they can explain.",
                                 "challenge": "Write an 80-word stock pitch."}],
                    "adjustments": {"Communication": "Use finance topics for writing.", "Financial knowledge": "Harder questions on cash flow.",
                                    "Creativity": "Frame idea rounds around business problems.", "Software": "Data structures first.",
                                    "Leadership": "Ask for a written rationale."},
                    "trajectory": "Heading toward an operator-investor shape.", "focus": ["Software: x", "Communication: y", "Finance: z"]}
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
        return (json.dumps({"name": "Morris Chang", "years": "1931–", "known_for": "Founded TSMC.",
                            "ratings": {"Communication": {"score": 70, "evidence": "Speaks often on industry strategy."},
                                        "Software": {"score": 80, "evidence": "Engineer by training."},
                                        "Physical strength": {"score": None, "evidence": "No public evidence."},
                                        "Leadership": {"score": 95, "evidence": "Built TSMC into the largest foundry."},
                                        "Financial knowledge": {"score": 85, "evidence": "Pioneered the foundry business model."},
                                        "Creativity": {"score": 80, "evidence": "Invented the pure-play foundry model."}},
                            "confidence": "high"}),
                [{"url": "https://example.com/a", "title": "Source A"}])

    def check(self):
        return None


def run(at, timeout=30):
    at.run(timeout=timeout)
    assert not at.exception, [e.value for e in at.exception]
    return at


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
    assert "The Merchant" in md and "All 16 types" in md


def test_demo_quiz_and_close_day(monkeypatch):
    for _v in ("ANTHROPIC_API_KEY", "OPENROUTER_API_KEY", "OPENAI_API_KEY", "POLYMATH_API_KEY"):
        monkeypatch.delenv(_v, raising=False)
    at = run(new_app())
    radios = [r for r in at.radio if r.key and r.key.startswith("q-fin-")]
    assert len(radios) == 3
    for r, ans in zip(radios, [0, 1, 1]):
        r.set_value(ans)
    btn = [b for b in at.button if b.label == "Check answers"]
    btn[1].click()  # Software card comes first, then Finance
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
    run(at)
    L = at.session_state["learner"]
    assert L["plans"]["fin"]["reading"]["title"].startswith("Agent-written")
    assert L["adjustments"]["fin"]["applied"] is True
    assert len(L["plan_history"]["fin"]) == 1
    # Graded writing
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
    [t for t in at.text_input if t.label == "Public figure's name"][0].set_value("Morris Chang")
    [b for b in at.button if b.label == "Research and rate"][0].click()
    run(at)
    L = at.session_state["learner"]
    assert L["people"][0]["name"] == "Morris Chang" and L["compare_with"] == "p-morris-chang"
    assert L["people"][0]["v"]["phys"] is None and L["people"][0]["sources"]
    md = " ".join(m.value for m in at.markdown)
    assert "Morris Chang" in md and "Source A" in md
    gap_btn = [b for b in at.button if b.label.startswith("Ask the ")][0]
    gap_btn.click()
    run(at)
    adj = at.session_state["learner"]["adjustments"]
    assert any("Morris Chang" in v["text"] for v in adj.values())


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


def walk_to_areas(at, name="Yarin"):
    """Start screen → name → area bubbles, for a visitor who isn't signed in."""
    click(at, "ob-begin")
    at.text_input(key="ob-name").set_value(name)
    return click(at, "ob-next")


def finish_setup(at, level=2, intensity="standard"):
    """Answer every level question, pick an intensity, skip the key if asked, and start."""
    while at.session_state["ob"]["step"] == "level":
        click(at, f"opt-lvl-{level}")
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


def test_one_question_per_screen_with_bubbles_and_own_area(monkeypatch):
    no_keys(monkeypatch)
    at = walk_to_areas(run(new_app(skip_onboarding=False)))
    assert at.session_state["ob"]["step"] == "areas"
    assert {b.key for b in at.button if b.key and b.key.startswith("bub-")} == {f"bub-{a}" for a in AREAS} | {"bub-add"}
    assert at.button(key="ob-next").disabled
    for a in ("comm", "fin"):
        click(at, f"bub-{a}")
    click(at, "bub-crea")
    click(at, "bub-crea")  # tapping again deselects
    assert at.session_state["ob"]["core"] == ["comm", "fin"]
    # Add an area of your own: name, goal, format, one screen each
    click(at, "bub-add")
    at.text_input(key="ob-own-name").set_value("Guitar")
    click(at, "ob-next")
    at.text_input(key="ob-own-goal").set_value("Fingerstyle songs")
    click(at, "ob-next")
    click(at, "opt-fmt-practice")
    assert at.session_state["ob"]["step"] == "areas" and at.button(key="bub-own0").label == "✓ Guitar"
    assert not at.button(key="ob-next").disabled
    click(at, "ob-next")
    # One level question per area, in order
    asked = []
    while at.session_state["ob"]["step"] == "level":
        asked.append(next(m.value for m in at.markdown if "How would you rate" in m.value))
        click(at, "opt-lvl-1" if "Guitar" in asked[-1] else "opt-lvl-2")
    assert ["Communication" in asked[0], "Financial knowledge" in asked[1], "Guitar" in asked[2]] == [True] * 3
    click(at, "opt-int-light")
    assert at.session_state["ob"]["step"] == "key"  # no key yet, so the app asks for one
    click(at, "ob-skip")
    click(at, "ob-next")
    L = at.session_state["learner"]
    assert L["name"] == "Yarin" and L["intensity"] == "light" and L["selected"] == ["comm", "fin", "x-guitar"]
    assert L["history"][0]["s"]["comm"] == 50 and L["history"][0]["s"]["x-guitar"] == 30
    assert L["custom_areas"]["x-guitar"]["focus"] == "Fingerstyle songs"
    assert len(at.tabs) == 6
    md = " ".join(m.value for m in at.markdown)
    assert "No type yet" in md and "Not yet" in md  # only two core areas, so no type
    # The practice log moves the new area's score
    [n for n in at.number_input if n.key and n.key.startswith("pm-x-guitar")][0].set_value(20)
    [x for x in at.select_slider if x.key and x.key.startswith("pq-x-guitar")][0].set_value(4)
    button(at, "Log practice").click()
    run(at)
    L = at.session_state["learner"]
    assert L["log"][-1]["domain"] == "x-guitar" and S.score(L, "x-guitar") > 30


def test_back_buttons_keep_answers(monkeypatch):
    no_keys(monkeypatch)
    at = walk_to_areas(run(new_app(skip_onboarding=False)))
    for a in ("comm", "fin", "lead"):
        click(at, f"bub-{a}")
    click(at, "ob-next")
    click(at, "opt-lvl-4")
    click(at, "ob-back")
    assert at.session_state["ob"]["li"] == 0 and at.button(key="opt-lvl-4").label.startswith("✓")
    click(at, "ob-back")
    assert at.session_state["ob"]["step"] == "areas" and set(at.session_state["ob"]["core"]) == {"comm", "fin", "lead"}


def test_key_screen_connects_for_this_session(monkeypatch):
    no_keys(monkeypatch)
    monkeypatch.setattr(polymath.llm, "make_llm", lambda *a, **k: FakeLLM())
    at = walk_to_areas(run(new_app(skip_onboarding=False)))
    for a in ("comm", "fin", "lead"):
        click(at, f"bub-{a}")
    click(at, "ob-next")
    while at.session_state["ob"]["step"] == "level":
        click(at, "opt-lvl-2")
    click(at, "opt-int-standard")
    at.text_input(key="ob-key").set_value("sk-ant-api03-test-key-1111")
    click(at, "ob-next")
    assert at.session_state["ob"]["step"] == "ready" and at.session_state["api_key"] == "sk-ant-api03-test-key-1111"
    click(at, "ob-next")
    assert any("Live agents on" in s.value for s in at.success)


def test_onboarding_live_writes_tasks_for_own_area(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-not-real")
    monkeypatch.setattr(polymath.llm, "make_llm", lambda *a, **k: FakeLLM())
    at = walk_to_areas(run(new_app(skip_onboarding=False)))
    for a in ("comm", "fin", "lead"):
        click(at, f"bub-{a}")
    click(at, "bub-add")
    at.text_input(key="ob-own-name").set_value("Japanese")
    click(at, "ob-next")
    click(at, "ob-skip")
    click(at, "opt-fmt-quiz")
    click(at, "ob-next")
    finish_setup(at)  # live, so there is no key screen
    L = at.session_state["learner"]
    plan = L["plans"]["x-japanese"]
    assert not plan.get("pending") and plan["reading"]["title"] == "Keigo basics" and len(plan["quiz"]) == 3
    assert L["plan_history"]["x-japanese"] == []
    md = " ".join(m.value for m in at.markdown)
    assert "Japanese coach" in md and "No type yet" not in md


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
    assert at2.session_state["ob"]["step"] == "areas"  # no start screen, no name question
    assert any("Yarin" in m.value and "get better at" in m.value for m in at2.markdown)
    # Someone with saved progress goes straight to today's training
    learner = S.new_learner("Yarin", ["comm", "fin", "lead"], "standard", {})
    store.save(learner, "yarin@example.com")
    at3 = AppTest.from_file("../app.py", default_timeout=30)
    at3.secrets["auth"] = AUTH_SECRETS
    run(at3)
    assert len(at3.tabs) == 6 and not at3.session_state["onboarding"]


def test_setup_adds_rates_and_deletes_own_area(monkeypatch):
    no_keys(monkeypatch)
    at = run(new_app())
    [t for t in at.text_input if t.label == "Area name"][0].set_value("Japanese")
    [s_ for s_ in at.selectbox if s_.label == "Exercise format"][0].set_value("quiz")
    button(at, "Add area").click()
    run(at)
    L = at.session_state["learner"]
    assert "x-japanese" in L["selected"] and L["plans"]["x-japanese"]["pending"]
    assert all("x-japanese" in h["s"] for h in L["history"])
    infos = " ".join(i.value for i in at.info)
    assert "needs an API key" in infos
    # A core area that was never rated asks for a starting level
    at.session_state["learner"]["rated"].remove("phys")
    run(at)
    sel = [m for m in at.multiselect if m.label == "Areas to train"][0]
    sel.set_value(L["selected"] + ["phys"])
    run(at)
    at.slider(key="start-phys").set_value(70)
    button(at, "Set starting level").click()
    run(at)
    L = at.session_state["learner"]
    assert all(h["s"]["phys"] == 70 for h in L["history"]) and "phys" in L["rated"]
    button(at, "Delete Japanese").click()
    run(at)
    L = at.session_state["learner"]
    assert "x-japanese" not in L["custom_areas"] and "x-japanese" not in L["history"][-1]["s"]


def test_setup_adds_own_area_live(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-not-real")
    monkeypatch.setattr(polymath.llm, "make_llm", lambda *a, **k: FakeLLM())
    at = run(new_app())
    [t for t in at.text_input if t.label == "Area name"][0].set_value("Japanese")
    button(at, "Add area").click()
    run(at)
    L = at.session_state["learner"]
    assert L["plans"]["x-japanese"]["reading"]["title"] == "Keigo basics"
    # The council includes the new area and its adjustment reaches the right agent
    [b for b in at.button if b.label == "Convene the council"][0].click()
    run(at)
    assert "x-japanese" in at.session_state["learner"]["council"]["memos"]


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
    button(at, "Delete everything").click()
    run(at)
    assert store.load("yarin@example.com") is None and store.load_key("yarin@example.com") is None
    assert at.session_state["onboarding"]
