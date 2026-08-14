"""
app.py — StockSense India
Adaptive Financial Workspace — Navigation Rail + Contextual Panel + Command Palette
Run: streamlit run app.py
"""
import json
import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from plotly.subplots import make_subplots

import db, news_fetcher, stock_data, ai_chat, pdf_report
from config import STOCK_KEYWORDS, MARKET_EVENTS, SENSEX_30, UPCOMING_IPOS, PREMIUM_CODE

st.set_page_config(page_title="StockSense", page_icon="📈",
                   layout="wide", initial_sidebar_state="expanded")
db.init_db()

# ── Navigation Structure ──────────────────────────────────────────
AREA_MAP = {
    "Overview":     {"icon": "ti-layout-dashboard", "pages": ["Dashboard", "Alerts"]},
    "Markets":      {"icon": "ti-chart-bar",         "pages": ["Metals & Crypto", "Global Markets", "IPO Tracker"]},
    "Research":     {"icon": "ti-search",             "pages": ["Search Stock", "Compare", "Event Impact"]},
    "Workspace":    {"icon": "ti-briefcase",          "pages": ["Portfolio", "Watchlist", "Price Alerts"]},
    "Intelligence": {"icon": "ti-brain",              "pages": ["AI Chat", "Morning Briefing", "AI PDF Report"]},
}
DEFAULT_PAGES  = {a: d["pages"][0] for a, d in AREA_MAP.items()}
ALL_PAGES      = [p for d in AREA_MAP.values() for p in d["pages"]]
PAGE_ICONS     = {
    "Dashboard": "ti-home", "Alerts": "ti-alert-triangle",
    "Metals & Crypto": "ti-diamond", "Global Markets": "ti-world", "IPO Tracker": "ti-building",
    "Search Stock": "ti-search", "Compare": "ti-arrows-left-right", "Event Impact": "ti-calendar-event",
    "Portfolio": "ti-wallet", "Watchlist": "ti-star", "Price Alerts": "ti-bell",
    "AI Chat": "ti-message-circle", "Morning Briefing": "ti-sun", "AI PDF Report": "ti-file-analytics",
}

def get_area(page):
    for a, d in AREA_MAP.items():
        if page in d["pages"]: return a
    return "Overview"

# ── Session State ─────────────────────────────────────────────────
for k, v in [("theme","Dark"),("premium",False),("chat_messages",[]),
              ("recent_stocks",[]),("page","Dashboard"),
              ("_plt_prev",""),("api_k","")]:
    if k not in st.session_state: st.session_state[k] = v

# Migrate old page names
_OLD = {"🏠 Dashboard":"Dashboard","🔍 Search Stock":"Search Stock","💬 AI Chat":"AI Chat",
        "📦 Metals & Crypto":"Metals & Crypto","🌍 Global Markets":"Global Markets",
        "🏢 IPO Tracker":"IPO Tracker","💼 Portfolio":"Portfolio",
        "📄 AI PDF Report":"AI PDF Report","🌅 Morning Briefing":"Morning Briefing",
        "⚖️ Compare":"Compare","⭐ Watchlist":"Watchlist",
        "📅 Event Impact":"Event Impact","⚠️ Alerts":"Alerts","⚠️ Alerts ":"Alerts"}
if st.session_state.page in _OLD:
    st.session_state.page = _OLD[st.session_state.page]
if st.session_state.page not in ALL_PAGES:
    st.session_state.page = "Dashboard"

# ── Theme ─────────────────────────────────────────────────────────
TH = {
    "Dark":  {"bg":"#080c14","sb":"#0c1018","txt":"#f1f5f9","nav":"rgba(148,163,184,0.45)",
              "brd":"rgba(255,255,255,0.06)","acc":"#10b981","surf":"#111827","plt":"#111827"},
    "AMOLED":{"bg":"#000000","sb":"#000000","txt":"#f1f5f9","nav":"rgba(148,163,184,0.4)",
              "brd":"rgba(255,255,255,0.07)","acc":"#10b981","surf":"#0a0a0a","plt":"#0a0a0a"},
    "Light": {"bg":"#f8fafc","sb":"#f1f5f9","txt":"#0f172a","nav":"rgba(30,41,59,0.5)",
              "brd":"rgba(0,0,0,0.07)","acc":"#059669","surf":"#ffffff","plt":"#ffffff"},
}
T = TH[st.session_state.theme]
IS_DARK = st.session_state.theme != "Light"

# ── CSS ───────────────────────────────────────────────────────────
st.markdown(f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600&display=swap');
html,body,.stApp{{font-family:'Inter',system-ui,sans-serif!important;background:{T['bg']}!important}}
#MainMenu,footer,header[data-testid="stHeader"]{{visibility:hidden!important;height:0!important}}
.main .block-container{{padding:0!important;max-width:100%!important}}

/* ── Sidebar shell ── */
section[data-testid="stSidebar"]{{
    background:{T['sb']}!important;
    border-right:1px solid {T['brd']}!important;
    min-width:232px!important; width:232px!important;
}}
section[data-testid="stSidebar"] > div{{padding-top:0!important}}
section[data-testid="stSidebar"] .block-container{{padding:0!important}}

/* ── Nuclear button reset ── */
section[data-testid="stSidebar"] .stButton>button{{
    all:unset!important;
    display:flex!important;align-items:center!important;gap:9px!important;
    width:100%!important;padding:7px 12px!important;border-radius:6px!important;
    font-size:12.5px!important;font-family:inherit!important;font-weight:400!important;
    color:{T['nav']}!important;cursor:pointer!important;
    transition:background 0.12s,color 0.12s!important;
    box-sizing:border-box!important;margin:1px 0!important;line-height:1.4!important;
}}
section[data-testid="stSidebar"] .stButton>button:hover{{
    background:rgba({'255,255,255' if IS_DARK else '0,0,0'},0.055)!important;
    color:{T['txt']}!important;
}}
section[data-testid="stSidebar"] .stButton>button:focus,
section[data-testid="stSidebar"] .stButton>button:active{{
    outline:none!important;box-shadow:none!important;
    background:rgba({'255,255,255' if IS_DARK else '0,0,0'},0.07)!important;
}}

/* ── Nav active states ── */
.nav-area-on{{
    display:flex;align-items:center;gap:9px;padding:7px 12px;border-radius:6px;
    background:rgba({'255,255,255' if IS_DARK else '0,0,0'},0.09);
    border-left:2px solid {T['acc']};margin:1px 0;
    font-size:12.5px;font-weight:500;color:{T['txt']};
}}
.nav-area-on i{{color:{T['acc']};font-size:15px;width:18px;text-align:center;flex-shrink:0}}

.nav-page-on{{
    display:flex;align-items:center;gap:9px;padding:6px 12px 6px 14px;border-radius:6px;
    background:rgba({'255,255,255' if IS_DARK else '0,0,0'},0.06);
    margin:1px 0;font-size:12px;font-weight:500;color:{T['txt']};
}}
.nav-page-on i{{color:{T['acc']};font-size:14px;width:16px;text-align:center;flex-shrink:0}}

.nav-sep{{height:.5px;background:{T['brd']};margin:6px 14px}}
.nav-lbl{{
    font-size:9.5px;font-weight:600;letter-spacing:.1em;text-transform:uppercase;
    color:{'rgba(100,120,150,.45)' if IS_DARK else 'rgba(100,116,139,.5)'};
    padding:5px 13px 2px;
}}

/* ── Refresh btn special ── */
section[data-testid="stSidebar"] .refresh-wrap .stButton>button{{
    background:rgba({('16,185,129' if IS_DARK else '5,150,105')},.12)!important;
    color:{T['acc']}!important;font-weight:500!important;
    border:1px solid rgba({('16,185,129' if IS_DARK else '5,150,105')},.25)!important;
    justify-content:center!important;font-size:12px!important;
}}
section[data-testid="stSidebar"] .refresh-wrap .stButton>button:hover{{
    background:rgba({('16,185,129' if IS_DARK else '5,150,105')},.2)!important;
}}

/* ── Sidebar text inputs ── */
section[data-testid="stSidebar"] [data-testid="stTextInput"] input{{
    background:{'rgba(255,255,255,0.04)' if IS_DARK else 'rgba(0,0,0,0.04)'}!important;
    border:1px solid {T['brd']}!important;border-radius:6px!important;
    color:{T['txt']}!important;font-size:12px!important;
}}
section[data-testid="stSidebar"] [data-testid="stTextInput"] input:focus{{
    border-color:{T['acc']}!important;
    box-shadow:0 0 0 2px rgba({'16,185,129' if IS_DARK else '5,150,105'},.15)!important;
}}

/* ── Sidebar radio (theme) ── */
section[data-testid="stSidebar"] [data-testid="stRadio"]>label{{display:none!important}}
section[data-testid="stSidebar"] [role="radio"]{{display:none!important}}
section[data-testid="stSidebar"] [data-testid="stRadio"] label{{
    font-size:11px!important;color:{T['nav']}!important;padding:2px 6px!important;
    border-radius:4px!important;cursor:pointer!important;
}}

/* ── Hidden palette input ── */
input[placeholder="__plt__"]{{
    position:absolute!important;left:-9999px!important;width:1px!important;height:1px!important;
    opacity:0!important;pointer-events:none!important;
}}

/* ── Command Palette ── */
#ssc-pal{{
    display:none;position:fixed;inset:0;
    background:rgba(0,0,0,{'0.55' if IS_DARK else '0.35'});
    backdrop-filter:blur(6px);-webkit-backdrop-filter:blur(6px);
    z-index:99999;align-items:flex-start;justify-content:center;padding-top:14vh;
}}
#ssc-pal.open{{display:flex}}
#ssc-box{{
    background:{T['plt']};
    border:1px solid {'rgba(255,255,255,0.12)' if IS_DARK else 'rgba(0,0,0,0.1)'};
    border-radius:14px;width:520px;max-width:92vw;
    box-shadow:0 40px 100px rgba(0,0,0,{'0.7' if IS_DARK else '0.25'});
    overflow:hidden;
}}
#ssc-inp{{
    all:unset;display:block;width:100%;padding:16px 20px;
    font-size:15px;color:{T['txt']};font-family:inherit;letter-spacing:.01em;
    border-bottom:1px solid {T['brd']};box-sizing:border-box;
}}
#ssc-inp::placeholder{{color:{'rgba(148,163,184,0.35)' if IS_DARK else 'rgba(100,116,139,.4)'}}}
#ssc-results{{max-height:340px;overflow-y:auto}}
.pal-lbl{{
    font-size:9.5px;font-weight:600;letter-spacing:.1em;text-transform:uppercase;
    color:{'rgba(100,120,150,.45)' if IS_DARK else 'rgba(100,116,139,.5)'};
    padding:8px 18px 4px;
}}
.pal-row{{
    display:flex;align-items:center;gap:13px;padding:9px 18px;cursor:pointer;
    transition:background .08s;
}}
.pal-row:hover,.pal-row.pal-sel{{
    background:rgba({'16,185,129' if IS_DARK else '5,150,105'},.09);
}}
.pal-ico{{
    width:28px;height:28px;border-radius:7px;flex-shrink:0;
    background:{'rgba(255,255,255,0.05)' if IS_DARK else 'rgba(0,0,0,0.04)'};
    display:flex;align-items:center;justify-content:center;font-size:14px;
    color:{'rgba(148,163,184,0.5)' if IS_DARK else 'rgba(100,116,139,.5)'};
}}
.pal-row.pal-sel .pal-ico,.pal-row:hover .pal-ico{{
    background:rgba({'16,185,129' if IS_DARK else '5,150,105'},.15);
    color:{T['acc']};
}}
.pal-name{{font-size:13px;color:{T['txt']};flex:1}}
.pal-sub{{font-size:10.5px;color:{'rgba(148,163,184,0.4)' if IS_DARK else 'rgba(100,116,139,.45)'};margin-top:1px}}
.pal-foot{{
    display:flex;align-items:center;gap:16px;padding:9px 18px;
    border-top:1px solid {T['brd']};
    font-size:10.5px;color:{'rgba(100,120,150,.4)' if IS_DARK else 'rgba(100,116,139,.4)'};
}}
.pal-foot kbd{{
    background:{'rgba(255,255,255,0.07)' if IS_DARK else 'rgba(0,0,0,0.06)'};
    border:1px solid {T['brd']};border-radius:4px;
    padding:1px 5px;font-family:inherit;font-size:10px;color:{T['nav']};
}}

