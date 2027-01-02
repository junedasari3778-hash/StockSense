"""StockSense — pure Indian stock analysis. Free core, ad-free, no premium
gates, no trading, no buy/sell advice.

Design: minimalist premium. Dark charcoal, off-white text, one mint accent,
thin borders, generous space. Minimal outside, powerful inside.

Run (Windows, one command at a time):
  cd stocksense-rebuild
  python -m pip install -r requirements.txt
  python scripts/seed_demo.py
  python -m streamlit run app.py

Price data: Demo by default. Choose "Delayed (Yahoo Finance)" in the sidebar
(or set STOCKSENSE_PROVIDER=yfinance) for delayed prototype prices; if that
provider fails, StockSense falls back to clearly-labelled demo prices.
News: empty until demo fixtures are loaded or public RSS feeds are refreshed.
"""
import json
import os
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

from stocksense import (analysis, auth, db, features, legal, methodology,
                        news_pipeline, providers)
from stocksense.config import DISCLAIMER, RSS_FEED_SOURCES
from stocksense.nse_universe import (POPULAR_SYMBOLS, default_universe,
                                     match_stocks)
from stocksense.security import escape_html, headline_link
from stocksense.stock_data import (TIMEFRAMES, is_market_open, ist_now,
                                   provider_from_name, selected_provider_name)
from stocksense.ui_format import (data_badge, fmt_inr, fmt_num, fmt_pct,
                                  fmt_score, fundamentals_cards_html,
                                  labelled_rows, pretty_key)

st.set_page_config(page_title="StockSense", page_icon="◐", layout="wide",
                   initial_sidebar_state="expanded")


@st.cache_resource(show_spinner=False)
def _bootstrap(_version=2):  # bump when Universe API changes
    """One-time DB init + universe load per server process (not per rerun),
    so Streamlit Cloud cold start renders Market Home fast."""
    db.init_db()
    features.seed_demo_events_ipos()
    # Day 9: import top-10 collection once (only into an empty table, so
    # a later manual import is never overwritten by this seed).
    top10 = Path("data/fundamentals_top10.csv")
    if top10.exists() and not providers.fundamentals_coverage()["rows"]:
        providers.import_fundamentals_csv(top10)
    return default_universe()


universe = _bootstrap(2)

# ------------------------------------------------------------------ design
# Quiet expensive: one mint accent, hairline borders, generous space.
# Dark is the default premium theme; Light is a first-class equal --
# warm paper white, deep ink, darker mint for readable contrast.
# Every surface reads CSS variables, so no white-on-white or
# black-on-black can sneak in when the theme flips.
THEMES = {
    "Dark": {
        "--bg": "#0B0D10", "--panel": "#101318", "--panel2": "#0E1116",
        "--sidebar": "#0D1014", "--ink": "#F2F4F3", "--muted": "#A7B0B5",
        "--faint": "#7E888E", "--line": "rgba(255,255,255,.08)",
        "--line2": "rgba(255,255,255,.14)", "--mint": "#7FD8BE",
        "--mint-dim": "rgba(127,216,190,.12)", "--red": "#E79A9A",
        "--amber": "#D9B36A", "--blue": "#93B8D8",
        "--hover": "rgba(255,255,255,.04)",
        "--selected": "rgba(255,255,255,.07)",
        "--skel1": "#14181E", "--skel2": "#1E252E",
        "--up-bg": "rgba(127,216,190,.07)",
        "--up-line": "rgba(127,216,190,.22)",
        "--down-bg": "rgba(224,138,138,.06)",
        "--down-line": "rgba(224,138,138,.20)",
        "--shadow": "rgba(0,0,0,.60)", "--scheme": "dark",
    },
    "Light": {
        "--bg": "#F6F7F5", "--panel": "#FFFFFF", "--panel2": "#FFFFFF",
        "--sidebar": "#EDF1EE", "--ink": "#14201B", "--muted": "#43534B",
        "--faint": "#5E6E65", "--line": "rgba(20,32,27,.10)",
        "--line2": "rgba(20,32,27,.20)", "--mint": "#0B6E54",
        "--mint-dim": "rgba(11,110,84,.10)", "--red": "#B4233A",
        "--amber": "#7A5200", "--blue": "#1D5FA8",
        "--hover": "rgba(20,32,27,.05)",
        "--selected": "rgba(11,110,84,.10)",
        "--skel1": "#E3E9E5", "--skel2": "#F2F5F2",
        "--up-bg": "rgba(11,110,84,.07)",
        "--up-line": "rgba(11,110,84,.28)",
        "--down-bg": "rgba(180,35,58,.05)",
        "--down-line": "rgba(180,35,58,.24)",
        "--shadow": "rgba(20,32,27,.18)", "--scheme": "light",
    },
}

# Plotly cannot read CSS variables, so charts get the same palette.
CHART_THEMES = {
    "Dark": {"ink": "#F2F4F3", "muted": "#A7B0B5", "mint": "#7FD8BE",
             "mint_fill": "rgba(127,216,190,.55)",
             "mint_area": "rgba(127,216,190,.08)",
             "mint_vol": "rgba(127,216,190,.68)", "red": "#E79A9A",
             "red_fill": "rgba(231,154,154,.55)",
             "red_vol": "rgba(231,154,154,.62)", "amber": "#D9B36A",
             "blue": "#93B8D8", "grid": "rgba(255,255,255,.05)"},
    "Light": {"ink": "#14201B", "muted": "#43534B", "mint": "#0B6E54",
              "mint_fill": "rgba(11,110,84,.45)",
              "mint_area": "rgba(11,110,84,.08)",
              "mint_vol": "rgba(11,110,84,.62)", "red": "#B4233A",
              "red_fill": "rgba(180,35,58,.42)",
              "red_vol": "rgba(180,35,58,.55)", "amber": "#7A5200",
              "blue": "#1D5FA8", "grid": "rgba(20,32,27,.08)"},
}


def theme_name(value=None):
    """Normalise any stored value to a real theme; Dark is default."""
    return value if value in THEMES else "Dark"


def theme_css(name, template):
    """Inject one theme's variables into the shared CSS template."""
    variables = ";".join(f"{k}:{v}" for k, v in THEMES[theme_name(name)].items())
    return template.replace("__THEME_VARS__", variables)


st.session_state.setdefault("ss_theme", "Dark")
CURRENT_THEME = theme_name(st.session_state.get("ss_theme"))
CHART = CHART_THEMES[CURRENT_THEME]

