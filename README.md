# Polymath

A multi-agent AI coach for growing across several areas at once. Everyone trains the same five broad areas (Communication, Technology, People, Reasoning, Creativity); on your first visit you pick the topics you care about inside each one, and one specialist agent per area sets a daily reading (a short note, a longer explanation with an example, and two or three links to read further, each checked to make sure the page exists) and an exercise, grades your work and moves your score. Once a week the agents meet in a council: they write memos, reply to each other, and an orchestrator connects the areas and changes next week's training. Your profile is summarised as one of 16 **role-model types**, and you can compare yourself with anyone: pick a built-in role model, or name a public figure and the research agent searches the web and rates them on the same areas.

CPSC 1710 (Yale, Fall 2026) final project.

## What it does

| Feature | How it works |
|---|---|
| **Today, one step at a time** | A checklist of the day's steps (one per coach, a review when questions are due, and the daily game) with progress such as "3 of 6 done". One card is open at a time and each reading folds behind "Read · N min". On phones the plan buttons sit above the stats, which form a 2×2 grid. |
| **No repeated lessons** | Every lesson is saved per area (title, main idea, skill, day, date). Each coach sees the last 30 days and follows a four-week plan of seven skills, four lessons each (for Communication: bottom line first, structure, audience, persuasion, giving feedback, storytelling, difficult conversations). A draft too close to an earlier lesson is sent back; if the coach brings an idea back on purpose, it's labelled Review with a harder, applied exercise. |
| **Plans built in the background** | Closing a day starts all coaches at once for the next day. Each card appears as soon as its plan is ready, with a "Building Day N" status per coach; yesterday's plan is never shown. Web-searched reading is added when it arrives. |
| **Review of mistakes** | Missed quiz questions and weaker scenario choices come back 1, 3 and 7 days later. A wrong answer restarts the clock. Reviews count as extra practice. |
| **Quiz checks** | Options are shuffled, written at similar lengths and checked: if the right answer is clearly the longest option in most questions, or no question applies the idea ("which rewrite is better?"), the coach writes the quiz again. Written answers are graded for relevance too, so generic or off-topic text scores low. |
| **App-style first run** | One question per screen: sign in with Google (or try the demo), then for each area tap topic bubbles, optionally take a 15-question placement test, pick an intensity, connect an AI key, and start. Returning signed-in users go straight to today's training. |
| **Topics with weights** | Each area offers 12 topics (Python, Negotiation, Public speaking, Running, Investing…) and learners can add their own, such as Japanese under Communication. Tapping a bubble cycles its weight from one to five dots and then off; each agent picks the next topic so that, over time, topics come up in proportion to their weights. Edit topics any time in Setup. |
| **Five areas, one agent each** | Communication (Rhetoric coach), Technology (Technology tutor), People (People mentor), Reasoning (Reasoning tutor), Creativity (Creativity coach). |
| **Areas added in an earlier version** | Learners who added whole areas before topics existed keep them; they still get a coach and a score, and can delete them in Setup. |
| **Measurement that fits each area** | Adaptive quizzes (technology, reasoning), rubric-graded writing (communication), timed idea rounds in the Alternative Uses format (creativity), situational-judgment scenarios (people). |
| **Elo-style scores** | Tasks are pitched relative to your level. `change = 6 × (performance − expected)`, where `expected = 1 / (1 + 10^(offset/25))` and the offset is set by your intensity (−5, +5 or +12 points). Gains are multiplied by (100 − score)/50 and losses by score/50, so progress slows near the top. The first graded task in an area each day counts in full; extra practice counts at half weight, then a quarter. A score that reaches 95 masters the area: it moves to the next level with harder tasks and restarts at 50 (comparisons count a mastered level as 100). After each task a popup shows the change in green, red or grey with one line on why. |
| **Daily visual game** | Built from that day's readings, so it changes daily: drag takeaways to the coach who taught them, drag steps into order, drag labels onto a flow diagram, or pick the chart whose shape matches an idea. Tiles are dragged, so a used option leaves the pool. It earns XP and moves one area's score in full, even when that area's task is done. The Creativity coach's timed idea round shows its rubric (number of ideas, variety, originality, detail) before the round and a scorecard with one reason per part after it. |
| **Interactive coaching** | Every exercise returns feedback at once, and you can ask that area's coach follow-up questions. |
| **Agent council** | Each specialist writes a two-sentence memo, then reads the other memos and replies to the one or two that matter most for its area. The orchestrator reads memos and replies, writes bridging notes and cross-area challenges, and issues **one curriculum adjustment per agent**. That agent's next plan must apply it, and the app shows the plan before and after. |
| **Compare with anyone** | Tap one of ten famous people whose ratings are stored with the app (no API call), pick one of 24 built-in role models, or type a public figure's name: the research agent uses Claude's web search to rate them 0–100 on five areas, with one line of evidence per area and its sources. Each area is scored against the best people in history in that area, and the agent must rank the areas first and keep at least 25 points between the strongest and weakest, so profiles show a clear shape instead of "90 in everything". Pin anyone to keep them at the top. You see both profiles on one radar chart, the shape match, the gap per area, and a button that asks the right agent to work on your biggest gap. |
| **Day and night mode** | Switch between day and night colours in the sidebar or on the welcome screen. The app starts in day mode, even on a device set to dark mode, until someone picks Night. Switching reloads the page and keeps your progress, signed in or not. |
| **Role-model types** | 11 types in four families (one per pair of areas, plus the Polymath), from your two strongest core areas, plus historical role models ranked by how closely their profile shape matches yours. The type needs at least three core areas; areas you add appear on your charts but don't change it. |
| **Google sign-in (optional)** | With a Google OAuth client and a database configured, people sign in with Google their progress is saved to their account, and they can save their API key to it, encrypted. See [docs/LOGIN_SETUP.md](docs/LOGIN_SETUP.md). |
| **Demo mode** | Without an API key, the app runs on a demo learner with 30 simulated days, sample tasks and offline grading estimates. |

