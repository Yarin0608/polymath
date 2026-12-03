"""Polymath: a multi-agent coach for growth across several areas.

Run locally:  streamlit run app.py
"""

import copy
import hashlib
import html
import json
import math
import os
import random
import re
import time
from pathlib import Path

import sys

import pandas as pd
import plotly.graph_objects as go
import streamlit as st


def _drop_changed_modules():
    """Streamlit Cloud pulls a new commit into the running app but can keep older copies of our modules in memory,
    which breaks imports of anything new. If any file in polymath/ changed since the last run, forget the cached
    modules so the imports below load the current files."""
    pkg = Path(__file__).resolve().parent / "polymath"
    now = {f.name: f.stat().st_mtime for f in pkg.glob("*.py")}
    before = getattr(sys, "_polymath_mtimes", None)
    if before is not None and before != now:
        for name in [m for m in sys.modules if m == "polymath" or m.startswith("polymath.")]:
            del sys.modules[name]
    sys._polymath_mtimes = now


_drop_changed_modules()

import streamlit_sortables  # noqa: E402

from polymath import agents, auth, builder, games, lessons, store, vault  # noqa: E402
from polymath import state as S  # noqa: E402
from polymath.areas import (AREA, AREAS, COMPARE_AREAS, CUSTOM_COLORS, CUSTOM_KINDS, DEFAULT_WEIGHT, MAX_OWN_TOPICS, TOPICS,
                            next_weight, INTENSITY, MAX_CUSTOM, MIN_AREAS, MIN_CORE, all_keys, area_map,
                            clean_name, core_of, name_taken, ordered)
from polymath.content import SAMPLE_COUNCIL
from polymath.featured import FEATURED_NAMES, featured_people, slug  # noqa: E402
from polymath.placement import PLACEMENT, score_placement  # noqa: E402
from polymath.llm import PROVIDERS, LLMError, MODEL_FAST, MODEL_MAIN, detect_provider, from_env, make_llm
from polymath.role_models import (FAMILIES, FIGURES, TYPE, TYPES, POLYMATH_SPREAD, builtin_people, code_for, compare,
                                  describe, figure_matches, person_type, rated_areas)
from polymath.scoring import round1, scaled_profile, sign


def load_dotenv(path=".env"):
    """Read KEY=VALUE lines from .env for local runs, without overriding real environment variables."""
    p = Path(path)
    if not p.exists():
        return
    for line in p.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


load_dotenv()
st.set_page_config(page_title="Polymath", page_icon="⬢", layout="wide")

def _theme_type():
    try:
        return st.context.theme.type or "light"
    except Exception:
        return "light"


DARK = _theme_type() == "dark"
# Colours for the app's own HTML, charts and diagrams; Streamlit's widgets follow .streamlit/config.toml.
PALETTE = {
    False: {"accent": "#2B3A67", "muted": "#5A6170", "text": "#171C26", "card": "#FFFFFF", "soft": "#F6F7F3",
            "line": "#D8DCD3", "grid": "#E3E6DE", "dash": "#9AA1AE", "you_fill": "rgba(43,58,103,0.16)",
            "start": "#8A909C"},
    True: {"accent": "#9DB0EE", "muted": "#A3AAB7", "text": "#E5E7EB", "card": "#1B1F27", "soft": "#191D24",
           "line": "#333A46", "grid": "#2C323D", "dash": "#5E6675", "you_fill": "rgba(157,176,238,0.20)",
           "start": "#7D8494"},
}[DARK]
ACCENT = PALETTE["accent"]
MUTED = PALETTE["muted"]
TEXT = PALETTE["text"]

# One stylesheet for the whole app. Fonts, radii and colours of Streamlit's own widgets come from the theme in
# .streamlit/config.toml; these rules style the app's own HTML and hide Streamlit's toolbar and menu.
APP_CSS = """
:root {--pm-accent:%(accent)s; --pm-muted:%(muted)s; --pm-text:%(text)s; --pm-card:%(card)s; --pm-soft:%(soft)s;
       --pm-line:%(line)s; --pm-grid:%(grid)s; --pm-dash:%(dash)s; --pm-radius: 12px;}
/* Streamlit chrome: toolbar, menu, deploy button, footer and the coloured top line */
[data-testid="stToolbarActions"], [data-testid="stMainMenu"], #MainMenu, [data-testid="stAppDeployButton"],
[data-testid="stDecoration"], footer, [data-testid="stStatusWidget"] {display: none !important;}
header[data-testid="stHeader"] {background: transparent;}
.block-container {padding-top: 2.6rem; max-width: 1240px;}
/* one font: numbers line up with tabular figures instead of a monospace face */
.pm-agent, .pm-label, .pm-chip, .pm-code, .pm-score {font-family: inherit; font-variant-numeric: tabular-nums;}
.pm-head {border-top: 4px solid var(--c); padding: 2px 0 6px; display:flex; justify-content:space-between; gap:12px;}
.pm-agent {font-weight:650; font-size:11.5px; line-height:1.3; letter-spacing:.07em; text-transform:uppercase; color: var(--c);}
.pm-area {font-weight:700; font-size:19px; line-height:1.25;}
.pm-score {text-align:right; font-weight:600; font-size:26px; line-height:1;}
.pm-chip {display:inline-block; font-weight:500; font-size:12px; padding:1px 8px; border-radius:6px;
          border:1px solid var(--pm-line); background:var(--pm-soft); color:var(--pm-muted); white-space:nowrap;}
.pm-up {color:#1D8556;} .pm-down {color:#B8382E;}
.pm-label {font-weight:600; font-size:11.5px; letter-spacing:.07em; text-transform:uppercase; color:var(--pm-muted); margin: 6px 0 2px;}
.pm-take {border-left:3px solid var(--c); padding-left:9px; color:var(--pm-muted); font-size:14px; margin:6px 0 8px;}
/* one card style: the same border, radius and background as st.container(border=True) */
.pm-type, .pm-mini {background:var(--pm-card); border:1px solid var(--pm-line); border-radius:var(--pm-radius);}
.pm-type {padding:18px 20px; border-top:6px solid var(--c);}
.pm-type h2 {margin:0; padding:0; font-size:30px;}
.pm-code {font-weight:650; font-size:15px; color: var(--c); letter-spacing:.04em;}
.pm-mini {padding:10px 12px; height:100%%;}
.pm-mini.me {border:2px solid var(--c); box-shadow: 0 0 0 2px color-mix(in srgb, var(--c) 18%%, transparent);}
.pm-mini b {font-size:15px;}
.pm-mini .pm-code {font-size:12px;}
.pm-mini p {font-size:13px; color:var(--pm-muted); margin:4px 0 0;}
.pm-fam {border-left:5px solid var(--c); padding:2px 0 2px 10px; margin:14px 0 8px;}
.pm-fam b {font-size:17px;} .pm-fam span {color:var(--pm-muted); font-size:13.5px;}
.pm-hero {text-align:center; margin: 6vh 0 26px;}
.pm-hero .pm-logo {font-size: 54px; line-height: 1; color: var(--pm-accent);}
.pm-hero h1 {font-size: 40px; margin: 10px 0 6px; padding: 0;}
.pm-hero p {color: var(--pm-muted); font-size: 17px; max-width: 34ch; margin: 0 auto;}
.pm-memo {border-left:3px solid var(--c); background:var(--pm-soft); border-radius:0 8px 8px 0; padding:7px 11px; margin:6px 0; font-size:14px;}
/* Today: one row per step */
[class*="st-key-step-"] button {justify-content:flex-start; text-align:left; min-height:48px; padding:8px 14px;}
[class*="st-key-step-"] button div, [class*="st-key-step-"] button p {text-align:left; justify-content:flex-start;}
/* first-run screens: no sidebar, a narrow column, big option cards and topic bubbles */
.stApp:has(.st-key-pm-onboarding) [data-testid="stSidebar"],
.stApp:has(.st-key-pm-onboarding) [data-testid="stSidebarCollapsedControl"],
.stApp:has(.st-key-pm-onboarding) [data-testid="stExpandSidebarButton"] {display:none !important;}
.stApp:has(.st-key-pm-onboarding) .block-container {max-width: 780px;}
.pm-q {font-size: 30px; font-weight: 750; line-height: 1.2; margin: 14px 0 6px;}
.pm-sub {color: var(--pm-muted); font-size: 16px; margin: 0 0 18px;}
.pm-steps {height: 5px; border-radius: 3px; background: var(--pm-grid); overflow: hidden; margin-top: 4px;}
.pm-steps div {height: 100%%; background: var(--pm-accent); border-radius: 3px; transition: width .35s;}
[class*="st-key-opt-"] button {width: 100%%; min-height: 62px; justify-content: flex-start; text-align: left;
    padding: 12px 18px; border-radius: 14px; border: 1.5px solid var(--pm-line); background: var(--pm-card);}
[class*="st-key-opt-"] button:hover {border-color: var(--pm-accent);}
[class*="st-key-opt-"] button div {justify-content: flex-start; text-align: left;}
[class*="st-key-opt-"] button p {font-size: 16px; line-height: 1.35; text-align: left;}
[class*="st-key-bubbles-"] {padding: 6px 0 14px; min-height: 260px;}
@keyframes pm-float {0%%, 100%% {transform: translateY(0);} 50%% {transform: translateY(-6px);}}
[class*="st-key-bub-"] {animation: pm-float 6s ease-in-out infinite;}
[class*="st-key-bub-"] button {border-radius: 50%%; border: none; color: #fff; padding: 8px; font-weight: 650;
    transition: width .25s ease, height .25s ease, opacity .25s ease, box-shadow .25s ease; white-space: normal;}
[class*="st-key-bub-"] button div, [class*="st-key-bub-"] button p {white-space: normal; overflow: visible;
    text-overflow: clip; max-width: 100%%;}
[class*="st-key-bub-"] button p {font-size: 13.5px; line-height: 1.15; font-weight: 650; text-align: center;
    word-break: normal; overflow-wrap: normal; hyphens: auto;}
[class*="st-key-bub-"] button:hover {filter: brightness(1.07); color: #fff;}
[class*="st-key-bub-"] button:focus:not(:active) {color: #fff;}
[class*="st-key-bub-"][class*="-add"] button {background: transparent !important; color: var(--pm-accent) !important;
    border: 2px dashed var(--pm-dash) !important; opacity: 1 !important; box-shadow: none !important;}
/* header: actions above the stats on phones, in the Today tab on wider screens */
.st-key-pm-act-mob {display:none;}
.st-key-pm-stats {gap: 10px 22px; justify-content:flex-end; flex-wrap: nowrap;}
.st-key-pm-stats > div {flex: 1 1 0 !important; min-width: 0; width: auto !important;}
@media (max-width: 640px) {
  .block-container {padding-top: 1.6rem;}
  .st-key-pm-act-mob {display:block;}
  .st-key-pm-act-desk {display:none;}
  .st-key-pm-stats {display:grid !important; grid-template-columns: 1fr 1fr; gap: 4px 14px;}
  .st-key-pm-stats [data-testid="stMetricValue"] {font-size: 1.5rem;}
  [class*="st-key-bub-"] {zoom: .78;}
  /* every tab, Setup included, stays reachable: the tab bar wraps onto a second line */
  [data-testid="stTabs"] [role="tablist"] {flex-wrap: wrap; row-gap: 2px; overflow: visible;}
  [data-testid="stTabs"] [role="tablist"] button {flex: 0 0 auto;}
  .pm-hero h1 {font-size: 32px;}
  .pm-q {font-size: 25px;}
}
"""
st.markdown("<style>" + APP_CSS % PALETTE + "</style>", unsafe_allow_html=True)

ss = st.session_state

# ---------------------------------------------------------------- day and night mode
# Streamlit keeps the chosen theme in the browser and applies it on load, so switching reloads the page.
# The session (learner, pasted key, onboarding answers) is parked on the server for a few minutes under a
# random token and picked up again after the reload, so nothing is lost, signed in or not.
THEME_KEYS = ("learner", "onboarding", "ob", "ob_from", "api_key", "provider_choice", "model_name", "base_url",
              "timers", "flash")


@st.cache_resource
def _theme_stash():
    return {}


def _restore_after_theme_switch():
    token = st.query_params.get("restore")
    if not token:
        return
    del st.query_params["restore"]
    box = _theme_stash()
    now = time.time()
    for k in [k for k, v in box.items() if now - v[0] > 600]:
        box.pop(k, None)
    item = box.pop(token, None)
    if item:
        for k, v in item[1].items():
            ss.setdefault(k, v)


def switch_theme(mode):
    """mode: "Light" or "Dark"."""
    token = os.urandom(12).hex()
    _theme_stash()[token] = (time.time(), {k: ss[k] for k in THEME_KEYS if k in ss})
    st.html(
        "<script>try { localStorage.setItem('stActiveTheme-' + window.location.pathname + '-v2', "
        f"JSON.stringify('{mode}')); }} catch (e) {{}}\n"
        f"const u = new URL(window.location.href); u.searchParams.set('restore', '{token}');\n"
        "window.location.replace(u.toString());</script>",
        unsafe_allow_javascript=True)
    st.stop()


def appearance_toggle(place="sidebar"):
    cur = "Night" if DARK else "Day"
    pick = st.segmented_control("Appearance", ["Day", "Night"], default=cur, key=f"appearance-{place}-{cur}",
                                   help="Day or night colours for the whole app. Switching reloads the page; "
                                        "your progress stays.")
    if pick and pick != cur:
        switch_theme("Dark" if pick == "Night" else "Light")


_restore_after_theme_switch()


def default_to_day():
    """Day is the default. Streamlit follows the device's setting until someone picks a theme, so a phone in dark
    mode would open at night: on the first run of a session in night mode, if the browser holds no saved choice
    (or only "System"), switch to day once, keeping the session as switch_theme does. A chosen Night stays."""
    if not DARK or ss.get("_theme_checked"):
        return
    ss._theme_checked = True
    token = os.urandom(12).hex()
    _theme_stash()[token] = (time.time(), {k: ss[k] for k in THEME_KEYS if k in ss})
    st.html(
        "<script>const k = 'stActiveTheme-' + window.location.pathname + '-v2'; let v = null;\n"
        "try { v = JSON.parse(localStorage.getItem(k)); } catch (e) {}\n"
        "if (!v || v === 'System') { try { localStorage.setItem(k, JSON.stringify('Light')); } catch (e) {}\n"
        f"  const u = new URL(window.location.href); u.searchParams.set('restore', '{token}');\n"
        "  window.location.replace(u.toString()); }</script>",
        unsafe_allow_javascript=True)


default_to_day()


def privacy_page():
    """Linked from Google's sign-in screen, so it must work without signing in."""
    st.markdown("""
<div class='pm-hero' style='margin-top:3vh'><div class='pm-logo'>⬢</div><h1>Polymath privacy</h1>
<p>Polymath is a class project for Yale CPSC 1710 (Fall 2026).</p></div>
""", unsafe_allow_html=True)
    st.markdown("""
**What we get from Google.** When you sign in with Google, Polymath receives your name and email address. It does not
get access to your Gmail, Drive or anything else in your Google account.

**What we store.** For signed-in users, Polymath stores your progress (the areas you chose, your scores, the answers
and notes you submit, and people you compared yourself with) in a database, under your email address. If you choose
**Save key to my account**, it also stores your AI API key, encrypted with a key tied to your account; the saved key
is never shown again in the browser. Without signing in, nothing is stored: your progress stays in the browser tab.

**What is sent to AI providers.** To write and grade your tasks, Polymath sends the task, your answers and your scores
to the AI provider of the key you use (for example Anthropic, OpenRouter or OpenAI). Their privacy policies apply to
that data, and usage is billed to the key's account.

**What we don't do.** No ads, no selling or sharing of data, no tracking beyond what the hosting service
(Streamlit Community Cloud) records to run the app.

**Deleting your data.** Signed-in users can click **Delete my data** in the sidebar. **Delete my progress, keep my
key** removes your name, scores, lessons, answers, topics and researched people but keeps your encrypted key, so
you can start again without pasting it. **Delete everything, key included** removes both. **Delete saved key**
removes only the key. You can also ask the app owner through
[the project's GitHub page](https://github.com/Yarin0608/polymath/issues).
""")
    if st.button("Open Polymath", type="primary"):
        st.query_params.clear()
        st.rerun()


