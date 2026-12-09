"""
app.py - Prompt Evaluation Studio (Industrial Neo-Brutalism UI)

Streamlit front-end for evaluation_engine.evaluate_prompt().
The evaluation engine is imported unchanged; this file only handles UI.
The Groq API key is read from the environment by the engine and is never
placed in any HTML, CSS or JavaScript.
"""

import os
import re
import io
import csv
import json
import math
import html
import time
import inspect
import urllib.parse
from datetime import datetime

import streamlit as st
import streamlit.components.v1 as components
import plotly.graph_objects as go


# ==================================================
# PAGE CONFIG
# ==================================================

st.set_page_config(
    page_title="Prompt Evaluation Studio",
    page_icon="🎯",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# --------------------------------------------------
# API KEY  (environment variable, local .env file or Streamlit secrets)
# The key is never printed and never placed in HTML, CSS or JavaScript.
# --------------------------------------------------

try:  # optional: load GROQ_API_KEY from a local .env file
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

if not os.environ.get("GROQ_API_KEY", "").strip():
    try:  # Streamlit Community Cloud / .streamlit/secrets.toml
        _secret_key = st.secrets.get("GROQ_API_KEY", "")
    except Exception:  # no secrets file present
        _secret_key = ""
    if _secret_key:
        os.environ["GROQ_API_KEY"] = str(_secret_key).strip()

if not os.environ.get("GROQ_API_KEY", "").strip():
    st.error("GROQ_API_KEY is not configured.")
    st.info(
        "Copy `.env.example` to `.env` and set `GROQ_API_KEY=your_key`, "
        "or export `GROQ_API_KEY` in your shell, then restart Streamlit "
        "(`streamlit run app.py`)."
    )
    st.stop()

try:
    import evaluation_engine as engine
    from evaluation_engine import (
        evaluate_prompt,
        SCENARIOS,
        SCENARIO_TITLES,
        CRITERIA,
        LEVELS,
    )
except Exception as _e:  # pragma: no cover
    st.error(f"Could not load the evaluation engine: {type(_e).__name__}: {_e}")
    st.stop()


# ==================================================
# SMALL HELPERS
# ==================================================

def esc(value):
    """HTML-escape text (also neutralises '$' so Markdown math never fires)."""
    return html.escape(str(value), quote=True).replace("$", "&#36;")


def esc_ml(value):
    return esc(value).replace("\r", "").replace("\n", "<br>")


def minify(markup):
    """Single-line HTML: avoids Markdown turning indentation into code blocks."""
    return " ".join(line.strip() for line in markup.splitlines() if line.strip())


def minify_css(css):
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    css = re.sub(r"\s+", " ", css)
    return re.sub(r"\s*([{};,>])\s*", r"\1", css).replace(";}", "}")


def emit(markup):
    st.markdown(minify(markup), unsafe_allow_html=True)


def fmt_num(value):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return esc(value)
    return str(int(number)) if number == int(number) else f"{number:.1f}"


def clamp(value, low, high):
    try:
        return max(low, min(high, float(value)))
    except (TypeError, ValueError):
        return low


def as_list(value):
    if isinstance(value, (list, tuple)):
        return [str(v) for v in value]
    return [] if value in (None, "") else [str(value)]


def stagger(index, step=70, cap=840):
    return min(index * step, cap)


def words_chars(text):
    text = text or ""
    return len(text.split()), len(text)


def delay_style(ms):
    return f'style="--d:{int(ms)}ms"'


# Rating bands (same thresholds as the original Streamlit app).
RATING_BANDS = [
    (90, "Excellent", "90–100"),
    (75, "Strong", "75–89"),
    (60, "Good", "60–74"),
    (40, "Needs Work", "40–59"),
    (0, "Beginner", "0–39"),
]


def rating_for(score):
    for floor, label, span in RATING_BANDS:
        if score >= floor:
            return label, span
    return RATING_BANDS[-1][1], RATING_BANDS[-1][2]


# Facts shown in Settings are read from the real engine source, never hard-coded.
_ENGINE_SRC = inspect.getsource(evaluate_prompt)
_m = re.search(r'model\s*=\s*"([^"]+)"', _ENGINE_SRC)
MODEL_NAME = _m.group(1) if _m else "unknown"
_t = re.search(r"temperature\s*=\s*([0-9.]+)", _ENGINE_SRC)
TEMPERATURE = _t.group(1) if _t else "unknown"

EXAMPLES = {
    "Business": "Write an email to a client telling them our project will be one week late. Be professional.",
    "HR": "Write 5 interview questions for a Python developer role.",
    "Marketing": "Write a LinkedIn post announcing our new software product.",
    "Data Analytics": (
        "Analyze the sales performance of our products and identify\n"
        "the products that are performing poorly."
    ),
    "Software Development": "Write a Python function that calculates the factorial of a number.",
}

PLACEHOLDER = (
    "Write your prompt here. A strong prompt states a role, a clear goal, "
    "background context, constraints, the output format and the tone you want."
)

PAGES = [
    ("dashboard", "Dashboard", "dashboard"),
    ("analyze", "Analyze", "analyze"),
    ("history", "History", "history"),
    ("library", "Prompt Library", "library"),
    ("settings", "Settings", "settings"),
]
PAGE_LABEL = {key: label for key, label, _ in PAGES}


# ==================================================
# DESIGN SYSTEM CSS
# ==================================================

FONT_IMPORT = (
    "@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500;600"
    "&family=Inter:wght@400;500;600;700&family=Space+Grotesk:wght@500;600;700&display=swap');"
)

REDUCE_RULES = (
    "*,*::before,*::after{animation-duration:.001ms!important;animation-delay:0s!important;"
    "animation-iteration-count:1!important;transition-duration:.001ms!important;"
    "scroll-behavior:auto!important}"
    ".mk-sh i{animation:none!important}.mk-rv,.mk-rv *{animation:none!important}"
)

BASE_CSS = r"""
:root{
  --paper:#F5F4EF; --ink:#171717; --orange:#FF6428; --white:#FFFFFF;
  --grid:#DAD9D2; --muted:#777777; --green:#B7E36B;
  --f-head:"Space Grotesk","Helvetica Neue",Arial,sans-serif;
  --f-body:"Inter",system-ui,-apple-system,"Segoe UI",Roboto,Arial,sans-serif;
  --f-mono:"IBM Plex Mono",ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;
  --ease:cubic-bezier(.22,.8,.24,1); --ease-io:cubic-bezier(.4,0,.2,1); --spring:cubic-bezier(.34,1.45,.5,1);
  --sb-w:248px; --sb-t:340ms; --lab-o:1; --lab-x:0px;
  color-scheme:light;
}
html.mk-collapsed{--sb-w:68px;--lab-o:0;--lab-x:-10px}
html.mk-boot *,html.mk-boot *::before,html.mk-boot *::after{transition:none!important}

/* ---------- streamlit chrome ---------- */
header[data-testid="stHeader"],[data-testid="stToolbar"],[data-testid="stDecoration"],
[data-testid="stSidebar"],[data-testid="collapsedControl"],[data-testid="stSidebarCollapsedControl"],
#MainMenu,footer{display:none!important}
html{background-color:var(--paper)!important;color:var(--ink);overflow-x:hidden}
body{background:transparent!important;color:var(--ink);font-family:var(--f-body);overflow-x:hidden}
.stApp,[data-testid="stAppViewContainer"],[data-testid="stMain"]{background:transparent!important;color:var(--ink);font-family:var(--f-body)}
/* CSS grid = the no-JS fallback. The canvas takes over (html.mk-bg) and draws the same grid. */
.stApp{background-image:linear-gradient(rgba(218,217,210,.8) 1px,transparent 1px),
                        linear-gradient(90deg,rgba(218,217,210,.8) 1px,transparent 1px);
  background-size:40px 40px}
html.mk-bg .stApp{background-image:none}
[data-testid="stAppViewContainer"]{padding-left:var(--sb-w);transition:padding-left var(--sb-t) var(--ease-io)}
[data-testid="stMain"]{overflow-x:hidden}
[data-testid="stMainBlockContainer"],.block-container{
  padding:92px 40px 72px!important;max-width:1280px!important;margin:0 auto!important;width:100%}
/* the icon font must never be overridden (this was the cause of the duplicated nav text) */
.stApp p,.stApp label,.stApp li,.stApp span:not([data-testid="stIconMaterial"]){font-family:inherit}
[data-testid="stIconMaterial"]{font-family:"Material Symbols Rounded"!important}
[data-testid="stElementContainer"],.element-container{margin:0}
[class*="st-key-pg_"]{gap:26px;animation:mkPage 380ms var(--ease) backwards}
.st-key-sys{position:fixed!important;left:-9999px;top:0;width:1px!important;height:1px;overflow:hidden;opacity:0;pointer-events:none}
::selection{background:var(--orange);color:var(--ink)}
:focus-visible{outline:3px solid var(--orange)!important;outline-offset:2px}

/* ---------- interactive background (canvas + parallax shapes, built by the helper script) ---------- */
#mk-bg{position:fixed;left:0;top:0;width:100vw;height:100vh;z-index:-1;pointer-events:none}
#mk-shapes{position:fixed;inset:0;z-index:-1;pointer-events:none;overflow:hidden}
.mk-sh{position:absolute}
.mk-sh i{display:block;position:relative}
.mk-sh .sq{width:170px;height:170px;border:2px solid rgba(23,23,23,.12)}
.mk-sh .sq.s{width:84px;height:84px}
.mk-sh .fill{width:30px;height:30px;background:var(--orange);border:2px solid var(--ink);box-shadow:5px 5px 0 rgba(23,23,23,.55);opacity:.5}
.mk-sh .ring{width:110px;height:110px;border:2px dashed rgba(255,100,40,.45);border-radius:50%}
.mk-sh .cross{width:42px;height:42px;opacity:.34}
.mk-sh .cross::before,.mk-sh .cross::after{content:"";position:absolute;background:var(--ink)}
.mk-sh .cross::before{left:0;right:0;top:calc(50% - 1px);height:2px}
.mk-sh .cross::after{top:0;bottom:0;left:calc(50% - 1px);width:2px}
.mk-sh .hatch{width:120px;height:64px;border:2px solid rgba(23,23,23,.12);
  background:repeating-linear-gradient(135deg,rgba(23,23,23,.1) 0 2px,transparent 2px 9px)}
.mk-sh .dots{width:92px;height:92px;opacity:.5;
  background:radial-gradient(circle,rgba(23,23,23,.55) 1.6px,transparent 2px) 0 0/16px 16px}

/* ---------- scroll progress + tooltips ---------- */
#mk-prog{position:fixed;top:56px;left:var(--sb-w);right:0;height:3px;background:var(--orange);z-index:901;
  transform:scaleX(0);transform-origin:left;pointer-events:none;transition:left var(--sb-t) var(--ease-io)}
#mk-tip{position:fixed;z-index:3000;pointer-events:none;background:var(--orange);color:var(--ink);border:1.5px solid var(--ink);
  box-shadow:3px 3px 0 var(--ink);padding:6px 10px;font:600 11px var(--f-mono);letter-spacing:.1em;text-transform:uppercase;white-space:nowrap;
  opacity:0;transform:translate(-6px,-50%);transition:opacity 140ms var(--ease-io),transform 200ms var(--ease)}
#mk-tip.on{opacity:1;transform:translate(0,-50%)}

/* ---------- sidebar (fixed, collapsible, no icon font) ---------- */
.st-key-nav{position:fixed!important;top:0;left:0;bottom:0;width:var(--sb-w)!important;max-width:none!important;box-sizing:border-box;
  background:var(--ink);z-index:1000;overflow:hidden;display:flex;flex-direction:column;gap:2px!important;padding:0!important;
  transition:width var(--sb-t) var(--ease-io);border-right:1.5px solid var(--ink)}
.st-key-nav>*{position:relative;z-index:1;width:100%!important;max-width:none!important}
.st-key-nav>:last-child{margin-top:auto}
.st-key-nav [data-testid="stButton"],.st-key-nav [data-testid="stButton"]>div{width:100%!important}
/* the sliding active indicator: one element, moved by --mk-y (measured by the helper) */
.st-key-nav::before{content:"";position:absolute;left:0;top:0;width:100%;height:48px;z-index:0;pointer-events:none;
  background:linear-gradient(90deg,rgba(255,100,40,.26),rgba(255,255,255,.07) 62%,rgba(255,255,255,0));
  box-shadow:inset 5px 0 0 var(--orange);
  transform:translateY(var(--mk-y,92px));transition:transform 480ms var(--spring)}
.logo{display:flex;align-items:center;gap:14px;height:68px;box-sizing:border-box;padding:0 16px;border-bottom:1.5px solid #2c2c2c;margin-bottom:12px;white-space:nowrap;overflow:hidden}
.logo-mark{flex:none;width:36px;height:36px;background:var(--orange);color:var(--ink);display:grid;place-items:center;
  font:700 17px var(--f-mono);border:1.5px solid var(--ink);box-shadow:3px 3px 0 #fff;transition:transform 260ms var(--spring),box-shadow 260ms var(--ease)}
.logo:hover .logo-mark{transform:translate(-2px,-2px) rotate(-4deg);box-shadow:5px 5px 0 #fff}
.logo-name{opacity:var(--lab-o);transform:translateX(var(--lab-x));transition:opacity 220ms var(--ease-io),transform 260ms var(--ease);
  font:700 16px/1.05 var(--f-head);color:#fff;letter-spacing:-.01em}
.logo-name small{display:block;font:500 10px var(--f-mono);color:#9b9b94;letter-spacing:.12em;margin-top:4px;text-transform:uppercase}
.st-key-nav button{position:relative;display:flex!important;align-items:center;justify-content:flex-start!important;gap:16px;
  width:100%!important;min-height:48px!important;height:48px;padding:0 0 0 23px!important;margin:0!important;
  border:0!important;border-radius:0!important;background:transparent!important;color:#b9b9b2!important;box-shadow:none!important;
  white-space:nowrap;overflow:hidden;cursor:pointer;font-family:var(--f-body);text-align:left;
  transition:color 180ms var(--ease-io),background-color 180ms var(--ease-io)}
.st-key-nav button>div{display:contents}
.st-key-nav button p,.st-key-nav .sb-lab{margin:0!important;font:500 14px/1 var(--f-body)!important;letter-spacing:.02em;color:inherit;
  opacity:var(--lab-o);transform:translateX(var(--lab-x));transition:opacity 220ms var(--ease-io),transform 280ms var(--ease)}
.st-key-nav button::before{content:"";flex:none;width:22px;height:22px;background:var(--ic-n) center/contain no-repeat;
  transition:transform 300ms var(--spring)}
.st-key-nav button::after{content:"";position:absolute;left:0;top:12px;bottom:12px;width:3px;background:var(--orange);
  transform:scaleY(0);transition:transform 220ms var(--ease)}
.st-key-nav button:hover{color:#fff!important;background:rgba(255,255,255,.055)!important}
.st-key-nav button:hover::before{background-image:var(--ic-o);transform:translateX(2px) scale(1.16) rotate(-6deg)}
.st-key-nav button:hover::after{transform:scaleY(1)}
.st-key-nav button:hover p,.st-key-nav button:hover .sb-lab{transform:translateX(calc(var(--lab-x) + 4px))}
.st-key-nav button:active::before{transform:scale(.88)}
.st-key-nav button:focus-visible{outline-offset:-3px}
.sb-toggle{border-top:1.5px solid #2c2c2c!important;height:52px!important}
.sb-toggle::before{--ic-n:__ICON_CHEV_N__;--ic-o:__ICON_CHEV_O__}
.sb-toggle:hover::before{transform:translateX(-2px) scale(1.12)}
html.mk-collapsed .sb-toggle::before{transform:rotate(180deg)}
html.mk-collapsed .sb-toggle:hover::before{transform:rotate(180deg) translateX(-2px) scale(1.12)}
html:not([data-mkjs]) .sb-toggle{display:none!important}
__NAV_ICONS__

/* ---------- top header ---------- */
.st-key-topbar{position:fixed!important;top:0;left:var(--sb-w);right:0;width:auto!important;max-width:none!important;box-sizing:border-box;
  height:56px;z-index:900;background:rgba(245,244,239,.96);
  border-bottom:1.5px solid var(--ink);display:flex;flex-direction:column;justify-content:center;gap:0;padding:0 40px;
  transition:left var(--sb-t) var(--ease-io)}
.st-key-topbar [data-testid="stElementContainer"],.st-key-topbar .element-container,.st-key-topbar [data-testid="stMarkdownContainer"]{width:100%;min-width:0}
.tb{display:flex;align-items:center;justify-content:space-between;gap:16px;width:100%;min-width:0}
.crumbs{display:flex;align-items:center;gap:10px;min-width:0;white-space:nowrap;font:500 12px var(--f-mono);letter-spacing:.12em;text-transform:uppercase;color:var(--muted)}
.crumbs i{font-style:normal;color:var(--orange)} .crumbs b{color:var(--ink);font-weight:600;display:inline-block;animation:mkSlide 420ms var(--ease) backwards}
.chips{display:flex;gap:10px;min-width:0;flex:0 1 auto}
.chip{font:500 11px var(--f-mono);letter-spacing:.08em;text-transform:uppercase;border:1.5px solid var(--ink);padding:5px 10px;background:#fff;
  white-space:nowrap;min-width:0;overflow:hidden;text-overflow:ellipsis;max-width:min(46vw,300px);
  transition:transform 180ms var(--ease),box-shadow 180ms var(--ease)}
.chip:hover{transform:translate(-2px,-2px);box-shadow:3px 3px 0 var(--ink)}
.chip b{color:var(--orange);font-weight:600;text-transform:none}

/* ---------- typography ---------- */
.pg-head{padding:6px 0 4px}
.pg-title{font:700 clamp(36px,5.6vw,84px)/.92 var(--f-head);letter-spacing:-.035em;margin:0;color:var(--ink);text-transform:uppercase;
  overflow-wrap:anywhere;animation:mkWipe 760ms var(--ease) backwards}
.pg-title .sl{color:var(--orange);margin:0 .12em;font-weight:500;display:inline-block;animation:mkSlash 720ms var(--spring) 260ms backwards}
.pg-sub{font:400 18px/1.5 var(--f-body);color:#3b3b3b;margin:16px 0 0;max-width:62ch;animation:mkRise 520ms var(--ease) 140ms backwards}
.pg-meta{margin-top:14px;font:500 11px var(--f-mono);letter-spacing:.1em;text-transform:uppercase;color:var(--muted);animation:mkRise 520ms var(--ease) 240ms backwards}
.lab{font:500 11px var(--f-mono);letter-spacing:.14em;text-transform:uppercase}
.sec-head{position:relative;display:flex;align-items:baseline;justify-content:space-between;gap:16px;flex-wrap:wrap;
  padding-top:14px;margin:34px 0 4px}
.sec-head::before{content:"";position:absolute;left:0;right:0;top:0;height:2px;background:var(--ink);transform-origin:left;transition:transform 900ms var(--ease)}
.sec-head h2{font:700 30px/1.1 var(--f-head);letter-spacing:-.02em;margin:0;color:var(--ink)}
.sec-head .meta{font:500 11px var(--f-mono);letter-spacing:.12em;text-transform:uppercase;color:var(--muted)}
html[data-mkjs] .sec-head:not(.mk-in)::before{transform:scaleX(0)}
.sr{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}

/* ---------- cards ---------- */
.card{background:var(--white);border:1.5px solid var(--ink);padding:22px;position:relative;
  transition:transform 240ms var(--ease),box-shadow 240ms var(--ease)}
.card.hov{overflow:hidden}
.card.hov:hover{transform:translate(-4px,-4px);box-shadow:8px 8px 0 var(--ink)}
.card.hov::after{content:"";position:absolute;inset:0;pointer-events:none;opacity:0;transition:opacity 260ms var(--ease-io);
  background:radial-gradient(260px circle at var(--mx,50%) var(--my,50%),rgba(255,100,40,.13),transparent 62%)}
.card.hov:hover::after{opacity:1}
.cards{display:grid;grid-template-columns:1.25fr 1fr 1fr;gap:18px;margin-top:6px}
.cards .card{min-height:250px;display:flex;flex-direction:column}
.c-score{background:var(--ink);color:#fff}
.c-score.hov:hover{box-shadow:8px 8px 0 var(--orange)}
.c-score.hov::after{background:radial-gradient(260px circle at var(--mx,50%) var(--my,50%),rgba(255,100,40,.26),transparent 62%)}
.c-score .lab{color:#b9b9b2}
.ring-wrap{position:relative;width:170px;height:170px;margin:16px 0 8px}
.ring{width:100%;height:100%;overflow:visible}
.ring .track{fill:none;stroke:#3a3a3a;stroke-width:12}
.ring .arc{fill:none;stroke:var(--orange);stroke-width:12;stroke-linecap:butt;stroke-dasharray:var(--circ);stroke-dashoffset:var(--end)}
html[data-mkjs]:not([data-mk-reduce="1"]) .ring .arc:not(.mk-done){stroke-dashoffset:var(--circ)}
.ring-num{position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;line-height:1}
.score-num{font:700 58px var(--f-head);font-variant-numeric:tabular-nums;letter-spacing:-.03em;display:inline-block}
.score-num.mk-done{animation:mkPop 520ms var(--spring)}
.ring-num .of{font:500 12px var(--f-mono);color:#9b9b94;margin-top:6px;letter-spacing:.1em}
.formula{font:400 12px/1.5 var(--f-mono);color:#9b9b94;margin-top:auto}
.formula b{color:#fff;font-weight:500}
.c-rate{background:var(--orange);color:var(--ink)}
.c-rate.hov::after{background:radial-gradient(260px circle at var(--mx,50%) var(--my,50%),rgba(255,255,255,.3),transparent 62%)}
.c-rate .lab{color:var(--ink)}
.rate-word{font:700 clamp(34px,3.6vw,52px)/1 var(--f-head);letter-spacing:-.03em;text-transform:uppercase;margin:auto 0 6px;
  animation:mkWipe 700ms var(--ease) 480ms backwards}
.rate-span{font:500 12px var(--f-mono);letter-spacing:.1em}
.bands{display:grid;grid-template-columns:repeat(5,1fr);gap:4px;margin-top:20px}
.bands i{display:block;height:10px;border:1.5px solid var(--ink);background:transparent;position:relative;overflow:hidden;
  animation:mkRise 420ms var(--ease) calc(560ms + var(--k)*70ms) backwards}
.bands i.on::after{content:"";position:absolute;inset:0;background:var(--ink);transform-origin:left;animation:mkBar 620ms var(--ease) 900ms backwards}
.band-lab{display:grid;grid-template-columns:repeat(5,1fr);gap:4px;margin-top:6px;font:500 9.5px var(--f-mono);letter-spacing:.04em}
.c-att .big{font:700 74px/1 var(--f-mono);font-variant-numeric:tabular-nums;letter-spacing:-.05em;margin:auto 0 8px;color:var(--ink)}
.c-att .lab{color:var(--muted)}
.att-line{font:400 13px/1.55 var(--f-body);color:#3b3b3b}
.delta{display:inline-block;font:600 12px var(--f-mono);padding:2px 8px;border:1.5px solid var(--ink);margin-left:6px;font-variant-numeric:tabular-nums;
  animation:mkPop 520ms var(--spring) 900ms backwards}
.delta.up{background:var(--green)} .delta.down{background:#fff}

/* ---------- score bars (+ tooltip, linked to the radar) ---------- */
.st-key-bars_card,.st-key-radar_card{background:#fff;border:1.5px solid var(--ink);padding:22px 22px 14px;
  transition:box-shadow 240ms var(--ease),transform 240ms var(--ease)}
.st-key-bars_card:hover,.st-key-radar_card:hover{transform:translate(-3px,-3px);box-shadow:6px 6px 0 var(--ink)}
.bar-row{position:relative;padding:14px 8px;margin:0 -8px;border-bottom:1px solid var(--grid);cursor:pointer;outline-offset:-2px;
  transition:background-color 220ms var(--ease-io)}
.bar-row:last-child{border-bottom:0}
.bar-row:hover,.bar-row.hl,.bar-row:focus-visible{background:linear-gradient(90deg,rgba(255,100,40,.10),rgba(255,100,40,0) 80%)}
.bar-top{display:flex;align-items:baseline;justify-content:space-between}
.bar-name{font:700 17px var(--f-head);letter-spacing:-.01em;transition:color 180ms,transform 220ms var(--ease);display:inline-block}
.bar-row:hover .bar-name,.bar-row.hl .bar-name{color:var(--orange);transform:translateX(4px)}
.bar-val{font:600 20px var(--f-mono);font-variant-numeric:tabular-nums}
.bar-val small{font-size:12px;color:var(--muted);font-weight:400}
.bar-wrap{position:relative;margin:9px 0 8px}
.bar-track{position:relative;height:16px;border:1.5px solid var(--ink);background:var(--paper);overflow:hidden;transition:box-shadow 220ms var(--ease)}
.bar-row:hover .bar-track,.bar-row.hl .bar-track{box-shadow:3px 3px 0 var(--orange)}
.bar-fill{position:absolute;left:0;top:0;bottom:0;width:var(--w);background:var(--orange);transform-origin:left center;
  animation:mkBar 950ms var(--ease) var(--d,0ms) backwards;border-right:1.5px solid var(--ink);overflow:hidden}
.bar-fill::after{content:"";position:absolute;top:0;bottom:0;width:36px;left:-40px;background:linear-gradient(90deg,transparent,rgba(255,255,255,.55),transparent);
  animation:mkShine 900ms var(--ease) calc(var(--d,0ms) + 900ms) backwards}
.bar-track::after{content:"";position:absolute;inset:0;pointer-events:none;
  background:repeating-linear-gradient(90deg,transparent 0 calc(10% - 1px),rgba(23,23,23,.35) calc(10% - 1px) 10%)}
.bar-tip{position:absolute;bottom:calc(100% + 10px);left:clamp(74px,var(--w),calc(100% - 74px));transform:translate(-50%,6px);z-index:5;pointer-events:none;
  background:var(--ink);color:#fff;border:1.5px solid var(--ink);box-shadow:3px 3px 0 var(--orange);padding:7px 11px;white-space:nowrap;
  font:500 11px var(--f-mono);letter-spacing:.06em;opacity:0;transition:opacity 160ms var(--ease-io),transform 240ms var(--ease)}
.bar-tip b{color:var(--orange);font-weight:600}
.bar-tip::after{content:"";position:absolute;top:100%;left:calc(50% - 5px);border:5px solid transparent;border-top-color:var(--ink)}
.bar-row:hover .bar-tip,.bar-row.hl .bar-tip,.bar-row:focus-visible .bar-tip{opacity:1;transform:translate(-50%,0)}
.bar-exp{font:400 13px/1.5 var(--f-body);color:#4a4a4a;margin:0;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.hint{font:400 11px var(--f-mono);letter-spacing:.04em;color:var(--muted);margin-top:4px}

/* ---------- criterion accordions (height animated by the helper, CSS fallback is instant) ---------- */
.acc{display:grid;gap:10px;margin-top:14px}
.acc details{background:#fff;border:1.5px solid var(--ink);transition:box-shadow 240ms var(--ease),transform 240ms var(--ease),background-color 200ms}
.acc details:hover{transform:translate(-2px,-2px);box-shadow:4px 4px 0 var(--ink)}
.acc details[open],.acc details[open]:hover{box-shadow:6px 6px 0 var(--orange);background:#fff}
.acc details.mk-flash{animation:mkFlash 1300ms var(--ease-io)}
.acc summary{display:flex;align-items:center;gap:16px;padding:16px 20px;cursor:pointer;list-style:none;user-select:none;
  transition:background-color 200ms,color 200ms}
.acc summary::-webkit-details-marker{display:none}
.acc summary:hover{background:var(--paper)}
.acc .a-name{font:700 19px var(--f-head);letter-spacing:-.01em;flex:1}
.acc .a-score{font:600 14px var(--f-mono);border:1.5px solid var(--ink);padding:3px 10px;font-variant-numeric:tabular-nums;background:var(--paper);transition:background-color 200ms,transform 260ms var(--spring)}
.acc summary:hover .a-score{transform:scale(1.06)}
.acc details[open] .a-score{background:var(--orange);color:var(--ink)}
.acc .a-ico{width:22px;height:22px;position:relative;flex:none}
.acc .a-ico::before,.acc .a-ico::after{content:"";position:absolute;left:3px;right:3px;top:10px;height:2px;background:var(--ink);transition:transform 300ms var(--spring),background-color 200ms}
.acc .a-ico::after{transform:rotate(90deg)}
.acc details[open] .a-ico::after{transform:rotate(0)}
.acc details[open] .a-ico::before{transform:rotate(180deg)}
.acc details[open] summary{border-bottom:1.5px solid var(--ink);background:var(--ink);color:#fff}
.acc details[open] summary .a-ico::before,.acc details[open] summary .a-ico::after{background:#fff}
.acc details[open] summary:hover{background:var(--ink)}
.acc .a-body{padding:18px 20px 20px}
.acc details[open] .a-body>*{animation:mkRise 420ms var(--ease) backwards}
.acc details[open] .a-body>*:nth-child(2){animation-delay:70ms}
.acc details[open] .a-body>*:nth-child(3){animation-delay:140ms}
.acc .a-body p{font:400 15px/1.65 var(--f-body);margin:0;max-width:80ch}
.acc .a-test{display:block;margin-top:14px;font:400 12px/1.5 var(--f-mono);color:var(--muted)}
.a-meter{display:grid;grid-template-columns:repeat(10,1fr);gap:4px;margin-top:16px;max-width:420px}
.a-meter i{display:block;position:relative;overflow:hidden;height:10px;border:1.5px solid var(--ink);background:var(--paper)}
.a-meter i b{position:absolute;inset:0;background:var(--orange);transform:scaleX(0);transform-origin:left;
  transition:transform 380ms var(--ease) calc(160ms + var(--k)*55ms)}
.acc details[open] .a-meter i b{transform:scaleX(var(--f))}

/* ---------- findings ---------- */
.two{display:grid;grid-template-columns:1fr 1fr;gap:18px;margin-top:14px}
.panel{background:#fff;border:1.5px solid var(--ink);transition:transform 240ms var(--ease),box-shadow 240ms var(--ease)}
.panel:hover{transform:translate(-3px,-3px);box-shadow:6px 6px 0 var(--ink)}
.panel-h{display:flex;align-items:center;justify-content:space-between;padding:14px 20px;border-bottom:1.5px solid var(--ink)}
.panel-h h3{font:700 20px var(--f-head);letter-spacing:-.01em;margin:0}
.panel-h .lab{color:var(--muted)}
.panel.pos .panel-h{background:var(--green)} .panel.neg .panel-h{background:var(--paper)}
.fl{list-style:none;margin:0;padding:6px 20px 10px}
.fl li{display:flex;gap:14px;padding:13px 0;border-bottom:1px solid var(--grid);font:400 14.5px/1.55 var(--f-body)}
.fl li:last-child{border-bottom:0}
.mk{flex:none;width:22px;height:22px;display:grid;place-items:center;font:700 13px var(--f-mono);border:1.5px solid var(--ink);margin-top:1px;transition:transform 260ms var(--spring)}
.fl li:hover .mk{transform:rotate(-8deg) scale(1.12)}
.pos .mk{background:var(--green)} .neg .mk{background:var(--orange)}
.empty-note{padding:18px 20px;font:400 14px var(--f-body);color:var(--muted)}

/* ---------- missing + recs ---------- */
.miss{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(260px,100%),1fr));gap:14px;margin-top:14px}
.miss .m{background:#fff;border:1.5px dashed var(--ink);padding:16px 18px;display:flex;gap:12px;font:400 14.5px/1.55 var(--f-body);
  transition:transform 220ms var(--ease),box-shadow 220ms var(--ease),border-style 0s}
.miss .m:hover{transform:translate(-3px,-3px);box-shadow:5px 5px 0 var(--orange);border-style:solid}
.miss .m .mk{background:#fff;color:var(--orange)}
.ok-banner{margin-top:14px;background:var(--green);border:1.5px solid var(--ink);padding:18px 22px;display:flex;gap:14px;align-items:center;font:600 16px var(--f-body)}
.recs{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(320px,100%),1fr));gap:16px;margin-top:14px}
.rec{background:#fff;border:1.5px solid var(--ink);padding:20px 22px;display:flex;flex-direction:column;gap:14px;
  transition:transform 240ms var(--ease),box-shadow 240ms var(--ease)}
.rec:hover{transform:translate(-4px,-4px);box-shadow:7px 7px 0 var(--ink)}
.rec-n{font:600 13px var(--f-mono);letter-spacing:.08em;background:var(--ink);color:#fff;align-self:flex-start;padding:3px 9px;transition:background-color 200ms,color 200ms}
.rec:hover .rec-n{background:var(--orange);color:var(--ink)}
.rec p{margin:0;font:400 15px/1.6 var(--f-body)}

/* ---------- optimized prompt ---------- */
.st-key-opt_panel{background:#fff;border:2px solid var(--ink);box-shadow:10px 10px 0 var(--orange);margin-top:16px;gap:0;
  transition:transform 260ms var(--ease),box-shadow 260ms var(--ease)}
.st-key-opt_panel:hover{transform:translate(-3px,-3px);box-shadow:13px 13px 0 var(--orange)}
.opt-h{display:flex;align-items:center;justify-content:space-between;gap:12px;background:var(--ink);color:#fff;padding:14px 22px;flex-wrap:wrap}
.opt-h h3{font:700 22px var(--f-head);letter-spacing:-.01em;margin:0;color:#fff}
.opt-h .tag{font:600 11px var(--f-mono);letter-spacing:.12em;background:var(--orange);color:var(--ink);padding:4px 10px}
.opt-f{padding:14px 22px;border-top:1.5px solid var(--ink);display:flex;align-items:center;gap:18px;background:var(--paper)}
.opt-f .note{font:400 12px var(--f-mono);color:var(--muted)}

/* ---------- native buttons (content area) ---------- */
__CB__{position:relative;overflow:hidden;
  border:1.5px solid var(--ink)!important;border-radius:0!important;background:#fff!important;color:var(--ink)!important;
  font:600 13px var(--f-mono)!important;letter-spacing:.08em;text-transform:uppercase;min-height:46px;padding:0 20px!important;
  box-shadow:3px 3px 0 var(--ink);transition:transform 160ms var(--ease),box-shadow 160ms var(--ease),background-color 160ms}
__CB__ p{font:inherit;margin:0;color:inherit}
__CB__:hover{transform:translate(-2px,-2px);box-shadow:5px 5px 0 var(--ink);background:var(--paper)!important}
__CB__:active{transform:translate(3px,3px);box-shadow:0 0 0 var(--ink);transition-duration:90ms}
__CB__.mk-rip::after{content:"";position:absolute;left:var(--rx,50%);top:var(--ry,50%);width:12px;height:12px;margin:-6px 0 0 -6px;border-radius:50%;
  background:rgba(255,100,40,.55);pointer-events:none;animation:mkRip 600ms var(--ease) forwards}
.st-key-analyze button,.st-key-dl_opt button{--rip:rgba(255,255,255,.7)}
.st-key-analyze button.mk-rip::after,.st-key-dl_opt button.mk-rip::after{background:rgba(255,255,255,.65)}
.st-key-analyze button{background:var(--orange)!important;min-height:58px!important;font:700 16px var(--f-head)!important;
  letter-spacing:.05em!important;border-width:2px!important;box-shadow:6px 6px 0 var(--ink)!important;width:100%}
.st-key-analyze button p::after{content:"\2197";display:inline-block;margin-left:.7em;transition:transform 260ms var(--spring)}
.st-key-analyze button:hover p::after{transform:translate(4px,-4px)}
.st-key-analyze button:hover{background:var(--orange)!important;box-shadow:9px 9px 0 var(--ink)!important}
.st-key-analyze button:active{box-shadow:0 0 0 var(--ink)!important}
html[data-empty="1"] .st-key-analyze button,.is-empty .st-key-analyze button{background:var(--grid)!important;color:#6b6b66!important;box-shadow:4px 4px 0 #9b9b94!important}
.st-key-dl_opt button{background:var(--orange)!important}

/* ---------- analyze page ---------- */
.st-key-cfg_card,.st-key-edit_card{background:#fff;border:1.5px solid var(--ink);padding:24px 26px;gap:14px}
.card-h{display:flex;align-items:baseline;justify-content:space-between;gap:12px;flex-wrap:wrap;margin-bottom:2px}
.card-h h3{font:700 22px var(--f-head);letter-spacing:-.015em;margin:0}
.card-h .n{font:600 12px var(--f-mono);color:var(--orange);margin-right:10px;letter-spacing:.08em}
.field-lab{font:500 11px var(--f-mono);letter-spacing:.14em;text-transform:uppercase;color:var(--muted);margin:8px 0 6px}
.st-key-w_domain [role="radiogroup"],.st-key-w_level [role="radiogroup"]{display:flex;flex-wrap:wrap;gap:10px}
.st-key-w_domain label[data-baseweb="radio"],.st-key-w_level label[data-baseweb="radio"]{
  position:relative;margin:0;padding:11px 18px;background:#fff;border:1.5px solid var(--ink);cursor:pointer;
  transition:transform 180ms var(--ease),box-shadow 180ms var(--ease),background-color 180ms}
.st-key-w_domain label[data-baseweb="radio"]>div:first-child,.st-key-w_level label[data-baseweb="radio"]>div:first-child,
.st-key-w_domain label[data-baseweb="radio"]>span:first-child,.st-key-w_level label[data-baseweb="radio"]>span:first-child{display:none}
.st-key-w_domain label[data-baseweb="radio"] p,.st-key-w_level label[data-baseweb="radio"] p{font:600 14px var(--f-head);margin:0;color:var(--ink);transition:color 160ms}
.st-key-w_domain label[data-baseweb="radio"]:hover,.st-key-w_level label[data-baseweb="radio"]:hover{transform:translate(-2px,-2px);box-shadow:3px 3px 0 var(--ink)}
.st-key-w_domain label[data-baseweb="radio"]:active,.st-key-w_level label[data-baseweb="radio"]:active{transform:translate(1px,1px);box-shadow:0 0 0 var(--ink)}
.st-key-w_domain label[data-baseweb="radio"]:has(input:checked),.st-key-w_level label[data-baseweb="radio"]:has(input:checked){
  background:var(--ink);box-shadow:4px 4px 0 var(--orange);animation:mkPop 380ms var(--spring)}
.st-key-w_domain label[data-baseweb="radio"]:has(input:checked) p,.st-key-w_level label[data-baseweb="radio"]:has(input:checked) p{color:#fff}
.st-key-w_domain label[data-baseweb="radio"]>div:last-child,.st-key-w_level label[data-baseweb="radio"]>div:last-child{margin:0!important;padding:0!important}
.st-key-w_domain label[data-baseweb="radio"] input,.st-key-w_level label[data-baseweb="radio"] input{position:absolute;opacity:0;pointer-events:none}
.brief{border:1.5px solid var(--ink);background:var(--paper);padding:16px 18px;display:grid;gap:6px;animation:mkRise 360ms var(--ease) backwards}
.brief .t{font:700 18px var(--f-head)} .brief .d{font:400 15px/1.55 var(--f-body);color:#333}
.brief .lab{color:var(--orange)}
.st-key-w_prompt [data-baseweb="textarea"],.st-key-w_prompt [data-baseweb="base-input"]{
  border:2px solid var(--ink)!important;border-radius:0!important;background:#fff!important;transition:box-shadow 200ms var(--ease),transform 200ms var(--ease)}
.st-key-w_prompt [data-baseweb="textarea"]:focus-within{box-shadow:6px 6px 0 var(--orange);transform:translate(-2px,-2px)}
.st-key-w_prompt textarea{font:400 14.5px/1.7 var(--f-mono)!important;color:var(--ink)!important;background:#fff!important;padding:16px!important}
.st-key-w_prompt textarea::placeholder{color:#9a9a93}
.st-key-w_prompt [data-testid="InputInstructions"]{display:none}
.ed-meta{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;font:500 12px var(--f-mono);letter-spacing:.06em;color:var(--muted)}
.ed-meta b{color:var(--ink);font-variant-numeric:tabular-nums;font-weight:600;display:inline-block}
.ed-meta b.bump{animation:mkBump 260ms var(--ease)}
.ed-meta .sep{margin:0 10px;color:var(--grid)}
.tagrow{display:flex;gap:8px;flex-wrap:wrap}
.tag-b{font:600 11px var(--f-mono);letter-spacing:.08em;text-transform:uppercase;border:1.5px solid var(--ink);padding:4px 10px;background:#fff;animation:mkPop 380ms var(--spring) backwards}
.tag-b.o{background:var(--orange)}
.notice{border:1.5px solid var(--ink);background:#fff;padding:14px 18px;font:500 14px var(--f-body);display:flex;gap:12px;align-items:flex-start;border-left:8px solid var(--orange);animation:mkSlide 380ms var(--ease) backwards}
.notice.err{background:#fff4ef}
.notice b{font:600 12px var(--f-mono);letter-spacing:.1em;text-transform:uppercase;display:block;margin-bottom:4px}
.check{display:grid;gap:0}
.check .it{padding:13px 0;border-bottom:1px solid var(--grid);transition:transform 220ms var(--ease),padding-left 220ms var(--ease)}
.check .it:hover{transform:translateX(5px)}
.check .it:last-child{border-bottom:0}
.check .it b{font:700 16px var(--f-head);display:block}
.check .it span{font:400 13px/1.5 var(--f-body);color:#4a4a4a}
.formula-box{margin-top:14px;font:400 12px/1.6 var(--f-mono);background:var(--ink);color:#d8d8d2;padding:14px 16px}
.formula-box b{color:var(--orange);font-weight:500}

/* ---------- history / library / settings ---------- */
.hrow{display:grid;grid-template-columns:70px 1.1fr 2fr 90px;gap:18px;align-items:center}
.hrow .no{font:700 26px var(--f-mono);letter-spacing:-.04em}
.hrow .dm{font:700 15px var(--f-head)} .hrow .lv{font:500 11px var(--f-mono);letter-spacing:.1em;text-transform:uppercase;color:var(--muted);display:block;margin-top:3px}
.hrow .pr{font:400 13.5px/1.5 var(--f-body);color:#444;overflow:hidden;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical}
.hrow .sc{font:700 28px var(--f-head);text-align:right;font-variant-numeric:tabular-nums}
.hrow .sc small{display:block;font:500 10px var(--f-mono);letter-spacing:.1em;color:var(--muted)}
[class*="st-key-hist_row_"],[class*="st-key-lib_c_"],[class*="st-key-lib_p_"]{background:#fff;border:1.5px solid var(--ink);padding:16px 20px;
  transition:transform 220ms var(--ease),box-shadow 220ms var(--ease);gap:12px;animation:mkRise 420ms var(--ease) backwards}
[class*="st-key-hist_row_"]:hover,[class*="st-key-lib_c_"]:hover,[class*="st-key-lib_p_"]:hover{transform:translate(-3px,-3px);box-shadow:6px 6px 0 var(--ink)}
[class*="st-key-hist_row_"] [data-testid="stButton"]{margin-top:10px}
.lc .lab{color:var(--orange)} .lc .t{font:700 20px var(--f-head);margin:6px 0 4px} .lc .d{font:400 14px/1.55 var(--f-body);color:#444}
.lib-dom{font:700 26px var(--f-head);letter-spacing:-.02em;margin:26px 0 2px;display:flex;align-items:center;gap:14px}
.lib-dom::after{content:"";flex:1;height:2px;background:var(--ink)}
.lp-txt{font:400 13px/1.65 var(--f-mono);color:#222;white-space:pre-wrap;max-height:150px;overflow:auto;background:var(--paper);border:1.5px solid var(--ink);padding:12px 14px}
.kv{display:grid;grid-template-columns:200px 1fr;border:1.5px solid var(--ink);background:#fff}
.kv>div{padding:13px 18px;border-bottom:1px solid var(--grid);font:400 14px/1.5 var(--f-body)}
.kv>div:nth-child(odd){font:500 11px var(--f-mono);letter-spacing:.12em;text-transform:uppercase;color:var(--muted);background:var(--paper);display:flex;align-items:center}
.kv>div:nth-last-child(-n+2){border-bottom:0}
.empty{background:#fff;border:1.5px dashed var(--ink);padding:44px 28px;text-align:left;transition:transform 240ms var(--ease),box-shadow 240ms var(--ease)}
.empty:hover{transform:translate(-3px,-3px);box-shadow:6px 6px 0 var(--orange);border-style:solid}
.empty h3{font:700 28px var(--f-head);letter-spacing:-.02em;margin:0 0 8px}
.empty p{font:400 15px/1.6 var(--f-body);color:#444;margin:0;max-width:56ch}
.foot{margin-top:40px;padding-top:14px;border-top:1.5px solid var(--ink);font:500 11px var(--f-mono);letter-spacing:.1em;text-transform:uppercase;color:var(--muted)}

/* ---------- loading overlay ---------- */
.ld{position:fixed;inset:0;z-index:2000;background:rgba(245,244,239,.94);display:grid;place-items:center;padding:24px;animation:fadeIn 220ms linear both;
  background-image:linear-gradient(rgba(218,217,210,.9) 1px,transparent 1px),linear-gradient(90deg,rgba(218,217,210,.9) 1px,transparent 1px);background-size:40px 40px}
.ld-box{width:min(560px,100%);background:#fff;border:2px solid var(--ink);box-shadow:10px 10px 0 var(--ink);animation:mkRise 420ms var(--ease) backwards}
.ld-top{display:flex;justify-content:space-between;align-items:center;background:var(--ink);color:#fff;padding:14px 20px;font:600 12px var(--f-mono);letter-spacing:.14em}
.ld-dot{width:10px;height:10px;background:var(--orange);animation:blink 1s steps(2,jump-none) infinite}
.ld-steps{list-style:none;margin:0;padding:10px 20px}
.ld-steps li{display:flex;align-items:center;gap:16px;padding:13px 0;border-bottom:1px solid var(--grid);font:600 14px var(--f-mono);letter-spacing:.08em;color:#9a9a93}
.ld-steps li:last-child{border-bottom:0}
.ld-steps .ic{position:relative;flex:none;width:22px;height:22px}
.ld-steps .ic i{position:absolute;inset:0;border:1.5px solid var(--ink);display:grid;place-items:center;font-style:normal;font-size:12px;font-weight:700}
.ld-steps .i-w{opacity:1;animation:mkHide .01s linear forwards}
.ld-steps .i-a{opacity:0;background:var(--orange);animation:mkShow .01s linear forwards}
.ld-steps .i-d{opacity:0;background:var(--green);animation:mkShow .01s linear forwards}
.ld-steps .tx{animation:mkInk .01s linear forwards}
.ld-bar{height:8px;border-top:1.5px solid var(--ink);background:var(--paper)}
.ld-bar i{display:block;height:100%;background:var(--orange);width:8%;animation:ldBar 14s cubic-bezier(.1,.6,.2,1) forwards}
.ld-note{margin:0;padding:12px 20px;font:400 12px/1.5 var(--f-mono);color:var(--muted);border-top:1.5px solid var(--ink)}

/* ---------- reveal system: .mk-rv waits (paused) until the helper adds .mk-in ---------- */
.mk-rv{animation:mkRise 560ms var(--ease) var(--d,0ms) backwards}
.mk-rv.l{animation-name:mkSlide}
html[data-mkjs] .mk-rv:not(.mk-in),html[data-mkjs] .mk-rv:not(.mk-in) *,
html[data-mkjs] .mk-rv:not(.mk-in)::before,html[data-mkjs] .mk-rv:not(.mk-in)::after{animation-play-state:paused!important}

/* ---------- keyframes (fill-mode is "backwards" on purpose: "both" pins the end state and kills :hover transforms) ---------- */
@keyframes mkPage{from{opacity:0;transform:translateY(12px)}to{opacity:1;transform:none}}
@keyframes mkRise{from{opacity:0;transform:translateY(18px)}to{opacity:1;transform:none}}
@keyframes mkSlide{from{opacity:0;transform:translateX(-14px)}to{opacity:1;transform:none}}
@keyframes mkBar{from{transform:scaleX(0)}to{transform:scaleX(1)}}
@keyframes mkWipe{from{clip-path:inset(0 100% 0 0)}to{clip-path:inset(0 0 0 0)}}
@keyframes mkSlash{from{opacity:0;transform:translateY(-.5em) rotate(-24deg)}to{opacity:1;transform:none}}
@keyframes mkPop{0%{transform:scale(.9)}55%{transform:scale(1.07)}100%{transform:scale(1)}}
@keyframes mkBump{0%{transform:translateY(0)}40%{transform:translateY(-3px);color:var(--orange)}100%{transform:translateY(0)}}
@keyframes mkShine{from{left:-40px}to{left:calc(100% + 10px)}}
@keyframes mkRip{from{transform:scale(0);opacity:.9}to{transform:scale(28);opacity:0}}
@keyframes mkFloat{from{transform:translate3d(0,-9px,0) rotate(-2.5deg)}to{transform:translate3d(0,9px,0) rotate(2.5deg)}}
@keyframes mkFlash{0%,100%{outline:0 solid rgba(255,100,40,0)}30%{outline:6px solid rgba(255,100,40,.55)}}
@keyframes fadeIn{from{opacity:0}to{opacity:1}}
@keyframes blink{50%{opacity:.2}}
@keyframes mkShow{from{opacity:0}to{opacity:1}}
@keyframes mkHide{from{opacity:1}to{opacity:0}}
@keyframes mkInk{from{color:#9a9a93}to{color:#171717}}
@keyframes ldBar{from{width:8%}to{width:94%}}

/* ---------- responsive ---------- */
@media (max-width:1100px){.cards{grid-template-columns:1fr 1fr}.cards .c-score{grid-column:1/-1}}
@media (max-width:820px){
  :root{--sb-w:64px;--lab-o:0;--lab-x:-10px}
  html.mk-collapsed{--sb-w:64px}
  /* Streamlit makes stMain position:absolute on phones, which ignores the container padding */
  [data-testid="stMain"]{left:var(--sb-w)!important;right:0!important;width:auto!important}
  .st-key-nav .sb-toggle{display:none!important}
  .logo{padding:0 14px}
  [data-testid="stMainBlockContainer"],.block-container{padding:84px 18px 56px!important}
  .st-key-topbar{padding:0 16px}.chips .chip:first-child{max-width:46vw}
  .pg-title{font-size:clamp(30px,10vw,44px)}
  .pg-sub{font-size:16px}
  .cards,.two{grid-template-columns:1fr}
  .cards .card{min-height:0}
  .hrow{grid-template-columns:50px 1fr 70px}.hrow .pr{display:none}
  .kv{grid-template-columns:1fr}
  .sec-head h2{font-size:24px}
  .st-key-nav button p{display:none}
  .st-key-nav button{padding-left:21px!important}
  .opt-f{flex-wrap:wrap}
  .bar-tip{display:none}
}
@media (max-width:560px){
  .chips .chip:last-child{display:none}
  .crumbs{letter-spacing:.06em;font-size:11px}
  .card{padding:18px}
  .ring-wrap{width:150px;height:150px}
  .score-num{font-size:50px}
  .c-att .big{font-size:60px}
  .st-key-cfg_card,.st-key-edit_card{padding:18px}
  .st-key-bars_card,.st-key-radar_card{padding:16px 16px 10px}
}
@media (hover:none){
  .card.hov:hover,.panel:hover,.rec:hover,.acc details:hover,.miss .m:hover,.empty:hover{transform:none;box-shadow:none}
}
"""


CONTENT_BTN = ':where([class*="st-key-pg_"]) :where(.stButton,.stDownloadButton) button'


def theme_css(active_page, reduce_motion, empty_prompt):
    """Static CSS + the small dynamic part (active nav item, leaving-page rules)."""
    keys = [k for k, _, _ in PAGES]
    idx = keys.index(active_page) if active_page in keys else 0
    dyn = f".st-key-nav{{--mk-y:{NAV_Y0 + idx * NAV_STEP}px}}"
    dyn += (
        f".st-key-nav_{active_page} button{{color:#fff!important}}"
        f".st-key-nav_{active_page} button::before{{background-image:var(--ic-o)}}"
    )
    for key in keys:
        dyn += (
            f'html[data-mk-leave="pg_{key}"] .st-key-pg_{key}'
            "{opacity:0;transform:translateY(-10px);transition:opacity 150ms ease,transform 180ms ease}"
        )
    if empty_prompt and active_page == "analyze":
        dyn += ".st-key-analyze button{background:var(--grid)!important;color:#6b6b66!important;box-shadow:4px 4px 0 #9b9b94!important}"
    reduce = REDUCE_RULES if reduce_motion else f"@media (prefers-reduced-motion:reduce){{{REDUCE_RULES}}}"
    css = (
        BASE_CSS.replace("__CB__", CONTENT_BTN)
        .replace("__NAV_ICONS__", nav_icon_css())
        .replace("__ICON_CHEV_N__", _svg_img(CHEVRON_ICON, ICON_GREY))
        .replace("__ICON_CHEV_O__", _svg_img(CHEVRON_ICON, ICON_ORANGE))
    )
    return f"<style>{FONT_IMPORT}{minify_css(css)}{dyn}{reduce}</style>"


# ==================================================
# PARENT-PAGE HELPER (progressive enhancement, no secrets)
#   - IntersectionObserver reveal (adds .in when an .anim/.rv element is visible)
#   - live character / word counter for the prompt editor
#   - marks an empty editor so the Analyze button looks inactive
# If it cannot run, every animation simply plays on load.
# ==================================================

HELPER_FN = r"""function(window){
  var document = window.document;
  var root = document.documentElement;
  var VERSION = 4;
  if (window.__mkStudio && window.__mkStudio.version === VERSION) { return; }
  if (window.__mkStudio && window.__mkStudio.destroy) { try { window.__mkStudio.destroy(); } catch (e0) {} }

  var cleanups = [];
  function on(target, type, fn, opts) {
    target.addEventListener(type, fn, opts);
    cleanups.push(function () { target.removeEventListener(type, fn, opts); });
  }
  function qs(sel, ctx) { return (ctx || document).querySelector(sel); }
  function qsa(sel, ctx) { return Array.prototype.slice.call((ctx || document).querySelectorAll(sel)); }
  function clamp(v, a, b) { return Math.max(a, Math.min(b, v)); }
  function easeOut(t) { return 1 - Math.pow(1 - t, 3); }
  var raf = window.requestAnimationFrame.bind(window);

  /* ---------------------------------------------------------------- motion preference */
  var mqReduce = window.matchMedia ? window.matchMedia('(prefers-reduced-motion: reduce)') : { matches: false };
  var mqNarrow = window.matchMedia ? window.matchMedia('(max-width: 820px)') : { matches: false };
  var appReduce = false;
  function reduced() { return !!mqReduce.matches || appReduce; }
  function applyReduce() {
    root.setAttribute('data-mk-reduce', reduced() ? '1' : '0');
    if (bg) { bg.sync(); }
  }
  if (mqReduce.addEventListener) { mqReduce.addEventListener('change', applyReduce); }
  cleanups.push(function () { if (mqReduce.removeEventListener) { mqReduce.removeEventListener('change', applyReduce); } });

  /* ---------------------------------------------------------------- server state (page, reduce-motion) */
  var page = '';
  function readState() {
    var st = qs('#mk-state');
    if (!st) { return; }
    page = st.getAttribute('data-page') || page;
    var r = st.getAttribute('data-reduce') === '1';
    if (r !== appReduce) { appReduce = r; applyReduce(); }
    root.setAttribute('data-mk-page', page);
  }

  /* ---------------------------------------------------------------- scroll container */
  function scroller() { return qs('[data-testid="stMain"]') || document.scrollingElement || root; }

  /* ================================================================ BACKGROUND
     Canvas draws the page grid (40px, same colour as before). Near the pointer the
     grid bends away, intersections swell and glow orange, visited cells leave a short
     fading trail and a soft spotlight follows with eased lag. Parallax shapes drift
     on different depths. The loop only runs while something is moving. */
  var bg = null;
  function initBackground() {
    if (qs('#mk-bg')) { return null; }
    var cv = document.createElement('canvas');
    cv.id = 'mk-bg'; cv.setAttribute('aria-hidden', 'true');
    var ctx = cv.getContext ? cv.getContext('2d') : null;
    if (!ctx) { return null; }
    var sh = document.createElement('div');
    sh.id = 'mk-shapes'; sh.setAttribute('aria-hidden', 'true');
    var shapes = [
      ['.30', '84%', '6%',  'sq',    '17s', '0s'],
      ['.55', '90%', '46%', 'fill',  '13s', '-4s'],
      ['.85', '70%', '78%', 'ring',  '19s', '-7s'],
      ['.45', '4%',  '60%', 'cross', '15s', '-2s'],
      ['.70', '47%', '4%',  'hatch', '21s', '-9s'],
      ['.25', '12%', '84%', 'sq s',  '18s', '-5s'],
      ['.95', '36%', '90%', 'dots',  '16s', '-11s'],
      ['.60', '60%', '24%', 'cross', '14s', '-6s']
    ];
    sh.innerHTML = shapes.map(function (s) {
      return '<div class="mk-sh" data-d="' + s[0] + '" style="left:' + s[1] + ';top:' + s[2] + '"><i class="' + s[3] +
             '" style="--fd:' + s[4] + ';--fl:' + s[5] + '"></i></div>';
    }).join('');
    document.body.insertBefore(sh, document.body.firstChild);
    document.body.insertBefore(cv, document.body.firstChild);
    var nodes = qsa('.mk-sh', sh);

    var CELL = 40, R = 230, AMP = 15, SPOT = 300, STEP = 10;
    var W = 0, H = 0, dpr = 1, cols = 0, rows = 0, trail = null;
    var tx = -9999, ty = -9999, mx = -9999, my = -9999;
    var tp = 0, pres = 0, tpx = 0, tpy = 0, px = 0, py = 0;
    var scrollT = 0, scrollV = 0;
    var lastMove = 0, last = 0, loop = 0, slow = 0, lite = false, enabled = true, guarded = false;

    function resize() {
      W = window.innerWidth; H = window.innerHeight;
      dpr = Math.min(window.devicePixelRatio || 1, 2);
      cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr);
      cols = Math.ceil(W / CELL) + 3; rows = Math.ceil(H / CELL) + 3;
      trail = new Float32Array(cols * rows);
      draw();
    }
    function disp(x, y, out) {
      var dx = x - mx, dy = y - my, d2 = dx * dx + dy * dy;
      if (d2 >= R * R || pres < 0.01) { out[0] = 0; out[1] = 0; return 0; }
      var d = Math.sqrt(d2) || 1, t = 1 - d / R, s = t * t * AMP * pres;
      out[0] = dx / d * s; out[1] = dy / d * s;
      return t;
    }
    var o = [0, 0];

    function draw() {
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.clearRect(0, 0, W, H);
      var ox = -px * 5, oy = -py * 5;
      var on_ = enabled && !guarded && pres > 0.01;
      var i, j, x, y, t, step = lite ? 18 : STEP;

      /* 1. cells the pointer has visited (short fading trail) */
      if (on_ && !lite) {
        for (j = 0; j < rows; j++) {
          for (i = 0; i < cols; i++) {
            var v = trail[j * cols + i];
            if (v > 0.03) {
              ctx.fillStyle = 'rgba(255,100,40,' + (v * 0.13).toFixed(3) + ')';
              ctx.fillRect(i * CELL + ox + 1, j * CELL + oy + 1, CELL - 1, CELL - 1);
            }
          }
        }
      }
      /* 2. spotlight */
      if (on_) {
        var g = ctx.createRadialGradient(mx, my, 0, mx, my, SPOT);
        g.addColorStop(0, 'rgba(255,100,40,' + (0.12 * pres).toFixed(3) + ')');
        g.addColorStop(1, 'rgba(255,100,40,0)');
        ctx.fillStyle = g;
        ctx.fillRect(mx - SPOT, my - SPOT, SPOT * 2, SPOT * 2);
      }
      /* 3. base grid lines (bent near the pointer) */
      ctx.lineWidth = 1;
      ctx.strokeStyle = 'rgba(218,217,210,.85)';
      ctx.beginPath();
      var zone = new Path2D();
      var half, y0, y1, x0, x1, lx, ly;
      for (i = -1; i < cols; i++) {
        x = i * CELL + ox + 0.5;
        if (!on_ || Math.abs(x - mx) >= R) { ctx.moveTo(x, 0); ctx.lineTo(x, H); continue; }
        half = Math.sqrt(R * R - (x - mx) * (x - mx));
        y0 = Math.max(0, my - half); y1 = Math.min(H, my + half);
        ctx.moveTo(x, 0); if (y0 > 0) { ctx.lineTo(x, y0); }
        disp(x, y0, o); ctx.lineTo(x + o[0], y0 + o[1]); zone.moveTo(x + o[0], y0 + o[1]);
        for (y = y0 + step; y < y1; y += step) { disp(x, y, o); lx = x + o[0]; ly = y + o[1]; ctx.lineTo(lx, ly); zone.lineTo(lx, ly); }
        disp(x, y1, o); ctx.lineTo(x + o[0], y1 + o[1]); zone.lineTo(x + o[0], y1 + o[1]);
        if (y1 < H) { ctx.lineTo(x, y1); ctx.lineTo(x, H); }
      }
      for (j = -1; j < rows; j++) {
        y = j * CELL + oy + 0.5;
        if (!on_ || Math.abs(y - my) >= R) { ctx.moveTo(0, y); ctx.lineTo(W, y); continue; }
        half = Math.sqrt(R * R - (y - my) * (y - my));
        x0 = Math.max(0, mx - half); x1 = Math.min(W, mx + half);
        ctx.moveTo(0, y); if (x0 > 0) { ctx.lineTo(x0, y); }
        disp(x0, y, o); ctx.lineTo(x0 + o[0], y + o[1]); zone.moveTo(x0 + o[0], y + o[1]);
        for (x = x0 + step; x < x1; x += step) { disp(x, y, o); lx = x + o[0]; ly = y + o[1]; ctx.lineTo(lx, ly); zone.lineTo(lx, ly); }
        disp(x1, y, o); ctx.lineTo(x1 + o[0], y + o[1]); zone.lineTo(x1 + o[0], y + o[1]);
        if (x1 < W) { ctx.lineTo(x1, y); ctx.lineTo(W, y); }
      }
      ctx.stroke();
      /* 4. orange glow on the bent part of the lines: one stroke with a radial gradient */
      var gg;
      if (on_) {
        gg = ctx.createRadialGradient(mx, my, 0, mx, my, R);
        gg.addColorStop(0, 'rgba(255,100,40,' + (0.85 * pres).toFixed(3) + ')');
        gg.addColorStop(1, 'rgba(255,100,40,0)');
        ctx.strokeStyle = gg; ctx.lineWidth = 1.25; ctx.stroke(zone);
      }
      /* 5. intersections: small squares, swelling and glowing orange near the pointer */
      ctx.beginPath();
      var big = new Path2D();
      for (j = -1; j < rows; j++) {
        for (i = -1; i < cols; i++) {
          x = i * CELL + ox + 0.5; y = j * CELL + oy + 0.5;
          t = on_ ? disp(x, y, o) : 0;
          ctx.rect(x + o[0] - 1, y + o[1] - 1, 2, 2);
          if (t > 0.04) { var sz = 2 + 3.4 * t; big.rect(x + o[0] - sz / 2, y + o[1] - sz / 2, sz, sz); }
        }
      }
      ctx.fillStyle = 'rgba(23,23,23,.17)'; ctx.fill();
      if (on_) {
        gg = ctx.createRadialGradient(mx, my, 0, mx, my, R);
        gg.addColorStop(0, 'rgba(255,100,40,' + pres.toFixed(3) + ')');
        gg.addColorStop(1, 'rgba(255,100,40,0)');
        ctx.fillStyle = gg; ctx.fill(big);
      }
    }

    function shapesUpdate() {
      var sOff = Math.tanh(scrollV / 900);
      for (var n = 0; n < nodes.length; n++) {
        var d = +nodes[n].getAttribute('data-d') || .5;
        if (!enabled) { nodes[n].style.transform = ''; continue; }
        nodes[n].style.transform = 'translate3d(' + (-px * d * 34).toFixed(2) + 'px,' + (-py * d * 26 - sOff * d * 90).toFixed(2) + 'px,0)';
      }
    }

    function frame(now) {
      var dt = Math.min(64, now - (last || now)); last = now;
      /* performance guard: lighter drawing first, then switch the effect off for the session */
      if (dt > 45) { slow++; } else if (slow > 0) { slow -= 2; if (slow < 0) { slow = 0; } }
      if (slow > 6 && !lite) { lite = true; }
      if (slow > 14 && !window.__mkNoGuard) {
        guarded = true; root.setAttribute('data-mk-perf', 'off');
        tp = 0; pres = 0; px = 0; py = 0; scrollV = 0; if (trail) { trail.fill(0); }
        draw(); shapesUpdate(); loop = 0; last = 0; return;
      }
      var kc = 1 - Math.exp(-dt / 95), kp = 1 - Math.exp(-dt / 330), kv = 1 - Math.exp(-dt / 170);
      mx += (tx - mx) * kc; my += (ty - my) * kc;
      pres += (tp - pres) * kv;
      px += (tpx - px) * kp; py += (tpy - py) * kp;
      scrollV += (scrollT - scrollV) * kp;

      /* trail: mark the cell under the (eased) pointer, interpolating so fast moves leave no gaps */
      var live = false;
      if (pres > 0.05 && enabled) {
        var steps = 1, dxs = mx - (frame.lx === undefined ? mx : frame.lx), dys = my - (frame.ly === undefined ? my : frame.ly);
        steps = Math.max(1, Math.ceil(Math.sqrt(dxs * dxs + dys * dys) / 18));
        for (var s = 1; s <= steps; s++) {
          var cx = Math.floor(((frame.lx === undefined ? mx : frame.lx) + dxs * s / steps - (-px * 5)) / CELL);
          var cy = Math.floor(((frame.ly === undefined ? my : frame.ly) + dys * s / steps - (-py * 5)) / CELL);
          if (cx >= 0 && cy >= 0 && cx < cols && cy < rows) { trail[cy * cols + cx] = 1; }
        }
      }
      frame.lx = mx; frame.ly = my;
      var decay = Math.pow(0.03, dt / 1000), maxv = 0;
      for (var q = 0; q < trail.length; q++) {
        if (trail[q] > 0) { trail[q] *= decay; if (trail[q] < 0.02) { trail[q] = 0; } else if (trail[q] > maxv) { maxv = trail[q]; } }
      }
      draw(); shapesUpdate();

      live = Math.abs(tx - mx) > 0.4 || Math.abs(ty - my) > 0.4 || Math.abs(tp - pres) > 0.01 ||
             Math.abs(tpx - px) > 0.002 || Math.abs(tpy - py) > 0.002 || Math.abs(scrollT - scrollV) > 0.5 || maxv > 0.02;
      if (live && !document.hidden) { loop = raf(frame); } else { loop = 0; last = 0; frame.lx = undefined; }
    }
    function wake() { if (!loop && enabled && !guarded && !document.hidden) { last = 0; loop = raf(frame); } }

    function onMove(e) {
      if (!enabled || e.pointerType === 'touch') { return; }
      if (pres < 0.03) { mx = e.clientX; my = e.clientY; }
      tx = e.clientX; ty = e.clientY; tp = 1; lastMove = performance.now();
      tpx = clamp((e.clientX / W - 0.5) * 2, -1, 1); tpy = clamp((e.clientY / H - 0.5) * 2, -1, 1);
      wake();
    }
    function onLeave() { tp = 0; wake(); }
    function onScroll(e) {
      var el = e.target;
      if (!el || el.nodeType !== 1 || !el.matches || !el.matches('[data-testid="stMain"]')) { return; }
      scrollT = el.scrollTop; wake();
    }
    var tmr = 0;
    function onResize() { clearTimeout(tmr); tmr = setTimeout(resize, 120); }

    on(window, 'pointermove', onMove, { passive: true });
    on(document.documentElement, 'mouseleave', onLeave);
    on(window, 'blur', onLeave);
    on(document, 'scroll', onScroll, true);
    on(window, 'resize', onResize);
    on(document, 'visibilitychange', function () { if (!document.hidden) { wake(); } });

    var api = {
      sync: function () {
        var was = enabled;
        enabled = !reduced() && !guarded;
        if (!enabled) { tp = 0; pres = 0; px = 0; py = 0; scrollV = 0; if (trail) { trail.fill(0); } draw(); shapesUpdate(); }
        else if (!was) { wake(); }
      },
      destroy: function () {
        if (loop) { window.cancelAnimationFrame(loop); loop = 0; }
        if (cv.parentNode) { cv.parentNode.removeChild(cv); }
        if (sh.parentNode) { sh.parentNode.removeChild(sh); }
        root.classList.remove('mk-bg');
      }
    };
    enabled = !reduced();
    resize(); shapesUpdate();
    root.classList.add('mk-bg');
    return api;
  }

  /* ================================================================ REVEAL + COUNTERS + RINGS */
  var io = null;
  if ('IntersectionObserver' in window) {
    io = new window.IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        if (!en.isIntersecting) { return; }
        var el = en.target;
        io.unobserve(el);
        el.classList.add('mk-in');
        if (el.hasAttribute('data-count') || el.hasAttribute('data-ring')) { runCounter(el); }
      });
    }, { threshold: 0.01, rootMargin: '0px 0px -4% 0px' });
  }
  cleanups.push(function () { if (io) { io.disconnect(); } });

  function setText(el, s) {
    if (el.firstChild && el.firstChild.nodeType === 3) { el.firstChild.nodeValue = s; } else { el.textContent = s; }
  }
  function pad(n, w) { var s = String(n); while (s.length < w) { s = '0' + s; } return s; }
  function fmtCount(el, v) {
    var dec = +el.getAttribute('data-dec') || 0, w = +el.getAttribute('data-pad') || 0;
    var s = dec ? v.toFixed(dec) : String(Math.round(v));
    return w ? pad(s, w) : s;
  }
  function prepareCounter(el) {
    el.setAttribute('data-mk-c', '1');
    if (el.hasAttribute('data-count') && !reduced()) { setText(el, fmtCount(el, 0)); }
    if (io) { io.observe(el); } else { el.classList.add('mk-in'); finishCounter(el); }
  }
  function finishCounter(el) {
    if (el.hasAttribute('data-count')) { setText(el, fmtCount(el, parseFloat(el.getAttribute('data-count')) || 0)); }
    if (el.hasAttribute('data-ring')) { el.style.removeProperty('stroke-dashoffset'); }
    el.classList.add('mk-done');
  }
  function runCounter(el) {
    if (reduced()) { finishCounter(el); return; }
    var dur = +el.getAttribute('data-dur') || 1100, delay = +el.getAttribute('data-delay') || 0;
    var isRing = el.hasAttribute('data-ring');
    var target = parseFloat(el.getAttribute(isRing ? 'data-ring' : 'data-count')) || 0;
    var circ = parseFloat(el.getAttribute('data-circ')) || 0;
    var maxv = parseFloat(el.getAttribute('data-max')) || 100;
    var t0 = null;
    setTimeout(function () {
      function step(ts) {
        if (!el.isConnected) { return; }
        if (t0 === null) { t0 = ts; }
        var p = clamp((ts - t0) / dur, 0, 1), k = easeOut(p);
        if (isRing) { el.style.strokeDashoffset = (circ * (1 - clamp(target / maxv, 0, 1) * k)).toFixed(2); }
        else { setText(el, fmtCount(el, target * k)); }
        if (p < 1) { raf(step); } else { finishCounter(el); }
      }
      raf(step);
    }, delay);
  }
  function scanReveal() {
    qsa('.mk-rv:not(.mk-in):not([data-mk-o]), .sec-head:not(.mk-in):not([data-mk-o])').forEach(function (el) {
      el.setAttribute('data-mk-o', '1');
      if (io) { io.observe(el); } else { el.classList.add('mk-in'); }
    });
    qsa('[data-count]:not([data-mk-c]), [data-ring]:not([data-mk-c])').forEach(prepareCounter);
  }

  /* ================================================================ SIDEBAR */
  var tipEl = null;
  function ensureTip() {
    if (tipEl) { return tipEl; }
    tipEl = document.createElement('div'); tipEl.id = 'mk-tip'; tipEl.setAttribute('role', 'tooltip');
    document.body.appendChild(tipEl); return tipEl;
  }
  function railMode() { return root.classList.contains('mk-collapsed') || mqNarrow.matches; }
  function showTip(btn) {
    if (!railMode()) { return; }
    var label = btn.getAttribute('data-label') || (btn.querySelector('p') ? btn.querySelector('p').textContent : '');
    if (!label) { return; }
    var r = btn.getBoundingClientRect(), t = ensureTip();
    t.textContent = label; t.style.left = (r.right + 10) + 'px'; t.style.top = (r.top + r.height / 2) + 'px';
    t.classList.add('on');
  }
  function hideTip() { if (tipEl) { tipEl.classList.remove('on'); } }
  function syncToggle() {
    var c = root.classList.contains('mk-collapsed');
    qsa('[data-mk-toggle]').forEach(function (b) {
      b.setAttribute('aria-expanded', c ? 'false' : 'true');
      b.setAttribute('aria-label', c ? 'Expand sidebar' : 'Collapse sidebar');
      b.setAttribute('data-label', c ? 'Expand' : 'Collapse');
    });
  }
  function setCollapsed(c) {
    root.classList.toggle('mk-collapsed', c);
    try { window.localStorage.setItem('mk_sb', c ? '1' : '0'); } catch (e1) {}
    syncToggle();
    hideTip();
    setTimeout(syncNav, 380);
  }
  function syncNav() {
    var nav = qs('.st-key-nav');
    if (!nav || !page) { return; }
    var holder = qs('.st-key-nav_' + page, nav);
    if (!holder) { return; }
    var y = holder.getBoundingClientRect().top - nav.getBoundingClientRect().top;
    var h = holder.getBoundingClientRect().height;
    nav.style.setProperty('--mk-y', y.toFixed(1) + 'px');
    if (h) { nav.style.setProperty('--mk-h', h.toFixed(1) + 'px'); }
  }
  function initSidebar() {
    var saved = null;
    try { saved = window.localStorage.getItem('mk_sb'); } catch (e2) {}
    root.classList.add('mk-boot');
    if (saved === '1') { root.classList.add('mk-collapsed'); }
    raf(function () { raf(function () { root.classList.remove('mk-boot'); }); });
    on(document, 'click', function (e) {
      var t = e.target && e.target.closest ? e.target.closest('[data-mk-toggle]') : null;
      if (t) { setCollapsed(!root.classList.contains('mk-collapsed')); }
    });
    on(document, 'mouseover', function (e) {
      var b = e.target && e.target.closest ? e.target.closest('.st-key-nav button') : null;
      if (b) { showTip(b); }
    });
    on(document, 'mouseout', function (e) {
      var b = e.target && e.target.closest ? e.target.closest('.st-key-nav button') : null;
      if (b) { hideTip(); }
    });
    on(document, 'focusin', function (e) {
      var b = e.target && e.target.closest ? e.target.closest('.st-key-nav button') : null;
      if (b) { showTip(b); }
    });
    on(document, 'focusout', hideTip);
    on(window, 'resize', function () { setTimeout(syncNav, 60); });
    if (document.fonts && document.fonts.ready) { document.fonts.ready.then(syncNav); }
    setCollapsed(root.classList.contains('mk-collapsed'));
  }

  /* ================================================================ SCREEN TRANSITIONS */
  var leaveTimer = 0, leaveFrom = '';
  function pgClass() {
    var el = qs('[class*="st-key-pg_"]');
    if (!el) { return ''; }
    var m = /st-key-(pg_[a-z]+)/.exec(el.className);
    return m ? m[1] : '';
  }
  function endLeave() {
    clearTimeout(leaveTimer); leaveFrom = '';
    root.removeAttribute('data-mk-leave');
  }
  var NAV_RE = /^st-key-(nav_[a-z]+|btn_new|btn_empty_go|btn_hist_go|btn_reuse|hist_open_\d+|lib_use_\S+|lib_load_\S+)$/;
  function onNavClick(e) {
    if (reduced()) { return; }
    var btn = e.target && e.target.closest ? e.target.closest('button') : null;
    if (!btn) { return; }
    var holder = btn.closest('[class*="st-key-"]');
    if (!holder) { return; }
    var hit = null;
    holder.className.split(/\s+/).forEach(function (c) { if (NAV_RE.test(c)) { hit = c; } });
    if (!hit) { return; }
    if (hit.indexOf('st-key-nav_') === 0 && hit === 'st-key-nav_' + page) { return; }
    leaveFrom = pgClass();
    if (!leaveFrom) { return; }
    root.setAttribute('data-mk-leave', leaveFrom);
    clearTimeout(leaveTimer); leaveTimer = setTimeout(endLeave, 4000);
  }
  on(document, 'click', onNavClick, true);

  /* ================================================================ ACCORDION (height animation via WAAPI) */
  function accToggle(d) {
    var willOpen = !d.open;
    if (reduced() || !d.animate) { d.open = willOpen; return; }
    if (d.__mkAnim) { d.__mkAnim.cancel(); d.__mkAnim = null; }
    var startH = d.getBoundingClientRect().height, endH;
    d.style.overflow = 'hidden';
    if (willOpen) {
      d.open = true; d.style.height = 'auto'; endH = d.getBoundingClientRect().height; d.style.height = startH + 'px';
    } else {
      d.open = false; endH = d.getBoundingClientRect().height; d.open = true; d.style.height = startH + 'px';
    }
    var a = d.animate({ height: [startH + 'px', endH + 'px'] }, { duration: 340, easing: 'cubic-bezier(.22,.8,.24,1)' });
    d.__mkAnim = a;
    function fin() {
      d.__mkAnim = null; d.open = willOpen; d.style.height = ''; d.style.overflow = '';
    }
    a.onfinish = fin; a.oncancel = function () { d.style.height = ''; d.style.overflow = ''; };
  }
  on(document, 'click', function (e) {
    var s = e.target && e.target.closest ? e.target.closest('.acc summary') : null;
    if (!s) { return; }
    e.preventDefault();
    accToggle(s.parentNode);
  });

  /* ================================================================ CHART <-> LIST LINKS */
  function radarFrame() {
    var f = qs('.st-key-radar_card iframe');
    return f && f.contentWindow ? f : null;
  }
  function postRadar(i) {
    var f = radarFrame();
    if (f) { try { f.contentWindow.postMessage({ mk: 'hl', i: i }, '*'); } catch (e3) {} }
  }
  function rowOf(el) { return el && el.closest ? el.closest('.bar-row') : null; }
  function setRowHl(i) {
    qsa('.bar-row').forEach(function (r) { r.classList.toggle('hl', +r.getAttribute('data-i') === i); });
  }
  function openCriterion(i) {
    var d = qs('.acc details[data-i="' + i + '"]');
    if (!d) { return; }
    if (!d.open) { accToggle(d); }
    d.scrollIntoView({ behavior: reduced() ? 'auto' : 'smooth', block: 'center' });
    d.classList.remove('mk-flash'); void d.offsetWidth; d.classList.add('mk-flash');
    setTimeout(function () { d.classList.remove('mk-flash'); }, 1400);
  }
  on(document, 'pointerover', function (e) { var r = rowOf(e.target); if (r) { postRadar(+r.getAttribute('data-i')); } });
  on(document, 'pointerout', function (e) { var r = rowOf(e.target); if (r && !r.contains(e.relatedTarget)) { postRadar(-1); } });
  on(document, 'focusin', function (e) { var r = rowOf(e.target); if (r) { postRadar(+r.getAttribute('data-i')); } });
  on(document, 'focusout', function (e) { var r = rowOf(e.target); if (r) { postRadar(-1); } });
  on(document, 'click', function (e) { var r = rowOf(e.target); if (r) { openCriterion(+r.getAttribute('data-i')); } });
  on(document, 'keydown', function (e) {
    if ((e.key === 'Enter' || e.key === ' ') && e.target && e.target.classList && e.target.classList.contains('bar-row')) {
      e.preventDefault(); openCriterion(+e.target.getAttribute('data-i'));
    }
  });
  on(window, 'message', function (e) {
    var f = radarFrame();
    if (!f || e.source !== f.contentWindow || !e.data || !e.data.mk) { return; }
    if (e.data.mk === 'radar-hover') { setRowHl(e.data.i); }
    if (e.data.mk === 'radar-click') { openCriterion(e.data.i); }
  });

  /* ================================================================ MICRO-INTERACTIONS */
  on(document, 'pointerdown', function (e) {
    if (reduced()) { return; }
    var b = e.target && e.target.closest ? e.target.closest('.stApp button') : null;
    if (!b || b.closest('.st-key-nav') || b.disabled) { return; }
    var r = b.getBoundingClientRect();
    b.style.setProperty('--rx', (e.clientX - r.left) + 'px');
    b.style.setProperty('--ry', (e.clientY - r.top) + 'px');
    b.classList.remove('mk-rip'); void b.offsetWidth; b.classList.add('mk-rip');
    setTimeout(function () { b.classList.remove('mk-rip'); }, 650);
  }, true);
  var glowPending = null;
  on(document, 'pointermove', function (e) {
    var c = e.target && e.target.closest ? e.target.closest('.card.hov') : null;
    if (!c) { return; }
    glowPending = { c: c, x: e.clientX, y: e.clientY };
    if (glowPending.raf) { return; }
    glowPending.raf = raf(function () {
      var g = glowPending; glowPending = null;
      if (!g) { return; }
      var r = g.c.getBoundingClientRect();
      g.c.style.setProperty('--mx', (g.x - r.left) + 'px'); g.c.style.setProperty('--my', (g.y - r.top) + 'px');
    });
  }, { passive: true });

  /* scroll progress bar under the header */
  var prog = document.createElement('div');
  prog.id = 'mk-prog'; prog.setAttribute('aria-hidden', 'true');
  document.body.appendChild(prog);
  cleanups.push(function () { if (prog.parentNode) { prog.parentNode.removeChild(prog); } });
  on(document, 'scroll', function (e) {
    var el = e.target;
    if (!el || el.nodeType !== 1 || !el.matches || !el.matches('[data-testid="stMain"]')) { return; }
    var max = el.scrollHeight - el.clientHeight;
    prog.style.transform = 'scaleX(' + (max > 8 ? clamp(el.scrollTop / max, 0, 1) : 0).toFixed(4) + ')';
  }, true);

  /* prompt editor: live counters + "empty" flag for the Analyze button */
  function counters(bump) {
    var ta = qs('.st-key-w_prompt textarea');
    if (!ta) { root.removeAttribute('data-empty'); return; }
    var v = ta.value || '', t = v.trim(), words = t ? t.split(/\s+/).length : 0;
    qsa('.pe-chars').forEach(function (n) { if (n.textContent !== String(v.length)) { n.textContent = v.length; if (bump) { n.classList.remove('bump'); void n.offsetWidth; n.classList.add('bump'); } } });
    qsa('.pe-words').forEach(function (n) { if (n.textContent !== String(words)) { n.textContent = words; } });
    root.setAttribute('data-empty', t ? '0' : '1');
  }
  on(document, 'input', function (e) {
    if (e.target && e.target.matches && e.target.matches('.st-key-w_prompt textarea')) { counters(true); }
  }, true);

  /* ================================================================ MAIN LOOP (mutation driven, debounced) */
  var pending = false, lastPg = '';
  function tick() {
    if (pending) { return; }
    pending = true;
    setTimeout(function () {
      pending = false;
      readState();
      scanReveal();
      counters(false);
      syncNav(); syncToggle();
      var cur = pgClass();
      if (cur && cur !== lastPg) {            /* a new screen mounted: start it at the top */
        if (lastPg) { var sc = scroller(); if (sc && sc.scrollTo) { sc.scrollTo(0, 0); } prog.style.transform = 'scaleX(0)'; }
        lastPg = cur;
      }
      if (leaveFrom && cur && cur !== leaveFrom) { endLeave(); }
    }, 40);
  }
  var mo = new window.MutationObserver(tick);
  mo.observe(document.body, { childList: true, subtree: true });
  cleanups.push(function () { mo.disconnect(); });

  /* ---------------------------------------------------------------- boot */
  try { bg = initBackground(); } catch (e4) { bg = null; }
  initSidebar();
  readState(); applyReduce(); scanReveal(); counters(false); syncNav();
  root.setAttribute('data-mkjs', '1');
  setTimeout(syncNav, 400); setTimeout(syncNav, 1200);

  window.__mkStudio = {
    version: VERSION,
    destroy: function () {
      cleanups.forEach(function (fn) { try { fn(); } catch (e5) {} });
      if (bg) { bg.destroy(); }
      root.removeAttribute('data-mkjs');
      if (tipEl && tipEl.parentNode) { tipEl.parentNode.removeChild(tipEl); }
    }
  };
}"""

HELPER_IFRAME = (
    "<script>(function(){var P=window.parent;var fn="
    + HELPER_FN
    + ";try{var s=P.document.createElement('script');"
    "s.textContent='('+fn.toString()+')(window)';P.document.head.appendChild(s);}"
    "catch(e){try{fn(P);}catch(e2){}}})();</script>"
)


# ==================================================
# HTML COMPONENT BUILDERS  (pure functions: data in, HTML string out)
# ==================================================

def page_head(left, right, sub, meta=""):
    meta_html = f'<div class="pg-meta">{esc(meta)}</div>' if meta else ""
    return (
        f'<div class="pg-head"><h1 class="pg-title">{esc(left)}<wbr><span class="sl">/</span><wbr>{esc(right)}</h1>'
        f'<p class="pg-sub">{esc(sub)}</p>{meta_html}</div>'
    )


def sec_head(title, meta=""):
    return f'<div class="sec-head"><h2>{esc(title)}</h2><span class="meta">{esc(meta)}</span></div>'


def topbar_html(page, attempts):
    return (
        '<div class="tb"><nav class="crumbs" aria-label="Breadcrumb">'
        f'<span>Studio</span><i>/</i><b>{esc(PAGE_LABEL.get(page, page))}</b></nav>'
        f'<div class="chips"><span class="chip" title="{esc(MODEL_NAME)}">Model <b>{esc(MODEL_NAME)}</b></span>'
        f'<span class="chip">Attempts <b>{int(attempts)}</b></span></div></div>'
    )


def logo_html():
    return (
        '<div class="logo"><div class="logo-mark">P/</div>'
        '<div class="logo-name">Prompt Studio<small>Evaluation</small></div></div>'
    )


NAV_ICONS = {
    "dashboard": "<rect x='3' y='3' width='7' height='9'/><rect x='14' y='3' width='7' height='5'/>"
                 "<rect x='14' y='12' width='7' height='9'/><rect x='3' y='16' width='7' height='5'/>",
    "analyze": "<path d='M12 20h9'/><path d='M16.5 3.5a2.12 2.12 0 0 1 3 3L7 19l-4 1 1-4Z'/>",
    "history": "<circle cx='12' cy='12' r='9'/><path d='M12 7v5l3 2'/>",
    "library": "<path d='M4 19.5A2.5 2.5 0 0 1 6.5 17H20'/>"
               "<path d='M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z'/>",
    "settings": "<path d='M4 21v-7M4 10V3M12 21v-9M12 8V3M20 21v-5M20 12V3M1 14h6M9 8h6M17 16h6'/>",
}
CHEVRON_ICON = "<path d='m11 17-5-5 5-5'/><path d='m18 17-5-5 5-5'/>"
# Fallback position of the sliding nav indicator (the helper script measures the real one).
NAV_Y0, NAV_STEP = 66, 50


def score_word(value):
    """Word for a 0-10 score, using the same bands the evaluator is told to use."""
    try:
        v = float(value)
    except (TypeError, ValueError):
        return "Unscored"
    if v >= 10:
        return "Outstanding"
    if v >= 9:
        return "Excellent"
    if v >= 7:
        return "Good"
    if v >= 5:
        return "Basic"
    if v >= 3:
        return "Weak"
    return "Missing"


def decimals_for(value):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return 0
    return 0 if number == int(number) else 1


def _svg_img(inner, color):
    """Inline SVG data-URI (no icon font, no CSS mask: masks are costly to composite)."""
    svg = (
        "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='" + color + "' "
        "stroke-width='2' stroke-linecap='round' stroke-linejoin='round'>" + inner + "</svg>"
    )
    return 'url("data:image/svg+xml,' + urllib.parse.quote(svg, safe="") + '")'


ICON_GREY, ICON_ORANGE = "#b9b9b2", "#FF6428"


def nav_icon_css():
    return "".join(
        f".st-key-nav_{key}{{--ic-n:{_svg_img(NAV_ICONS[key], ICON_GREY)};--ic-o:{_svg_img(NAV_ICONS[key], ICON_ORANGE)}}}"
        for key, _, _ in PAGES
    )


def state_html(page, reduce_motion):
    """Tiny hidden node the helper script reads (current page + in-app reduce-motion switch)."""
    return f'<span id="mk-state" data-page="{esc(page)}" data-reduce="{1 if reduce_motion else 0}"></span>'


def nav_toggle_html():
    return (
        '<button type="button" class="sb-toggle" data-mk-toggle aria-label="Collapse sidebar" '
        'aria-expanded="true" data-label="Collapse"><span class="sb-lab">Collapse</span></button>'
    )


def scorecards_html(result, meta, history):
    score = result.get("overall_score", 0)
    try:
        score_int = int(round(float(score)))
    except (TypeError, ValueError):
        score_int = 0
    scores = result.get("scores", {})
    total = sum(float(v) for v in scores.values())
    label, span = rating_for(score_int)

    radius = 68
    circ = 2 * math.pi * radius
    frac = clamp(score_int, 0, 100) / 100
    end = circ * (1 - frac)

    ordered = list(reversed(RATING_BANDS))
    on_idx = next((i for i, (_, lb, _) in enumerate(ordered) if lb == label), 0)
    seg = "".join(
        f'<i class="{"on" if i == on_idx else ""}" style="--k:{i}"></i>' for i in range(5)
    )
    seg_lab = "".join(f"<span>{esc(s)}</span>" for _, _, s in ordered)

    attempt = meta.get("attempt", len(history))
    prev = None
    for entry in history:
        if entry.get("attempt") == attempt - 1:
            prev = entry.get("score")
    if prev is None:
        att_line = "First attempt in this session. Progress tracking starts with attempt 2."
    else:
        diff = score_int - int(prev)
        cls = "up" if diff >= 0 else "down"
        sign = "+" if diff >= 0 else "−"
        att_line = (
            f'Previous attempt scored <b>{esc(prev)}</b>'
            f'<span class="delta {cls}">{sign}{abs(diff)}</span>'
        )

    domain = meta.get("domain", "")
    level = meta.get("level", "")
    total_dec = decimals_for(total)
    return f"""
<div class="cards">
<div class="card c-score hov mk-rv" {delay_style(0)}>
  <div class="lab">Overall prompt score</div>
  <div class="ring-wrap">
    <svg class="ring" viewBox="0 0 160 160" role="img" aria-label="Overall score {score_int} out of 100">
      <circle class="track" cx="80" cy="80" r="{radius}"></circle>
      <circle class="arc" cx="80" cy="80" r="{radius}" transform="rotate(-90 80 80)"
        data-ring="{score_int}" data-max="100" data-circ="{circ:.2f}" data-delay="260" data-dur="1250"
        style="--circ:{circ:.2f};--end:{end:.2f}"></circle>
    </svg>
    <div class="ring-num"><span class="score-num" data-count="{score_int}" data-delay="260" data-dur="1250" aria-hidden="true">{score_int}</span><span class="sr">{score_int}</span><span class="of">/ 100</span></div>
  </div>
  <div class="formula">sum of six scores = <b data-count="{total}" data-dec="{total_dec}" data-delay="260" data-dur="1250">{fmt_num(total)}</b> / 60<br>overall = round({fmt_num(total)} / 60 × 100)</div>
</div>
<div class="card c-rate hov mk-rv" {delay_style(130)}>
  <div class="lab">Evaluation rating</div>
  <div class="rate-word">{esc(label)}</div>
  <div class="rate-span">Score band {esc(span)}</div>
  <div class="bands">{seg}</div>
  <div class="band-lab">{seg_lab}</div>
</div>
<div class="card c-att hov mk-rv" {delay_style(260)}>
  <div class="lab">Evaluation attempt</div>
  <div class="big" data-count="{int(attempt)}" data-pad="2" data-delay="420" data-dur="700">{int(attempt):02d}</div>
  <div class="att-line">{esc(domain)} · {esc(level)}<br>{att_line}</div>
</div>
</div>"""


def bars_html(scores, explanations):
    rows = []
    for i, (name, value) in enumerate(scores.items()):
        pct = clamp(value, 0, 10) * 10
        word = score_word(value)
        row_delay = stagger(i, 80)
        fill_delay = row_delay + 260
        rows.append(
            f'<div class="bar-row mk-rv" tabindex="0" role="button" data-i="{i}" {delay_style(row_delay)} '
            f'aria-label="{esc(name)}: {fmt_num(value)} out of 10, {esc(word)}. Open the detailed analysis">'
            f'<div class="bar-top"><span class="bar-name">{esc(name)}</span>'
            f'<span class="bar-val"><span data-count="{clamp(value, 0, 10)}" data-dec="{decimals_for(value)}" '
            f'data-delay="{fill_delay}" data-dur="950">{fmt_num(value)}</span><small>/10</small></span></div>'
            f'<div class="bar-wrap" style="--w:{pct:.1f}%">'
            f'<div class="bar-track" role="img" aria-label="{esc(name)} {fmt_num(value)} out of 10">'
            f'<div class="bar-fill" style="--d:{fill_delay}ms"></div></div>'
            f'<span class="bar-tip" role="tooltip"><b>{esc(name)}</b> {fmt_num(value)}/10 · {esc(word).upper()}</span></div>'
            f'<p class="bar-exp">{esc(explanations.get(name, ""))}</p></div>'
        )
    return '<div class="lab" style="margin-bottom:6px">Scores by criterion</div>' + "".join(rows)


def accordion_html(scores, explanations):
    items = []
    for i, (name, value) in enumerate(scores.items()):
        test = CRITERIA.get(name, "")
        ticks = "".join(
            f'<i style="--k:{k};--f:{clamp(float(value) - k, 0, 1) if isinstance(value, (int, float)) else 0:.2f}"><b></b></i>'
            for k in range(10)
        )
        items.append(
            f'<details data-i="{i}"><summary><span class="a-name">{esc(name)}</span>'
            f'<span class="a-score">{fmt_num(value)} / 10</span><span class="a-ico"></span></summary>'
            f'<div class="a-body"><p>{esc_ml(explanations.get(name, ""))}</p>'
            f'<div class="a-meter" role="img" aria-label="{fmt_num(value)} out of 10, {esc(score_word(value))}">{ticks}</div>'
            f'<span class="a-test">Tests: {esc(test)}</span></div></details>'
        )
    return f'<div class="acc">{"".join(items)}</div>'


def findings_html(strengths, weaknesses):
    def lst(items, mark, empty):
        if not items:
            return f'<div class="empty-note">{esc(empty)}</div>'
        li = "".join(
            f'<li class="mk-rv l" {delay_style(stagger(i))}><span class="mk">{mark}</span><span>{esc_ml(t)}</span></li>'
            for i, t in enumerate(items)
        )
        return f'<ul class="fl">{li}</ul>'

    return (
        '<div class="two">'
        f'<div class="panel pos"><div class="panel-h"><h3>Strengths</h3><span class="lab">{len(strengths)} found</span></div>'
        f'{lst(strengths, "✓", "No strengths were reported.")}</div>'
        f'<div class="panel neg"><div class="panel-h"><h3>Weaknesses</h3><span class="lab">{len(weaknesses)} found</span></div>'
        f'{lst(weaknesses, "!", "No weaknesses were reported.")}</div></div>'
    )


def missing_html(items):
    if not items:
        return (
            '<div class="ok-banner mk-rv"><span class="mk" style="background:#fff">✓</span>'
            "No missing components were identified for this prompt.</div>"
        )
    cards = "".join(
        f'<div class="m mk-rv" {delay_style(stagger(i, 60))}><span class="mk">+</span><span>{esc_ml(t)}</span></div>'
        for i, t in enumerate(items)
    )
    return f'<div class="miss">{cards}</div>'


def recs_html(items):
    if not items:
        return '<div class="empty-note">No recommendations were returned.</div>'
    cards = "".join(
        f'<div class="rec mk-rv" {delay_style(stagger(i, 80))}><span class="rec-n">{i + 1:02d}</span><p>{esc_ml(t)}</p></div>'
        for i, t in enumerate(items)
    )
    return f'<div class="recs">{cards}</div>'


def loader_html():
    """Visual-only stages. One evaluation request runs behind this overlay."""
    stages = [
        "Initializing evaluation",
        "Analyzing prompt structure",
        "Scoring six dimensions",
        "Generating AI insights",
        "Preparing optimized prompt",
    ]
    step = 2.2
    css = []
    rows = []
    for i, text in enumerate(stages):
        t0 = i * step
        t1 = (i + 1) * step
        last = i == len(stages) - 1
        css.append(f".ld-steps li:nth-child({i + 1}) .i-w{{animation-delay:{t0:.1f}s}}")
        css.append(
            f".ld-steps li:nth-child({i + 1}) .i-a{{animation:mkShow .01s linear {t0:.1f}s forwards"
            + ("" if last else f",mkHide .01s linear {t1:.1f}s forwards")
            + "}"
        )
        if not last:
            css.append(f".ld-steps li:nth-child({i + 1}) .i-d{{animation-delay:{t1:.1f}s}}")
        css.append(f".ld-steps li:nth-child({i + 1}) .tx{{animation-delay:{t0:.1f}s}}")
        done = '<i class="i-d">✓</i>' if not last else ""
        rows.append(
            f'<li><span class="ic"><i class="i-w"></i><i class="i-a"></i>{done}</span>'
            f'<span class="tx">{text.upper()}</span></li>'
        )
    return (
        f'<style>{"".join(css)}</style>'
        '<div class="ld" role="status" aria-live="polite"><div class="ld-box">'
        '<div class="ld-top"><span>EVALUATION IN PROGRESS</span><span class="ld-dot"></span></div>'
        f'<ol class="ld-steps">{"".join(rows)}</ol><div class="ld-bar"><i></i></div>'
        '<p class="ld-note">One evaluation request is running. These stages are a visual guide, '
        "not separate AI calls.</p></div></div>"
    )


# ==================================================
# IFRAME COMPONENTS (need JavaScript)
# ==================================================

IFRAME_FONTS = (
    '<link rel="preconnect" href="https://fonts.googleapis.com">'
    '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500;600'
    '&family=Space+Grotesk:wght@600;700&display=swap">'
)


def _plotly_urls():
    try:
        from plotly.offline import get_plotlyjs_version
        ver = get_plotlyjs_version()
    except Exception:
        ver = "3.0.1"
    return [
        f"https://cdn.plot.ly/plotly-{ver}.min.js",
        f"https://cdn.jsdelivr.net/npm/plotly.js-dist-min@{ver}/plotly.min.js",
    ]


def radar_figure(scores):
    """Plotly radar built from the real evaluation scores (never sample data)."""
    labels = list(scores.keys())
    values = [clamp(v, 0, 10) for v in scores.values()]
    words = [score_word(v) for v in values]
    fig = go.Figure(
        data=[
            go.Scatterpolar(
                r=values + values[:1],
                theta=labels + labels[:1],
                customdata=words + words[:1],
                mode="lines+markers",
                fill="toself",
                fillcolor="rgba(255,100,40,0.30)",
                line=dict(color="#FF6428", width=3),
                marker=dict(size=9, color="#FFFFFF", line=dict(color="#171717", width=2)),
                hovertemplate="<b>%{theta}</b><br>Score: %{r} / 10 · %{customdata}<extra></extra>",
                hoverlabel=dict(
                    bgcolor="#171717",
                    bordercolor="#FF6428",
                    font=dict(color="#FFFFFF", family="IBM Plex Mono, monospace", size=12),
                ),
                name="Prompt",
            )
        ]
    )
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="IBM Plex Mono, ui-monospace, monospace", color="#171717", size=12),
        margin=dict(l=64, r=64, t=28, b=28),
        showlegend=False,
        dragmode=False,
        polar=dict(
            bgcolor="#FFFFFF",
            radialaxis=dict(
                range=[0, 10],
                tickvals=[2, 4, 6, 8, 10],
                gridcolor="#DAD9D2",
                linecolor="#171717",
                tickfont=dict(size=10, color="#777777"),
                angle=90,
                tickangle=0,
            ),
            angularaxis=dict(
                gridcolor="#DAD9D2",
                linecolor="#171717",
                linewidth=2,
                direction="clockwise",
                rotation=90,
                tickfont=dict(size=13, color="#171717", family="Space Grotesk, Arial, sans-serif"),
            ),
        ),
    )
    return fig