/* ── Main content cards ── */
.g-card{{
    background:{'linear-gradient(135deg,#0d1420,#111827)' if IS_DARK else '#ffffff'};
    border:1px solid {T['brd']};border-radius:14px;padding:18px 20px;
    transition:border-color .2s,box-shadow .2s;
}}
.g-card:hover{{border-color:rgba({'255,255,255' if IS_DARK else '0,0,0'},.12);
    box-shadow:0 8px 32px rgba(0,0,0,{'0.35' if IS_DARK else '0.08'});}}
.m-card{{
    background:{'#0d1420' if IS_DARK else '#f8fafc'};
    border:1px solid {T['brd']};border-radius:12px;padding:16px 18px;
    transition:border-color .2s,box-shadow .2s;
}}
.m-card:hover{{border-color:{T['acc']};
    box-shadow:0 0 0 1px rgba({'16,185,129' if IS_DARK else '5,150,105'},.15);}}
.m-val{{font-size:22px;font-weight:600;color:{T['txt']};margin:4px 0}}
.m-lbl{{font-size:10.5px;font-weight:500;color:{'rgba(100,120,150,.5)' if IS_DARK else 'rgba(100,116,139,.6)'};
    text-transform:uppercase;letter-spacing:.06em}}

/* ── Meter ── */
@keyframes fill{{from{{width:0%}}to{{width:var(--w)}}}}
.m-bg{{background:{'#1a2332' if IS_DARK else '#e2e8f0'};border-radius:20px;height:22px;overflow:hidden;margin:6px 0}}
.m-fill{{
    height:22px;border-radius:20px;
    display:flex;align-items:center;justify-content:center;
    font-size:11.5px;font-weight:600;color:white;
    animation:fill 1.1s cubic-bezier(.4,0,.2,1) forwards;width:var(--w);
}}

/* ── Ticker ── */
@keyframes tkr{{from{{transform:translateX(0)}}to{{transform:translateX(-33.33%)}}}}
.tkr-wrap{{
    background:{'#060b12' if IS_DARK else '#f1f5f9'};
    border-bottom:1px solid {T['brd']};
    padding:6px 0;overflow:hidden;white-space:nowrap;
}}
.tkr-inner{{display:inline-block;animation:tkr 55s linear infinite}}
.tkr-inner:hover{{animation-play-state:paused}}

/* ── Tabs ── */
[data-baseweb="tab-list"]{{
    background:{'#0d1420' if IS_DARK else '#f1f5f9'}!important;
    border-radius:10px 10px 0 0!important;
    border-bottom:1px solid {T['brd']}!important;
}}
[data-baseweb="tab"]{{
    background:transparent!important;color:{'rgba(148,163,184,.5)' if IS_DARK else 'rgba(100,116,139,.5)'}!important;
    border:none!important;font-size:12.5px!important;
}}
[aria-selected="true"][data-baseweb="tab"]{{
    color:{T['acc']}!important;border-bottom:2px solid {T['acc']}!important;
}}

/* ── Misc ── */
[data-testid="stMetricValue"]{{color:{T['txt']}!important;font-size:21px!important}}
[data-testid="stMetricLabel"]{{color:{'rgba(100,120,150,.5)' if IS_DARK else 'rgba(100,116,139,.6)'}!important;font-size:11px!important}}
[data-testid="stSelectbox"]>div>div{{
    background:{'#0d1420' if IS_DARK else '#f8fafc'}!important;
    border:1px solid {T['brd']}!important;border-radius:8px!important;color:{T['txt']}!important;
}}
::-webkit-scrollbar{{width:5px;height:5px}}
::-webkit-scrollbar-track{{background:transparent}}
::-webkit-scrollbar-thumb{{background:{T['brd']};border-radius:3px}}
</style>
""", unsafe_allow_html=True)

# ── Command Palette HTML ──────────────────────────────────────────
_STOCK_JS = json.dumps(list(STOCK_KEYWORDS.keys()))
_NAV_JS   = json.dumps([
    {"l":"Dashboard",       "s":"Overview",     "i":"ti-home",              "p":"Dashboard"},
    {"l":"Alerts",          "s":"Overview",     "i":"ti-alert-triangle",    "p":"Alerts"},
    {"l":"Metals & Crypto", "s":"Markets",      "i":"ti-diamond",           "p":"Metals & Crypto"},
    {"l":"Global Markets",  "s":"Markets",      "i":"ti-world",             "p":"Global Markets"},
    {"l":"IPO Tracker",     "s":"Markets",      "i":"ti-building",          "p":"IPO Tracker"},
    {"l":"Search Stock",    "s":"Research",     "i":"ti-search",            "p":"Search Stock"},
    {"l":"Compare",         "s":"Research",     "i":"ti-arrows-left-right", "p":"Compare"},
    {"l":"Event Impact",    "s":"Research",     "i":"ti-calendar-event",    "p":"Event Impact"},
    {"l":"Portfolio",       "s":"Workspace",    "i":"ti-wallet",            "p":"Portfolio"},
    {"l":"Watchlist",       "s":"Workspace",    "i":"ti-star",              "p":"Watchlist"},
    {"l":"Price Alerts",    "s":"Workspace",    "i":"ti-bell",              "p":"Price Alerts"},
    {"l":"AI Chat",         "s":"Intelligence", "i":"ti-message-circle",    "p":"AI Chat"},
    {"l":"Morning Briefing","s":"Intelligence", "i":"ti-sun",               "p":"Morning Briefing"},
    {"l":"AI PDF Report",   "s":"Intelligence", "i":"ti-file-analytics",    "p":"AI PDF Report"},
])

st.markdown(f"""
<div id="ssc-pal">
  <div id="ssc-box">
    <input id="ssc-inp" type="text" placeholder="Navigate to page or search a stock..." autocomplete="off">
    <div id="ssc-results"></div>
    <div class="pal-foot">
      <span><kbd>↑</kbd><kbd>↓</kbd> navigate</span>
      <span><kbd>↵</kbd> open</span>
      <span><kbd>Esc</kbd> close</span>
      <span style="margin-left:auto"><kbd>⌘K</kbd> toggle</span>
    </div>
  </div>
</div>