if st.query_params.get("page") == "privacy":
    privacy_page()
    st.stop()


# ------------------------------------------------------------------ session setup

def esc(x):
    return html.escape(str(x))


def flash(msg, kind="info"):
    ss.setdefault("flash", []).append((kind, msg))


def show_flash():
    pop = ss.pop("score_pop", None)
    if pop:
        d = pop["delta"]
        color = "green" if d > 0 else "red" if d < 0 else "gray"
        st.toast(f"**{pop['name']}** :{color}[**{'+' if d > 0 else ''}{d:.1f}**] → {pop['new']:.1f}  \n{pop['why']}",
                 icon="📈" if d > 0 else "📉" if d < 0 else "➖", duration="long")
    for kind, msg in ss.pop("flash", []):
        icon = {"ok": "✅", "warn": "⚠️", "info": "ℹ️"}.get(kind, "ℹ️")
        st.toast(msg, icon=icon)


def score_pop(a):
    """Queue the score message for the last graded task in area a."""
    ev = L.get("last_event") or {}
    if ev.get("area") == a:
        ss["score_pop"] = {"name": A[a]["name"], "delta": ev["delta"], "new": ev["new"], "why": S.why_text(ev)}


def delta_html(d):
    color = "#1D8556" if d > 0 else "#B8382E" if d < 0 else MUTED
    return f"<b style='color:{color}'>{'+' if d > 0 else ''}{d:.1f}</b>"


MD_LINK_RE = re.compile(r"\[([^\]]+)\]\((https?://[^\s)]+)\)")
BARE_URL_RE = re.compile(r"(?<![\"'=>])(https?://[^\s<)]+)")


def rich(text):
    """Escape text for HTML but turn Markdown links and bare URLs into real links."""
    out, last = [], 0
    for m in MD_LINK_RE.finditer(text or ""):
        out.append(esc(text[last:m.start()]))
        out.append(f"<a href='{esc(m.group(2))}' target='_blank' rel='noopener'>{esc(m.group(1))}</a>")
        last = m.end()
    out.append(esc((text or "")[last:]))
    return BARE_URL_RE.sub(lambda m: f"<a href='{m.group(1)}' target='_blank' rel='noopener'>{m.group(1)}</a>",
                           "".join(out))


def _secrets_section(name):
    try:
        return st.secrets[name] if name in st.secrets else None
    except Exception:  # no secrets file
        return None


def _export_root_secrets():
    """Copy top-level secrets into the environment, where the storage and encryption code reads them.

    Community Cloud sets these environment variables only when the app starts, so after the owner edits the
    secrets the current values in st.secrets win; that way a corrected password works without a reboot."""
    try:
        for k in ("DATABASE_URL", vault.ENV):
            if k in st.secrets and isinstance(st.secrets[k], str):
                os.environ[k] = st.secrets[k]
    except Exception:
        pass


_export_root_secrets()
AUTH_CFG = _secrets_section("auth")
AUTH = AUTH_CFG is not None
AUTH_PROVIDER = "google" if AUTH and "google" in AUTH_CFG else None


def signed_in():
    return AUTH and auth.user() is not None


def account_id():
    return auth.user()["email"] if signed_in() else None


def can_save_key():
    """Signed-in users can keep an encrypted key on their account when the owner set up a database and secret."""
    return signed_in() and store.enabled() and vault.enabled()


def persist():
    L = ss.learner
    if L.get("demo") or not store.enabled():
        return
    lid = account_id()
    if store.is_shared() and not lid:
        return  # a shared hosted database only keeps signed-in users' progress
    try:
        store.save(L, lid)
    except Exception:
        flash("Couldn't save to the database; your progress is still in this session.", "warn")


def pasted_key():
    """The key, provider, model and base URL typed into the sidebar, or None."""
    key = (ss.get("api_key") or "").strip()
    if not key:
        return None
    choice = ss.get("provider_choice", "auto")
    provider = detect_provider(key) if choice == "auto" else choice
    model = (ss.get("model_name") or "").strip() or None if provider != "anthropic" else None
    return {"provider": provider, "key": key, "model": model, "base_url": (ss.get("base_url") or "").strip() or None}


def get_llm():
    """A client for the pasted key, else the key saved to the user's account, else a key in the environment."""
    rec = pasted_key() or (ss.get("_saved_key") if can_save_key() else None)
    if rec:
        provider, key, model, base_url = rec["provider"], rec["key"], rec.get("model"), rec.get("base_url")
    else:
        env = from_env()
        if not env:
            ss.pop("_llm", None)
            return None
        provider, key, model, base_url = env
    sig = hashlib.sha256(f"{provider}|{model}|{base_url}|{key}|{id(make_llm)}".encode()).hexdigest()  # no second copy of the key
    if ss.get("_llm_sig") != sig or "_llm" not in ss:
        try:
            ss._llm = make_llm(provider, key, model, base_url)
            ss._llm_err = None
        except LLMError as e:
            ss._llm, ss._llm_err = None, str(e)
        ss._llm_sig = sig
    return ss._llm


def llm_error(e: Exception):
    if isinstance(e, LLMError):
        st.error(str(e))
    else:
        st.error("The agent didn't answer. Nothing was changed; try again.")


if "learner" not in ss:
    ss.learner = S.demo_learner()
    ss.setdefault("onboarding", True)  # first visit: choose areas, or explore the demo
    ss.ob_from = "first"
if signed_in() and store.enabled() and ss.get("_loaded_for") != account_id():
    ss._loaded_for = account_id()
    ss._saved_key = None
    ss._db_error = store.ping()
    if vault.enabled():
        try:
            token = store.load_key(account_id())
        except Exception:
            token = None
        if token:
            ss._saved_key = vault.open_(account_id(), token)
            if ss._saved_key is None:
                flash("Your saved API key couldn't be unlocked (the app's encryption secret may have changed). "
                      "Paste it again and save it.", "warn")
    try:
        saved = store.load(account_id())
    except Exception:
        saved = None
        flash("Couldn't reach the database to load your saved progress.", "warn")
    if saved:
        ss.learner = S.ensure_shape(saved)
        ss.learner["demo"] = False
        ss.onboarding = False
L = S.ensure_shape(ss.learner)
A = area_map(L)               # core areas plus the learner's own
CORE_SEL = core_of(L["selected"])
HAS_TYPE = len(CORE_SEL) >= MIN_CORE
ss.setdefault("timers", {})
if "_ob_key" in ss:  # a key entered during first-run setup and not saved to an account: this session only
    _rec = ss.pop("_ob_key")
    ss.api_key, ss.provider_choice = _rec["key"], _rec["provider"]
    if _rec.get("model"):
        ss.model_name, ss._model_for = _rec["model"], _rec["provider"]
llm = get_llm()
LIVE = llm is not None


# ------------------------------------------------------------------ building plans in the background

def build_key():
    """Jobs are kept per account, so a reload finds a running build again; guests get one per browser session."""
    return f"acct:{account_id()}" if signed_in() else ss.setdefault("_build_key", "sess:" + os.urandom(8).hex())


def start_build(areas, learner=None):
    learner = learner or L
    builder.start(build_key(), llm, learner, list(areas), {a: area_map(learner)[a]["agent"] for a in areas})


def plan_is_stale(a):
    """A plan made for an earlier day. Learners saved before plans were dated count as current."""
    return L.get("plan_day", {}).get(a, S.day(L)) < S.day(L)


# ------------------------------------------------------------------ sidebar

with st.sidebar:
    st.markdown("### ⬢ Polymath")
    st.caption("A multi-agent coach for growth across several areas.")
    appearance_toggle()

    if AUTH:
        st.markdown("**Account**")
        if signed_in():
            st.write(f"Signed in as {esc(auth.user()['name'] or account_id())}  \n{esc(account_id())}")
            if not store.enabled():
                st.caption("No database is set up, so progress isn't kept between visits. Download it below.")
            elif ss.get("_db_error"):
                st.warning("Can't reach the database, so progress isn't being saved right now.", icon="⚠️")
                st.caption(f"Reason: {ss._db_error}")
                if st.button("Try the database again", width="stretch"):
                    ss._loaded_for = None
                    st.rerun()
            elif L.get("demo"):
                st.caption("You're viewing the demo. Start a new learner to save your own progress to your account.")
            if st.button("Sign out", width="stretch"):
                st.logout()
            if store.enabled():
                with st.popover("Delete my data", width="stretch"):
                    st.write("Delete what Polymath keeps about you? This can't be undone.")
                    st.caption("**Progress** is your name, scores, lessons, answers, topics and the people you "
                               "researched. Your saved API key is stored separately, encrypted.")
                    keep_key = st.button("Delete my progress, keep my key", type="primary", key="del-progress",
                                         width="stretch", disabled=not ss.get("_saved_key"),
                                         help=None if ss.get("_saved_key") else "No key is saved to your account.")
                    wipe = st.button("Delete everything, key included", key="del-account", width="stretch")
                    if keep_key or wipe:
                        try:
                            (store.delete_progress if keep_key else store.delete_account)(account_id())
                            builder.forget(build_key())
                            if wipe:
                                ss._saved_key = None
                            ss.learner = S.demo_learner()
                            ss.onboarding, ss.ob_from = True, "first"
                            for k in ("ob", "open_step", "_review_result", "_reviewed_today"):
                                ss.pop(k, None)
                            flash("Your progress was deleted. Your saved key is still on your account." if keep_key
                                  else "Your progress and saved key were deleted.", "ok")
                        except Exception:
                            flash("Couldn't reach the database; nothing was deleted. Try again.", "warn")
                        st.rerun()
            st.caption("[Privacy](?page=privacy)")
        else:
            if st.button("Sign in with Google", type="primary", width="stretch"):
                if AUTH_PROVIDER:
                    st.login(AUTH_PROVIDER)
                else:
                    st.login()
            st.caption("Sign in to keep your progress across visits and devices. "
                       "Polymath only receives your name and email address.")
        st.divider()

    st.markdown("**Learner**")
    if ss.get("onboarding"):
        st.write("Setting up a new learner")
    else:
        st.write(f"{esc(L['name'])} · Day {S.day(L)}" + (" · demo" if L.get("demo") else ""))
    c1, c2 = st.columns(2)
    if c1.button("Demo learner", width="stretch", help="30 simulated days of example data"):
        ss.learner = S.demo_learner()
        ss.timers = {}
        ss.onboarding = False
        st.rerun()
    if c2.button("New learner", width="stretch", disabled=bool(ss.get("onboarding")),
                 help="Choose your areas, add your own and rate yourself"):
        ss.onboarding = True
        ss.ob_from = "button"
        ss.pop("ob", None)
        st.rerun()

    if store.enabled() and not store.is_shared() and not AUTH:
        saved_ids = store.ids()
        if saved_ids:
            pick = st.selectbox("Saved learners", saved_ids, index=None, placeholder="Open a saved learner")
            if pick and st.button("Open", width="stretch"):
                ss.learner = S.ensure_shape(store.load(pick))
                ss.onboarding = False
                st.rerun()

    st.divider()
    st.markdown("**AI provider and key**")
    saved = ss.get("_saved_key") if can_save_key() else None
    if saved:
        st.markdown(f"🔐 Saved to your account: **{PROVIDERS[saved['provider']]['label']}** · "
                    f"`{vault.hint(saved['key'])}`" + (f" · {esc(saved['model'])}" if saved.get("model") else ""))
        st.caption("Used whenever the key field below is empty. Paste another key to use that one instead.")
        if st.button("Delete saved key", width="stretch"):
            try:
                store.delete_key(account_id())
                ss._saved_key = None
                flash("Deleted the key saved to your account.", "ok")
            except Exception:
                flash("Couldn't reach the database; the key is still saved. Try again.", "warn")
            st.rerun()
    if ss.pop("_clear_key_field", False):
        ss.api_key = ""  # the saved copy is used from now on, so the key needn't sit in the page
    prov_opts = ["auto"] + list(PROVIDERS)
    st.selectbox("Provider", prov_opts, key="provider_choice", label_visibility="collapsed",
                 format_func=lambda p: "Detect from key" if p == "auto" else PROVIDERS[p]["label"])
    st.text_input("API key", type="password", key="api_key", label_visibility="collapsed",
                  placeholder="Paste a different key" if saved else "Paste an API key (Anthropic, OpenRouter, OpenAI…)",
                  help="Used for this browser session. It is saved only if you sign in and click "
                       "Save key to my account; it is never logged.")
    _key = (ss.get("api_key") or "").strip()
    _prov = (detect_provider(_key) if ss.get("provider_choice", "auto") == "auto" else ss.get("provider_choice")) if _key else None
    if _prov and _prov != "anthropic":
        if ss.get("_model_for") != _prov:  # prefill the default model when the provider changes
            ss.model_name = PROVIDERS[_prov]["model"]
            ss._model_for = _prov
        st.text_input("Model", key="model_name",
                      help="Any model your provider offers: on OpenRouter for example openrouter/auto, "
                           "openai/gpt-5.2 or an anthropic/… or google/… model; on OpenAI for example gpt-5.2.")
        if _prov == "compatible":
            st.text_input("Base URL", key="base_url", placeholder="https://api.groq.com/openai/v1",
                          help="The provider's OpenAI-compatible endpoint, usually ending in /v1.")
    if LIVE:
        st.success(f"Live agents on · {PROVIDERS[llm.provider]['label']}", icon="🟢")
        if not llm.can_search:
            st.caption("This provider has no web search here, so researched people are rated from the model's "
                       "own knowledge, without sources.")
        if st.button("Test key", width="stretch"):
            try:
                llm.check()
                st.toast("The key works.", icon="✅")
            except Exception as e:
                llm_error(e)
        if pasted_key() and can_save_key():
            if st.button("Save key to my account", width="stretch",
                         help="Encrypted before it is stored, and only ever used for your account."):
                try:
                    llm.check()  # don't save a key that doesn't work
                    rec = pasted_key()
                    store.save_key(account_id(), vault.seal(account_id(), rec))
                    ss._saved_key = rec
                    ss._clear_key_field = True
                    flash("Key saved to your account, encrypted. You won't need to paste it again.", "ok")
                    st.rerun()
                except LLMError as e:
                    st.error(f"Not saved: {e}")
                except Exception:
                    st.error("Not saved: couldn't reach the database. Try again.")
        elif pasted_key() and signed_in() and not can_save_key():
            st.caption("Saving keys to your account isn't set up on this app yet.")
    elif ss.get("_llm_err") and _key:
        st.error(ss._llm_err)
    else:
        st.info("Demo mode: sample tasks and offline estimates. Paste a key to run the agents live.", icon="⚪")
    if LIVE and llm.provider == "anthropic":
        st.caption(f"Models: {MODEL_MAIN} for grading, research and the council; {MODEL_FAST} for plans and chat.")
    st.caption("Calls are billed to the key's account. Prompts were tuned on Claude; weaker models may give "
               "answers the app can't read, and the app then falls back to sample content.")

    st.divider()
    st.markdown("**Save your progress**")
    st.download_button("Download progress (JSON)", data=json.dumps(L, indent=1),
                       file_name=f"polymath-{re.sub(r'[^a-z0-9]+', '-', L['name'].lower()).strip('-')}.json",
                       mime="application/json", width="stretch")
    up = st.file_uploader("Load a progress file", type=["json"], label_visibility="collapsed")
    if up is not None and ss.get("_last_upload") != up.file_id:
        ss._last_upload = up.file_id
        try:
            data = json.loads(up.getvalue())
            if not isinstance(data, dict) or "history" not in data or "selected" not in data:
                raise ValueError
            ss.learner = S.ensure_shape(data)
            ss.learner["demo"] = False
            ss.onboarding = False
            persist()
            st.rerun()
        except (ValueError, json.JSONDecodeError):
            st.error("That file isn't a Polymath progress file.")
    if signed_in() and store.enabled():
        st.caption("Your progress is saved to your account automatically.")
    elif store.enabled() and not store.is_shared():
        st.caption("Progress is saved to the local database automatically.")
    else:
        st.caption("Without sign-in, progress lives in this browser session only. Download it to keep it.")


