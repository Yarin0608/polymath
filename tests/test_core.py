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

def test_eleven_types_four_families():
    assert len(TYPES) == 11
    fams = {}
    for t in TYPES:
        fams[t["family"]] = fams.get(t["family"], 0) + 1
    assert sorted(fams.values()) == [1, 3, 3, 4]


def test_every_pair_of_areas_has_exactly_one_type():
    pairs = [frozenset(t["pair"]) for t in TYPES if t["pair"]]
    assert len(pairs) == 10 == len(set(pairs))


def test_every_role_model_produces_its_own_type():
    for f in FIGURES:
        assert type_id_for(f["v"], AREAS) == f["type"], f["name"]


def test_every_type_has_role_models():
    for t in TYPES:
        assert sum(f["type"] == t["id"] for f in FIGURES) >= 2, t["id"]


def test_polymath_when_scores_are_close():
    assert type_id_for({"comm": 55, "fin": 60, "crea": 58}, ["comm", "fin", "crea"]) == "polymath"


def test_type_uses_only_selected_areas():
    scores = {"comm": 61, "soft": 47, "lead": 49, "fin": 70, "crea": 57}
    assert type_id_for(scores, AREAS) == "merchant"                    # fin + comm
    assert type_id_for(scores, ["soft", "lead", "fin", "crea"]) == "venturer"  # fin + crea


def test_codes():
    assert code_for("merchant") == "COM·REA"
    assert code_for("polymath") == "ALL"


def test_demo_learner_type_story():
    s = S.demo_learner()
    info = describe(S.today(s)["s"], s["selected"], s["history"])
    assert info["type"]["id"] == "merchant"
    assert info["first_type"]["id"] == "venturer"
    assert info["full_code"].startswith("COM·REA-")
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
    assert p["v"]["soft"] is None and "phys" not in p["v"] and p["v"]["crea"] == 100 and p["v"]["fin"] == 70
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


def test_research_prompt_skips_fitness_and_asks_for_a_shape():
    pr = agents.person_prompt("Someone")
    assert "Fitness" not in pr and '"score":null' not in pr
    assert "at least 25 points apart" in pr and "not against other famous people" in pr


def test_flat_ratings_are_spread_out_without_changing_order():
    j = {"name": "Flat", "ratings": {"Communication": 84, "Technology": 88, "People": 90, "Reasoning": 86,
                                     "Creativity": 85, "Fitness": 70}}
    p = agents.normalize_person(j)
    v = p["v"]
    assert p["stretched"] and "phys" not in v
    rated = [v[a] for a in ("comm", "soft", "lead", "fin", "crea")]
    assert max(rated) - min(rated) >= 25
    assert v["lead"] > v["soft"] > v["fin"] > v["crea"] > v["comm"]
    wide = agents.normalize_person({"name": "Wide", "ratings": {"Communication": 95, "Technology": 40,
                                                                "People": 70}})
    assert not wide["stretched"] and wide["v"]["comm"] == 95


def test_featured_people_have_distinct_shapes():
    from polymath.featured import featured_people
    from polymath.areas import COMPARE_AREAS
    from polymath.scoring import pearson
    F = {p["name"]: p for p in featured_people()}
    assert len(F) == 10
    for p in F.values():
        vals = [p["v"][a] for a in COMPARE_AREAS]
        assert "phys" not in p["v"] and max(vals) - min(vals) >= 25 and len(set(vals)) == 5
        assert person_type(p) and p["sources"] and all(p["evidence"][a] for a in COMPARE_AREAS)
    chang, musk = F["Morris Chang"]["v"], F["Elon Musk"]["v"]
    assert pearson([chang[a] for a in COMPARE_AREAS], [musk[a] for a in COMPARE_AREAS]) < 0.3
    assert person_type(F["Morris Chang"])["id"] != person_type(F["Elon Musk"])["id"]