CSS_TEMPLATE = """
<style>
:root{__THEME_VARS__;color-scheme:var(--scheme)}
html,body,[data-testid="stAppViewContainer"],.stApp{
  background:var(--bg)!important; color:var(--ink);
  font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Inter,Roboto,
    "Helvetica Neue",Arial,sans-serif;
  -webkit-font-smoothing:antialiased;
}
[data-testid="stHeader"]{background:transparent!important;height:0}
[data-testid="stToolbar"],[data-testid="stDecoration"],
#MainMenu,footer,[data-testid="stStatusWidget"]{display:none!important}
.block-container{max-width:1180px;padding:2.6rem 2.2rem 4rem}
h1,h2,h3{color:var(--ink);letter-spacing:-.03em;font-weight:650}
h2{font-size:1.55rem;margin-top:2.4rem}
h3{font-size:1.08rem;letter-spacing:-.01em}
p,li,label,.stCaption,[data-testid="stCaptionContainer"]{color:var(--muted)}
a{color:var(--mint);text-decoration:none}
a:hover{text-decoration:underline}
hr{border-color:var(--line)!important;margin:2rem 0}

/* sidebar: quiet, branded, no radio-button look */
[data-testid="stSidebar"]{background:var(--sidebar)!important;
  border-right:1px solid var(--line);min-width:264px;max-width:264px}
[data-testid="stSidebar"] .block-container{padding:1.6rem 1.15rem 2rem}
[data-testid="stSidebar"] [data-testid="stRadio"] div[role="radiogroup"]{
  gap:2px}
[data-testid="stSidebar"] [data-testid="stRadio"] label{
  display:flex;align-items:center;width:100%;padding:.48rem .7rem;
  border-radius:9px;cursor:pointer;border:1px solid transparent;
  transition:background .15s ease}
[data-testid="stSidebar"] [data-testid="stRadio"] label:hover{
  background:var(--hover)}
[data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked){
  background:var(--selected);border-color:var(--line)}
[data-testid="stSidebar"] [data-testid="stRadio"] label>div:first-child{
  display:none!important}
[data-testid="stSidebar"] [data-testid="stRadio"] label p{
  color:var(--muted);font-size:.93rem;margin:0}
[data-testid="stSidebar"] [data-testid="stRadio"]
  label:has(input:checked) p{color:var(--ink);font-weight:600}
[data-testid="stSidebar"] h2,[data-testid="stSidebar"] h3{
  font-size:.72rem;text-transform:uppercase;letter-spacing:.14em;
  color:var(--faint);font-weight:600;margin:1.5rem 0 .55rem}
[data-testid="stSidebarCollapseButton"]{color:var(--muted)}

/* inputs + buttons */
[data-testid="stTextInput"] input,[data-testid="stNumberInput"] input,
[data-testid="stSelectbox"] div[data-baseweb="select"]>div,
[data-testid="stMultiSelect"] div[data-baseweb="select"]>div,
[data-testid="stTextArea"] textarea{
  background:var(--panel)!important;color:var(--ink)!important;
  border:1px solid var(--line2)!important;border-radius:10px!important}
[data-testid="stTextInput"] input:focus{border-color:var(--mint)!important;
  box-shadow:0 0 0 1px var(--mint-dim)}
.stButton>button,[data-testid="stDownloadButton"]>button{
  background:transparent;color:var(--ink);border:1px solid var(--line2);
  border-radius:999px;padding:.42rem 1.05rem;font-weight:550;
  transition:all .15s ease}
.stButton>button:hover,[data-testid="stDownloadButton"]>button:hover{
  border-color:var(--mint);color:var(--mint);background:var(--mint-dim)}
.stButton>button:focus-visible,
[data-testid="stDownloadButton"]>button:focus-visible{
  outline:2px solid var(--mint);outline-offset:2px}

/* Day 1 extra: quiet button state transitions (Juned-approved).
   Primary Analyse actions are the tap-to-open stock results/chips:
   one subtle mint segment chases the border on hover/focus, with a
   small press dip. Saved/ready states use the same mint in Dark and
   Light via variables -- no showy fills, no fake progress. */
@property --ss-chase-angle{syntax:"<angle>";initial-value:0deg;inherits:false}
[class*="st-key-"][class*="_result_"] button,
[class*="st-key-"][class*="_chip_"] button{
  border:1px solid transparent!important;color:var(--ink)!important;
  background:linear-gradient(var(--panel),var(--panel)) padding-box,
    conic-gradient(from var(--ss-chase-angle),var(--line2) 0 76%,
      var(--mint) 88%,var(--line2) 100%) border-box!important;
  transition:transform .12s ease,box-shadow .18s ease,color .15s ease}
[class*="st-key-"][class*="_result_"] button:hover,
[class*="st-key-"][class*="_result_"] button:focus-visible,
[class*="st-key-"][class*="_chip_"] button:hover,
[class*="st-key-"][class*="_chip_"] button:focus-visible{
  color:var(--mint)!important;box-shadow:0 0 0 1px var(--mint-dim);
  animation:ss-border-chase 1.7s linear infinite}
[class*="st-key-"][class*="_result_"] button:active,
[class*="st-key-"][class*="_chip_"] button:active{
  transform:scale(.985);box-shadow:0 0 0 1px var(--mint-dim)}
@keyframes ss-border-chase{to{--ss-chase-angle:360deg}}
.st-key-ss_save_screen_saved button,
[class*="st-key-ss_watchlist_saved_"] button,
.st-key-ss_pdf_ready button{
  border-color:var(--mint)!important;color:var(--mint)!important;
  background:var(--mint-dim)!important;opacity:1!important;
  animation:ss-success-in .35s ease-out}
@keyframes ss-success-in{from{transform:scale(.99);opacity:.72}
  to{transform:scale(1);opacity:1}}
@media(hover:none){
  [class*="st-key-"][class*="_result_"] button:hover,
  [class*="st-key-"][class*="_chip_"] button:hover{animation:none}}
@media(prefers-reduced-motion:reduce){
  [class*="st-key-"][class*="_result_"] button,
  [class*="st-key-"][class*="_chip_"] button,
  .st-key-ss_save_screen_saved button,
  [class*="st-key-ss_watchlist_saved_"] button,
  .st-key-ss_pdf_ready button{animation:none;transition:none}
  [class*="st-key-"][class*="_result_"] button:active,
  [class*="st-key-"][class*="_chip_"] button:active{transform:none}}
[data-testid="stCheckbox"] label p{color:var(--muted);font-size:.9rem}
[data-testid="stSlider"] [data-baseweb="slider"] div[role="slider"]{
  background:var(--mint)!important;border-color:var(--mint)!important}
[data-testid="stExpander"]{border:1px solid var(--line)!important;
  border-radius:12px;background:var(--panel2)}
[data-testid="stAlert"]{background:var(--panel)!important;
  border:1px solid var(--line2)!important;border-radius:12px;color:var(--ink)}

/* tabs: text only, mint underline */
[data-testid="stTabs"] [data-baseweb="tab-list"]{
  gap:1.15rem;border-bottom:1px solid var(--line);background:transparent;
  flex-wrap:nowrap;overflow-x:auto;overflow-y:hidden;scrollbar-width:none;
  -webkit-overflow-scrolling:touch}
[data-testid="stTabs"] [data-baseweb="tab-list"]::-webkit-scrollbar{display:none}
[data-testid="stTabs"] [data-baseweb="tab"]{
  color:var(--muted);background:transparent;padding:.55rem .05rem;
  font-size:.94rem;flex:0 0 auto;white-space:nowrap}
[data-testid="stTabs"] [aria-selected="true"]{color:var(--ink)!important;
  font-weight:600}
[data-testid="stTabs"] [data-baseweb="tab-highlight"]{
  background:var(--mint)!important;height:2px}
[data-testid="stTabs"] [data-baseweb="tab-border"]{display:none}

/* horizontal radio = quiet pills (timeframes, chart type) */
[data-testid="stMain"] [data-testid="stRadio"] div[role="radiogroup"]{
  gap:4px;flex-wrap:wrap}
[data-testid="stMain"] [data-testid="stRadio"] label{
  padding:.3rem .8rem;border-radius:999px;border:1px solid transparent;
  cursor:pointer}
[data-testid="stMain"] [data-testid="stRadio"] label>div:first-child{
  display:none!important}
[data-testid="stMain"] [data-testid="stRadio"] label p{
  color:var(--muted);font-size:.88rem;margin:0}
[data-testid="stMain"] [data-testid="stRadio"] label:has(input:checked){
  background:var(--selected);border-color:var(--line2)}
[data-testid="stMain"] [data-testid="stRadio"] label:has(input:checked) p{
  color:var(--ink);font-weight:600}

/* metrics + tables */
[data-testid="stMetric"]{background:transparent;border:none;
  border-top:1px solid var(--line);border-radius:0;padding:.85rem 0 .2rem}
[data-testid="stMetricLabel"]{font-size:.7rem;text-transform:uppercase;
  letter-spacing:.13em;color:var(--faint)!important}
[data-testid="stMetricValue"]{font-size:1.55rem;font-weight:650;
  letter-spacing:-.02em;color:var(--ink)}
[data-testid="stMetricDelta"]{font-size:.82rem}
[data-testid="stDataFrame"]{border:1px solid var(--line);border-radius:12px;
  overflow-x:auto}
[data-testid="stDataFrame"] *{font-size:.9rem}
/* Day 3: tables scroll sideways inside their own box on phones --
   right-hand columns are never cut off by the page edge. */
.ss-table-wrap{overflow-x:auto;-webkit-overflow-scrolling:touch;
  border:1px solid var(--line);border-radius:12px;background:var(--panel2);
  margin:.4rem 0 .8rem;max-width:100%}
.ss-table{border-collapse:collapse;min-width:100%;width:max-content}
.ss-table th{background:var(--panel);color:var(--muted);font-size:.72rem;
  text-transform:uppercase;letter-spacing:.1em;text-align:left;
  padding:.65rem .8rem;border-bottom:1px solid var(--line);
  white-space:nowrap}
.ss-table td{color:var(--ink);font-size:.9rem;padding:.6rem .8rem;
  border-bottom:1px solid var(--line);white-space:nowrap;
  font-variant-numeric:tabular-nums}
.ss-table tr:last-child td{border-bottom:none}
.ss-table td.ss-wrap-cell{white-space:normal;min-width:180px;max-width:340px}

/* StockSense components */
.ss-brand{font-size:1.28rem;font-weight:700;letter-spacing:-.03em;
  color:var(--ink)}
.ss-brand span{color:var(--mint)}
.ss-brandsub{color:var(--faint);font-size:.8rem;margin:.15rem 0 1.2rem}
.ss-eyebrow{font-size:.7rem;text-transform:uppercase;letter-spacing:.16em;
  color:var(--faint);font-weight:600}
.ss-hero{font-size:2.7rem;line-height:1.08;letter-spacing:-.035em;
  font-weight:680;color:var(--ink);max-width:720px;margin:.4rem 0 .9rem}
.ss-herosub{color:var(--muted);font-size:1.05rem;line-height:1.55;
  max-width:560px;margin-bottom:1rem}
.ss-page{font-size:2rem;letter-spacing:-.03em;font-weight:680;
  color:var(--ink);margin:.2rem 0 .35rem}
.ss-pagesub{color:var(--muted);max-width:640px;line-height:1.55;
  margin-bottom:1.4rem}
.ss-badge{display:inline-block;padding:.14rem .62rem;border-radius:999px;
  font-size:.74rem;font-weight:600;border:1px solid var(--line2);
  color:var(--muted);vertical-align:middle}
.ss-orange{color:var(--amber);border-color:var(--amber)}
.ss-blue{color:var(--blue);border-color:var(--blue)}
.ss-green{color:var(--mint);border-color:var(--mint)}
.ss-red{color:var(--red);border-color:var(--red)}
.ss-gray{color:var(--muted)}
.ss-card{border:1px solid var(--line);border-radius:14px;
  background:var(--panel2);padding:1.05rem 1.15rem;margin-bottom:.65rem}
.ss-card a{color:var(--ink);font-weight:550}
.ss-card a:hover{color:var(--mint)}
.ss-muted{color:var(--muted);font-size:.87rem}
.ss-faint{color:var(--faint);font-size:.82rem}
.ss-statrow{display:flex;flex-wrap:wrap;gap:0;border-top:1px solid var(--line);
  border-bottom:1px solid var(--line);margin:1.2rem 0}
.ss-stat{flex:1 1 160px;padding:1rem 1.1rem 1rem 0}
.ss-stat+.ss-stat{border-left:1px solid var(--line);padding-left:1.1rem}
.ss-stat .k{font-size:.68rem;text-transform:uppercase;letter-spacing:.14em;
  color:var(--faint);font-weight:600}
.ss-stat .v{font-size:1.5rem;font-weight:660;letter-spacing:-.02em;
  color:var(--ink);margin:.25rem 0 .1rem}
.ss-stat .s{color:var(--muted);font-size:.85rem}
.ss-pos{color:var(--mint)!important}.ss-neg{color:var(--red)!important}
.ss-list{border-top:1px solid var(--line)}
.ss-row{display:flex;justify-content:space-between;align-items:baseline;
  gap:1rem;padding:.72rem 0;border-bottom:1px solid var(--line)}
.ss-row .sym{color:var(--ink);font-weight:600;font-size:.95rem}
.ss-row .co{color:var(--faint);font-size:.83rem}
.ss-row .num{text-align:right;color:var(--ink);font-variant-numeric:tabular-nums}
.ss-row .chg{font-size:.85rem;font-variant-numeric:tabular-nums}
.ss-heat{display:grid;grid-template-columns:repeat(auto-fill,minmax(158px,1fr));
  gap:8px;margin:.6rem 0 .4rem}
.ss-tile{border:1px solid var(--line);border-radius:12px;padding:.85rem .95rem;
  background:var(--panel2)}
.ss-tile .sec{color:var(--ink);font-weight:600;font-size:.92rem;
  white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.ss-tile .avg{font-size:1.25rem;font-weight:660;letter-spacing:-.02em;
  margin:.3rem 0 .15rem;font-variant-numeric:tabular-nums}
.ss-tile .meta{color:var(--faint);font-size:.78rem}
.ss-up{background:var(--up-bg);border-color:var(--up-line)}
.ss-down{background:var(--down-bg);border-color:var(--down-line)}
.ss-flat{background:var(--panel2)}
.ss-empty{border:1px dashed var(--line2);border-radius:14px;
  padding:1.4rem 1.5rem;margin:.8rem 0}
.ss-empty .t{color:var(--ink);font-weight:620;font-size:1rem;margin-bottom:.35rem}
.ss-empty .b{color:var(--muted);line-height:1.55;max-width:560px}
.ss-cols{display:flex;flex-wrap:wrap;gap:2.2rem;border-top:1px solid var(--line);
  padding-top:1.6rem;margin-top:2.6rem}
.ss-col{flex:1 1 220px}
.ss-col .t{color:var(--ink);font-weight:620;margin-bottom:.4rem}
.ss-col .b{color:var(--muted);line-height:1.55;font-size:.93rem}
.ss-footer{border-top:1px solid var(--line);margin-top:3.2rem;
  padding-top:1.1rem;display:flex;justify-content:space-between;flex-wrap:wrap;
  gap:1rem;color:var(--faint);font-size:.82rem}
.ss-price{font-size:2.5rem;font-weight:680;letter-spacing:-.03em;
  color:var(--ink);line-height:1.1}
.ss-stockname{font-size:1.7rem;font-weight:670;letter-spacing:-.025em;
  color:var(--ink);overflow-wrap:anywhere;line-height:1.2}
.ss-stocksym{color:var(--muted);font-size:.95rem;font-weight:600;
  margin-top:.2rem;overflow-wrap:anywhere}
.ss-page,.ss-hero{overflow-wrap:anywhere}
.ss-searchhint{color:var(--faint);font-size:.82rem;margin:.35rem 0 .8rem}
.ss-chiprow{color:var(--faint);font-size:.78rem;text-transform:uppercase;
  letter-spacing:.12em;font-weight:600;margin:.9rem 0 .45rem}
/* Day 10: Fundamentals cards — coverage, promoter, grouped empty fields.
   Theme variables only, so Dark and Light both stay clean on phone. */
.ss-fund-eyebrow{color:var(--mint)}
.ss-fund-big{font-size:2rem;font-weight:680;letter-spacing:-.03em;
  color:var(--ink);line-height:1.15;margin:.35rem 0 .5rem;overflow-wrap:anywhere}
.ss-fund-unit{font-size:1.15rem;font-weight:620}
.ss-fund-pct{font-size:1rem;font-weight:550;color:var(--muted)}
.ss-fund-meta{color:var(--muted);font-size:.9rem;line-height:1.5;
  overflow-wrap:anywhere}
.ss-fund-coverage .ss-fund-meta{border-top:1px solid var(--line);
  padding-top:.7rem;margin-top:.2rem}
.ss-fund-bar{height:10px;border-radius:999px;background:var(--selected);
  overflow:hidden;margin:.2rem 0 .65rem}
.ss-fund-bar i{display:block;height:100%;border-radius:999px;
  background:var(--mint)}
.ss-fund-title{color:var(--ink);font-weight:650;font-size:1.15rem;
  margin-bottom:.3rem}
.ss-fund-chips{display:flex;flex-wrap:wrap;gap:.45rem;margin-top:.8rem}
.ss-fund-chip{border:1px solid var(--line2);border-radius:999px;
  padding:.32rem .75rem;color:var(--muted);font-size:.85rem;
  background:var(--panel);white-space:nowrap}
.ss-fund-demo{color:var(--amber);border-color:var(--amber)}
@media(max-width:760px){.ss-hero{font-size:1.9rem}
  .block-container{padding:1.6rem 1.1rem 3rem}
  .ss-stat+.ss-stat{border-left:none;padding-left:0}}

/* phones: sidebar is the ONLY navigation (Juned preference).
   Keep it, make open/close buttons big and obvious, narrower drawer. */
@media(max-width:860px){
  .block-container{padding:4.4rem 1rem 3rem!important;max-width:100%!important;
    box-sizing:border-box;overflow-x:hidden}
  .ss-stockname{font-size:1.45rem}
  .ss-price{font-size:2.05rem;overflow-wrap:anywhere}
  [data-testid="stSidebar"]{min-width:78vw!important;max-width:320px!important;
    width:78vw!important;box-shadow:0 0 60px var(--shadow)}
  [data-testid="stSidebarCollapsedControl"],
  [data-testid="stExpandSidebarButton"]{
    display:flex!important;visibility:visible!important;opacity:1!important;
    background:var(--panel)!important;border:1px solid var(--mint)!important;
    border-radius:12px!important;width:48px!important;height:48px!important;
    top:.7rem!important;left:.7rem!important;z-index:1000001!important;
    align-items:center;justify-content:center;color:var(--mint)!important}
  [data-testid="stSidebarCollapsedControl"] svg,
  [data-testid="stExpandSidebarButton"] svg,
  [data-testid="stSidebarCollapseButton"] svg{
    color:var(--mint)!important;fill:var(--mint)!important;
    width:26px!important;height:26px!important}
  [data-testid="stSidebarCollapseButton"]{
    background:var(--mint-dim)!important;border:1px solid var(--mint)!important;
    border-radius:10px!important;width:44px!important;height:44px!important;
    color:var(--mint)!important}
  [data-testid="stSidebar"] [data-testid="stRadio"] label{
    padding:.85rem .8rem!important}
}


/* native widgets must follow the theme too: dropdown popovers,
   menus, calendar, uploader, progress, toggles, dataframe shell */
[data-baseweb="popover"],[data-baseweb="menu"],[role="listbox"],
[data-testid="stSelectbox"] [data-baseweb="popover"]{
  background:var(--panel)!important;color:var(--ink)!important;
  border:1px solid var(--line2)!important;border-radius:12px!important;
  box-shadow:0 18px 44px var(--shadow)!important}
[role="option"],[data-baseweb="menu"] li{
  background:transparent!important;color:var(--ink)!important}
[role="option"]:hover,[role="option"][aria-selected="true"],
[data-baseweb="menu"] li:hover{background:var(--selected)!important}
[data-testid="stDateInput"] input,[data-testid="stTimeInput"] input{
  background:var(--panel)!important;color:var(--ink)!important;
  border:1px solid var(--line2)!important;border-radius:10px!important}
[data-testid="stFileUploader"] section{
  background:var(--panel2)!important;border:1px dashed var(--line2)!important;
  border-radius:12px;color:var(--muted)!important}
[data-testid="stProgress"] div[role="progressbar"]{
  background:var(--selected)!important}
[data-testid="stProgress"] div[role="progressbar"]>div{
  background:var(--mint)!important}
[data-testid="stToggle"] label p{color:var(--muted);font-size:.9rem}
[data-testid="stDataFrame"]{background:var(--panel2)}
[data-testid="stTable"]{color:var(--ink)}
[data-testid="stTable"] th{background:var(--panel);color:var(--ink);
  border-color:var(--line)!important}
[data-testid="stTable"] td{background:var(--panel2);color:var(--ink);
  border-color:var(--line)!important}
input::placeholder,textarea::placeholder{color:var(--faint)!important;opacity:1}
::selection{background:var(--mint-dim);color:var(--ink)}
/* theme switch: two quiet pills in the sidebar, not nav rows */
.st-key-ss_theme div[role="radiogroup"]{display:flex;gap:4px}
.st-key-ss_theme label{width:auto!important;flex:1;justify-content:center;
  border:1px solid var(--line2)!important;border-radius:999px!important;
  padding:.38rem .6rem!important;background:var(--panel)}
.st-key-ss_theme label:has(input:checked){
  background:var(--mint-dim)!important;border-color:var(--mint)!important}
.st-key-ss_theme label p{font-size:.86rem!important;color:var(--muted)!important}
.st-key-ss_theme label:has(input:checked) p{color:var(--ink)!important}
.st-key-ss_theme [data-testid="stWidgetLabel"],
.st-key-ss_theme [data-testid="stTooltipIcon"]{display:none!important}
.st-key-ss_theme{margin-top:-.4rem}
[data-testid="stSidebar"] [data-testid="stWidgetLabel"] p{
  color:var(--muted)!important;font-size:.72rem;text-transform:uppercase;
  letter-spacing:.14em;font-weight:600}

/* Day 4 homepage (approved prototype v2): 90-9-1 colour, mint ~1%
   (logo's tallest bar, search focus, sample label, chart end dot),
   one primary button, grouped sidebar, Theme at the bottom. */
.ss-logo{display:flex;align-items:center;gap:.55rem}
.ss-logo-bars{display:inline-flex;align-items:flex-end;gap:3px;height:22px}
.ss-logo-bars i{display:block;width:5px;border-radius:3px;
  background:var(--faint)}
.ss-logo-bars i:nth-child(1){height:9px;opacity:.55}
.ss-logo-bars i:nth-child(2){height:15px;opacity:.8}
.ss-logo-bars i:nth-child(3){height:22px;background:var(--mint)}
.ss-trust{display:flex;flex-wrap:wrap;gap:.35rem 1rem;border:1px solid var(--line);
  border-radius:12px;background:var(--panel2);padding:.65rem 1rem;
  color:var(--muted);font-size:.88rem;margin:.2rem 0 1.1rem;max-width:760px}
.ss-trust b{color:var(--ink);font-weight:600}
.ss-home-cards{display:grid;grid-template-columns:repeat(3,1fr);gap:.8rem;
  margin:1.2rem 0 .4rem}
.ss-home-card{border:1px solid var(--line);border-radius:16px;
  background:var(--panel2);padding:1.05rem 1.15rem}
.ss-home-card .k{font-size:.68rem;text-transform:uppercase;
  letter-spacing:.14em;color:var(--faint);font-weight:600}
.ss-home-card .v{font-size:1.65rem;font-weight:670;letter-spacing:-.025em;
  color:var(--ink);margin:.3rem 0 .15rem}
.ss-home-card .s{color:var(--muted);font-size:.86rem}
@media(max-width:760px){.ss-home-cards{grid-template-columns:1fr}
  .ss-hero{font-size:1.95rem}}
/* one big Enter search on Market Home: 56px, icon space, Enter hint */
.st-key-home_search_query{position:relative;max-width:760px}
.st-key-home_search_query input{height:56px!important;border-radius:16px!important;
  padding-left:2.9rem!important;padding-right:5.2rem!important;
  font-size:1rem!important}
.st-key-home_search_query::before{content:"\\2315";position:absolute;
  left:1.05rem;top:50%;transform:translateY(-54%);color:var(--faint);
  font-size:1.35rem;z-index:2;pointer-events:none}
.st-key-home_search_query::after{content:"Enter \\21B5";position:absolute;
  right:1.05rem;top:50%;transform:translateY(-50%);color:var(--faint);
  font-size:.82rem;z-index:2;pointer-events:none}
.st-key-home_search_query input:focus{border-color:var(--mint)!important;
  box-shadow:0 0 0 1px var(--mint-dim)}
/* popular chips: small 32px pills, tap opens the stock */
[class*="st-key-home_search_chip_"] button{
  min-height:32px!important;height:32px;padding:.15rem .8rem!important;
  font-size:.84rem;font-weight:600;white-space:nowrap}
/* sample card + its one primary button (normal size on phone) */
.st-key-ss_sample_card{border:1px solid var(--line);border-radius:16px;
  background:var(--panel2);padding:1.25rem 1.3rem .6rem;margin:.9rem 0 1.6rem}
.ss-sample-label{font-size:.68rem;text-transform:uppercase;
  letter-spacing:.14em;color:var(--mint);font-weight:700}
.ss-sample-title{font-size:1.45rem;font-weight:680;letter-spacing:-.025em;
  color:var(--ink);margin:.35rem 0 .25rem;overflow-wrap:anywhere}
.ss-sample-scores{color:var(--ink);font-weight:620;font-size:1rem}
.ss-sample-scores .sep{color:var(--faint);font-weight:400}
.ss-sample-news{color:var(--muted);line-height:1.55;margin:.45rem 0}
.ss-sample-source{color:var(--faint);font-size:.82rem;line-height:1.55;
  margin:.5rem 0 .9rem}
.ss-spark{border:1px solid var(--line);border-radius:14px;
  background:var(--panel);padding:.8rem .9rem .4rem}
.ss-spark .k{font-size:.66rem;text-transform:uppercase;letter-spacing:.13em;
  color:var(--faint);font-weight:600}
.st-key-ss_home_open_sample button{background:var(--ink)!important;
  color:var(--bg)!important;border-color:var(--ink)!important;
  font-weight:650;min-height:42px;padding:.5rem 1.25rem!important;
  white-space:nowrap}
.st-key-ss_home_open_sample button:hover{opacity:.88;color:var(--bg)!important}
.st-key-ss_home_how_scoring button{min-height:42px;white-space:nowrap}
/* grouped sidebar nav: ANALYSE / MY STUFF / LEARN headings above the
   one radio (order in PAGES), so auto-close + selection stay native */
.st-key-ss_page div[role="radiogroup"]>label{position:relative}
.st-key-ss_page div[role="radiogroup"]>label:nth-child(1),
.st-key-ss_page div[role="radiogroup"]>label:nth-child(5),
.st-key-ss_page div[role="radiogroup"]>label:nth-child(8){
  margin-top:1.65rem}
.st-key-ss_page div[role="radiogroup"]>label:nth-child(1)::before,
.st-key-ss_page div[role="radiogroup"]>label:nth-child(5)::before,
.st-key-ss_page div[role="radiogroup"]>label:nth-child(8)::before{
  position:absolute;top:-1.3rem;left:.7rem;font-size:.68rem;
  text-transform:uppercase;letter-spacing:.14em;color:var(--faint);
  font-weight:600}
.st-key-ss_page div[role="radiogroup"]>label:nth-child(1)::before{
  content:"Analyse"}
.st-key-ss_page div[role="radiogroup"]>label:nth-child(5)::before{
  content:"My stuff"}
.st-key-ss_page div[role="radiogroup"]>label:nth-child(8)::before{
  content:"Learn"}

/* Day 4 phone polish (Juned screenshots 27 Dec): Streamlit stacks
   columns full-width on phones, which made the small popular chips
   huge and the three proof cards tall/empty. Keep chips as a
   wrapping row of 32px pills and the cards compact side by side;
   centre the search text in its 56px box; give the fixed sidebar
   toggle a solid halo so scrolled text never shows through it. */
.st-key-home_search_query [data-baseweb="input"]{
  height:56px!important;display:flex!important;align-items:center!important}
.st-key-home_search_query input{line-height:1.2!important;
  padding-top:0!important;padding-bottom:0!important;
  box-sizing:border-box!important}
.st-key-home_search_query input::placeholder{line-height:1.2!important}
.st-key-home_search_query::before{transform:translateY(-50%)}
@media(max-width:860px){
  [data-testid="stSidebarCollapsedControl"],
  [data-testid="stExpandSidebarButton"]{
    width:44px!important;height:44px!important;
    box-shadow:0 0 0 6px var(--bg),0 8px 24px var(--shadow)!important}}
@media(max-width:760px){
  [data-testid="stHorizontalBlock"]:has(
      [class*="st-key-"][class*="_chip_"]){
    flex-direction:row!important;flex-wrap:wrap!important;
    gap:.45rem!important}
  [data-testid="stHorizontalBlock"]:has(
      [class*="st-key-"][class*="_chip_"])
      >[data-testid="stColumn"]{
    flex:0 0 auto!important;width:auto!important;min-width:0!important}
  [class*="st-key-"][class*="_chip_"] button{
    width:auto!important;min-height:32px!important;height:32px!important;
    padding:.15rem .8rem!important}
  .ss-home-cards{grid-template-columns:repeat(3,1fr);gap:.5rem;
    margin:.9rem 0 .2rem}
  .ss-home-card{border-radius:14px;padding:.65rem .6rem}
  .ss-home-card .k{font-size:.56rem;letter-spacing:.1em}
  .ss-home-card .v{font-size:1.02rem;margin:.18rem 0 .08rem;
    overflow-wrap:anywhere}
  .ss-home-card .s{font-size:.68rem;line-height:1.3}}

/* skeleton loading: quiet charcoal shimmer, one mint top bar.
   Only for large content areas (stock header/chart/cards, search
   results, market index cards) -- never buttons/tabs/sidebar.
   No fake delay: placeholders clear as soon as real data is ready,
   so fast loads may not paint the skeleton at all (anti-flash). */
.ss-topbar{position:fixed;top:0;left:0;right:0;height:2px;z-index:1000002;
  overflow:hidden;background:transparent;pointer-events:none}
.ss-topbar i{display:block;height:100%;width:38%;border-radius:2px;
  background:linear-gradient(90deg,transparent,var(--mint),transparent);
  animation:ss-topbar 1.15s ease-in-out infinite}
@keyframes ss-topbar{0%{transform:translateX(-110%)}
  100%{transform:translateX(285%)}}
.ss-skel{margin:.4rem 0 1rem}
.ss-skel .b{border-radius:10px;background:linear-gradient(100deg,
  var(--skel1) 40%,var(--skel2) 50%,var(--skel1) 60%);
  background-size:220% 100%;
  animation:ss-shimmer 1.35s ease-in-out infinite}
@keyframes ss-shimmer{0%{background-position:110% 0}
  100%{background-position:-110% 0}}
.ss-skel .eyebrow{width:150px;height:11px;margin-bottom:.7rem}
.ss-skel .name{width:min(430px,78%);height:30px;margin-bottom:.8rem}
.ss-skel .price{width:210px;height:42px;margin-bottom:.6rem}
.ss-skel .meta{width:min(320px,64%);height:12px;margin-bottom:1.2rem}
.ss-skel .chart{height:330px;border-radius:14px;border:1px solid var(--line);
  margin-bottom:1rem}
.ss-skel .cards{display:flex;gap:.65rem;flex-wrap:wrap}
.ss-skel .card{flex:1 1 200px;height:104px;border-radius:14px;
  border:1px solid var(--line)}
.ss-skel .row{height:52px;border-radius:12px;margin-bottom:.55rem}
.ss-skel .indices{display:flex;gap:0;border-top:1px solid var(--line);
  border-bottom:1px solid var(--line);padding:1rem 0;flex-wrap:wrap}
.ss-skel .idx{flex:1 1 160px;padding-right:1.1rem}
.ss-skel .idx .k{width:86px;height:10px;margin-bottom:.65rem}
.ss-skel .idx .v{width:118px;height:26px;margin-bottom:.5rem}
.ss-skel .idx .s{width:70px;height:11px}
@media(max-width:760px){.ss-skel .chart{height:240px}
  .ss-skel .card{flex-basis:100%}}
@media(prefers-reduced-motion:reduce){
  .ss-skel .b,.ss-topbar i{animation:none}}
</style>
"""
CSS = theme_css(CURRENT_THEME, CSS_TEMPLATE)
st.markdown(CSS, unsafe_allow_html=True)