# ------------------------------------------------------------------ first run: choose areas

def add_area_form(form_key, taken_extra=(), with_rating=False):
    """Name, goal and format for an area the learner adds. Returns the cleaned draft or None."""
    with st.form(form_key, clear_on_submit=True):
        c1, c2 = st.columns([1, 1.4])
        name = c1.text_input("Area name", max_chars=28, placeholder="e.g. Japanese, Guitar, Public speaking")
        focus = c2.text_input("What do you want to get better at? (optional)", max_chars=160,
                              placeholder="e.g. Japanese for business meetings")
        c3, c4 = st.columns([1, 1.4])
        kind = c3.selectbox("Exercise format", list(CUSTOM_KINDS), format_func=lambda k: CUSTOM_KINDS[k]["label"])
        rating = c4.slider("Where are you now?", 0, 100, 30, help="0 novice, 50 competent, 100 expert") if with_rating else None
        st.caption("\n".join(f"- **{v['label']}**: {v['desc']}" for v in CUSTOM_KINDS.values()))
        if not st.form_submit_button("Add area"):
            return None
    nm = clean_name(name)
    if not nm:
        st.warning("Give the area a name.")
        return None
    if name_taken(L if not ss.get("onboarding") else {"custom_areas": {}}, nm, taken_extra):
        st.warning(f"There's already an area called {nm}.")
        return None
    return {"name": nm, "focus": focus.strip(), "kind": kind, "rating": rating}


OWN_TOPIC_EXAMPLES = {"comm": "Japanese, Mandarin, podcasting", "soft": "Rust, iOS apps, Excel VBA",
                      "lead": "parenting, volunteering, mentoring",
                      "fin": "chess, real estate, accounting", "crea": "pottery, video editing, cooking"}
N_AREAS = len(AREAS)

def bubble_css(items):
    """items: [(widget key, colour, weight)]. A bubble grows with its weight; an unpicked one is small and faded."""
    rules = []
    for i, (k, color, w) in enumerate(items):
        size = 106 + 11 * w
        rules.append(f".st-key-{k} {{animation-delay: -{(i * 1.3) % 6:.1f}s;}}")
        rules.append(f".st-key-{k} button, .st-key-{k} button:hover, .st-key-{k} button:focus "
                     f"{{width:{size}px; height:{size}px; background:{color} !important; opacity:{1 if w else .45}; "
                     f"box-shadow:{'0 8px 22px rgba(23,28,38,.2)' if w else 'none'};}}")
    st.markdown("<style>" + "\n".join(rules) + "</style>", unsafe_allow_html=True)


def bubble_label(topic, w):
    return f"{topic} {'●' * w}" if w else topic


def mix_text(ws):
    """How today's tasks split across topics, e.g. 'Python 50% · SQL 25% · Data analysis 25%'."""
    total = sum(ws.values())
    return " · ".join(f"{t} {round(100 * w / total)}%" for t, w in sorted(ws.items(), key=lambda x: -x[1])) if total else ""


def topic_bubbles(a, names, weights, key_prefix, on_tap, add_key=None):
    """One area's topic bubbles. on_tap(topic, new_weight) is called when a bubble is tapped."""
    color = AREA[a]["color"]
    keys = [f"bub-{key_prefix}-{a}-{i}" for i in range(len(names))]
    bubble_css([(k, color, weights.get(t, 0)) for k, t in zip(keys, names)] + ([(add_key, color, 0)] if add_key else []))
    tapped = None
    with st.container(horizontal=True, horizontal_alignment="center", vertical_alignment="center", gap="small",
                      key=f"bubbles-{key_prefix}-{a}"):
        for k, t in zip(keys, names):
            w = weights.get(t, 0)
            if st.button(bubble_label(t, w), key=k):
                tapped = (t, next_weight(w))
        add = bool(add_key) and st.button("＋ Your own", key=add_key)
    if tapped:
        on_tap(*tapped)
    return add


def ob():
    return ss.setdefault("ob", {"step": "start", "ti": 0, "topics": {a: {} for a in AREAS},
                                "own": {a: [] for a in AREAS}, "intensity": None, "name": "",
                                "test": None, "qi": 0, "answers": {}, "start": {}})


def ob_go(step, **kw):
    o = ob()
    o.update(kw)
    o["step"] = step
    st.rerun()


def ob_header(back=None, progress=None):
    """Back link and progress bar at the top of each question screen."""
    c1, c2 = st.columns([1, 3], vertical_alignment="center")
    if back and c1.button("← Back", key="ob-back", type="tertiary"):
        back()
    if progress is not None:
        c2.markdown(f"<div class='pm-steps'><div style='width:{max(4, round(progress * 100))}%'></div></div>",
                    unsafe_allow_html=True)


def ob_question(q, sub=""):
    st.markdown(f"<div class='pm-q'>{esc(q)}</div>" + (f"<div class='pm-sub'>{esc(sub)}</div>" if sub else ""),
                unsafe_allow_html=True)


def ob_kicker(a, i):
    d = AREA[a]
    st.markdown(f"<div class='pm-agent' style='--c:{d['color']};margin-top:16px'>{i + 1} of {N_AREAS} · "
                f"{esc(d['name'])} · {esc(d['agent'])}</div>", unsafe_allow_html=True)


def ob_progress(step):
    o = ob()
    n, nq = N_AREAS, len(PLACEMENT)
    extra = nq + 1 if o.get("test") is not False else 0   # count the test until the learner skips it
    unit = {"topics": o["ti"], "own_topic": o["ti"], "placement": n, "test": n + 1 + o.get("qi", 0),
            "test_result": n + 1 + nq, "intensity": n + 1 + extra, "key": n + 2 + extra,
            "ready": n + 3 + extra}[step]
    return unit / (n + 4 + extra)


def ob_first_step():
    return "topics" if signed_in() else "name"


def start_demo():
    ss.learner = S.demo_learner()
    ss.timers = {}
    ss.onboarding = False
    ss.pop("ob", None)
    st.rerun()


def ob_start():
    st.markdown("<div class='pm-hero'><div class='pm-logo'>⬢</div><h1>Polymath</h1>"
                "<p>Grow in the skills that matter to you, with an AI coach for each one.</p></div>",
                unsafe_allow_html=True)
    if AUTH and not signed_in():
        if st.button("Continue with Google", key="ob-google", type="primary", width="stretch"):
            st.login(AUTH_PROVIDER) if AUTH_PROVIDER else st.login()
        st.caption("Sign in to keep your progress and your AI key on any device.")
        if st.button("Try the demo", key="ob-demo", width="stretch"):
            start_demo()
        if st.button("Continue without an account", key="ob-guest", type="tertiary", width="stretch"):
            ob_go("name")
        st.caption("Without an account, your progress stays in this tab until you close it.")
    else:
        if st.button("Get started", key="ob-begin", type="primary", width="stretch"):
            ob_go(ob_first_step())
        if st.button("Try the demo", key="ob-demo", width="stretch"):
            start_demo()
        st.caption("The demo is a learner with 30 days of example progress. No setup or key needed.")
    st.caption("[Privacy](?page=privacy)")
    with st.container(horizontal=True, horizontal_alignment="center"):
        appearance_toggle("welcome")
    if ss.get("ob_from") == "button" and not L.get("demo"):
        if st.button(f"Back to {L['name']}", key="ob-return", type="tertiary", width="stretch"):
            ss.onboarding = False
            ss.pop("ob", None)
            st.rerun()


def ob_name():
    ob_header(back=lambda: ob_go("start"))
    ob_question("What should we call you?")
    name = st.text_input("Your name", max_chars=40, key="ob-name", label_visibility="collapsed",
                         placeholder="Your first name", value=ob()["name"] or None)
    if st.button("Continue", key="ob-next", type="primary", width="stretch"):
        if not (name or "").strip():
            st.warning("Enter a name.")
        else:
            ob_go("topics", name=name.strip(), ti=0)


def ob_topics():
    o = ob()
    a = AREAS[o["ti"]]
    d = AREA[a]
    ws = o["topics"].setdefault(a, {})

    def back():
        if o["ti"] == 0:
            ob_go("start" if signed_in() else "name")
        o["ti"] -= 1
        st.rerun()

    def tap(topic, w):
        if w:
            ws[topic] = w
        else:
            ws.pop(topic, None)
        st.rerun()

    ob_header(back=back, progress=ob_progress("topics"))
    ob_kicker(a, o["ti"])
    who = (auth.user()["name"] if signed_in() else o["name"]).split()
    hello = f"Hi {who[0]}. Polymath trains five areas, one coach each. " if o["ti"] == 0 and who else ""
    ob_question(f"What do you want to work on in {d['name']}?",
                hello + "Tap a topic to add it. Tap again to make it come up more often, up to five dots; "
                "one more tap removes it.")
    names = TOPICS[a] + o["own"][a]
    add = topic_bubbles(a, names, ws, "ob", tap,
                        add_key=f"bub-ob-{a}-add" if len(o["own"][a]) < MAX_OWN_TOPICS else None)
    if add:
        ob_go("own_topic")
    st.caption(f"Your mix: {mix_text(ws)}" if ws else "Pick at least one topic.")
    last = o["ti"] == N_AREAS - 1
    if st.button("Continue", key="ob-next", type="primary", width="stretch", disabled=not ws):
        if last:
            ob_go("placement")
        o["ti"] += 1
        st.rerun()


def ob_own_topic():
    o = ob()
    a = AREAS[o["ti"]]
    d = AREA[a]
    ob_header(back=lambda: ob_go("topics"), progress=ob_progress("own_topic"))
    ob_kicker(a, o["ti"])
    ob_question(f"Add your own {d['name']} topic", f"For example: {OWN_TOPIC_EXAMPLES[a]}.")
    name = st.text_input("Topic", max_chars=28, key="ob-own-topic", label_visibility="collapsed",
                         placeholder="e.g. " + OWN_TOPIC_EXAMPLES[a].split(",")[0].strip().capitalize())
    if st.button("Add topic", key="ob-next", type="primary", width="stretch"):
        nm = clean_name(name or "")
        if not nm:
            st.warning("Give the topic a name.")
        elif nm.lower() in {t.lower() for t in TOPICS[a] + o["own"][a]}:
            st.warning(f"{nm} is already on the list.")
        else:
            o["own"][a].append(nm)
            o["topics"][a][nm] = DEFAULT_WEIGHT
            ob_go("topics")


def ob_placement():
    o = ob()
    ob_header(back=lambda: ob_go("topics", ti=N_AREAS - 1), progress=ob_progress("placement"))
    ob_question("Want a quick test to find your starting point?",
                f"Everyone starts at {S.START_SCORE} in every area. A short test, {len(PLACEMENT)} questions and "
                "about 3 minutes, can set a starting point for each area instead.")
    if st.button(f"**Take the quick test** · {len(PLACEMENT)} questions, about 3 minutes", key="opt-plc-yes",
                 width="stretch"):
        ob_go("test", test=True, qi=0, answers={}, start={})
    if st.button(f"**Skip** · start every area at {S.START_SCORE}", key="opt-plc-no", width="stretch"):
        ob_go("intensity", test=False, start={})
    st.caption("Either way, your scores move with every task you finish.")


def ob_test():
    o = ob()
    q = PLACEMENT[o["qi"]]
    d = AREA[q["area"]]

    def back():
        if o["qi"] == 0:
            ob_go("placement")
        o["qi"] -= 1
        st.rerun()

    ob_header(back=back, progress=ob_progress("test"))
    st.markdown(f"<div class='pm-agent' style='--c:{d['color']};margin-top:16px'>Question {o['qi'] + 1} of "
                f"{len(PLACEMENT)} · {esc(d['name'])}</div>", unsafe_allow_html=True)
    head, _, code = q["q"].partition("\n\n")
    ob_question(head)
    if code:
        st.code(code, language="python")

    def answer(i):
        o["answers"][o["qi"]] = i
        if o["qi"] + 1 < len(PLACEMENT):
            o["qi"] += 1
            st.rerun()
        ob_go("test_result", start=score_placement(o["answers"]))

    chosen = o["answers"].get(o["qi"], -1)
    for i, opt in enumerate(q["options"]):
        if st.button(("✓ " if chosen == i else "") + opt.replace("$", "\\$"), key=f"opt-q-{i}", width="stretch"):
            answer(i)
    if st.button("I don't know", key="ob-q-skip", type="tertiary"):
        answer(None)


def ob_test_result():
    o = ob()
    ob_header(back=lambda: ob_go("test", qi=len(PLACEMENT) - 1), progress=ob_progress("test_result"))
    right = sum(o["answers"].get(i) == q["answer"] for i, q in enumerate(PLACEMENT))
    ob_question("Here's where you start.", f"You got {right} of {len(PLACEMENT)} right. Harder questions count "
                                         "more. Your scores move with every task from here.")
    for a in AREAS:
        d, v = AREA[a], o["start"].get(a, S.START_SCORE)
        st.markdown(f"<div style='margin:10px 0 4px'><b>{esc(d['name'])}</b>"
                    f"<span style='float:right;font-variant-numeric:tabular-nums'>{v}</span></div>"
                    f"<div class='pm-steps'><div style='width:{v}%;background:{d['color']}'></div></div>",
                    unsafe_allow_html=True)
    st.write("")
    if st.button("Continue", key="ob-next", type="primary", width="stretch"):
        ob_go("intensity")


def ob_intensity():
    o = ob()
    ob_header(back=lambda: ob_go("test_result" if o.get("test") else "placement"), progress=ob_progress("intensity"))
    ob_question("How much time can you give each day?", "Change it any time in Setup.")
    for k, v in INTENSITY.items():
        mark = "✓ " if o["intensity"] == k else ""
        blurb = {"light": "easier tasks at a gentle pace", "standard": "tasks a little above your level",
                 "intense": "stretch tasks well above your level"}.get(k, v["desc"])
        if st.button(f"{mark}**{v['label']}** · about {v['minutes']} min a day — {blurb}", key=f"opt-int-{k}",
                     width="stretch"):
            o["intensity"] = k
            ob_go("ready" if LIVE else "key")