def test_fitness_is_gone_and_old_saves_drop_it():
    from polymath.areas import AREA, TOPICS
    assert "phys" not in AREAS and "phys" not in AREA and "phys" not in TOPICS
    old = S.demo_learner()
    old["selected"] = ["comm", "phys", "fin"]
    old["rated"] = ["comm", "phys"]
    old["plans"]["phys"] = {"reading": {}}
    old["topics"]["phys"] = {"Running": 3}
    for h in old["history"]:
        h["s"]["phys"] = 40.0
    old["log"].append({"day": 1, "domain": "phys", "text": "Logged a run"})
    s = S.ensure_shape(json.loads(json.dumps(old)))
    assert s["selected"] == ["comm", "fin"] and s["rated"] == ["comm"]
    assert "phys" not in s["plans"] and "phys" not in s["topics"]
    assert all("phys" not in h["s"] for h in s["history"]) and all(e["domain"] != "phys" for e in s["log"])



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


# ---------- areas the learner adds

def _learner_with_own_areas():
    return S.new_learner("Y", ["comm", "fin", "lead"], "standard", {"comm": 60},
                         [{"name": "Japanese", "focus": "business meetings", "kind": "quiz", "rating": 30},
                          {"name": "Guitar", "kind": "practice", "rating": 20}])


def test_new_learner_with_own_areas():
    s = _learner_with_own_areas()
    assert s["selected"] == ["comm", "lead", "fin", "x-japanese", "x-guitar"]
    assert s["rated"] == list(AREAS) + ["x-japanese", "x-guitar"]   # every core area starts at 50, so it counts as rated
    assert s["history"][0]["s"]["x-japanese"] == 30 and s["history"][0]["s"]["soft"] == 50
    assert s["plans"]["x-japanese"]["pending"] and "drill" in s["plans"]["x-guitar"]
    assert s["custom_areas"]["x-guitar"]["color"] != s["custom_areas"]["x-japanese"]["color"]


def test_area_added_later_gets_flat_history_and_can_be_removed():
    s = S.demo_learner()
    k = S.add_custom_area(s, "日文", "", "comm", 40)
    assert k.startswith("x-") and all(h["s"][k] == 40 for h in s["history"])
    assert s["custom_areas"][k]["added_day"] == S.day(s)
    S.apply_activity(s, k, 90, "Explained something", 25)
    S.remove_custom_area(s, k)
    assert k not in s["custom_areas"] and k not in s["selected"]
    assert all(k not in h["s"] for h in s["history"]) and all(l["domain"] != k for l in s["log"])


def test_old_saved_files_count_every_area_as_rated():
    s = S.demo_learner()
    for key in ("custom_areas", "rated"):
        s.pop(key)
    s = S.ensure_shape(json.loads(json.dumps(s)))
    assert s["rated"] == AREAS and s["custom_areas"] == {}


def test_starting_level_replaces_placeholder_history():
    s = _learner_with_own_areas()
    s["rated"].remove("soft")   # an area left unrated by an earlier version
    S.close_day(s)
    S.set_start_level(s, "soft", 72)
    assert all(h["s"]["soft"] == 72 for h in s["history"]) and "soft" in s["rated"]


def test_own_area_names_map_before_core_stems():
    from polymath.areas import area_key_for
    custom = {"x-business-communication": {"name": "Business communication"}, "x-art": {"name": "Art"}}
    assert area_key_for("Business communication", custom) == "x-business-communication"
    assert area_key_for("Communication", custom) == "comm"
    assert area_key_for("Leadership (heart of the team)", custom) == "lead"  # "art" inside "heart" doesn't count


def test_own_area_plan_prompt_and_practice_plan():
    s = _learner_with_own_areas()
    prompt = agents.plan_prompt(s, "x-japanese")
    assert "Area: Japanese." in prompt and "business meetings" in prompt and '"quiz"' in prompt
    plan = agents.normalize_plan("x-guitar", {"reading": {"title": "t", "summary": "s", "takeaway": "k"},
                                              "drill": {"task": "Play the C major scale", "minutes": "25"}}, "practice")
    assert plan["drill"]["minutes"] == 25
    assert agents.normalize_plan("x-guitar", {"reading": {"title": "t", "summary": "s", "takeaway": "k"}}, "practice") is None
    assert agents.practice_performance(20, 20, 5) == 100 and agents.practice_performance(10, 20, 1) == 25


