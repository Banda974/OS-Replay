"""OS Replay - step 7: the dark theme, on top of the sidebar and the three sections.

Run it with:  streamlit run app_v6.py

The theme needs the folder .streamlit next to this file, holding config.toml.
That file sets Streamlit's own colours (dark base, purple accent, navy
background); the stylesheet below adds the gradients, the frosted glass panels
and the gradient pill in the sidebar. Without the config file the page still
turns dark, but the input boxes and the editable tables keep their light theme.

What changed in this version:
  - a Dashboard section: every rule on the same processes, with the headline
    numbers, the winner on each measure, the averages as bars, waiting per
    process, the busy and idle share and the per-process breakdown
  - seven CPU rules: the three Priority rules joined FCFS, SJF, SRTF and Round
    Robin, and every table carries the priority column
  - the Remaining column for the preemptive rules, and a scheduling-criteria
    panel with CPU utilization and throughput

What changed since app_v5.py:
  - a dark navy page with soft blue and purple gradient blobs behind it
  - the cards and the tables are frosted glass: translucent fill, a thin light
    border, blur behind it and rounded corners
  - primary buttons are a blue to purple gradient, the rest of the buttons and
    every input box is rounded and translucent
  - the sidebar is glass, and the section you are in is a gradient pill
  - the blocks the page draws itself (the Gantt bars, the memory bar, the page
    frames) keep bright fills, but their labels are dark ink, so they stay
    readable on the dark page

What changed in app_v5.py:
  - the strip of tabs is gone. A sidebar on the left holds the app name and a
    list of the three sections (CPU scheduling, Memory allocation, Page
    replacement). The section you are in is the filled button, and the main
    area shows that section only.
  - moving between sections keeps your work: the three tables, the Round Robin
    quantum and the frame count all live in the session, so coming back to a
    section shows the same numbers and the same last result. The main area shows
    only the section you picked.

What changed in app_v4.py:
  - every process now shows Waiting, Turnaround and Response time, and every
    rule shows the average of all three
  - a third rule, SRTF (preemptive), sits next to FCFS and SJF
  - a fourth rule, Round Robin, with a quantum you set on the page
  - a third section, Page replacement, with FIFO, LRU and OPT over your own
    reference string and your own number of frames

The page still does not re-implement the rules:
  - the CPU section calls cpu_scheduler.simulate / simulate_preemptive with
    fcfs_pick / sjf_pick / srtf_pick
  - the Memory section calls memory_demo.find_hole / allocate
  - the Page replacement section calls page_replacement.simulate with
    fifo_victim or lru_victim
Every metric is read off the timeline the rule produced, so a table and the
bar above it cannot disagree.

SRTF and Round Robin need the newer cpu_scheduler.py (simulate_preemptive,
srtf_pick, simulate_round_robin) in this folder. With an older copy the CPU
section still works and says what is missing.

app_v5.py, app_v4.py, app_v3.py, app.py, app_v2.py and memory_demo.py are left untouched.
Needs a recent Streamlit: it is written and tested on 1.65.0. The page uses
st.container(key=...) for the section fade, st.data_editor for the tables and
st.toggle for compare mode, and 1.23 has none of the last two, so the version
this file first named could not run it.
"""

import contextlib
import io
import json
import numbers

import pandas as pd
import streamlit as st

# The two files with the rules sit next to this one. If one of them is missing
# or broken, only its section complains; the other sections still work.
try:
    import cpu_scheduler
except Exception as problem:          # missing file, or an error inside it
    cpu_scheduler = None
    CPU_PROBLEM = problem
else:
    CPU_PROBLEM = None

# SRTF and Round Robin need the newer cpu_scheduler.py. With an older copy next
# to this page the other two rules still work, and the page says which file to
# replace.
NEW_RULES_READY = (
    cpu_scheduler is not None
    and hasattr(cpu_scheduler, "simulate_preemptive")
    and hasattr(cpu_scheduler, "srtf_pick")
    and hasattr(cpu_scheduler, "simulate_round_robin")
)

try:
    import memory_demo
except Exception as problem:
    memory_demo = None
    MEM_PROBLEM = problem
else:
    MEM_PROBLEM = None

try:
    import page_replacement
except Exception as problem:
    page_replacement = None
    PAGE_PROBLEM = problem
else:
    PAGE_PROBLEM = None


# ===========================================================================
# Shared look
# ===========================================================================

PALETTE = ["#7CB2FF", "#FFB877", "#5EE39B", "#C9A7FF", "#FF9C9C", "#6FE3DA"]

SYSTEM_COLORS = {"OS": "#A9B8D6", "app-A": "#C9A7FF", "drivers": "#E8C16A"}
REQUEST_COLORS = ["#7CB2FF", "#5EE39B", "#FFB877", "#FF9C9C", "#6FE3DA", "#C9A7FF"]

RULES_TEXT = [
    (
        "FCFS",
        "First Come, First Served: whoever arrived first runs first, and it keeps the CPU until it is "
        "finished. One long job at the front makes every short job behind it wait, and that is the "
        "convoy effect: the short jobs travel in a convoy behind the long one. The two lecture cases "
        "below are exactly this, and the same three processes give average waiting time 17 in one "
        "order and 3 in the other.",
    ),
    (
        "SJF (non-preemptive)",
        "Shortest Job First: when the CPU is free, the shortest waiting job runs. A running job is never interrupted.",
    ),
    (
        "SRTF (preemptive)",
        "Shortest Remaining Time First: the job with the least time left runs, and that choice is made again "
        "every unit of time. A new arrival with less left than the running job takes the CPU, so a job can run "
        "in pieces.",
    ),
    (
        "Round Robin",
        "Round Robin: every process gets at most {quantum} of time in one turn, then it goes to the back of "
        "the queue and the next one runs. Nobody waits for a long job to finish, and the price is more "
        "switching.",
    ),
    (
        "Priority (non-preemptive)",
        "Priority: every process carries a number and the SMALLEST number is the highest priority. When the "
        "CPU is free, the waiting process with the best number runs to the end, so a better number that "
        "arrives late has to wait for the one already running.",
    ),
    (
        "Priority (preemptive)",
        "Priority, preemptive: the same number, checked again every unit of time. A new arrival with a "
        "better number than the running process takes the CPU at once, and the running process goes back "
        "into the queue with the time it has left.",
    ),
    (
        "Priority + Round Robin",
        "Priority with Round Robin: the best number runs first, and processes that share a number take "
        "turns, each for at most {quantum} of time, so one of them cannot hold the CPU while its equals "
        "wait. A better number still takes the CPU at once.",
    ),
]

st.set_page_config(page_title="OS Replay - CPU, memory and pages", layout="wide")

# One fixed layer of soft blobs behind everything. It drifts very slowly, and
# it never sits on top of the page: no clicks reach it.
st.markdown('<div class="bg-drift"></div>', unsafe_allow_html=True)

st.markdown(
    """
<style>
/* ============================================================
   Dark navy theme: blue and purple gradients, frosted glass.
   The colours below are picked so that every pair of text and
   background on the page keeps a readable contrast.
   ============================================================ */

/* ---------- the page itself ---------- */
.stApp {
  background:
    radial-gradient(1100px 700px at 6% -12%, rgba(96,165,250,0.20), rgba(96,165,250,0) 62%),
    radial-gradient(950px 660px at 94% -8%, rgba(139,92,246,0.24), rgba(139,92,246,0) 60%),
    radial-gradient(820px 520px at 50% 114%, rgba(56,189,248,0.14), rgba(56,189,248,0) 64%),
    #0A0F1F;
  background-attachment: fixed;
  color: #E4EAF7;
  font-family: "Inter", "Segoe UI", system-ui, -apple-system, "Helvetica Neue", sans-serif;
}
[data-testid="stHeader"] { background: transparent; }
[data-testid="stDecoration"] { display: none; }
.block-container { padding-top: 2.4rem; padding-bottom: 3rem; }
[data-testid="stMarkdownContainer"] p { color: #DCE4F7; }
[data-testid="stCaptionContainer"] p { color: #9FB0D0; }
h1, h2, h3 { color: #F2F5FD; letter-spacing: -0.01em; }

/* ---------- glass panels: the cards the app draws ---------- */
.os-card, .mem-card {
  border: 1px solid rgba(255,255,255,0.10);
  border-radius: 16px;
  background: linear-gradient(158deg, rgba(255,255,255,0.06), rgba(255,255,255,0.022));
  box-shadow: 0 12px 34px rgba(3,7,18,0.45), inset 0 1px 0 rgba(255,255,255,0.06);
  -webkit-backdrop-filter: blur(14px);
  backdrop-filter: blur(14px);
}
.os-card { padding:16px 18px 12px 18px; }
.mem-card { padding:16px 18px 14px 18px; margin-bottom:16px; }

/* ---------- CPU section ---------- */
.os-rule { font-size:16px; font-weight:650; color:#F2F5FD; }
.os-sub { font-size:13px; color:#9FB0D0; margin:2px 0 14px 0; }
.os-bar { position:relative; height:46px; background:rgba(255,255,255,0.05);
          border:1px solid rgba(255,255,255,0.07); border-radius:10px; overflow:hidden; }
.os-seg { position:absolute; top:0; bottom:0; box-sizing:border-box; border-right:2px solid rgba(10,15,31,0.85);
          display:flex; align-items:center; justify-content:center; overflow:hidden; }
.os-seg .os-lab { color:#0B1020; font-size:12.5px; font-weight:700; white-space:nowrap; line-height:1.15; text-align:center; }
.os-seg .os-tiny { font-size:10px; font-weight:600; opacity:0.85; }
.os-idle { background:repeating-linear-gradient(45deg,rgba(255,255,255,0.05),rgba(255,255,255,0.05) 6px,rgba(255,255,255,0.09) 6px,rgba(255,255,255,0.09) 12px); }
.os-idle .os-lab { color:#A9B8D6; font-weight:500; }
.os-grid { position:absolute; top:0; bottom:0; width:1px; background:rgba(255,255,255,0.08); }
.os-axis { position:relative; height:20px; margin-top:6px; }
.os-tick { position:absolute; transform:translateX(-50%); font-size:11px; color:#8FA0C0; }
.os-waits { font-size:13px; color:#C7D3EA; margin:10px 0 4px 0; }
.os-legend { display:flex; gap:16px; flex-wrap:wrap; font-size:13px; color:#C7D3EA; margin:6px 0 4px 0; }
.os-dot { display:inline-block; width:11px; height:11px; border-radius:3px; margin-right:6px; vertical-align:-1px; }
.os-note { background:rgba(96,165,250,0.12); border-left:3px solid #60A5FA; padding:12px 16px; border-radius:8px;
           font-size:13.5px; color:#D7E1F5; line-height:1.6; }
.os-help { background:rgba(255,255,255,0.035); border:1px solid rgba(255,255,255,0.08);
           border-left:3px solid #F5B84B; padding:11px 15px; border-radius:10px;
           font-size:13px; color:#E4EAF7; line-height:1.65; }
.os-help b { color:#FFFFFF; }
.os-help kbd { background:rgba(255,255,255,0.10); border:1px solid rgba(255,255,255,0.20); border-bottom-width:2px;
               border-radius:4px; padding:0 5px; font-size:12px; font-family:inherit; color:#F2F5FD; }

/* ---------- the tables the app draws ---------- */
.os-tbl { width:100%; border-collapse:separate; border-spacing:0; font-size:13.5px; margin-top:2px;
          background:rgba(255,255,255,0.035); border:1px solid rgba(255,255,255,0.08); border-radius:12px; }
.os-tbl th { text-align:left; font-weight:600; color:#A9B8D6; padding:9px 12px;
             border-bottom:1px solid rgba(255,255,255,0.10); background:rgba(255,255,255,0.05); }
.os-tbl th:first-child { border-top-left-radius:12px; }
.os-tbl th:last-child { border-top-right-radius:12px; }
.os-tbl td { padding:9px 12px; border-bottom:1px solid rgba(255,255,255,0.06); color:#E4EAF7; }
.os-tbl tr:last-child td { border-bottom:none; }
.os-tbl .num { text-align:right; font-variant-numeric:tabular-nums; }
.os-tbl .good { color:#4ADE80; font-weight:700; }
.os-tbl .bad { color:#FF8A8A; font-weight:700; }
.os-tbl .flat { color:#93A2BF; }
.os-h { font-size:15px; font-weight:650; color:#F2F5FD; margin:22px 0 6px 0; }

/* ---------- memory section ---------- */
.mem-req { font-size:15.5px; font-weight:650; color:#F2F5FD; margin-bottom:6px; }
.mem-badge { display:inline-block; font-size:11.5px; font-weight:700; letter-spacing:.03em; text-transform:uppercase;
             padding:3px 9px; border-radius:999px; margin-right:10px; vertical-align:1px; }
.mem-badge.ok { background:rgba(74,222,128,0.16); color:#4ADE80; }
.mem-badge.no { background:rgba(255,138,138,0.16); color:#FF8A8A; }
.mem-lab { font-size:11.5px; font-weight:700; color:#8FA0C0; letter-spacing:.06em; text-transform:uppercase; margin:14px 0 6px 0; }
.mem-bar { position:relative; height:48px; background:rgba(255,255,255,0.05); border:1px solid rgba(255,255,255,0.09);
           border-radius:10px; overflow:hidden; }
.mem-seg { position:absolute; top:0; bottom:0; box-sizing:border-box; display:flex; flex-direction:column;
           align-items:center; justify-content:center; overflow:hidden; border-right:2px solid rgba(10,15,31,0.85); }
.mem-seg .mem-name { font-size:12.5px; font-weight:700; color:#0B1020; white-space:nowrap; line-height:1.2; }
.mem-seg .mem-rng { font-size:10.5px; color:rgba(11,16,32,0.78); white-space:nowrap; line-height:1.2; }
.mem-free { background:rgba(255,255,255,0.03); border:1px dashed rgba(255,255,255,0.22); }
.mem-free .mem-name { color:#A9B8D6; font-weight:700; }
.mem-free .mem-rng { color:#8FA0C0; }
.mem-grid { position:absolute; top:0; bottom:0; width:1px; background:rgba(255,255,255,0.07); }
.mem-axis { position:relative; height:18px; margin-top:5px; }
.mem-tick { position:absolute; transform:translateX(-50%); font-size:10.5px; color:#8FA0C0; }
.mem-why { font-size:13.5px; color:#D7E1F5; line-height:1.6; margin-top:14px; background:rgba(96,165,250,0.10);
           border-left:3px solid #60A5FA; padding:10px 14px; border-radius:8px; }
.mem-why.no { border-left-color:#FF8A8A; background:rgba(255,138,138,0.10); }
.mem-said { font-size:12.5px; color:#9FB0D0; margin-top:10px; }
.mem-said code { background:rgba(255,255,255,0.09); padding:1px 5px; border-radius:4px; color:#D7E1F5; font-size:12px; }

/* ---------- page replacement section ---------- */
.pg-wrap { overflow-x:auto; padding:4px 0 8px 0; }
.pg-tbl { border-collapse:separate; border-spacing:3px; font-size:12px; }
.pg-tbl th { color:#A9B8D6; font-weight:600; text-align:center; padding:3px 6px; }
.pg-tbl td { text-align:center; padding:4px 6px; border-radius:5px; min-width:24px; }
.pg-hit { background:rgba(74,222,128,0.18); color:#4ADE80; font-weight:700; }
.pg-fault { background:rgba(255,138,138,0.18); color:#FF8A8A; font-weight:700; }
.pg-cell { color:#0B1020; font-weight:700; }
.pg-now { box-shadow:inset 0 0 0 2px #F2F5FD; }
.pg-empty { background:rgba(255,255,255,0.04); color:#8494B6; }
.pg-chip { display:inline-block; min-width:22px; padding:2px 7px; border-radius:5px; color:#0B1020;
           font-weight:700; font-size:12px; text-align:center; margin-right:4px; }

/* ---------- sidebar: frosted glass with a gradient pill ---------- */
section[data-testid="stSidebar"] {
  background: linear-gradient(180deg, rgba(20,29,54,0.94) 0%, rgba(10,15,31,0.96) 100%);
  border-right: 1px solid rgba(255,255,255,0.08);
  -webkit-backdrop-filter: blur(18px);
  backdrop-filter: blur(18px);
}
section[data-testid="stSidebar"] [data-testid="stSidebarContent"] { background: transparent; }
.nav-name { font-size:21px; font-weight:700; color:#F2F5FD; letter-spacing:-.01em; line-height:1.2; }
.nav-label { font-size:11.5px; font-weight:700; color:#8FA0C0; letter-spacing:.08em;
             text-transform:uppercase; margin:22px 0 8px 0; }
.nav-here { font-size:13px; color:#C7D3EA; line-height:1.6; margin:2px 0 0 0; }
section[data-testid="stSidebar"] [data-testid="stButton"] button {
    padding-left:14px; padding-right:14px; font-weight:600; min-height:42px; border-radius:12px; }
section[data-testid="stSidebar"] [data-testid="stButton"] button > div {
    justify-content:flex-start; text-align:left; }
section[data-testid="stSidebar"] [data-testid="stButton"] { margin-bottom:6px; }
section[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p { font-size:12.5px; color:#9FB0D0; }

/* ---------- buttons: gradient primary, glass secondary ---------- */
[data-testid="stBaseButton-primary"] {
  background: linear-gradient(135deg, #2563EB 0%, #6D28D9 100%) !important;
  border: 1px solid rgba(255,255,255,0.22) !important;
  color: #FFFFFF !important;
  border-radius: 12px !important;
  box-shadow: 0 10px 24px rgba(109,40,217,0.35), inset 0 1px 0 rgba(255,255,255,0.18) !important;
}
[data-testid="stBaseButton-primary"]:hover {
  background: linear-gradient(135deg, #3B82F6 0%, #7C3AED 100%) !important;
  border-color: rgba(255,255,255,0.34) !important;
}
[data-testid="stBaseButton-secondary"] {
  background: rgba(255,255,255,0.05) !important;
  border: 1px solid rgba(255,255,255,0.14) !important;
  color: #E4EAF7 !important;
  border-radius: 12px !important;
  box-shadow: none !important;
}
[data-testid="stBaseButton-secondary"]:hover {
  background: rgba(255,255,255,0.09) !important;
  border-color: rgba(139,92,246,0.60) !important;
  color: #FFFFFF !important;
}
[data-testid="stBaseButton-secondary"]:disabled,
[data-testid="stBaseButton-primary"]:disabled {
  background: rgba(255,255,255,0.04) !important;
  border-color: rgba(255,255,255,0.10) !important;
  color: rgba(228,234,247,0.40) !important;
  box-shadow: none !important;
}

/* ---------- inputs, select boxes, number boxes ---------- */
[data-testid="stNumberInput"] > div,
[data-testid="stTextInput"] > div {
  background: rgba(255,255,255,0.05) !important;
  border: 1px solid rgba(255,255,255,0.14) !important;
  border-radius: 10px !important;
  overflow: hidden;
}
[data-testid="stNumberInput"] input,
[data-testid="stTextInput"] input {
  background: transparent !important;
  border: none !important;
  color: #E4EAF7 !important;
}
[data-testid="stNumberInput"] button {
  background: transparent !important;
  border: none !important;
  border-left: 1px solid rgba(255,255,255,0.10) !important;
  color: #C7D3EA !important;
  border-radius: 0 !important;
}
[data-testid="stNumberInput"] button:hover {
  background: rgba(139,92,246,0.25) !important;
  color: #FFFFFF !important;
}
[data-baseweb="select"] > div {
  background: rgba(255,255,255,0.05) !important;
  border: 1px solid rgba(255,255,255,0.14) !important;
  border-radius: 10px !important;
  color: #E4EAF7 !important;
}
[data-baseweb="select"] svg { fill: #A9B8D6; }
[data-baseweb="popover"] [role="listbox"], [data-baseweb="menu"] {
  background: #121A31 !important;
  border: 1px solid rgba(255,255,255,0.10) !important;
  border-radius: 10px !important;
}
[data-baseweb="popover"] [role="option"] { color: #E4EAF7 !important; }
[data-baseweb="popover"] [role="option"]:hover { background: rgba(139,92,246,0.22) !important; }

/* ---------- the editable tables ---------- */
[data-testid="stDataFrame"] {
  border: 1px solid rgba(255,255,255,0.10) !important;
  border-radius: 12px !important;
  overflow: hidden;
  background: rgba(255,255,255,0.03);
}

/* ---------- the boxes Streamlit itself draws ---------- */
[data-testid="stAlert"] { border-radius: 12px; }
[data-testid="stAlertContainer"] p { color: inherit; }
hr { border-color: rgba(255,255,255,0.10); }

/* ---------- compare mode: the averages as bars ---------- */
.cmp-key { display:flex; gap:16px; flex-wrap:wrap; font-size:12.5px; color:#9FB0D0; margin:10px 0 8px 0; }
.cmp-row { display:flex; align-items:center; gap:10px; margin:4px 0; }
.cmp-lab { flex:0 0 220px; width:220px; font-size:13px; color:#C7D3EA; }
.cmp-track { position:relative; flex:1; height:22px; background:rgba(255,255,255,0.04);
             border:1px solid rgba(255,255,255,0.08); border-radius:7px; overflow:hidden; }
.cmp-fill { position:absolute; left:0; height:8px; border-radius:3px; min-width:2px; }
.cmp-val { flex:0 0 96px; width:96px; text-align:right; font-size:12.5px; color:#E4EAF7;
           font-variant-numeric:tabular-nums; }
.os-tbl tr.changed td { background:rgba(139,92,246,0.16); }
.os-tbl tr.changed td:first-child { box-shadow:inset 3px 0 0 #8B5CF6; }
.case-pass { color:#4ADE80; font-weight:700; }
.case-fail { color:#FF8A8A; font-weight:700; }

/* ---------- dashboard: the KPI cards and the busy bar ---------- */
.kpi-row { display:flex; gap:14px; flex-wrap:wrap; margin:6px 0 4px 0; }
.kpi { flex:1 1 210px; border:1px solid rgba(255,255,255,0.10); border-radius:14px;
       background:linear-gradient(158deg, rgba(255,255,255,0.06), rgba(255,255,255,0.022));
       box-shadow:0 10px 28px rgba(3,7,18,0.40), inset 0 1px 0 rgba(255,255,255,0.06);
       padding:14px 16px 12px 16px; }
.kpi .kpi-lab { font-size:11.5px; font-weight:700; letter-spacing:.07em; text-transform:uppercase;
                color:#8FA0C0; }
.kpi .kpi-val { font-size:26px; font-weight:750; color:#F2F5FD; margin-top:4px;
                font-variant-numeric:tabular-nums; line-height:1.15; }
.kpi .kpi-sub { font-size:12.5px; color:#9FB0D0; margin-top:3px; }
.stack { display:flex; height:26px; border-radius:8px; overflow:hidden; margin-top:6px;
         border:1px solid rgba(255,255,255,0.09); background:rgba(255,255,255,0.04); }
.stack div { height:100%; }

/* ============================================================
   Motion. Everything here is inside the "no-preference" query, so
   a reader who has asked their system for less motion gets a still
   page. Every animation runs once and ends on the real value.
   ============================================================ */
@keyframes section-in { from { opacity:0; transform:translateY(10px); } to { opacity:1; transform:none; } }
@keyframes seg-in     { from { clip-path:inset(0 100% 0 0); } to { clip-path:inset(0 0 0 0); } }
@keyframes cell-in    { from { opacity:0; transform:translateY(5px); } to { opacity:1; transform:none; } }
@keyframes drift      { from { transform:translate3d(-1.4%,-1%,0) scale(1); }
                        to   { transform:translate3d(1.4%,1.2%,0) scale(1.05); } }

/* the slow blobs sit behind the content, never on top of it */
.bg-drift { position:fixed; inset:-22%; z-index:-1; pointer-events:none; will-change:transform;
  background:
    radial-gradient(680px 520px at 22% 30%, rgba(96,165,250,0.20), rgba(96,165,250,0) 62%),
    radial-gradient(640px 500px at 78% 62%, rgba(139,92,246,0.20), rgba(139,92,246,0) 62%),
    radial-gradient(520px 420px at 55% 88%, rgba(56,189,248,0.14), rgba(56,189,248,0) 65%); }
.block-container { position:relative; z-index:1; }

.os-tbl tbody tr:hover td { background:rgba(139,92,246,0.12); }
.pg-tbl tbody tr:hover td { filter:brightness(1.12); }

@media (prefers-reduced-motion: no-preference) {
  [class*="st-key-section_"] { animation: section-in .34s cubic-bezier(.22,.61,.36,1) both; }
  .os-seg, .mem-seg { animation: seg-in .5s ease-out both; }
  .pg-tbl td { animation: cell-in .3s ease-out both; }
  .bg-drift { animation: drift 75s ease-in-out infinite alternate; }
  [data-testid="stBaseButton-primary"], [data-testid="stBaseButton-secondary"],
  .os-tbl tbody tr, .pg-tbl td, [data-baseweb="select"] > div, [data-testid="stDataFrame"] {
    transition: background .18s ease, border-color .18s ease, color .18s ease, box-shadow .18s ease;
  }
}
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after { animation: none !important; transition: none !important; }
}
</style>
""",
    unsafe_allow_html=True,
)