RADAR_TEMPLATE = r"""<!doctype html><html><head><meta charset="utf-8">
__FONTS__
<style>
html,body{margin:0;background:transparent;font-family:"IBM Plex Mono",ui-monospace,monospace;color:#171717}
#radar{width:100%;height:__H__px}
#fb{display:none;width:100%}
#fb svg{width:100%;height:__H__px}
.note{font:400 11px/1.4 "IBM Plex Mono",monospace;color:#777;margin:6px 0 0}
.cursor-pointer{cursor:pointer}
</style></head><body>
<div id="radar"></div><div id="fb"></div>
<script type="application/json" id="spec">__SPEC__</script>
<script type="application/json" id="labels">__LABELS__</script>
<script>
(function(){
  var spec = JSON.parse(document.getElementById('spec').textContent);
  var labels = JSON.parse(document.getElementById('labels').textContent);
  var N = labels.length;
  var REDUCED = __REDUCED__ || (window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
  var DURATION = 950;
  var BASE = 9, HI = 16;
  var el = document.getElementById('radar');
  var target = spec.data[0].r.slice();
  var started = false, curHl = -1, sizes = [], tweenId = 0;
  for (var s0 = 0; s0 <= N; s0++) { sizes.push(BASE); }
  function ease(t){ return 1 - Math.pow(1 - t, 3); }
  function tell(msg){ try { window.parent.postMessage(msg, '*'); } catch (e) {} }

  function whenVisible(cb){
    if (!('IntersectionObserver' in window)) { cb(); return; }
    var io = new IntersectionObserver(function(es){
      if (es.some(function(e){ return e.isIntersecting; })) { io.disconnect(); cb(); }
    }, {threshold: 0.15});
    io.observe(el);
  }

  /* highlight one point (from a hover on the chart or on a score bar in the page) */
  function applyHighlight(i){
    var from = sizes.slice(), to = [], cols = [], k;
    for (k = 0; k <= N; k++) {
      var on = i >= 0 && (k === i || (i === 0 && k === N));
      to.push(on ? HI : BASE); cols.push(on ? '#FF6428' : '#FFFFFF');
    }
    cancelAnimationFrame(tweenId);
    if (REDUCED) { sizes = to; Plotly.restyle(el, {'marker.size': [to], 'marker.color': [cols]}, [0]); return; }
    var t0 = null;
    function frame(ts){
      if (t0 === null) { t0 = ts; }
      var p = Math.min(1, (ts - t0) / 160), e = ease(p);
      sizes = from.map(function(v, j){ return v + (to[j] - v) * e; });
      Plotly.restyle(el, {'marker.size': [sizes], 'marker.color': [cols]}, [0]);
      if (p < 1) { tweenId = requestAnimationFrame(frame); }
    }
    tweenId = requestAnimationFrame(frame);
  }

  function wire(){
    el.on('plotly_hover', function(d){
      var i = d.points[0].pointNumber % N;
      if (i !== curHl) { curHl = i; applyHighlight(i); tell({mk: 'radar-hover', i: i}); }
      el.classList.add('cursor-pointer');
    });
    el.on('plotly_unhover', function(){
      curHl = -1; applyHighlight(-1); tell({mk: 'radar-hover', i: -1});
      el.classList.remove('cursor-pointer');
    });
    el.on('plotly_click', function(d){ tell({mk: 'radar-click', i: d.points[0].pointNumber % N}); });
    window.addEventListener('message', function(e){
      if (e.data && e.data.mk === 'hl' && e.data.i !== curHl) { curHl = e.data.i; applyHighlight(e.data.i); }
    });
    var rt = 0;
    window.addEventListener('resize', function(){
      clearTimeout(rt); rt = setTimeout(function(){ try { Plotly.Plots.resize(el); } catch (e) {} }, 140);
    });
  }

  function plotlyDraw(){
    var zero = target.map(function(){ return 0; });
    spec.data[0].r = REDUCED ? target : zero;
    Plotly.newPlot(el, spec.data, spec.layout, {responsive: false, displayModeBar: false}).then(function(){
      wire();
      if (REDUCED) { return; }
      whenVisible(function(){
        if (started) { return; } started = true;
        var t0 = null;
        function frame(ts){
          if (t0 === null) { t0 = ts; }
          var p = Math.min(1, (ts - t0) / DURATION), k = ease(p);
          Plotly.restyle(el, {r: [target.map(function(v){ return v * k; })]}, [0]);
          if (p < 1) { requestAnimationFrame(frame); }
          else { Plotly.restyle(el, {r: [target]}, [0]); }
        }
        requestAnimationFrame(frame);
      });
    });
  }

  function svgFallback(){
    el.style.display = 'none';
    var box = document.getElementById('fb'); box.style.display = 'block';
    var n = labels.length, cx = 250, cy = 220, R = 150;
    function pt(i, v){ var a = -Math.PI/2 + i*2*Math.PI/n; return [cx + R*v/10*Math.cos(a), cy + R*v/10*Math.sin(a)]; }
    var s = '<svg viewBox="0 0 500 440" role="img" aria-label="Radar chart of the six scores">';
    [2,4,6,8,10].forEach(function(r){
      var p = labels.map(function(_, i){ return pt(i, r).join(','); }).join(' ');
      s += '<polygon points="'+p+'" fill="#fff" stroke="#DAD9D2"/>';
    });
    labels.forEach(function(l, i){
      var e = pt(i, 10), t = pt(i, 11.6);
      s += '<line x1="'+cx+'" y1="'+cy+'" x2="'+e[0]+'" y2="'+e[1]+'" stroke="#DAD9D2"/>';
      s += '<text x="'+t[0]+'" y="'+t[1]+'" text-anchor="middle" dominant-baseline="middle" font-size="13" font-weight="700" fill="#171717">'+l+' '+target[i]+'</text>';
    });
    var poly = target.slice(0, n).map(function(v, i){ return pt(i, v).join(','); }).join(' ');
    s += '<polygon id="fbp" points="'+poly+'" fill="rgba(255,100,40,.3)" stroke="#FF6428" stroke-width="3"/></svg>';
    box.innerHTML = s + '<p class="note">Interactive chart unavailable (Plotly could not be loaded). Showing a static radar of the same scores.</p>';
  }

  function load(urls, ok, fail){
    var i = 0, done = false;
    var timer = setTimeout(function(){ if (!done) { done = true; fail(); } }, 9000);
    (function next(){
      if (i >= urls.length) { if (!done) { done = true; clearTimeout(timer); fail(); } return; }
      var sc = document.createElement('script');
      sc.src = urls[i++];
      sc.onload = function(){ if (!done) { done = true; clearTimeout(timer); ok(); } };
      sc.onerror = next;
      document.head.appendChild(sc);
    })();
  }
  if (window.Plotly) { plotlyDraw(); } else { load(__URLS__, plotlyDraw, svgFallback); }
})();
</script></body></html>"""