def test_research_rates_own_areas_too():
    s = _learner_with_own_areas()
    prompt = agents.person_prompt("Someone", True, s["custom_areas"])
    assert '"Japanese":{"score"' in prompt and "Japanese (business meetings)" in prompt
    p = agents.normalize_person({"name": "Someone", "ratings": {"Communication": 70, "Leadership": 80,
                                                                "Japanese": {"score": 90, "evidence": "Fluent."}}},
                                custom=s["custom_areas"])
    assert p["v"]["x-japanese"] == 90 and p["v"]["x-guitar"] is None and p["v"]["soft"] is None
    cmp_ = compare(S.today(s)["s"], p, s["selected"])
    assert "x-japanese" in cmp_["areas"] and cmp_["enough"]


def test_council_maps_own_area_names():
    s = _learner_with_own_areas()
    rep = agents.normalize_council({"bridges": [{"insight": "i", "challenge": "c"}],
                                    "adjustments": {"Japanese": "More keigo.", "Guitar": "Slower tempo.",
                                                    "Communication": "Shorter."}},
                                   s["selected"], s["custom_areas"])
    assert rep["adjustments"] == {"x-japanese": "More keigo.", "x-guitar": "Slower tempo.", "comm": "Shorter."}
    assert "none yet" in agents.council_prompt(s, {}, None)


def test_word_count_handles_chinese_and_japanese():
    assert agents.word_count("Cash pays the bills.") == 4
    assert agents.word_count("現金流 matters") == 4


# ---------- saved API keys

def test_vault_ties_a_saved_key_to_its_account(monkeypatch):
    from polymath import vault
    monkeypatch.setenv(vault.ENV, "short")
    assert not vault.enabled()
    monkeypatch.setenv(vault.ENV, "s" * 48)
    rec = {"provider": "anthropic", "key": "sk-ant-api03-secret-value-1234", "model": None, "base_url": None}
    token = vault.seal("Yarin@Example.com", rec)
    assert "secret-value" not in token and "sk-ant" not in token
    assert vault.open_("yarin@example.com", token) == rec
    assert vault.open_("someone@else.com", token) is None
    monkeypatch.setenv(vault.ENV, "t" * 48)  # the owner changed the secret
    assert vault.open_("yarin@example.com", token) is None
    assert vault.hint(rec["key"]) == "sk-ant-…1234" and vault.hint("abc") == "…"


def test_store_keeps_keys_apart_from_progress(monkeypatch, tmp_path):
    from polymath import store
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("POLYMATH_DB_PATH", str(tmp_path / "p.db"))
    store.save(S.demo_learner(), "y@x.com")
    store.save_key("y@x.com", "sealed-AAA-1")
    store.save_key("y@x.com", "sealed-AAA-2")
    assert store.load_key("y@x.com") == "sealed-AAA-2" and store.load_key("z@x.com") is None
    assert "sealed-AAA" not in json.dumps(store.load("y@x.com"))
    store.delete_key("y@x.com")
    assert store.load_key("y@x.com") is None and store.load("y@x.com") is not None


def test_database_errors_never_show_the_password(monkeypatch):
    from polymath import store
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:s3cret-pass@127.0.0.1:1/db")
    reason = store.ping()
    assert reason and "s3cret-pass" not in reason
    monkeypatch.delenv("DATABASE_URL")


def test_database_url_names_the_installed_driver(monkeypatch):
    from polymath import store
    for given in ("postgres://u:p@h:5432/db", "postgresql://u:p@h:5432/db"):
        monkeypatch.setenv("DATABASE_URL", given)
        assert store.db_url() == "postgresql+psycopg2://u:p@h:5432/db"
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u:p@h/db")
    assert store.db_url() == "postgresql+psycopg://u:p@h/db"