# ===========================================================================
# Reading cells: no guessing, no rounding
# ===========================================================================


def blank(value):
    """True for an empty cell: nothing typed, or the blank a table gives back."""
    if value is None:
        return True
    if isinstance(value, str):
        return not value.strip()
    if isinstance(value, float):
        return value != value          # NaN
    try:
        if value is pd.NA or value is pd.NaT:
            return True
    except Exception:
        pass
    return False


def as_text(value):
    """The cell as trimmed text, or '' when it is empty."""
    if blank(value):
        return ""
    if isinstance(value, str):
        return value.strip()
    return str(value).strip()


def as_whole(value):
    """Return (ok, number). Whole numbers only: 2.5 is refused, not rounded."""
    if blank(value) or isinstance(value, bool):
        return False, None
    if isinstance(value, numbers.Integral):
        return True, int(value)
    if isinstance(value, numbers.Real):
        number = float(value)
        if number != number or number in (float("inf"), float("-inf")):
            return False, None
        if number.is_integer():
            return True, int(number)
        return False, None
    return False, None


def whole_text(value):
    """Read a cell as a whole number without changing what it says.

    "2.5", "2,5", "two", "2 units" and an empty cell are all refused. Nothing
    is rounded, nothing is dropped: the cell keeps the text the user typed and
    the page says what is wrong with it.
    """
    text = as_text(value)
    if not text:
        return False, None
    body = text[1:] if text[0] in "+-" else text
    if not body.isdigit():
        return False, None
    return True, int(text)


def signature(rows):
    """A short fingerprint of the data, so the page can tell 'changed' apart."""
    return json.dumps(rows, sort_keys=True, default=str)


def problems_box(problems):
    lines = "\n".join(f"- {p}" for p in problems)
    st.error(
        "Nothing was run, because some rows still need fixing:\n\n" + lines
        + "\n\nFix them in the table above, or press **Restore the sample data**.",
        icon="⚠️",
    )


# ===========================================================================
# CPU section - the same page as app_v2.py, with an editable table
# ===========================================================================

CPU_COLUMNS = ["Process", "Arrival", "Burst", "Priority"]


def sample_cpu_rows():
    return [
        {
            "Process": job["name"],
            "Arrival": str(job["arrival"]),
            "Burst": str(job["burst"]),
            "Priority": str(job["priority"]),
        }
        for job in cpu_scheduler.as_jobs(cpu_scheduler.PROCESSES)
    ]


def cpu_frame(rows):
    return pd.DataFrame(
        [
            {
                "Process": as_text(r.get("Process")),
                "Arrival": as_text(r.get("Arrival")),
                "Burst": as_text(r.get("Burst")),
                "Priority": as_text(r.get("Priority")),
            }
            for r in rows
        ],
        columns=CPU_COLUMNS,
    )


def validate_cpu(records):
    """(processes, problems, empty_rows). Every problem is named, never guessed.

    A process is (name, arrival, burst, priority). Priority is a whole number
    from 0 up, and the smallest number is the highest priority, which is the
    lecture's convention and the one the three priority rules use.
    """
    problems = []
    processes = []
    empty_rows = 0
    seen = {}

    for index, record in enumerate(records, start=1):
        name_raw = record.get("Process")
        arrival_raw = record.get("Arrival")
        burst_raw = record.get("Burst")
        priority_raw = record.get("Priority")

        if blank(name_raw) and blank(arrival_raw) and blank(burst_raw) and blank(priority_raw):
            empty_rows += 1
            continue

        name = as_text(name_raw)
        where = f"row {index}"
        if name:
            where = f'row {index} ("{name}")'

        row_problems = []
        if not name:
            row_problems.append(f"{where}: the process needs a name.")
        elif name.lower() in seen:
            row_problems.append(
                f'{where}: the name "{name}" is already used in row {seen[name.lower()]}. '
                "Every process needs its own name."
            )

        arrival_ok, arrival = whole_text(arrival_raw)
        if not arrival_ok:
            row_problems.append(
                f"{where}: arrival must be a whole number, 0 or more "
                f"(the cell says {as_text(arrival_raw) or 'nothing'})."
            )
        elif arrival < 0:
            row_problems.append(f"{where}: arrival cannot be negative (it says {arrival}).")

        burst_ok, burst = whole_text(burst_raw)
        if not burst_ok:
            row_problems.append(
                f"{where}: burst must be a whole number, 1 or more "
                f"(the cell says {as_text(burst_raw) or 'nothing'})."
            )
        elif burst < 1:
            row_problems.append(f"{where}: burst must be at least 1 (it says {burst}).")

        priority_ok, priority = whole_text(priority_raw)
        if not priority_ok:
            row_problems.append(
                f"{where}: priority must be a whole number, 0 or more, the smallest number first "
                f"(the cell says {as_text(priority_raw) or 'nothing'})."
            )
        elif priority < 0:
            row_problems.append(f"{where}: priority cannot be negative (it says {priority}).")

        if row_problems:
            problems.extend(row_problems)
            continue

        if name.lower() not in seen:
            seen[name.lower()] = index
        processes.append((name, arrival, burst, priority))

    if not problems and not processes:
        problems.append(
            "There is no process in the table. Add at least one row, or press "
            "**Restore the sample data**."
        )

    return processes, problems, empty_rows


def color_for(name, order):
    if name is None:
        return "#7E8BA8"
    return PALETTE[order.index(name) % len(PALETTE)]


def metrics(processes, timeline):
    """Start, finish, waiting, turnaround and response for every process.

    Everything is read off the timeline the rule produced, so the table and
    the bar above it cannot disagree:
      start      = the first moment the process is on the CPU
      finish     = the last moment it leaves the CPU
      waiting    = turnaround - burst (the time it was ready but not running)
      turnaround = finish - arrival
      response   = start - arrival

    Waiting is worked out as turnaround - burst, not as start - arrival,
    because a preemptive rule can pause a process after it has started: the
    two ways agree only when the process runs in one piece.

    The numbers come from cpu_scheduler.metrics, so the page and the terminal
    version can never disagree about the same timeline.
    """
    rows = []
    for row in cpu_scheduler.metrics(processes, timeline):
        rows.append(
            {
                "Process": row["name"],
                "Arrival": row["arrival"],
                "Burst": row["burst"],
                "Priority": row["priority"],
                "Start": row["start"],
                "Finish": row["finish"],
                "Wait": row["wait"],
                "Turnaround": row["turnaround"],
                "Response": row["response"],
            }
        )
    return rows


def average(rows, key):
    """The mean of one column, or 0.0 when the table is empty."""
    if not rows:
        return 0.0
    return sum(r[key] for r in rows) / len(rows)


def running_at(timeline, moment):
    """The process on the CPU during the unit of time that starts at `moment`."""
    for name, start, end in timeline:
        if start <= moment < end:
            return name
    return None