# ------------------------------------------------------------------ helpers

# -------------------------------------------------- button state helpers
# Day 1 extra: success/ready labels are earned, never assumed. A Saved
# state is set only after the database call returns the saved row (or
# the stock is read back in the watchlist); a PDF is "ready" only
# after real bytes with a PDF header exist for this exact symbol and
# provider. Changing the inputs changes the signature, so the button
# honestly returns to its action label.
def _action_signature(*parts):
    """Stable signature for one exact action + its inputs."""
    return json.dumps(parts, sort_keys=True, default=str)


def _pdf_ready_for(state, symbol, provider_name):
    """True only for prepared PDF bytes matching symbol + provider."""
    if not isinstance(state, dict):
        return False
    data = state.get("data")
    return (state.get("symbol") == symbol
            and state.get("provider") == provider_name
            and isinstance(data, (bytes, bytearray))
            and bytes(data).startswith(b"%PDF"))


def stock_count_label(count):
    """'1 stock' / '2 stocks' -- never '1 stocks'."""
    n = int(count or 0)
    return f"{n:,} stock" if n == 1 else f"{n:,} stocks"


def pretty_date(value):
    """ISO timestamp -> '25 Dec 2026, 9:30 pm'; date -> '25 Dec 2026'."""
    if value in (None, ""):
        return "—"
    text = str(value).strip()
    from datetime import datetime
    for fmt in ("%Y-%m-%dT%H:%M:%S.%f%z", "%Y-%m-%dT%H:%M:%S%z",
                "%Y-%m-%dT%H:%M:%S.%f", "%Y-%m-%dT%H:%M:%S",
                "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            dt = datetime.strptime(text.replace("Z", "+0000"), fmt)
        except ValueError:
            continue
        if fmt == "%Y-%m-%d":
            return dt.strftime("%d %b %Y")
        hour = dt.strftime("%I").lstrip("0") or "12"
        return (dt.strftime("%d %b %Y, ") + hour
                + dt.strftime(":%M %p").lower())
    return text


def _cell_text(value):
    """Readable table cell: pretty dates, no raw dicts/ISO strings."""
    if value in (None, ""):
        return "—"
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if isinstance(value, dict):
        return ", ".join(f"{pretty_key(k)}: {_cell_text(v)}"
                         for k, v in value.items()) or "—"
    if isinstance(value, (list, tuple)):
        return ", ".join(_cell_text(v) for v in value) or "—"
    if isinstance(value, float):
        return f"{value:,.2f}".rstrip("0").rstrip(".")
    text = str(value)
    if len(text) >= 10 and text[4:5] == "-" and text[7:8] == "-":
        return pretty_date(text)
    return text


def market_status_label(now, market_open):
    """Live IST market state for the homepage eyebrow -- never a fixed
    prototype date. e.g. 'Market closed · Sunday 27 Dec 2026 · 4:51 pm IST'."""
    hour = now.strftime("%I").lstrip("0") or "12"
    return (f"Market {'open' if market_open else 'closed'} · "
            f"{now:%A %d %b %Y} · {hour}:{now:%M} "
            f"{now.strftime('%p').lower()} IST")


def sparkline_svg(closes, width=320, height=110):
    """Tiny honest sparkline from the sample's real loaded closes.
    White/ink line, one mint end dot -- no axes, no invented points."""
    pts = [float(c) for c in (closes or []) if c is not None]
    if len(pts) < 2:
        return ""
    lo, hi = min(pts), max(pts)
    span = (hi - lo) or 1.0
    pad = 8
    coords = []
    for i, v in enumerate(pts):
        x = pad + (width - 2 * pad) * i / (len(pts) - 1)
        y = height - pad - (height - 2 * pad) * (v - lo) / span
        coords.append(f"{x:.1f},{y:.1f}")
    ex, ey = coords[-1].split(",")
    return (f'<svg viewBox="0 0 {width} {height}" width="100%" '
            f'height="{height}" role="img" '
            f'aria-label="Sample price sparkline, {len(pts)} loaded bars">'
            f'<polyline points="{" ".join(coords)}" fill="none" '
            f'stroke="var(--ink)" stroke-width="2" '
            f'stroke-linejoin="round" stroke-linecap="round"/>'
            f'<circle cx="{ex}" cy="{ey}" r="4.5" fill="var(--mint)"/>'
            f'</svg>')


def badge_html(chart):
    label, colour = data_badge(chart)
    return f'<span class="ss-badge ss-{colour}">{escape_html(label)}</span>'


def badge(chart):
    st.markdown(badge_html(chart), unsafe_allow_html=True)


def eyebrow(text):
    st.markdown(f'<div class="ss-eyebrow">{escape_html(text)}</div>',
                unsafe_allow_html=True)


def page_head(title, sub=""):
    st.markdown(f'<div class="ss-page">{escape_html(title)}</div>'
                + (f'<div class="ss-pagesub">{escape_html(sub)}</div>' if sub else ""),
                unsafe_allow_html=True)


def stat_row(items):
    """items: (label, value, sub, value_class) — quiet divided stats."""
    cells = "".join(
        f'<div class="ss-stat"><div class="k">{escape_html(k)}</div>'
        f'<div class="v {cls}">{escape_html(str(v))}</div>'
        f'<div class="s">{escape_html(str(s))}</div></div>'
        for k, v, s, cls in items)
    st.markdown(f'<div class="ss-statrow">{cells}</div>', unsafe_allow_html=True)


def metric_row(items):
    cols = st.columns(len(items))
    for col, (label, value, delta) in zip(cols, items):
        col.metric(label, value, delta=delta)


def empty_state(title, body):
    st.markdown(f'<div class="ss-empty"><div class="t">{escape_html(title)}</div>'
                f'<div class="b">{escape_html(body)}</div></div>',
                unsafe_allow_html=True)



# ------------------------------------------------------- skeleton loading
# Approved early swap (Instagram idea): this is the 42-day plan Day 4
# "loading states" work, pulled forward with Juned's approval.
# Placeholders render before the real compute and clear immediately
# after it -- no artificial delay, so instant loads do not flash.
def skeleton_html(kind):
    """Pure HTML for a loading placeholder (testable, no Streamlit)."""
    bar = '<div class="ss-topbar" aria-hidden="true"><i></i></div>'
    if kind == "stock":
        body = ('<div class="b eyebrow"></div><div class="b name"></div>'
                '<div class="b price"></div><div class="b meta"></div>'
                '<div class="b chart"></div><div class="cards">'
                '<div class="b card"></div><div class="b card"></div>'
                '<div class="b card"></div></div>')
    elif kind == "search":
        body = "".join('<div class="b row"></div>' for _ in range(4))
    elif kind == "indices":
        cell = ('<div class="idx"><div class="b k"></div>'
                '<div class="b v"></div><div class="b s"></div></div>')
        body = f'<div class="indices">{cell * 4}</div>'
    else:
        raise ValueError(f"unknown skeleton kind: {kind}")
    return (f'{bar}<div class="ss-skel" role="status" '
            f'aria-label="Loading">{body}</div>')


def show_skeleton(kind):
    """Render top bar + skeleton in a placeholder; caller must clear
    it with placeholder.empty() once real content is ready."""
    placeholder = st.empty()
    placeholder.markdown(skeleton_html(kind), unsafe_allow_html=True)
    return placeholder


def clean_table(rows, columns=None):
    """Scrollable table: on phones it swipes sideways inside its box
    instead of cutting off right-hand columns (Day 3 mobile QA)."""
    if not rows:
        st.caption("Nothing to show yet.")
        return
    keys = list(columns) if columns else list(rows[0].keys())
    head = "".join(f"<th>{escape_html(pretty_key(k))}</th>" for k in keys)
    body = []
    for r in rows:
        cells = []
        for k in keys:
            text = _cell_text(r.get(k))
            cls = ' class="ss-wrap-cell"' if len(text) > 42 else ""
            cells.append(f"<td{cls}>{escape_html(text)}</td>")
        body.append("<tr>" + "".join(cells) + "</tr>")
    st.markdown(
        f'<div class="ss-table-wrap"><table class="ss-table">'
        f"<thead><tr>{head}</tr></thead>"
        f"<tbody>{''.join(body)}</tbody></table></div>",
        unsafe_allow_html=True)
    if len(keys) > 4:
        st.caption("Swipe the table sideways to see all columns.")


def mover_list(rows, empty_title, empty_body):
    if not rows:
        empty_state(empty_title, empty_body)
        return
    html = ['<div class="ss-list">']
    for r in rows:
        chg = r.get("change_pct")
        cls = "ss-pos" if (chg or 0) >= 0 else "ss-neg"
        html.append(
            f'<div class="ss-row"><div><span class="sym">{escape_html(r["symbol"])}</span> '
            f'<span class="co">{escape_html(r.get("company") or "")}</span></div>'
            f'<div class="num">{escape_html(fmt_num(r.get("last_close")))}'
            f'<div class="chg {cls}">{escape_html(fmt_pct(chg))}</div></div></div>')
    html.append("</div>")
    st.markdown("".join(html), unsafe_allow_html=True)


def sentiment_list(rows, empty_title, empty_body):
    if not rows:
        empty_state(empty_title, empty_body)
        return
    html = ['<div class="ss-list">']
    for r in rows:
        score = r.get("sentiment_score")
        tone = r.get("conclusion") or (
            "Positive" if (score or 50) >= 58 else
            "Negative" if (score or 50) <= 42 else "Neutral")
        colour = {"Positive": "green", "Negative": "red"}.get(tone, "gray")
        articles = (r.get("positive_count", 0) + r.get("negative_count", 0)
                    + r.get("neutral_count", 0)) or r.get("article_count", 0)
        html.append(
            f'<div class="ss-row"><div><span class="sym">'
            f'{escape_html(r["stock_ticker"])}</span> '
            f'<span class="co">{articles} headline(s)</span></div>'
            f'<div><span class="ss-badge ss-{colour}">{escape_html(tone)} · '
            f'{escape_html(fmt_num(score, 0))}/100</span></div></div>')
    html.append("</div>")
    st.markdown("".join(html), unsafe_allow_html=True)


def heatmap_tiles(rows):
    if not rows:
        empty_state("No sector data yet",
                    "Sector tiles appear once movers are computed from the "
                    "loaded universe.")
        return
    tiles = []
    for r in rows:
        avg = r.get("avg_change_pct") or 0
        cls = "ss-up" if avg > 0.05 else "ss-down" if avg < -0.05 else "ss-flat"
        vcls = "ss-pos" if avg > 0.05 else "ss-neg" if avg < -0.05 else ""
        tiles.append(
            f'<div class="ss-tile {cls}"><div class="sec">'
            f'{escape_html(r["sector"])}</div>'
            f'<div class="avg {vcls}">{escape_html(fmt_pct(avg))}</div>'
            f'<div class="meta">{r["advancers"]} advancing · '
            f'{r["decliners"]} declining · {r["stocks"]} sampled</div></div>')
    st.markdown(f'<div class="ss-heat">{"".join(tiles)}</div>',
                unsafe_allow_html=True)



def _axis(title=None, **extra):
    """Plotly axis with explicit theme colours on every text element.

    Streamlit's default Plotly theme can repaint axis text for its own
    (dark) config, which made ticks/titles white-on-white in Light.
    Charts therefore pass theme=None and set tickfont/titlefont/line
    colours explicitly from the active StockSense theme.
    """
    axis = dict(automargin=True, gridcolor=CHART["grid"], zeroline=False,
                linecolor=CHART["grid"], tickfont=dict(color=CHART["muted"], size=11),
                titlefont=dict(color=CHART["muted"], size=11))
    if title:
        axis["title"] = dict(text=title,
                             font=dict(color=CHART["muted"], size=11))
    axis.update(extra)
    return axis


def sentiment_history_points(history):
    """Sanitise sentiment history for charting.

    The old code passed {day: score} to st.line_chart, which treats dict
    keys as columns and scalar values as column data -> TypeError.
    Return sorted (day:str, score:float) pairs, skipping bad rows.
    """
    points = []
    for row in history or []:
        try:
            day = str(row.get("day") or "").strip()
            score = float(row.get("sentiment_score"))
        except (AttributeError, TypeError, ValueError):
            continue
        if day:
            points.append((day, score))
    return sorted(points)


def sentiment_history_chart(history):
    points = sentiment_history_points(history)
    if not points:
        st.caption("No sentiment history points yet.")
        return
    if len(points) == 1:
        st.caption(f"Sentiment on {points[0][0]}: {points[0][1]:.0f}/100 "
                   "(one day so far — chart appears after more days).")
        return
    try:
        import plotly.graph_objects as go
    except Exception:
        st.line_chart({"Sentiment score": [v for _, v in points]})
        st.caption("Sentiment score by day: " +
                   ", ".join(d for d, _ in points))
        return
    fig = go.Figure(go.Scatter(
        x=[d for d, _ in points], y=[v for _, v in points],
        name="Sentiment score", mode="lines+markers",
        line=dict(color=CHART["mint"], width=2),
        marker=dict(color=CHART["mint"], size=5)))
    fig.update_layout(
        height=260, margin=dict(l=12, r=56, t=36, b=48),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color=CHART["muted"], size=11),
        legend=dict(orientation="h", y=1.14, x=1, xanchor="right",
                    font=dict(color=CHART["muted"], size=11)),
        hoverlabel=dict(bgcolor=THEMES[CURRENT_THEME]["--panel"],
                        font=dict(color=CHART["ink"])),
        xaxis=_axis("Date", nticks=6, tickangle=-30, tickformat="%d %b"),
        yaxis=_axis("Sentiment score", side="right",
                                         range=[0, 100]))
    st.plotly_chart(fig, use_container_width=True, theme=None,
                    config={"displayModeBar": False})


