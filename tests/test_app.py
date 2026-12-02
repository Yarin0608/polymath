"""Run the Streamlit app headless, in demo mode and with a stand-in for Claude."""

import copy
import json

import pytest
from streamlit.testing.v1 import AppTest

import polymath.llm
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


def test_demo_mode_renders_all_tabs(monkeypatch):
    for _v in ("ANTHROPIC_API_KEY", "OPENROUTER_API_KEY", "OPENAI_API_KEY", "POLYMATH_API_KEY"):
        monkeypatch.delenv(_v, raising=False)
    at = run(AppTest.from_file("../app.py", default_timeout=30))
    assert len(at.tabs) == 6
    md = " ".join(m.value for m in at.markdown)
    assert "The Merchant" in md and "All 16 types" in md


def test_demo_quiz_and_close_day(monkeypatch):
    for _v in ("ANTHROPIC_API_KEY", "OPENROUTER_API_KEY", "OPENAI_API_KEY", "POLYMATH_API_KEY"):
        monkeypatch.delenv(_v, raising=False)
    at = run(AppTest.from_file("../app.py", default_timeout=30))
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
    at = run(AppTest.from_file("../app.py", default_timeout=30))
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
    at = run(AppTest.from_file("../app.py", default_timeout=30))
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
    at = AppTest.from_file("../app.py", default_timeout=30)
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
    at = run(AppTest.from_file("../app.py", default_timeout=30))
    [t for t in at.text_input if t.key == "api_key"][0].set_value("sk-or-test")
    run(at)
    run(at)  # second run picks up the prefilled model field
    assert seen["provider"] == "openrouter"
    assert any(t.key == "model_name" and t.value == "openrouter/auto" for t in at.text_input)
    assert any("OpenRouter" in s.value for s in at.success)