def first_split(timeline_a, timeline_b):
    """The first unit of time where two timelines disagree about who runs."""
    end = max([e for _n, _s, e in timeline_a] + [e for _n, _s, e in timeline_b])
    for moment in range(end):
        if running_at(timeline_a, moment) != running_at(timeline_b, moment):
            return moment
    return None


def remaining_at(timeline, name, moment):
    """How much CPU time `name` still needs at `moment`, according to this timeline."""
    return sum(end - max(start, moment) for n, start, end in timeline if n == name and end > moment)


def resumed_note(timeline):
    """The processes that were paused: when they lost the CPU, and when they got it back."""
    pieces = {}
    for name, start, end in timeline:
        if name is not None:
            pieces.setdefault(name, []).append((start, end))
    notes = []
    for name, spans in pieces.items():
        spans.sort()
        for (_start, end), (next_start, _end) in zip(spans, spans[1:]):
            if end < next_start:
                notes.append(f"{name} paused at {end}, back at {next_start}")
    return notes


def bar_html(timeline, total, order, step):
    """One timeline as absolutely positioned blocks on a 0..total scale."""
    parts = ['<div class="os-bar">']

    t = step
    while t < total:
        parts.append(f'<div class="os-grid" style="left:{t / total * 100:.4f}%"></div>')
        t += step

    for index, (name, start, end) in enumerate(timeline):
        left = start / total * 100
        width = (end - start) / total * 100
        delay = f"animation-delay:{index * 0.05:.2f}s;"
        if name is None:
            # Idle time gets its range too, so a gap in the middle reads as a gap.
            if width >= 9:
                idle_label = f"idle &nbsp;{start}-{end}"
            elif width >= 4:
                idle_label = f'idle<br><span class="os-tiny">{start}-{end}</span>'
            else:
                idle_label = "idle"
            parts.append(
                f'<div class="os-seg os-idle" style="left:{left:.4f}%;width:{width:.4f}%;{delay}">'
                f'<span class="os-lab">{idle_label}</span></div>'
            )
            continue
        color = color_for(name, order)
        label = ""
        if width >= 9:
            label = f"{name} &nbsp;{start}-{end}"
        elif width >= 4:
            label = f'{name}<br><span class="os-tiny">{start}-{end}</span>'
        elif width >= 2:
            label = name
        parts.append(
            f'<div class="os-seg" style="left:{left:.4f}%;width:{width:.4f}%;background:{color};{delay}">'
            f'<span class="os-lab">{label}</span></div>'
        )

    parts.append("</div>")

    parts.append('<div class="os-axis">')
    t = 0
    while t <= total:
        parts.append(f'<div class="os-tick" style="left:{t / total * 100:.4f}%">{t}</div>')
        t += step
    if (t - step) != total:
        parts.append(f'<div class="os-tick" style="left:100%">{total}</div>')
    parts.append("</div>")
    return "".join(parts)


def card_html(title, sub, timeline, total, rows, order, step, counted):
    wait_line = "  |  ".join(f"{r['Process']} waits {r['Wait']}" for r in rows)
    resumed = resumed_note(timeline)
    extra = ""
    if resumed:
        extra = '<div class="os-waits">Paused and resumed: ' + "; ".join(resumed) + "</div>"
    return (
        '<div class="os-card">'
        f'<div class="os-rule">{title}</div>'
        f'<div class="os-sub">{sub}</div>'
        + bar_html(timeline, total, order, step)
        + f'<div class="os-waits">{wait_line}  |  average wait <b>{average(rows, "Wait"):.2f}</b></div>'
        + f'<div class="os-waits">average turnaround <b>{average(rows, "Turnaround"):.2f}</b>'
        + f'  |  average response <b>{average(rows, "Response"):.2f}</b>'
        + f'  |  CPU busy <b>{counted["cpu_utilization"]:.0%}</b>'
        + f'  |  throughput <b>{counted["throughput"]:.2f}</b>'
        + f'  |  context switches <b>{counted["context_switches"]}</b></div>'
        + extra
        + "</div>"
    )


def explain_pair(processes, tl_a, tl_b, name_a, name_b, rows_a, rows_b):
    """Two non-preemptive rules: where they part company, and what it cost."""
    moment = first_split(tl_a, tl_b)
    if moment is None:
        return (
            "Both rules produce the same order on this input, so the two bars match. "
            "A shortest-first rule only changes something when a short job is already waiting "
            "at a moment the CPU becomes free."
        )

    first_a = running_at(tl_a, moment)
    first_b = running_at(tl_b, moment)
    if first_a is None or first_b is None:
        return (
            f"The two rules disagree at time {moment}, but at that moment one of them leaves the CPU "
            "idle and the other does not. Compare the two bars at that point."
        )

    finished = {n for n, _s, e in tl_a if n is not None and e <= moment}
    ready = [
        (job["name"], job["arrival"], job["burst"])
        for job in cpu_scheduler.as_jobs(processes)
        if job["arrival"] <= moment and job["name"] not in finished
    ]
    ready_text = ", ".join(f"{n} (needs {b})" for n, _arrival, b in ready)

    lines = [
        f"At time {moment} the CPU is free and the jobs waiting are: {ready_text}.",
        f"{name_a} runs {first_a} and {name_b} runs {first_b}. That single choice is the whole difference "
        "between the two bars: the rule decides who gets the CPU at that moment, not how long anyone runs.",
    ]

    waits_a = {r["Process"]: r["Wait"] for r in rows_a}
    waits_b = {r["Process"]: r["Wait"] for r in rows_b}
    better = [n for n in waits_a if waits_b[n] < waits_a[n]]
    worse = [n for n in waits_a if waits_b[n] > waits_a[n]]
    if better or worse:
        bits = []
        if better:
            bits.append(", ".join(better) + (" wait" if len(better) > 1 else " waits") + " less")
        if worse:
            bits.append(", ".join(worse) + (" wait" if len(worse) > 1 else " waits") + " more")
        lines.append("On waiting time, " + " and ".join(bits) + ".")

    avg_a = average(rows_a, "Wait")
    avg_b = average(rows_b, "Wait")
    if avg_b < avg_a:
        lines.append(
            "The average still goes down, because the time saved is bigger than the time lost. "
            "A shorter average does not mean every process is better off."
        )
    elif avg_b > avg_a:
        lines.append("On this input the average goes up, so the shorter-first rule is not always the win.")
    else:
        lines.append("On this input the average ends up the same.")

    return " ".join(lines)


def explain_preemptive(processes, tl_a, tl_b, name_a, name_b, rows_a, rows_b):
    """SJF vs SRTF: the same shortest-first idea, asked again every unit of time."""
    moment = first_split(tl_a, tl_b)
    if moment is None:
        return (
            f"On this input {name_b} never had a reason to interrupt anyone: no process ever arrived "
            f"needing less time than the one already running, so the timeline is exactly the same as "
            f"{name_a}. Try a short job that arrives while a long one is still running."
        )

    running_a = running_at(tl_a, moment)
    running_b = running_at(tl_b, moment)

    lines = []
    if running_a is None or running_b is None:
        lines.append(f"At time {moment} the two rules disagree about whether the CPU is busy at all.")
    else:
        left_a = remaining_at(tl_b, running_a, moment)
        left_b = remaining_at(tl_b, running_b, moment)
        if left_a > 0:
            lines.append(
                f"At time {moment} {name_a} keeps {running_a} on the CPU: {running_a} is already running "
                f"and {name_a} never interrupts. {name_b} looks at the same moment, sees {running_b} with "
                f"{left_b} left against {left_a} for {running_a}, and switches to {running_b}."
            )
        else:
            lines.append(
                f"At time {moment} {name_a} is still running {running_a}, while {name_b} has already "
                f"finished it and moved on to {running_b}."
            )

    resumed = resumed_note(tl_b)
    if resumed:
        lines.append(
            "That switch is a preemption: " + "; ".join(resumed) + ". Nothing is lost, the paused "
            "process goes back into the queue with the time it has left."
        )

    waits_a = {r["Process"]: r["Wait"] for r in rows_a}
    waits_b = {r["Process"]: r["Wait"] for r in rows_b}
    better = [n for n in waits_a if waits_b[n] < waits_a[n]]
    worse = [n for n in waits_a if waits_b[n] > waits_a[n]]
    if better or worse:
        bits = []
        if better:
            bits.append(", ".join(better) + (" wait" if len(better) > 1 else " waits") + " less")
        if worse:
            bits.append(", ".join(worse) + (" wait" if len(worse) > 1 else " waits") + " more")
        lines.append("On waiting time, " + " and ".join(bits) + ".")

    avg_a = average(rows_a, "Wait")
    avg_b = average(rows_b, "Wait")
    if avg_b < avg_a:
        if worse:
            lines.append(
                "The average goes down, but not for everyone: the jobs that get pushed back pay for it. "
                "With a steady stream of short arrivals or better priorities that job can wait a long "
                "time, and that is the starvation risk of a rule like this one."
            )
        else:
            lines.append("The average goes down and no process waits longer than under the rule before it.")
    elif avg_b > avg_a:
        lines.append("Here the interruptions cost more than they save, so the average goes up.")
    else:
        lines.append("Here the interruptions end up costing exactly what they save.")

    return " ".join(lines)


def units_text(count):
    """'1 unit' or '2 units', so the sentence reads properly."""
    return f"{count} unit" + ("" if count == 1 else "s")


def cpu_rules(quantum):
    """The seven rules the page shows, each with the call that runs it.

    FCFS, SJF and non-preemptive Priority hand a pick function to
    cpu_scheduler.simulate, which runs whoever is picked to the end. SRTF and
    preemptive Priority need the choice made again every unit of time, so they
    use simulate_preemptive. Round Robin and Priority with Round Robin have
    their own queue engine. Every rule returns the same timeline shape, so
    everything below treats the seven the same way.
    """
    rules = [
        {
            "title": RULES_TEXT[0][0],
            "sub": RULES_TEXT[0][1],
            "preemptive": False,
            "remaining": False,
            "run": lambda processes: cpu_scheduler.simulate(processes, cpu_scheduler.fcfs_pick),
        },
        {
            "title": RULES_TEXT[1][0],
            "sub": RULES_TEXT[1][1],
            "preemptive": False,
            "remaining": False,
            "run": lambda processes: cpu_scheduler.simulate(processes, cpu_scheduler.sjf_pick),
        },
    ]
    if NEW_RULES_READY:
        rules.append(
            {
                "title": RULES_TEXT[2][0],
                "sub": RULES_TEXT[2][1],
                "preemptive": True,
                "remaining": True,
                "run": lambda processes: cpu_scheduler.simulate_preemptive(
                    processes, cpu_scheduler.srtf_pick
                ),
            }
        )
        rules.append(
            {
                "title": f"{RULES_TEXT[3][0]} (q={quantum})",
                "sub": RULES_TEXT[3][1].format(quantum=units_text(quantum)),
                "preemptive": True,
                "remaining": False,
                "run": lambda processes: cpu_scheduler.simulate_round_robin(processes, quantum),
            }
        )
        rules.append(
            {
                "title": RULES_TEXT[4][0],
                "sub": RULES_TEXT[4][1],
                "preemptive": False,
                "remaining": False,
                "run": lambda processes: cpu_scheduler.simulate(processes, cpu_scheduler.priority_pick),
            }
        )
        rules.append(
            {
                "title": RULES_TEXT[5][0],
                "sub": RULES_TEXT[5][1],
                "preemptive": True,
                "remaining": True,
                "run": lambda processes: cpu_scheduler.simulate_preemptive(
                    processes, cpu_scheduler.priority_pick
                ),
            }
        )
        rules.append(
            {
                "title": f"{RULES_TEXT[6][0]} (q={quantum})",
                "sub": RULES_TEXT[6][1].format(quantum=units_text(quantum)),
                "preemptive": True,
                "remaining": False,
                "run": lambda processes: cpu_scheduler.simulate_priority_round_robin(
                    processes, quantum
                ),
            }
        )
    return rules


def cpu_sig(processes, quantum):
    return signature([[list(p) for p in processes], quantum])


def cpu_payload(processes, quantum):
    return {
        "sig": cpu_sig(processes, quantum),
        "data": [list(p) for p in processes],
        "quantum": quantum,
    }


def sample_cpu_payload(quantum):
    """The result for the sample data, so the page opens on something to look at."""
    processes, problems, _empty = validate_cpu(sample_cpu_rows())
    return None if problems else cpu_payload(processes, quantum)


def mem_payload(layout, requests):
    return {
        "sig": signature([layout, requests]),
        "layout": [dict(block) for block in layout],
        "requests": [list(request) for request in requests],
    }


def sample_mem_payload():
    layout, layout_problems, _e1 = validate_layout(sample_layout_rows())
    requests, request_problems, _e2 = validate_requests(sample_request_rows())
    if layout_problems or request_problems:
        return None
    return mem_payload(layout, requests)


def cpu_add_row():
    rows = list(st.session_state["cpu_rows"])
    rows.append({"Process": "", "Arrival": "0", "Burst": "1", "Priority": "0"})
    st.session_state["cpu_rows"] = rows
    st.session_state["cpu_rev"] += 1


def cpu_delete_last():
    rows = list(st.session_state["cpu_rows"])
    if rows:
        rows.pop()
    st.session_state["cpu_rows"] = rows
    st.session_state["cpu_rev"] += 1


def cpu_delete_picked():
    pick = st.session_state.get("cpu_del_pick")
    rows = list(st.session_state["cpu_rows"])
    if isinstance(pick, int) and 0 <= pick < len(rows):
        rows.pop(pick)
    st.session_state["cpu_rows"] = rows
    st.session_state["cpu_rev"] += 1


def cpu_restore():
    st.session_state["cpu_rows"] = sample_cpu_rows()
    st.session_state["cpu_rev"] += 1
    st.session_state["cpu_last_run"] = sample_cpu_payload(
        st.session_state.get("cpu_quantum", 2)
    )   # show the sample result again


def explain_turns(processes, tl_a, tl_b, name_a, name_b, rows_a, rows_b, quantum):
    """SRTF vs Round Robin: the shortest average against a fair turn for everyone."""
    moment = first_split(tl_a, tl_b)
    if moment is None:
        return (
            f"On this input {name_b} happens to produce the same timeline as {name_a}: with a quantum of "
            f"{quantum}, every process finishes inside its first turn, so taking turns never comes into it."
        )

    running_a = running_at(tl_a, moment)
    running_b = running_at(tl_b, moment)
    lines = []
    if running_a is None or running_b is None:
        lines.append(f"At time {moment} the two rules disagree about whether the CPU is busy at all.")
    else:
        lines.append(
            f"At time {moment} {name_a} is running {running_a} and {name_b} is running {running_b}. "
            f"{name_b} never asks who is shortest: it gives each process at most {units_text(quantum)} "
            "and then moves to the next one in the queue."
        )

    turns = resumed_note(tl_b)
    if turns:
        lines.append("The hand-overs are: " + "; ".join(turns) + ".")

    response_a = max(r["Response"] for r in rows_a)
    response_b = max(r["Response"] for r in rows_b)
    if response_b < response_a:
        lines.append(
            f"Response time is where {name_b} wins: the last process to get the CPU waits {response_b} "
            f"instead of {response_a}, because no long job can hold it to the end."
        )
    elif response_b > response_a:
        lines.append(
            f"Here even the response time is worse under {name_b}: the last process starts after "
            f"{response_b}, against {response_a} under {name_a}."
        )
    else:
        lines.append(f"Both rules get every process started within {response_a} of its arrival.")

    waits_a = {r["Process"]: r["Wait"] for r in rows_a}
    waits_b = {r["Process"]: r["Wait"] for r in rows_b}
    worse = [n for n in waits_a if waits_b[n] > waits_a[n]]
    if worse:
        lines.append(
            "The price is waiting time: " + ", ".join(worse)
            + (" wait" if len(worse) > 1 else " waits")
            + " longer, because every turn taken by somebody else is time spent in the queue."
        )

    lines.append(
        f"Average waiting time is {average(rows_a, 'Wait'):.2f} under {name_a} and "
        f"{average(rows_b, 'Wait'):.2f} under {name_b}. A bigger quantum means fewer switches and a "
        "timeline closer to FCFS; a smaller one means more switches and quicker first turns."
    )
    return " ".join(lines)


