"""Scores, Elo-style updates and simple statistics."""

import math

K = 6          # maximum points one task can move a score
SCALE = 25     # Elo-style curve width, in score points


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def round1(v):
    return math.floor(v * 10 + 0.5) / 10


def mean(xs):
    xs = list(xs)
    return sum(xs) / len(xs) if xs else 0.0


def stdev(xs):
    xs = list(xs)
    m = mean(xs)
    return math.sqrt(mean([(x - m) ** 2 for x in xs])) if xs else 0.0


def pearson(x, y):
    mx, my = mean(x), mean(y)
    sxy = sum((a - mx) * (b - my) for a, b in zip(x, y))
    sxx = sum((a - mx) ** 2 for a in x)
    syy = sum((b - my) ** 2 for b in y)
    return 0.0 if sxx == 0 or syy == 0 else sxy / math.sqrt(sxx * syy)


def expected(offset: float) -> float:
    """Expected performance (0-1) on a task pitched `offset` points above the learner's level."""
    return 1 / (1 + 10 ** (offset / SCALE))


def update(score: float, performance: float, offset: float, weight: float = 1.0):
    """New score after a task. performance is 0-100. weight scales the change (extra practice counts less).
    Returns (new_score, delta).

    Gains shrink as the score nears 100 and losses shrink as it nears 0, by (100 - score) / 50 and
    score / 50: full size at 50, a fifth at 90. Perfect results keep raising the score, but ever more
    slowly, so 100 is practically out of reach and the trend levels off instead of hitting a ceiling."""
    raw = K * (performance / 100 - expected(offset))
    raw *= (100 - score) / 50 if raw > 0 else score / 50
    delta = round1(raw * weight)
    return round1(clamp(score + delta, 0, 100)), delta


def scaled_profile(target: dict, user: dict, areas: list) -> dict:
    """Rescale a role model's profile to the learner's mean and spread, to overlay shapes on one radar."""
    u = [user[a] for a in areas]
    v = [target[a] for a in areas]
    mu, su = mean(u), stdev(u)
    mv, sv = mean(v), stdev(v) or 1
    return {a: clamp(mu + (target[a] - mv) * (su / sv), 0, 100) for a in areas}


def sign(v: float) -> str:
    if v > 0:
        return f"+{v:.1f}"
    if v < 0:
        return f"−{abs(v):.1f}"
    return "±0.0"