def radar_html(scores, height=440, reduce_motion=False):
    fig = radar_figure(scores)
    spec = json.loads(fig.to_json())
    safe = lambda obj: json.dumps(obj).replace("</", "<\\/")
    label_names = list(scores.keys())
    out = RADAR_TEMPLATE
    out = out.replace("__FONTS__", IFRAME_FONTS)
    out = out.replace("__H__", str(height))
    out = out.replace("__SPEC__", safe(spec))
    out = out.replace("__LABELS__", safe(label_names))
    out = out.replace("__REDUCED__", "true" if reduce_motion else "false")
    out = out.replace("__URLS__", json.dumps(_plotly_urls()))
    return out


PROMPT_TEMPLATE = r"""<!doctype html><html><head><meta charset="utf-8">
__FONTS__
<style>
html,body{margin:0;background:transparent;color:#171717}
.wrap{position:relative;padding:22px 24px 24px}
pre{margin:0;white-space:pre-wrap;word-break:break-word;font:400 14px/1.75 "IBM Plex Mono",ui-monospace,monospace;padding-right:120px}
button{position:absolute;top:18px;right:20px;font:700 12px "IBM Plex Mono",monospace;letter-spacing:.1em;text-transform:uppercase;
  padding:11px 16px;background:#fff;color:#171717;border:1.5px solid #171717;box-shadow:3px 3px 0 #171717;cursor:pointer;
  transition:transform 150ms cubic-bezier(.4,0,.2,1),box-shadow 150ms cubic-bezier(.4,0,.2,1),background 150ms}
button:hover{transform:translate(-2px,-2px);box-shadow:5px 5px 0 #171717}
button:active{transform:translate(3px,3px);box-shadow:0 0 0 #171717;transition-duration:120ms}
button:focus-visible{outline:3px solid #FF6428;outline-offset:2px}
button.ok{background:#B7E36B;animation:pop 260ms cubic-bezier(.22,.8,.24,1)}
@keyframes pop{0%{transform:scale(.94)}60%{transform:scale(1.05)}100%{transform:scale(1)}}
.sr{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0)}
@media (prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}
@media (max-width:560px){pre{padding-right:0;padding-top:48px}}
</style></head><body>
<div class="wrap"><button id="copy" type="button" aria-label="Copy optimized prompt">Copy</button>
<pre id="txt">__TEXT__</pre><span class="sr" id="live" aria-live="polite"></span></div>
<script>
(function(){
  var btn = document.getElementById('copy'), txt = document.getElementById('txt'), live = document.getElementById('live');
  var timer = null;
  function done(){
    btn.textContent = 'Copied ✓'; btn.classList.remove('ok'); void btn.offsetWidth; btn.classList.add('ok');
    live.textContent = 'Optimized prompt copied to clipboard';
    clearTimeout(timer);
    timer = setTimeout(function(){ btn.textContent = 'Copy'; btn.classList.remove('ok'); live.textContent = ''; }, 1900);
  }
  function legacy(){
    var ta = document.createElement('textarea');
    ta.value = txt.textContent; ta.setAttribute('readonly', ''); ta.style.position = 'fixed'; ta.style.opacity = '0';
    document.body.appendChild(ta); ta.select();
    var ok = false; try { ok = document.execCommand('copy'); } catch(e) {}
    document.body.removeChild(ta);
    if (ok) { done(); } else { btn.textContent = 'Press Ctrl+C'; var r = document.createRange(); r.selectNodeContents(txt); var s = getSelection(); s.removeAllRanges(); s.addRange(r); }
  }
  btn.addEventListener('click', function(){
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(txt.textContent).then(done, legacy);
    } else { legacy(); }
  });
  function fit(){
    var h = document.documentElement.scrollHeight;
    try { window.frameElement.style.height = h + 'px'; } catch(e) {}
  }
  fit(); window.addEventListener('resize', fit);
  if (document.fonts && document.fonts.ready) { document.fonts.ready.then(fit); }
})();
</script></body></html>"""