def pair_note(explain, left, right, processes, extra=None):
    """Call one of the explanation functions for a pair of rules."""
    arguments = (
        processes,
        left["timeline"],
        right["timeline"],
        left["title"],
        right["title"],
        left["rows"],
        right["rows"],
    )
    return explain(*arguments) if extra is None else explain(*arguments, extra)


def metrics_table_html(title, rows, order):
    """One rule's numbers, process by process, with the averages underneath."""
    head = (
        "<th>Process</th>"
        '<th class="num">Arrival</th><th class="num">Burst</th><th class="num">Priority</th>'
        '<th class="num">Start</th><th class="num">Finish</th>'
        '<th class="num">Waiting</th><th class="num">Turnaround</th><th class="num">Response</th>'
    )
    body = []
    for r in rows:
        dot = f'<span class="os-dot" style="background:{color_for(r["Process"], order)}"></span>'
        body.append(
            "<tr>"
            f"<td>{dot}{r['Process']}</td>"
            f'<td class="num">{r["Arrival"]}</td>'
            f'<td class="num">{r["Burst"]}</td>'
            f'<td class="num">{r["Priority"]}</td>'
            f'<td class="num">{r["Start"]}</td>'
            f'<td class="num">{r["Finish"]}</td>'
            f'<td class="num">{r["Wait"]}</td>'
            f'<td class="num">{r["Turnaround"]}</td>'
            f'<td class="num">{r["Response"]}</td>'
            "</tr>"
        )
    body.append(
        "<tr>"
        "<td><b>Average</b></td>"
        '<td class="num flat">-</td><td class="num flat">-</td><td class="num flat">-</td>'
        '<td class="num flat">-</td><td class="num flat">-</td>'
        f'<td class="num"><b>{average(rows, "Wait"):.2f}</b></td>'
        f'<td class="num"><b>{average(rows, "Turnaround"):.2f}</b></td>'
        f'<td class="num"><b>{average(rows, "Response"):.2f}</b></td>'
        "</tr>"
    )
    return (
        f'<div class="os-h">{title}</div>'
        f'<table class="os-tbl"><thead><tr>{head}</tr></thead><tbody>{"".join(body)}</tbody></table>'
    )


def compare_table_html(results):
    """Compare mode's table: the two averages and what each rule costs in switches."""
    lowest = {
        key: min(average(r["rows"], key) for r in results) for key in ("Wait", "Turnaround")
    }
    fewest = min(r["counted"]["context_switches"] for r in results)
    head = (
        "<th>Rule</th>"
        '<th class="num">Average waiting</th><th class="num">Average turnaround</th>'
        '<th class="num">Context switches</th>'
    )
    body = []
    for r in results:
        cells = [f"<td>{r['title']}</td>"]
        for key in ("Wait", "Turnaround"):
            value = average(r["rows"], key)
            cls = "num good" if value == lowest[key] else "num"
            cells.append(f'<td class="{cls}">{value:.2f}</td>')
        switches = r["counted"]["context_switches"]
        cls = "num good" if switches == fewest else "num"
        cells.append(f'<td class="{cls}">{switches}</td>')
        body.append("<tr>" + "".join(cells) + "</tr>")
    return (
        f'<table class="os-tbl"><thead><tr>{head}</tr></thead><tbody>{"".join(body)}</tbody></table>'
    )


def compare_chart_html(results):
    """The same two averages as bars, one pair per rule on one shared scale."""
    widest = max(
        max(average(r["rows"], "Wait"), average(r["rows"], "Turnaround")) for r in results
    )
    widest = widest or 1
    parts = [
        '<div class="cmp-key">'
        '<span><span class="os-dot" style="background:#7CB2FF"></span>average waiting</span>'
        '<span><span class="os-dot" style="background:#FFB877"></span>average turnaround</span>'
        "</div>"
    ]
    for r in results:
        wait = average(r["rows"], "Wait")
        turn = average(r["rows"], "Turnaround")
        parts.append(
            '<div class="cmp-row">'
            f'<div class="cmp-lab">{r["title"]}</div>'
            '<div class="cmp-track">'
            f'<div class="cmp-fill" style="top:2px;width:{wait / widest * 100:.2f}%;background:#7CB2FF"></div>'
            f'<div class="cmp-fill" style="bottom:2px;width:{turn / widest * 100:.2f}%;background:#FFB877"></div>'
            "</div>"
            f'<div class="cmp-val">{wait:.2f} / {turn:.2f}</div>'
            "</div>"
        )
    return "".join(parts)


def criteria_table_html(results):
    """The scheduling criteria panel: one row per rule."""
    head = (
        "<th>Rule</th>"
        '<th class="num">CPU utilization</th><th class="num">Throughput</th>'
        '<th class="num">Average turnaround</th><th class="num">Average waiting</th>'
        '<th class="num">Average response</th>'
    )
    body = []
    for r in results:
        counted = r["counted"]
        body.append(
            "<tr>"
            f"<td>{r['title']}</td>"
            f'<td class="num">{counted["cpu_utilization"]:.0%}</td>'
            f'<td class="num">{counted["throughput"]:.2f}</td>'
            f'<td class="num">{counted["avg_turnaround"]:.2f}</td>'
            f'<td class="num">{counted["avg_wait"]:.2f}</td>'
            f'<td class="num">{counted["avg_response"]:.2f}</td>'
            "</tr>"
        )
    return (
        f'<table class="os-tbl"><thead><tr>{head}</tr></thead><tbody>{"".join(body)}</tbody></table>'
    )


def remaining_table_html(processes, timeline, order):
    """The lecture's Remaining column: one row per unit of time.

    Every row is one unit of time, and the numbers are what each process has
    left after that unit. A highlighted row is a moment the process on the CPU
    changes, which is exactly where a preemption shows up.
    """
    jobs = cpu_scheduler.as_jobs(processes)
    names = [job["name"] for job in jobs]
    head = '<th class="num">Time</th><th>On the CPU</th>' + "".join(
        f'<th class="num">{name} left</th>' for name in names
    )
    body = []
    previous = None
    for row in cpu_scheduler.remaining_table(processes, timeline):
        changed = row["running"] != previous
        cells = [
            f'<td class="num">{row["moment"]}-{row["moment"] + 1}</td>',
            f'<td>{row["running"] or "idle"}</td>',
        ]
        for name in names:
            left = row["remaining"][name]
            cls = "num good" if left == 0 else "num"
            cells.append(f'<td class="{cls}">{left}</td>')
        body.append(
            f'<tr class="{"changed" if changed else ""}">' + "".join(cells) + "</tr>"
        )
        previous = row["running"]
    return (
        f'<table class="os-tbl"><thead><tr>{head}</tr></thead><tbody>{"".join(body)}</tbody></table>'
    )


def waits_table_html(processes, results, order):
    """Waiting time under every rule, side by side, the shortest one green."""
    titles = [r["title"] for r in results]
    by_rule = {r["title"]: {row["Process"]: row for row in r["rows"]} for r in results}
    head = (
        '<th>Process</th><th class="num">Arrival</th><th class="num">Burst</th>'
        + "".join(f'<th class="num">Waiting under {t}</th>' for t in titles)
    )
    body = []
    for job in cpu_scheduler.as_jobs(processes):
        name, arrival, burst = job["name"], job["arrival"], job["burst"]
        values = [by_rule[t][name]["Wait"] for t in titles]
        low = min(values)
        one_winner = values.count(low) < len(values)
        dot = f'<span class="os-dot" style="background:{color_for(name, order)}"></span>'
        cells = [
            f"<td>{dot}{name}</td>",
            f'<td class="num">{arrival}</td>',
            f'<td class="num">{burst}</td>',
        ]
        for value in values:
            cls = "num good" if one_winner and value == low else "num"
            cells.append(f'<td class="{cls}">{value}</td>')
        body.append("<tr>" + "".join(cells) + "</tr>")
    return f'<table class="os-tbl"><thead><tr>{head}</tr></thead><tbody>{"".join(body)}</tbody></table>'


def load_case(case_id):
    """Put one lecture case into the process table and run it."""
    case = next(c for c in cpu_scheduler.TEST_CASES if c["id"] == case_id)
    st.session_state["cpu_rows"] = [
        {"Process": name, "Arrival": str(arrival), "Burst": str(burst), "Priority": str(priority)}
        for name, arrival, burst, priority in case["processes"]
    ]
    st.session_state["cpu_rev"] += 1
    st.session_state["cpu_quantum_kept"] = case["quantum"]
    st.session_state["cpu_quantum"] = case["quantum"]
    st.session_state["cpu_last_run"] = cpu_payload(case["processes"], case["quantum"])


def render_convoy():
    """The lecture's two FCFS cases, side by side, as the convoy effect demo."""
    st.markdown(
        '<div class="os-note"><b>The convoy effect.</b> FCFS serves whoever arrived first, so one long '
        "job at the front makes every short job behind it wait. Both runs below use the lecture's three "
        "processes: P1 needs 24 units, P2 and P3 need 3 each. Nothing about the processes changes "
        "between the two runs, only the order they are listed in.</div>",
        unsafe_allow_html=True,
    )
    for case in [c for c in cpu_scheduler.TEST_CASES if c["id"].startswith("convoy")]:
        timeline = cpu_scheduler.simulate(case["processes"], cpu_scheduler.fcfs_pick)
        rows = metrics(case["processes"], timeline)
        order = [job["name"] for job in cpu_scheduler.as_jobs(case["processes"])]
        total = max(end for _name, _start, end in timeline) or 1
        st.markdown(
            '<div class="os-card">'
            f'<div class="os-rule">{case["title"]}</div>'
            f'<div class="os-sub">{case["note"]}</div>'
            + bar_html(timeline, total, order, 2 if total > 16 else 1)
            + f'<div class="os-waits">average waiting <b>{average(rows, "Wait"):.2f}</b>'
            f'  |  average turnaround <b>{average(rows, "Turnaround"):.2f}</b></div>'
            "</div>",
            unsafe_allow_html=True,
        )
        st.write("")


def render_starvation():
    """One low-priority process, ten better ones, with and without aging."""
    demo = cpu_scheduler.starvation_demo(2)
    order = [job["name"] for job in cpu_scheduler.as_jobs(cpu_scheduler.STARVATION_PROCESSES)]
    st.markdown(
        '<div class="os-note"><b>Starvation.</b> LOW has priority 5 and ten processes with priority 1 '
        "arrive behind it. A better number always wins, so a priority rule alone can leave LOW waiting "
        "for as long as new work keeps arriving. <b>Aging</b> answers that: for every 2 units LOW spends "
        "waiting, its priority number drops by one, until it is too important to pass over.</div>",
        unsafe_allow_html=True,
    )
    for key, title, sub in (
        (
            "without",
            "Without aging",
            "Priority alone: LOW waits until every better process has finished.",
        ),
        ("with_aging", "With aging", "The same processes, with aging switched on."),
    ):
        run = demo[key]
        total = max(end for _name, _start, end in run["timeline"]) or 1
        st.markdown(
            '<div class="os-card">'
            f'<div class="os-rule">{title}</div>'
            f'<div class="os-sub">{sub}</div>'
            + bar_html(run["timeline"], total, order, 2)
            + f'<div class="os-waits">LOW first reaches the CPU at <b>{run["first_run"]}</b>'
            f'  |  LOW waits <b>{run["low_wait"]}</b> units'
            f'  |  average waiting <b>{average(run["rows"], "wait"):.2f}</b></div>'
            "</div>",
            unsafe_allow_html=True,
        )
        st.write("")

    st.caption(
        f"Aging here improves a waiting process by one priority number every {demo['step']} units. "
        "Turn it off and LOW is served last; turn it on and it is served at "
        f"{demo['with_aging']['first_run']} instead of {demo['without']['first_run']}."
    )


def render_test_cases():
    """Every lecture case, run, with pass or fail against the lecture's answer."""
    checks = cpu_scheduler.check_cases()
    passed = sum(1 for check in checks if check["ok"])
    st.markdown(
        '<div class="os-note">Each case is built in, with the answer the lecture gives for it. The app '
        "runs the case and compares its own numbers with that answer: "
        f"<b>{passed} of {len(checks)} checks pass</b>. A case that fails means a rule has drifted, "
        "not that the expected number should be changed.</div>",
        unsafe_allow_html=True,
    )
    for case in cpu_scheduler.TEST_CASES:
        rows = [check for check in checks if check["case"] == case["title"]]
        body = []
        for check in rows:
            mark = (
                '<span class="case-pass">pass</span>'
                if check["ok"]
                else '<span class="case-fail">FAIL</span>'
            )
            body.append(
                "<tr>"
                f"<td>{check['rule']}</td>"
                f"<td>{check['measure']}</td>"
                f'<td class="num">{check["expected"]:.2f}</td>'
                f'<td class="num">{check["got"]:.2f}</td>'
                f"<td>{mark}</td>"
                "</tr>"
            )
        st.markdown(f'<div class="os-h">{case["title"]}</div>', unsafe_allow_html=True)
        st.markdown(f'<div class="os-sub">{case["note"]}</div>', unsafe_allow_html=True)
        st.markdown(
            '<table class="os-tbl"><thead><tr><th>Rule</th><th>Measure</th>'
            '<th class="num">Expected</th><th class="num">The app gives</th><th>Result</th>'
            f'</tr></thead><tbody>{"".join(body)}</tbody></table>',
            unsafe_allow_html=True,
        )
        st.button(
            "Load this case into the table above",
            key="load_case_" + case["id"],
            on_click=load_case,
            args=(case["id"],),
        )


def render_extra_panels(processes, quantum):
    """The three demonstrations that sit under a run."""
    st.markdown("---", unsafe_allow_html=True)
    with st.expander("The convoy effect: the same three processes in two orders"):
        render_convoy()
    with st.expander("Starvation and aging"):
        render_starvation()
    with st.expander("The lecture test cases, with their expected answers"):
        render_test_cases()


def run_all_rules(processes, quantum):
    """Run every rule on the same processes, with its numbers and its timeline.

    The CPU section and the dashboard both call this, so the two can never
    disagree about the same input.
    """
    results = []
    for rule in cpu_rules(quantum):
        timeline = rule["run"](processes)
        results.append(
            {
                "title": rule["title"],
                "sub": rule["sub"],
                "preemptive": rule["preemptive"],
                "remaining": rule["remaining"],
                "timeline": timeline,
                "rows": metrics(processes, timeline),
                "counted": cpu_scheduler.criteria(processes, timeline),
            }
        )
    return results