def ob_key():
    ob_header(back=lambda: ob_go("intensity"), progress=ob_progress("key"))
    ob_question("Connect your AI coach",
                "Your coaches use an AI model to write and grade your tasks. Paste an API key from Anthropic, "
                "OpenRouter or OpenAI; usage is billed to your own account.")
    key = st.text_input("API key", type="password", key="ob-key", label_visibility="collapsed",
                        placeholder="sk-ant-…, sk-or-… or sk-…")
    remember = st.checkbox("Remember it on my account, encrypted", value=True, key="ob-remember") if can_save_key() \
        else False
    if st.button("Connect", key="ob-next", type="primary", width="stretch"):
        key = (key or "").strip()
        if not key:
            st.warning("Paste a key, or skip for now.")
            return
        provider = detect_provider(key)
        rec = {"provider": provider, "key": key, "model": PROVIDERS[provider]["model"] if provider != "anthropic" else None,
               "base_url": None}
        try:
            with st.spinner("Checking the key…"):
                make_llm(provider, key, rec["model"], None).check()
        except LLMError as e:
            st.error(str(e))
            return
        except Exception:
            st.error("Couldn't reach the provider with that key. Check it and try again.")
            return
        if remember:
            try:
                store.save_key(account_id(), vault.seal(account_id(), rec))
                ss._saved_key = rec
            except Exception:
                st.warning("Couldn't save the key to your account; it will work for this visit.")
                ss._ob_key = rec
        else:
            ss._ob_key = rec
        ob_go("ready")
    if st.button("Skip for now", key="ob-skip", type="tertiary", width="stretch"):
        ob_go("ready")
    st.caption("Without a key you get sample tasks and offline estimates. You can add one any time in the sidebar. "
               "Other OpenAI-compatible providers can be set up there too.")


def ob_ready():
    o = ob()
    name = (auth.user()["name"] if signed_in() else o["name"]) or "there"
    ob_header(back=lambda: ob_go("key" if not LIVE else "intensity"), progress=ob_progress("ready"))
    ob_question(f"You're all set, {name.split()[0]}.", "Meet your coaches.")
    for a in AREAS:
        d = AREA[a]
        st.markdown(f"<div class='pm-head' style='--c:{d['color']};margin-bottom:10px'><div>"
                    f"<div class='pm-agent'>{esc(d['agent'])} · starts at {o['start'].get(a, S.START_SCORE)}</div>"
                    f"<div class='pm-area'>{esc(d['name'])}</div>"
                    f"<div style='color:{MUTED};font-size:14px'>{esc(mix_text(o['topics'][a]))}</div></div></div>",
                    unsafe_allow_html=True)
    inten = INTENSITY[o["intensity"] or "standard"]
    st.markdown(f"**{inten['label']}**, about {inten['minutes']} minutes a day · "
                + (f"AI: {PROVIDERS[llm.provider]['label']}" if LIVE else "Sample tasks until you add an AI key"))
    if ss.get("ob_from") == "button" and signed_in() and not L.get("demo"):
        st.caption("Starting again replaces the progress saved to your account.")
    if st.button("Start today's training", key="ob-next", type="primary", width="stretch"):
        learner = S.new_learner(name if name != "there" else "Learner", AREAS, o["intensity"] or "standard",
                                o.get("start") or {}, topics=o["topics"], own_topics=o["own"])
        if LIVE:
            learner["plan_day"] = {a: 0 for a in AREAS}    # starter tasks: the coaches replace them in the background
            start_build(list(AREAS), learner)
        ss.learner = learner
        ss.timers = {}
        ss.onboarding = False
        ss.pop("ob", None)
        persist()
        flash(f"Welcome, {name.split()[0]}. Here's today's training.", "ok")
        st.rerun()


OB_SCREENS = {"start": ob_start, "name": ob_name, "topics": ob_topics, "own_topic": ob_own_topic,
              "placement": ob_placement, "test": ob_test, "test_result": ob_test_result,
              "intensity": ob_intensity, "key": ob_key, "ready": ob_ready}


def onboarding():
    o = ob()
    if o["step"] == "start" and signed_in() and ss.get("ob_from") != "button":
        o["step"] = "topics"  # signed in with no saved progress: go straight to choosing topics
    if o["step"] not in OB_SCREENS:
        o["step"] = "start"
    with st.container(key="pm-onboarding"):   # the stylesheet hides the sidebar and narrows the page under this
        if signed_in() and ss.get("_db_error"):
            st.warning(f"Signed in, but the database can't be reached, so progress won't be saved yet. ({ss._db_error})",
                       icon="⚠️")
        OB_SCREENS[o["step"]]()


if ss.get("onboarding"):
    show_flash()
    onboarding()
    st.stop()


# ------------------------------------------------------------------ header

def today_actions(where):
    """Generate and close-day buttons. Drawn twice (top of the page on phones, Today tab on wider screens);
    CSS shows one copy depending on the width."""
    job = builder.get(build_key())
    busy = bool(job and not job.done)
    c1, c2 = st.columns([1.4, 1])
    if c1.button("Generate today's plan with agents", key=f"gen-{where}", type="primary",
                 disabled=not LIVE or busy, width="stretch",
                 help=("Building…" if busy else None) if LIVE else "Paste an API key in the sidebar to run the agents"):
        start_build(L["selected"])
        st.rerun()
    if c2.button(f"Close out Day {S.day(L)}", key=f"close-{where}", width="stretch", disabled=busy):
        did = S.close_day(L)
        ss.timers = {}
        ss.pop("open_step", None)
        if LIVE:
            start_build(L["selected"])          # tomorrow's coaches start at once, in the background
        else:
            for a in L["selected"]:              # no key: fresh copies of the starter tasks
                S.set_plan(L, a, copy.deepcopy(S.starter_plan(L, a)))
        persist()
        streak = f"{L['streak']} day{'s' if L['streak'] != 1 else ''}"
        flash(f"Day {S.day(L) - 1} closed. Streak: {streak}." if did
              else f"Day {S.day(L) - 1} closed with no activity, so the streak reset.", "ok" if did else "warn")
        st.rerun()


show_flash()
TI = describe(S.ratings(L), CORE_SEL, L["history"]) if HAS_TYPE else None
I = INTENSITY[L["intensity"]]

hn, hs = st.columns([1.25, 2], vertical_alignment="center")
with hn:
    st.markdown(f"## Hello, {esc(L['name'])}")
    if TI:
        fam_c = TI["family"]["color"]
        chip = (f"<span class='pm-chip' style='color:{fam_c};border-color:{fam_c}'>{esc(TI['type']['name'])} · "
                f"{esc(TI['full_code'])}</span>")
    else:
        chip = "<span class='pm-chip'>No type yet</span>"
    st.markdown(f"{chip} <span class='pm-chip'>{'Agents live' if LIVE else 'Demo mode'}</span>", unsafe_allow_html=True)
    with st.container(key="pm-act-mob"):
        today_actions("mob")
with hs:
    with st.container(horizontal=True, key="pm-stats"):
        st.metric("Day", S.day(L))
        st.metric("Day streak", L["streak"])
        st.metric("Total XP", f"{L['xp']:,}")
        with st.container(key="pm-xp"):
            st.metric("XP today", f"{L['xp_today']:,}")
            st.progress(min(1.0, L["xp_today"] / I["goal"]), text=f"Goal {I['goal']}")   # the bar stops at the goal

tab_today, tab_compare, tab_progress, tab_type, tab_council, tab_setup = st.tabs(
    [":material/today: Today", ":material/compare_arrows: Compare", ":material/insights: Progress",
     ":material/category: Your type", ":material/groups: Council", ":material/settings: Setup"])


# ------------------------------------------------------------------ Today

def card_header(a):
    d = A[a]
    d7 = round1(S.score(L, a) - S.days_ago(L, a, 7))
    cls = "pm-up" if d7 > 0 else "pm-down" if d7 < 0 else ""
    lvl = S.level(L, a)
    lvl_chip = f" <span class='pm-chip' style='color:{d['color']};border-color:{d['color']}'>Level {lvl}</span>" if lvl > 1 else ""
    st.markdown(
        f"<div class='pm-head' style='--c:{d['color']}'><div><div class='pm-agent'>{esc(d['agent'])}</div>"
        f"<div class='pm-area'>{esc(d['name'])}{lvl_chip}</div></div><div class='pm-score'>{S.score(L, a):.1f}<br>"
        f"<span class='pm-chip {cls}'>{sign(d7)} in 7 days</span></div></div>", unsafe_allow_html=True)


def finish(a, delta, result):
    ev = L.get("last_event") or {}
    if ev.get("weight", 1) < 1:
        result = {**result, "detail": result.get("detail", "") + f" · extra practice ×{ev['weight']:g}"}
    result["delta"] = delta
    S.done(L, a)["ex"] = result
    persist()
    score_pop(a)
    st.rerun()


def exercise(a, plan, dn, fkey):
    d = A[a]
    res = dn.get("ex")
    kind = plan.get("kind") or d["kind"]  # a topic can switch the format, e.g. Running uses a practice log

    if plan.get("pending"):
        what = "quiz" if kind == "quiz" else "scenario"
        st.markdown(f"<div class='pm-label'>{CUSTOM_KINDS[kind]['label']}</div>", unsafe_allow_html=True)
        st.info(f"Click **New tasks from agent** below and the {d['agent']} will write today's {what} on {d['name']}."
                if LIVE else f"The {d['agent']} needs an API key to write a {what} on {d['name']}. Paste one in the "
                "sidebar; until then, the reading above still counts.", icon="✍️")
        return

    if kind == "quiz":
        st.markdown("<div class='pm-label'>Quiz · 3 questions</div>", unsafe_allow_html=True)
        if res:
            for qi, q in enumerate(plan["quiz"]):
                ok = res["picks"][qi] == q["answer"]
                st.markdown(f"{'✅' if ok else '❌'} **{qi + 1}. {esc(q['q'])}**  \nAnswer: {esc(q['options'][q['answer']])}")
                if q.get("why"):
                    st.caption(q["why"])
            return
        with st.form(f"quiz-{fkey}"):
            picks = [st.radio(f"{qi + 1}. {q['q']}", range(4), index=None, format_func=lambda i, q=q: q["options"][i],
                              key=f"q-{fkey}-{qi}") for qi, q in enumerate(plan["quiz"])]
            if st.form_submit_button("Check answers", type="primary"):
                if None in picks:
                    st.warning("Answer all three questions first.")
                else:
                    correct = sum(p == q["answer"] for p, q in zip(picks, plan["quiz"]))
                    for p_, q in zip(picks, plan["quiz"]):
                        if p_ != q["answer"]:
                            S.add_mistake(L, a, q, plan["reading"]["title"])
                    delta = S.apply_activity(L, a, correct / 3 * 100, f"Quiz on {plan['reading']['title']}: {correct}/3",
                                             15 + 5 * correct)
                    finish(a, delta, {"picks": picks, "detail": f"{correct}/3 correct · {sign(delta)}"})

    elif kind == "comm":
        p = plan["prompt"]
        st.markdown("<div class='pm-label'>Writing task</div>", unsafe_allow_html=True)
        st.markdown(f"**Explain {esc(p['task'])}** to {esc(p['audience'])} in {p['limit']} words or fewer.")
        if res:
            st.markdown(f"> {esc(res['text'])}")
            crit = [k for k in agents.WRITING_CRITERIA if k in res]
            rub = pd.DataFrame({"Criterion": [k.capitalize() for k in crit], "Score": [res[k] for k in crit]})
            st.dataframe(rub, hide_index=True, width="stretch",
                         column_config={"Score": st.column_config.ProgressColumn(min_value=0, max_value=5, format="%d / 5")})
            if res.get("feedback"):
                st.write(res["feedback"])
            if res.get("better_opening"):
                st.markdown(f"**Stronger opening:** {esc(res['better_opening'])}")
            st.caption((f"Graded by the {d['agent']} against a fixed rubric." if res["mode"] == "live"
                        else "Offline estimate; live agents grade against the rubric.") + f" {res['wc']} words.")
            return
        with st.form(f"comm-{fkey}"):
            hint = p.get("hint") or f"Write for {p['audience']}, in {p['limit']} words or fewer."
            text = st.text_area("Your explanation", placeholder=hint, height=140, key=f"t-{fkey}")
            if st.form_submit_button(f"Grade with {d['agent']}" if LIVE else "Grade (offline estimate)", type="primary"):
                wc = agents.word_count(text)
                if wc < 10:
                    st.warning("Write at least a couple of sentences first.")
                else:
                    with st.spinner(f"The {d['agent']} is grading…"):
                        try:
                            r, mode = agents.grade_writing(llm, p, text, d["agent"])
                        except Exception as e:
                            llm_error(e)
                            r, mode = agents.offline_comm(p, text, wc), "offline"
                    total = sum(r[k] for k in agents.WRITING_CRITERIA if k in r)
                    out_of = 5 * len([k for k in agents.WRITING_CRITERIA if k in r])
                    delta = S.apply_activity(L, a, agents.comm_performance(r),
                                             f"Explanation of {p['task']}: {wc} words against a {p['limit']}-word limit; rubric {total}/{out_of}", 25)
                    finish(a, delta, {**r, "text": text.strip(), "wc": wc, "mode": mode, "detail": f"{total}/{out_of} · {sign(delta)}"})

    elif kind == "crea":
        p = plan["prompt"]
        st.markdown("<div class='pm-label'>Mini game · Idea round · 2 min</div>", unsafe_allow_html=True)
        st.markdown(f"**{esc(p['task'])}** {'Topic' if d.get('custom') or plan.get('topic') else 'Object'}: {esc(p['object'])}.")
        if res:
            parts, reasons = agents.aut_parts(res), agents.aut_reasons(res)
            st.dataframe(pd.DataFrame([{"Part": name, "Score": round(parts[k] * w, 1), "Out of": w, "Why": reasons[k]}
                                       for k, name, _, w in agents.AUT_RUBRIC]),
                         hide_index=True, width="stretch",
                         column_config={"Score": st.column_config.ProgressColumn(min_value=0, max_value=30, format="%.1f"),
                                        "Why": st.column_config.TextColumn(width="large")})
            if res.get("feedback"):
                st.write(res["feedback"])
            if res.get("most_original"):
                st.markdown(f"**Most original:** {esc(res['most_original'])}")
            st.caption((f"Scored by the {d['agent']}." if res["mode"] == "live" else "Offline estimate.")
                       + f" Total {sum(parts[k] * w for k, _, _, w in agents.AUT_RUBRIC):.0f}/100." +
                       (f" Submitted after {res['secs']} s." if res.get("secs") else ""))
            return
        st.markdown("**How it's scored**  \n" + "  \n".join(f"· **{name}** ({w}%): {desc}"
                                                             for _, name, desc, w in agents.AUT_RUBRIC))
        start = ss.timers.get(fkey)
        if start is None:
            if st.button("Start the 2-minute timer", key=f"timer-{fkey}"):
                ss.timers[fkey] = time.time()
                st.rerun()
        else:
            countdown(fkey)
        with st.form(f"crea-{fkey}"):
            text = st.text_area("Your ideas, one per line", height=150, key=f"i-{fkey}")
            if st.form_submit_button(f"Score with {d['agent']}" if LIVE else "Score (offline estimate)", type="primary"):
                ideas = [x.strip() for x in text.splitlines() if x.strip()][:40]
                if len(ideas) < 2:
                    st.warning("List at least two ideas, one per line.")
                else:
                    with st.spinner(f"The {d['agent']} is scoring…"):
                        try:
                            r, mode = agents.score_ideas(llm, p, ideas, d["agent"])
                        except Exception as e:
                            llm_error(e)
                            r, mode = agents.offline_aut(p, ideas), "offline"
                    perf, orig = agents.aut_performance(r)
                    secs = int(time.time() - start) if start else None
                    delta = S.apply_activity(L, a, perf, f"Idea round ({p['object']}): {r['valid']} ideas, "
                                             f"{r['categories']} categories, originality {orig:.2f}", 25)
                    ss.timers.pop(fkey, None)
                    finish(a, delta, {**r, "ideas": ideas, "orig": orig, "mode": mode, "secs": secs,
                                      "detail": f"{round(perf)}/100 · {sign(delta)}"})

    elif kind == "lead":
        sc = plan["scenario"]
        st.markdown("<div class='pm-label'>Scenario</div>", unsafe_allow_html=True)
        st.write(sc["situation"])
        if res:
            best = max(o["score"] for o in sc["options"])
            for i, o in enumerate(sc["options"]):
                mark = "👉 " if i == res["pick"] else ""
                st.markdown(f"{mark}{esc(o['text'])} — rated **{o['score']}**" + (" (best)" if o["score"] == best else ""))
            st.caption(sc.get("debrief", ""))
            return
        with st.form(f"lead-{fkey}"):
            pick = st.radio("What do you do?", range(4), index=None, format_func=lambda i: sc["options"][i]["text"],
                            key=f"l-{fkey}")
            if st.form_submit_button("Submit decision", type="primary"):
                if pick is None:
                    st.warning("Choose an option first.")
                else:
                    perf = sc["options"][pick]["score"]
                    best = max(o["score"] for o in sc["options"])
                    if perf < best:
                        S.add_mistake(L, a, {"q": sc["situation"] + " What's the best response?",
                                             "options": [o["text"] for o in sc["options"]],
                                             "answer": [o["score"] for o in sc["options"]].index(best),
                                             "why": sc.get("debrief", "")}, plan["reading"]["title"])
                    delta = S.apply_activity(L, a, perf, f"Scenario: chose an option rated {perf} (best {best})", 25)
                    finish(a, delta, {"pick": pick, "detail": f"Rated {perf}/100 · {sign(delta)}"})

    elif kind == "practice":
        dr = plan["drill"]
        st.markdown("<div class='pm-label'>Practice · self-logged</div>", unsafe_allow_html=True)
        st.markdown(f"**{esc(dr['task'])}**  \nTarget: {dr['minutes']} minutes."
                    + (f" It went well if: {esc(dr['check'])}" if dr.get("check") else ""))
        if res:
            st.write(f"Logged {res['minutes']} of {dr['minutes']} minutes, rated {res['quality']}/5."
                     + (f" Note: {res['note']}" if res.get("note") else ""))
            return
        with st.form(f"prac-{fkey}"):
            c = st.columns(2)
            mins = c[0].number_input("Minutes practised", 0, 300, 0, key=f"pm-{fkey}")
            q = c[1].select_slider("How did it go?", options=[1, 2, 3, 4, 5], value=3, key=f"pq-{fkey}",
                                   format_func=lambda v: {1: "1 · struggled", 3: "3 · okay", 5: "5 · nailed it"}.get(v, str(v)))
            note = st.text_input("Note (optional)", max_chars=200, placeholder="What felt hard?", key=f"pn-{fkey}")
            st.caption("Self-reported. Half the result is reaching the target time, half is your own rating.")
            if st.form_submit_button("Log practice", type="primary"):
                if mins == 0:
                    st.warning("Enter the minutes you practised.")
                else:
                    perf = agents.practice_performance(mins, dr["minutes"], q)
                    delta = S.apply_activity(L, a, perf, f"Practice: {mins} of {dr['minutes']} min, rated {q}/5"
                                             + (f"; {note.strip()}" if note.strip() else ""), 25)
                    finish(a, delta, {"minutes": mins, "quality": q, "note": note.strip(),
                                      "detail": f"{round(perf)}/100 · {sign(delta)}"})