def prompt_panel_html(text):
    out = PROMPT_TEMPLATE.replace("__FONTS__", IFRAME_FONTS)
    return out.replace("__TEXT__", html.escape(str(text), quote=False))


def prompt_panel_height(text, chars_per_line=96, line_px=24.5):
    lines = sum(max(1, math.ceil(len(line) / chars_per_line)) for line in str(text).split("\n"))
    return int(min(900, max(150, lines * line_px + 56)))


# ==================================================
# SESSION STATE
#   history items keep the original keys ("attempt", "score") and add context.
#   Widget keys (w_*) are mirrored into plain keys so values survive page changes.
# ==================================================

DEFAULTS = {
    "page": "analyze",
    "reduce_motion": False,
    "history": [],
    "latest": None,
    "latest_meta": None,
    "prompt": "",
    "domain": list(SCENARIOS.keys())[0],
    "level": LEVELS[0],
    "notice": None,
    "error": None,
    "busy": False,
}
for _k, _v in DEFAULTS.items():
    if _k not in st.session_state:
        st.session_state[_k] = _v

for _w, _store in (("w_prompt", "prompt"), ("w_domain", "domain"), ("w_level", "level")):
    if _w in st.session_state:
        st.session_state[_store] = st.session_state[_w]


def navigate(page):
    for w, store in (("w_prompt", "prompt"), ("w_domain", "domain"), ("w_level", "level")):
        if w in st.session_state:
            st.session_state[store] = st.session_state[w]
    st.session_state.page = page