def render_cpu_results(processes, quantum):
    order = [job["name"] for job in cpu_scheduler.as_jobs(processes)]
    results = run_all_rules(processes, quantum)

    total = max(end for r in results for _name, _start, end in r["timeline"])
    total = max(total, 1)
    step = 1 if total <= 16 else max(1, round(total / 12))

    legend = "".join(
        f'<span><span class="os-dot" style="background:{color_for(job["name"], order)}"></span>'
        f'{job["name"]}: arrives {job["arrival"]}, needs {job["burst"]}, '
        f'priority {job["priority"]}</span>'
        for job in cpu_scheduler.as_jobs(processes)
    )
    st.markdown(f'<div class="os-legend">{legend}</div>', unsafe_allow_html=True)

    compare = st.toggle(
        "Compare mode: every rule on this input, with the averages as bars",
        value=True,
        key="cpu_compare",
        help="Runs all seven rules on the same processes and lines up their averages and the "
             "number of context switches each one costs.",
    )
    if compare:
        st.markdown('<div class="os-h">Compare mode</div>', unsafe_allow_html=True)
        st.markdown(compare_table_html(results), unsafe_allow_html=True)
        st.markdown(compare_chart_html(results), unsafe_allow_html=True)
        st.caption(
            "Both bars in a row use the same scale across every rule: blue is average waiting time, "
            "amber is average turnaround time. Green marks the best rule in each column. A context "
            "switch is one change of the process holding the CPU."
        )

    for r in results:
        st.markdown(
            card_html(
                r["title"], r["sub"], r["timeline"], total, r["rows"], order, step, r["counted"]
            ),
            unsafe_allow_html=True,
        )
        if r["remaining"]:
            st.markdown(
                '<div class="os-h" style="margin-top:10px">The Remaining column, unit by unit</div>',
                unsafe_allow_html=True,
            )
            st.markdown(
                remaining_table_html(processes, r["timeline"], order), unsafe_allow_html=True
            )
            st.caption(
                "One row per unit of time, and the number is what each process has left after that "
                "unit. The highlighted rows are the moments the process on the CPU changes: that is "
                "where a preemption shows."
            )
        st.write("")

    st.markdown('<div class="os-h">Scheduling criteria</div>', unsafe_allow_html=True)
    st.markdown(criteria_table_html(results), unsafe_allow_html=True)
    st.caption(
        "CPU utilization is the time the CPU was busy over the span from the first arrival to the last "
        "finish. Throughput is processes finished per unit of that span. Waiting = turnaround - burst, "
        "turnaround = finish - arrival, response = first time on the CPU - arrival."
    )

    st.markdown('<div class="os-h">Every process, every measure</div>', unsafe_allow_html=True)
    for r in results:
        st.markdown(metrics_table_html(r["title"], r["rows"], order), unsafe_allow_html=True)
        st.write("")

    st.markdown('<div class="os-h">Waiting time, process by process</div>', unsafe_allow_html=True)
    st.markdown(waits_table_html(processes, results, order), unsafe_allow_html=True)
    st.caption("Green marks the shortest wait for that process. Two rules that tie are both marked.")

    st.markdown('<div class="os-h">What changed, in words</div>', unsafe_allow_html=True)
    pairs = [
        (results[0], results[1], pair_note(explain_pair, results[0], results[1], processes)),
    ]
    if len(results) > 2:
        pairs.append(
            (results[1], results[2], pair_note(explain_preemptive, results[1], results[2], processes))
        )
    if len(results) > 3:
        pairs.append(
            (results[2], results[3],
             pair_note(explain_turns, results[2], results[3], processes, quantum))
        )
    if len(results) > 5:
        pairs.append(
            (results[4], results[5], pair_note(explain_preemptive, results[4], results[5], processes))
        )
    if len(results) > 6:
        pairs.append(
            (results[5], results[6],
             pair_note(explain_turns, results[5], results[6], processes, quantum))
        )
    for left, right, note in pairs:
        st.markdown(
            f'<div class="os-h" style="margin-top:14px">{left["title"]} vs {right["title"]}</div>',
            unsafe_allow_html=True,
        )
        st.markdown('<div class="os-note">' + note + "</div>", unsafe_allow_html=True)

    st.caption(
        "The rules come from cpu_scheduler.py in this folder; the processes above are yours. "
        "Nothing is saved: the file keeps its own sample list."
    )

def switch_points(timeline):
    """Every moment the process on the CPU changes: (moment, from, to)."""
    points = []
    previous = None
    for name, start, _end in timeline:
        if name != previous:
            points.append((start, previous, name))
            previous = name
    return points


def dashboard_table_html(results):
    """Every headline number for every rule, the best in each column green."""
    columns = [
        ("Wait", "Average waiting", "low"),
        ("Turnaround", "Average turnaround", "low"),
        ("Response", "Average response", "low"),
    ]
    counted_columns = [
        ("cpu_utilization", "CPU utilization", "high"),
        ("throughput", "Throughput", "high"),
        ("context_switches", "Context switches", "low"),
    ]
    best = {}
    for key, _label, way in columns:
        values = [average(r["rows"], key) for r in results]
        best[key] = min(values) if way == "low" else max(values)
    for key, _label, way in counted_columns:
        values = [r["counted"][key] for r in results]
        best[key] = min(values) if way == "low" else max(values)

    head = "<th>Rule</th>" + "".join(
        f'<th class="num">{label}</th>' for _k, label, _w in columns
    ) + "".join(f'<th class="num">{label}</th>' for _k, label, _w in counted_columns)
    body = []
    for r in results:
        cells = [f"<td>{r['title']}</td>"]
        for key, _label, _way in columns:
            value = average(r["rows"], key)
            cls = "num good" if value == best[key] else "num"
            cells.append(f'<td class="{cls}">{value:.2f}</td>')
        for key, _label, _w in counted_columns:
            value = r["counted"][key]
            if key == "cpu_utilization":
                shown = f"{value:.0%}"
            elif key == "throughput":
                shown = f"{value:.2f}"
            else:
                shown = f"{value}"
            cls = "num good" if value == best[key] else "num"
            cells.append(f'<td class="{cls}">{shown}</td>')
        body.append("<tr>" + "".join(cells) + "</tr>")
    return (
        f'<table class="os-tbl"><thead><tr>{head}</tr></thead><tbody>{"".join(body)}</tbody></table>'
    )


def names_in_a_row(names):
    """'A', 'A and B', or 'A, B and C', so a sentence reads properly."""
    names = list(names)
    if len(names) == 1:
        return names[0]
    if len(names) == 2:
        return f"{names[0]} and {names[1]}"
    return ", ".join(names[:-1]) + f" and {names[-1]}"


def kpi_cards_html(results):
    """The four headline cards: who wins, and whether anyone else ties."""
    def values_for(key):
        if key in ("Wait", "Turnaround"):
            return [(r["title"], average(r["rows"], key)) for r in results]
        return [(r["title"], r["counted"][key]) for r in results]

    cards = []
    for label, key, way, percent in (
        ("Best average waiting", "Wait", "low", False),
        ("Best average turnaround", "Turnaround", "low", False),
        ("Best CPU utilization", "cpu_utilization", "high", True),
        ("Fewest context switches", "context_switches", "low", False),
    ):
        values = values_for(key)
        ordered = sorted(values, key=lambda pair: pair[1], reverse=(way == "high"))
        value = ordered[0][1]
        tied = [name for name, number in values if number == value]
        shown = f"{value:.0%}" if percent else f"{value:.2f}"
        if len(tied) == len(values):
            tail = f"every rule ties at {shown}"
        elif len(tied) > 1:
            tail = f"{names_in_a_row(tied)}, tied"
        else:
            tail = tied[0]
        cards.append(
            '<div class="kpi">'
            f'<div class="kpi-lab">{label}</div>'
            f'<div class="kpi-val">{shown}</div>'
            f'<div class="kpi-sub">{tail}</div>'
            "</div>"
        )
    return '<div class="kpi-row">' + "".join(cards) + "</div>"


def winner_sentences(results):
    """The winner on each measure, named plainly."""
    lines = []
    for label, key in (
        ("average waiting time", "Wait"),
        ("average turnaround time", "Turnaround"),
        ("average response time", "Response"),
    ):
        values = [(r["title"], average(r["rows"], key)) for r in results]
        best_value = min(value for _name, value in values)
        worst_value = max(value for _name, value in values)
        if best_value == worst_value:
            lines.append(f"On {label} every rule ties at {best_value:.2f}.")
            continue
        best = [name for name, value in values if value == best_value]
        worst = [name for name, value in values if value == worst_value]
        best_verb = "is" if len(best) == 1 else "are"
        worst_verb = "is" if len(worst) == 1 else "are"
        lines.append(
            f"On {label} {names_in_a_row(best)} {best_verb} best at {best_value:.2f} and "
            f"{names_in_a_row(worst)} {worst_verb} worst at {worst_value:.2f}."
        )

    fastest = max(results, key=lambda r: r["counted"]["throughput"])
    fewest = min(results, key=lambda r: r["counted"]["context_switches"])
    lines.append(
        f"{fastest['title']} finishes the set soonest, at {fastest['counted']['throughput']:.2f} "
        f"processes per unit of time, and {fewest['title']} changes the CPU least, "
        f"{fewest['counted']['context_switches']} times."
    )
    return lines


def busy_idle_html(counted):
    """One bar: the share of the span the CPU was busy, and the share it was idle."""
    busy = counted["busy"]
    span = counted["span"] or 1
    idle = max(span - busy, 0)
    return (
        '<div class="stack">'
        f'<div style="width:{busy / span * 100:.2f}%;background:#5EE39B"></div>'
        f'<div style="width:{idle / span * 100:.2f}%;background:rgba(255,255,255,0.10)"></div>'
        "</div>"
        f'<div class="os-waits">busy <b>{busy}</b> of {span} units '
        f'(<b>{counted["cpu_utilization"]:.0%}</b>), idle <b>{idle}</b></div>'
    )


def render_dashboard_tab():
    st.title("OS Replay: Dashboard")
    st.caption(
        "Every rule on the process set from the CPU section, in one place: the headline numbers, "
        "which rule wins on which measure, and where the time goes."
    )

    if cpu_scheduler is None:
        st.warning(
            "cpu_scheduler.py could not be loaded from this folder, so there is nothing to analyse. "
            "Keep cpu_scheduler.py next to app_v6.py. (" + str(CPU_PROBLEM) + ")"
        )
        return

    rows = st.session_state.get("cpu_rows") or sample_cpu_rows()
    processes, problems, _empty = validate_cpu(rows)
    if problems:
        st.warning(
            "The process table in the CPU section still has rows that need fixing, so the dashboard "
            "is showing the sample data instead. Fix those rows and come back.",
            icon="⚠️",
        )
        processes, _problems, _empty = validate_cpu(sample_cpu_rows())

    quantum = int(st.session_state.get("cpu_quantum_kept", 2) or 2)
    results = run_all_rules(processes, quantum)
    order = [job["name"] for job in cpu_scheduler.as_jobs(processes)]

    legend = "".join(
        f'<span><span class="os-dot" style="background:{color_for(job["name"], order)}"></span>'
        f'{job["name"]}: arrives {job["arrival"]}, needs {job["burst"]}, '
        f'priority {job["priority"]}</span>'
        for job in cpu_scheduler.as_jobs(processes)
    )
    st.markdown(f'<div class="os-legend">{legend}</div>', unsafe_allow_html=True)
    st.caption(f"{len(processes)} processes, Round Robin quantum {quantum}, seven rules.")

    st.markdown(kpi_cards_html(results), unsafe_allow_html=True)

    st.markdown('<div class="os-h">Every rule, every headline number</div>', unsafe_allow_html=True)
    st.markdown(dashboard_table_html(results), unsafe_allow_html=True)
    st.caption(
        "Green is the best value in that column. Waiting = turnaround - burst, turnaround = finish - "
        "arrival, response = first time on the CPU - arrival. Utilization and throughput are measured "
        "over the span from the first arrival to the last finish."
    )

    st.markdown('<div class="os-h">Which rule wins</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="os-note">' + " ".join(winner_sentences(results)) + "</div>",
        unsafe_allow_html=True,
    )

    st.markdown(
        '<div class="os-h">Average waiting and turnaround, as bars</div>', unsafe_allow_html=True
    )
    st.markdown(compare_chart_html(results), unsafe_allow_html=True)
    st.caption("Blue is average waiting time, amber is average turnaround time, on one shared scale.")

    st.markdown('<div class="os-h">Waiting time, process by process</div>', unsafe_allow_html=True)
    st.markdown(waits_table_html(processes, results, order), unsafe_allow_html=True)
    heaviest_name, heaviest_wait = max(
        (
            (
                job["name"],
                max(
                    next(row for row in r["rows"] if row["Process"] == job["name"])["Wait"]
                    for r in results
                ),
            )
            for job in cpu_scheduler.as_jobs(processes)
        ),
        key=lambda pair: pair[1],
    )
    st.caption(
        f"The heaviest single wait is {heaviest_name} at {heaviest_wait} units. When one process sits "
        "far above the others in its row, that process is carrying the cost of the rule."
    )

    st.markdown('<div class="os-h">Busy, idle and the switches</div>', unsafe_allow_html=True)
    chosen = st.selectbox(
        "Rule to look at in detail",
        options=[r["title"] for r in results],
        index=0,
        key="dash_rule",
        help="The busy share, the switches and the per-process table below all follow this choice.",
    )
    picked = next(r for r in results if r["title"] == chosen)
    st.markdown(busy_idle_html(picked["counted"]), unsafe_allow_html=True)

    points = switch_points(picked["timeline"])
    if points:
        described = "; ".join(
            f"{moment}: {before or 'idle'} to {after or 'idle'}"
            for moment, before, after in points
        )
        st.markdown(
            f'<div class="os-waits">The CPU changed hands at {described}.</div>',
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            '<div class="os-waits">The CPU never changed hands on this input.</div>',
            unsafe_allow_html=True,
        )

    st.markdown(
        f'<div class="os-h">{picked["title"]}, process by process</div>', unsafe_allow_html=True
    )
    st.markdown(metrics_table_html(picked["title"], picked["rows"], order), unsafe_allow_html=True)
    st.caption(
        "These are the same numbers the CPU section shows for this rule on this input; both read "
        "them from cpu_scheduler.py."
    )


def render_cpu_tab():
    st.title("OS Replay: CPU scheduling")
    st.caption(
        "Type your own processes below, then press Run. All the bars use the same "
        "time scale, so a block that sits further left really started earlier."
    )

    if cpu_scheduler is None:
        st.warning(
            "cpu_scheduler.py could not be loaded from this folder, so the CPU section has nothing to draw. "
            "Keep cpu_scheduler.py next to app_v6.py. (" + str(CPU_PROBLEM) + ")"
        )
        return

    if not NEW_RULES_READY:
        st.warning(
            "The cpu_scheduler.py in this folder is the older copy: it has no SRTF and no Round Robin, so "
            "only FCFS and SJF are shown. Copy the new cpu_scheduler.py next to app_v6.py to get them.",
            icon="⚠️",
        )

    if "cpu_rows" not in st.session_state:
        st.session_state["cpu_rows"] = sample_cpu_rows()
        st.session_state["cpu_rev"] = 0
    if "cpu_last_run" not in st.session_state:
        # First visit: draw the sample straight away, so the page is never blank.
        st.session_state["cpu_last_run"] = sample_cpu_payload(2)

    st.markdown('<div class="os-h">Your processes</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="os-help">'
        "<b>To change a number:</b> click the cell, type the new value, press <kbd>Enter</kbd>. "
        "Arrival, burst and priority are whole numbers: type digits only, so 2.5 is refused with a "
        "message instead of being rounded. <b>The smallest priority number runs first.</b><br>"
        "<b>To add a row:</b> press <b>Add a process</b>, or click the <b>+</b> at the bottom of the table.<br>"
        "<b>To delete a row:</b> choose it in <b>Row to delete</b> and press <b>Delete that row</b>, "
        "or tick the box on the left of the row and click the bin icon above the table.<br>"
        "<b>To start over:</b> press <b>Restore the sample data</b>."
        "</div>",
        unsafe_allow_html=True,
    )

    edited = st.data_editor(
        cpu_frame(st.session_state["cpu_rows"]),
        num_rows="dynamic",
        hide_index=True,
        use_container_width=True,
        key=f"cpu_editor_{st.session_state['cpu_rev']}",
        column_config={
            "Process": st.column_config.TextColumn("Process", help="Any name, e.g. P1 or A."),
            "Arrival": st.column_config.TextColumn(
                "Arrival", help="When the process arrives: a whole number, 0 or more. 2.5 is refused, not rounded."
            ),
            "Burst": st.column_config.TextColumn(
                "Burst", help="How much CPU time it needs: a whole number, 1 or more."
            ),
            "Priority": st.column_config.TextColumn(
                "Priority",
                help="The priority number: a whole number, 0 or more. The SMALLEST number is the "
                     "highest priority, which is the lecture's convention.",
            ),
        },
    )
    records = edited.to_dict("records")
    st.session_state["cpu_rows"] = records

    c1, c2, c3 = st.columns(3)
    c1.button("Add a process", on_click=cpu_add_row, use_container_width=True, key="cpu_add")
    c2.button("Delete the last row", on_click=cpu_delete_last, use_container_width=True, key="cpu_del_last")
    c3.button("Restore the sample data", on_click=cpu_restore, use_container_width=True, key="cpu_restore")

    labels = [
        f'Row {i}: {as_text(r.get("Process")) or "(no name)"}'
        for i, r in enumerate(records, start=1)
    ]
    d1, d2 = st.columns([3, 1])
    with d1:
        st.selectbox(
            "Row to delete",
            options=list(range(len(records))),
            format_func=lambda i: labels[i],
            key="cpu_del_pick",
        )
    with d2:
        st.button(
            "Delete that row",
            on_click=cpu_delete_picked,
            disabled=not records,
            use_container_width=True,
            key="cpu_del_picked",
        )

    st.caption(
        "These edits live in this open page only. Pressing Run, Add or Delete keeps them; "
        "reloading the page or closing the app brings the sample back, and nothing is written to your files."
    )

    processes, problems, empty_rows = validate_cpu(records)

    if empty_rows:
        st.info(
            f"{empty_rows} completely empty row(s) in the table were ignored. "
            "Fill them in, or delete them.",
            icon="ℹ️",
        )
    if problems:
        problems_box(problems)

    # The quantum is kept outside the widget as well, so that leaving this
    # section and coming back shows the number you set, not the default.
    if "cpu_quantum_kept" not in st.session_state:
        st.session_state["cpu_quantum_kept"] = 2

    q1, q2 = st.columns([1, 3])
    with q1:
        quantum = st.number_input(
            "Round Robin quantum",
            min_value=1,
            max_value=50,
            value=int(st.session_state["cpu_quantum_kept"]),
            step=1,
            key="cpu_quantum",
            help="How many units of time one process may run before the CPU moves to the next one. "
                 "Only Round Robin uses it.",
        )
        st.session_state["cpu_quantum_kept"] = int(quantum)
    with q2:
        st.caption(
            "The quantum only changes Round Robin. Press **Run the simulation** after changing it; the "
            "result below is always from the last run."
        )

    if st.button("Run the simulation", type="primary", disabled=bool(problems), key="cpu_run"):
        st.session_state["cpu_last_run"] = cpu_payload(processes, quantum)

    st.markdown('<div class="os-h">Result</div>', unsafe_allow_html=True)

    run = st.session_state.get("cpu_last_run")
    if run is None:
        if not problems:
            st.info("Press **Run the simulation** to draw the result for this data.")
        return

    stored = [tuple(p) for p in run["data"]]
    if problems:
        st.warning(
            "The table still has rows that need fixing, so those rows are not in the pictures below: "
            "they show the **last run**. Fix the rows, then press **Run the simulation**.",
            icon="⏳",
        )
    elif cpu_sig(processes, quantum) != run["sig"]:
        st.warning(
            "The table changed after this run, so the pictures below are from the **last run**, "
            "not from what you see above. Press **Run the simulation** to update them.",
            icon="⏳",
        )
    render_cpu_results(stored, run["quantum"])
    render_extra_panels(stored, run["quantum"])


