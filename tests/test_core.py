"""Offline tests: no API key needed. Run with `pytest`."""

import json

import pytest

from polymath import agents, state as S
from polymath.areas import AREAS
from polymath.content import SAMPLE_PLANS, SAMPLE_PUZZLES
from polymath.llm import parse_json
from polymath.role_models import (FIGURES, TYPES, TYPE, builtin_people, code_for, compare, describe,
                                  figure_matches, person_type, type_id_for)
from polymath.scoring import expected, pearson, update


# ---------- scoring

def test_expected_is_half_at_level():
    assert expected(0) == pytest.approx(0.5)
    assert expected(5) < 0.5 < expected(-5)


def test_update_direction_and_bounds():
    up, d_up = update(50, 100, 5)
    down, d_down = update(50, 0, 5)
    assert d_up > 0 > d_down and up > 50 > down
    assert update(100, 100, -12)[0] == 100 and update(0, 0, 12)[0] == 0


def test_pearson():
    assert pearson([1, 2, 3], [2, 4, 6]) == pytest.approx(1)
    assert pearson([1, 2, 3], [3, 2, 1]) == pytest.approx(-1)
    assert pearson([1, 1, 1], [1, 2, 3]) == 0


# ---------- role-model types

def test_sixteen_types_four_families():
    assert len(TYPES) == 16
    fams = {}
    for t in TYPES:
        fams[t["family"]] = fams.get(t["family"], 0) + 1
    assert sorted(fams.values()) == [4, 4, 4, 4]


def test_every_pair_of_areas_has_exactly_one_type():
    pairs = [frozenset(t["pair"]) for t in TYPES if t["pair"]]
    assert len(pairs) == 15 == len(set(pairs))


def test_every_role_model_produces_its_own_type():
    for f in FIGURES:
        assert type_id_for(f["v"], AREAS) == f["type"], f["name"]


def test_every_type_has_role_models():
    for t in TYPES:
        assert sum(f["type"] == t["id"] for f in FIGURES) >= 2, t["id"]


def test_polymath_when_scores_are_close():
    assert type_id_for({"comm": 55, "fin": 60, "crea": 58}, ["comm", "fin", "crea"]) == "polymath"


def test_type_uses_only_selected_areas():
    scores = {"comm": 61, "soft": 47, "phys": 90, "lead": 49, "fin": 70, "crea": 57}
    assert type_id_for(scores, AREAS) == "quartermaster"            # fin + phys
    assert type_id_for(scores, ["comm", "soft", "lead", "fin", "crea"]) == "merchant"  # fin + comm


def test_codes():
    assert code_for("merchant") == "COM·FIN"
    assert code_for("polymath") == "ALL"


def test_demo_learner_type_story():
    s = S.demo_learner()
    info = describe(S.today(s)["s"], s["selected"], s["history"])
    assert info["type"]["id"] == "merchant"
    assert info["first_type"]["id"] == "venturer"
    assert info["full_code"].startswith("COM·FIN-")
    assert info["growth_edge"] == "soft"


def test_shape_match_ranks_identical_profile_first():
    f = FIGURES[0]
    top = figure_matches(f["v"], AREAS)[0]
    assert top["name"] == f["name"] and top["pct"] == 100


# ---------- learner state

def test_activity_moves_score_and_logs():
    s = S.demo_learner()
    before = S.score(s, "fin")
    delta = S.apply_activity(s, "fin", 100, "Quiz: 3/3", 30)
    assert S.score(s, "fin") == pytest.approx(before + delta) and delta > 0
    assert s["xp_today"] == 30 and s["log"][-1]["domain"] == "fin"


def test_close_day_streak():
    s = S.demo_learner()
    S.close_day(s)
    assert s["streak"] == 0  # no activity on day 31
    S.add_xp(s, 10)
    S.close_day(s)
    assert s["streak"] == 1 and S.day(s) == 33


def test_state_round_trips_through_json():
    s = S.demo_learner()
    again = S.ensure_shape(json.loads(json.dumps(s)))
    assert again["history"] == s["history"]


def test_set_plan_marks_adjustment_applied_and_keeps_old_plan():
    s = S.demo_learner()
    s["adjustments"]["fin"] = {"text": "Focus on working capital", "day": 31, "applied": False}
    plan = dict(SAMPLE_PLANS["fin"], applied_adjustment="All three questions are on working capital.")
    S.set_plan(s, "fin", plan)
    assert s["adjustments"]["fin"]["applied"] is True
    assert s["plan_history"]["fin"][-1]["plan"]["reading"]["title"] == SAMPLE_PLANS["fin"]["reading"]["title"]


# ---------- agent validators (model replies)

def test_sample_plans_pass_validation():
    for a in AREAS:
        assert agents.normalize_plan(a, SAMPLE_PLANS[a]) is not None, a


def test_bad_quiz_rejected():
    bad = json.loads(json.dumps(SAMPLE_PLANS["fin"]))
    bad["quiz"][0]["answer"] = 7
    assert agents.normalize_plan("fin", bad) is None


def test_plan_prompt_includes_pending_adjustment():
    s = S.demo_learner()
    s["adjustments"]["soft"] = {"text": "Three data-structure quizzes", "day": 31, "applied": False}
    assert "Three data-structure quizzes" in agents.plan_prompt(s, "soft")


