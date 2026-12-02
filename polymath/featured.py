"""Ten famous people with ratings stored ahead of time, so learners can compare without running research.

Ratings follow the same rules as the research agent (see agents.person_prompt): each area is scored against the
best people in history in that area, not against other famous people, and each profile keeps a clear shape.
Fitness is not rated, because public figures rarely have documented fitness records.
"""

import re

from .areas import COMPARE_AREAS


def _wiki(title):
    return {"title": f"Wikipedia: {title.replace('_', ' ')}", "url": f"https://en.wikipedia.org/wiki/{title}"}


# v order: comm, soft (Technology), lead (People), fin (Reasoning), crea
_RAW = [
    ("Morris Chang", "1931–", "Morris_Chang",
     "Engineer and executive who founded TSMC in 1987 and created the dedicated semiconductor foundry model.",
     (60, 84, 90, 94, 70),
     ("Speaks in precise, measured terms and writes long-form memoirs, but is not known as a stirring public speaker.",
      "Stanford PhD in electrical engineering; ran semiconductor operations at Texas Instruments for over 20 years.",
      "Built TSMC's disciplined culture and led it, as founder and chairman, to become the world's largest foundry.",
      "Known for rigorous strategy, including learning-curve pricing at TI and the bet that chip design and "
      "manufacturing would split.",
      "The pure-play foundry was a new business model, though his style is disciplined execution more than invention.")),
    ("Elon Musk", "1971–", "Elon_Musk",
     "Entrepreneur behind SpaceX and Tesla, known for reusable rockets and mass-market electric cars.",
     (66, 88, 70, 78, 95),
     ("Reaches a very large audience directly on X, though his public statements are often off-the-cuff and "
      "contested.",
      "Chief engineer at SpaceX and deeply involved in product engineering at Tesla.",
      "Recruits strong engineers and sets extreme goals, but runs a high-pressure style with frequent executive "
      "turnover.",
      "Argues from first principles to cut costs, as with rocket reuse, though several timelines and bets have "
      "slipped.",
      "Pursues ideas others dismissed, such as landing and reflying orbital rocket boosters.")),
    ("Jensen Huang", "1963–", "Jensen_Huang",
     "Co-founder and CEO of Nvidia, which turned the graphics chip into the engine of modern AI computing.",
     (80, 93, 87, 82, 66),
     ("Delivers long, technical keynotes at Nvidia GTC that explain complex products to broad audiences.",
      "Trained as an electrical engineer and chip designer; has led Nvidia's GPU and CUDA platform since 1993.",
      "Runs a flat organisation with around 60 direct reports and has kept the founding team for three decades.",
      "Made a long, costly bet on general-purpose GPU computing years before it paid off.",
      "Saw GPUs as general computers early, though his strength is platform strategy more than original ideas.")),
    ("Steve Jobs", "1955–2011", "Steve_Jobs",
     "Co-founder of Apple who shaped the Macintosh, iPod and iPhone and led Pixar.",
     (96, 62, 74, 72, 93),
     ("His product keynotes, such as the 2007 iPhone launch, and his 2005 Stanford speech are widely studied.",
      "Not an engineer himself; Steve Wozniak designed the early Apple computers.",
      "Recruited and inspired exceptional teams but was demanding and was forced out of Apple in 1985.",
      "On his return in 1997 he cut Apple's sprawling product line down to four core products.",
      "Combined design, technology and taste into product categories people had not imagined.")),
    ("Warren Buffett", "1930–", "Warren_Buffett",
     "Investor who built Berkshire Hathaway into one of the largest companies in the world.",
     (86, 30, 74, 97, 52),
     ("His annual letters to shareholders explain investing in plain, witty language.",
      "Avoided technology stocks for decades because he said he didn't understand them.",
      "Runs Berkshire by trusting a small number of managers and leaving them alone.",
      "Among the most successful capital allocators in history, with a long record of disciplined decisions.",
      "Refined Benjamin Graham's value investing rather than inventing a new approach.")),
    ("Oprah Winfrey", "1954–", "Oprah_Winfrey",
     "Talk-show host and media executive behind The Oprah Winfrey Show and Harpo Productions.",
     (97, 35, 90, 74, 70),
     ("Hosted the top-rated daytime talk show for 25 years, known for her interviewing and empathy.",
      "No documented technical work.",
      "Built a large and loyal audience and used it to launch books, careers and causes.",
      "Took ownership of her show through Harpo Productions, a rare move for a host at the time.",
      "Created new formats such as Oprah's Book Club, though her core strength is connection, not invention.")),
    ("Marie Curie", "1867–1934", "Marie_Curie",
     "Physicist and chemist who discovered polonium and radium and won Nobel Prizes in two sciences.",
     (55, 92, 66, 90, 82),
     ("Wrote clear scientific papers, but was private and rarely sought public attention.",
      "Pioneered experimental methods for measuring and isolating radioactive elements.",
      "Organised mobile X-ray units for the French army in the First World War and led a major research institute.",
      "Her careful quantitative work showed radioactivity was a property of the atom itself.",
      "Opened a new field of research with the discovery of two new elements.")),
    ("Hayao Miyazaki", "1941–", "Hayao_Miyazaki",
     "Animator and director who co-founded Studio Ghibli and made Spirited Away.",
     (72, 45, 68, 55, 98),
     ("Tells deeply moving stories on screen, but gives few interviews and is famously blunt in them.",
      "Champions hand-drawn animation and has been openly sceptical of computer-generated work.",
      "A demanding director who trained a generation of animators at Studio Ghibli.",
      "Left most business decisions to producer Toshio Suzuki.",
      "Among the most original filmmakers of his time; two of his films won the Academy Award for animation.")),
    ("Satya Nadella", "1967–", "Satya_Nadella",
     "CEO of Microsoft since 2014, who led its shift to cloud computing and AI.",
     (80, 82, 94, 86, 62),
     ("Explains strategy calmly and wrote Hit Refresh about changing Microsoft's culture.",
      "An engineer by training who ran Microsoft's server and cloud business before becoming CEO.",
      "Rebuilt Microsoft's culture around a growth mindset and repaired relationships with partners and rivals.",
      "Bet the company on Azure and an early, large partnership with OpenAI.",
      "Strong at spotting where the industry is going, less known for original product ideas.")),
    ("Taylor Swift", "1989–", "Taylor_Swift",
     "Singer-songwriter and the first artist to win the Grammy for Album of the Year four times.",
     (93, 38, 82, 78, 92),
     ("Writes her own songs and speaks directly and consistently to a very large fan base.",
      "No documented technical work.",
      "Mobilises fans at a scale that moves ticket sales and voter registration drives.",
      "Re-recorded her early albums to regain value from them after her master recordings were sold.",
      "Has reinvented her musical style several times across country, pop and folk.")),
]


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def featured_people() -> list:
    out = []
    for name, years, wiki, known, scores, ev in _RAW:
        v = dict(zip(COMPARE_AREAS, scores))
        v["phys"] = None
        evidence = dict(zip(COMPARE_AREAS, ev))
        evidence["phys"] = ""
        out.append({"id": "f-" + slug(name), "name": name, "years": years, "known_for": known, "v": v,
                    "evidence": evidence, "confidence": "high", "sources": [_wiki(wiki)]
                    + ([{"title": "Berkshire Hathaway shareholder letters",
                         "url": "https://www.berkshirehathaway.com/letters/letters.html"}] if wiki == "Warren_Buffett" else []),
                    "method": "pre-researched", "researched_day": None, "custom": False, "featured": True})
    return out


FEATURED_NAMES = {name.lower() for name, *_ in _RAW}