@st.fragment(run_every=1)
def countdown(fkey):
    start = ss.timers.get(fkey)
    if start is None:
        return
    left = max(0, 120 - int(time.time() - start))
    if left:
        st.markdown(f"⏱️ **{left // 60}:{left % 60:02d}** left — keep writing, judge later.")
    else:
        st.markdown("⏱️ **Time is up.** Score your ideas when you're ready.")


def coach_chat(a, fkey):
    msgs = L["chats"].get(a, [])
    with st.expander(f"Ask your {A[a]['agent']}", expanded=bool(msgs)):
        for m in msgs:
            with st.chat_message("user" if m["role"] == "learner" else "assistant"):
                st.write(m["text"])
        if not LIVE:
            st.caption("Paste an API key to talk with the coach.")
            return
        with st.form(f"chat-{fkey}", clear_on_submit=True):
            q = st.text_input("Question", placeholder="Why was my opening weak?", label_visibility="collapsed")
            if st.form_submit_button("Ask") and q.strip():
                with st.spinner("Thinking…"):
                    try:
                        reply = agents.coach_reply(llm, L, a, q.strip())
                    except Exception as e:
                        llm_error(e)
                        return
                L["chats"].setdefault(a, []).extend([{"role": "learner", "text": q.strip()}, {"role": "coach", "text": reply}])
                persist()
                st.rerun()


def reading_block(a, plan, dn, fkey):
    """The note, a longer explanation, the takeaway and links to read further, folded behind one line."""
    d, r = A[a], plan["reading"]
    mins = 3 if r.get("body") else 1
    with st.expander(f"Read · {mins} min · {r['title']}" + (" · ✓ read" if dn["read"] else ""), expanded=False):
        paras = "".join(f"<p style='margin:10px 0 0'>{rich(p_)}</p>"
                        for p_ in re.split(r"\n\s*\n", r.get("body", "")) if p_.strip())
        st.markdown(f"<b>{esc(r['title'])}</b><br>{rich(r['summary'])}{paras}"
                    f"<div class='pm-take' style='--c:{d['color']}'>{rich(r['takeaway'])}</div>", unsafe_allow_html=True)
        links = r.get("links") or []
        items = ""
        for x in links:
            meta = " · ".join(filter(None, [x["source"], (x.get("level") or "").capitalize(),
                                            f"~{x['minutes']} min" if x.get("minutes") else ""]))
            items += (f"<li style='margin-bottom:6px'><a href='{esc(x['url'])}' target='_blank' rel='noopener'>"
                      f"{esc(x['title'])}</a> <span style='color:{MUTED}'>· {esc(meta)}</span>"
                      + (f"<br><span style='color:{MUTED};font-size:0.9em'>{esc(x['why'])}</span>" if x.get("why") else "")
                      + "</li>")
        if not links:
            items = (f"<li><a href='{esc(agents.search_link(r['title'], plan.get('topic')))}' target='_blank' "
                     f"rel='noopener'>Search the web for “{esc(r['title'])}”</a></li>")
        label = (f"Picked for you · {agents.level_for(S.score(L, a))} level" if r.get("searched") else "Read further")
        st.markdown(f"<div class='pm-label' style='margin-top:12px'>{label}</div>"
                    f"<ul style='margin:4px 0 0;padding-left:18px'>{items}</ul>", unsafe_allow_html=True)
        if LIVE and getattr(llm, "can_search", False) and not r.get("searched"):
            if st.button("Find articles for my level", key=f"articles-{fkey}", icon=":material/travel_explore:",
                         type="tertiary", help="The agent searches the web and picks articles that fit your level and "
                                               "intensity. New plans do this automatically. Billed to your key."):
                with st.spinner(f"The {d['agent']} is searching and reading articles…"):
                    try:
                        found = agents.find_articles(llm, L, a)
                    except Exception as e:
                        llm_error(e)
                        return
                if found:
                    r["links"] = found
                    r["searched"] = True
                persist()
                flash(f"The {d['agent']} picked {len(found)} articles for you." if found
                      else "The search didn't find articles that could be opened. Try again later.",
                      "ok" if found else "info")
                st.rerun()
        if not dn["read"] and st.button("Mark as read · +10 XP", key=f"read-{fkey}"):
            dn["read"] = True
            S.add_xp(L, 10)
            L["log"].append({"day": S.day(L), "domain": a, "text": f"Read: {r['title']}"})
            persist()
            st.rerun()


def area_card(a):
    d = A[a]
    plan = L["plans"][a]
    dn = S.done(L, a)
    fkey = f"{a}-{S.day(L)}-{len(L['plan_history'].get(a, []))}"
    with st.container(border=True):
        card_header(a)
        chips = []
        if plan.get("topic"):
            chips.append(f"Topic · {esc(plan['topic'])}")
        if plan.get("review"):
            chips.append("Review" + (f" · {esc(plan['review_of'])}" if plan.get("review_of") else ""))
        elif plan.get("skill"):
            chips.append(f"Skill · {esc(plan['skill'])}" + (f" · {plan['skill_pos']}" if plan.get("skill_pos") else ""))
        if chips:
            st.markdown(" ".join(f"<span class='pm-chip' style='color:{d['color']};border-color:{d['color']}'>{c}</span>"
                                 for c in chips), unsafe_allow_html=True)
            if plan.get("review"):
                st.caption("A deliberate review: the idea comes back with a harder exercise that applies it.")
        elif S.topic_weights(L, a) and a in AREA:
            st.caption(f"Your topics: {esc(mix_text(S.topic_weights(L, a)))}. "
                       + ("New tasks from the agent follow this mix." if LIVE else "Add an AI key for tasks on these topics."))
        if plan.get("applied_adjustment"):
            st.info(f"**Council adjustment applied:** {plan['applied_adjustment']}", icon="🔁")
        adj = L["adjustments"].get(a)
        if adj and not adj.get("applied") and adj.setdefault("seen_day", S.day(L)) == S.day(L):
            # shown on the day it is first seen, not every day until the next plan
            st.caption(f"🔁 The council asked for a change on Day {adj['day']}: “{adj['text']}”. "
                       "It applies to this agent's next plan.")
        if plan.get("starter") and not plan.get("pending"):
            st.caption(f"Starter tasks. {'Click New tasks from agent for' if LIVE else 'Paste an API key for'} "
                       f"tasks written for {d['name']}" + (f": {d['focus']}." if d.get("focus") else "."))
        reading_block(a, plan, dn, fkey)
        if not dn.get("ex") and not S.counts_today(L, a):
            st.caption(f"Extra practice: {d['name']}'s score already moved today, so this task counts at "
                       f"{S.task_weight(L, a):g}× weight.")
        exercise(a, plan, dn, fkey)
        if dn.get("ex"):
            coach_chat(a, fkey)
        c1, c2 = st.columns([1, 1])
        c1.caption(d["method"])
        if c2.button("New tasks from agent", key=f"regen-{fkey}", disabled=not LIVE, width="stretch",
                     help=None if LIVE else "Paste an API key to run the agents"):
            with st.spinner(f"{d['agent']} is planning…"):
                try:
                    new = agents.generate_plan(llm, L, a)
                except Exception as e:
                    llm_error(e)
                    new = None
            if new:
                S.set_plan(L, a, new)
                persist()
                flash(f"{d['agent']} set new tasks.", "ok")
                st.rerun()
            else:
                st.warning("The agent's plan couldn't be read. Today's tasks are unchanged.")


def current_game():
    """Today's game, built once the day's readings are in. Rebuilt on a new day."""
    g = L.get("game")
    if g and g.get("day") == S.day(L):
        return g
    if any(plan_is_stale(a) for a in L["selected"]):
        return None                       # wait for today's readings
    g = games.build(L, S.day(L))
    L["game"] = g
    return g


def game_done():
    return bool((current_game() or {}).get("result"))


def game_subtitle():
    g = current_game()
    if not g:
        return "built from today's readings once they're ready"
    if g.get("result"):
        r = g["result"]
        return f"done · {r['right']}/{r['total']} · {A[g['area']]['name']} {sign(r['delta'])}"
    return games.LABELS[g["type"]]


def sortables_style():
    p = PALETTE
    return (f".sortable-component {{border: none; background: transparent; padding: 0; margin: 0;}}"
            f".sortable-container {{background: {p['soft']}; border: 1px dashed {p['line']}; border-radius: 10px; "
            f"min-height: 54px; margin: 4px 0; counter-reset: item;}}"
            f".sortable-container-header {{color: {p['muted']}; font-size: 12px; font-weight: 600; "
            f"letter-spacing: .04em; text-transform: uppercase; padding: 6px 10px 0;}}"
            f".sortable-container-body {{padding: 4px 6px 8px; flex-wrap: wrap;}}"
            f".sortable-item, .sortable-item:hover {{background: {p['card']}; color: {p['text']}; "
            f"border: 1px solid {p['line']}; border-radius: 8px; font-size: 14px; line-height: 1.35; height: auto; "
            f"white-space: normal; padding: 8px 10px; margin: 3px; cursor: grab;}}")


def pattern_fig(pattern):
    fig = go.Figure()
    colors = [ACCENT, "#B8382E"]
    for i, (name, ys) in enumerate(games.pattern_series(pattern)):
        fig.add_trace(go.Scatter(y=ys, mode="lines", line=dict(color=colors[i % 2], width=3), hoverinfo="skip"))
    fig.update_layout(height=120, margin=dict(l=4, r=4, t=4, b=4), showlegend=False,
                      xaxis=dict(visible=False), yaxis=dict(visible=False),
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor=PALETTE["soft"])
    return fig


def label_diagram(n):
    boxes = " -> ".join(f'"{i}"' for i in range(1, n + 1))
    nodes = "".join(f'"{i}" [label="{i}"];' for i in range(1, n + 1))
    return (f'digraph {{ rankdir=LR; bgcolor="transparent"; node [shape=box style="rounded,filled" width=0.9 '
            f'height=0.6 fontname=Helvetica fontsize=18 color="{PALETTE["line"]}" fillcolor="{PALETTE["card"]}" '
            f'fontcolor="{TEXT}"]; edge [color="{PALETTE["dash"]}"]; {nodes} {boxes}; }}')


def grade_game(g, answer):
    r = games.score(g, answer)
    a = g["area"]
    delta = S.apply_activity(L, a, r["performance"], f"Daily game ({games.LABELS[g['type']]}): {r['right']}/{r['total']}",
                             games.xp_for(r["performance"]), daily_slot=False)
    g["result"] = {**r, "delta": delta, "xp": games.xp_for(r["performance"])}
    persist()
    score_pop(a)
    st.rerun()


def game_section():
    g = current_game()
    if not g:
        st.info("The game is built from today's readings, so it appears once the coaches finish building the day.",
                icon="🧩")
        return
    a = g["area"]
    d = A[a]
    with st.container(border=True, key="pm-game"):
        st.markdown(f"<div class='pm-head' style='--c:{d['color']}'><div><div class='pm-agent'>Daily game · "
                    f"{esc(games.LABELS[g['type']])}</div><div class='pm-area'>{esc(g['title'])}</div></div></div>",
                    unsafe_allow_html=True)
        res = g.get("result")
        st.caption(f"Earns up to {games.MAX_XP} XP and moves {d['name']}'s score. It counts in full even if "
                   f"{d['name']}'s task for today is done.")
        if res:
            st.markdown(f"**{res['right']} of {res['total']} right** · +{res['xp']} XP · {d['name']} "
                        f"{delta_html(res['delta'])}", unsafe_allow_html=True)
            for m in res["marks"]:
                st.markdown(f"{'✅' if m['ok'] else '❌'} {esc(m['text'])}"
                            + ("" if m["ok"] else f" <span style='color:{MUTED}'>→ {esc(m['answer'])}</span>"),
                            unsafe_allow_html=True)
            if g["type"] == "chart":
                st.caption(g["statement"])
            return
        st.write(g["prompt"])
        key = f"game-{S.day(L)}-{g['type']}"
        if g["type"] == "sort":
            boxes = [{"header": "Takeaways", "items": [x["text"] for x in g["tiles"]]}] + \
                    [{"header": name, "items": []} for name in g["groups"]]
            got = streamlit_sortables.sort_items(boxes, multi_containers=True, direction="vertical",
                                                 custom_style=sortables_style(), key=key) or boxes
            placed = {b["header"]: b["items"] for b in got[1:]}
            left = len(got[0]["items"])
            if st.button("Check", key=f"{key}-check", type="primary", disabled=left > 0,
                         help="Place every takeaway first" if left else None):
                grade_game(g, placed)
            if left:
                st.caption(f"{left} left to place.")
        elif g["type"] == "order":
            got = streamlit_sortables.sort_items(g["shuffled"], direction="vertical", custom_style=sortables_style(),
                                                 key=key) or g["shuffled"]
            st.caption("Top is first.")
            if st.button("Check", key=f"{key}-check", type="primary"):
                grade_game(g, got)
        elif g["type"] == "label":
            st.graphviz_chart(label_diagram(len(g["steps"])), width="stretch")
            boxes = [{"header": "Labels", "items": g["tiles"]}] + \
                    [{"header": f"Box {i}", "items": []} for i in range(1, len(g["steps"]) + 1)]
            got = streamlit_sortables.sort_items(boxes, multi_containers=True, direction="vertical",
                                                 custom_style=sortables_style(), key=key) or boxes
            placed = {b["header"].split()[-1]: b["items"] for b in got[1:]}
            left = len(got[0]["items"])
            if st.button("Check", key=f"{key}-check", type="primary", disabled=left > 0,
                         help="Place every label first" if left else None):
                grade_game(g, placed)
        else:
            st.markdown(f"> {esc(g['statement'])}")
            cols = st.columns(2)
            for i, pat in enumerate(g["options"]):
                with cols[i % 2]:
                    st.plotly_chart(pattern_fig(pat), width="stretch", config={"displayModeBar": False,
                                                                               "staticPlot": True},
                                    key=f"{key}-fig-{i}")
                    if st.button(f"This one: {chr(65 + i)}", key=f"{key}-pick-{i}", width="stretch"):
                        grade_game(g, pat)


