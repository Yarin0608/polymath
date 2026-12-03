"""Sample content used in demo mode (no API key) and as fallbacks when a model reply can't be read."""

SAMPLE_PLANS = {
    "comm": {
        "reading": {"title": "Bottom line up front",
                    "summary": "Lead with the conclusion and the ask, then give supporting points in order of "
                               "importance. Busy readers decide within two sentences whether to keep reading.",
                    "body": "Put the conclusion and the request in the first two sentences. For example: \"We should move the launch to May 12; please approve the extra QA week by Friday.\" Everything after that is support the reader can skim.\n\nOrder the supporting points by importance, not by the order you discovered them. If the reader stops after the first paragraph, they should still know what you want and why.\n\nBefore sending, read only your first two sentences. If they don't carry the message on their own, rewrite them.",
                    "links": [{"title": "Wikipedia: BLUF communication", "source": "Wikipedia", "url": "https://en.wikipedia.org/wiki/BLUF_(communication)"}, {"title": "How to Write Email with Military Precision", "source": "Harvard Business Review", "url": "https://hbr.org/2016/11/how-to-write-email-with-military-precision"}],
                    "takeaway": "Write the one sentence you want remembered first, then cut what doesn't support it."},
        "steps": ["Write the one sentence you need the reader to act on", "Put it first, with the ask and deadline", "Add the reasons, most important first", "Cut anything the decision doesn't need"],
        "prompt": {"task": "why free cash flow can matter more than net income",
                   "audience": "a friend with no finance background", "limit": 80},
    },
    "soft": {
        "reading": {"title": "What an API rate limit protects",
                    "summary": "Rate limits cap how many requests a client may send in a time window. They protect "
                               "shared capacity and cost. Well-behaved clients wait and retry with growing delays.",
                    "body": "A rate limit says, for example, 100 requests per minute per key. Past that, the server answers HTTP 429 Too Many Requests, often with a Retry-After header saying how long to wait.\n\nRetrying at once makes things worse: every blocked client hammers the server together. Exponential backoff waits 1 s, then 2 s, then 4 s, and so on, usually with a little random jitter so clients don't retry in sync.\n\nIn your own code, respect Retry-After when it is present, cap the number of retries, and log when you hit the limit so you can see whether you need a higher quota.",
                    "links": [{"title": "429 Too Many Requests", "source": "MDN Web Docs", "url": "https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status/429"}, {"title": "Wikipedia: Exponential backoff", "source": "Wikipedia", "url": "https://en.wikipedia.org/wiki/Exponential_backoff"}],
                    "takeaway": "On HTTP 429, back off exponentially instead of retrying at once."},
        "steps": ["Send the request", "Get a 429 Too Many Requests reply", "Wait for the Retry-After time, or back off", "Retry, doubling the wait each time"], "chart": {"pattern": "exponential", "statement": "With exponential backoff, each retry waits twice as long as the one before."},
        "quiz": [
            {"q": "An API responds with HTTP 429. What does it mean?", "type": "recall",
             "options": ["The requested resource was not found", "Too many requests in the time window",
                         "The server crashed while handling it", "The access token has already expired"],
             "answer": 1, "why": "429 is Too Many Requests. Wait, then retry with exponential backoff."},
            {"q": "Which structure gives average O(1) lookup by key?", "type": "recall",
             "options": ["Linked list", "Sorted array", "Hash map", "Binary search tree"],
             "answer": 2, "why": "A hash map jumps straight to a bucket by key. A sorted array needs O(log n) binary search."},
            {"q": "A teammate must switch branches now but has half-finished edits they aren't ready to commit. "
                  "What should they run first?", "type": "application",
             "options": ["git reset --hard", "git stash", "git push --force", "git branch -D"],
             "answer": 1, "why": "git stash shelves work in progress; git stash pop brings it back after the switch. "
                                 "reset --hard would throw the edits away."},
        ],
    },
    "lead": {
        "reading": {"title": "Disagree and commit",
                    "summary": "Teams move faster when people argue openly before a decision and back it fully "
                               "afterwards. The leader's job is to make disagreement safe and the decision explicit.",
                    "body": "Before a decision, the team's job is to surface every serious objection. Afterwards, everyone acts as if the decision were their own, even those who argued against it.\n\nThis only works if disagreement is safe and the decision is explicit. A vague ending (\"let's think about it\") lets the debate quietly continue and slows the work.\n\nWhen you run a discussion, close it by stating the decision, who owns it, and when you will check whether it was right. People commit more easily to a decision they know will be revisited.",
                    "links": [{"title": "Wikipedia: Disagree and commit", "source": "Wikipedia", "url": "https://en.wikipedia.org/wiki/Disagree_and_commit"}],
                    "takeaway": "End every debate with the decision, its owner and the date to revisit it."},
        "steps": ["Ask everyone for their strongest objection", "Make the decision and name the owner", "Everyone commits, including those who disagreed", "Review the decision on a set date"],
        "scenario": {
            "situation": "Two senior engineers on your team disagree on which vendor to pick. The decision is due "
                         "Friday, and each has come to you separately to argue their case.",
            "options": [
                {"text": "Pick the vendor you prefer and announce it on Friday.", "score": 45},
                {"text": "Bring both into one meeting, have each argue the other's position, then decide and name "
                         "the owner of the follow-up.", "score": 95},
                {"text": "Ask them to keep discussing until they agree.", "score": 20},
                {"text": "Send it to your manager because it has become contentious.", "score": 15},
            ],
            "debrief": "Hearing both cases together surfaces the trade-offs, and arguing the other side lowers "
                       "entrenchment. Letting the deadline slip costs more than either vendor choice.",
        },
    },
    "fin": {
        "reading": {"title": "Free cash flow vs. net income",
                    "summary": "Net income includes non-cash items and accrual timing. Free cash flow, operating cash "
                               "flow minus capital expenditure, is the cash a business can actually reinvest or return.",
                    "body": "Net income follows accounting rules: revenue counts when earned, not when paid, and costs like depreciation reduce profit without any cash leaving that year.\n\nFree cash flow starts from cash generated by operations and subtracts capital expenditure, the cash spent on equipment and buildings. It is what is left to repay debt, pay dividends or reinvest.\n\nA company can report rising profits while cash shrinks if customers pay later and later or if it keeps spending heavily on assets. Comparing the two over several years shows the quality of the earnings.",
                    "links": [{"title": "Wikipedia: Free cash flow", "source": "Wikipedia", "url": "https://en.wikipedia.org/wiki/Free_cash_flow"}],
                    "takeaway": "If profit rises while cash flow falls for years, check receivables and capex."},
        "steps": ["Start with cash from operations", "Subtract capital expenditure", "Compare the result with net income", "Investigate a widening gap"], "chart": {"pattern": "diverge", "statement": "Profit keeps rising while cash flow falls: earnings that aren't turning into cash."},
        "quiz": [
            {"q": "Net income has risen for three years while operating cash flow has fallen. What should you check first?",
             "type": "application",
             "options": ["Growth in accounts receivable", "Changes in the dividend policy", "Changes in the share count",
                         "Changes in the tax rate paid"],
             "answer": 0, "why": "Receivables growing faster than revenue means sales are booked but the cash isn't collected."},
            {"q": "Free cash flow is most commonly calculated as:", "type": "recall",
             "options": ["Net income plus dividends paid", "Operating cash flow minus capex",
                         "EBITDA minus interest expense", "Revenue minus cost of goods sold"],
             "answer": 1, "why": "FCF is the cash left after the investment needed to sustain and grow the business."},
            {"q": "A project's IRR is 9% and the firm's WACC is 7.5%. On these numbers alone, the project:",
             "type": "application",
             "options": ["Destroys value", "Creates value", "Breaks even", "Can't be judged without the payback period"],
             "answer": 1, "why": "An IRR above the cost of capital means a positive NPV at that cost of capital."},
        ],
    },
    "crea": {
        "reading": {"title": "Generate first, judge later",
                    "summary": "Divergent-thinking research separates producing ideas from evaluating them. Judging "
                               "too early reduces both how many ideas you have and how original they are.",
                    "body": "Divergent thinking produces many possible answers; convergent thinking picks the best one. Mixing them in the same moment slows both, because each idea gets criticised before the next one appears.\n\nIn a timed round, write everything down, including ideas that seem silly. The unusual ones tend to come after the obvious answers run out.\n\nOnly when the time is up, switch modes: group similar ideas, then pick the few that are both original and workable.",
                    "links": [{"title": "Wikipedia: Divergent thinking", "source": "Wikipedia", "url": "https://en.wikipedia.org/wiki/Divergent_thinking"}],
                    "takeaway": "Write every idea until the timer ends, then filter."},
        "steps": ["Set a timer", "Write every idea without judging it", "Keep going after the obvious answers run out", "Only then group and pick the best"], "chart": {"pattern": "diminishing", "statement": "Easy ideas come fast at first, then each new idea takes longer."},
        "prompt": {"object": "a paper clip", "task": "List as many unusual uses as you can."},
    },
}