## Role-model types

Inspired by the format of personality-type sites, the types here are our own and describe skill profiles, not personality.

- **Type** = your two strongest selected core areas (10 pairs), or **The Polymath** if all your selected core scores sit within 12 points of each other. Areas you add yourself don't change the type, because the types and role models are built on the six core areas.
- **Code** = the two areas, plus your 7-day trajectory: `COM·FIN-R` means Communication and Finance lead, and you are Rising (R), Steady (S) or slipping (D).
- **Families**: Builders (software-led), Stewards (finance-led), Voices (communication or leadership with a people or creative strength), Pathfinders (physical drive or breadth).
- **Role models**: 24 historical figures with hand-set profiles. A test checks that every role model's profile produces the type it is listed under.
- **Shape match**: Pearson correlation between your scores and a role model's profile on the five compared areas, shown as 0–100%. It compares shape, not level.

Role-model profiles are archetypes set by hand for this app, not measurements of real people.

## Run it locally

Requires Python 3.10 or later.

```bash
git clone <your-repo-url> polymath && cd polymath
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                   # then add one provider's API key
streamlit run app.py
```

The app opens at http://localhost:8501. With `POLYMATH_DB_PATH` set in `.env`, learners are saved to a local SQLite file; without it, use **Download progress** in the sidebar.

Run the tests (no API key needed):

```bash
pytest -q
```

`tests/test_core.py` checks scoring, the type rules, role-model consistency and the validators for model replies. `tests/test_app.py` runs the whole app headless, in demo mode and with a stand-in for Claude, to exercise the council → adjustment → new plan loop, researching a person, and the sign-in button.

## Deploy on Streamlit Community Cloud (free)

1. Push this folder to a public GitHub repository. Check that `.env` is **not** committed; `.gitignore` excludes it.
2. Sign in at https://share.streamlit.io with GitHub, choose **Create app**, select the repository and set the main file to `app.py`.
3. Do **not** add any API key to the app's secrets. Visitors paste their own key in the sidebar, so their usage is billed to them.
4. Leave `POLYMATH_DB_PATH` unset. Without sign-in, each visitor's progress stays in their browser session, and they can download it as JSON.
5. Optional: add Google sign-in and a free database so progress is saved per account. Follow [docs/LOGIN_SETUP.md](docs/LOGIN_SETUP.md).