<script>
(function(){{
const CMDS = {_NAV_JS};
const STOCKS = {_STOCK_JS};
let open=false, idx=0, results=[];

function openPal(){{
    document.getElementById('ssc-pal').classList.add('open');
    document.getElementById('ssc-inp').value='';
    document.getElementById('ssc-inp').focus();
    open=true; render('');
}}
function closePal(){{
    document.getElementById('ssc-pal').classList.remove('open');
    open=false;
}}

function render(q){{
    q=q.toLowerCase().trim();
    const nav = q ? CMDS.filter(c=>c.l.toLowerCase().includes(q)||c.s.toLowerCase().includes(q)) : CMDS.slice(0,8);
    const stk = q ? STOCKS.filter(s=>s.toLowerCase().includes(q)).slice(0,5)
                       .map(s=>({{l:s,s:'Search Stock',i:'ti-trending-up',p:'Search Stock',stock:s}})) : [];
    results = [...nav.slice(0,6), ...stk];
    idx = 0;

    let h='';
    if(!q) h+='<div class="pal-lbl">Navigate</div>';
    if(q && nav.length) h+='<div class="pal-lbl">Pages</div>';
    nav.slice(0,6).forEach((c,i)=>{{
        h+=`<div class="pal-row${{i===0&&!stk.length?' pal-sel':''}}" data-idx="${{i}}" onclick="palSelect(${{i}})">
          <div class="pal-ico"><i class="ti ${{c.i}}" aria-hidden="true"></i></div>
          <div><div class="pal-name">${{c.l}}</div><div class="pal-sub">${{c.s}}</div></div>
        </div>`;
    }});
    if(stk.length){{
        h+='<div class="pal-lbl">Stocks</div>';
        stk.forEach((c,i)=>{{
            const gi=nav.slice(0,6).length+i;
            h+=`<div class="pal-row" data-idx="${{gi}}" onclick="palSelect(${{gi}})">
              <div class="pal-ico"><i class="ti ${{c.i}}" aria-hidden="true"></i></div>
              <div><div class="pal-name">${{c.l}}</div><div class="pal-sub">Open stock analysis</div></div>
            </div>`;
        }});
    }}
    if(!results.length) h='<div style="padding:22px;text-align:center;font-size:13px;color:rgba(148,163,184,.3)">No results</div>';
    document.getElementById('ssc-results').innerHTML=h;
}}

window.palSelect=function(i){{
    const r=results[i]; if(!r) return;
    closePal();
    setNav(r.stock ? 'stock:'+r.stock : 'page:'+r.p);
}};

function setNav(cmd){{
    const inputs=document.querySelectorAll('input[placeholder="__plt__"]');
    for(const inp of inputs){{
        const setter=Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype,'value').set;
        setter.call(inp,cmd);
        inp.dispatchEvent(new Event('input',{{bubbles:true}}));
        return;
    }}
}}

function addIcons(){{
    const IMAP={{"Overview":"ti-layout-dashboard","Markets":"ti-chart-bar","Research":"ti-search",
        "Workspace":"ti-briefcase","Intelligence":"ti-brain","Dashboard":"ti-home",
        "Alerts":"ti-alert-triangle","Metals & Crypto":"ti-diamond","Global Markets":"ti-world",
        "IPO Tracker":"ti-building","Search Stock":"ti-search","Compare":"ti-arrows-left-right",
        "Event Impact":"ti-calendar-event","Portfolio":"ti-wallet","Watchlist":"ti-star",
        "Price Alerts":"ti-bell","AI Chat":"ti-message-circle",
        "Morning Briefing":"ti-sun","AI PDF Report":"ti-file-analytics"}};
    const sb=document.querySelector('[data-testid="stSidebar"]'); if(!sb) return;
    sb.querySelectorAll('button').forEach(btn=>{{
        if(btn.dataset.ii) return;
        const t=btn.textContent.trim();
        const ic=IMAP[t];
        if(ic){{
            btn.innerHTML=`<i class="ti ${{ic}}" style="font-size:15px;width:18px;text-align:center;flex-shrink:0" aria-hidden="true"></i><span>${{t}}</span>`;
            btn.dataset.ii='1';
        }}
    }});
}}

document.addEventListener('keydown',e=>{{
    if((e.ctrlKey||e.metaKey)&&e.key==='k'){{e.preventDefault();open?closePal():openPal();return;}}
    if(!open) return;
    if(e.key==='Escape'){{closePal();return;}}
    if(e.key==='ArrowDown'){{e.preventDefault();idx=Math.min(idx+1,results.length-1);updateSel();}}
    else if(e.key==='ArrowUp'){{e.preventDefault();idx=Math.max(idx-1,0);updateSel();}}
    else if(e.key==='Enter'){{e.preventDefault();palSelect(idx);}}
}});
function updateSel(){{
    document.querySelectorAll('.pal-row').forEach((r,i)=>{{
        r.classList.toggle('pal-sel',i===idx);
        if(i===idx) r.scrollIntoView({{block:'nearest'}});
    }});
}}
document.getElementById('ssc-inp').addEventListener('input',e=>render(e.target.value));
document.getElementById('ssc-pal').addEventListener('click',e=>{{if(e.target.id==='ssc-pal')closePal();}});
const mo=new MutationObserver(addIcons);
mo.observe(document.body,{{childList:true,subtree:true}});
addIcons();
}})();
</script>
""", unsafe_allow_html=True)

# ── Ticker Tape ───────────────────────────────────────────────────
@st.cache_data(ttl=300)
def ticker_data():
    return stock_data.get_ticker_prices(list(STOCK_KEYWORDS.keys())[:18])

def render_ticker(prices):
    if not prices: return ""
    txt = T['txt']; brd = T['brd']
    items = "".join(
        f'<span style="display:inline-flex;align-items:center;gap:5px;margin:0 18px;'
        f'font-family:monospace;font-size:12px;font-weight:500;'
        f'color:{"#10b981" if c>=0 else "#f43f5e"}">'
        f'{"▲" if c>=0 else "▼"} <b>{t}</b> ₹{p:,.2f}'
        f'<span style="opacity:.55;font-size:11px">({c:+.2f}%)</span></span>'
        for t,(p,c) in prices.items())
    return (f'<div class="tkr-wrap"><div class="tkr-inner">{items*3}</div></div>')

st.markdown(render_ticker(ticker_data()), unsafe_allow_html=True)

# ── Helpers ───────────────────────────────────────────────────────
def sc(s):
    try: v=int(float(s)); return "#10b981" if v>=60 else "#f43f5e" if v<=40 else "#f59e0b"
    except: return "#f59e0b"

def add_recent(t):
    r=st.session_state.recent_stocks
    if t in r: r.remove(t)
    r.insert(0,t); st.session_state.recent_stocks=r[:5]

def premium_gate(name):
    st.markdown(f"""<div class="g-card" style="text-align:center;padding:60px 24px;border-color:rgba(139,92,246,.3);background:{'linear-gradient(135deg,#1a0a2e,#0a1628)' if IS_DARK else 'linear-gradient(135deg,#f5f3ff,#ede9fe)'}">
        <div style="font-size:52px;margin-bottom:14px">👑</div>
        <h2 style="color:{'#c084fc' if IS_DARK else '#7c3aed'};margin:0 0 8px;font-size:20px">{name}</h2>
        <p style="color:{'rgba(148,163,184,.5)' if IS_DARK else 'rgba(100,116,139,.6)'};margin:0;font-size:13px">
        Enter your premium code in Settings to unlock.</p></div>""", unsafe_allow_html=True); st.stop()

def meter(score):
    c=sc(score); txt=("Very Positive" if score>=80 else "Positive" if score>=60 else
                       "Neutral" if score>=40 else "Negative" if score>=20 else "Very Negative")
    st.markdown(f"""<div class="m-bg"><div class="m-fill" style="--w:{score}%;background:linear-gradient(90deg,{c}88,{c})">{score}/100</div></div>
    <div style="display:flex;justify-content:space-between;font-size:10.5px;color:rgba(148,163,184,.4);margin-top:3px">
    <span>Very Negative</span><span style="color:{c};font-weight:500">{txt}</span><span>Very Positive</span></div>
    """, unsafe_allow_html=True)

# ── Charts ────────────────────────────────────────────────────────
def _pcfg(fig, h=300):
    gc = '#1a2332' if IS_DARK else '#e2e8f0'
    pc = 'rgba(13,18,28,.6)' if IS_DARK else 'rgba(248,250,252,.8)'
    fig.update_layout(height=h, margin=dict(t=30,b=18,l=42,r=18),
        paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor=pc,
        font=dict(color=T['nav'],family='Inter',size=11),
        xaxis=dict(gridcolor=gc,showgrid=True,zeroline=False,showline=False),
        yaxis=dict(gridcolor=gc,showgrid=True,zeroline=False,showline=False),
        legend=dict(font=dict(size=11,color=T['nav'])))
    return fig

def pie_chart(pos,neg,neu):
    fig=px.pie(names=["Positive","Negative","Neutral"],values=[pos,neg,neu],
        color=["Positive","Negative","Neutral"],
        color_discrete_map={"Positive":"#10b981","Negative":"#f43f5e","Neutral":"#374151" if IS_DARK else "#94a3b8"},
        hole=0.52)
    fig.update_traces(textfont=dict(color='white',size=11),
        marker=dict(line=dict(color=T['bg'],width=2)))
    fig.update_layout(height=250,margin=dict(t=8,b=8,l=8,r=8),
        paper_bgcolor='rgba(0,0,0,0)',
        legend=dict(orientation="h",y=-0.12,font=dict(size=11,color=T['nav'])))
    return fig

def line_chart(data,color="#3b82f6"):
    fig=go.Figure(go.Scatter(x=data.index,y=data["Close"],mode="lines",
        line=dict(color=color,width=2),fill="tozeroy",
        fillcolor=f"rgba(59,130,246,0.06)"))
    return _pcfg(fig,300)

def heatmap_chart(rows):
    if not rows: return None
    names,vals,scores,labels=[],[],[],[]
    for r in rows:
        names.append(r[0]); vals.append(max(1,r[1]+r[2]+r[3]))
        s=r[4] or 50; scores.append(s)
        labels.append(f"{r[0]}<br><b>{s}/100</b><br>{r[5] or 'Neutral'}")
    fig=px.treemap(names=names,parents=[""]*len(names),values=vals,color=scores,
        color_continuous_scale=["#f43f5e","#f59e0b","#10b981"],
        range_color=[0,100],color_continuous_midpoint=50,custom_data=[labels])
    fig.update_traces(texttemplate="%{customdata[0]}",textfont_size=11,
        marker=dict(line=dict(width=2,color=T['bg'])))
    fig.update_layout(height=420,margin=dict(t=8,b=8,l=8,r=8),
        paper_bgcolor='rgba(0,0,0,0)',
        coloraxis_colorbar=dict(title="Score",tickfont=dict(color=T['nav'],size=10)))
    return fig

def tech_chart(hist,ticker):
    has_rsi='RSI' in hist.columns and not hist['RSI'].dropna().empty
    has_bb='BB_Upper' in hist.columns
    rows=3 if has_rsi else 2; heights=[0.6,0.2,0.2] if has_rsi else [0.7,0.3]
    fig=make_subplots(rows=rows,cols=1,shared_xaxes=True,
        vertical_spacing=0.04,row_heights=heights)
    fig.add_trace(go.Candlestick(x=hist.index,open=hist['Open'],high=hist['High'],
        low=hist['Low'],close=hist['Close'],name='Price',
        increasing_line_color='#10b981',decreasing_line_color='#f43f5e',
        increasing_fillcolor='rgba(16,185,129,.2)',
        decreasing_fillcolor='rgba(244,63,94,.2)'),row=1,col=1)
    if has_bb:
        for c_,d_ in [('BB_Upper','dash'),('BB_Lower','dash'),('BB_Mid','dot')]:
            if c_ in hist.columns:
                fig.add_trace(go.Scatter(x=hist.index,y=hist[c_],name=c_,
                    line=dict(color='rgba(99,102,241,.4)',dash=d_,width=1),
                    showlegend=False),row=1,col=1)
    vc=['#10b981' if c>=o else '#f43f5e' for c,o in zip(hist['Close'],hist['Open'])]
    fig.add_trace(go.Bar(x=hist.index,y=hist['Volume'],marker_color=vc,
        name='Volume',opacity=0.65),row=2,col=1)
    if has_rsi:
        fig.add_trace(go.Scatter(x=hist.index,y=hist['RSI'],name='RSI',
            line=dict(color='#f59e0b',width=1.5)),row=3,col=1)
        fig.add_hline(y=70,line_dash='dash',line_color='rgba(244,63,94,.4)',row=3,col=1)
        fig.add_hline(y=30,line_dash='dash',line_color='rgba(16,185,129,.4)',row=3,col=1)
    gc='#1a2332' if IS_DARK else '#e2e8f0'
    pc='rgba(13,18,28,.6)' if IS_DARK else 'rgba(248,250,252,.8)'
    fig.update_layout(height=580,xaxis_rangeslider_visible=False,showlegend=False,
        margin=dict(t=16,b=16,l=48,r=16),
        paper_bgcolor='rgba(0,0,0,0)',plot_bgcolor=pc,
        font=dict(color=T['nav'],family='Inter',size=11))
    for ax in fig.layout:
        if 'xaxis' in ax or 'yaxis' in ax:
            fig.layout[ax].update(gridcolor=gc,zeroline=False,showline=False)
    return fig

# ── Sidebar ───────────────────────────────────────────────────────
with st.sidebar:
    # Palette bridge input
    plt_val = st.text_input("", placeholder="__plt__", key="_plt_inp",
                             label_visibility="hidden")
    if plt_val and plt_val != st.session_state._plt_prev:
        st.session_state._plt_prev = plt_val
        if plt_val.startswith("page:"):
            pg = plt_val[5:]
            if pg in ALL_PAGES:
                st.session_state.page = pg
        elif plt_val.startswith("stock:"):
            st.session_state["srch_t"] = plt_val[6:]
            st.session_state.page = "Search Stock"
        st.rerun()

    # Brand
    acc = T['acc']
    nav_c = T['nav']
    st.markdown(f"""
    <div style="padding:18px 14px 14px;display:flex;align-items:center;gap:10px">
      <div style="width:30px;height:30px;border-radius:8px;background:{acc};
                  display:flex;align-items:center;justify-content:center;
                  font-size:14px;font-weight:700;color:white;flex-shrink:0">S</div>
      <div>
        <div style="font-size:14px;font-weight:600;color:{T['txt']};letter-spacing:-.2px">StockSense</div>
        <div style="font-size:10px;color:{'rgba(100,120,150,.5)' if IS_DARK else 'rgba(100,116,139,.5)'};
                    letter-spacing:.04em;margin-top:1px">INDIA · NIFTY 500+</div>
      </div>
      <div style="margin-left:auto;font-size:10px;color:{'rgba(100,120,150,.4)' if IS_DARK else 'rgba(100,116,139,.4)'};
                  background:{'rgba(255,255,255,.04)' if IS_DARK else 'rgba(0,0,0,.04)'};
                  border:1px solid {T['brd']};border-radius:5px;padding:2px 6px;cursor:pointer"
           onclick="(typeof openPal === 'function') && openPal()">⌘K</div>
    </div>
    <div style="height:.5px;background:{T['brd']};margin:0 12px 6px"></div>
    """, unsafe_allow_html=True)

    # Primary navigation
    current_area = get_area(st.session_state.page)
    for area_name, area_data in AREA_MAP.items():
        ic = area_data["icon"]
        if area_name == current_area:
            st.markdown(f"""<div class="nav-area-on">
                <i class="ti {ic}" aria-hidden="true"></i>{area_name}</div>""",
                unsafe_allow_html=True)
        else:
            if st.button(area_name, key=f"a_{area_name}", use_container_width=True):
                st.session_state.page = DEFAULT_PAGES[area_name]; st.rerun()

    # Contextual panel
    st.markdown(f'<div class="nav-sep"></div><div class="nav-lbl">{current_area}</div>',
                unsafe_allow_html=True)

    for pg in AREA_MAP[current_area]["pages"]:
        ic = PAGE_ICONS.get(pg, "ti-dot")
        if pg == st.session_state.page:
            st.markdown(f"""<div class="nav-page-on">
                <i class="ti {ic}" aria-hidden="true"></i>{pg}</div>""",
                unsafe_allow_html=True)
        else:
            if st.button(pg, key=f"p_{pg}", use_container_width=True):
                st.session_state.page = pg; st.rerun()

    # Recently viewed (Research area)
    if current_area == "Research" and st.session_state.recent_stocks:
        st.markdown('<div style="height:6px"></div>'
                    f'<div class="nav-lbl">Recently Viewed</div>', unsafe_allow_html=True)
        chips = "".join(
            f'<span style="display:inline-block;font-size:10px;'
            f'color:{"rgba(148,163,184,.5)" if IS_DARK else "rgba(100,116,139,.5)"};'
            f'background:{"rgba(255,255,255,.04)" if IS_DARK else "rgba(0,0,0,.04)"};'
            f'border:.5px solid {T["brd"]};border-radius:4px;padding:2px 8px;margin:2px;'
            f'cursor:pointer" onclick="(typeof setNav!==\'undefined\')&&(window._rv=\'{t}\',setPalNav(\'stock:\'+\'{t}\'))">{t}</span>'
            for t in st.session_state.recent_stocks)
        st.markdown(f'<div style="padding:2px 12px 6px">{chips}</div>', unsafe_allow_html=True)

    # Gap + settings
    st.markdown('<div style="height:12px"></div>'
                f'<div class="nav-sep"></div>'
                f'<div class="nav-lbl">Settings</div>', unsafe_allow_html=True)

    theme_choice = st.radio("", ["Light","Dark","AMOLED"],
        index=["Light","Dark","AMOLED"].index(st.session_state.theme),
        label_visibility="collapsed", horizontal=True)
    if theme_choice != st.session_state.theme:
        st.session_state.theme = theme_choice; st.rerun()

    with st.expander("API & Premium", expanded=False):
        api_key = st.text_input("Anthropic API Key", type="password", key="api_k")
        prem_code = st.text_input("Premium Code", type="password", key="prem_c")
        if st.button("Activate", key="act_btn"):
            if prem_code == PREMIUM_CODE:
                st.session_state.premium = True; st.success("✅ Active!")
            else: st.error("Invalid code")
        if st.session_state.premium: st.success("👑 Premium")

    st.markdown('<div class="refresh-wrap">', unsafe_allow_html=True)
    if st.button("↻  Refresh & Analyze News", key="refresh", use_container_width=True):
        ak = st.session_state.get("api_k","")
        with st.spinner("Fetching latest news..."):
            n = news_fetcher.run_pipeline(api_key=ak)
        st.success(f"✅ {n} articles processed")
    st.markdown('</div>', unsafe_allow_html=True)

    st.markdown(f"""<div style="padding:10px 13px 14px;font-size:9.5px;
        color:{'rgba(100,120,150,.35)' if IS_DARK else 'rgba(100,116,139,.4)'};line-height:1.6">
        Educational use only · Not financial advice<br>
        <span style="color:{'rgba(100,120,150,.25)' if IS_DARK else 'rgba(100,116,139,.25)'}">⌘K — command palette</span>
    </div>""", unsafe_allow_html=True)

# ── Read api_key from session ────────────────────────────────────
api_key = st.session_state.get("api_k", "")
PAGE    = st.session_state.page

# ── Global Search Bar ────────────────────────────────────────────
_brd_c = T['brd']; _bg_c = '#0d1420' if IS_DARK else '#f8fafc'
_txt_c = T['txt']; _nav_c = T['nav']
st.markdown(f"""<div style="background:{_bg_c};border:1px solid {_brd_c};
    border-radius:12px;padding:12px 16px;margin-bottom:18px">""", unsafe_allow_html=True)