def custom_sample_plan(info: dict) -> dict:
    """Starter tasks for an area the learner added, used until its agent writes real ones.

    Quizzes and scenarios need content about the area, so without a key they wait for the agent."""
    name = info["name"]
    plan = {"reading": {"title": "Deliberate practice",
                        "summary": "Skills grow fastest in short, focused sessions on one weak sub-skill, with quick "
                                   "feedback, rather than in long sessions that repeat what is already easy.",
                        "body": "Deliberate practice means working at the edge of what you can do, on one specific weakness, with feedback right away. It feels harder than ordinary practice, which is why it works.\n\nSplit the skill into parts, pick the weakest one, and set a small goal you can check within the session. Short, focused blocks of 15 to 25 minutes beat long sessions that drift into what is already comfortable.",
                        "links": [{"title": "Wikipedia: Practice learning method", "source": "Wikipedia", "url": "https://en.wikipedia.org/wiki/Practice_(learning_method)"}],
                        "takeaway": f"Pick the one part of {name} that feels hardest and practise only that today."},
            "applied_adjustment": "", "starter": True}
    kind = info["kind"]
    if kind == "comm":
        plan["prompt"] = {"task": f"the one idea in {name} you wish you had learned first",
                          "audience": "a complete beginner", "limit": 80}
    elif kind == "crea":
        plan["prompt"] = {"object": "a 15-minute break in your day",
                          "task": f"List as many ways to practise {name} in 15 minutes as you can."}
    elif kind == "practice":
        plan["drill"] = {"task": f"Practise the hardest part of {name} you can name, slowly and with full attention.",
                         "minutes": 20, "check": "It feels a little smoother at the end than at the start."}
    else:
        plan["pending"] = True
    return plan