Apps on the free tier sleep after 12 hours without visits; open the link a few minutes before a demo.

## AI providers, keys and privacy

Paste a key in the sidebar; the provider is detected from the key, or pick it from the menu.

| Provider | Models | Web search for "Compare" research |
|---|---|---|
| **Anthropic** (default, `sk-ant-…`) | `claude-sonnet-5-5` for grading, research and the council; `claude-haiku-5-5` for plans and chat | Yes, Anthropic's web search tool |
| **OpenRouter** (`sk-or-…`) | Any OpenRouter model; default `openrouter/auto` | Yes, OpenRouter's web search tool |
| **OpenAI** | Default `gpt-5.2`, or any model on your account | Yes, through the Responses API |
| **Other OpenAI-compatible API** | Enter the base URL and model (Groq, Together, Mistral, DeepSeek, a local Ollama server…) | No: people are rated from the model's own knowledge and the app says so |

- All provider-specific code is in `polymath/llm.py`; the rest of the app is provider-neutral.
- The prompts were tuned on Claude. Weaker models more often return answers the app can't read; the app then falls back to sample content or offline estimates instead of failing.
- A pasted key is kept only in that browser session and sent to the provider with each request; it is never logged. Calls, including web searches, are billed to the key's account.
- With Google sign-in set up, a person can save their key to their account so they don't paste it each visit. It is encrypted with a key tied to their account before it is stored, and never sent back to the browser. See [docs/LOGIN_SETUP.md](docs/LOGIN_SETUP.md).
- Without a key the app works in demo mode.
- The research agent only rates well-known public figures, from documented public work. It declines private individuals and minors and uses nothing about health, family or private life.
- With Google sign-in, the app receives only the person's name and email address.

## Code map

```
app.py                  Streamlit interface: Today, Compare, Progress, Your type, Council, Setup
polymath/areas.py       the five core areas, areas a learner adds, exercise formats, intensity settings
polymath/scoring.py     Elo-style update, Pearson correlation, profile scaling
polymath/lessons.py     lesson history, four-week skill plans, repeat check
polymath/builder.py     background day building, all coaches in parallel
polymath/games.py       the daily visual game (sort, order, label, chart)
polymath/state.py       learner state, adding and removing areas, demo learner (seed 1710), day close-out
polymath/agents.py      specialist prompts and validators, grading, coach chat, puzzle, research, council
polymath/role_models.py 11 types, 4 families, 24 role models, type, shape-match and comparison logic
polymath/llm.py         provider layer: Anthropic, OpenRouter, OpenAI, any OpenAI-compatible API; web-search research
polymath/store.py       optional storage: hosted Postgres (DATABASE_URL) or local SQLite
polymath/vault.py       encryption for API keys saved to an account
polymath/auth.py        the signed-in Google user
docs/LOGIN_SETUP.md     Google sign-in and database setup
polymath/content.py     sample plans, puzzles and council report for demo mode
tests/                  offline unit tests and headless app tests
```

## Limitations

- Scores come from LLM grading and self-reports; how well they track real skill is what the evaluation tests.
- Every area starts at 50. A learner can instead take an optional placement test at sign-up: three questions per area (easy, medium, hard, worth 1, 2 and 3 points), mapped onto 30–70, so getting the easy and medium questions right lands on 50. Creativity uses Remote Associates items.
- Areas a learner adds rely on general-purpose prompts rather than graders tuned for one subject, and the practice log is self-reported.
- The demo learner's 30 days are simulated, not real usage.
- Ratings of real people are AI estimates from public sources and can be wrong; the app shows the evidence and sources so they can be checked.

## Development

Code written with Claude Code as a coding collaborator, under the team's design and review; see the project time sheet for the split of work.