def test_inline_citations_move_to_sources():
    text = ("Entrepreneur behind Tesla and SpaceX. ([sec.gov](https://www.sec.gov/Archives/x.pdf?utm_source=openai#page=22))")
    plain, links = agents.strip_links(text)
    assert plain == "Entrepreneur behind Tesla and SpaceX." and links[0]["url"] == "https://www.sec.gov/Archives/x.pdf#page=22"
    p = agents.normalize_person({"name": "Someone", "known_for": text,
                                 "ratings": {"Communication": {"score": 70, "evidence": "Talks ([a.com](https://a.com/x))"},
                                             "Leadership": 80, "Software": 60}})
    assert "http" not in p["known_for"] and "http" not in p["evidence"]["comm"]
    assert {s["url"] for s in p["sources"]} == {"https://www.sec.gov/Archives/x.pdf#page=22", "https://a.com/x"}



def test_topic_rotation_follows_weights():
    from polymath.areas import pick_topic, next_weight
    weights, counts, seq = {"Python": 3, "SQL": 1}, {}, []
    for _ in range(8):
        tp = pick_topic(weights, counts)
        counts[tp] = counts.get(tp, 0) + 1
        seq.append(tp)
    assert seq.count("Python") == 6 and seq.count("SQL") == 2
    assert [next_weight(w) for w in range(6)] == [1, 2, 3, 4, 5, 0]
    assert pick_topic({}, {}) is None


def test_every_area_has_at_least_ten_topics_and_new_names():
    from polymath.areas import AREA, TOPICS, topic_kind
    assert [AREA[a]["name"] for a in AREAS] == ["Communication", "Technology", "People", "Reasoning", "Creativity"]
    assert all(len(TOPICS[a]) >= 10 and len(set(TOPICS[a])) == len(TOPICS[a]) for a in AREAS)
    assert topic_kind("comm", "Japanese") == "comm" and topic_kind("lead", "Negotiation") == "lead"


def test_plans_record_their_topic_and_count_it():
    s = S.new_learner("Y", AREAS, "standard", {}, topics={"soft": {"Python": 2, "SQL and databases": 1}})
    class Fake:
        def json(self, prompt, **k):
            assert "Today's topic: Python" in prompt
            return {"reading": {"title": "t", "summary": "s", "takeaway": "k"},
                    "quiz": [{"q": "q", "options": ["a", "b", "c", "d"], "answer": 0, "why": "w"}] * 3}
    plan = agents.generate_plan(Fake(), s, "soft")
    assert plan["topic"] == "Python" and plan["kind"] == "quiz"
    S.set_plan(s, "soft", plan)
    assert s["topic_counts"]["soft"] == {"Python": 1} and S.next_topic(s, "soft") == "SQL and databases"


def test_old_area_names_still_map():
    from polymath.areas import area_key_for
    assert area_key_for("Financial knowledge") == "fin" and area_key_for("Software") == "soft"
    assert area_key_for("Physical strength") is None and area_key_for("Leadership") == "lead"


def test_plans_keep_body_and_clean_links():
    j = {"reading": {"title": "T", "summary": "S", "takeaway": "K", "body": "Para one.\n\nPara two.",
                     "links": [{"title": "A", "source": "Wikipedia", "url": "https://en.wikipedia.org/wiki/A?utm_source=x"},
                               {"title": "Bad", "url": "javascript:alert(1)"}, {"title": "No url"},
                               {"title": "Dup", "url": "https://en.wikipedia.org/wiki/A"}, "junk"]},
         "quiz": [{"q": "q", "options": ["a", "b", "c", "d"], "answer": 1}] * 3}
    plan = agents.normalize_plan("soft", j)
    r = plan["reading"]
    assert r["body"] == "Para one.\n\nPara two."
    assert r["links"] == [{"title": "A", "source": "Wikipedia", "url": "https://en.wikipedia.org/wiki/A"}]
    # Older plans without body or links still validate.
    del j["reading"]["body"], j["reading"]["links"]
    assert "links" not in agents.normalize_plan("soft", j)["reading"]
    assert "links" in agents.plan_prompt(S.demo_learner(), "soft") and "Never guess" in agents.plan_prompt(S.demo_learner(), "soft")