def test_council_normalizer_maps_area_names():
    j = {"bridges": [{"areas": ["Financial knowledge", "Communication"], "insight": "x", "challenge": "y"}],
         "adjustments": {"Financial knowledge": "Harder questions", "Physical strength": "ignored, not selected"},
         "trajectory": "t", "focus": ["a", "b", "c"]}
    rep = agents.normalize_council(j, ["fin", "comm", "crea"])
    assert rep["adjustments"] == {"fin": "Harder questions"}


def test_puzzles_valid():
    for p in SAMPLE_PUZZLES.values():
        assert agents.normalize_puzzle(p) is not None


def test_offline_graders():
    p = SAMPLE_PLANS["comm"]["prompt"]
    r = agents.offline_comm(p, "Cash is what pays bills. " * 30, 150)
    assert r["concision"] == 1
    a = agents.offline_aut({"object": "a brick"}, ["doorstop", "paperweight", "garden border"])
    assert a["valid"] == 3


def test_parse_json_tolerates_prose():
    assert parse_json('Here you go: {"a": 1} thanks') == {"a": 1}
    assert parse_json("no json") is None



# ---------- comparing with a chosen person

def test_normalize_person_handles_nulls_and_errors():
    j = {"name": "Test Person", "years": "1950–", "known_for": "x",
         "ratings": {"Communication": {"score": 80, "evidence": "a"}, "Software": {"score": None, "evidence": "b"},
                     "Leadership": {"score": 90, "evidence": "c"}, "Financial knowledge": {"score": "70", "evidence": "d"},
                     "Creativity": {"score": 120, "evidence": "e"}}, "confidence": "high"}
    p = agents.normalize_person(j, [{"url": "u", "title": "t"}], 31)
    assert p["v"]["soft"] is None and p["v"]["phys"] is None and p["v"]["crea"] == 100 and p["v"]["fin"] == 70
    assert person_type(p)["id"] == "visionary"  # lead 90 + crea 100 among rated areas
    with pytest.raises(agents.PersonError):
        agents.normalize_person({"error": "This is a private individual."})
    with pytest.raises(agents.PersonError):
        agents.normalize_person({"name": "X", "ratings": {"Communication": {"score": 50}}})


def test_compare_uses_shared_areas_only():
    you = {"comm": 60, "soft": 40, "phys": 50, "lead": 50, "fin": 70, "crea": 55}
    person = {"v": {"comm": 90, "soft": None, "phys": None, "lead": 80, "fin": 95, "crea": 70}}
    c = compare(you, person, ["comm", "soft", "lead", "fin", "crea"])
    assert c["areas"] == ["comm", "lead", "fin", "crea"] and c["enough"]
    assert c["biggest"] == "comm" and c["gaps"]["fin"] == 25
    assert not compare(you, person, ["soft", "phys", "comm"])["enough"]


def test_builtin_people_match_figures():
    bp = builtin_people()
    assert len(bp) == len(FIGURES) and all(person_type(p)["id"] == f["type"] for p, f in zip(bp, FIGURES))


def test_research_prompt_restricts_to_public_figures():
    pr = agents.person_prompt("Someone")
    assert "public figures" in pr and "private" in pr and "minor" in pr



# ---------- AI providers

from types import SimpleNamespace
from polymath import llm as L


def test_detect_provider_from_key():
    assert L.detect_provider("sk-ant-abc") == "anthropic"
    assert L.detect_provider("sk-or-v1-abc") == "openrouter"
    assert L.detect_provider("sk-proj-abc") == "openai"


def test_make_llm_needs_model_and_url_for_generic_provider():
    with pytest.raises(L.LLMError):
        L.make_llm("compatible", "k", "some-model", None)
    with pytest.raises(L.LLMError):
        L.make_llm("compatible", "k", "", "https://example.com/v1")
    c = L.make_llm("compatible", "k", "llama-3", "https://example.com/v1")
    assert c.can_search is False and c.models["main"] == "llama-3"


class _FakeCompletions:
    def __init__(self, content, annotations=None):
        self.content, self.annotations, self.kwargs = content, annotations or [], None

    def create(self, **kwargs):
        self.kwargs = kwargs
        msg = SimpleNamespace(content=self.content, annotations=self.annotations, model_extra={})
        return SimpleNamespace(choices=[SimpleNamespace(message=msg)])


def test_openrouter_research_reads_citations():
    c = L.make_llm("openrouter", "sk-or-x")
    fake = _FakeCompletions('{"name": "X"}', [{"type": "url_citation", "url_citation": {"url": "https://a.org", "title": "A"}}])
    c.client = SimpleNamespace(chat=SimpleNamespace(completions=fake))
    text, sources = c.research("prompt")
    assert text == '{"name": "X"}' and sources == [{"url": "https://a.org", "title": "A"}]
    assert fake.kwargs["tools"] == [{"type": "openrouter:web_search"}] and fake.kwargs["model"] == "openrouter/auto"


def test_openai_uses_completion_token_parameter_and_json():
    c = L.make_llm("openai", "sk-x")
    fake = _FakeCompletions('Sure: {"ok": true}')
    c.client = SimpleNamespace(chat=SimpleNamespace(completions=fake))
    assert c.json("prompt") == {"ok": True}
    assert "max_completion_tokens" in fake.kwargs and fake.kwargs["messages"][0]["role"] == "system"


def test_generic_provider_research_has_no_sources():
    c = L.make_llm("compatible", "k", "m", "https://example.com/v1")
    c.client = SimpleNamespace(chat=SimpleNamespace(completions=_FakeCompletions('{"a": 1}')))
    assert c.research("p") == ('{"a": 1}', [])
    assert "no web search" in agents.person_prompt("X", can_search=False)
