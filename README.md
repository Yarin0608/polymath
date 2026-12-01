# Polymath

A multi-agent AI coach for growing across several areas at once. You pick the areas you want to improve, and one specialist agent per area sets a short daily reading and an exercise, grades your work and moves your score. Once a week the agents compare notes in a council, which connects the areas and changes next week's training. Your profile is summarised as one of 16 **role-model types**, each with historical figures who share its shape.

CPSC 1710 (Yale, Fall 2026) final project.

## What it does

| Feature | How it works |
|---|---|
| **Six areas, one agent each** | Communication (Rhetoric coach), Software (Systems tutor), Physical strength (Strength coach), Leadership (Leadership mentor), Financial knowledge (Finance tutor), Creativity (Creativity coach). Pick at least three. |
| **Measurement that fits each area** | Adaptive quizzes (software, finance), rubric-graded writing (communication), the Alternative Uses Test (creativity), situational-judgment scenarios (leadership), self-logged workouts (physical). |
| **Elo-style scores** | Tasks are pitched relative to your level. `new = old + 6 × (performance − expected)`, where `expected = 1 / (1 + 10^(offset/25))` and the offset is set by your intensity (−5, +5 or +12 points). |
| **Two mini games** | A timed 2-minute idea round, and a daily matching puzzle. |
| **Interactive coaching** | Every exercise returns feedback at once, and you can ask that area's coach follow-up questions. |
| **Agent council** | Each specialist writes a two-sentence memo. The orchestrator writes bridging notes and cross-area challenges, and issues **one curriculum adjustment per agent**. That agent's next plan must apply it, and the app shows the plan before and after. |
| **Role-model types** | 16 types in four families, from your two strongest areas, plus historical role models ranked by how closely their profile shape matches yours. |
| **Demo mode** | Without an API key, the app runs on a demo learner with 30 simulated days, sample tasks and offline grading estimates. |

## Role-model types

Inspired by the format of personality-type sites, the types here are our own and describe skill profiles, not personality.

- **Type** = your two strongest selected areas (15 pairs), or **The Polymath** if all your selected scores sit within 12 points of each other.
- **Code** = the two areas, plus your 7-day trajectory: `COM·FIN-R` means Communication and Finance lead, and you are Rising (R), Steady (S) or slipping (D).
- **Families**: Builders (software-led), Stewards (finance-led), Voices (communication or leadership with a people or creative strength), Pathfinders (physical drive or breadth).
- **Role models**: 35 historical figures with hand-set profiles. A test checks that every role model's profile produces the type it is listed under.
- **Shape match**: Pearson correlation between your scores and a role model's profile on your selected areas, shown as 0–100%. It compares shape, not level.

Role-model profiles are archetypes set by hand for this app, not measurements of real people.

## Run it locally

Requires Python 3.10 or later.

```bash
git clone <your-repo-url> polymath && cd polymath
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                   # then add your ANTHROPIC_API_KEY
streamlit run app.py
```

The app opens at http://localhost:8501. With `POLYMATH_DB_PATH` set in `.env`, learners are saved to a local SQLite file; without it, use **Download progress** in the sidebar.

Run the tests (no API key needed):

```bash
pytest -q
```

`tests/test_core.py` checks scoring, the type rules, role-model consistency and the validators for model replies. `tests/test_app.py` runs the whole app headless, in demo mode and with a stand-in for Claude, to exercise the council → adjustment → new plan loop.

## Deploy on Streamlit Community Cloud (free)

1. Push this folder to a public GitHub repository. Check that `.env` is **not** committed; `.gitignore` excludes it.
2. Sign in at https://share.streamlit.io with GitHub, choose **Create app**, select the repository and set the main file to `app.py`.
3. Do **not** add `ANTHROPIC_API_KEY` to the app's secrets. Visitors paste their own key in the sidebar, so their usage is billed to them.
4. Leave `POLYMATH_DB_PATH` unset. Each visitor's progress stays in their browser session, and they can download it as JSON.

Apps on the free tier sleep after 12 hours without visits; open the link a few minutes before a demo.

## API keys and privacy

- A pasted key is kept only in that browser session. It is sent to Anthropic with each request and is never written to disk or logs.
- Without a key the app works in demo mode. With a key, models are `claude-sonnet-5-5` for grading and the council and `claude-haiku-5-5` for plans, puzzles and chat. Override them with `POLYMATH_MODEL_MAIN` and `POLYMATH_MODEL_FAST`.

## Code map

```
app.py                  Streamlit interface: Today, Progress, Your type, Council, Setup
polymath/areas.py       the six areas, agents, intensity settings
polymath/scoring.py     Elo-style update, Pearson correlation, profile scaling
polymath/state.py       learner state, demo learner (seed 1710), day close-out
polymath/agents.py      specialist prompts and validators, grading, coach chat, puzzle, council
polymath/role_models.py 16 types, 4 families, 35 role models, type and shape-match logic
polymath/llm.py         Anthropic client wrapper (bring your own key)
polymath/store.py       optional SQLite storage for local runs
polymath/content.py     sample plans, puzzles and council report for demo mode
tests/                  offline unit tests and headless app tests
```

## Limitations

- Scores come from LLM grading and self-reports; how well they track real skill is what the evaluation tests.
- Day 1 scores for a new learner come from a self-rating.
- The demo learner's 30 days are simulated, not real usage.

## Development

Code written with Claude Code as a coding collaborator, under the team's design and review; see the project time sheet for the split of work.