gs1, gs2 = st.columns([5,1])
with gs1:
    gsearch = st.text_input("", key="gs", label_visibility="collapsed",
        placeholder="🔍  Search any stock — type name or NSE ticker (e.g. Reliance, ZOMATO, IRFC, Tata Power)...")
with gs2:
    st.button("Search", key="gsbtn", use_container_width=True)
st.markdown(f'<div style="font-size:10.5px;color:{"rgba(100,120,150,.4)" if IS_DARK else "rgba(100,116,139,.45)"};margin-top:4px">Search across 249 tracked stocks + any NSE listed company · or press <b>⌘K</b></div></div>',
            unsafe_allow_html=True)

if gsearch:
    matches=[t for t in STOCK_KEYWORDS
             if gsearch.upper() in t or any(gsearch.lower() in k for k in STOCK_KEYWORDS[t])]
    if matches:
        st.session_state["srch_t"]=matches[0]; st.session_state.page="Search Stock"; PAGE="Search Stock"
    else:
        test=stock_data.get_stock_history(gsearch.upper(),"5d")
        if not test.empty:
            st.session_state["srch_t"]=gsearch.upper(); st.session_state.page="Search Stock"; PAGE="Search Stock"

# ════════════════════════════════════════════════════════════════
# PAGE ROUTING
# ════════════════════════════════════════════════════════════════
TC = T['txt']; BC = T['brd']; BG = _bg_c

def divider():
    st.markdown(f'<div style="height:.5px;background:{BC};margin:16px 0"></div>', unsafe_allow_html=True)

def section(title):
    st.markdown(f'<div style="font-size:15px;font-weight:600;color:{TC};margin-bottom:12px">{title}</div>', unsafe_allow_html=True)

def mcard(col, lbl, val, delta=None):
    clr = "#10b981" if delta and str(delta).lstrip('+').replace('.','').replace('%','').replace('-','').isdigit() and float(str(delta).replace('%','').replace('+',''))>=0 else "#f43f5e" if delta else TC
    with col:
        st.markdown(f'<div class="m-card"><div class="m-lbl">{lbl}</div>'
                    f'<div class="m-val">{val}</div>'
                    f'{f"<div style=font-size:12px;color:{clr};margin-top:2px>{delta}</div>" if delta else ""}'
                    f'</div>', unsafe_allow_html=True)