def price_axis_range(candles, extra_series=()):
    """Padded price range around real data (never forced to zero)."""
    vals=[]
    for c in candles or []:
        for k in ("low","high","close"):
            try: vals.append(float(c[k]))
            except (KeyError,TypeError,ValueError): pass
    for series in extra_series or ():
        for v in series or []:
            try:
                if v is not None: vals.append(float(v))
            except (TypeError,ValueError): pass
    vals=[v for v in vals if v==v and abs(v)!=float("inf")]
    if not vals: return None
    lo,hi=min(vals),max(vals); span=hi-lo
    pad=span*0.06 if span else max(abs(hi)*0.02,1)
    return [lo-pad,hi+pad]


def price_tickformat(candles):
    vals=[]
    for c in candles or []:
        try: vals.append(abs(float(c["close"])))
        except (KeyError,TypeError,ValueError): pass
    top=max(vals) if vals else 0
    return ",.0f" if top>=100 else ",.2f"


def price_chart(chart, tech, key, show_overlays=True, title="Price chart"):
    """One beautiful chart. Plotly if available, line_chart fallback."""
    candles = chart["candles"]
    if not candles:
        empty_state("No chart data", "The provider returned no candles.")
        return
    c1, c2, c3, c4 = st.columns([2, 1, 1, 1])
    kind = c1.radio("Chart type", ["Line", "Candles"], horizontal=True,
                    key=key + "_kind", label_visibility="collapsed")
    show_sma = show_overlays and c2.checkbox("SMA 20", value=True, key=key + "_sma")
    show_ema = show_overlays and c3.checkbox("EMA 20", value=False, key=key + "_ema")
    show_vol = c4.checkbox("Volume", value=True, key=key + "_vol")
    try:
        import plotly.graph_objects as go
        from plotly.subplots import make_subplots
    except Exception:
        def _nums(values):
            out = []
            for v in values or []:
                try:
                    out.append(float(v))
                except (TypeError, ValueError):
                    out.append(None)
            return out
        series = {"Close": _nums([c["close"] for c in candles])}
        if show_sma:
            series["SMA 20"] = _nums(tech["series"]["sma_20"])
        if show_ema:
            series["EMA 20"] = _nums(tech["series"]["ema_20"])
        st.line_chart(series)
        st.caption(f"{title} · Price (₹) by date · as of "
                   f"{pretty_date(chart.get('as_of'))}")
        return
    times = [c["time"] for c in candles]
    closes = [c["close"] for c in candles]
    fig = make_subplots(rows=2 if show_vol else 1, cols=1, shared_xaxes=True,
                        row_heights=[0.78, 0.22] if show_vol else [1],
                        vertical_spacing=0.09)
    if kind == "Candles":
        fig.add_trace(go.Candlestick(
            x=times, open=[c["open"] for c in candles],
            high=[c["high"] for c in candles], low=[c["low"] for c in candles],
            close=closes, name="Price",
            increasing=dict(line=dict(color=CHART["mint"], width=1),
                            fillcolor=CHART["mint_fill"]),
            decreasing=dict(line=dict(color=CHART["red"], width=1),
                            fillcolor=CHART["red_fill"])), row=1, col=1)
    else:
        fig.add_trace(go.Scatter(
            x=times, y=closes, name="Close", mode="lines",
            line=dict(color=CHART["mint"], width=2.4)), row=1, col=1)
    if show_sma:
        fig.add_trace(go.Scatter(x=times, y=tech["series"]["sma_20"],
                                 name="SMA 20", mode="lines",
                                 line=dict(color=CHART["muted"], width=1.2)),
                      row=1, col=1)
    if show_ema:
        fig.add_trace(go.Scatter(x=times, y=tech["series"]["ema_20"],
                                 name="EMA 20", mode="lines",
                                 line=dict(color=CHART["amber"], width=1.2,
                                           dash="dot")), row=1, col=1)
    if show_vol:
        colours = [CHART["mint_vol"] if c["close"] >= c["open"]
                   else CHART["red_vol"] for c in candles]
        fig.add_trace(go.Bar(x=times, y=[c.get("volume") or 0 for c in candles],
                             name="Volume", marker_color=colours,
                             marker_line_width=0), row=2, col=1)
    fig.update_layout(
        title=dict(text=title, x=0, xanchor="left", y=0.98, yanchor="top",
                   font=dict(color=CHART["ink"], size=14)),
        height=480, margin=dict(l=12, r=84, t=96, b=72), bargap=0.25,
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color=CHART["muted"], size=11,
                  family="-apple-system,Segoe UI,Inter,Roboto,sans-serif"),
        showlegend=True, hovermode="x unified",
        hoverlabel=dict(bgcolor=THEMES[CURRENT_THEME]["--panel"],
                        font=dict(color=CHART["ink"])),
        legend=dict(orientation="h", y=1.07, x=0, xanchor="left",
                    yanchor="bottom",
                    font=dict(color=CHART["muted"], size=11)),
        xaxis=_axis("Date" if not show_vol else None, nticks=6,
                    tickangle=-30, tickformat="%d %b",
                    showticklabels=not show_vol,
                    rangeslider=dict(visible=False)),
        yaxis=_axis("Price (₹)", side="right", tickprefix="₹",
                    tickformat=price_tickformat(candles), nticks=6,
                    range=price_axis_range(candles, [
                        tech["series"].get("sma_20") if show_sma else [],
                        tech["series"].get("ema_20") if show_ema else []])))
    if show_vol:
        fig.update_xaxes(**_axis("Date", nticks=6, tickangle=-30,
                                 tickformat="%d %b"),
                         row=2, col=1)
        vmax=max([float(c.get("volume") or 0) for c in candles] or [0])
        fig.update_yaxes(**_axis("Volume", side="right",
                                 tickformat=".2s", nticks=3,
                                 range=[0, vmax*1.15] if vmax else None),
                         row=2, col=1)
        # Date ticks belong only under the volume row; painting them
        # on the price row overlapped the volume bars.
        fig.update_xaxes(showticklabels=False, ticks="",
                         tickfont=dict(color=CHART["muted"], size=11),
                         linecolor=CHART["grid"], row=1, col=1)
        fig.update_yaxes(tickfont=dict(color=CHART["muted"], size=11),
                         linecolor=CHART["grid"], row=1, col=1)
    st.plotly_chart(fig, use_container_width=True, theme=None,
                    config={"displayModeBar": False})
    st.caption(f"As of {pretty_date(chart.get('as_of'))} · "
               "Indicators describe the chart; they are not signals.")