def clear_prompt():
    st.session_state.w_prompt = ""
    st.session_state.prompt = ""


def load_example():
    domain = st.session_state.get("w_domain", st.session_state.domain)
    text = EXAMPLES.get(domain, "")
    st.session_state.w_prompt = text
    st.session_state.prompt = text


def open_attempt(index):
    entry = st.session_state.history[index]
    st.session_state.latest = entry["result"]
    st.session_state.latest_meta = {k: v for k, v in entry.items() if k != "result"}
    st.session_state.page = "dashboard"


def use_challenge(domain, level):
    st.session_state.domain = domain
    st.session_state.level = level
    for w in ("w_domain", "w_level"):
        st.session_state.pop(w, None)
    st.session_state.page = "analyze"


def load_prompt_text(text, domain, level):
    st.session_state.prompt = text
    st.session_state.domain = domain
    st.session_state.level = level
    for w in ("w_prompt", "w_domain", "w_level"):
        st.session_state.pop(w, None)
    st.session_state.page = "analyze"


def clear_history():
    st.session_state.history = []
    st.session_state.latest = None
    st.session_state.latest_meta = None


def set_motion():
    st.session_state.reduce_motion = bool(st.session_state.get("w_motion", False))


# ==================================================
# EVALUATION RUN  (single Groq request, guarded against duplicates)
# ==================================================