# Daily puzzle: match each term to its meaning.
SAMPLE_PUZZLES = {
    "fin": {"title": "Match the finance terms",
            "pairs": [["Working capital", "Current assets minus current liabilities"],
                      ["Capex", "Spending on long-lived assets such as plant and equipment"],
                      ["WACC", "The blended return a firm must pay its lenders and owners"],
                      ["Accounts receivable", "Money customers owe for goods already delivered"]]},
    "soft": {"title": "Match the software terms",
             "pairs": [["Cache", "A fast store of recent results, kept to avoid repeating work"],
                       ["API", "A defined way for one program to request work from another"],
                       ["Commit", "A saved snapshot of changes in version control"],
                       ["Latency", "The delay between a request and its response"]]},
    "comm": {"title": "Match the writing techniques",
             "pairs": [["Bottom line up front", "State the conclusion before the evidence"],
                       ["Signposting", "Telling readers where the argument is going next"],
                       ["Active voice", "The subject of the sentence performs the action"],
                       ["Audience analysis", "Deciding what the reader already knows and needs"]]},
    "lead": {"title": "Match the leadership practices",
             "pairs": [["Delegation", "Handing ownership of an outcome to someone else"],
                       ["Psychological safety", "A shared belief that speaking up won't be punished"],
                       ["One-on-one", "A regular private meeting focused on the report's needs"],
                       ["Decision log", "A record of what was decided, by whom and why"]]},
}