def test_check_links_drops_missing_pages_but_keeps_bot_blocked_ones():
    links = [{"title": t, "source": "s", "url": f"https://x.org/{t}"} for t in ("ok", "gone", "blocked", "down")]
    codes = {"ok": 200, "gone": 404, "blocked": 403, "down": None}
    kept = agents.check_links(links, status=lambda u: codes[u.rsplit("/", 1)[1]])
    assert [x["title"] for x in kept] == ["ok", "blocked"]
    assert agents.search_link("Bottom line up front", "Business emails").endswith("Bottom+line+up+front+Business+emails")


def test_sample_plans_have_longer_notes_and_links():
    from polymath.content import SAMPLE_PLANS
    for p in SAMPLE_PLANS.values():
        r = p["reading"]
        assert len(r["body"].split()) >= 70 and r["links"]
        assert agents.normalize_links(r["links"]) == r["links"]


def test_article_prompt_matches_level_and_intensity():
    s = S.demo_learner()
    s["intensity"] = "light"
    s["history"][-1]["s"]["soft"] = 20
    pr = agents.articles_prompt(s, "soft", s["plans"]["soft"])
    assert "level is beginner" in pr and "no background" in pr and "under about 10 minutes" in pr
    s["history"][-1]["s"]["soft"] = 80
    s["intensity"] = "intense"
    pr = agents.articles_prompt(s, "soft", s["plans"]["soft"])
    assert "level is advanced" in pr and "not introductions" in pr and "in-depth reads are fine" in pr
    links = agents.normalize_links([{"title": "x", "url": "https://a.org/x", "level": "Advanced", "minutes": "12",
                                     "why": "Goes deeper."}])
    assert links[0] == {"title": "x", "source": "a.org", "url": "https://a.org/x", "why": "Goes deeper.",
                        "level": "advanced", "minutes": 12}


def test_new_learners_start_at_50_and_placement_maps_30_to_70():
    from polymath.placement import PLACEMENT, score_placement
    s = S.new_learner("A", AREAS, "standard")
    assert all(v == 50 for v in s["history"][0]["s"].values()) and S.START_SCORE == 50
    assert {q["area"] for q in PLACEMENT} == set(AREAS)
    assert all(sorted(q["level"] for q in PLACEMENT if q["area"] == a) == ["easy", "hard", "medium"] for a in AREAS)
    assert all(0 <= q["answer"] < len(q["options"]) for q in PLACEMENT)
    right = {i: q["answer"] for i, q in enumerate(PLACEMENT)}
    assert set(score_placement(right).values()) == {70}
    assert set(score_placement({}).values()) == {30}
    easy_medium = {i: q["answer"] for i, q in enumerate(PLACEMENT) if q["level"] != "hard"}
    assert set(score_placement(easy_medium).values()) == {50}


def test_gains_shrink_near_the_top_and_losses_near_the_bottom():
    from polymath.scoring import update
    _, at50 = update(50, 100, 5)
    _, at90 = update(90, 100, 5)
    assert at50 == 3.7 and at90 == round(3.7 * 0.2, 1)
    _, loss10 = update(10, 0, 5)
    _, loss50 = update(50, 0, 5)
    assert loss50 == -2.3 and loss10 == round(-2.3 * 0.2, 1)
    v = 50.0
    for _ in range(90):                     # perfect answers every day for 90 days
        v, _ = update(v, 100, 5)
    assert 97 < v < 100