REQUIRED_KEYS = [
    "scores", "explanations", "strengths", "weaknesses",
    "missing_components", "recommendations", "optimized_prompt", "overall_score",
]


def friendly_error(exc):
    name = type(exc).__name__
    text = str(exc)
    key = os.environ.get("GROQ_API_KEY", "")
    if key:
        text = text.replace(key, "[hidden]")
    if isinstance(exc, json.JSONDecodeError):
        return "The model returned a response that was not valid JSON. Your prompt is kept; try again."
    if name == "AuthenticationError":
        return "Groq rejected the API key. Set a valid GROQ_API_KEY in your .env file or environment and restart Streamlit."
    if name == "RateLimitError":
        return "Groq rate limit reached. Wait a moment and try again."
    if name in ("APIConnectionError", "APITimeoutError"):
        return "Could not reach the Groq API. Check the network connection and try again."
    if isinstance(exc, ValueError):
        return text
    return f"{name}: {text[:400]}"


def validate_result(result):
    if not isinstance(result, dict):
        raise ValueError("The evaluator did not return a result object.")
    missing = [k for k in REQUIRED_KEYS if k not in result]
    if missing:
        raise ValueError("The evaluation is missing: " + ", ".join(missing))
    for field in ("scores", "explanations"):
        gaps = [c for c in CRITERIA if c not in result[field]]
        if gaps:
            raise ValueError(f"The evaluation {field} are missing: " + ", ".join(gaps))