# ── Dashboard ─────────────────────────────────────────────────────
if PAGE == "Dashboard":
    rows = db.get_all_summaries()
    if rows:
        best=max(rows,key=lambda x:x[4] or 0); bp,bc=stock_data.get_latest_price(best[0])
        hs=stock_data.get_stock_health_score(best[4] or 50,best[0]); bcc="#10b981" if (bc or 0)>=0 else "#f43f5e"
        st.markdown(f"""<div style="background:{'linear-gradient(135deg,#041a0e,#0a1628)' if IS_DARK else 'linear-gradient(135deg,#f0fdf4,#ecfdf5)'};
            border:1px solid rgba({'16,185,129' if IS_DARK else '5,150,105'},.3);border-radius:14px;
            padding:22px 24px;margin-bottom:18px;position:relative;overflow:hidden">
          <div style="position:absolute;top:-50px;right:-50px;width:180px;height:180px;
            border-radius:50%;background:radial-gradient(circle,rgba(16,185,129,.1),transparent)"></div>
          <div style="font-size:10px;font-weight:600;letter-spacing:.1em;text-transform:uppercase;
            color:{'rgba(52,211,153,.6)' if IS_DARK else '#059669'};margin-bottom:10px">⭐ Stock of the Day</div>
          <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:14px">
            <div>
              <div style="font-size:34px;font-weight:700;color:#10b981;letter-spacing:-1px">{best[0]}</div>
              <div style="font-size:13px;color:{'rgba(148,163,184,.5)' if IS_DARK else 'rgba(100,116,139,.6)'};margin:4px 0">{best[5] or 'Neutral'}</div>
              {f'<div style="font-size:18px;font-weight:600;color:{TC}">₹{bp:,.2f} <span style="font-size:13px;color:{bcc}">{bc:+.2f}%</span></div>' if bp else ''}
            </div>
            <div style="text-align:right">
              <div style="font-size:46px;font-weight:700;color:#10b981;line-height:1">{best[4] or 50}</div>
              <div style="font-size:10px;color:{'rgba(100,120,150,.5)' if IS_DARK else 'rgba(100,116,139,.5)'};text-transform:uppercase;letter-spacing:.06em">Sentiment /100</div>
              <div style="font-size:12px;color:#10b981;margin-top:4px">Health: {hs}/100</div>
            </div>
          </div></div>""", unsafe_allow_html=True)

    market=stock_data.get_market_summary(); nifty=market.get("Nifty 50",{}); sensex=market.get("Sensex",{})
    c1,c2,c3,c4=st.columns(4)
    mcard(c1,"🟢 Nifty 50", f"₹{nifty['price']:,.2f}" if nifty.get('price') else "N/A", f"{nifty.get('change',0):+.2f}%" if nifty.get('price') else None)
    mcard(c2,"🔵 Sensex",   f"₹{sensex['price']:,.2f}" if sensex.get('price') else "N/A", f"{sensex.get('change',0):+.2f}%" if sensex.get('price') else None)
    mcard(c3,"📊 Tracked",  str(len(STOCK_KEYWORDS)))
    total_news=sum(r[1]+r[2]+r[3] for r in (rows or []))
    mcard(c4,"📰 News",     str(total_news))
    if not rows: st.info("No data — click ↻ Refresh & Analyze News in the sidebar."); st.stop()
    if db.get_alerts(): st.warning(f"⚠️ Negative news spikes detected. Check the Alerts page.")
    divider()

    col_chart,col_news=st.columns([7,3])
    with col_chart:
        section("📊 Nifty 50 — Last 30 Days")
        nh=stock_data.get_nifty_history("1mo")
        if not nh.empty: st.plotly_chart(line_chart(nh),use_container_width=True)
    with col_news:
        section("📰 Live News Feed")
        st.markdown(f'<div style="background:{BG};border:1px solid {BC};border-radius:10px;padding:12px;max-height:300px;overflow-y:auto">', unsafe_allow_html=True)
        all_news=[]
        for r in (rows or [])[:8]:
            for n in db.get_news_for_stock(r[0])[:2]: all_news.append((r[0],n[0],n[1]))
        for ticker,headline,sentiment in all_news[:16]:
            bd="#10b981" if sentiment=="Positive" else "#f43f5e" if sentiment=="Negative" else BC
            st.markdown(f"""<div style="padding:7px 10px;border-radius:7px;margin:3px 0;
                border-left:3px solid {bd};background:{'rgba(255,255,255,.03)' if IS_DARK else 'rgba(0,0,0,.02)'}">
                <div style="font-size:9.5px;color:{'rgba(100,120,150,.45)' if IS_DARK else 'rgba(100,116,139,.5)'};margin-bottom:2px">{ticker}</div>
                <div style="font-size:11px;color:{TC};line-height:1.4">{headline[:72]}{"…" if len(headline)>72 else ""}</div>
            </div>""", unsafe_allow_html=True)
        st.markdown('</div>', unsafe_allow_html=True)
    divider()

    section("🏆 Top 3 Stocks of the Day")
    top3=sorted(rows,key=lambda x:x[1],reverse=True)[:3]
    t1,t2,t3=st.columns(3)
    medals=["🥇","🥈","🥉"]; bds=["#f59e0b","#94a3b8","#cd7c32"]; bgs=["#1a1400","#121420","#140e09"]
    for col,row,medal,bd,bg in zip([t1,t2,t3],top3,medals,bds,bgs):
        score=row[4] or 50; conc=row[5] or "Neutral"; clr=sc(score)
        with col:
            st.markdown(f"""<div style="background:{'linear-gradient(135deg,'+bg+','+bd+'10)' if IS_DARK else '#fff'};
                border:1px solid {'rgba(255,255,255,.07)' if IS_DARK else BC};
                border-radius:12px;padding:18px;text-align:center;
                transition:all .2s;cursor:default">
                <div style="font-size:24px">{medal}</div>
                <div style="font-size:18px;font-weight:600;color:{TC};margin:6px 0 2px">{row[0]}</div>
                <div style="font-size:24px;font-weight:700;color:{bd}">{score}<span style="font-size:12px">/100</span></div>
                <div style="font-size:11px;color:{'rgba(148,163,184,.4)' if IS_DARK else 'rgba(100,116,139,.5)'};margin:4px 0">🟢 {row[1]} &nbsp;·&nbsp; 🔴 {row[2]}</div>
                <div style="font-size:11px;font-weight:500;color:{clr};margin-top:3px">{conc}</div>
            </div>""", unsafe_allow_html=True)
    divider()

    cs,ch=st.columns([1,2])
    with cs:
        section("🏭 Sector Sentiment")
        for sector,avg in sorted(stock_data.get_sector_analysis(rows).items(),key=lambda x:x[1],reverse=True):
            c=sc(avg)
            st.markdown(f"""<div style="margin-bottom:9px">
                <div style="display:flex;justify-content:space-between;font-size:11.5px;color:{'rgba(148,163,184,.5)' if IS_DARK else 'rgba(100,116,139,.6)'};margin-bottom:2px">
                <span>{sector}</span><span style="color:{c};font-weight:500">{avg}/100</span></div>
                <div style="background:{'#1a2332' if IS_DARK else '#e2e8f0'};border-radius:4px;height:5px">
                <div style="background:{c};width:{avg}%;height:5px;border-radius:4px;transition:width 1s ease"></div></div>
            </div>""", unsafe_allow_html=True)
    with ch:
        section("🗺️ Sentiment Heatmap")
        hm=heatmap_chart(rows)
        if hm: st.plotly_chart(hm,use_container_width=True)
    divider()

    section("📋 All Stocks")
    df=pd.DataFrame(rows,columns=["Ticker","Positive","Negative","Neutral","Score","Conclusion","Alert","Updated"])
    def _cc(v):
        if v=="Profitable": return f"background:#{'0d2818' if IS_DARK else 'd1fae5'};color:#10b981"
        if v=="Not Profitable": return f"background:#{'2e1a1a' if IS_DARK else 'fee2e2'};color:#f43f5e"
        return f"background:#{'1a1e2e' if IS_DARK else 'f1f5f9'};color:{'#4b5563' if IS_DARK else '#64748b'}"
    def _cs(v):
        try:
            i=int(float(v))
            if i>=60: return f"background:#{'0d2818' if IS_DARK else 'd1fae5'};color:#10b981"
            if i<=40: return f"background:#{'2e1a1a' if IS_DARK else 'fee2e2'};color:#f43f5e"
            return f"background:#{'1a1a0a' if IS_DARK else 'fef3c7'};color:#f59e0b"
        except: return ""
    st.dataframe(df[["Ticker","Positive","Negative","Neutral","Score","Conclusion"]].style.map(_cc,subset=["Conclusion"]).map(_cs,subset=["Score"]),use_container_width=True,height=420)


# ── Alerts ────────────────────────────────────────────────────────
elif PAGE == "Alerts":
    section("⚠️ Negative News Spike Alerts")
    alerts=db.get_alerts()
    if not alerts:
        st.success("✅ No negative spikes detected across all tracked stocks.")
    else:
        st.markdown(f'<div style="font-size:13px;color:#f43f5e;margin-bottom:12px">{len(alerts)} stock(s) have concerning news patterns.</div>',unsafe_allow_html=True)
        for ticker,neg,pos,score in alerts:
            st.markdown(f"""<div class="g-card" style="border-color:rgba(244,63,94,.3);{'background:rgba(44,26,26,.8)' if IS_DARK else 'background:#fff1f2'};margin-bottom:10px">
                <div style="display:flex;align-items:center;justify-content:space-between">
                  <div style="font-size:16px;font-weight:600;color:{TC}">{ticker}</div>
                  <div style="font-size:12px;color:#f43f5e;font-weight:500">Score: {int(score or 0)}/100</div>
                </div>
                <div style="font-size:12px;color:{'rgba(148,163,184,.5)' if IS_DARK else 'rgba(100,116,139,.6)'};margin:6px 0">
                🔴 {neg} negative &nbsp;·&nbsp; 🟢 {pos} positive &nbsp;·&nbsp; Excess: +{neg-pos}</div>
            </div>""", unsafe_allow_html=True)
            for h,sent,_,_,link,_ in db.get_news_for_stock(ticker):
                if sent=="Negative": st.markdown(f"- 🔴 [{h[:90]}]({link})")
            st.markdown('<div style="height:8px"></div>',unsafe_allow_html=True)
    divider()
    section("🔔 Price Alerts Status")
    for alert in db.get_active_alerts():
        id_,ticker,target,direction,created,_=alert
        cp,_=stock_data.get_latest_price(ticker)
        triggered=(cp and direction=="above" and cp>=target) or (cp and direction=="below" and cp<=target)
        bd="#10b981" if triggered else BC
        st.markdown(f"""<div class="g-card" style="border-color:{bd};margin:5px 0;padding:12px 16px">
            <b style="color:{TC}">{ticker}</b> · {direction} ₹{target:,.2f}
            <span style="color:{'rgba(148,163,184,.4)' if IS_DARK else 'rgba(100,116,139,.5)'};font-size:11px">
            &nbsp;(Now: {'₹'+f'{cp:,.2f}' if cp else 'N/A'})</span>
            <span style="float:right;color:{'#10b981' if triggered else 'rgba(148,163,184,.4)'};font-size:12px">
            {'✅ Triggered' if triggered else '⏳ Watching'}</span></div>""", unsafe_allow_html=True)
        if triggered: db.mark_triggered(id_)
        if st.button("❌ Delete",key=f"dpa_{id_}"): db.delete_price_alert(id_); st.rerun()


# ── Metals & Crypto ───────────────────────────────────────────────
elif PAGE == "Metals & Crypto":
    section("📦 Metals, Commodities & Cryptocurrency")
    with st.spinner("Fetching live prices..."):
        data=stock_data.get_metals_crypto()
    metals={k:v for k,v in data.items() if any(x in k for x in ["Gold","Silver","Crude","Gas"])}
    crypto={k:v for k,v in data.items() if any(x in k for x in ["Bitcoin","Ethereum","BNB","Solana"])}
    def mkt_card(col,name,info):
        p=info.get("price"); c=info.get("change",0)
        with col:
            if p:
                clr="#10b981" if c>=0 else "#f43f5e"
                st.markdown(f'<div class="m-card"><div class="m-lbl">{name}</div>'
                            f'<div class="m-val">${p:,.2f}</div>'
                            f'<div style="font-size:12px;color:{clr};margin-top:2px">{"▲" if c>=0 else "▼"} {abs(c):.2f}%</div></div>',
                            unsafe_allow_html=True)
            else:
                st.markdown(f'<div class="m-card"><div class="m-lbl">{name}</div><div class="m-val" style="color:rgba(148,163,184,.3)">N/A</div></div>',unsafe_allow_html=True)
    st.markdown(f'<div style="font-size:13px;font-weight:500;color:{TC};margin-bottom:10px">🥇 Metals & Commodities</div>',unsafe_allow_html=True)
    mc=st.columns(len(metals))
    for col,(n,i) in zip(mc,metals.items()): mkt_card(col,n,i)
    divider()
    st.markdown(f'<div style="font-size:13px;font-weight:500;color:{TC};margin-bottom:10px">₿ Cryptocurrency</div>',unsafe_allow_html=True)
    cc=st.columns(len(crypto))
    for col,(n,i) in zip(cc,crypto.items()): mkt_card(col,n,i)
    divider()
    from config import METALS_CRYPTO
    sel=st.selectbox("View chart:",list(METALS_CRYPTO.keys()))
    ha=stock_data.get_stock_history(METALS_CRYPTO[sel],"1mo")
    if not ha.empty:
        af=go.Figure(go.Scatter(x=ha.index,y=ha["Close"],mode="lines",
            line=dict(color="#f59e0b",width=2),fill="tozeroy",fillcolor="rgba(245,158,11,.06)"))
        _pcfg(af,300); af.update_layout(title=f"{sel} — Last 30 Days"); st.plotly_chart(af,use_container_width=True)