def footer():
    st.markdown(
        '<div class="ss-footer"><div>Analysis only. Not investment advice.</div>'
        '<div>Free forever. No paywall.</div>'
        f'<div>{escape_html(DISCLAIMER)}</div></div>',
        unsafe_allow_html=True)


# ------------------------------------------------------------------ sidebar
def _admin_enabled():
    """Admin tools are private: only with STOCKSENSE_ADMIN=1 locally or
    admin=true in Streamlit secrets. Never shown to public visitors."""
    if os.environ.get("STOCKSENSE_ADMIN") == "1":
        return True
    try:
        return bool(st.secrets.get("admin", False))
    except Exception:
        return False


ADMIN_ENABLED = _admin_enabled()
PAGES = ["Market Home", "Stock Analysis", "Compare", "Screener",
         "Watchlists", "Alerts", "Portfolio", "Events & IPO", "Methodology",
         "Legal"]
# Day 5: public site is no-sign-up, so Log in / Register stay hidden
# from visitors (homepage "No sign-up" must be true). Local accounts
# remain available only where admin tools are enabled.
ACCOUNTS_ENABLED = ADMIN_ENABLED
PROVIDER_CHOICES = ["Demo prices", "Delayed (Yahoo Finance)"]
st.session_state.setdefault("ss_page", "Market Home")
# Live-search tap on Market Home asks to open Stock Analysis; the page
# switch must happen here, before the sidebar radio widget exists.
_pending_page = st.session_state.pop("ss_pending_page", None)
if _pending_page:
    st.session_state["ss_page"] = _pending_page
st.session_state.setdefault(
    "ss_provider",
    "Delayed (Yahoo Finance)" if selected_provider_name() == "yfinance"
    else "Demo prices")










def _render_news_account(prefix, nested=False):
    st.markdown("### News")
    last = news_pipeline.last_run()
    if last:
        st.caption(f"Last refresh: {last['status']} · fetched "
                   f"{last['fetched']} · published {last['published']} · "
                   f"duplicates {last['duplicates']}")
        if last["error"]:
            st.caption(last["error"])
    else:
        st.caption("No news refresh yet. Headlines appear as evidence in "
                   "the News Analysis tab after a refresh.")
    if st.button("Refresh real RSS news", use_container_width=True, key=f"{prefix}_rss"):
        with st.spinner("Fetching public RSS feeds… a failed feed keeps "
                        "the last good headlines."):
            report = news_pipeline.run_ingestion(
                news_pipeline.RSSFetcher(), universe)
        if report["status"] == "ok":
            st.success(f"Published {report['published']} new headline "
                       f"matches ({report['duplicates']} duplicates skipped, "
                       f"{report['fetched']} articles fetched).")
        else:
            st.error("Refresh did not publish anything — previous headlines "
                     f"were kept. {report['error']}")
        for fr in report.get("feed_results", []):
            st.caption(("✓ " if fr["ok"] else "⚠ ") +
                       f"{fr['name']}: {fr['articles']} articles" +
                       (f" — {fr['error']}" if fr["error"] else ""))
        st.rerun()
    if st.button("Load demo news (labelled)", use_container_width=True, key=f"{prefix}_demo_news"):
        report = news_pipeline.run_ingestion(
            news_pipeline.FixtureFetcher(news_pipeline.DEMO_ARTICLES), universe)
        st.success(f"Demo news loaded: {report['published']} headline matches.")
        st.rerun()
    # Expanders may not be nested; nested=True renders plain captions.
    if nested:
        st.caption("RSS sources: " +
                   ", ".join(feed["name"] for feed in RSS_FEED_SOURCES))
        st.caption("Headlines link out to the publisher. StockSense stores "
                   "headline, source and time as evidence — not article bodies.")
    else:
        with st.expander("RSS sources"):
            for feed in RSS_FEED_SOURCES:
                st.caption(f"• {feed['name']}")
            st.caption("Headlines link out to the publisher. StockSense stores "
                       "headline, source and time as evidence — not article bodies.")

    if not ACCOUNTS_ENABLED:
        # Public no-sign-up site: no Log in / Register for visitors.
        return auth.GUEST_USER_ID
    st.markdown("### Account")
    user = st.session_state.get("user")
    if user:
        st.caption(f"Logged in as {user['username']} — your watchlists, "
                   "alerts, portfolio and saved screens are private to "
                   "this account.")
        if st.button("Log out", use_container_width=True, key=f"{prefix}_logout"):
            st.session_state.pop("user", None)
            st.rerun()
    else:
        st.caption("Guest mode (local). Create an account to isolate your data.")
        uname = st.text_input("Username", key=f"{prefix}_auth_user")
        passwd = st.text_input("Password", type="password", key=f"{prefix}_auth_pass")
        c1, c2 = st.columns(2)
        if c1.button("Log in", key=f"{prefix}_login"):
            found = auth.authenticate(uname, passwd)
            if found:
                st.session_state["user"] = found
                st.rerun()
            else:
                st.error("Invalid username or password.")
        if c2.button("Register", key=f"{prefix}_register"):
            try:
                st.session_state["user"] = auth.register(uname, passwd)
                st.rerun()
            except ValueError as exc:
                st.error(str(exc))
    return st.session_state.get("user", {}).get("id", auth.GUEST_USER_ID)
    st.caption("Local accounts with user isolation. Public deployment still "
               "needs HTTPS, rate limiting and licensed data.")


with st.sidebar:
    # Day 4: logo mark (three rising bars, only the tallest mint),
    # grouped Analyse / My stuff / Learn nav, Theme at the bottom.
    st.markdown('<div class="ss-logo"><span class="ss-logo-bars">'
                '<i></i><i></i><i></i></span>'
                '<span class="ss-brand">StockSense</span></div>'
                '<div class="ss-brandsub">Indian stock analysis · Free</div>',
                unsafe_allow_html=True)
    show_admin = False
    if ADMIN_ENABLED:
        show_admin = st.checkbox(
            "Show admin tools", value=True,
            help="Pipeline status and table counts. Admin only.")
    pages = list(PAGES)
    if show_admin:
        pages.append("Admin Status")
    if st.session_state["ss_page"] not in pages:
        st.session_state["ss_page"] = "Market Home"
    page = st.radio("Go to", pages, key="ss_page",
                    label_visibility="collapsed")

    with st.expander("Price data"):
        provider_choice = st.radio(
            "Chart prices",
            PROVIDER_CHOICES,
            key="ss_provider",
            help="Demo = synthetic prices for testing the app. Delayed = Yahoo "
                 "Finance via yfinance, delayed and prototype-only — never "
                 "real-time. If delayed data fails, demo prices are shown and "
                 "labelled as a fallback.")
        provider = provider_from_name(
            "yfinance" if provider_choice.startswith("Delayed") else "demo")
        if provider.name == "demo":
            st.caption("Demo prices — the stock list and analysis logic are "
                       "real, the prices are synthetic and labelled.")
        else:
            st.caption("Delayed Yahoo Finance prices. Prototype only, not "
                       "licensed for public redistribution.")

    with st.expander("News & account" if ACCOUNTS_ENABLED else "News"):
        user_id = _render_news_account("sidebar", nested=True)

    st.markdown("### Theme")
    st.radio("Theme", ["Dark", "Light"], key="ss_theme", horizontal=True,
             label_visibility="collapsed")