# ===========================================================================
# Memory section - editable layout and requests
# ===========================================================================

LAYOUT_COLUMNS = ["Block", "Size", "Free"]
REQUEST_COLUMNS = ["Request", "Needs"]


def sample_layout_rows():
    return [
        {"Block": block["name"], "Size": block["size"], "Free": bool(block["free"])}
        for block in memory_demo.MEMORY
    ]


def sample_request_rows():
    return [{"Request": name, "Needs": size} for name, size in memory_demo.REQUESTS]


def layout_frame(rows):
    return pd.DataFrame(
        [
            {
                "Block": as_text(r.get("Block")),
                "Size": as_text(r.get("Size")),
                "Free": bool(r.get("Free")) if not blank(r.get("Free")) else False,
            }
            for r in rows
        ],
        columns=LAYOUT_COLUMNS,
    )


def request_frame(rows):
    return pd.DataFrame(
        [
            {"Request": as_text(r.get("Request")), "Needs": as_text(r.get("Needs"))}
            for r in rows
        ],
        columns=REQUEST_COLUMNS,
    )


def validate_layout(records):
    """(layout, problems, empty_rows) for the starting memory."""
    problems = []
    layout = []
    empty_rows = 0

    for index, record in enumerate(records, start=1):
        name_raw = record.get("Block")
        size_raw = record.get("Size")
        free_raw = record.get("Free")

        if blank(name_raw) and blank(size_raw):
            empty_rows += 1
            continue

        is_free = bool(free_raw) if not blank(free_raw) else False
        name = as_text(name_raw)
        where = f"block row {index}"
        if name and not is_free:
            where = f'block row {index} ("{name}")'

        row_problems = []
        size_ok, size = whole_text(size_raw)
        if not size_ok:
            row_problems.append(
                f"{where}: size must be a whole number, 1 or more "
                f"(the cell says {as_text(size_raw) or 'nothing'})."
            )
        elif size < 1:
            row_problems.append(f"{where}: size must be at least 1 (it says {size}).")

        if not is_free and not name:
            row_problems.append(
                f"{where}: an occupied block needs a name. Tick Free to make it a hole instead."
            )

        if row_problems:
            problems.extend(row_problems)
            continue

        layout.append({"name": name, "size": size, "free": is_free})

    if not problems and not layout:
        problems.append(
            "The starting memory has no block at all. Add rows to the first table, or press "
            "**Restore the sample data**."
        )

    # Two free rows next to each other are one continuous run of addresses, not
    # two holes. Merge them, so deleting a block does not invent fragmentation.
    merged = []
    for block in layout:
        if block["free"] and merged and merged[-1]["free"]:
            merged[-1]["size"] += block["size"]
        else:
            merged.append(dict(block))

    return merged, problems, empty_rows


def validate_requests(records):
    """(requests, problems, empty_rows) for the allocation requests."""
    problems = []
    requests = []
    empty_rows = 0

    for index, record in enumerate(records, start=1):
        name_raw = record.get("Request")
        need_raw = record.get("Needs")

        if blank(name_raw) and blank(need_raw):
            empty_rows += 1
            continue

        name = as_text(name_raw)
        where = f"request row {index}"
        if name:
            where = f'request row {index} ("{name}")'

        row_problems = []
        if not name:
            row_problems.append(f"{where}: the request needs a name (P1, P2, ...).")

        need_ok, need = whole_text(need_raw)
        if not need_ok:
            row_problems.append(
                f"{where}: needs must be a whole number, 1 or more "
                f"(the cell says {as_text(need_raw) or 'nothing'})."
            )
        elif need < 1:
            row_problems.append(f"{where}: needs must be at least 1 (it says {need}).")

        if row_problems:
            problems.extend(row_problems)
            continue

        requests.append((name, need))

    return requests, problems, empty_rows


def mem_colors(layout, requests):
    """One fixed color per block name, so a name keeps its color everywhere."""
    colors = {}
    names = [block["name"] for block in layout if not block["free"] and block["name"]]
    names += [name for name, _size in requests]
    for name in names:
        if name in colors:
            continue
        if name in SYSTEM_COLORS:
            colors[name] = SYSTEM_COLORS[name]
        else:
            colors[name] = REQUEST_COLORS[len(colors) % len(REQUEST_COLORS)]
    return colors


def total_units(memory):
    return sum(block["size"] for block in memory)


def holes_of(memory):
    """[(start address, size)] for every free hole, in address order."""
    holes = []
    address = 0
    for block in memory:
        if block["free"]:
            holes.append((address, block["size"]))
        address += block["size"]
    return holes


def collect_steps(layout, requests):
    """Walk the requests through memory_demo's own allocate() and keep every state.

    memory_demo is imported, not edited: its allocate() decides placement and
    prints its message, exactly like the terminal version. We only copy what
    it produced so the page can draw it. find_hole() gives the numbers used
    in the explanation, so the words and the picture cannot disagree.
    """
    memory = [dict(block) for block in layout]
    steps = []

    for name, size in requests:
        before = [dict(block) for block in memory]
        holes_before = holes_of(before)

        chosen = memory_demo.find_hole(before, size) if size > 0 else None
        chosen_start = chosen_hole = None
        if chosen is not None:
            chosen_start = sum(block["size"] for block in before[:chosen])
            chosen_hole = before[chosen]["size"]

        captured = io.StringIO()
        with contextlib.redirect_stdout(captured):
            placed = memory_demo.allocate(memory, name, size)
        said = [line.strip() for line in captured.getvalue().splitlines() if line.strip()]

        steps.append(
            {
                "name": name,
                "size": size,
                "before": before,
                "after": [dict(block) for block in memory],
                "holes_before": holes_before,
                "chosen_start": chosen_start,
                "chosen_hole": chosen_hole,
                "placed": placed,
                "said": said,
            }
        )

    return steps, memory


def mem_bar_html(memory, total, step, colors):
    """One memory layout as blocks on a 0..total address scale."""
    parts = ['<div class="mem-bar">']

    t = step
    while t < total:
        parts.append(f'<div class="mem-grid" style="left:{t / total * 100:.4f}%"></div>')
        t += step

    address = 0
    for index, block in enumerate(memory):
        delay = f"animation-delay:{index * 0.05:.2f}s;"
        start = address
        end = address + block["size"]
        address = end
        left = start / total * 100
        width = block["size"] / total * 100
        units = memory_demo.units(block["size"])
        # A one-unit block is too narrow for "9-10 - 1 unit", so it shows the
        # address range only.
        if block["size"] < 2:
            detail = f"{start}-{end}"
        else:
            detail = f"{start}-{end} - {block['size']} {units}"
        if block["free"]:
            label = f'<span class="mem-name">free</span><span class="mem-rng">{detail}</span>'
            parts.append(
                f'<div class="mem-seg mem-free" style="left:{left:.4f}%;width:{width:.4f}%;{delay}">{label}</div>'
            )
        else:
            label = f'<span class="mem-name">{block["name"]}</span><span class="mem-rng">{detail}</span>'
            parts.append(
                f'<div class="mem-seg" style="left:{left:.4f}%;width:{width:.4f}%;{delay}'
                f'background:{colors.get(block["name"], "#8FA0C0")}">{label}</div>'
            )

    parts.append("</div>")

    parts.append('<div class="mem-axis">')
    t = 0
    while t <= total:
        parts.append(f'<div class="mem-tick" style="left:{t / total * 100:.4f}%">{t}</div>')
        t += step
    if (t - step) != total:
        parts.append(f'<div class="mem-tick" style="left:100%">{total}</div>')
    parts.append("</div>")
    return "".join(parts)


def why_text(step):
    """The reason for the result, built from the numbers of this step."""
    name, size = step["name"], step["size"]
    units = memory_demo.units
    holes = step["holes_before"]
    free_total = sum(s for _start, s in holes)

    if not step["placed"]:
        sizes = [s for _start, s in holes]
        biggest = max(sizes) if sizes else 0
        if size <= 0:
            return f"{name} asked for {size} {units(size)}, which is not a real request, so nothing was placed."

        # Which occupied blocks sit between the first and the last hole.
        memory = step["before"]
        first_free = last_free = None
        spans = []
        for index, block in enumerate(memory):
            if block["free"]:
                if first_free is None:
                    first_free = index
                last_free = index
        if first_free is not None and last_free is not None:
            for index in range(first_free, last_free + 1):
                if not memory[index]["free"]:
                    spans.append(memory[index]["name"])

        hole_text = " and ".join(str(s) for s in sizes)
        if not holes:
            return (
                f"Nothing is free right now, so there is no hole at all. {name} asks for {size} "
                f"{units(size)} and is rejected; the layout below is exactly the same as above."
            )
        where = (
            f"{len(holes)} separate holes ({hole_text})" if len(holes) > 1 else f"one hole ({hole_text})"
        )
        if free_total < size:
            return (
                f"Free space is {free_total} {units(free_total)}, in {where}, and {name} needs {size}. "
                "The free space is already smaller than the request, so there is nothing to look for: "
                f"{name} is rejected and the layout below is exactly the same as above."
            )
        if free_total == size:
            return (
                f"Free space is exactly {size} {units(size)}, but it sits in {where}. "
                f"A process needs ONE continuous piece, and no single hole holds {size}, so {name} is "
                "rejected and the layout below is exactly the same as above."
            )
        text = (
            f"Free space is {free_total} {units(free_total)}, which is more than {size}. "
            f"But it sits in {where}, "
        )
        if spans:
            text += f"with {' and '.join(spans)} in between, "
        text += (
            f"so the biggest single hole is only {biggest}. A process needs ONE continuous piece, "
            f"so {name} is rejected and the memory below is exactly the same as above."
        )
        return text

    leftover = step["chosen_hole"] - size
    start = step["chosen_start"]
    text = (
        f"The first hole big enough starts at address {start} and holds {step['chosen_hole']} "
        f"{units(step['chosen_hole'])}. {name} takes {size}, so it sits at {start}-{start + size}"
    )
    if leftover == 0:
        text += ". The hole is used up exactly, so it disappears from the layout."
    else:
        verb = "stays" if leftover == 1 else "stay"
        text += (
            f", and {leftover} {units(leftover)} {verb} free at "
            f"{start + size}-{start + step['chosen_hole']}."
        )
    return text


def mem_add_block():
    rows = list(st.session_state["mem_layout"])
    rows.append({"Block": "", "Size": "1", "Free": False})
    st.session_state["mem_layout"] = rows
    st.session_state["mem_layout_rev"] += 1


def mem_delete_last_block():
    rows = list(st.session_state["mem_layout"])
    if rows:
        rows.pop()
    st.session_state["mem_layout"] = rows
    st.session_state["mem_layout_rev"] += 1


def mem_add_request():
    rows = list(st.session_state["mem_requests"])
    rows.append({"Request": "", "Needs": "1"})
    st.session_state["mem_requests"] = rows
    st.session_state["mem_requests_rev"] += 1


def mem_delete_last_request():
    rows = list(st.session_state["mem_requests"])
    if rows:
        rows.pop()
    st.session_state["mem_requests"] = rows
    st.session_state["mem_requests_rev"] += 1


def mem_delete_block_picked():
    pick = st.session_state.get("mem_block_pick")
    rows = list(st.session_state["mem_layout"])
    if isinstance(pick, int) and 0 <= pick < len(rows):
        rows.pop(pick)
    st.session_state["mem_layout"] = rows
    st.session_state["mem_layout_rev"] += 1


def mem_delete_request_picked():
    pick = st.session_state.get("mem_request_pick")
    rows = list(st.session_state["mem_requests"])
    if isinstance(pick, int) and 0 <= pick < len(rows):
        rows.pop(pick)
    st.session_state["mem_requests"] = rows
    st.session_state["mem_requests_rev"] += 1


def mem_restore():
    st.session_state["mem_layout"] = sample_layout_rows()
    st.session_state["mem_requests"] = sample_request_rows()
    st.session_state["mem_layout_rev"] += 1
    st.session_state["mem_requests_rev"] += 1
    st.session_state["mem_last_run"] = sample_mem_payload()