def run_evaluation(loader_slot):
    prompt = st.session_state.prompt
    domain = st.session_state.domain
    level = st.session_state.level
    if not prompt.strip():
        st.session_state.notice = ("Prompt is empty", "Write or paste a prompt before running the analysis.")
        return
    if st.session_state.busy:
        st.session_state.notice = ("Already running", "An evaluation is in progress. Wait for it to finish.")
        return
    st.session_state.busy = True
    st.session_state.error = None
    loader_slot.markdown(minify(loader_html()), unsafe_allow_html=True)
    started = time.perf_counter()
    ok = False
    try:
        scenario = SCENARIOS[domain][level]
        result = evaluate_prompt(prompt, scenario, level)
        validate_result(result)
        history = st.session_state.history
        attempt = len(history) + 1
        meta = {
            "attempt": attempt,
            "score": result["overall_score"],
            "domain": domain,
            "level": level,
            "scenario": scenario,
            "prompt": prompt,
            "time": datetime.now().strftime("%H:%M"),
            "elapsed": round(time.perf_counter() - started, 1),
        }
        history.append({**meta, "result": result})
        st.session_state.latest = result
        st.session_state.latest_meta = meta
        st.session_state.page = "dashboard"
        ok = True
    except Exception as exc:  # shown to the user, never swallowed silently
        st.session_state.error = friendly_error(exc)
    finally:
        st.session_state.busy = False
        loader_slot.empty()
    st.rerun()