# ── Global Markets ────────────────────────────────────────────────
elif PAGE == "Global Markets":
    section("🌍 Global Market Impact on Indian Stocks")
    with st.spinner("Fetching..."):
        gm=stock_data.get_global_markets()
    gc=st.columns(3)
    for i,(n,info) in enumerate(gm.items()):
        p=info.get("price"); c=info.get("change",0)
        if p:
            clr="#10b981" if c>=0 else "#f43f5e"
            gc[i%3].markdown(f'<div class="m-card" style="margin-bottom:10px"><div class="m-lbl">{n}</div>'
                f'<div class="m-val">{p:,.2f}</div>'
                f'<div style="font-size:12px;color:{clr};margin-top:2px">{"▲" if c>=0 else "▼"} {abs(c):.2f}%</div></div>',
                unsafe_allow_html=True)
    divider()
    section("S&P 500 vs Nifty 50 — Last 30 Days")
    sp=stock_data.get_stock_history("^GSPC","1mo"); nf=stock_data.get_nifty_history("1mo")
    if not sp.empty and not nf.empty:
        cf=go.Figure()
        cf.add_trace(go.Scatter(x=sp.index,y=sp["Close"],name="S&P 500",line=dict(color="#3b82f6",width=2),yaxis="y1"))
        cf.add_trace(go.Scatter(x=nf.index,y=nf["Close"],name="Nifty 50",line=dict(color="#10b981",width=2),yaxis="y2"))
        gc2='#1a2332' if IS_DARK else '#e2e8f0'; pc2='rgba(13,18,28,.6)' if IS_DARK else 'rgba(248,250,252,.8)'
        cf.update_layout(height=380,yaxis=dict(title="S&P 500",side="left",gridcolor=gc2,zeroline=False),
            yaxis2=dict(title="Nifty 50",side="right",overlaying="y",gridcolor=gc2,zeroline=False),
            legend=dict(orientation="h",font=dict(color=T['nav'])),
            margin=dict(t=20,b=18,l=48,r=48),paper_bgcolor='rgba(0,0,0,0)',plot_bgcolor=pc2,
            font=dict(color=T['nav'],family='Inter',size=11))
        st.plotly_chart(cf,use_container_width=True)
    st.info("💡 When US markets fall significantly, Indian markets typically open lower the next trading day.")


# ── IPO Tracker ───────────────────────────────────────────────────
elif PAGE == "IPO Tracker":
    section("🏢 IPO Tracker — Indian Markets")
    for ipo in UPCOMING_IPOS:
        sc_c="#10b981" if ipo["status"]=="Open" else "#3b82f6" if ipo["status"]=="Listed" else "#f59e0b"
        gmp_c="#10b981" if "+" in str(ipo.get("gmp","")) else "#f43f5e"
        st.markdown(f"""<div class="g-card" style="margin-bottom:10px;padding:16px 18px">
            <div style="display:flex;justify-content:space-between;align-items:center">
              <span style="font-size:15px;font-weight:600;color:{TC}">{ipo['company']}
              <span style="background:{'rgba('+('16,185,129' if ipo['status']=='Listed' else '59,130,246')+', .12)'};color:{sc_c};
                padding:2px 9px;border-radius:12px;font-size:10px;margin-left:8px">{ipo['status']}</span></span>
              <span style="color:{gmp_c};font-weight:500;font-size:13px">GMP: {ipo.get('gmp','N/A')}</span>
            </div>
            <div style="display:flex;gap:18px;margin-top:9px;font-size:11.5px;color:{'rgba(148,163,184,.45)' if IS_DARK else 'rgba(100,116,139,.6)'}">
              <span>📅 Open: {ipo['open']}</span><span>📅 Close: {ipo['close']}</span>
              <span>💰 {ipo['price_band']}</span><span>📦 Lot: {ipo['lot_size']}</span>
            </div></div>""", unsafe_allow_html=True)


# ── Search Stock ──────────────────────────────────────────────────
elif PAGE == "Search Stock":
    if st.session_state.get("srch_t"):
        ticker=st.session_state["srch_t"]
        st.success(f"Showing: **{ticker}**")
        if st.button("← Clear search"): st.session_state["srch_t"]=None; st.rerun()
    else:
        lsearch=st.text_input("",placeholder="Type stock name or NSE ticker…",key="lsrch",label_visibility="collapsed")
        if lsearch:
            matches=[t for t in STOCK_KEYWORDS if lsearch.upper() in t or any(lsearch.lower() in k for k in STOCK_KEYWORDS[t])]
            if matches: ticker=st.selectbox("Select:",matches)
            else:
                test=stock_data.get_stock_history(lsearch.upper(),"5d")
                if not test.empty: ticker=lsearch.upper(); st.success(f"✅ Found on NSE")
                else: st.error(f"'{lsearch}' not found."); st.stop()
        else:
            ticker=st.selectbox("",list(STOCK_KEYWORDS.keys()),label_visibility="collapsed")

    add_recent(ticker)
    summary=db.get_summary_for_stock(ticker)

    wc,wb=st.columns([5,1])
    with wc:
        sb_badge=f'<span style="background:rgba(59,130,246,.12);color:#3b82f6;padding:2px 9px;border-radius:12px;font-size:10px;margin-left:10px">Sensex 30</span>' if ticker in SENSEX_30 else ""
        st.markdown(f'<h2 style="color:{TC};margin:0 0 4px;font-size:22px;font-weight:600">{ticker}{sb_badge}</h2>',unsafe_allow_html=True)
    with wb:
        in_wl=db.is_in_watchlist(ticker)
        if st.button("⭐ Remove" if in_wl else "☆ Save",use_container_width=True,key="wl_btn"):
            db.remove_from_watchlist(ticker) if in_wl else db.add_to_watchlist(ticker); st.rerun()

    if not summary: st.warning("No data — click ↻ Refresh first."); st.stop()
    _,pos,neg,neu,score,conclusion,alert,last_updated=summary
    score=int(float(score)) if score is not None else 50

    if alert:
        st.markdown(f'<div style="background:rgba(244,63,94,.1);border:1px solid rgba(244,63,94,.3);border-radius:8px;padding:10px 14px;color:#f43f5e;font-size:13px;margin-bottom:10px">⚠️ Negative news spike detected — {neg} negative vs {pos} positive articles</div>',unsafe_allow_html=True)

    m1,m2,m3,m4=st.columns(4)
    for col,lbl,val,clr in [(m1,"Positive",pos,"#10b981"),(m2,"Negative",neg,"#f43f5e"),(m3,"Neutral",neu,"#4b5563"),(m4,"Score",f"{score}/100","#f59e0b")]:
        with col: st.markdown(f'<div class="m-card"><div class="m-lbl">{lbl}</div><div class="m-val" style="color:{clr}">{val}</div></div>',unsafe_allow_html=True)
    divider()

    hcol,scol=st.columns([1,2])
    with hcol:
        health=stock_data.get_stock_health_score(score,ticker); hclr=sc(health)
        hemoji="💚" if health>=60 else "❤️" if health<=40 else "💛"
        st.markdown(f"""<div class="g-card" style="text-align:center;border-color:rgba({'16,185,129' if health>=60 else '244,63,94' if health<=40 else '245,158,11'},.25)">
            <div style="font-size:36px">{hemoji}</div>
            <div style="font-size:38px;font-weight:700;color:{hclr};line-height:1.1">{health}</div>
            <div style="font-size:10px;color:{'rgba(100,120,150,.5)' if IS_DARK else 'rgba(100,116,139,.5)'};text-transform:uppercase;letter-spacing:.06em">Health Score /100</div>
            <div style="font-size:12px;color:{hclr};margin-top:5px">{"Healthy" if health>=60 else "Risky" if health<=40 else "Moderate"}</div>
        </div>""", unsafe_allow_html=True)
    with scol:
        st.markdown(f'<div style="font-size:12px;font-weight:500;color:{"rgba(148,163,184,.5)" if IS_DARK else "rgba(100,116,139,.6)"};margin-bottom:6px">Sentiment Score</div>',unsafe_allow_html=True)
        meter(score)
        st.markdown('<div style="height:10px"></div>',unsafe_allow_html=True)
        if conclusion=="Profitable":
            st.markdown(f'<div style="background:rgba(16,185,129,.1);border:1px solid rgba(16,185,129,.25);border-radius:8px;padding:11px 14px;color:#10b981;font-weight:500;font-size:13px">✅ {ticker} looks Profitable based on recent news</div>',unsafe_allow_html=True)
        elif conclusion=="Not Profitable":
            st.markdown(f'<div style="background:rgba(244,63,94,.1);border:1px solid rgba(244,63,94,.25);border-radius:8px;padding:11px 14px;color:#f43f5e;font-weight:500;font-size:13px">❌ {ticker} looks Not Profitable based on recent news</div>',unsafe_allow_html=True)
        else:
            st.markdown(f'<div style="background:rgba(245,158,11,.1);border:1px solid rgba(245,158,11,.25);border-radius:8px;padding:11px 14px;color:#f59e0b;font-weight:500;font-size:13px">⚖️ {ticker} sentiment is Neutral</div>',unsafe_allow_html=True)
        div_type,div_msg=stock_data.detect_divergence(ticker,score)
        if div_type:
            st.markdown(f'<div style="background:rgba(99,102,241,.1);border:1px solid rgba(99,102,241,.25);border-radius:8px;padding:9px 14px;color:#818cf8;font-size:12px;margin-top:8px">🔍 <b>{div_type}</b> — {div_msg}</div>',unsafe_allow_html=True)
        st.caption(f"Last updated: {last_updated}")
    divider()

    with st.spinner("Loading financial data..."):
        ratios=stock_data.get_financial_ratios(ticker)
    r_items=[(k,v) for k,v in ratios.items() if v!="N/A"]
    if r_items:
        st.markdown(f'<div style="font-size:12px;font-weight:500;color:{TC};margin-bottom:10px">💹 Financial Ratios <span style="font-size:10px;color:{"rgba(100,120,150,.4)" if IS_DARK else "rgba(100,116,139,.5)"};font-weight:400">· Free — competitors charge ₹999/month</span></div>',unsafe_allow_html=True)
        for i in range(0,len(r_items),5):
            chunk=r_items[i:i+5]; cols=st.columns(len(chunk))
            for col,(k,v) in zip(cols,chunk):
                with col: st.markdown(f'<div style="text-align:center;padding:8px;background:{"rgba(255,255,255,.03)" if IS_DARK else "rgba(0,0,0,.03)"};border-radius:7px;border:1px solid {BC}"><div style="font-size:10px;color:{"rgba(100,120,150,.45)" if IS_DARK else "rgba(100,116,139,.5)"};text-transform:uppercase;letter-spacing:.05em">{k}</div><div style="font-size:14px;font-weight:500;color:{TC};margin-top:3px">{v}</div></div>',unsafe_allow_html=True)
    h52,l52,c52=stock_data.get_52_week(ticker)
    if h52 and l52 and c52:
        divider()
        st.markdown(f'<div style="font-size:12px;font-weight:500;color:{TC};margin-bottom:10px">📅 52-Week Range</div>',unsafe_allow_html=True)
        w1,w2,w3=st.columns(3)
        w1.metric("52W High",f"₹{h52:,.2f}"); w2.metric("Current",f"₹{c52:,.2f}"); w3.metric("52W Low",f"₹{l52:,.2f}")
        rng=max(h52-l52,1); pct=round(((c52-l52)/rng)*100,1)
        st.markdown(f"""<div style="background:{'#1a2332' if IS_DARK else '#e2e8f0'};border-radius:8px;height:9px;margin:8px 0;overflow:hidden">
            <div style="background:linear-gradient(90deg,#f43f5e,#f59e0b,#10b981);width:{pct}%;height:9px;border-radius:8px;transition:width 1.5s ease"></div></div>
            <div style="display:flex;justify-content:space-between;font-size:10px;color:{"rgba(100,120,150,.4)" if IS_DARK else "rgba(100,116,139,.5)"};margin-top:3px">
            <span>₹{l52:,.2f}</span><span style="color:{sc(pct)}">{pct}% above 52W low</span><span>₹{h52:,.2f}</span></div>""",unsafe_allow_html=True)
    divider()

    tab1,tab2,tab3,tab4=st.tabs(["📊 Technical Analysis","📈 Intraday","🎯 Backtest","🔔 Price Alert"])
    with tab1:
        pc=st.selectbox("Period:",["1mo","3mo","6mo","1y"],index=1,key="ptab")
        with st.spinner("Loading..."):
            hist=stock_data.get_technicals(ticker,pc)
        if not hist.empty:
            st.plotly_chart(tech_chart(hist,ticker),use_container_width=True)
            if 'RSI' in hist.columns:
                rs=hist['RSI'].dropna()
                if not rs.empty:
                    rv=round(float(rs.iloc[-1]),1)
                    if rv>70: st.markdown(f'<div style="background:rgba(244,63,94,.1);border:1px solid rgba(244,63,94,.25);border-radius:7px;padding:9px 13px;color:#f43f5e;font-size:12.5px">⚠️ RSI {rv} — Possibly overbought (price may decline)</div>',unsafe_allow_html=True)
                    elif rv<30: st.markdown(f'<div style="background:rgba(16,185,129,.1);border:1px solid rgba(16,185,129,.25);border-radius:7px;padding:9px 13px;color:#10b981;font-size:12.5px">💡 RSI {rv} — Possibly oversold (potential opportunity)</div>',unsafe_allow_html=True)
                    else: st.info(f"RSI {rv} — Neutral zone")
        else: st.info("No technical data available for this period.")

    with tab2:
        with st.spinner("Loading intraday..."):
            intra=stock_data.get_intraday(ticker)
        if not intra.empty:
            ifig=go.Figure(go.Scatter(x=intra.index,y=intra['Close'],mode='lines',
                line=dict(color='#10b981',width=2),fill='tozeroy',fillcolor='rgba(16,185,129,.06)'))
            _pcfg(ifig,310); ifig.update_layout(title=f"{ticker} — Today (5-min)")
            st.plotly_chart(ifig,use_container_width=True)
        else: st.info("Intraday data unavailable — market may be closed.")

    with tab3:
        bc1,bc2=st.columns(2)
        sw=bc1.slider("Short SMA:",5,50,20); lw=bc2.slider("Long SMA:",20,200,50)
        btp=st.selectbox("Period:",["6mo","1y","2y","5y"],index=1,key="btab")
        if st.button("▶ Run Backtest",key="bt_run"):
            hbt,sr,bhr=stock_data.simple_backtest(ticker,btp,sw,lw)
            if hbt is not None:
                r1,r2,r3=st.columns(3)
                r1.metric("Strategy Return",f"{sr:+.1f}%"); r2.metric("Buy & Hold",f"{bhr:+.1f}%"); r3.metric("Winner","Strategy 🎯" if sr>bhr else "Buy & Hold 📦")
                bfig=go.Figure()
                bfig.add_trace(go.Scatter(x=hbt.index,y=hbt['Close'],name='Price',line=dict(color='#3b82f6',width=2)))
                bfig.add_trace(go.Scatter(x=hbt.index,y=hbt['SMA_S'],name=f'SMA {sw}',line=dict(color='#10b981',dash='dash',width=1.5)))
                bfig.add_trace(go.Scatter(x=hbt.index,y=hbt['SMA_L'],name=f'SMA {lw}',line=dict(color='#f43f5e',dash='dash',width=1.5)))
                _pcfg(bfig,340); st.plotly_chart(bfig,use_container_width=True)
            else: st.error("Not enough historical data for this period.")

    with tab4:
        pn,_=stock_data.get_latest_price(ticker)
        if pn: st.info(f"Current price: ₹{pn:,.2f}")
        a1,a2=st.columns(2)
        tgt=a1.number_input("Target ₹:",min_value=0.0,value=float(pn or 0),key="tgt_in")
        dir_=a2.selectbox("Alert when:",["Price goes ABOVE target","Price goes BELOW target"],key="dir_in")
        if st.button("➕ Set Alert",key="set_al"):
            db.add_price_alert(ticker,tgt,"above" if "ABOVE" in dir_ else "below"); st.success(f"✅ Alert set for {ticker}!")
        for a in [x for x in db.get_active_alerts() if x[1]==ticker]:
            ac,ab=st.columns([3,1])
            ac.write(f"{'📈' if a[3]=='above' else '📉'} ₹{a[2]:,.2f} ({a[3]})")
            if ab.button("❌",key=f"da_{a[0]}"): db.delete_price_alert(a[0]); st.rerun()
    divider()
    lft,rgt=st.columns([1,2])
    with lft:
        st.plotly_chart(pie_chart(pos,neg,neu),use_container_width=True)
        st.markdown(f'<div style="font-size:12px;font-weight:500;color:{TC};margin:10px 0 6px">📤 Share</div>',unsafe_allow_html=True)
        st.code(f"{ticker} | Score: {score}/100 | {conclusion}\n🟢 {pos} positive · 🔴 {neg} negative\nStockSense India",language=None)
    with rgt:
        flt=st.selectbox("",["All","Positive","Negative","Neutral"],key="nflt",label_visibility="collapsed")
        news_rows=db.get_news_for_stock(ticker)
        shown=0
        for headline,sentiment,sent_score,pub_date,link,ai_sum in news_rows:
            if flt!="All" and sentiment!=flt: continue
            shown+=1
            if sentiment=="Positive": bd="#10b981"
            elif sentiment=="Negative": bd="#f43f5e"
            else: bd=BC
            sc_d=int(float(sent_score)) if sent_score else 50
            ai_h=f'<div style="font-size:10px;color:{"rgba(100,120,150,.5)" if IS_DARK else "rgba(100,116,139,.5)"};font-style:italic;margin-top:3px">💡 {ai_sum}</div>' if ai_sum else ""
            st.markdown(f"""<div style="background:{'rgba(255,255,255,.025)' if IS_DARK else 'rgba(0,0,0,.02)'};
                border-left:3px solid {bd};border-radius:0 7px 7px 0;
                padding:8px 12px;margin:4px 0">
                <span style="font-size:10.5px;font-weight:600;color:{bd}">{"🟢" if sentiment=="Positive" else "🔴" if sentiment=="Negative" else "⚪"} {sentiment} · {sc_d}/100</span><br>
                <a href="{link}" target="_blank" style="font-size:12px;color:{"rgba(203,213,225,.7)" if IS_DARK else "rgba(30,41,59,.7)"};text-decoration:none;line-height:1.4">{headline}</a>
                <div style="font-size:10px;color:{"rgba(100,120,150,.35)" if IS_DARK else "rgba(100,116,139,.4)"};margin-top:2px">{pub_date}</div>{ai_h}
            </div>""", unsafe_allow_html=True)
        if shown==0: st.info(f"No {flt.lower()} news found.")