def render_memory_results(layout, requests):
    initial = [dict(block) for block in layout]
    total = total_units(initial)
    start_holes = holes_of(initial)
    colors = mem_colors(initial, requests)

    legend = "".join(
        f'<span><span class="os-dot" style="background:{colors.get(b["name"], "#8FA0C0")}"></span>'
        f'{b["name"]}: {b["size"]} {memory_demo.units(b["size"])}</span>'
        for b in initial
        if not b["free"]
    )
    legend += '<span><span class="os-dot" style="background:rgba(255,255,255,0.05);border:1px dashed rgba(255,255,255,0.30)"></span>free hole</span>'
    st.markdown(f'<div class="os-legend">{legend}</div>', unsafe_allow_html=True)

    hole_text = " and ".join(str(size) for _start, size in start_holes)
    free_start = sum(s for _st, s in start_holes)
    if start_holes:
        st.caption(
            f"Memory at the start: {total} {memory_demo.units(total)} in total, "
            f"{free_start} {memory_demo.units(free_start)} free "
            f"in {len(start_holes)} {'hole' if len(start_holes) == 1 else 'holes'} ({hole_text})."
        )
    else:
        st.caption(
            f"Memory at the start: {total} {memory_demo.units(total)} in total, and every block is "
            "occupied, so nothing is free."
        )

    steps, final = collect_steps(initial, requests)
    if not steps:
        st.info("There is no request yet. Add a row to the requests table, or press Restore the sample data.")
        return

    st.markdown('<div class="os-h">Every request, before and after</div>', unsafe_allow_html=True)

    for number, step in enumerate(steps, start=1):
        if step["placed"]:
            badge = '<span class="mem-badge ok">placed</span>'
        elif step["size"] <= 0:
            badge = '<span class="mem-badge no">ignored</span>'
        else:
            badge = '<span class="mem-badge no">rejected</span>'
        after_label = "After" if step["placed"] else (
            "After - unchanged (ignored)" if step["size"] <= 0 else "After - unchanged (rejected)"
        )
        card = (
            '<div class="mem-card">'
            f'<div class="mem-req">{badge}Request {number}: {step["name"]} needs '
            f'{step["size"]} {memory_demo.units(step["size"])}</div>'
            '<div class="mem-lab">Before</div>'
            + mem_bar_html(step["before"], total, 1, colors)
            + f'<div class="mem-lab">{after_label}</div>'
            + mem_bar_html(step["after"], total, 1, colors)
            + f'<div class="mem-why{" no" if not step["placed"] else ""}">{why_text(step)}</div>'
            + '<div class="mem-said">memory_demo.py\'s allocate() says: <code>'
            + "</code> <code>".join(step["said"])
            + "</code></div>"
            "</div>"
        )
        st.markdown(card, unsafe_allow_html=True)

    # --- summary table ---
    st.markdown(
        f'<div class="os-h">All {len(steps)} requests at a glance</div>', unsafe_allow_html=True
    )

    rows = []
    for step in steps:
        sizes = [s for _start, s in step["holes_before"]]
        free_after = sum(s for _start, s in holes_of(step["after"]))
        if step["placed"]:
            placed_at = f'{step["chosen_start"]}-{step["chosen_start"] + step["size"]}'
            result = '<span class="good">placed</span>'
        elif step["size"] <= 0:
            placed_at = "-"
            result = '<span class="bad">ignored</span>'
        else:
            placed_at = "-"
            result = '<span class="bad">rejected</span>'
        rows.append(
            "<tr>"
            f'<td>{step["name"]}</td>'
            f'<td class="num">{step["size"]}</td>'
            f'<td class="num">{", ".join(str(s) for s in sizes) if sizes else "none"}</td>'
            f'<td class="num">{max(sizes) if sizes else 0}</td>'
            f'<td>{result}</td>'
            f'<td class="num">{placed_at}</td>'
            f'<td class="num">{free_after}</td>'
            "</tr>"
        )
    st.markdown(
        '<table class="os-tbl"><thead><tr>'
        "<th>Request</th><th class=\"num\">Needs</th><th class=\"num\">Holes before</th>"
        "<th class=\"num\">Biggest single hole</th><th>Result</th><th class=\"num\">Placed at</th>"
        "<th class=\"num\">Free after</th>"
        f'</tr></thead><tbody>{"".join(rows)}</tbody></table>',
        unsafe_allow_html=True,
    )

    # --- final state ---
    placed_count = sum(1 for step in steps if step["placed"])
    final_holes = holes_of(final)
    free_final = sum(s for _start, s in final_holes)

    st.markdown('<div class="os-h">Where it ends up</div>', unsafe_allow_html=True)
    st.markdown(mem_bar_html(final, total, 1, colors), unsafe_allow_html=True)

    m1, m2, m3 = st.columns(3)
    m1.metric("Requests placed", f"{placed_count} of {len(steps)}")
    m2.metric("Free at the end", f"{free_final} {memory_demo.units(free_final)}")
    m3.metric(
        "Holes at the end",
        f"{len(final_holes)}",
        help="A hole is one continuous free piece. Free space in many holes is harder to use.",
    )

    rejected = [step for step in steps if not step["placed"]]
    if rejected:
        first = rejected[0]
        sizes = [s for _start, s in first["holes_before"]]
        placed_names = [step["name"] for step in steps if step["placed"]]
        placed_text = ", ".join(placed_names) if placed_names else "none"
        if len(sizes) > 1:
            text = (
                f"<b>This is external fragmentation.</b> When {first['name']} asked, "
                f"{sum(sizes)} {memory_demo.units(sum(sizes))} were free, which is more than the "
                f"{first['size']} it needed. But the free space was split into "
                f"{len(sizes)} holes ({' and '.join(str(s) for s in sizes)}), so no single hole could hold it. "
                f"Requests placed on this input: {placed_text}. "
                f"Free at the end: {free_final} {memory_demo.units(free_final)} in {len(final_holes)} "
                f"{'hole' if len(final_holes) == 1 else 'holes'}."
            )
        else:
            biggest = max(sizes) if sizes else 0
            if not sizes:
                text = (
                    f"{first['name']} was rejected because nothing was free at all: the request was "
                    f"{first['size']} {memory_demo.units(first['size'])} and the biggest hole was 0. "
                    "Freeing a process, or having two smaller free neighbours joined together, is what "
                    "would change that."
                )
            else:
                text = (
                    f"{first['name']} was rejected because no single hole was big enough: the biggest "
                    f"hole was {biggest} {memory_demo.units(biggest)} and the request was {first['size']}. "
                    "Splitting free space into several holes would make this worse, which is what the "
                    "example above is there to show."
                )
    else:
        text = (
            "Every request fitted into one hole on this input, so the split of free space never "
            "blocked anything. Try a bigger request to see a rejection."
        )
    st.markdown(f'<div class="os-note">{text}</div>', unsafe_allow_html=True)

    st.caption(
        "The policy (find_hole, allocate) comes from memory_demo.py in this folder; the blocks and "
        "requests above are yours. Nothing is saved: the file keeps its own sample lists."
    )


def render_memory_tab():
    st.title("OS Replay: Memory (one continuous piece)")

    if memory_demo is None:
        st.warning(
            "memory_demo.py could not be loaded from this folder, so the Memory section has nothing to draw. "
            "Keep memory_demo.py next to app_v6.py. (" + str(MEM_PROBLEM) + ")"
        )
        return

    st.caption(
        "A process must sit in ONE continuous piece of memory. Free space that is split into "
        "small holes cannot be added together for it. Same address scale on every bar below."
    )

    st.markdown(
        '<div class="os-note"><b>Policy on this page: first-fit</b> - start at address 0 and take the '
        "first free hole that is big enough, even if a later hole would fit more tightly. "
        "That is an <b>example</b> policy for the demo, not a claim about your course syllabus.</div>",
        unsafe_allow_html=True,
    )

    if "mem_layout" not in st.session_state:
        st.session_state["mem_layout"] = sample_layout_rows()
        st.session_state["mem_layout_rev"] = 0
    if "mem_requests" not in st.session_state:
        st.session_state["mem_requests"] = sample_request_rows()
        st.session_state["mem_requests_rev"] = 0
    if "mem_last_run" not in st.session_state:
        # First visit: draw the sample straight away, so the page is never blank.
        st.session_state["mem_last_run"] = sample_mem_payload()

    st.markdown('<div class="os-h">1. The memory at the start</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="os-help">'
        "Each row is one block, in address order: the first row starts at address 0. "
        "<b>Free</b> ticked means an empty hole; the name is ignored for a hole.<br>"
        "<b>To add a block:</b> press <b>Add a block</b> (or the <b>+</b> under the table). "
        "<b>To delete one:</b> choose it in <b>Block to delete</b> and press <b>Delete that block</b>, "
        "or tick the box on the left of the row and click the bin icon above the table. Sizes are whole "
        "numbers typed as digits, so 2.5 is refused rather than rounded.<br>"
        "Deleting a row changes the <b>starting layout</b>; it is not a running process giving memory back. "
        "Free rows that sit next to each other are one continuous run of addresses, so they count as one hole "
        "in the bars even when the table shows two rows."
        "</div>",
        unsafe_allow_html=True,
    )

    layout_edited = st.data_editor(
        layout_frame(st.session_state["mem_layout"]),
        num_rows="dynamic",
        hide_index=True,
        use_container_width=True,
        key=f"mem_layout_editor_{st.session_state['mem_layout_rev']}",
        column_config={
            "Block": st.column_config.TextColumn("Block", help="Name of the block, e.g. OS or app-A. Ignored for a free hole."),
            "Size": st.column_config.TextColumn(
                "Size", help="Size in units: a whole number, 1 or more. 2.5 is refused, not rounded."
            ),
            "Free": st.column_config.CheckboxColumn("Free", help="Tick = an empty hole. Untick = occupied by the block name."),
        },
    )
    layout_records = layout_edited.to_dict("records")
    st.session_state["mem_layout"] = layout_records

    b1, b2 = st.columns(2)
    b1.button("Add a block", on_click=mem_add_block, use_container_width=True, key="mem_add_block")
    b2.button("Delete the last block", on_click=mem_delete_last_block, use_container_width=True, key="mem_del_last_block")

    block_labels = [
        "Row {}: {} ({})".format(
            i,
            as_text(r.get("Block")) or ("free hole" if r.get("Free") else "(no name)"),
            as_text(r.get("Size")) or "no size",
        )
        for i, r in enumerate(layout_records, start=1)
    ]
    bd1, bd2 = st.columns([3, 1])
    with bd1:
        st.selectbox(
            "Block to delete",
            options=list(range(len(layout_records))),
            format_func=lambda i: block_labels[i],
            key="mem_block_pick",
        )
    with bd2:
        st.button(
            "Delete that block",
            on_click=mem_delete_block_picked,
            disabled=not layout_records,
            use_container_width=True,
            key="mem_del_block_picked",
        )

    st.markdown('<div class="os-h">2. The requests, in order</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="os-help">'
        "Who asks for memory, and how much, one row per request. They are tried from top to bottom.<br>"
        "<b>To add a request:</b> press <b>Add a request</b>. <b>To delete one:</b> choose it in "
        "<b>Request to delete</b> and press <b>Delete that request</b>, or press <b>Delete the last request</b>."
        "</div>",
        unsafe_allow_html=True,
    )

    request_edited = st.data_editor(
        request_frame(st.session_state["mem_requests"]),
        num_rows="dynamic",
        hide_index=True,
        use_container_width=True,
        key=f"mem_requests_editor_{st.session_state['mem_requests_rev']}",
        column_config={
            "Request": st.column_config.TextColumn("Request", help="Name of the process asking, e.g. P1."),
            "Needs": st.column_config.TextColumn(
                "Needs", help="How many units it needs: a whole number, 1 or more."
            ),
        },
    )
    request_records = request_edited.to_dict("records")
    st.session_state["mem_requests"] = request_records

    r1, r2 = st.columns(2)
    r1.button("Add a request", on_click=mem_add_request, use_container_width=True, key="mem_add_req")
    r2.button("Delete the last request", on_click=mem_delete_last_request, use_container_width=True, key="mem_del_last_req")

    request_labels = [
        "Row {}: {} (needs {})".format(
            i,
            as_text(r.get("Request")) or "(no name)",
            as_text(r.get("Needs")) or "nothing",
        )
        for i, r in enumerate(request_records, start=1)
    ]
    rd1, rd2 = st.columns([3, 1])
    with rd1:
        st.selectbox(
            "Request to delete",
            options=list(range(len(request_records))),
            format_func=lambda i: request_labels[i],
            key="mem_request_pick",
        )
    with rd2:
        st.button(
            "Delete that request",
            on_click=mem_delete_request_picked,
            disabled=not request_records,
            use_container_width=True,
            key="mem_del_request_picked",
        )

    st.button("Restore the sample data", on_click=mem_restore, use_container_width=True, key="mem_restore")

    st.caption(
        "These edits live in this open page only. Pressing Run, Add or Delete keeps them; "
        "reloading the page or closing the app brings the sample back, and nothing is written to your files."
    )

    layout, layout_problems, layout_empty = validate_layout(layout_records)
    requests, request_problems, request_empty = validate_requests(request_records)

    empty_rows = layout_empty + request_empty
    if empty_rows:
        st.info(
            f"{empty_rows} completely empty row(s) in the tables were ignored. "
            "Fill them in, or delete them.",
            icon="ℹ️",
        )
    problems = layout_problems + request_problems
    if problems:
        problems_box(problems)

    if st.button("Run the simulation", type="primary", disabled=bool(problems), key="mem_run"):
        st.session_state["mem_last_run"] = mem_payload(layout, requests)

    st.markdown('<div class="os-h">Result</div>', unsafe_allow_html=True)

    run = st.session_state.get("mem_last_run")
    if run is None:
        if not problems:
            st.info("Press **Run the simulation** to draw the result for this data.")
        return

    if problems:
        st.warning(
            "The tables still have rows that need fixing, so those rows are not in the pictures below: "
            "they show the **last run**. Fix the rows, then press **Run the simulation**.",
            icon="⏳",
        )
    elif signature([layout, requests]) != run["sig"]:
        st.warning(
            "The tables changed after this run, so the pictures below are from the **last run**, "
            "not from what you see above. Press **Run the simulation** to update them.",
            icon="⏳",
        )
    render_memory_results(run["layout"], [tuple(r) for r in run["requests"]])


# ===========================================================================
# Page replacement section - your own reference string and frame count
# ===========================================================================

PAGE_COLUMNS = ["Page"]


def sample_page_rows():
    return [{"Page": str(page)} for page in page_replacement.REFERENCES]


def page_frame(rows):
    return pd.DataFrame(
        [{"Page": as_text(r.get("Page"))} for r in rows],
        columns=PAGE_COLUMNS,
    )


def validate_pages(records):
    """(references, problems, empty_rows). Page numbers may repeat, and order matters."""
    problems = []
    references = []
    empty_rows = 0

    for index, record in enumerate(records, start=1):
        raw = record.get("Page")
        if blank(raw):
            empty_rows += 1
            continue

        ok, page = whole_text(raw)
        if not ok:
            problems.append(
                f"row {index}: the page number must be a whole number, 0 or more "
                f"(the cell says {as_text(raw)})."
            )
            continue
        if page < 0:
            problems.append(f"row {index}: a page number cannot be negative (it says {page}).")
            continue
        references.append(page)

    if not problems and not references:
        problems.append(
            "There is no page reference in the table. Add rows, or press **Restore the sample data**."
        )

    return references, problems, empty_rows


def page_payload(references, frames):
    return {
        "sig": signature([list(references), frames]),
        "refs": list(references),
        "frames": frames,
    }


def sample_page_payload(frames):
    references, problems, _empty = validate_pages(sample_page_rows())
    return None if problems else page_payload(references, frames)


def page_add_row():
    rows = list(st.session_state["page_refs"])
    rows.append({"Page": ""})
    st.session_state["page_refs"] = rows
    st.session_state["page_refs_rev"] += 1


def page_delete_last():
    rows = list(st.session_state["page_refs"])
    if rows:
        rows.pop()
    st.session_state["page_refs"] = rows
    st.session_state["page_refs_rev"] += 1


def page_delete_picked():
    pick = st.session_state.get("page_del_pick")
    rows = list(st.session_state["page_refs"])
    if isinstance(pick, int) and 0 <= pick < len(rows):
        rows.pop(pick)
    st.session_state["page_refs"] = rows
    st.session_state["page_refs_rev"] += 1


def page_restore():
    st.session_state["page_refs"] = sample_page_rows()
    st.session_state["page_refs_rev"] += 1
    st.session_state["page_last_run"] = sample_page_payload(
        st.session_state.get("page_frames", 3)
    )


def page_colors(references):
    """One fixed color per page number, so a page keeps its color all the way across."""
    return {page: PALETTE[i % len(PALETTE)] for i, page in enumerate(sorted(set(references)))}


def cell_delay(index):
    """A short stagger so the columns of a result arrive in reading order."""
    return "animation-delay:%.2fs" % (min(index, 14) * 0.035)