def test_extra_practice_counts_at_decreasing_weight():
    s = S.new_learner("A", AREAS, "standard")
    d1 = S.apply_activity(s, "soft", 100, "Quiz", 25)
    d2 = S.apply_activity(s, "soft", 100, "Quiz again", 25)
    d3 = S.apply_activity(s, "soft", 100, "And again", 25)
    assert d1 == 3.7 and 0 < d3 < d2 < d1 and s["last_event"]["weight"] == 0.25
    assert "×0.5" in s["log"][-2]["text"] and "0.25× weight" in S.why_text(s["last_event"])
    assert S.apply_activity(s, "fin", 100, "Other area", 25) == 3.7       # other areas still count in full
    S.close_day(s)
    assert S.counts_today(s, "soft") and S.apply_activity(s, "soft", 100, "Next day", 25) > d2


def test_daily_game_counts_in_full_without_using_the_daily_task():
    s = S.new_learner("A", AREAS, "standard")
    p = S.apply_activity(s, "fin", 100, "Daily game", 30, daily_slot=False)
    assert p > 0 and S.counts_today(s, "fin")
    assert S.apply_activity(s, "fin", 100, "Quiz", 25) > S.apply_activity(s, "fin", 100, "Quiz again", 25) > 0


def test_mastery_moves_an_area_up_a_level():
    s = S.new_learner("A", AREAS, "standard")
    s["history"][-1]["s"]["soft"] = 94.8
    S.apply_activity(s, "soft", 100, "Quiz", 25)
    assert S.level(s, "soft") == 2 and S.score(s, "soft") == S.LEVEL_START
    assert s["mastered"]["soft"][0]["level"] == 1 and "mastered" in S.why_text(s["last_event"])
    assert S.rating(s, "soft") == 100 and S.ratings(s)["comm"] == 50
    s["history"][-1]["s"]["soft"] = 30
    assert S.rating(s, "soft") == 80


def test_score_message_explains_the_change():
    s = S.new_learner("A", AREAS, "standard")
    S.apply_activity(s, "comm", 20, "Weak answer", 25)
    assert s["last_event"]["delta"] < 0 and "dropped" in S.why_text(s["last_event"])




class _RepeatingLLM:
    """Always returns the same lesson, to test the no-repeat check."""
    can_search = False

    def __init__(self, title="Bottom line up front"):
        self.calls, self.title = [], title

    def json(self, prompt, **k):
        self.calls.append(prompt)
        import copy
        from polymath.content import SAMPLE_PLANS
        p = copy.deepcopy(SAMPLE_PLANS["comm"])
        p["reading"]["title"] = self.title
        p.pop("starter", None)
        return p


def test_coaches_see_the_lesson_history_and_the_skill_plan():
    from polymath import lessons
    s = S.new_learner("A", AREAS, "standard")
    pr = agents.plan_prompt(s, "comm")
    assert "Bottom line first → Structure → Audience" in pr and "lesson 1 of 4 on \"Bottom line first\"" in pr
    assert "- none yet" in pr
    for i in range(4):
        lessons.record(s, "comm", {"reading": {"title": f"Lesson {i}", "summary": "idea"}, "skill": "x"}, S.day(s))
    assert lessons.skill_for(s, "comm")["skill"] == "Structure"
    assert "- Day 1: Lesson 3: idea" in agents.plan_prompt(s, "comm") and "Do not reteach" in agents.plan_prompt(s, "comm")


def test_a_repeated_lesson_is_regenerated_then_labelled_review():
    from polymath import lessons
    s = S.new_learner("A", AREAS, "standard")
    lessons.record(s, "comm", {"reading": {"title": "Lead with your conclusion",
                                           "summary": "Lead with the conclusion and the ask."}}, S.day(s))
    llm = _RepeatingLLM("Lead with the conclusion")
    plan = agents.generate_plan(llm, s, "comm")
    assert len(llm.calls) == 3                                     # asked twice more, naming the repeat
    assert "repeats an earlier lesson" in llm.calls[1]
    assert plan["review"] and plan["review_of"] == "Lead with your conclusion"
    fresh = agents.generate_plan(_RepeatingLLM("Structure with headings"), s, "comm")
    assert not fresh["review"] and fresh["skill"] and fresh["skill_pos"] == "2 of 4"   # one lesson already taught