# ==================================================
# SHELL: styles, helper, sidebar, top header
# ==================================================

_prompt_empty = not st.session_state.prompt.strip()

with st.container(key="sys"):
    st.markdown(
        theme_css(
            st.session_state.page,
            st.session_state.reduce_motion,
            _prompt_empty,
        ),
        unsafe_allow_html=True,
    )
    emit(state_html(st.session_state.page, st.session_state.reduce_motion))
    components.html(HELPER_IFRAME, height=1)

with st.container(key="nav"):
    emit(logo_html())
    for _key, _label, _icon in PAGES:
        st.button(_label, key=f"nav_{_key}", on_click=navigate, args=(_key,))
    emit(nav_toggle_html())

with st.container(key="topbar"):
    emit(topbar_html(st.session_state.page, len(st.session_state.history)))

loader_slot = st.empty()


# ==================================================
# PAGES
# ==================================================

def page_analyze():
    domain_default, level_default = st.session_state.domain, st.session_state.level
    if "w_domain" not in st.session_state:
        st.session_state.w_domain = domain_default
    if "w_level" not in st.session_state:
        st.session_state.w_level = level_default
    if "w_prompt" not in st.session_state:
        st.session_state.w_prompt = st.session_state.prompt

    emit(page_head("Prompt", "Analysis", "Build better prompts. Understand what makes them effective."))

    if st.session_state.error:
        emit(f'<div class="notice err"><div><b>Evaluation failed</b>{esc(st.session_state.error)}'
             "<br>Your prompt is still in the editor.</div></div>")
    if st.session_state.notice:
        title, text = st.session_state.notice
        emit(f'<div class="notice"><div><b>{esc(title)}</b>{esc(text)}</div></div>')
        st.session_state.notice = None

    left, right = st.columns([2.25, 1], gap="large")

    with left:
        with st.container(key="cfg_card"):
            emit('<div class="card-h"><h3><span class="n">01</span>Choose a challenge</h3></div>')
            emit('<div class="field-lab">Domain</div>')
            st.radio("Domain", list(SCENARIOS.keys()), key="w_domain", horizontal=True, label_visibility="collapsed")
            emit('<div class="field-lab">Difficulty</div>')
            st.radio("Difficulty", LEVELS, key="w_level", horizontal=True, label_visibility="collapsed")
            domain, level = st.session_state.w_domain, st.session_state.w_level
            emit(
                f'<div class="brief"><span class="lab">Challenge · {esc(domain)} · {esc(level)}</span>'
                f'<span class="t">{esc(SCENARIO_TITLES[domain][level])}</span>'
                f'<span class="d">{esc(SCENARIOS[domain][level])}</span></div>'
            )

        with st.container(key="edit_card"):
            emit(
                '<div class="card-h"><h3><span class="n">02</span>Write your prompt</h3>'
                f'<div class="tagrow"><span class="tag-b o">{esc(domain)}</span><span class="tag-b">{esc(level)}</span></div></div>'
            )
            st.text_area("Your prompt", key="w_prompt", height=300, placeholder=PLACEHOLDER, label_visibility="collapsed")
            words, chars = words_chars(st.session_state.w_prompt)
            emit(
                f'<div class="ed-meta"><span><b class="pe-chars">{chars}</b> characters<span class="sep">|</span>'
                f'<b class="pe-words">{words}</b> words</span><span>Paste freely. Nothing is sent until you analyze.</span></div>'
            )
            b1, b2, b3 = st.columns([1, 1, 2.2], gap="medium")
            with b1:
                st.button("Load example", key="btn_example", on_click=load_example, help="Insert a basic example prompt for the selected domain")
            with b2:
                st.button("Clear", key="btn_clear", on_click=clear_prompt)
            with b3:
                clicked = st.button("ANALYZE MY PROMPT", key="analyze")
            if clicked:
                st.session_state.prompt = st.session_state.w_prompt
                st.session_state.domain, st.session_state.level = domain, level
                run_evaluation(loader_slot)
                if st.session_state.notice:
                    st.rerun()

    with right:
        items = "".join(
            f'<div class="it"><b>{esc(name)}</b><span>{esc(desc)}</span></div>' for name, desc in CRITERIA.items()
        )
        emit(
            '<div class="card"><div class="lab" style="color:#777;margin-bottom:8px">What the evaluator checks</div>'
            f'<div class="check">{items}</div>'
            '<div class="formula-box">Each criterion is scored <b>0–10</b>.<br>'
            "Overall = <b>round(sum of six scores / 60 × 100)</b>, calculated in Python.</div></div>"
        )


def empty_state(title, text, button_label, key, target):
    emit(f'<div class="empty"><h3>{esc(title)}</h3><p>{esc(text)}</p></div>')
    st.button(button_label, key=key, on_click=navigate, args=(target,))


def page_dashboard():
    result = st.session_state.latest
    meta = st.session_state.latest_meta or {}
    if not result:
        emit(page_head("Evaluation", "Results", "Your analysis appears here after you evaluate a prompt."))
        empty_state("No evaluation yet", "Write a prompt on the Analyze screen and run the analysis. "
                    "Scores, charts and an optimized prompt will appear on this dashboard.",
                    "Go to Analyze", "btn_empty_go", "analyze")
        return

    reduce = st.session_state.reduce_motion
    scores = result["scores"]
    expl = result["explanations"]
    meta_line = " · ".join(
        x for x in [
            f'{meta.get("domain", "")} / {meta.get("level", "")}',
            f'Evaluated {meta["time"]}' if meta.get("time") else "",
            f'{meta["elapsed"]} s' if meta.get("elapsed") is not None else "",
        ] if x.strip(" /")
    )
    emit(page_head("Evaluation", "Results", "How your prompt performs across six dimensions.", meta_line))
    st.button("New analysis", key="btn_new", on_click=navigate, args=("analyze",))

    emit(scorecards_html(result, meta, st.session_state.history))

    emit(sec_head("Six-dimension evaluation", "6 criteria · score 0–10"))
    col_bars, col_radar = st.columns([1.05, 1], gap="medium")
    with col_bars:
        with st.container(key="bars_card"):
            emit(bars_html(scores, expl))
    with col_radar:
        with st.container(key="radar_card"):
            emit('<div class="lab">Radar profile</div><div class="hint">Hover a point to light up its bar. Click it to open the criterion.</div>')
            components.html(radar_html(scores, 440, reduce), height=450)

    emit(sec_head("Detailed criterion analysis", "Open a criterion to read the explanation"))
    emit(accordion_html(scores, expl))

    emit(sec_head("Strengths and weaknesses", "From the evaluator"))
    emit(findings_html(as_list(result["strengths"]), as_list(result["weaknesses"])))

    emit(sec_head("Missing components", "What the prompt does not yet contain"))
    emit(missing_html(as_list(result["missing_components"])))

    recs = as_list(result["recommendations"])
    emit(sec_head("AI recommendations", f"{len(recs)} suggested improvements"))
    emit(recs_html(recs))

    optimized = str(result["optimized_prompt"])
    ow, oc = words_chars(optimized)
    emit(sec_head("Optimized prompt", "Ready to copy and re-evaluate"))
    with st.container(key="opt_panel"):
        emit(f'<div class="opt-h"><h3>Optimized prompt</h3><span class="tag">{ow} WORDS · {oc} CHARS</span></div>')
        components.html(prompt_panel_html(optimized), height=prompt_panel_height(optimized), scrolling=True)
        with st.container(key="opt_foot"):
            f1, f2 = st.columns([1, 1.2], gap="small")
            with f1:
                st.download_button(
                    "Download .txt", data=optimized, file_name="optimized_prompt.txt",
                    mime="text/plain", key="dl_opt",
                )
            with f2:
                st.button(
                    "Load into editor", key="btn_reuse",
                    on_click=load_prompt_text,
                    args=(optimized, meta.get("domain", st.session_state.domain), meta.get("level", st.session_state.level)),
                    help="Open the Analyze screen with this prompt so you can evaluate it again",
                )

    emit('<div class="foot">Built with Python · Groq · Streamlit · Plotly · LLM-as-a-Judge</div>')


def page_history():
    history = st.session_state.history
    emit(page_head("Session", "History", "Every evaluation from this browser session. History is not saved after you close the app."))
    if not history:
        empty_state("No attempts yet", "Run an evaluation and it will be listed here, so you can reopen it or track progress.",
                    "Go to Analyze", "btn_hist_go", "analyze")
        return

    emit(sec_head("Prompt improvement journey", f"{len(history)} attempt{'s' if len(history) != 1 else ''}"))
    if len(history) > 1:
        fig = go.Figure(
            go.Scatter(
                x=[h["attempt"] for h in history], y=[h["score"] for h in history], mode="lines+markers",
                line=dict(color="#FF6428", width=3),
                marker=dict(size=11, color="#FFFFFF", line=dict(color="#171717", width=2)),
                hovertemplate="Attempt %{x}<br>Score %{y}<extra></extra>",
            )
        )
        fig.update_layout(
            height=320, margin=dict(l=40, r=20, t=20, b=40), paper_bgcolor="#FFFFFF", plot_bgcolor="#FFFFFF",
            font=dict(family="IBM Plex Mono, monospace", color="#171717", size=12),
            xaxis=dict(title="Attempt", dtick=1, gridcolor="#DAD9D2", linecolor="#171717"),
            yaxis=dict(title="Score", range=[0, 100], gridcolor="#DAD9D2", linecolor="#171717"),
        )
        st.plotly_chart(fig, theme=None, config={"displayModeBar": False})
    else:
        emit('<div class="empty-note">Run a second evaluation to see how your score changes.</div>')

    emit(sec_head("Attempts", "Newest first"))
    for i in range(len(history) - 1, -1, -1):
        h = history[i]
        label, _ = rating_for(h["score"])
        snippet = h.get("prompt", "")[:160]
        with st.container(key=f"hist_row_{i}"):
            emit(
                f'<div class="hrow"><div class="no">{int(h["attempt"]):02d}</div>'
                f'<div><span class="dm">{esc(h.get("domain", ""))}</span><span class="lv">{esc(h.get("level", ""))} · {esc(h.get("time", ""))}</span></div>'
                f'<div class="pr">{esc(snippet)}</div>'
                f'<div class="sc">{esc(h["score"])}<small>{esc(label)}</small></div></div>'
            )
            st.button("Open results", key=f"hist_open_{i}", on_click=open_attempt, args=(i,))

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["attempt", "domain", "level", "score", "time"])
    for h in history:
        writer.writerow([h["attempt"], h.get("domain", ""), h.get("level", ""), h["score"], h.get("time", "")])
    st.download_button("Download scores .csv", data=buf.getvalue(), file_name="prompt_scores.csv", mime="text/csv", key="dl_csv")


def page_library():
    emit(page_head("Prompt", "Library", "Challenges from the evaluator, plus the optimized prompts you generate in this session."))
    emit(sec_head("Challenges", "5 domains · 3 levels"))
    for domain in SCENARIOS:
        emit(f'<div class="lib-dom">{esc(domain)}</div>')
        cols = st.columns(3, gap="medium")
        for col, level in zip(cols, LEVELS):
            with col:
                with st.container(key=f"lib_c_{domain}_{level}".replace(" ", "_")):
                    emit(
                        f'<div class="lc"><span class="lab">{esc(level)}</span>'
                        f'<div class="t">{esc(SCENARIO_TITLES[domain][level])}</div>'
                        f'<div class="d">{esc(SCENARIOS[domain][level])}</div></div>'
                    )
                    st.button("Use challenge", key=f"lib_use_{domain}_{level}".replace(" ", "_"),
                              on_click=use_challenge, args=(domain, level))

    saved = [(i, h) for i, h in enumerate(st.session_state.history) if h.get("result")]
    emit(sec_head("Your optimized prompts", f"{len(saved)} from this session"))
    if not saved:
        emit('<div class="empty-note">Optimized prompts you generate will be collected here.</div>')
    for i, h in reversed(saved):
        text = str(h["result"]["optimized_prompt"])
        with st.container(key=f"lib_p_{i}"):
            emit(
                f'<div class="tagrow"><span class="tag-b o">Attempt {int(h["attempt"]):02d}</span>'
                f'<span class="tag-b">{esc(h.get("domain", ""))}</span><span class="tag-b">{esc(h.get("level", ""))}</span>'
                f'<span class="tag-b">Score {esc(h["score"])}</span></div><div class="lp-txt">{esc(text)}</div>'
            )
            st.button("Load into editor", key=f"lib_load_{i}", on_click=load_prompt_text,
                      args=(text, h.get("domain", st.session_state.domain), h.get("level", st.session_state.level)))


def page_settings():
    emit(page_head("Studio", "Settings", "Display preferences and the facts about how prompts are scored."))
    emit(sec_head("Display", ""))
    st.session_state.w_motion = st.session_state.reduce_motion
    st.toggle("Reduce motion (turn off animations)", key="w_motion", on_change=set_motion,
              help="Animations also turn off automatically when your system asks for reduced motion.")
    emit(sec_head("Session data", ""))
    st.button("Clear session history", key="btn_clear_hist", on_click=clear_history)
    emit(sec_head("About the evaluator", "Read from the engine, not typed in"))
    rows = [
        ("Model", MODEL_NAME),
        ("Temperature", TEMPERATURE),
        ("Criteria", ", ".join(CRITERIA.keys())),
        ("Score scale", "0–10 per criterion"),
        ("Overall score", "round(sum of six scores / 60 × 100), calculated in Python"),
        ("API key", "Configured on the server. It is never shown in the browser."),
        ("History", "Kept in memory for this browser session only."),
    ]
    emit('<div class="kv">' + "".join(f"<div>{esc(k)}</div><div>{esc(v)}</div>" for k, v in rows) + "</div>")


PAGE_FUNCS = {
    "dashboard": page_dashboard,
    "analyze": page_analyze,
    "history": page_history,
    "library": page_library,
    "settings": page_settings,
}

_page = st.session_state.page if st.session_state.page in PAGE_FUNCS else "analyze"
with st.container(key=f"pg_{_page}"):
    PAGE_FUNCS[_page]()