# ------------------------------------------- mobile sidebar auto-close
# Juned wants the sidebar (not an in-page menu) on phones, and it should
# go back by itself after tapping a section so the new page is visible.
# Streamlit has no native API for this; best-effort JS clicks the real
# collapse button in the parent document when the page changes on a
# small screen. Harmless no-op if the browser blocks parent access --
# the big mint < close button remains as fallback.
#
# Why a nonce: components.html with byte-identical HTML is reused by
# Streamlit and its <script> does NOT re-run -- that is why auto-close
# worked only the first time. A per-change counter makes the HTML
# unique on every page change, forcing the iframe to reload and the
# script to execute every time.
_prev_page = st.session_state.get("_ss_prev_page")
if _prev_page is not None and _prev_page != st.session_state["ss_page"]:
    _close_nonce = st.session_state.get("_ss_close_nonce", 0) + 1
    st.session_state["_ss_close_nonce"] = _close_nonce
    components.html(
        """<script>
        // stocksense-autoclose nonce=__NONCE__ page=__PAGE__
        (function(){
          var clicked=false;
          function tryClose(){
            if(clicked) return;
            try{
              if(window.parent.innerWidth>860) return;
              var d=window.parent.document;
              var sb=d.querySelector('[data-testid="stSidebar"]');
              if(!sb) return;
              var expanded=sb.getAttribute('aria-expanded');
              var rect=sb.getBoundingClientRect();
              var isOpen=(expanded==='true') ||
                (expanded===null && rect.width>40 && rect.right>40);
              if(!isOpen) return;
              var btn=d.querySelector(
                    '[data-testid="stSidebarCollapseButton"] button') ||
                  d.querySelector(
                    'button[data-testid="stSidebarCollapseButton"]') ||
                  d.querySelector('[data-testid="stSidebarCollapseButton"]') ||
                  sb.querySelector('button[kind="header"]');
              if(btn){ clicked=true; btn.click();
                       window.parent.scrollTo(0,0); }
            }catch(e){}
          }
          [100,400,900,1600].forEach(function(ms){
            setTimeout(tryClose,ms); });
        })();
        </script>""".replace("__NONCE__", str(_close_nonce))
                    .replace("__PAGE__", st.session_state["ss_page"]),
        height=0)
st.session_state["_ss_prev_page"] = st.session_state["ss_page"]

page = st.session_state["ss_page"]
if page == "Admin Status" and not ADMIN_ENABLED:
    page = "Market Home"


def _stock_label(sec):
    sector = sec.sector or "Unclassified"
    return f"{sec.symbol} — {sec.company_name} · {sector}"


def _popular_stocks(limit=6):
    """Popular chips without assuming Universe.popular exists
    (stale cache_resource objects from older deploys may lack it)."""
    fn = getattr(universe, "popular", None)
    if callable(fn):
        try:
            return fn(limit)
        except Exception:
            pass
    out = [universe.get(sym) for sym in POPULAR_SYMBOLS]
    return [x for x in out if x][:limit]


def _search_stocks(query, limit=8):
    fn = getattr(universe, "search", None)
    if callable(fn):
        try:
            return fn(query, limit=limit)
        except TypeError:
            pass
    q = query.strip().lower()
    hits = [sec for sec in universe.securities
            if q in sec.symbol.lower() or q in sec.company_name.lower()]
    hits.sort(key=lambda sec: (sec.symbol.lower() != q, sec.symbol))
    return hits[:limit]


def _open_stock(symbol, navigate=False):
    """Button callback: runs before widgets are created on rerun, so
    changing ss_page here is legal (no post-instantiation mutation)."""
    _remember_stock(symbol)
    if navigate:
        st.session_state["ss_page"] = "Stock Analysis"


def _go_page(page_name):
    """Button callback (pre-widget on rerun): switch sidebar page."""
    st.session_state["ss_page"] = page_name


def _remember_stock(symbol):
    recent = [x for x in st.session_state.get("ss_recent_stocks", [])
              if x != symbol]
    st.session_state["ss_recent_stocks"] = ([symbol] + recent)[:6]
    st.session_state["ss_selected_symbol"] = symbol


def _search_chips(key, navigate=False, limit=6):
    recent = [universe.get(x) for x in
              st.session_state.get("ss_recent_stocks", [])]
    recent = [x for x in recent if x]
    chips = (recent or _popular_stocks(6))[:limit]
    if not chips:
        return
    st.markdown(f'<div class="ss-chiprow">'
                f'{"Recent" if recent else "Popular"}</div>',
                unsafe_allow_html=True)
    cols = st.columns(len(chips))
    for i, sec in enumerate(chips):
        cols[i % len(cols)].button(
            sec.symbol, key=f"{key}_chip_{sec.symbol}",
            use_container_width=True, on_click=_open_stock,
            args=(sec.symbol, navigate))


def stock_search(key, navigate=False, chip_limit=6):
    """Stable classic search for all 2,657 stocks.

    Type a symbol, company or common alias (SBI, zomato, jio) and press
    Enter; ranked results appear as tap-to-open rows. Live type-ahead
    suggestions were tried on 2026-12-24 and parked for the future by
    Juned -- Streamlit's text input only submits on Enter, and that
    honest, reliable behaviour is what ships for now.
    """
    st.session_state.setdefault("ss_selected_symbol", "RELIANCE")
    query = st.text_input(
        "Search any stock", key=f"{key}_query",
        placeholder="Search SBI, HDFC Bank, zomato\u2026",
        label_visibility="collapsed",
        help="Type a symbol, company or common name, then press Enter.")
    st.markdown(f'<div class="ss-searchhint">Search '
                f'{len(universe):,} stocks \u2014 type, then press '
                f'Enter.</div>', unsafe_allow_html=True)
    if query and query.strip():
        _skel = show_skeleton("search")
        results = _search_stocks(query.strip(), limit=8)
        _skel.empty()
        if results:
            st.caption(f'{len(results)} result(s) for "{query.strip()}" '
                       "\u2014 tap one to open it.")
            for sec in results:
                st.button(_stock_label(sec),
                          key=f"{key}_result_{sec.symbol}",
                          use_container_width=True,
                          on_click=_open_stock,
                          args=(sec.symbol, navigate))
        else:
            st.info(f'No matches for "{query.strip()}". Try a symbol or '
                    "common name like SBI, HDFC Bank, Tata Motors or "
                    "zomato.")
            _search_chips(key, navigate, limit=chip_limit)
    else:
        _search_chips(key, navigate, limit=chip_limit)


def pick_stock(key="stock", label="Search any stock", default="RELIANCE"):
    """Single searchable dropdown (type to filter) for forms like
    Compare/Watchlists/Alerts/Portfolio. No duplicate search box."""
    symbols = [s.symbol for s in universe.securities]
    index = symbols.index(default) if default in symbols else 0
    # Preserve a previously chosen value across reruns via widget key.
    chosen = st.selectbox(
        label, symbols, index=index, key=key,
        format_func=lambda sym: _stock_label(universe.get(sym)),
        placeholder="Search SBI, HDFC Bank, zomato…",
        help="Type a symbol or company name to filter.")
    return universe.get(chosen)


# ------------------------------------------------------------------ pages
if page == "Market Home":
    # Day 4 homepage v2 (Juned-approved prototype): live IST market
    # state, trust strip, one Enter search, three quiet cards, and a
    # real computed RELIANCE sample -- same analysis as the stock
    # page, source + date shown, demo prices labelled. No mock score,
    # no placeholder headline, no fixed prototype date.
    eyebrow(market_status_label(ist_now(), is_market_open()))
    st.markdown('<div class="ss-hero">Understand Indian stocks '
                'before you decide.</div>'
                '<div class="ss-herosub">Charts, news sentiment with '
                'evidence, and a score that explains itself. '
                'Free, with no trading pressure.</div>'
                '<div class="ss-trust">'
                f'<span><b>{len(universe):,}</b> NSE stocks</span>'
                '<span>No sign-up</span>'
                '<span>News shown as evidence</span>'
                '<span>Analysis only</span></div>',
                unsafe_allow_html=True)
    stock_search("home_search", navigate=True, chip_limit=5)
    st.markdown(
        '<div class="ss-home-cards">'
        '<div class="ss-home-card"><div class="k">Universe</div>'
        f'<div class="v">{len(universe):,}</div>'
        '<div class="s">NSE securities loaded</div></div>'
        '<div class="ss-home-card"><div class="k">Sign-up</div>'
        '<div class="v">None</div>'
        '<div class="s">Start analysing instantly</div></div>'
        '<div class="ss-home-card"><div class="k">Scores</div>'
        '<div class="v">Explained</div>'
        '<div class="s">Evidence shown, not hidden</div></div></div>',
        unsafe_allow_html=True)
    _sample = analysis.homepage_sample("RELIANCE", universe,
                                       provider=provider)
    if _sample.get("available"):
        _sec = _sample["security"]
        _chart = _sample["chart"]
        _tech = _sample["technical"]
        _cards = _sample["scorecards"]
        _news = _sample["news"]
        _agg = _news["aggregate"]
        _top = _news["top_headline"]
        def _score1(name):
            _v = _cards.get(name, {}).get("score")
            return "—" if _v is None else f"{float(_v):.1f}"
        if _top and _top.get("headline"):
            _link = headline_link(_top["headline"], _top.get("url"))
            _news_html = (
                f'News: {escape_html(_agg["conclusion"])} · '
                f'{_news["article_count"]} headline(s)<br>{_link}<br>'
                f'<span class="ss-faint">'
                f'{escape_html(str(_top.get("source") or "Source"))} · '
                f'{escape_html(pretty_date(_top.get("published_at")))}'
                f'</span>')
        else:
            _news_html = ("News: no evidence yet — no matched headlines, "
                          "so no news score is invented.")
        _chg = _tech.get("change_pct")
        _chg_cls = "ss-pos" if (_chg or 0) >= 0 else "ss-neg"
        with st.container(key="ss_sample_card"):
            _left, _right = st.columns([1.35, 1], gap="large")
            with _left:
                st.markdown(
                    '<div class="ss-sample-label">Real computed sample '
                    '— same analysis as stock page</div>'
                    f'<div class="ss-sample-title">'
                    f'{escape_html(_sec["symbol"])} — '
                    f'{escape_html(_sec["company_name"])}</div>'
                    f'<div class="ss-sample-scores">'
                    f'{escape_html(fmt_inr(_tech.get("last_close")))} '
                    f'<span class="{_chg_cls}">'
                    f'{escape_html(fmt_pct(_chg))}</span> '
                    f'{badge_html(_chart)}<br>'
                    f'Technical {_score1("technical_trend")} '
                    f'<span class="sep">·</span> '
                    f'Risk {_score1("risk")}</div>'
                    f'<div class="ss-sample-news">{_news_html}</div>'
                    f'<div class="ss-sample-source">'
                    f'Source: {escape_html(_sample["source"])} · '
                    f'Data: {escape_html(_chart["delay_label"])} '
                    f'(provider: {escape_html(_chart["provider"])}) · '
                    f'As of {escape_html(pretty_date(_chart["as_of"]))} · '
                    f'Computed '
                    f'{escape_html(pretty_date(_chart["generated_at"]))}'
                    f'</div>',
                    unsafe_allow_html=True)
                if _chart.get("fallback_reason"):
                    st.warning(_chart["fallback_reason"])
            with _right:
                st.markdown(
                    '<div class="ss-spark"><div class="k">Sample chart '
                    f'· {_chart["timeframe"]} · '
                    f'{escape_html(_chart["delay_label"])}</div>'
                    + sparkline_svg(_sample["closes"]) + '</div>',
                    unsafe_allow_html=True)
            _b1, _b2, _bsp = st.columns([1.15, 1.15, 2.2])
            _b1.button("Open sample →", key="ss_home_open_sample",
                       on_click=_open_stock, args=("RELIANCE", True))
            _b2.button("How scoring works", key="ss_home_how_scoring",
                       on_click=_go_page, args=("Methodology",))
    _skel = show_skeleton("indices")
    home = analysis.market_home(universe, provider=provider)
    _skel.empty()
    stat_row([(idx["name"], fmt_num(idx["last"]),
               fmt_pct(idx["change_pct"]),
               "ss-pos" if (idx["change_pct"] or 0) >= 0 else "ss-neg")
              for idx in home["indices"]])
    if home["indices"]:
        st.caption(home["indices"][0]["delay_label"] +
                   ". Open Stock Analysis and search any symbol or company "
                   "name to see its chart, news evidence and analysis tabs.")
    col1, col2 = st.columns(2, gap="large")
    with col1:
        st.markdown("## Top gainers")
        mover_list(home["gainers"], "No movers yet",
                   "Movers appear once chart data loads for the sampled "
                   "universe.")
        st.markdown("## Most in the news")
        sentiment_list(home["most_news"], "No news evidence yet",
                       "Refresh RSS news from News — stocks with the "
                       "most matched headlines will appear here.")
    with col2:
        st.markdown("## Top losers")
        mover_list(home["losers"], "No movers yet",
                   "Movers appear once chart data loads for the sampled "
                   "universe.")
        st.markdown("## News tone leaders")
        sentiment_list(home["sentiment_leaders"], "No sentiment yet",
                       "Sentiment leaders appear after a news refresh "
                       "publishes matched headlines.")
    st.markdown("## Sectors")
    heatmap_tiles(home["sector_heatmap"])
    st.caption(home["note"] +
               f" Sample: {home['movers_sample']} of "
               f"{home['universe_size']:,} stocks.")
    st.markdown(
        '<div class="ss-cols">'
        '<div class="ss-col"><div class="t">News with evidence</div>'
        '<div class="b">See what moved the tone, with sources, timestamps '
        'and match confidence. No black-box score.</div></div>'
        '<div class="ss-col"><div class="t">Technicals explained</div>'
        '<div class="b">Trend, momentum and support in plain language — '
        'described, never sold as signals.</div></div>'
        '<div class="ss-col"><div class="t">Fundamentals without paywall</div>'
        '<div class="b">Valuation, quality and growth when a lawful source '
        'is imported. Never invented numbers.</div></div></div>',
        unsafe_allow_html=True)
    footer()