def test_set_plan_records_the_lesson_but_not_starter_tasks():
    s = S.new_learner("A", AREAS, "standard")
    S.set_plan(s, "comm", S.starter_plan(s, "comm"))
    assert not s["lessons"].get("comm")
    S.set_plan(s, "comm", {"reading": {"title": "T", "summary": "Idea"}, "skill": "Structure"})
    assert s["lessons"]["comm"][-1]["title"] == "T" and s["plan_day"]["comm"] == 1


def test_older_saves_get_a_lesson_history_from_past_plans():
    s = S.new_learner("A", AREAS, "standard")
    s.pop("lessons")
    s["plan_history"]["fin"] = [{"day": 3, "plan": {"reading": {"title": "Old lesson", "summary": "x"}}}]
    s = S.ensure_shape(s)
    assert s["lessons"]["fin"][0]["title"] == "Old lesson"


def test_quizzes_rarely_give_the_answer_away_by_length():
    from polymath.content import SAMPLE_PLANS
    from polymath.placement import PLACEMENT
    qs = [q for p in SAMPLE_PLANS.values() for q in p.get("quiz", [])] + PLACEMENT
    assert agents.longest_answer_rate(qs) <= 0.3
    for p in SAMPLE_PLANS.values():
        if p.get("quiz"):
            assert any(q.get("type") == "application" for q in p["quiz"])
    q = {"q": "x", "options": ["short", "tiny", "a much longer right answer here", "small"], "answer": 2}
    assert agents.answer_is_longest(q)
    mixed = agents.shuffle_options(q)
    assert mixed["options"][mixed["answer"]] == "a much longer right answer here"



def test_daily_game_types_come_from_the_readings_and_grade_correctly():
    from polymath import games
    s = S.demo_learner()
    seen = {}
    for day in range(4):
        g = games.build(s, day)
        seen[g["type"]] = g
    assert set(seen) == set(games.TYPES)
    srt = seen["sort"]
    assert {t["text"] for t in srt["tiles"]} <= {games._short(p["reading"]["takeaway"]) for p in s["plans"].values()}
    right = {grp: [t["text"] for t in srt["tiles"] if t["answer"] == grp] for grp in srt["groups"]}
    assert games.score(srt, right)["performance"] == 100
    wrong = {srt["groups"][0]: [t["text"] for t in srt["tiles"]]}
    assert games.score(srt, wrong)["performance"] < 50
    od = seen["order"]
    assert od["shuffled"] != od["steps"] and games.score(od, od["steps"])["performance"] == 100
    lb = seen["label"]
    assert games.score(lb, {str(i + 1): [x] for i, x in enumerate(lb["steps"])})["performance"] == 100
    ch = seen["chart"]
    assert ch["answer"] in ch["options"] and len(set(ch["options"])) == 4
    assert games.score(ch, ch["answer"])["performance"] == 100 and games.score(ch, "spike" if ch["answer"] != "spike" else "rising")["performance"] == 0
    assert games.xp_for(100) == games.MAX_XP and games.xp_for(0) == 10


def test_plans_keep_steps_and_chart_for_the_game():
    from polymath.content import SAMPLE_PLANS
    j = dict(SAMPLE_PLANS["fin"])
    j["chart"] = {"pattern": "Diverge", "statement": "Lines split."}
    p = agents.normalize_plan("fin", j)
    assert p["steps"] == SAMPLE_PLANS["fin"]["steps"] and p["chart"] == {"pattern": "diverge", "statement": "Lines split."}
    j["chart"] = {"pattern": "zigzag", "statement": "x"}
    j["steps"] = ["only one"]
    p = agents.normalize_plan("fin", j)
    assert "chart" not in p and "steps" not in p



