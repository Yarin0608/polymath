"""Build a day's plans in the background, all coaches at once.

A Job runs every coach in parallel threads on a snapshot of the learner, so the page stays usable and each
card can be shown as soon as its plan is ready. Web-searched further reading is fetched after the plan and
added when it arrives. Jobs live in a module-level registry keyed by account (or by browser session for
guests), so a reload finds the job again. Nothing here touches Streamlit: the page merges finished plans into
the learner on its next run (see merge()).
"""

import copy
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from . import agents

_JOBS: dict = {}
_LOCK = threading.Lock()
KEEP_SECONDS = 3600


class Job:
    def __init__(self, key: str, day: int, areas: list, names: dict):
        self.key, self.day, self.areas, self.names = key, day, list(areas), names
        self.status = {a: "waiting" for a in areas}      # waiting, planning, articles, ready, failed
        self.plans, self.links, self.errors = {}, {}, {}
        self.merged, self.links_merged = set(), set()
        self.started, self.finished = time.time(), None

    @property
    def done(self) -> bool:
        return self.finished is not None

    def pending_merge(self) -> bool:
        return bool(set(self.plans) - self.merged) or bool(set(self.links) - self.links_merged)


def _run_area(job: Job, llm, snapshot: dict, a: str):
    try:
        job.status[a] = "planning"
        plan = agents.generate_plan(llm, snapshot, a, articles=False)
        if not plan:
            job.status[a], job.errors[a] = "failed", "The agent's plan couldn't be read."
            return
        job.plans[a] = plan
        if getattr(llm, "can_search", False):
            job.status[a] = "articles"
            try:
                found = agents.find_articles(llm, snapshot, a, plan)
            except Exception:
                found = []
            if found:
                job.links[a] = found
        job.status[a] = "ready"
    except Exception as e:  # an LLMError carries a readable message; anything else gets a generic one
        job.status[a] = "failed"
        job.errors[a] = str(e) if e.__class__.__name__ == "LLMError" else "The agent couldn't be reached."


def _run(job: Job, llm, snapshot: dict):
    with ThreadPoolExecutor(max_workers=max(1, len(job.areas))) as pool:
        list(pool.map(lambda a: _run_area(job, llm, snapshot, a), job.areas))
    job.finished = time.time()


def start(key: str, llm, learner: dict, areas: list, names: dict, wait: bool = False) -> Job:
    """Start building plans for `areas` on a snapshot of `learner`. Replaces any earlier job for `key`."""
    from . import state
    job = Job(key, state.day(learner), areas, names)
    snapshot = copy.deepcopy(learner)
    with _LOCK:
        _cleanup()
        _JOBS[key] = job
    t = threading.Thread(target=_run, args=(job, llm, snapshot), daemon=True, name=f"polymath-build-{key}")
    t.start()
    if wait:
        t.join()
    return job


def get(key: str):
    with _LOCK:
        return _JOBS.get(key)


def forget(key: str):
    with _LOCK:
        _JOBS.pop(key, None)


def _cleanup():
    now = time.time()
    for k in [k for k, j in _JOBS.items() if j.done and now - j.finished > KEEP_SECONDS]:
        _JOBS.pop(k, None)


def merge(job: Job, learner: dict) -> list:
    """Move finished plans (and later-arriving reading links) into the learner. Returns the areas changed."""
    from . import state
    changed = []
    if job.day != state.day(learner):
        return changed  # the learner moved on to another day; this job is stale
    for a in [a for a in job.areas if a in job.plans and a not in job.merged]:
        state.set_plan(learner, a, job.plans[a])
        job.merged.add(a)
        changed.append(a)
    for a in [a for a in job.areas if a in job.links and a not in job.links_merged and a in job.merged]:
        plan = learner["plans"].get(a) or {}
        if plan.get("reading", {}).get("title") == job.plans[a]["reading"]["title"]:
            plan["reading"]["links"] = job.links[a]
            plan["reading"]["searched"] = True
        job.links_merged.add(a)
        changed.append(a)
    return changed


def wait_all(timeout: float = 30):
    """For tests and scripts: wait until every running job has finished."""
    end = time.time() + timeout
    while time.time() < end:
        with _LOCK:
            running = [j for j in _JOBS.values() if not j.done]
        if not running:
            return True
        time.sleep(0.05)
    return False