BUILD_WORDS = {"waiting": "waiting to start", "planning": "writing today's tasks", "articles": "picking articles",
               "ready": "ready", "failed": "couldn't build today's tasks"}
STEP_ICON = {"done": "✓", "open": "●", "todo": "○", "busy": "◌", "failed": "!"}


@st.fragment(run_every=1.5)
def build_watch():
    """Live status while the coaches build the day. A finished plan triggers a full rerun so its card appears."""
    job = builder.get(build_key())
    if not job:
        return
    if job.pending_merge() or (job.done and ss.get("_build_done_seen") != job.started):
        if job.done:
            ss["_build_done_seen"] = job.started
        st.rerun(scope="app")
    ready = sum(v in ("ready", "failed") for v in job.status.values())
    with st.container(border=True, key="pm-building"):
        st.markdown(f"**Building Day {job.day}** · {ready} of {len(job.areas)} coaches ready")
        st.progress(ready / max(1, len(job.areas)))
        icons = {"waiting": "○", "planning": "✎", "articles": "🔎", "ready": "✓", "failed": "!"}
        st.markdown("  \n".join(f"{icons[v]} {esc(job.names.get(a, a))}: {BUILD_WORDS[v]}"
                                 for a, v in job.status.items()))


def step_list():
    steps = [{"key": a, "title": A[a]["name"], "agent": A[a]["agent"]} for a in L["selected"]]
    if S.due_mistakes(L) or ss.get("_reviewed_today") == S.day(L):
        steps.append({"key": "review", "title": "Review", "agent": "Questions you missed"})
    return steps + [{"key": "game", "title": "Daily game", "agent": "Mini game"}]


def step_state(k, job):
    if k == "game":
        return "done" if game_done() else "todo"
    if k == "review":
        return "todo" if S.due_mistakes(L) else "done"
    if plan_is_stale(k):
        return "failed" if (job and job.status.get(k) == "failed") or not LIVE else "busy"
    return "done" if S.done(L, k).get("ex") else "todo"


def step_sub(step, state, job):
    k = step["key"]
    if state == "busy":
        return f"{step['agent']} is {BUILD_WORDS[job.status.get(k, 'waiting') if job else 'waiting']}…"
    if state == "failed":
        return f"{step['agent']} {BUILD_WORDS['failed']}"
    if k == "game":
        return game_subtitle()
    if k == "review":
        n = len(S.due_mistakes(L))
        return f"{n} question{'s' if n != 1 else ''} you missed on earlier days" if n else "done for today"
    res = S.done(L, k).get("ex")
    if res:
        return "done · " + res.get("detail", "")
    return f"{step['agent']} · {L['plans'][k]['reading']['title']}"


def review_section():
    items = S.due_mistakes(L)
    with st.container(border=True, key="pm-review"):
        st.markdown("<div class='pm-head' style='--c:var(--pm-accent)'><div><div class='pm-agent'>Review</div>"
                    "<div class='pm-area'>Questions you missed</div></div></div>", unsafe_allow_html=True)
        if not items:
            done_ = ss.get("_review_result") or []
            for r_ in done_:
                st.markdown(f"{'✅' if r_['ok'] else '❌'} **{esc(r_['q'])}**  \nAnswer: {esc(r_['answer'])}"
                            + ("" if r_["ok"] else "  \nIt comes back tomorrow."))
                if r_.get("why"):
                    st.caption(r_["why"])
            if not done_:
                st.success("Nothing left to review today.", icon="✅")
            return
        st.caption("Each question comes back 1, 3 and 7 days after you missed it. A right answer moves it on; a wrong "
                   "one starts it again tomorrow. Reviews count as extra practice for their area.")
        with st.form(f"review-{S.day(L)}"):
            picks = [st.radio(f"{A[m['area']]['name']} · {m['q']}", range(len(m["options"])), index=None,
                              format_func=lambda i, m=m: m["options"][i], key=f"rv-{m['id']}") for m in items]
            if st.form_submit_button("Check answers", type="primary"):
                if None in picks:
                    st.warning("Answer every question first.")
                    return
                by_area, shown = {}, []
                for m, p_ in zip(items, picks):
                    ok = p_ == m["answer"]
                    shown.append({"q": m["q"], "ok": ok, "answer": m["options"][m["answer"]], "why": m.get("why", "")})
                    S.review_answer(L, m, ok)
                    by_area.setdefault(m["area"], []).append(ok)
                for a, oks in by_area.items():
                    S.apply_activity(L, a, 100 * sum(oks) / len(oks), f"Review: {sum(oks)}/{len(oks)} right",
                                     5 * sum(oks) + 5)
                ss["_reviewed_today"] = S.day(L)
                ss["_review_result"] = shown
                persist()
                score_pop(list(by_area)[-1])
                st.rerun()


def toggle_step(k):
    ss.open_step = "__none__" if ss.get("open_step") == k else k


def retry_area(k, job):
    st.error((job.errors.get(k) if job else None) or "Today's tasks for this area aren't ready.", icon="⚠️")
    if LIVE and st.button("Try again", key=f"retry-{k}", type="primary"):
        with st.spinner(f"{A[k]['agent']} is planning…"):
            try:
                new = agents.generate_plan(llm, L, k)
            except Exception as e:
                llm_error(e)
                new = None
        if new:
            S.set_plan(L, k, new)
            persist()
            st.rerun()
        st.warning("The agent's plan couldn't be read. Try again in a moment.")


with tab_today:
    job = builder.get(build_key())
    if job and job.day != S.day(L):
        builder.forget(build_key())          # a build for another day is of no use now
        job = None
    if job:
        if builder.merge(job, L):
            persist()
        if job.done and not job.pending_merge() and not job.errors:
            builder.forget(build_key())      # failed builds stay so their cards can offer a retry
    stale = [a for a in L["selected"] if plan_is_stale(a)]
    if stale and LIVE and not job:
        start_build(stale)                   # e.g. the server restarted while building
        job = builder.get(build_key())

    st.caption(f"{len(L['selected'])} coaches · {I['label']} intensity · about {I['minutes']} minutes. "
               "One step at a time: each coach sets a reading and an exercise, then there's a daily game.")
    with st.container(key="pm-act-desk"):
        today_actions("desk")
    if job and not job.done:
        build_watch()

    steps = step_list()
    states = {x["key"]: step_state(x["key"], job) for x in steps}
    n_done = sum(v == "done" for v in states.values())
    st.markdown(f"<div class='pm-label'>Today's steps</div><b>{n_done} of {len(steps)} done</b>", unsafe_allow_html=True)
    st.progress(n_done / len(steps))
    open_k = ss.get("open_step")
    if open_k != "__none__" and (open_k not in states or states[open_k] == "busy"):
        open_k = next((k for k, v in states.items() if v in ("todo", "failed")), "__none__")
    for i, step in enumerate(steps):
        k = step["key"]
        stt = states[k]
        icon = STEP_ICON["open"] if k == open_k and stt == "todo" else STEP_ICON[stt]
        st.button(f"{icon}  **{step['title']}** · {step_sub(step, stt, job)}", key=f"step-{k}", width="stretch",
                  on_click=toggle_step, args=(k,), disabled=stt == "busy",
                  type="primary" if k == open_k else "secondary")
        if k != open_k:
            continue
        if k == "game":
            game_section()
        elif k == "review":
            review_section()
        elif stt == "failed":
            retry_area(k, job)
        else:
            area_card(k)
        if states[k] == "done" or (k in L["plans"] and S.done(L, k).get("ex")) or (k == "game" and game_done()):
            nxt = next((x for x in steps[i + 1:] + steps[:i] if states[x["key"]] in ("todo", "failed")), None)
            if nxt:
                st.button(f"Next: {nxt['title']} →", key=f"next-{k}", type="primary",
                          on_click=lambda n=nxt["key"]: ss.update(open_step=n))
            else:
                st.success("All of today's steps are done. Close out the day when you're ready.", icon="🎉")


# ------------------------------------------------------------------ Progress

def radar(areas, series, height=430):
    fig = go.Figure()
    theta = [A[a]["short"] for a in areas] + [A[areas[0]]["short"]]
    for s_ in series:
        r = [s_["v"][a] for a in areas] + [s_["v"][areas[0]]]
        fig.add_trace(go.Scatterpolar(r=r, theta=theta, name=s_["name"], fill=s_.get("fill"),
                                      line=dict(color=s_["color"], width=s_.get("w", 2), dash=s_.get("dash")),
                                      fillcolor=s_.get("fillcolor"), mode="lines+markers" if s_.get("dots") else "lines",
                                      marker=dict(size=7, color=s_["color"]),
                                      hovertemplate="%{theta}: %{r:.1f}<extra>" + s_["name"] + "</extra>"))
    # generous margins and a smaller plot area so long labels such as "Communication" are never clipped
    fig.update_layout(polar=dict(domain=dict(x=[0.2, 0.8], y=[0.08, 0.92]), bgcolor=PALETTE["card"],
                                 radialaxis=dict(range=[0, 100], tickvals=[25, 50, 75, 100], gridcolor=PALETTE["line"],
                                                 tickfont=dict(size=10, color=MUTED)),
                                 angularaxis=dict(gridcolor=PALETTE["line"], linecolor=PALETTE["line"], tickfont=dict(size=13, color=TEXT), rotation=90, direction="clockwise")),
                      showlegend=True, legend=dict(orientation="h", y=-0.08, x=0.5, xanchor="center"),
                      margin=dict(l=48, r=48, t=40, b=40),
                      height=height, paper_bgcolor="rgba(0,0,0,0)")
    return fig


def trend(areas):
    fig = go.Figure()
    for a in areas:
        since = A[a].get("added_day", 0)  # an area added later is drawn from the day it was added
        hist = [h for h in L["history"] if h["day"] >= since] or L["history"][-1:]
        days = [h["day"] for h in hist]
        vals = [h["s"][a] for h in hist]
        fig.add_trace(go.Scatter(x=days, y=vals, name=f"{A[a]['short']} {vals[-1]:.1f}", mode="lines",
                                 line=dict(color=A[a]["color"], width=2.2)))
        fig.add_trace(go.Scatter(x=[days[-1]], y=[vals[-1]], mode="markers", showlegend=False, hoverinfo="skip",
                                 marker=dict(size=8, color=A[a]["color"], line=dict(color=PALETTE["card"], width=2))))
        for m in (L.get("mastered") or {}).get(a, []):   # a level-up: the score restarts on the harder level
            fig.add_trace(go.Scatter(x=[m["day"]], y=[S.MASTERY], mode="markers+text", text=[f"L{m['level'] + 1}"],
                                     textposition="top center", showlegend=False,
                                     marker=dict(symbol="star", size=13, color=A[a]["color"]),
                                     hovertemplate=f"{A[a]['short']} mastered level {m['level']} on day {m['day']}<extra></extra>"))
    fig.update_layout(height=380, margin=dict(l=10, r=10, t=10, b=10), hovermode="x unified",
                      xaxis=dict(title="Day", gridcolor=PALETTE["grid"]),
                      yaxis=dict(title="Score", gridcolor=PALETTE["grid"], range=[0, 105]),
                      legend=dict(orientation="h", x=0, y=-0.22, xanchor="left", yanchor="top"),
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
    return fig


def topic_drilldown(a):
    """Scores of the topics inside one area, next to the area's own score."""
    d = A[a]
    rows = S.topic_table(L, a)
    st.markdown(f"<div class='pm-head' style='--c:{d['color']}'><div><div class='pm-agent'>{esc(d['agent'])}</div>"
                f"<div class='pm-area'>{esc(d['name'])}: {S.score(L, a):.1f}</div></div></div>", unsafe_allow_html=True)
    practised = [r for r in rows if r["score"] is not None]
    if practised:
        fig = go.Figure(go.Bar(x=[r["score"] for r in practised], y=[r["topic"] for r in practised], orientation="h",
                               marker_color=d["color"], text=[f"{r['score']:.1f}" for r in practised],
                               textposition="outside", cliponaxis=False,
                               hovertemplate="%{y}: %{x:.1f}<extra></extra>"))
        fig.add_vline(x=S.score(L, a), line_dash="dot", line_color=MUTED,
                      annotation_text=f"{d['name']} {S.score(L, a):.1f}", annotation_position="top")
        fig.update_layout(height=70 + 46 * len(practised), margin=dict(l=10, r=40, t=34, b=10),
                          xaxis=dict(range=[0, 100], gridcolor=PALETTE["grid"]), yaxis=dict(autorange="reversed"),
                          paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", showlegend=False,
                          font=dict(size=13))
        st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
    st.dataframe(pd.DataFrame([{"Topic": r["topic"], "Weight": "●" * r["weight"] if r["weight"] else "off",
                                "Sessions": r["sessions"], "Score": r["score"], "Change": r["change"]} for r in rows]),
                 hide_index=True, width="stretch",
                 column_config={"Score": st.column_config.NumberColumn(format="%.1f"),
                                "Change": st.column_config.NumberColumn(format="%+.1f", help="Since the topic was first practised")})
    if rows:
        avg = [r["score"] for r in rows if r["score"] is not None]
        gap = S.score(L, a) - sum(avg) / len(avg) if avg else 0
        st.caption(
            "**How the area score relates to its topics.** The area score moves with every graded task in the area, "
            "including tasks with no topic, the daily game and reviews. A topic's score moves only with tasks on that "
            "topic, and starts from the area's score on the day you first practised it. Both use the same rule: the "
            "change is 6 × (your result − the expected result), smaller near 0 and 100. So the area is not the "
            "average of its topics, and topics first practised when the area was lower can sit below it."
            + (f" Here the area is {gap:+.1f} points from the average of its topics." if abs(gap) >= 3 else "")
            + " Change topics and weights in Setup.")
    else:
        st.caption("No topics yet. Pick some in Setup.")


with tab_progress:
    areas = CORE_SEL  # the radar and charts show the five foundation areas; topics are inside each one
    st.caption(f"Day {L['history'][0]['day']} to Day {S.day(L)} across the {len(areas)} foundation areas. "
               "Scores run from 0 (novice) to 100 (expert).")
    lv = {a: S.level(L, a) for a in areas if S.level(L, a) > 1}
    if lv:
        st.info("Mastered: " + ", ".join(f"{A[a]['name']} (now level {n})" for a, n in lv.items())
                + f". A score that reaches {S.MASTERY} moves the area up a level with harder tasks, restarting at "
                  f"{S.LEVEL_START}. The radar and comparisons count a mastered level as 100.", icon="⭐")
    series = [{"name": "Start", "v": L["history"][0]["s"], "color": PALETTE["start"], "dash": "dash", "w": 1.5}]
    if HAS_TYPE:
        best = figure_matches(S.ratings(L), areas)[0]
        series.append({"name": f"{best['name']}'s shape at your level", "v": scaled_profile(best["v"], S.ratings(L), areas),
                       "color": TEXT, "dash": "dot", "w": 1.6})
    series.append({"name": f"Today (Day {S.day(L)})", "v": S.ratings(L), "color": ACCENT, "fill": "toself",
                   "fillcolor": PALETTE["you_fill"], "w": 2.4, "dots": True})
    c1, c2 = st.columns([1.1, 1], gap="large")
    with c1:
        st.markdown("#### Shape of your skills")
        st.plotly_chart(radar(areas, series), width="stretch")
    with c2:
        st.markdown("#### Scores over time")
        st.plotly_chart(trend(areas), width="stretch")
        st.caption("How a score moves: every task is pitched relative to your level, as in a chess rating. Beat the "
                   "expected result at that difficulty and the score rises; fall short and it drops slightly. Gains "
                   "get smaller as a score nears 100 (a fifth of the size at 90). The first graded task in an area each "
                   "day counts in full and extra practice counts at half weight, then a quarter. Reaching "
                   f"{S.MASTERY} masters the area and moves it to a harder level.")

    st.markdown("#### Inside each area")
    pick = st.segmented_control("Area", areas, format_func=lambda a: A[a]["name"], default=areas[0] if areas else None,
                                key="progress-area", label_visibility="collapsed")
    if pick:
        topic_drilldown(pick)

    st.markdown("#### All areas")
    rows = []
    for a in areas:
        last = [l for l in L["log"] if l["domain"] == a][-1:]
        rows.append({"Area": A[a]["name"], "Start": S.first_score(L, a), "7 days ago": S.days_ago(L, a, 7),
                     "Today": S.score(L, a), "Change": round1(S.score(L, a) - S.first_score(L, a)),
                     "Topics": ", ".join(S.topic_weights(L, a)) or "–", "Assessed by": A[a]["method"],
                     "Latest activity": f"Day {last[0]['day']}: {last[0]['text']}" if last else "–"})
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch",
                 column_config={c: st.column_config.NumberColumn(format="%.1f") for c in ["Start", "7 days ago", "Today"]} |
                               {"Change": st.column_config.NumberColumn(format="%+.1f")})
    if L["custom_areas"]:
        st.caption("Areas you added in an earlier version aren't on these charts. Move them into one of the five areas "
                   "as a topic in Setup.")