def test_missed_questions_come_back_after_1_3_and_7_days():
    s = S.new_learner("A", AREAS, "standard")
    q = {"q": "Q?", "options": ["a", "b", "c", "d"], "answer": 2, "why": "c because."}
    S.add_mistake(s, "fin", q, "Lesson")
    S.add_mistake(s, "fin", q, "Lesson")                 # not added twice
    assert len(s["mistakes"]) == 1 and not S.due_mistakes(s)
    seen = []
    for _ in range(8):
        S.close_day(s)
        due = S.due_mistakes(s)
        if due:
            seen.append(S.day(s) - 1)
            S.review_answer(s, due[0], True)
    assert seen == [1, 3, 7] and s["mistakes"][0]["done"]
    S.add_mistake(s, "fin", {**q, "q": "Q2?"}, "Lesson")
    S.close_day(s)
    m = S.due_mistakes(s)[0]
    S.review_answer(s, m, False)                          # wrong: starts again tomorrow
    assert m["stage"] == 0 and m["due"] == S.day(s) + 1


def test_writing_grader_marks_down_generic_answers():
    p = {"task": "why free cash flow can matter more than net income", "audience": "a friend", "limit": 80}
    generic = agents.offline_comm(p, "Communication is very important. Be clear and concise and think about "
                                     "your audience in every situation you face.", 20)
    specific = agents.offline_comm(p, "Net income counts sales before the cash arrives. Free cash flow is the cash "
                                      "left after paying for equipment, so it shows what a company can really spend.", 30)
    assert generic["relevance"] <= 2 and generic["clarity"] <= 2 and specific["relevance"] >= 3
    assert agents.comm_performance(generic) < agents.comm_performance(specific)
    live = agents.valid_comm({"relevance": 1, "clarity": 5, "structure": 4, "concision": 5, "accuracy": 5})
    assert live["clarity"] == 2 and live["accuracy"] == 2
    old = agents.valid_comm({"clarity": 4, "structure": 4, "concision": 4, "accuracy": 4})
    assert old["relevance"] == 3                          # graders that predate the criterion still work
    assert "relevance" in agents.comm_prompt({**p}, "x", 1) and "Generic" in agents.comm_prompt({**p}, "x", 1)


def test_idea_round_rubric_has_four_parts_with_reasons():
    r = agents.valid_aut({"valid": 12, "categories": 6, "originality": [2] * 12, "detail": [2] * 12,
                          "reasons": {"ideas": "Twelve solid ideas."}}, 12)
    assert agents.aut_performance(r)[0] == 100
    reasons = agents.aut_reasons(r)
    assert reasons["ideas"] == "Twelve solid ideas." and "6 different kinds" in reasons["variety"]
    assert [k for k, *_ in agents.AUT_RUBRIC] == ["ideas", "variety", "originality", "detail"]
    assert sum(w for *_, w in agents.AUT_RUBRIC) == 100
    off = agents.offline_aut({}, ["a boat anchor for a toy boat in the bath", "pin"])
    assert off["detail"] == [2, 0]



class _Refusal(Exception):
    def __init__(self, status, message, **meta):
        self.status_code, self.body = status, {"error": {"code": status, "message": message, "metadata": meta}}


def test_refusals_say_what_happened_and_never_show_the_key():
    from polymath.llm import refused
    budget = str(refused(_Refusal(403, "Budget limit exceeded (weekly limit).", limit_source="openrouter_key_limit"),
                         "openrouter"))
    assert "spending limit" in budget and "openrouter.ai/settings/keys" in budget and "weekly limit" in budget
    assert "run out of credit" in str(refused(_Refusal(402, "Insufficient credits"), "openrouter"))
    assert "guardrail" in str(refused(_Refusal(403, "Request blocked: prompt injection patterns detected")))
    flagged = str(refused(_Refusal(403, "Input was flagged", reasons=["violence"])))
    assert "guardrail" in flagged and "violence" in flagged
    other = str(refused(_Refusal(403, "Key sk-or-v1-abcdef1234567890 is disabled"), "openrouter"))
    assert "isn't allowed" in other and "abcdef1234567890" not in other