# ── Compare ───────────────────────────────────────────────────────
elif PAGE == "Compare":
    section("⚖️ Compare Two Stocks")
    all_t=list(STOCK_KEYWORDS.keys()); c1,c2=st.columns(2)
    sa=c1.selectbox("Stock A:",all_t,index=0,key="sa"); sb=c2.selectbox("Stock B:",all_t,index=1,key="sb")
    if sa==sb: st.warning("Choose two different stocks."); st.stop()
    sum_a=db.get_summary_for_stock(sa); sum_b=db.get_summary_for_stock(sb)
    if not sum_a or not sum_b: st.warning("No data — run ↻ Refresh first."); st.stop()
    _,pa,na,nua,sca,conca,_,_=sum_a; _,pb,nb,nub,scb,concb,_,_=sum_b
    sca=int(float(sca)) if sca else 50; scb=int(float(scb)) if scb else 50
    ca,cb=st.columns(2)
    for col,tkr,pos,neg,neu,score,conc in [(ca,sa,pa,na,nua,sca,conca),(cb,sb,pb,nb,nub,scb,concb)]:
        clr=sc(score)
        with col:
            st.markdown(f"""<div class="g-card" style="text-align:center;border-color:rgba({'16,185,129' if score>=60 else '244,63,94' if score<=40 else '245,158,11'},.2)">
                <div style="font-size:18px;font-weight:600;color:{TC}">{tkr}</div>
                <div style="font-size:44px;font-weight:700;color:{clr};line-height:1.1">{score}</div>
                <div style="font-size:10px;color:{"rgba(100,120,150,.4)" if IS_DARK else "rgba(100,116,139,.5)"};text-transform:uppercase">/100</div>
                <div style="font-size:13px;color:{clr};margin:5px 0">{conc}</div>
                <div style="font-size:11px;color:{"rgba(148,163,184,.4)" if IS_DARK else "rgba(100,116,139,.5)"}">🟢 {pos} &nbsp;·&nbsp; 🔴 {neg}</div>
            </div>""", unsafe_allow_html=True)
            st.plotly_chart(pie_chart(pos,neg,neu),use_container_width=True)
    ha=stock_data.get_stock_history(sa,"1mo"); hb=stock_data.get_stock_history(sb,"1mo")
    if not ha.empty and not hb.empty:
        pf=go.Figure()
        pf.add_trace(go.Scatter(x=ha.index,y=ha["Close"],name=sa,line=dict(color="#3b82f6",width=2)))
        pf.add_trace(go.Scatter(x=hb.index,y=hb["Close"],name=sb,line=dict(color="#f97316",width=2)))
        _pcfg(pf,340); st.plotly_chart(pf,use_container_width=True)
    divider()
    if sca>scb: st.success(f"✅ **{sa}** has stronger sentiment ({sca}/100 vs {scb}/100)")
    elif scb>sca: st.success(f"✅ **{sb}** has stronger sentiment ({scb}/100 vs {sca}/100)")
    else: st.info(f"🤝 Both stocks are tied at {sca}/100")


# ── Portfolio ─────────────────────────────────────────────────────
elif PAGE == "Portfolio":
    if not st.session_state.premium: premium_gate("Portfolio Tracker")
    section("💼 Portfolio Tracker")
    with st.expander("➕ Add Investment"):
        p1,p2,p3,p4=st.columns(4)
        pt=p1.selectbox("Stock:",list(STOCK_KEYWORDS.keys()),key="pt")
        pq=p2.number_input("Qty:",min_value=1,value=10,key="pq")
        pp=p3.number_input("Buy Price ₹:",min_value=0.01,value=100.0,key="pp")
        pd_v=p4.date_input("Buy Date:",key="pd")
        if st.button("Add",key="padd"): db.add_to_portfolio(pt,pq,pp,pd_v); st.rerun()
    rows_p=db.get_portfolio()
    if not rows_p: st.info("No investments yet. Add your first holding above.")
    else:
        ti=tc=0
        for r in rows_p:
            id_,ticker,qty,buy_price,buy_date,_=r
            cp,_=stock_data.get_latest_price(ticker); inv=round(qty*buy_price,2); ti+=inv
            if cp:
                cv=round(qty*cp,2); pl=round(cv-inv,2); plp=round((pl/inv)*100,2); tc+=cv
                plc="#10b981" if pl>=0 else "#f43f5e"
            else: cv=pl=plp=0; plc="rgba(148,163,184,.4)"
            c1,c2,c3,c4,c5,c6=st.columns([2,1,1,1,2,1])
            c1.markdown(f"**{ticker}**\n\n_{buy_date}_")
            c2.metric("Qty",int(qty)); c3.metric("Buy",f"₹{buy_price:,.0f}"); c4.metric("Now",f"₹{cp:,.0f}" if cp else "N/A")
            c5.markdown(f'<span style="color:{plc};font-size:15px;font-weight:600">₹{pl:,.0f} ({plp:+.1f}%)</span>',unsafe_allow_html=True)
            if c6.button("❌",key=f"dp_{id_}"): db.remove_from_portfolio(id_); st.rerun()
            st.divider()
        tpl=tc-ti; tplp=round((tpl/ti)*100,2) if ti else 0
        s1,s2,s3=st.columns(3)
        s1.metric("Total Invested",f"₹{ti:,.0f}"); s2.metric("Current Value",f"₹{tc:,.0f}"); s3.metric("Total P&L",f"₹{tpl:,.0f}",f"{tplp:+.1f}%")