# ------------------------------------------------------------------ Compare

FEATURED = featured_people()


def people_index():
    """Everyone the learner can compare with: pinned first, then the ten pre-researched people, the people the
    learner researched, and the built-in role models. A pre-researched person replaces the learner's own
    research of the same name."""
    own = [p for p in L.get("people", []) if p["name"].lower() not in FEATURED_NAMES]
    people = {p["id"]: p for p in FEATURED + own + builtin_people()}
    pins = [pid for pid in L.get("pinned", []) if pid in people]
    return {pid: people[pid] for pid in pins + [pid for pid in people if pid not in pins]}


def resolve_person_id(pid, idx):
    """Map an id from an older save (e.g. the learner's own research of Morris Chang) to the current one."""
    if pid in idx or not pid:
        return pid
    alt = "f-" + pid.split("-", 1)[-1]
    return alt if alt in idx else None


def toggle_pin(pid):
    pins = L.setdefault("pinned", [])
    if pid in pins:
        pins.remove(pid)
    else:
        pins.append(pid)
    persist()


def person_label(p):
    if p.get("featured"):
        return "pre-researched"
    return "researched by AI" if p.get("custom") else "built-in role model"


def people_cards(idx):
    """Pinned people first, then the rest of the ten pre-researched people, as cards that jump to a person."""
    pins = [pid for pid in L.get("pinned", []) if pid in idx]
    rest = [p["id"] for p in FEATURED if p["id"] not in pins]
    st.markdown("#### Famous people, ready to compare")
    st.caption("These ten are researched ahead of time, so comparing costs nothing. Tap a name to compare. "
               "Pin anyone to keep them at the top of this list and of the menu above.")
    order = pins + rest
    for r in range(0, len(order), 5):
        cols = st.columns(5, gap="small")
        for col, pid in zip(cols, order[r:r + 5]):
            p = idx[pid]
            t = person_type(p)
            pinned = pid in pins
            with col.container(border=True, key=f"pc-{pid}"):
                if st.button(p["name"], key=f"go-{pid}", width="stretch",
                             type="primary" if pid == L["compare_with"] else "secondary"):
                    L["compare_with"] = pid
                    persist()
                    st.rerun()
                st.caption((f"{code_for(t['id'])} · " if t else "") + p["years"])
                if st.button("Unpin" if pinned else "Pin", key=f"pin-{pid}", icon=":material/push_pin:",
                             type="tertiary"):
                    toggle_pin(pid)
                    st.rerun()


def research_new(name):
    with st.spinner(f"{'Searching the web and rating' if llm.can_search else 'Rating'} {name}… "
                    "this takes about 20–60 seconds."):
        try:
            p = agents.research_person(llm, name, S.day(L), L["custom_areas"])
        except agents.PersonError as e:
            st.warning(str(e))
            return
        except Exception as e:
            llm_error(e)
            return
    if p["name"].lower() in FEATURED_NAMES:
        L["compare_with"] = "f-" + slug(p["name"])
        persist()
        flash(f"{p['name']} is already in the pre-researched list.", "ok")
        st.rerun()
    L["people"] = [x for x in L.get("people", []) if x["id"] != p["id"]][-11:] + [p]
    L["compare_with"] = p["id"]
    persist()
    flash(f"Added {p['name']}.", "ok")
    st.rerun()


with tab_compare:
    st.caption("Pick anyone to compare your skill profile with: ten famous people researched ahead of time, "
               f"{len(FIGURES)} built-in role models, or anyone you add.")
    idx = people_index()
    you = S.ratings(L)
    L["compare_with"] = resolve_person_id(L.get("compare_with"), idx)
    if L.get("compare_with") not in idx:
        if HAS_TYPE:
            best = figure_matches(you, CORE_SEL)[0]["name"]
            L["compare_with"] = next(pid for pid, p in idx.items() if p["name"] == best)
        else:
            L["compare_with"] = next(iter(idx))
    ids = list(idx)

    s1, s2 = st.columns([2, 1], gap="medium")
    with s1:
        pick = st.selectbox(
            "Compare with", ids, index=ids.index(L["compare_with"]),
            format_func=lambda pid: ("📌 " if pid in L.get("pinned", []) else "") + f"{idx[pid]['name']} · "
            + person_label(idx[pid]))
        if pick != L["compare_with"]:
            L["compare_with"] = pick
            persist()
            st.rerun()
    with s2:
        with st.popover("Add a person", width="stretch"):
            with st.form("add_person", clear_on_submit=True):
                new_name = st.text_input("Public figure's name", placeholder="e.g. Morris Chang, Serena Williams",
                                         max_chars=80)
                go_btn = st.form_submit_button("Research and rate", type="primary", disabled=not LIVE)
            if not LIVE:
                st.caption("Paste an API key in the sidebar to research someone new.")
            else:
                st.caption("Public figures only. The agent rates documented public work, not private life. "
                           + ("It searches the web first; searches are billed to your key."
                              if llm.can_search else "Your provider has no web search here, so ratings come from "
                              "the model's own knowledge, without sources."))
            if go_btn and new_name.strip():
                existing = next((p for p in idx.values() if p["name"].lower() == new_name.strip().lower()
                                 and (p.get("custom") or p.get("featured"))), None)
                if existing:
                    L["compare_with"] = existing["id"]
                    persist()
                    st.rerun()
                research_new(new_name.strip())

    P = idx[L["compare_with"]]
    cmp_ = compare(you, P, CORE_SEL)
    builtin = P["id"].startswith("b-")
    ptype = person_type(P)

    if not cmp_["enough"]:
        st.warning(f"{P['name']} has ratings for fewer than three areas, so there's no shape to compare. "
                   "Pick someone else.")
        people_cards(idx)
    else:
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Shape match", f"{cmp_['shape_pct']}%", help="Pearson correlation of the two profiles, as 0–100%. Compares shape, not level.")
        m2.metric("Average gap", f"{cmp_['avg_gap']:.1f} pts", help="Average distance between your score and theirs, per area.")
        m3.metric(f"Closest: {A[cmp_['closest']]['short']}", f"{cmp_['gaps'][cmp_['closest']]:+.1f} pts",
                  help="Their score minus yours in the area where you are closest.")
        m4.metric(f"Biggest gap: {A[cmp_['biggest']]['short']}", f"{cmp_['gaps'][cmp_['biggest']]:+.1f} pts",
                  help="Their score minus yours in the area where they are furthest ahead.")

        c1, c2 = st.columns([1.05, 1], gap="large")
        with c1:
            st.plotly_chart(radar(cmp_["areas"], [
                {"name": P["name"], "v": {a: P["v"][a] for a in cmp_["areas"]}, "color": "#B26A12", "w": 2.2,
                 "dash": "dot" if builtin else None},
                {"name": f"You (Day {S.day(L)})", "v": you, "color": ACCENT, "fill": "toself",
                 "fillcolor": PALETTE["you_fill"], "w": 2.4, "dots": True},
            ], height=440), width="stretch")
        with c2:
            fam_c = FAMILIES[ptype["family"]]["color"] if ptype else MUTED
            badge = ("Hand-set archetype" if builtin
                     else "Pre-researched profile · AI estimate from public sources" if P.get("featured")
                     else f"AI estimate from {P.get('method', 'web search')} · {P['confidence']} confidence · "
                          f"researched on Day {P.get('researched_day') or '?'}")
            st.markdown(f"<div class='pm-type' style='--c:{fam_c}'><div class='pm-label'>{esc(badge)}</div>"
                        f"<h2 style='font-size:26px'>{esc(P['name'])}</h2>"
                        f"<div class='pm-code'>{esc(P['years'])}"
                        + (f" · {esc(ptype['name'])} · {esc(code_for(ptype['id']))}" if ptype else "") +
                        f"</div><p style='margin:8px 0 0'>{esc(agents.strip_links(P['known_for'])[0])}</p></div>", unsafe_allow_html=True)
            ahead = [A[a]["short"] for a in cmp_["ahead"]]
            summary = (f"Your shape matches {P['name']}'s at **{cmp_['shape_pct']}%**. You're closest in "
                       f"**{A[cmp_['closest']]['name']}** and furthest behind in **{A[cmp_['biggest']]['name']}** "
                       f"({cmp_['gaps'][cmp_['biggest']]:+.1f} points).")
            if ahead:
                summary += f" You're already ahead in {', '.join(ahead)}."
            st.write("")
            st.markdown(summary)
            pinned = P["id"] in L.get("pinned", [])
            if st.button(f"Unpin {P['name']}" if pinned else f"Pin {P['name']}", key="pin-current",
                         icon=":material/push_pin:", width="stretch"):
                toggle_pin(P["id"])
                st.rerun()
            big = cmp_["biggest"]
            if cmp_["gaps"][big] > 0 and big in L["selected"]:
                if st.button(f"Ask the {A[big]['agent']} to close the {A[big]['short']} gap", width="stretch",
                             help="Sets a curriculum adjustment that the agent's next plan must apply."):
                    ev = agents.strip_links(P["evidence"].get(big) or P["known_for"])[0]
                    L["adjustments"][big] = {
                        "text": f"Help the learner close the gap with {P['name']} in {A[big]['name']} "
                                f"({P['v'][big]} vs {you[big]:.0f}); build the skills behind this: {ev}",
                        "day": S.day(L), "applied": False}
                    persist()
                    flash(f"The {A[big]['agent']} will apply this in its next plan.", "ok")
                    st.rerun()

        st.write("")
        people_cards(idx)
        st.write("")
        st.markdown(f"#### You and {esc(P['name'])}, area by area")
        rows = []
        for a in COMPARE_AREAS:
            them = P["v"].get(a)
            mine = a in L["selected"]
            row = {"Area": A[a]["name"], P["name"]: "–" if them is None else str(them),
                   "You": f"{you[a]:.1f}" if mine else "not trained",
                   "Gap": f"{them - you[a]:+.1f}" if (them is not None and mine) else "–"}
            if not builtin:
                row["Evidence"] = (agents.strip_links(P["evidence"].get(a))[0] or ("No public evidence to rate" if them is None else "–")
                                   if a in P["v"] else "Not rated: you added this area after the research")
            rows.append(row)
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch",
                     column_config={"Gap": st.column_config.TextColumn(help="Their score minus yours"),
                                    "Evidence": st.column_config.TextColumn(width="large")})
        if P.get("sources") or "http" in P["known_for"] + " ".join(P["evidence"].values()):
            st.markdown("**Sources**" if P.get("featured") else "**Sources the research agent used**")
            seen_ = set()
            links_ = list(P["sources"]) + [x for t in [P["known_for"], *P["evidence"].values()]
                                            for x in agents.strip_links(t)[1]]  # older records kept links inline
            for src_ in links_:
                url_ = agents.clean_url(src_.get("url", ""))
                if not url_ or url_ in seen_:
                    continue
                seen_.add(url_)
                title_ = src_.get("title") or re.sub(r"^https?://(www\.)?", "", url_).split("/")[0]
                st.markdown(f"- [{esc(title_)}]({url_})")
    if P.get("custom"):
        if LIVE and st.button(f"Research {P['name']} again", help="Rates them again with the current scoring rules."):
            research_new(P["name"])
        if st.button(f"Remove {P['name']} from your list"):
            L["people"] = [x for x in L["people"] if x["id"] != P["id"]]
            L["pinned"] = [x for x in L.get("pinned", []) if x != P["id"]]
            L["compare_with"] = None
            persist()
            st.rerun()
    st.caption("Ratings of real people are AI estimates from public sources on a 0–100 scale. Each area is scored "
               "against the best people in history in that area: 95+ is among the best ever, 50 is a competent "
               "professional. They can be wrong; check the sources. Built-in role models use hand-set archetype "
               "profiles.")


# ------------------------------------------------------------------ Your type