elif page == "Stock Analysis":
    page_head("Stock analysis",
              "One stock, every angle: chart, news evidence, technicals, "
              "fundamentals, peers, risk and validation.")
    stock_search("stock_search")
    sec = universe.get(st.session_state.get("ss_selected_symbol", "RELIANCE")) or universe.get("RELIANCE")
    tf = st.radio("Timeframe", list(TIMEFRAMES), index=3, horizontal=True,
                  label_visibility="collapsed")
    _skel = show_skeleton("stock")
    data = analysis.stock_page(sec.symbol, universe, timeframe=tf,
                               provider=provider)
    _skel.empty()
    chart, tech = data["chart"], data["technical"]
    agg = data["news"]["aggregate"]
    fund = data["fundamental"]
    st.markdown(
        f'<div class="ss-eyebrow">{escape_html(sec.exchange or "NSE")} · '
        f'{escape_html(sec.sector or "Unclassified")}</div>'
        f'<div class="ss-stockname">{escape_html(sec.company_name)}</div>'
        f'<div class="ss-stocksym">{escape_html(sec.symbol)}</div>',
        unsafe_allow_html=True)
    chg = tech.get("change_pct")
    chg_cls = "ss-pos" if (chg or 0) >= 0 else "ss-neg"
    st.markdown(
        f'<div class="ss-price">{escape_html(fmt_inr(tech.get("last_close")))} '
        f'<span class="{chg_cls}" style="font-size:1.05rem">'
        f'{escape_html(fmt_pct(chg))}</span> {badge_html(chart)}</div>'
        f'<div class="ss-faint">ISIN {escape_html(sec.isin or "—")} · '
        f'Indices {escape_html(", ".join(sec.indices) or chr(8212))}</div>',
        unsafe_allow_html=True)
    if chart.get("fallback_reason"):
        st.warning(chart["fallback_reason"])
    price_chart(chart, tech, key="stock", title=f"{sec.symbol} price chart ({tf})")
    tabs = st.tabs(["Overview", "News", "Technicals", "Fundamentals",
                    "Peers", "Risk", "Backtest"])
    with tabs[0]:
        st.markdown("## At a glance")
        st.caption("Transparent scores describe the loaded data — "
                   "they are not recommendations.")
        cards = list(data["scorecards"].items())
        cols = st.columns(max(1, min(3, len(cards))))
        for i, (name, card) in enumerate(cards):
            with cols[i % len(cols)]:
                st.markdown(
                    f'<div class="ss-card"><div class="ss-eyebrow">'
                    f'{escape_html(pretty_key(name))}</div>'
                    f'<div style="font-size:1.7rem;font-weight:660;'
                    f'color:var(--ink)">{escape_html(fmt_score(card["score"]))}</div></div>',
                    unsafe_allow_html=True)
        st.markdown("## How each score is calculated")
        for name, card in cards:
            with st.expander(pretty_key(name)):
                st.caption(card["formula"])
                clean_table(labelled_rows(card["inputs"]))
        # Honest two-step PDF: "Preparing" shows only while the real
        # snapshot is being generated; "ready" appears only after
        # valid PDF bytes exist for this symbol + provider. Nothing
        # is generated on ordinary reruns, and switching stock or
        # provider invalidates the prepared file.
        _pdf_state = st.session_state.get("ss_pdf_snapshot")
        if _pdf_ready_for(_pdf_state, sec.symbol, provider.name):
            with st.container(key="ss_pdf_ready"):
                st.download_button(
                    "\u2713 PDF ready \u2014 Download PDF snapshot",
                    bytes(_pdf_state["data"]),
                    file_name=f"{sec.symbol}-stocksense.pdf",
                    mime="application/pdf",
                    key=f"ss_pdf_download_{sec.symbol}")
            st.caption(f"Prepared for {sec.symbol} with "
                       f"{provider.name} data. Prepare again after "
                       "changing stock or price data.")
            if st.button("Prepare PDF again",
                         key=f"ss_pdf_reprepare_{sec.symbol}"):
                st.session_state.pop("ss_pdf_snapshot", None)
                st.rerun()
        elif st.button("Prepare PDF snapshot",
                       key=f"ss_pdf_prepare_{sec.symbol}"):
            try:
                with st.spinner(f"Preparing PDF snapshot for "
                                f"{sec.symbol}\u2026"):
                    _pdf_bytes = features.pdf_stock_snapshot(
                        sec.symbol, universe, provider=provider)
            except Exception:
                st.session_state.pop("ss_pdf_snapshot", None)
                st.error("The PDF could not be prepared. Nothing was "
                         "downloaded; please try again.")
            else:
                if bytes(_pdf_bytes).startswith(b"%PDF"):
                    st.session_state["ss_pdf_snapshot"] = {
                        "symbol": sec.symbol,
                        "provider": provider.name,
                        "data": bytes(_pdf_bytes),
                    }
                    st.rerun()
                else:
                    st.session_state.pop("ss_pdf_snapshot", None)
                    st.error("The PDF could not be prepared. Nothing "
                             "was downloaded; please try again.")
    with tabs[1]:
        metric_row([
            ("News tone", agg["conclusion"], None),
            ("Sentiment score",
             fmt_score(agg["score"]) if agg["article_count"] else "No evidence",
             None),
            ("Articles", str(agg["article_count"]), None),
            ("Confidence", f"{agg['confidence']:.0%}", agg["confidence_label"]),
        ])
        st.caption(agg["explanation"])
        st.caption("Spike check: " + data["news"]["spike"]["explanation"])
        if data["news"]["history"]:
            st.markdown("## Sentiment history")
            sentiment_history_chart(data["news"]["history"])
        st.markdown("## Headline evidence")
        if not data["news"]["evidence"]:
            empty_state("No matched headlines yet",
                        "Refresh real RSS news from News, or load the "
                        "labelled demo news. A score of 50 with zero articles "
                        "means “no evidence”, not neutral coverage.")
        for e in data["news"]["evidence"]:
            colour = {"Positive": "green", "Negative": "red"}.get(e["label"], "gray")
            st.markdown(
                f'<div class="ss-card">{headline_link(e["headline"], e.get("source_link"))}'
                f'<br><span class="ss-badge ss-{colour}">{escape_html(e["label"])} · '
                f'{fmt_num(e["score"], 0)}/100</span> '
                f'<span class="ss-muted">{escape_html(e.get("source") or "unknown source")} · '
                f'{escape_html(pretty_date(e.get("pub_date")) if e.get("pub_date") else "undated")} · '
                f'match {float(e.get("match_confidence") or 0):.0%}</span></div>',
                unsafe_allow_html=True)
            st.caption(f"Why this tone: {e.get('explanation') or '—'}")
        with st.expander("Test the headline matcher"):
            headline = st.text_input(
                "Headline", "SBI Cards profit rises; LIC Housing Finance results")
            matches = match_stocks(headline, universe)
            if matches:
                clean_table([{"symbol": m.symbol, "matched_alias": m.matched_alias,
                              "confidence": f"{m.confidence:.0%}",
                              "relevance": f"{m.relevance:.0%}"} for m in matches])
            else:
                st.caption("No stock matched that headline.")
    with tabs[2]:
        st.write(tech["description"])
        metric_row([
            ("SMA 20", fmt_num(tech.get("sma_20")), None),
            ("SMA 50", fmt_num(tech.get("sma_50")), None),
            ("EMA 20", fmt_num(tech.get("ema_20")), None),
            ("RSI (14)", fmt_num(tech.get("rsi_14")), None),
        ])
        col1, col2 = st.columns(2, gap="large")
        with col1:
            st.markdown("## Momentum and range")
            clean_table(labelled_rows({
                k: tech.get(k) for k in
                ("macd", "macd_signal", "macd_histogram", "period_high",
                 "period_low", "range_position_pct", "support", "resistance",
                 "annualised_volatility_pct", "avg_volume", "bars")}))
        with col2:
            st.markdown("## Bollinger Bands")
            bb = tech["bollinger"]
            metric_row([("Upper", fmt_num(bb.get("upper")), None),
                        ("Middle", fmt_num(bb.get("middle")), None),
                        ("Lower", fmt_num(bb.get("lower")), None)])
            st.markdown("## Returns")
            clean_table([{"Period": k.upper(), "Return": fmt_pct(v)}
                         for k, v in tech["returns_pct"].items()])
            st.caption("“—” means the loaded chart window is too short for "
                       "that return period.")
        st.caption("Indicators describe the loaded chart only. They are not "
                   "buy/sell signals.")
    with tabs[3]:
        # Day 10: cards, not a long dash table. Coverage + source/date,
        # promoter holding clear ("No promoter group" for 0), empty
        # fields grouped as "Not filled yet". No new data.
        coverage = providers.fundamentals_coverage(universe_size=len(universe))
        st.markdown(fundamentals_cards_html(coverage, fund, len(universe),
                                            pretty_date),
                    unsafe_allow_html=True)
        with st.expander("Import fundamentals CSV"):
            template = Path("data/templates/fundamentals_template.csv")
            if template.exists():
                st.download_button("Download CSV template",
                                   template.read_bytes(),
                                   file_name="fundamentals_template.csv",
                                   mime="text/csv")
            source_name = st.text_input("Data source name (required for honesty)",
                                        key="fund_source")
            upload = st.file_uploader("Fundamentals CSV", type=["csv"],
                                      key="fund_upload")
            if upload is not None and st.button("Import fundamentals"):
                if not source_name.strip():
                    st.error("Name the data source first — every ratio needs "
                             "provenance.")
                else:
                    report = providers.import_fundamentals_csv_text(
                        upload.getvalue().decode("utf-8-sig", errors="replace"),
                        source=source_name.strip())
                    st.success(f"Imported {report['imported']} rows "
                               f"({report['skipped']} rejected).")
                    for err in report.get("errors", [])[:20]:
                        st.error(f"Row {err['row']}: {err['reason']}")
                    if not report.get("errors"):
                        st.rerun()
            st.caption("Columns: symbol, as_of_date, market_cap_cr, pe, pb, "
                       "roe_pct, roce_pct, debt_equity, dividend_yield_pct, "
                       "revenue_growth_pct, profit_growth_pct, "
                       "promoter_holding_pct, source. Only import data you "
                       "have the right to use.")
    with tabs[4]:
        st.caption(data["peer"]["basis"] + " " + data["peer"]["note"])
        if data["peer"]["rows"]:
            clean_table(data["peer"]["rows"],
                        ["symbol", "company", "last_close", "return_1m_pct",
                         "rsi_14", "sentiment_score", "articles"])
        else:
            empty_state("No peers available",
                        "Sector data covers index constituents; this stock "
                        "may be Unclassified in the loaded universe.")
    with tabs[5]:
        icons = {"ok": "✓", "caution": "⚠", "unknown": "—"}
        html = ['<div class="ss-list">']
        for check in data["risk"]:
            html.append(
                f'<div class="ss-row"><div><span class="sym">'
                f'{icons.get(check["status"], "•")} '
                f'{escape_html(check["check"])}</span></div>'
                f'<div class="co" style="text-align:right;max-width:62%">'
                f'{escape_html(check["detail"])}</div></div>')
        html.append("</div>")
        st.markdown("".join(html), unsafe_allow_html=True)
        st.caption("A checklist of things to look at — not a verdict.")
    with tabs[6]:
        bt = data["backtest"]
        st.markdown("## SMA crossover backtest")
        st.caption("Historical simulation on loaded data, with trading costs.")
        if bt.get("available"):
            metric_row([
                ("Strategy", bt["strategy"], None),
                ("Trades", str(bt["trades"]), None),
                ("Strategy return", fmt_pct(bt["return_pct"]), None),
                ("Buy and hold", fmt_pct(bt["buy_and_hold_pct"]), None),
                ("Max drawdown", fmt_pct(bt["max_drawdown_pct"]), None),
            ])
            clean_table(labelled_rows({
                "cost_pct_per_trade": bt.get("cost_pct_per_trade"),
                "final_value": bt.get("final_value")}))
            st.caption(bt["note"])
        else:
            empty_state("Backtest unavailable",
                        bt.get("reason", "Not enough chart history loaded."))
        st.markdown("## Sentiment versus price")
        val = data["validation"]
        if val.get("available"):
            st.write(f"Measured on {val['samples']} overlapping days "
                     f"(provider: {val['provider']}).")
            clean_table([{"Horizon": h, **v} for h, v in val["horizons"].items()])
            st.caption(val["note"])
        else:
            empty_state("Not enough history to validate yet", val["reason"])
    footer()