DEMO_LOG = [
    {"day": 27, "domain": "soft", "text": "Quiz on data structures: 1/3, missed both hash-table questions"},
    {"day": 27, "domain": "lead", "text": "Scenario: chose the fast, unilateral option (rated 45)"},
    {"day": 27, "domain": "crea", "text": "Idea round (a brick): 8 ideas, 3 categories, originality 0.35"},
    {"day": 28, "domain": "comm", "text": "Explanation of working capital: 131 words against an 80-word limit; rubric 13/20"},
    {"day": 28, "domain": "fin", "text": "Quiz on valuation multiples: 3/3"},
    {"day": 30, "domain": "comm", "text": "Explanation of IRR: 118 words against an 80-word limit; rubric 14/20; main point came last"},
    {"day": 30, "domain": "soft", "text": "Quiz on git and HTTP: 2/3, missed hash map complexity"},
    {"day": 30, "domain": "lead", "text": "Scenario: chose the best option (rated 90); justification was one sentence"},
    {"day": 30, "domain": "fin", "text": "Quiz on working capital: 2/3"},
    {"day": 30, "domain": "crea", "text": "Idea round (a shoe): 10 ideas, 5 categories, originality 0.45"},
]

SAMPLE_COUNCIL = {
    "day": 30,
    "memos": {
        "fin": "Reasoning is the strongest area at 70, up 13 since Day 1, with finance quiz accuracy above 80% outside "
               "working capital. The Rhetoric coach could use these finance topics for writing prompts, since the "
               "knowledge is there but the explanations run long.",
        "comm": "Communication rose to 61, but every explanation this week ran 45–65% over the word limit and put the "
                "main point last. The Reasoning tutor's topics are good practice material because accuracy is already high.",
        "soft": "Technology is the weakest selected area at 47: git and APIs are solid, data structures are not. The "
                "Creativity coach could frame data-structure problems as design puzzles.",
        "lead": "People is up 6 to 49; the learner decides quickly but rarely writes down the team's view. The "
                "Rhetoric coach could ask for a two-sentence rationale addressed to the team.",
        "crea": "Creativity reached 57, with originality rising from 0.35 to 0.45 per round. A short idea round before "
                "each People scenario would test whether more options lead to better decisions.",
    },
    "replies": [
        {"from": "fin", "to": "comm", "text": "Agreed, and make the writing topics harder than you think: her finance "
                                              "level supports real company cases, not textbook definitions."},
        {"from": "comm", "to": "lead", "text": "I can take the two-sentence rationale as one of my writing tasks, so "
                                               "it is graded against the word limit too."},
        {"from": "soft", "to": "crea", "text": "Yes to design puzzles, but keep one plain data-structure quiz a week "
                                               "so I can still measure the gap."},
        {"from": "lead", "to": "crea", "text": "Run the idea round right before my scenario, not on a separate day; "
                                               "otherwise we can't tell if more options changed the decision."},
        {"from": "crea", "to": "soft", "text": "Fair. I'll make every second idea round a data-structure design "
                                               "puzzle and leave the quizzes to you."},
    ],
    "bridges": [
        {"areas": ["Reasoning", "Communication"],
         "insight": "Finance knowledge is ahead of the ability to explain it: quiz accuracy is high, but written "
                    "explanations need about half again as many words as the limit allows.",
         "challenge": "80-word stock pitch: explain one company's competitive advantage and its free-cash-flow trend "
                      "to someone who doesn't invest."},
        {"areas": ["People", "Creativity"],
         "insight": "Decisions come fast but from few options, while the idea rounds show 10 options in two minutes "
                    "when asked.",
         "challenge": "Before the next People scenario, list five possible responses in two minutes, then choose "
                      "one and justify it to the team in two sentences."},
    ],
    "adjustments": {
        "comm": "Take writing topics from real company cases the learner already scores well on, and enforce the word limit.",
        "soft": "Spend the next three quizzes on data structures before any new topic.",
        "lead": "Ask for a two-sentence rationale addressed to the team after each scenario.",
        "fin": "Hold difficulty steady and reuse each quiz topic as material for the writing task.",
        "crea": "Make every second idea round a data-structure design puzzle.",
    },
    "trajectory": "The profile is taking an analyst-communicator shape: reasoning and communication lead, technology "
                  "trails. Its role-model type is the Merchant, a pattern common in general management and investing "
                  "roles, and Technology at 47 is the gap that most limits it.",
    "focus": ["Technology: two data-structure quizzes before any new topic",
              "Communication: stay under the word limit on every task",
              "Reasoning: one maintenance finance quiz, reused as writing material"],
}