def page_grid_html(steps, frame_count, colors):
    """The classic picture: one column per reference, one row per frame."""
    head = "".join(f'<th class="num">{step["number"]}</th>' for step in steps)
    reference_row = "".join(
        f'<td class="{"pg-hit" if step["hit"] else "pg-fault"}" style="{cell_delay(index)}">'
        f'{step["page"]}</td>'
        for index, step in enumerate(steps)
    )
    rows = [f"<tr><th>page</th>{reference_row}</tr>"]

    for slot in range(frame_count):
        cells = []
        for index, step in enumerate(steps):
            after = step["after"]
            before = step["before"]
            if slot >= len(after):
                cells.append(f'<td class="pg-empty" style="{cell_delay(index)}">-</td>')
                continue
            page = after[slot]
            just_loaded = (slot >= len(before)) or (before[slot] != page)
            mark = " pg-now" if just_loaded and not step["hit"] else ""
            cells.append(
                f'<td class="pg-cell{mark}" style="{cell_delay(index)};'
                f'background:{colors.get(page, "#8FA0C0")}">{page}</td>'
            )
        rows.append(f'<tr><th>frame {slot + 1}</th>{"".join(cells)}</tr>')

    return (
        '<div class="pg-wrap"><table class="pg-tbl">'
        f'<thead><tr><th></th>{head}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>'
    )


def page_steps_table_html(steps, frame_count, colors):
    head = (
        '<th class="num">#</th><th class="num">Page</th><th>Result</th>'
        "<th>Memory after</th><th class='num'>Thrown out</th>"
    )
    body = []
    for step in steps:
        result = '<span class="good">hit</span>' if step["hit"] else '<span class="bad">fault</span>'
        chips = []
        for slot in range(frame_count):
            if slot < len(step["after"]):
                page = step["after"][slot]
                chips.append(
                    f'<span class="pg-chip" style="background:{colors.get(page, "#8FA0C0")}">{page}</span>'
                )
            else:
                chips.append('<span class="pg-chip pg-empty">-</span>')
        thrown = "-" if step["evicted"] is None else str(step["evicted"])
        body.append(
            "<tr>"
            f'<td class="num">{step["number"]}</td>'
            f'<td class="num">{step["page"]}</td>'
            f"<td>{result}</td>"
            f'<td>{"".join(chips)}</td>'
            f'<td class="num">{thrown}</td>'
            "</tr>"
        )
    return f'<table class="os-tbl"><thead><tr>{head}</tr></thead><tbody>{"".join(body)}</tbody></table>'


def page_note(runs):
    """Where the rules first disagree, what it cost, and where OPT stands."""
    fifo, lru = runs[0], runs[1]
    best = runs[2] if len(runs) > 2 else None
    lines = []

    for a, b in zip(fifo["steps"], lru["steps"]):
        if a["evicted"] != b["evicted"]:
            lines.append(
                f"Step {a['number']}: page {a['page']} is not in memory, so one page has to go. "
                f"FIFO throws out {a['evicted']}, because it has been in memory the longest. "
                f"LRU throws out {b['evicted']} instead, because {a['evicted']} was used more recently "
                f"than {b['evicted']}."
            )
            break
    else:
        lines.append("On this input the two rules throw out the same page every time, so they end up equal.")

    lines.append(
        f"FIFO ends with {fifo['totals']['faults']} faults and LRU with {lru['totals']['faults']}, "
        f"out of {fifo['totals']['references']} references."
    )
    if best is not None:
        lines.append(
            f"OPT, which can see the references still to come, ends with "
            f"{best['totals']['faults']}: that is the fewest faults any rule could have on this "
            "input, so it is the number FIFO and LRU are measured against rather than a rule a real "
            "system could run."
        )
    if lru["totals"]["faults"] < fifo["totals"]["faults"]:
        lines.append(
            "The difference is use: FIFO decides by age alone, so it can throw out a page that is still "
            "being used, and then has to fetch it again a moment later."
        )
    elif lru["totals"]["faults"] > fifo["totals"]["faults"]:
        lines.append(
            "Here the older page happens to be the one nobody needs, so FIFO gets away with it. "
            "That is luck on this input, not a property of the rule."
        )

    return " ".join(lines)


def page_load_spec_case():
    """Put the lecture's reference string and frame count on the page."""
    case = page_replacement.SPEC_CASE
    st.session_state["page_refs"] = [{"Page": str(page)} for page in case["references"]]
    st.session_state["page_refs_rev"] += 1
    st.session_state["page_frames_kept"] = case["frames"]
    st.session_state["page_frames"] = case["frames"]
    st.session_state["page_last_run"] = page_payload(case["references"], case["frames"])


def render_page_spec_case():
    """The lecture's own case, run, with pass or fail against its answer."""
    rows = page_replacement.check_spec_case()
    passed = sum(1 for row in rows if row["ok"])
    body = []
    for row in rows:
        mark = (
            '<span class="case-pass">pass</span>'
            if row["ok"]
            else '<span class="case-fail">FAIL</span>'
        )
        body.append(
            "<tr>"
            f"<td>{row['rule']}</td>"
            f'<td class="num">{row["expected"]}</td>'
            f'<td class="num">{row["got"]}</td>'
            f"<td>{mark}</td>"
            "</tr>"
        )
    st.markdown(
        '<div class="os-note"><b>The lecture test case.</b> The lecture reference string on 3 frames '
        "must give 15 faults for FIFO, 12 for LRU and 9 for OPT. The app runs it here: "
        f"<b>{passed} of {len(rows)} match</b>.</div>",
        unsafe_allow_html=True,
    )
    st.markdown(
        '<table class="os-tbl"><thead><tr><th>Rule</th><th class="num">Expected faults</th>'
        '<th class="num">The app gives</th><th>Result</th></tr></thead>'
        f'<tbody>{"".join(body)}</tbody></table>',
        unsafe_allow_html=True,
    )
    st.button(
        "Load the lecture case into the table above",
        key="page_load_spec",
        on_click=page_load_spec_case,
    )


def render_page_results(references, frames):
    runs = []
    for title, sentence, victim in page_replacement.rules(references):
        steps = page_replacement.simulate(references, frames, victim)
        runs.append(
            {
                "title": title,
                "sub": sentence,
                "steps": steps,
                "totals": page_replacement.totals(steps),
            }
        )

    colors = page_colors(references)
    pages = sorted(set(references))
    st.caption(
        f"{len(references)} references, {frames} frame(s), {len(pages)} different pages: "
        + ", ".join(str(page) for page in pages)
        + "."
    )

    best = min(run["totals"]["faults"] for run in runs)
    rows = []
    for run in runs:
        counted = run["totals"]
        cls = "num good" if counted["faults"] == best else "num"
        rows.append(
            "<tr>"
            f'<td>{run["title"]}</td>'
            f'<td class="num">{counted["hits"]}</td>'
            f'<td class="{cls}">{counted["faults"]}</td>'
            f'<td class="num">{counted["fault_rate"]:.2f}</td>'
            "</tr>"
        )
    st.markdown('<div class="os-h">Faults and hits</div>', unsafe_allow_html=True)
    st.markdown(
        '<table class="os-tbl"><thead><tr><th>Rule</th><th class="num">Hits</th>'
        '<th class="num">Faults</th><th class="num">Fault rate</th></tr></thead>'
        f'<tbody>{"".join(rows)}</tbody></table>',
        unsafe_allow_html=True,
    )
    st.caption("Green is the lower fault count on this input. Fault rate = faults / references.")

    render_page_spec_case()

    for run in runs:
        st.markdown(f'<div class="os-h">{run["title"]}</div>', unsafe_allow_html=True)
        st.markdown(f'<div class="os-sub">{run["sub"]}</div>', unsafe_allow_html=True)
        st.markdown(page_grid_html(run["steps"], frames, colors), unsafe_allow_html=True)
        st.markdown(page_steps_table_html(run["steps"], frames, colors), unsafe_allow_html=True)
        st.write("")

    st.markdown('<div class="os-h">What the difference was</div>', unsafe_allow_html=True)
    st.markdown('<div class="os-note">' + page_note(runs) + "</div>", unsafe_allow_html=True)

    with_more = []
    for title, _sentence, victim in page_replacement.rules(references):
        counted = page_replacement.totals(page_replacement.simulate(references, frames + 1, victim))
        with_more.append(f"{title} {counted['faults']}")
    fifo_here = runs[0]["totals"]["faults"]
    fifo_more = page_replacement.totals(
        page_replacement.simulate(references, frames + 1, page_replacement.fifo_victim)
    )["faults"]
    st.caption(
        f"With {frames + 1} frames instead of {frames}, the faults would be: "
        + ", ".join(with_more)
        + "."
        + (
            " FIFO faults MORE with more memory on this input: that is Belady's anomaly, and it is why "
            "FIFO is not used as a replacement policy in real systems."
            if fifo_more > fifo_here
            else ""
        )
    )
    st.caption(
        "The rules come from page_replacement.py in this folder; the references and the frame count above "
        "are yours. Nothing is saved."
    )


def render_page_tab():
    st.title("OS Replay: Page replacement")
    st.caption(
        "Memory holds only a few pages at a time. When a page that is not there is asked for, one of the "
        "pages that is there has to go. FIFO, LRU and OPT are three rules for choosing which one; "
        "OPT is allowed to look ahead, so it is the best possible result rather than a rule you could "
        "actually run."
    )

    if page_replacement is None:
        st.warning(
            "page_replacement.py could not be loaded from this folder, so this section has nothing to draw. "
            "Keep page_replacement.py next to app_v6.py. (" + str(PAGE_PROBLEM) + ")"
        )
        return

    if "page_refs" not in st.session_state:
        st.session_state["page_refs"] = sample_page_rows()
        st.session_state["page_refs_rev"] = 0
    if "page_last_run" not in st.session_state:
        st.session_state["page_last_run"] = sample_page_payload(3)

    st.markdown(
        '<div class="os-help">'
        "The table is the order in which the program asks for pages, one row per request. Page numbers may "
        "repeat, and the order matters: the same pages in a different order can fault a different number "
        "of times.<br>"
        "<b>To add a row:</b> press <b>Add a reference</b> (or the <b>+</b> under the table). "
        "<b>To delete one:</b> choose it in <b>Row to delete</b> and press <b>Delete that row</b>. "
        "Page numbers are whole numbers, 0 or more.<br>"
        "<b>To start over:</b> press <b>Restore the sample data</b>."
        "</div>",
        unsafe_allow_html=True,
    )

    # Kept outside the widget too, so the frame count survives a section switch.
    if "page_frames_kept" not in st.session_state:
        st.session_state["page_frames_kept"] = 3

    f1, f2 = st.columns([1, 3])
    with f1:
        frames = st.number_input(
            "Frames in memory",
            min_value=1,
            max_value=8,
            value=int(st.session_state["page_frames_kept"]),
            step=1,
            key="page_frames",
            help="How many pages memory can hold at the same time.",
        )
        st.session_state["page_frames_kept"] = int(frames)
    with f2:
        st.caption(
            "All three rules run on the same references and the same number of frames, so their fault "
            "counts are directly comparable."
        )

    edited = st.data_editor(
        page_frame(st.session_state["page_refs"]),
        num_rows="dynamic",
        hide_index=True,
        use_container_width=True,
        key=f"page_editor_{st.session_state['page_refs_rev']}",
        column_config={
            "Page": st.column_config.TextColumn("Page", help="A page number: a whole number, 0 or more."),
        },
    )
    records = edited.to_dict("records")
    st.session_state["page_refs"] = records

    p1, p2 = st.columns(2)
    p1.button("Add a reference", on_click=page_add_row, use_container_width=True, key="page_add")
    p2.button("Delete the last row", on_click=page_delete_last, use_container_width=True, key="page_del_last")

    labels = [
        f'Row {i}: page {as_text(r.get("Page")) or "(no number)"}'
        for i, r in enumerate(records, start=1)
    ]
    d1, d2 = st.columns([3, 1])
    with d1:
        st.selectbox(
            "Row to delete",
            options=list(range(len(records))),
            format_func=lambda i: labels[i],
            key="page_del_pick",
        )
    with d2:
        st.button(
            "Delete that row",
            on_click=page_delete_picked,
            disabled=not records,
            use_container_width=True,
            key="page_del_picked",
        )

    st.button("Restore the sample data", on_click=page_restore, use_container_width=True, key="page_restore")

    st.caption(
        "These edits live in this open page only. Reloading the page or closing the app brings the sample "
        "back, and nothing is written to your files."
    )

    references, problems, empty_rows = validate_pages(records)

    if empty_rows:
        st.info(
            f"{empty_rows} completely empty row(s) in the table were ignored. Fill them in, or delete them.",
            icon="ℹ️",
        )
    if problems:
        problems_box(problems)

    if st.button("Run the simulation", type="primary", disabled=bool(problems), key="page_run"):
        st.session_state["page_last_run"] = page_payload(references, frames)

    st.markdown('<div class="os-h">Result</div>', unsafe_allow_html=True)

    run = st.session_state.get("page_last_run")
    if run is None:
        if not problems:
            st.info("Press **Run the simulation** to draw the result for this data.")
        return

    if problems:
        st.warning(
            "The table still has rows that need fixing, so those rows are not in the picture below: "
            "it shows the **last run**. Fix the rows, then press **Run the simulation**.",
            icon="⏳",
        )
    elif signature([references, frames]) != run["sig"]:
        st.warning(
            "The table or the frame count changed after this run, so the picture below is from the "
            "**last run**. Press **Run the simulation** to update it.",
            icon="⏳",
        )
    render_page_results(run["refs"], run["frames"])


# ===========================================================================
# Page: the sidebar picks one section, the main area shows only that one
# ===========================================================================

SECTIONS = [
    (
        "CPU scheduling",
        "cpu",
        "Seven rules on the same processes - FCFS, SJF, SRTF, Round Robin and the three Priority "
        "rules - with the timeline, the Remaining column, the waiting, turnaround and response time "
        "of each process, CPU utilization, throughput, context switches and the averages.",
    ),
    (
        "Dashboard",
        "dashboard",
        "All seven rules on the same processes in one view: the headline numbers, which rule wins on "
        "each measure, the averages as bars, waiting time per process, the busy and idle share, and "
        "the per-process breakdown of the rule you pick.",
    ),
    (
        "Memory allocation",
        "memory",
        "First fit on a memory layout you build yourself, one request at a time, with the reason "
        "written out for every placement and every refusal. Best fit and worst fit are not built "
        "yet: this section shows first fit only.",
    ),
    (
        "Page replacement",
        "pages",
        "FIFO, LRU and OPT on the same page references, frame by frame, with the fault count and "
        "the fault rate of each rule, and OPT as the best possible result.",
    ),
]

RENDER = {
    "CPU scheduling": render_cpu_tab,
    "Dashboard": render_dashboard_tab,
    "Memory allocation": render_memory_tab,
    "Page replacement": render_page_tab,
}


def go_to_section(name):
    """Remember the section the user picked. Runs before the page is drawn."""
    st.session_state["nav_section"] = name


if "nav_section" not in st.session_state:
    st.session_state["nav_section"] = SECTIONS[0][0]

with st.sidebar:
    st.markdown('<div class="nav-name">OS Replay</div>', unsafe_allow_html=True)
    st.caption("An interactive simulator for CPU scheduling, memory allocation and page replacement.")
    st.markdown('<div class="nav-label">Sections</div>', unsafe_allow_html=True)

    for name, slug, blurb in SECTIONS:
        st.button(
            name,
            key="nav_" + slug,
            use_container_width=True,
            type="primary" if st.session_state["nav_section"] == name else "secondary",
            on_click=go_to_section,
            args=(name,),
        )

    here = st.session_state["nav_section"]
    st.markdown(
        '<div class="nav-here">' + next(b for n, s, b in SECTIONS if n == here) + "</div>",
        unsafe_allow_html=True,
    )
    st.markdown("---")
    st.caption(
        "Everything you type stays in this open page, so you can move between the sections and "
        "come back to the same numbers. Reloading the page brings the sample data back, and "
        "nothing is written to your files."
    )

# The key carries the section name, so switching sections builds a fresh
# container and the fade plays; an ordinary rerun inside a section keeps the
# same container, so nothing re-animates while he is reading.
ACTIVE = [slug for name, slug, _blurb in SECTIONS if name == st.session_state["nav_section"]][0]
with st.container(key="section_" + ACTIVE):
    RENDER[st.session_state["nav_section"]]()