elif page == "Screener":
    page_head("Screener",
              "Free filters, saved screens, custom columns and CSV export. "
              "No paywall.")
    _skel = show_skeleton("search")
    rows = features.screener_rows(universe, provider=provider, limit=300)
    _skel.empty()
    badge({"provider": rows[0]["provider"] if rows else "demo",
           "is_demo": not rows or rows[0]["provider"] == "demo"})
    st.caption("Sample: first 300 of the loaded universe for speed; "
               "full-universe screening needs cached batch data (future scope).")
    col1, col2, col3 = st.columns(3, gap="large")
    rsi_max = col1.slider("Max RSI", 0, 100, 100)
    sent_min = col2.slider("Min sentiment (news stocks only)", 0, 100, 0)
    min_articles = col3.number_input("Min articles", 0, 100, 0)
    columns = st.multiselect("Columns", features.SCREENER_COLUMNS,
                             default=features.SCREENER_COLUMNS,
                             format_func=pretty_key)
    filters = {"rsi_14": {"max": rsi_max}, "articles": {"min": int(min_articles)}}
    if sent_min > 0:
        filters["sentiment_score"] = {"min": sent_min}
    result = features.apply_screen(rows, filters)
    if result:
        clean_table(result, columns or features.SCREENER_COLUMNS)
    else:
        empty_state("No stocks match this screen",
                    "Loosen the RSI, sentiment or article filters.")
    st.caption(f"{stock_count_label(len(result))} of {len(rows)} sampled.")
    st.download_button("Export CSV", features.rows_to_csv(result, columns),
                       file_name="stocksense-screen.csv", mime="text/csv")
    name = st.text_input("Save this screen as")
    _save_sig = _action_signature("save_screen", user_id, name.strip(),
                                  filters, columns or [])
    _is_saved = (bool(name.strip()) and st.session_state.get(
        "ss_saved_screen_sig") == _save_sig)
    with st.container(key="ss_save_screen_saved" if _is_saved
                      else "ss_save_screen"):
        _save_clicked = st.button(
            "\u2713 Saved" if _is_saved else "Save screen",
            key="ss_save_screen_btn",
            disabled=_is_saved or not name.strip())
    if _save_clicked and name.strip():
        try:
            _saved_row = features.save_screen(
                name.strip(), filters, columns, user_id=user_id)
        except Exception:
            st.error("That screen could not be saved. Please try again.")
        else:
            if _saved_row and _saved_row.get("name") == name.strip():
                st.session_state["ss_saved_screen_sig"] = _save_sig
                st.rerun()
            else:
                st.error("That screen could not be saved. Please try again.")
    saved = features.list_saved_screens(user_id=user_id)
    if saved:
        st.markdown("## Your saved screens")
        clean_table(saved)
    else:
        st.caption("No saved screens yet.")
    footer()

elif page == "Watchlists":
    page_head("Watchlists", "Multiple lists, generous and free. "
                            "Track price, RSI and news tone in one place.")
    new_name = st.text_input("New watchlist name")
    if st.button("Create watchlist") and new_name:
        features.create_watchlist(new_name, user_id=user_id)
        st.rerun()
    watchlists = features.list_watchlists(user_id=user_id)
    if not watchlists:
        empty_state("No watchlists yet",
                    "Create one above, then add stocks to track them here.")
    for wl in watchlists:
        st.markdown(f"## {escape_html(wl['name'])} "
                    f'<span class="ss-muted">({stock_count_label(wl["items"])})</span>',
                    unsafe_allow_html=True)
        items = features.watchlist_items(wl["id"], universe, provider=provider,
                                         user_id=user_id)
        if items:
            clean_table(items)
        else:
            st.caption("Empty watchlist — add your first stock below.")
        sec = pick_stock(key=f"wl{wl['id']}")
        # Saved is read back from the database on rerun: the button
        # shows "\u2713 Saved" only when this stock really is in
        # this watchlist, and returns to "Add" for any other stock.
        _in_watchlist = sec.symbol in {
            item["stock_ticker"] for item in items}
        with st.container(
                key=(f"ss_watchlist_saved_{wl['id']}" if _in_watchlist
                     else f"ss_watchlist_add_{wl['id']}")):
            _add_clicked = st.button(
                "\u2713 Saved" if _in_watchlist else f"Add {sec.symbol}",
                key=f"add{wl['id']}", disabled=_in_watchlist)
        if _add_clicked:
            try:
                features.watchlist_add(wl["id"], sec.symbol,
                                       user_id=user_id)
            except Exception:
                st.error(f"{sec.symbol} could not be saved to this "
                         "watchlist. Please try again.")
            else:
                st.rerun()
        if items:
            remove = st.selectbox("Remove", [i["stock_ticker"] for i in items],
                                  key=f"rm{wl['id']}")
            if st.button("Remove selected", key=f"rmb{wl['id']}"):
                features.watchlist_remove(wl["id"], remove, user_id=user_id)
                st.rerun()
    footer()

elif page == "Alerts":
    page_head("Alerts", "In-app price, sentiment, RSI and moving-average "
                        "alerts on demo or delayed data.")
    sec = pick_stock(key="alert")
    kind = st.selectbox("Kind", features.ALERT_KINDS)
    threshold = st.number_input("Threshold (ignored for MA cross)", value=100.0)
    if st.button("Create alert"):
        features.create_alert(sec.symbol, kind, threshold, user_id=user_id)
        st.rerun()
    if st.button("Evaluate alerts now"):
        triggered = features.evaluate_alerts(provider=provider, user_id=user_id)
        if triggered:
            for t in triggered:
                st.warning(t["message"] + f" · provider {t['provider']}")
        else:
            st.info("No alerts triggered on current data.")
    alerts = features.list_alerts(user_id=user_id)
    if alerts:
        clean_table(alerts)
    else:
        empty_state("No alerts yet",
                    "Create a price, sentiment, RSI or moving-average alert "
                    "above. Alerts evaluate in-app on demo/delayed data.")
    footer()

elif page == "Portfolio":
    page_head("Portfolio", "Manual portfolio analysis. No demat linking, "
                           "no trading — just allocation and exposure.")
    sec = pick_stock(key="pf")
    qty = st.number_input("Quantity", min_value=0.0, value=10.0)
    price = st.number_input("Buy price (₹)", min_value=0.0, value=1000.0)
    if st.button("Add holding"):
        features.portfolio_add(sec.symbol, qty, price, user_id=user_id)
        st.rerun()
    portfolio = features.portfolio_analysis(universe, provider=provider,
                                            user_id=user_id)
    stat_row([
        ("Invested", fmt_inr(portfolio["invested"]), "manual entries", ""),
        ("Current value", fmt_inr(portfolio["current_value"]),
         "demo/delayed prices", ""),
        ("P&L", fmt_inr(portfolio["pnl"]), fmt_pct(portfolio["pnl_pct"]),
         "ss-pos" if (portfolio["pnl"] or 0) >= 0 else "ss-neg"),
        ("News tone", fmt_score(portfolio["value_weighted_sentiment"]),
         "value-weighted", ""),
    ])
    if portfolio["sector_exposure_pct"]:
        st.markdown("## Sector exposure")
        clean_table([{"Sector": k, "Exposure": fmt_pct(v, signed=False)}
                     for k, v in portfolio["sector_exposure_pct"].items()])
    if portfolio["holdings"]:
        clean_table(portfolio["holdings"])
    else:
        empty_state("No holdings yet",
                    "Add a holding above to see allocation, sector exposure "
                    "and news-tone exposure. Nothing is linked to a demat "
                    "account.")
    st.caption(portfolio["note"])
    footer()

elif page == "Compare":
    page_head("Compare", "Normalised performance, rebased to 100 — "
                         "so share-price level never misleads.")
    col1, col2 = st.columns(2, gap="large")
    with col1:
        sec_a = pick_stock(key="cmp_a", label="First stock")
    with col2:
        sec_b = pick_stock(key="cmp_b", label="Second stock", default="TCS")
    tf = st.radio("Timeframe", list(TIMEFRAMES), index=4, horizontal=True,
                  key="cmp_tf", label_visibility="collapsed")
    result = analysis.compare_normalised([sec_a.symbol, sec_b.symbol], universe,
                                         timeframe=tf, provider=provider)
    if result["rebased_series"]:
        try:
            import plotly.graph_objects as go
            fig = go.Figure()
            colours = [CHART["mint"], CHART["ink"], CHART["amber"], CHART["blue"]]
            for i, (sym, series) in enumerate(result["rebased_series"].items()):
                fig.add_trace(go.Scatter(
                    y=series, name=sym, mode="lines",
                    line=dict(color=colours[i % len(colours)], width=2)))
            fig.update_layout(
                height=380, margin=dict(l=12, r=72, t=44, b=56),
                paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                font=dict(color=CHART["muted"], size=11),
                legend=dict(orientation="h", y=1.12, x=1, xanchor="right",
                            font=dict(color=CHART["muted"], size=11)),
                hoverlabel=dict(bgcolor=THEMES[CURRENT_THEME]["--panel"],
                                font=dict(color=CHART["ink"])),
                xaxis=_axis("Date", nticks=6, tickangle=-30),
                yaxis=_axis("Rebased to 100", side="right",
                            tickformat=".3s", nticks=7))
            st.plotly_chart(fig, use_container_width=True, theme=None,
                            config={"displayModeBar": False})
        except Exception:
            st.line_chart(result["rebased_series"])
    clean_table(result["rows"])
    st.caption(result["note"])
    footer()

elif page == "Methodology":
    page_head("Methodology", "How every number is made, and where it stops.")
    st.caption(f"Last updated: {methodology.LAST_UPDATED}")
    for _heading, _body in methodology.methodology_sections():
        st.markdown(f"## {_heading}")
        st.markdown(_body)
    footer()

elif page == "Legal":
    page_head("Legal", "Disclaimer, terms and privacy — in simple English.")
    st.caption(f"Last updated: {legal.LAST_UPDATED}")
    for _heading, _body in legal.legal_sections():
        st.markdown(f"## {_heading}")
        st.markdown(_body)
    footer()

elif page == "Admin Status" and ADMIN_ENABLED:
    page_head("Admin status", "Pipeline status and table counts. Hidden "
                              "from normal users unless admin tools are on.")
    status = analysis.admin_status(universe)
    stat_row([
        ("Universe", f"{status['universe_size']:,}", "securities", ""),
        ("With sector", f"{status['with_sector']:,}", "index constituents", ""),
        ("Active alerts", str(status["active_alerts"]), "", ""),
        ("Demo rows", str(status["demo_rows"]), "labelled seed data", ""),
        ("Users", str(status["users"]), "local accounts", ""),
    ])
    st.caption(f"Universe source: {status['universe_source']}")
    col1, col2 = st.columns(2, gap="large")
    with col1:
        st.markdown("## Table counts")
        clean_table(labelled_rows(status["counts"]))
    with col2:
        st.markdown("## Market calendar")
        clean_table(labelled_rows(status["calendar"]))
    st.markdown("## Recent ingestion runs")
    if status["recent_ingestion_runs"]:
        clean_table(status["recent_ingestion_runs"],
                    ["id", "started_at", "finished_at", "status", "fetched",
                     "published", "duplicates", "error"])
    else:
        empty_state("No ingestion runs yet",
                    "Refresh RSS news or load demo news from News.")
    st.caption(status["note"])
    footer()

elif page == "Events & IPO":
    page_head("Events and IPO", "Results calendar and IPO information from "
                                "imported, source-dated rows.")
    st.markdown("## Events")
    events = features.list_events()
    if events:
        clean_table(events)
        st.caption("Rows with “Is demo = 1” are illustrative seed data, not "
                   "real events. Import real rows via CSV templates.")
    else:
        empty_state("No events imported",
                    "Import a lawful events CSV (data/templates/) to fill "
                    "this calendar.")
    st.markdown("## IPO information")
    ipos = features.list_ipos()
    if ipos:
        clean_table(ipos)
        st.caption("Demo IPO rows are labelled. Real IPO data needs a lawful "
                   "source with verified dates and price band.")
    else:
        empty_state("No IPOs imported",
                    "Import a lawful IPO CSV (data/templates/) to list IPOs.")
    footer()
