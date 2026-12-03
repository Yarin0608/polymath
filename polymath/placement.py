"""Optional placement test at sign-up: three questions per area (easy, medium, hard).

Everyone starts at 50 in every area. Learners who take the test start where their answers put them instead:
easy, medium and hard questions are worth 1, 2 and 3 points, and the six points map onto 30-70, so getting
the easy and medium questions right (3 of 6 points) lands on 50. The range stays narrow on purpose:
three questions are a rough estimate, and graded work moves the score from there.
"""

from .areas import AREAS

LOW, HIGH = 30, 70
POINTS = {"easy": 1, "medium": 2, "hard": 3}

# answer = index of the correct option. Creativity uses Remote Associates items (one word that fits all three).
PLACEMENT = [
    {"area": "comm", "level": "easy",
     "q": "You're emailing your manager to approve a budget. Which opening line gets to the point fastest?",
     "options": ["I hope you're having a good week and that the project is going well.",
                 "Please approve the $2,000 training budget by Friday so we can book the course.",
                 "As you may know, the team has been discussing a training course for a while now.",
                 "I wanted to reach out about something that came up in our last meeting."], "answer": 1},
    {"area": "comm", "level": "medium",
     "q": "Which is the most concise version of: “At this point in time, we have made the decision to postpone "
          "the meeting due to the fact that several people are unavailable”?",
     "options": ["We're postponing the meeting because several people are unavailable.",
                 "At this time, we've decided on postponing the meeting since several people can't make it.",
                 "Due to unavailability, the meeting is being postponed by us at this point.",
                 "The meeting, at this point in time, has been postponed due to people."], "answer": 0},
    {"area": "comm", "level": "hard",
     "q": "Which rewrite best explains this to a non-technical executive: “p99 latency regressed 40% "
          "post-deploy owing to N+1 queries”?",
     "options": ["The 99th-percentile latency metric regressed 40% after the latest deployment due to N+1 query patterns.",
                 "Performance has been somewhat worse since the latest release, for technical reasons we're checking.",
                 "Since Tuesday's update, the slowest 1% of requests take 40% longer: the code queries the database "
                 "too often.",
                 "We had an N+1 problem after the release, which the engineering team is now handling."], "answer": 2},

    {"area": "soft", "level": "easy",
     "q": "What does a web address starting with https:// tell you?",
     "options": ["The site loads faster than plain http pages", "Traffic between you and the site is encrypted",
                 "The site is run by a government agency", "The site has been checked and shows no ads"], "answer": 1},
    {"area": "soft", "level": "medium",
     "q": "What does this Python code print?\n\nfor i in range(3):\n    print(i)",
     "options": ["1 2 3", "0 1 2", "0 1 2 3", "3"], "answer": 1},
    {"area": "soft", "level": "hard",
     "q": "Binary search on a sorted list of 1,000,000 items needs at most about how many comparisons?",
     "options": ["20", "1,000", "500,000", "1,000,000"], "answer": 0},

    {"area": "lead", "level": "easy",
     "q": "A reliable teammate misses a deadline for the first time. What's the best first step?",
     "options": ["Report the missed deadline to your manager right away",
                 "Ask them privately what happened and how you can help",
                 "Quietly redo their work yourself so nobody notices",
                 "Bring it up in the next team meeting for everyone"], "answer": 1},
    {"area": "lead", "level": "medium",
     "q": "Two team members disagree strongly about an approach, and the deadline is close. As the lead, you:",
     "options": ["Let them argue it out until one of them finally gives in",
                 "Go with whichever view the more senior person holds, to save time",
                 "Hear both views briefly, decide, and explain your reasons to both",
                 "Postpone the decision until after the deadline has passed"], "answer": 2},
    {"area": "lead", "level": "hard",
     "q": "Which feedback on a peer's presentation is most likely to help them improve?",
     "options": ["“That was a bit confusing in places, so maybe tighten it up next time.”",
                 "“Great job overall! I enjoyed it and honestly wouldn't change a thing about it.”",
                 "“I couldn't tell which number on the budget slide was the total; label it.”",
                 "“A few others felt it was weak too, so you should probably redo it.”"], "answer": 2},

    {"area": "fin", "level": "easy",
     "q": "A $40 shirt is 25% off. What do you pay?",
     "options": ["$10", "$30", "$35", "$15"], "answer": 1},
    {"area": "fin", "level": "medium",
     "q": "Every manager at the company attends the training. Sam attends the training. What follows?",
     "options": ["Sam must therefore be one of the managers", "Sam cannot be one of the company's managers",
                 "We can't tell whether Sam is a manager", "Everyone at the training is a manager"],
     "answer": 2},
    {"area": "fin", "level": "hard",
     "q": "A bat and a ball cost $1.10 together. The bat costs $1.00 more than the ball. How much is the ball?",
     "options": ["10 cents", "5 cents", "1 cent", "15 cents"], "answer": 1},

    {"area": "crea", "level": "easy",
     "q": "Find the one word that goes with all three: cottage · Swiss · cake",
     "options": ["house", "cheese", "chocolate", "bread"], "answer": 1},
    {"area": "crea", "level": "medium",
     "q": "Find the one word that goes with all three: falling · actor · dust",
     "options": ["rain", "film", "star", "powder"], "answer": 2},
    {"area": "crea", "level": "hard",
     "q": "Find the one word that goes with all three: dew · comb · bee",
     "options": ["drop", "hair", "hive", "honey"], "answer": 3},
]


def score_placement(answers: dict) -> dict:
    """answers: {question index: chosen option index, or None for "I don't know"}. Returns {area: start score}."""
    pts = {a: 0 for a in AREAS}
    total = {a: 0 for a in AREAS}
    for i, q in enumerate(PLACEMENT):
        total[q["area"]] += POINTS[q["level"]]
        if answers.get(i) == q["answer"]:
            pts[q["area"]] += POINTS[q["level"]]
    return {a: round(LOW + (HIGH - LOW) * pts[a] / total[a]) for a in AREAS if total[a]}