# ── Watchlist ─────────────────────────────────────────────────────
elif PAGE == "Watchlist":
    section("⭐ Watchlist")
    wl=db.get_watchlist()
    if not wl: st.info("Empty — open any stock in Research → Save to Watchlist.")
    else:
        for ticker,added in wl:
            s=db.get_summary_for_stock(ticker); p,ch=stock_data.get_latest_price(ticker)
            cols=st.columns([2,2,1,2,1])
            cols[0].markdown(f"**{ticker}**\n\n_{added[:10]}_")
            if s:
                score=int(float(s[4])) if s[4] else 50; conc=s[5] or "Neutral"; clr=sc(score)
                cols[1].markdown(f'<span style="background:rgba({"16,185,129" if score>=60 else "244,63,94" if score<=40 else "245,158,11"},.12);color:{clr};padding:3px 11px;border-radius:12px;font-size:12px">{conc}</span>',unsafe_allow_html=True)
                cols[2].markdown(f"**{score}/100**")
            if p:
                ch_c="#10b981" if ch>=0 else "#f43f5e"
                cols[3].markdown(f"₹{p:,.2f} <span style='color:{ch_c};font-size:12px'>{ch:+.2f}%</span>",unsafe_allow_html=True)
            if cols[4].button("❌",key=f"wl_{ticker}"): db.remove_from_watchlist(ticker); st.rerun()
            st.divider()


# ── Price Alerts (standalone) ─────────────────────────────────────
elif PAGE == "Price Alerts":
    section("🔔 Price Alerts")
    with st.expander("➕ Set New Alert"):
        a1,a2,a3=st.columns(3)
        aticker=a1.selectbox("Stock:",list(STOCK_KEYWORDS.keys()),key="atk")
        cp_now,_=stock_data.get_latest_price(aticker)
        atarget=a2.number_input("Target Price ₹:",min_value=0.0,value=float(cp_now or 100),key="atp")
        adir=a3.selectbox("When price:",["Goes ABOVE target","Goes BELOW target"],key="adr")
        if cp_now: st.caption(f"Current: ₹{cp_now:,.2f}")
        if st.button("Set Alert",key="aset"):
            db.add_price_alert(aticker,atarget,"above" if "ABOVE" in adir else "below"); st.success("✅ Alert created!")
    divider()
    all_alerts=db.get_active_alerts()
    if not all_alerts: st.info("No active price alerts. Set one above.")
    else:
        for alert in all_alerts:
            id_,ticker,target,direction,created,_=alert
            cp,_=stock_data.get_latest_price(ticker)
            triggered=(cp and direction=="above" and cp>=target) or (cp and direction=="below" and cp<=target)
            bd="#10b981" if triggered else BC
            status="✅ Triggered" if triggered else "⏳ Watching"
            st.markdown(f"""<div class="g-card" style="border-color:{bd};margin-bottom:8px;padding:13px 16px">
                <div style="display:flex;align-items:center;justify-content:space-between">
                  <div><span style="font-size:14px;font-weight:600;color:{TC}">{ticker}</span>
                  &nbsp;<span style="font-size:12px;color:{"rgba(148,163,184,.5)" if IS_DARK else "rgba(100,116,139,.5)"}">· {direction} ₹{target:,.2f}</span></div>
                  <div style="display:flex;align-items:center;gap:10px">
                    <span style="font-size:12px;color:{"#10b981" if triggered else "rgba(148,163,184,.4)"}">{status}</span>
                    <span style="font-size:11px;color:{"rgba(100,120,150,.4)" if IS_DARK else "rgba(100,116,139,.4)"}">Now: {'₹'+f'{cp:,.2f}' if cp else 'N/A'}</span>
                  </div>
                </div></div>""", unsafe_allow_html=True)
            if triggered: db.mark_triggered(id_)
            if st.button("❌ Delete",key=f"dpa_{id_}"): db.delete_price_alert(id_); st.rerun()


# ── AI Chat ───────────────────────────────────────────────────────
elif PAGE == "AI Chat":
    if not st.session_state.premium: premium_gate("AI Chat")
    section("💬 AI Stock Market Chat")
    tc_=st.selectbox("Focus stock (optional):",["None"]+list(STOCK_KEYWORDS.keys()),key="tc_chat")
    ctx=None
    if tc_!="None":
        s=db.get_summary_for_stock(tc_); p,ch=stock_data.get_latest_price(tc_)
        if s:
            heads=" | ".join(r[0] for r in db.get_news_for_stock(tc_)[:5])
            ctx={"ticker":tc_,"score":s[4] or 50,"conclusion":s[5],"health":stock_data.get_stock_health_score(s[4] or 50,tc_),"price":p,"change":ch,"pos":s[1],"neg":s[2],"headlines":heads}
    for msg in st.session_state.chat_messages:
        with st.chat_message(msg["role"]): st.write(msg["content"])
    if prompt:=st.chat_input("Ask about Indian stocks..."):
        st.session_state.chat_messages.append({"role":"user","content":prompt})
        with st.chat_message("user"): st.write(prompt)
        with st.chat_message("assistant"):
            with st.spinner("Thinking..."): resp=ai_chat.get_ai_response(prompt,api_key,ctx)
            st.write(resp)
        st.session_state.chat_messages.append({"role":"assistant","content":resp})
    if st.button("🗑️ Clear Chat",key="clr_chat"): st.session_state.chat_messages=[]; st.rerun()


# ── Morning Briefing ──────────────────────────────────────────────
elif PAGE == "Morning Briefing":
    if not st.session_state.premium: premium_gate("Morning Briefing")
    section("🌅 Morning Market Briefing")
    wl=[t for t,_ in db.get_watchlist()]; rows=db.get_all_summaries()
    if st.button("🌅 Generate Today's Briefing",use_container_width=True,key="gen_brief"):
        if not api_key: st.warning("Enter API key in Settings.")
        elif not rows: st.warning("No data — Refresh first.")
        else:
            with st.spinner("Generating..."):
                b=ai_chat.generate_morning_briefing(api_key,rows,stock_data.get_market_summary(),wl)
            st.markdown(f"""<div class="g-card" style="line-height:1.9;font-size:14px;color:{"rgba(203,213,225,.8)" if IS_DARK else "rgba(30,41,59,.7)"}">{b.replace(chr(10),'<br>')}</div>""",unsafe_allow_html=True)


# ── AI PDF Report ─────────────────────────────────────────────────
elif PAGE == "AI PDF Report":
    if not st.session_state.premium: premium_gate("AI PDF Report")
    section("📄 AI Stock Analysis Report")
    tp=st.selectbox("Stock:",list(STOCK_KEYWORDS.keys()),key="pdf_tk")
    ia=st.checkbox("Include AI analysis (requires API key)",value=bool(api_key),key="pdf_ai")
    if st.button("📄 Generate PDF",use_container_width=True,key="gen_pdf"):
        s=db.get_summary_for_stock(tp)
        if not s: st.warning("No data. Run Refresh first.")
        else:
            with st.spinner("Generating report..."):
                buf=pdf_report.generate_report(tp,s,db.get_news_for_stock(tp),stock_data.get_financial_ratios(tp),api_key if ia else "")
            if buf:
                st.success("✅ Report ready!")
                st.download_button("⬇️ Download PDF",buf,f"{tp}_StockSense_Report.pdf","application/pdf",use_container_width=True)
            else: st.error("PDF generation failed. Run: pip install reportlab")


# ── Event Impact ──────────────────────────────────────────────────
elif PAGE == "Event Impact":
    section("📅 Major Event Impact on Nifty 50")
    tab_p,tab_c=st.tabs(["📌 Preset Events","📆 Custom Range"])
    with tab_p:
        event=st.selectbox("Event:",list(MARKET_EVENTS.keys()),key="ev_sel"); window=st.slider("Days before/after:",5,30,10,key="ev_win")
        if st.button("Analyze",key="ev_btn"):
            with st.spinner("Fetching..."):
                data,pct,ev_date=stock_data.get_event_impact(MARKET_EVENTS[event],window)
            if data.empty: st.warning("No data.")
            else:
                conc=stock_data.event_conclusion(event,pct)
                e1,e2,e3=st.columns(3)
                e1.metric("Before",f"₹{data['Close'].iloc[0]:,.2f}"); e2.metric("After",f"₹{data['Close'].iloc[-1]:,.2f}"); e3.metric("Change",f"{pct:+.2f}%" if pct else "N/A")
                st.error(f"📉 {conc}") if pct and pct<0 else st.success(f"📈 {conc}")
                ef=go.Figure(go.Scatter(x=data.index,y=data["Close"],mode="lines",line=dict(color="#3b82f6",width=2),fill="tozeroy",fillcolor="rgba(59,130,246,.06)"))
                ef.add_vline(x=ev_date,line_dash="dash",line_color="#f43f5e",annotation_text=f"📍 {event}",annotation_position="top right")
                _pcfg(ef,400); st.plotly_chart(ef,use_container_width=True)
    with tab_c:
        d1,d2=st.columns(2)
        start=d1.date_input("Start",value=pd.to_datetime("2024-01-01"),key="cr_s"); end=d2.date_input("End",value=pd.to_datetime("2024-12-31"),key="cr_e")
        lbl=st.text_input("Label:",placeholder="e.g. Election Year 2024",key="cr_lbl")
        if st.button("Analyze Range",key="cr_btn"):
            if start>=end: st.error("End must be after start.")
            else:
                cdata=stock_data.get_custom_range(start,end)
                if cdata.empty: st.warning("No data.")
                else:
                    b=round(float(cdata["Close"].iloc[0]),2); a=round(float(cdata["Close"].iloc[-1]),2); chg=round(((a-b)/b)*100,2)
                    r1,r2,r3=st.columns(3)
                    r1.metric("Start",f"₹{b:,.2f}"); r2.metric("End",f"₹{a:,.2f}"); r3.metric("Change",f"{chg:+.2f}%")
                    nm=lbl or f"{start} → {end}"; clr="#10b981" if chg>=0 else "#f43f5e"
                    rf=go.Figure(go.Scatter(x=cdata.index,y=cdata["Close"],fill="tozeroy",fillcolor=f"rgba({'16,185,129' if chg>=0 else '244,63,94'},.06)",line=dict(color=clr,width=2),name=nm))
                    _pcfg(rf,400); rf.update_layout(title=nm); st.plotly_chart(rf,use_container_width=True)