def type_tab():
    t, fam = TI["type"], TI["family"]
    c = fam["color"]
    edge = min(CORE_SEL, key=lambda a: S.score(L, a))
    tc1, tc2 = st.columns([1.2, 1], gap="large")
    tc1.markdown(
        f"<div class='pm-type' style='--c:{c}'>"
        f"<div class='pm-label'>Your role-model type · {esc(fam['name'])} family</div>"
        f"<h2>{esc(t['name'])}</h2><div class='pm-code'>{esc(TI['full_code'])}</div>"
        f"<p style='font-size:17px;margin:8px 0 4px'><b>{esc(t['tagline'])}</b></p>"
        f"<p style='margin:0;max-width:70ch'>{esc(t['desc'])}</p></div>", unsafe_allow_html=True)
    with tc2:
        st.plotly_chart(radar(CORE_SEL or AREAS, [
            {"name": f"Your skills (Day {S.day(L)})", "v": S.ratings(L), "color": c, "fill": "toself",
             "fillcolor": PALETTE["you_fill"], "w": 2.4, "dots": True}], height=330), width="stretch")
    st.write("")
    k1, k2, k3, k4 = st.columns(4)
    with k1:
        st.markdown("**Strengths**")
        for x in t["strengths"]:
            st.markdown(f"- {esc(x)}")
    with k2:
        st.markdown("**Watch out for**")
        st.write(t["watch"])
    with k3:
        st.markdown("**Your growth edge**")
        st.write(f"{A[edge]['name']} at {S.score(L, edge):.1f}, your lowest selected area.")
    with k4:
        tr = TI["trajectory"]
        st.markdown("**Trajectory**")
        st.write(f"{tr['label']} ({sign(tr['change'])} average over 7 days in your core areas). The code's last "
                 "letter: R rising, S steady, D slipping.")
    change = f"{TI['first_type']['id']}->{t['id']}"
    seen = L.setdefault("seen_notes", {})
    if TI["first_type"]["id"] != t["id"] and seen.setdefault(change, S.day(L)) == S.day(L):
        # shown on the day this change is first noticed, not on every visit after it
        st.info(f"On Day {L['history'][0]['day']} your type was **{TI['first_type']['name']}**. It changed as your "
                f"strongest areas changed.", icon="🔀")
    if TI["close_to"]:
        st.caption(f"Close call: your second and third core areas are within 3 points, so you are near "
                   f"**{TI['close_to']['name']}** too.")
    if len(CORE_SEL) < len(L["selected"]):
        own = ", ".join(A[a]["name"] for a in L["selected"] if a not in CORE_SEL)
        st.caption(f"Your type and role-model matches use your {len(CORE_SEL)} core areas. {own} "
                   f"{'is' if len(L['selected']) - len(CORE_SEL) == 1 else 'are'} on your charts but not in the type.")

    st.markdown(f"#### Role models of {t['name']}")
    matches = {m["name"]: m for m in figure_matches(S.ratings(L), CORE_SEL)}
    rc = st.columns(max(1, len(TI["role_models"])))
    for col, f in zip(rc, TI["role_models"]):
        with col, st.container(border=True):
            st.markdown(f"**{esc(f['name'])}**  \n<span class='pm-chip'>{esc(f['years'])}</span>", unsafe_allow_html=True)
            st.write(f["why"])
            st.caption(f"Shape match with you: {matches[f['name']]['pct']}%")

    st.markdown("#### Closest role models by shape, any type")
    top = list(matches.values())[:6]
    st.dataframe(pd.DataFrame([{"Role model": m["name"], "Years": m["years"], "Type": TYPE[m["type"]]["name"],
                                "Shape match": m["pct"]} for m in top]),
                 hide_index=True, width="stretch",
                 column_config={"Shape match": st.column_config.ProgressColumn(min_value=0, max_value=100, format="%d%%")})


with tab_type:
    if TI:
        type_tab()
    else:
        nc1, nc2 = st.columns([1.2, 1], gap="large")
        with nc1:
            st.markdown(f"<div class='pm-type' style='--c:{PALETTE['start']}'><div class='pm-label'>Your role-model type</div>"
                        "<h2>Not yet</h2></div>", unsafe_allow_html=True)
            st.write("")
            st.write(f"Your type is worked out from the five core areas ({', '.join(AREA[a]['short'] for a in AREAS)}), "
                     f"because the {len(TYPES)} types and the role models are built on them. You train {len(CORE_SEL)} of them; "
                     f"add {MIN_CORE - len(CORE_SEL)} more in **Setup** to get your type and role-model matches.")
        with nc2:
            st.plotly_chart(radar(CORE_SEL or AREAS, [
                {"name": f"Your skills (Day {S.day(L)})", "v": S.ratings(L), "color": ACCENT, "fill": "toself",
                 "fillcolor": PALETTE["you_fill"], "w": 2.4, "dots": True}], height=330), width="stretch")
    with st.expander("How the type is worked out"):
        st.markdown(
            f"- Your **type** comes from your two strongest core areas among the ones you train; order doesn't matter. "
            f"If those scores all sit within {POLYMATH_SPREAD} points of each other, you are **The Polymath**. Areas you "
            "added yourself appear on your charts but don't change the type.\n"
            "- The **code** names those two areas; the last letter is your 7-day trajectory.\n"
            "- **Shape match** is the Pearson correlation between your scores and a role model's hand-set profile on "
            "your core areas, shown as 0–100%. It compares shape, not level, so a beginner can match Socrates.\n"
            "- Role-model profiles are archetypes set by hand for this app, not measurements of real people.")

    st.markdown(f"#### All {len(TYPES)} types")
    for fid, F in FAMILIES.items():
        st.markdown(f"<div class='pm-fam' style='--c:{F['color']}'><b>{esc(F['name'])}</b> — {esc(F['motto'])}<br>"
                    f"<span>{esc(F['desc'])}</span></div>", unsafe_allow_html=True)
        cols = st.columns(4)
        for col, T in zip(cols, [x for x in TYPES if x["family"] == fid]):
            me = " me" if TI and T["id"] == TI["type"]["id"] else ""
            names = ", ".join(f["name"] for f in FIGURES if f["type"] == T["id"])
            col.markdown(f"<div class='pm-mini{me}' style='--c:{F['color']}'><div class='pm-code'>{esc(code_for(T['id']))}"
                         f"{' · you' if me else ''}</div><b>{esc(T['name'])}</b><p>{esc(T['tagline'])}</p>"
                         f"<p><i>{esc(names)}</i></p></div>", unsafe_allow_html=True)


# ------------------------------------------------------------------ Council

def show_report(rep, sample):
    st.caption("Sample report from the demo data. Paste a key and convene the council for a live one." if sample
               else f"Live report · Day {rep['day']}")
    c1, c2 = st.columns(2, gap="large")
    with c1:
        st.markdown("#### Agent memos")
        for a in L["selected"]:
            if rep["memos"].get(a):
                st.markdown(f"<div class='pm-memo' style='--c:{A[a]['color']}'><div class='pm-agent' style='--c:{A[a]['color']}'>"
                            f"{esc(A[a]['agent'])}</div>{esc(rep['memos'][a])}</div>", unsafe_allow_html=True)
        replies = [r for r in rep.get("replies", []) if r.get("from") in A and r.get("to") in A]
        if replies:
            st.markdown("#### Coaches' replies to each other")
            for r in replies:
                fa, ta = A[r["from"]], A[r["to"]]
                st.markdown(f"<div class='pm-memo' style='--c:{fa['color']}'><div class='pm-agent' style='--c:{fa['color']}'>"
                            f"{esc(fa['agent'])} → {esc(ta['agent'])}</div>{esc(r['text'])}</div>", unsafe_allow_html=True)
        st.markdown("#### Curriculum adjustments")
        adjs = rep.get("adjustments", {})
        if not adjs:
            st.caption("None in this report.")
        for a, text in adjs.items():
            if a not in A:
                continue
            cur = L["adjustments"].get(a)
            status = "" if sample else (" · applied" if cur and cur.get("applied") and cur["text"] == text else " · pending")
            st.markdown(f"**{A[a]['agent']}**{status}: {esc(text)}")
    with c2:
        st.markdown("#### Bridging notes")
        for b in rep.get("bridges", []):
            with st.container(border=True):
                st.caption(" × ".join(b["areas"]))
                st.write(b["insight"])
                st.markdown(f"**Cross-area challenge:** {esc(b['challenge'])}")
        st.markdown("#### Trajectory")
        st.write(rep.get("trajectory") or "—")
        st.markdown("#### Next week's focus")
        for i, f in enumerate(rep.get("focus", []), 1):
            st.markdown(f"{i}. {esc(f)}")


with tab_council:
    st.caption("1. Each coach writes a memo from its own data. 2. Each coach reads the others' memos and replies to the "
               "one or two that matter most for its area. 3. The orchestrator reads the memos and replies, connects the "
               "areas, and gives every coach one change that its next plan must apply.")
    cur_rep = L.get("council") or SAMPLE_COUNCIL
    node = {a: f"n{i}" for i, a in enumerate(L["selected"])}  # area keys can contain characters DOT doesn't allow
    k = len(node)
    dot = ('digraph { layout=neato; splines=curved; outputorder=edgesfirst; size="7,4.2"; '
           f'bgcolor="transparent"; node [shape=box style="rounded,filled" fontname=Helvetica fontsize=12 color="{PALETTE["line"]}" '
           f'fillcolor="{PALETTE["card"]}" margin="0.15,0.06"]; edge [arrowsize=0.6 fontname=Helvetica fontsize=10];\n')
    dot += f'orch [label="Orchestrator" fillcolor="{ACCENT}" fontcolor="{"#13161C" if DARK else "white"}" color="{ACCENT}" pos="0,0!"];\n'
    for i, (a, n) in enumerate(node.items()):
        ang = math.pi / 2 - 2 * math.pi * i / max(k, 1)
        x, y = 3.3 * math.cos(ang), 1.9 * math.sin(ang)
        label = A[a]["agent"].replace('"', "")
        dot += (f'{n} [label="{label}" fontcolor="{A[a]["color"]}" color="{A[a]["color"]}" penwidth=1.6 '
                f'pos="{x:.2f},{y:.2f}!"];\n')
        dot += f'{n} -> orch [dir=both color="{PALETTE["dash"]}" arrowtail=normal];\n'
    for r in cur_rep.get("replies", []):
        if r.get("from") in node and r.get("to") in node:
            c = A[r["from"]]["color"]
            dot += f'{node[r["from"]]} -> {node[r["to"]]} [color="{c}" penwidth=1.8];\n'
    dot += "}"
    st.graphviz_chart(dot, width="content")
    st.caption("Grey: each coach sends a memo to the orchestrator and gets one change back. "
               "Coloured: a coach's reply to another coach, in the colour of the coach who wrote it.")

    if st.button("Convene the council", type="primary", disabled=not LIVE,
                 help=None if LIVE else "Paste an API key in the sidebar to run the agents"):
        with st.status("Council in session…", expanded=True) as status:
            try:
                rep, ok = agents.run_council(llm, L, TI, progress=st.write)
                status.update(label=f"The council met on Day {S.day(L)}." if ok
                              else "The orchestrator's answer couldn't be read; the memos are saved.",
                              state="complete" if ok else "error")
                persist()
            except Exception as e:
                status.update(label="The council stopped early.", state="error")
                llm_error(e)
        st.rerun()

    rep = L.get("council")
    show_report(rep or SAMPLE_COUNCIL, sample=rep is None)

    hist = [(a, h) for a in L["selected"] for h in L["plan_history"].get(a, [])
            if L["plans"][a].get("applied_adjustment")]
    if hist:
        with st.expander("Before and after: plans that applied a council adjustment"):
            for a in L["selected"]:
                if not L["plan_history"].get(a) or not L["plans"][a].get("applied_adjustment"):
                    continue
                before = L["plan_history"][a][-1]["plan"]
                after = L["plans"][a]
                st.markdown(f"**{A[a]['agent']}** — {esc(after['applied_adjustment'])}")
                cb, ca = st.columns(2)
                cb.caption(f"Before: {before['reading']['title']}")
                ca.caption(f"After: {after['reading']['title']}")


# ------------------------------------------------------------------ Setup

def setup_topics(a):
    """Topic bubbles for one area in Setup; changes save straight away."""
    ws = S.topic_weights(L, a)

    def tap(topic, w):
        if not w and len(ws) == 1 and topic in ws:
            ss._topic_warn = a
        else:
            S.set_topic_weight(L, a, topic, w)
            persist()
        st.rerun()

    names = TOPICS[a] + L["own_topics"].get(a, [])
    topic_bubbles(a, names, ws, "s", tap)
    if ss.get("_topic_warn") == a:
        st.warning("Keep at least one topic in each area.")
        ss._topic_warn = None
    st.caption(f"Your mix: {mix_text(ws)}" if ws else "No topics yet.")
    if len(L["own_topics"].get(a, [])) < MAX_OWN_TOPICS:
        c1, c2 = st.columns([3, 1], vertical_alignment="bottom")
        nm = c1.text_input(f"Add your own {AREA[a]['name']} topic", max_chars=28, key=f"own-topic-{a}",
                           placeholder="e.g. " + OWN_TOPIC_EXAMPLES[a].split(",")[0].strip().capitalize())
        if c2.button("Add", key=f"own-topic-add-{a}", width="stretch"):
            name = clean_name(nm or "")
            if not name:
                st.warning("Give the topic a name.")
            elif name.lower() in {t.lower() for t in names}:
                st.warning(f"{name} is already on the list.")
            else:
                S.add_own_topic(L, a, name)
                persist()
                st.rerun()


def setup_areas():
    st.markdown("#### Topics in each area")
    st.caption("Every learner trains the same five areas. Tap a topic to add it; tap again to make it come up more often "
               "(up to five dots); one more tap removes it. New tasks from each agent follow your mix.")
    missing = [a for a in AREAS if a not in L["selected"]]
    if missing:
        st.info("Polymath now trains all five areas. You're not training "
                + ", ".join(AREA[a]["name"] for a in missing) + " yet.", icon="ℹ️")
        if st.button("Train all five areas"):
            L["selected"] = ordered(L, L["selected"] + missing)
            persist()
            st.rerun()
    pick = st.segmented_control("Area", AREAS, format_func=lambda a: AREA[a]["name"], default=AREAS[0],
                                key="setup-area", label_visibility="collapsed") or AREAS[0]
    setup_topics(pick)

    custom = L["custom_areas"]
    if custom:  # areas added in an earlier version of the app
        st.markdown("#### Areas you added earlier")
        st.caption("Polymath now uses topics inside the five areas instead. Move each one into an area as a topic "
                   "(its score comes along), or delete it.")
        for k, info in list(custom.items()):
            with st.container(border=True):
                r1, r2 = st.columns([5, 1.2])
                r1.markdown(f"<span style='color:{info['color']}'>●</span> **{esc(info['name'])}** · "
                            f"{CUSTOM_KINDS[info['kind']]['label']} · {S.score(L, k):.1f} · added Day {info['added_day']}",
                            unsafe_allow_html=True)
                m1, m2 = r1.columns([2, 1], vertical_alignment="bottom")
                dest = m1.selectbox(f"Move {info['name']} into", AREAS, format_func=lambda a: AREA[a]["name"],
                                    key=f"move-to-{k}")
                if m2.button("Move as a topic", key=f"move-{k}", width="stretch"):
                    S.move_custom_area_to_topic(L, k, dest)
                    persist()
                    flash(f"{info['name']} is now a topic in {AREA[dest]['name']}, keeping its score.", "ok")
                    st.rerun()
                with r2.popover("Delete", width="stretch"):
                    st.write(f"Delete **{esc(info['name'])}** with its scores, tasks and log? This can't be undone.")
                    if st.button(f"Delete {info['name']}", key=f"del-{k}", type="primary"):
                        S.remove_custom_area(L, k)
                        persist()
                        flash(f"Deleted {info['name']}.", "ok")
                        st.rerun()


with tab_setup:
    setup_areas()
    st.markdown("#### Intensity")
    inten = st.radio("Intensity", list(INTENSITY), index=list(INTENSITY).index(L["intensity"]), horizontal=True,
                     format_func=lambda k: INTENSITY[k]["label"], label_visibility="collapsed")
    st.caption(INTENSITY[inten]["desc"] + f" Daily goal: {INTENSITY[inten]['goal']} XP.")
    if inten != L["intensity"]:
        L["intensity"] = inten
        persist()
        st.rerun()
    st.markdown("#### Agents and how each area is measured")
    st.dataframe(pd.DataFrame([{"Area": A[a]["name"], "Agent": A[a]["agent"], "Assessed by": A[a]["method"],
                                "Type": "Yours" if A[a].get("custom") else "Core",
                                "Training": a in L["selected"]} for a in all_keys(L)]), hide_index=True, width="stretch")
    st.caption("Your API key is sent only to the AI provider you chose, with each request, and is never logged. "
               "It stays in this browser session unless you sign in and click Save key to my account; then it is "
               "encrypted with a key tied to your account before it is stored, and it is never sent back to the "
               "browser. You can delete it any time. The code is public, so you can check.")
