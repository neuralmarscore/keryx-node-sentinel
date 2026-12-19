# Keryx Node Sentinel – Copyright (c) 2026 RaRan88 – MIT License (see LICENSE)
"""Look and building blocks: CSS, start-menu script, cards, panels, tables, charts, header."""
from sentinel.core import *  # noqa: F401,F403
import sentinel.core as core


# --- 7. DESIGN (CSS) ---
# --- Graphics from the assets/ folder (only the logo PNG; all other icons are vector drawings in ICONS below) ---
ASSET_DIR = os.path.join(APP_DIR, "assets")


@st.cache_data(show_spinner=False)
def asset_uri(name: str):
    path = os.path.join(ASSET_DIR, f"{name}.png")
    if not os.path.exists(path):
        return None
    with open(path, "rb") as f:
        return "data:image/png;base64," + base64.b64encode(f.read()).decode()


CSS = """<style>
@import url('https://fonts.googleapis.com/css2?family=Rajdhani:wght@500;600;700&family=Orbitron:wght@700;800&display=swap');
:root { --neon:#3dff5f; --ink:#e3f6e8; --mute:#8fb59a; --line:rgba(61,255,95,.40); --pink:#ff4f86; --blue:#2db6ff; }
.stApp { color:var(--ink); background:
  radial-gradient(1100px 480px at 18% -8%, rgba(35,170,70,.22), transparent 62%),
  radial-gradient(800px 460px at 100% 0%, rgba(35,170,70,.14), transparent 60%),
  radial-gradient(900px 600px at 85% 105%, rgba(35,170,70,.10), transparent 65%),
  url("data:image/svg+xml,%3Csvg%20xmlns%3D%22http%3A//www.w3.org/2000/svg%22%20viewBox%3D%220%200%2064%2072%22%20fill%3D%22none%22%20stroke%3D%22%233dff5f%22%20stroke-width%3D%221.2%22%20stroke-linejoin%3D%22round%22%20stroke-linecap%3D%22round%22%20stroke-opacity%3D%22.10%22%3E%3Cpath%20d%3D%22M32%203L60%2014v24c0%2016-12%2026-28%2031C16%2064%204%2054%204%2038V14z%22/%3E%3Cpath%20d%3D%22M32%207.5L56%2017v21c0%2013.8-10.3%2022.4-24%2026.8C18.3%2060.4%208%2051.8%208%2038V17z%22%20stroke-opacity%3D%22.06%22/%3E%3Cpath%20d%3D%22M22%2020v32M22%2037l20-17M27%2035l16%2017%22/%3E%3C/svg%3E") right 6% bottom 9%/auto 62vh no-repeat fixed,
  url("data:image/svg+xml,%3Csvg%20xmlns%3D%22http%3A//www.w3.org/2000/svg%22%20width%3D%22480%22%20height%3D%22480%22%20viewBox%3D%220%200%20480%20480%22%3E%3Cg%20fill%3D%22none%22%20stroke%3D%22%233dff5f%22%20stroke-width%3D%221.2%22%20stroke-opacity%3D%22.10%22%20stroke-linecap%3D%22round%22%20stroke-linejoin%3D%22round%22%3E%3Cpath%20d%3D%22M264%20120%20L312%2072%20L360%20120%22/%3E%3Ccircle%20cx%3D%22264%22%20cy%3D%22120%22%20r%3D%223%22/%3E%3Ccircle%20cx%3D%22360%22%20cy%3D%22120%22%20r%3D%223%22/%3E%3Cpath%20d%3D%22M456%2048%20L456%2096%20L480%20216%22/%3E%3Ccircle%20cx%3D%22456%22%20cy%3D%2248%22%20r%3D%223%22/%3E%3Ccircle%20cx%3D%22480%22%20cy%3D%22216%22%20r%3D%223%22/%3E%3Cpath%20d%3D%22M192%2072%20L336%200%20L408%200%22/%3E%3Ccircle%20cx%3D%22192%22%20cy%3D%2272%22%20r%3D%223%22/%3E%3Ccircle%20cx%3D%22408%22%20cy%3D%220%22%20r%3D%223%22/%3E%3Cpath%20d%3D%22M456%2048%20L480%200%20L480%200%22/%3E%3Ccircle%20cx%3D%22456%22%20cy%3D%2248%22%20r%3D%223%22/%3E%3Ccircle%20cx%3D%22480%22%20cy%3D%220%22%20r%3D%223%22/%3E%3Cpath%20d%3D%22M240%20336%20L240%20480%20L384%20480%22/%3E%3Ccircle%20cx%3D%22240%22%20cy%3D%22336%22%20r%3D%223%22/%3E%3Ccircle%20cx%3D%22384%22%20cy%3D%22480%22%20r%3D%223%22/%3E%3Cpath%20d%3D%22M144%2096%20L144%20144%20L192%2096%20L240%20144%20L312%2072%22/%3E%3Ccircle%20cx%3D%22144%22%20cy%3D%2296%22%20r%3D%223%22/%3E%3Ccircle%20cx%3D%22312%22%20cy%3D%2272%22%20r%3D%223%22/%3E%3Cpath%20d%3D%22M432%20336%20L480%20480%20L480%20480%20L480%20480%20L480%20480%20L480%20480%22/%3E%3Ccircle%20cx%3D%22432%22%20cy%3D%22336%22%20r%3D%223%22/%3E%3Ccircle%20cx%3D%22480%22%20cy%3D%22480%22%20r%3D%223%22/%3E%3Cpath%20d%3D%22M408%20384%20L480%20480%20L480%20432%20L480%20432%20L480%20480%20L480%20480%22/%3E%3Ccircle%20cx%3D%22408%22%20cy%3D%22384%22%20r%3D%223%22/%3E%3Ccircle%20cx%3D%22480%22%20cy%3D%22480%22%20r%3D%223%22/%3E%3Cpath%20d%3D%22M336%2048%20L432%2048%20L480%200%20L480%2072%20L480%200%22/%3E%3Ccircle%20cx%3D%22336%22%20cy%3D%2248%22%20r%3D%223%22/%3E%3Ccircle%20cx%3D%22480%22%20cy%3D%220%22%20r%3D%223%22/%3E%3Cpath%20d%3D%22M72%20216%20L120%20168%20L216%20264%22/%3E%3Ccircle%20cx%3D%2272%22%20cy%3D%22216%22%20r%3D%223%22/%3E%3Ccircle%20cx%3D%22216%22%20cy%3D%22264%22%20r%3D%223%22/%3E%3Cpath%20d%3D%22M456%20360%20L480%20456%20L480%20456%20L480%20480%20L480%20480%20L480%20480%22/%3E%3Ccircle%20cx%3D%22456%22%20cy%3D%22360%22%20r%3D%223%22/%3E%3Ccircle%20cx%3D%22480%22%20cy%3D%22480%22%20r%3D%223%22/%3E%3Cpath%20d%3D%22M240%20120%20L240%20240%20L288%20288%20L408%20288%20L480%20432%20L480%20480%22/%3E%3Ccircle%20cx%3D%22240%22%20cy%3D%22120%22%20r%3D%223%22/%3E%3Ccircle%20cx%3D%22480%22%20cy%3D%22480%22%20r%3D%223%22/%3E%3Cpath%20d%3D%22M432%20216%20L480%2096%20L480%2096%20L480%20168%20L480%20168%22/%3E%3Ccircle%20cx%3D%22432%22%20cy%3D%22216%22%20r%3D%223%22/%3E%3Ccircle%20cx%3D%22480%22%20cy%3D%22168%22%20r%3D%223%22/%3E%3Cpath%20d%3D%22M192%2024%20L288%200%20L288%200%20L408%200%22/%3E%3Ccircle%20cx%3D%22192%22%20cy%3D%2224%22%20r%3D%223%22/%3E%3Ccircle%20cx%3D%22408%22%20cy%3D%220%22%20r%3D%223%22/%3E%3Cpath%20d%3D%22M288%20456%20L432%20480%20L480%20480%20L480%20480%22/%3E%3Ccircle%20cx%3D%22288%22%20cy%3D%22456%22%20r%3D%223%22/%3E%3Ccircle%20cx%3D%22480%22%20cy%3D%22480%22%20r%3D%223%22/%3E%3Cpath%20d%3D%22M312%20312%20L432%20192%20L480%20312%22/%3E%3Ccircle%20cx%3D%22312%22%20cy%3D%22312%22%20r%3D%223%22/%3E%3Ccircle%20cx%3D%22480%22%20cy%3D%22312%22%20r%3D%223%22/%3E%3Cpath%20d%3D%22M168%2072%20L168%20144%20L264%20144%20L312%2096%20L360%2096%20L432%2024%22/%3E%3Ccircle%20cx%3D%22168%22%20cy%3D%2272%22%20r%3D%223%22/%3E%3Ccircle%20cx%3D%22432%22%20cy%3D%2224%22%20r%3D%223%22/%3E%3Cpath%20d%3D%22M96%20288%20L168%20288%20L288%20168%22/%3E%3Ccircle%20cx%3D%2296%22%20cy%3D%22288%22%20r%3D%223%22/%3E%3Ccircle%20cx%3D%22288%22%20cy%3D%22168%22%20r%3D%223%22/%3E%3Cpath%20d%3D%22M216%20288%20L264%20336%20L384%20336%20L480%20456%20L480%20480%20L480%20480%22/%3E%3Ccircle%20cx%3D%22216%22%20cy%3D%22288%22%20r%3D%223%22/%3E%3Ccircle%20cx%3D%22480%22%20cy%3D%22480%22%20r%3D%223%22/%3E%3Cpath%20d%3D%22M264%20216%20L408%2072%20L480%2072%20L480%200%22/%3E%3Ccircle%20cx%3D%22264%22%20cy%3D%22216%22%20r%3D%223%22/%3E%3Ccircle%20cx%3D%22480%22%20cy%3D%220%22%20r%3D%223%22/%3E%3Cpath%20d%3D%22M432%2024%20L480%20120%20L480%2024%22/%3E%3Ccircle%20cx%3D%22432%22%20cy%3D%2224%22%20r%3D%223%22/%3E%3Ccircle%20cx%3D%22480%22%20cy%3D%2224%22%20r%3D%223%22/%3E%3Cpath%20d%3D%22M288%20192%20L432%20336%20L480%20336%20L480%20408%22/%3E%3Ccircle%20cx%3D%22288%22%20cy%3D%22192%22%20r%3D%223%22/%3E%3Ccircle%20cx%3D%22480%22%20cy%3D%22408%22%20r%3D%223%22/%3E%3Cpath%20d%3D%22M408%20384%20L456%20432%20L456%20480%22/%3E%3Ccircle%20cx%3D%22408%22%20cy%3D%22384%22%20r%3D%223%22/%3E%3Ccircle%20cx%3D%22456%22%20cy%3D%22480%22%20r%3D%223%22/%3E%3Cpath%20d%3D%22M168%20288%20L264%20192%20L336%20192%20L336%20264%20L408%20336%22/%3E%3Ccircle%20cx%3D%22168%22%20cy%3D%22288%22%20r%3D%223%22/%3E%3Ccircle%20cx%3D%22408%22%20cy%3D%22336%22%20r%3D%223%22/%3E%3Cpath%20d%3D%22M168%20384%20L264%20384%20L312%20336%20L360%20384%20L360%20456%20L432%20480%22/%3E%3Ccircle%20cx%3D%22168%22%20cy%3D%22384%22%20r%3D%223%22/%3E%3Ccircle%20cx%3D%22432%22%20cy%3D%22480%22%20r%3D%223%22/%3E%3Cpath%20d%3D%22M264%2072%20L384%200%20L432%200%20L480%200%20L480%200%20L480%200%22/%3E%3Ccircle%20cx%3D%22264%22%20cy%3D%2272%22%20r%3D%223%22/%3E%3Ccircle%20cx%3D%22480%22%20cy%3D%220%22%20r%3D%223%22/%3E%3C/g%3E%3C/svg%3E") 0 0/480px 480px,
  linear-gradient(rgba(61,255,95,.035) 1px, transparent 1px) 0 0/44px 44px,
  linear-gradient(90deg, rgba(61,255,95,.035) 1px, transparent 1px) 0 0/44px 44px,
  #010703; }
.stApp::after { content:""; position:fixed; inset:5px; border:1px solid rgba(61,255,95,.50); border-radius:10px; box-shadow:0 0 20px rgba(61,255,95,.28), inset 0 0 26px rgba(61,255,95,.10); pointer-events:none; z-index:40; }
.stApp, .stApp p, .stApp label, .stApp button, .stApp input, .stApp textarea, .stApp [data-testid="stMarkdownContainer"], .stApp [data-testid="stMetricValue"], .stApp [data-testid="stCaptionContainer"] { font-family:'Rajdhani', 'Segoe UI', sans-serif; }
.stApp label p, .stApp [data-testid="stWidgetLabel"] p { color:#dcefe1; }
#MainMenu, footer { visibility:hidden; }
header[data-testid="stHeader"] { background:transparent; }
[data-testid="stAppDeployButton"], [data-testid="stMainMenu"], [data-testid="stStatusWidget"] { display:none; }
/* Streamlit greys out the page while a refresh is still running; with a 3 s auto-refresh that looks like flicker */
[data-stale="true"], .stale-element, [data-testid="stAppViewBlockContainer"] .element-container { opacity:1 !important; transition:none !important; }
[data-testid="stExpandSidebarButton"] { opacity:.5; }
.block-container { padding:12px 22px 8px; max-width:1700px; }
[data-testid="stVerticalBlock"] { gap:.45rem; }
.stTabs [data-baseweb="tab-panel"], .stTabs [role="tabpanel"] { padding-top:.3rem; }
.stTabs { margin-top:8px; }

.pw { display:flex; min-width:0; filter:drop-shadow(0 0 7px rgba(61,255,95,.30)); }
.panel, .card { --c:14px; --c2:13.4px; flex:1; min-width:0; padding:1px; background:linear-gradient(135deg, rgba(61,255,95,.80), rgba(61,255,95,.30) 42%, rgba(61,255,95,.60)); clip-path:polygon(var(--c) 0, 100% 0, 100% calc(100% - var(--c)), calc(100% - var(--c)) 100%, 0 100%, 0 var(--c)); }
.panel > .in, .card > .in { height:100%; box-sizing:border-box; clip-path:polygon(var(--c2) 0, 100% 0, 100% calc(100% - var(--c2)), calc(100% - var(--c2)) 100%, 0 100%, 0 var(--c2)); background:linear-gradient(180deg, rgba(5,32,15,.93), rgba(2,14,7,.95)); }
.panel > .in { display:flex; flex-direction:column; padding:8px 14px 10px; }
.panel h4, .sec { margin:0 0 8px; padding:0; font-weight:700; font-size:17px; letter-spacing:.04em; color:var(--neon); text-shadow:0 0 8px rgba(61,255,95,.55); }
.sec { margin-top:12px; }

.hdr { display:flex; align-items:center; justify-content:space-between; gap:18px; }
.hdrp { --c:24px; --c2:23.4px; }
.hdrp > .in { padding:5px 20px 5px 16px; }
.hdr .brand { display:flex; align-items:center; gap:16px; min-width:0; }
/* animated logo and globe */
.hdr svg.logo.alogo { height:64px; overflow:visible; filter:drop-shadow(0 0 9px rgba(61,255,95,.75)); }
.alogo .ks-sweep { animation:ks-sweep 4.5s linear infinite; filter:drop-shadow(0 0 3px #b6ffc4); }
.alogo .ks-scan { animation:ks-scan 3.6s ease-in-out infinite; }
@keyframes ks-glow { 0%,100% { filter:drop-shadow(0 0 6px rgba(61,255,95,.55)); } 50% { filter:drop-shadow(0 0 14px rgba(61,255,95,.95)); } }
@keyframes ks-sweep { to { stroke-dashoffset:-200; } }
@keyframes ks-scan { 0% { transform:translateY(0); opacity:0; } 15% { opacity:1; } 85% { opacity:1; } 100% { transform:translateY(86px); opacity:0; } }
.brandp > .in { position:relative; overflow:hidden; }
.brandp .aglobe { position:absolute; left:10px; bottom:0; height:92%; width:auto; filter:drop-shadow(0 0 6px rgba(61,255,95,.55)); }
.aglobe .gm { transform-box:fill-box; transform-origin:center; animation:ks-mer 12s linear infinite; }
.aglobe .gn { animation:ks-node 7s ease-in-out infinite alternate; }
@keyframes ks-mer { 0% { transform:scaleX(0); } 12.5% { transform:scaleX(.383); } 25% { transform:scaleX(.707); } 37.5% { transform:scaleX(.924); }
  50% { transform:scaleX(1); } 62.5% { transform:scaleX(.924); } 75% { transform:scaleX(.707); } 87.5% { transform:scaleX(.383); } 100% { transform:scaleX(0); } }
@keyframes ks-node { from { transform:translateX(calc(-1 * var(--rx))); } to { transform:translateX(var(--rx)); } }
@media (prefers-reduced-motion: reduce) { .alogo, .alogo *, .aglobe * { animation:none !important; } }
/* GPU saving: decorative animations pause while nobody uses the dashboard (html.ks-idle, set by the start script) */
html.ks-idle .alogo, html.ks-idle .alogo *, html.ks-idle .aglobe * { animation-play-state:paused !important; }
.hdr img.logo, .hdr svg.logo { height:58px; width:auto; flex:none; filter:drop-shadow(0 0 8px rgba(61,255,95,.6)); }
.hdr h1 { margin:0; padding:0; font-family:'Orbitron', sans-serif; font-weight:800; font-size:clamp(22px, 3vw, 42px); letter-spacing:.05em; line-height:1.05; color:var(--neon); text-shadow:0 0 14px rgba(61,255,95,.65); }
.hdr .subt { margin-top:6px; font-weight:600; font-size:clamp(11px, 1.2vw, 16px); letter-spacing:.34em; color:#d3ecd9; }
.pill { display:flex; align-items:center; gap:12px; padding:9px 22px; border:1px solid var(--line); border-radius:30px; background:rgba(2,18,8,.8); font-weight:600; font-size:18px; white-space:nowrap; }
.pill .sep { color:var(--mute); }
.bars { display:flex; align-items:flex-end; gap:3px; height:28px; margin-left:6px; }
.bars i { width:6px; background:var(--neon); box-shadow:0 0 6px rgba(61,255,95,.7); }
.led { display:inline-block; width:11px; height:11px; border-radius:50%; background:var(--neon); box-shadow:0 0 9px var(--neon); flex:none; }
.led.warn { background:#ffb020; box-shadow:0 0 9px #ffb020; }
.led.bad { background:#ff4f4f; box-shadow:0 0 9px #ff4f4f; }

.stTabs [role="tablist"], .stTabs [data-baseweb="tab-list"] { gap:6px; border-bottom:1px solid var(--line); background:transparent; }
.stTabs .react-aria-SelectionIndicator, .stTabs [data-baseweb="tab-highlight"], .stTabs [data-baseweb="tab-border"] { display:none !important; }
.stTabs [role="tab"] { display:flex; align-items:center; gap:10px; height:auto; padding:7px 44px 7px 18px; background:rgba(2,18,8,.85); border:1px solid rgba(61,255,95,.22); border-bottom:none; border-radius:6px 6px 0 0; clip-path:polygon(0 0, calc(100% - 22px) 0, 100% 100%, 0 100%); opacity:1; }
.stTabs [role="tab"]::before { content:""; width:28px; height:28px; flex:none; background:var(--icon, none) center/contain no-repeat; }
.stTabs [role="tab"] p { font-weight:700; font-size:17px; letter-spacing:.05em; color:#9fdcae; margin:0; }
.stTabs [role="tab"][aria-selected="true"] { background:linear-gradient(180deg, rgba(61,255,95,.30), rgba(61,255,95,.05)); border-color:var(--neon); }
.stTabs [role="tab"][aria-selected="true"] p { color:#fff; text-shadow:0 0 8px rgba(61,255,95,.7); }

.layout { display:grid; grid-template-columns:minmax(0,3fr) minmax(0,2fr); gap:9px; margin-top:6px; }
.cards { display:grid; grid-template-columns:repeat(4, minmax(0,1fr)); gap:9px; flex:1; align-items:stretch; }
.cards.n2 { grid-template-columns:repeat(2, minmax(0,1fr)); }
.cards.n3 { grid-template-columns:repeat(3, minmax(0,1fr)); }
.cards.n5 { grid-template-columns:repeat(5, minmax(0,1fr)); }
.cw { display:flex; min-width:0; filter:drop-shadow(0 0 5px rgba(61,255,95,.22)); }
.card { --c:9px; --c2:8.4px; }
.card > .in { display:flex; align-items:center; gap:10px; padding:9px 10px 9px 14px; box-shadow:inset 3px 0 0 var(--neon); }
.cards.vert .card > .in { flex-direction:column; align-items:flex-start; gap:4px; }
.card .ico { flex:none; display:flex; align-items:center; }
.card .ic { width:36px; height:36px; display:block; object-fit:contain; }
.card svg.ic { width:34px; height:34px; color:var(--neon); filter:drop-shadow(0 0 5px rgba(61,255,95,.6)); }
.stat svg.ic { width:34px; height:34px; flex:none; color:var(--neon); filter:drop-shadow(0 0 5px rgba(61,255,95,.6)); }
.stTabs [role="tab"]::before { filter:drop-shadow(0 0 4px rgba(61,255,95,.6)); }
/* KERYX globe box: docked in the bottom-right desktop corner, just above the taskbar, on every tab */
.brandrow { position:fixed; right:16px; bottom:72px; z-index:50; width:min(460px, calc(100vw - 32px)); pointer-events:none; }
.brandrow > .pw { width:100%; filter:none; }
.brandrow .panel { margin:0; background:rgba(2,16,7,.92); box-shadow:0 0 22px rgba(61,255,95,.18), 0 10px 30px rgba(0,0,0,.6); }
.foot.f2 { grid-template-columns:minmax(0,1fr) minmax(0,1.1fr); }
.card .cbody { min-width:0; }
.card .lbl, .cur .lbl { font-weight:600; font-size:14px; letter-spacing:.07em; color:#dcefe1; }
.card .val, .cur .val { word-break:normal; overflow-wrap:normal; font-weight:700; font-size:clamp(16px, 1.3vw, 26px); line-height:1.1; color:var(--neon); text-shadow:0 0 9px rgba(61,255,95,.45); }
.card .val .u { font-size:.6em; letter-spacing:.04em; white-space:nowrap; }
.card .sub { margin-top:1px; font-size:15px; color:#b9d6c0; }

.netwrap { display:flex; gap:12px; align-items:stretch; flex:1; }
.chartbox { position:relative; flex:1; min-width:0; }
.legend { display:flex; flex-wrap:wrap; gap:14px; justify-content:flex-end; font-size:14px; color:#dcefe1; }
.legend .dot { display:inline-block; width:10px; height:10px; border-radius:50%; margin-right:6px; }
.cur { align-self:center; padding:8px 16px; text-align:center; border:1px solid var(--line); border-radius:4px; background:rgba(2,20,9,.7); }
svg.chart { width:100%; height:auto; display:block; }
svg.chart .grid { stroke:rgba(61,255,95,.16); stroke-width:1; }
svg.chart text { fill:#cfe9d6; font-size:11px; font-family:'Rajdhani', sans-serif; }

table.tbl { width:100%; border-collapse:collapse; border:none; font-size:16px; }
table.tbl tr { border:none; background:transparent; }
table.tbl td { padding:2px 8px; color:#e6f5ea; white-space:nowrap; border:none; border-bottom:1px solid rgba(61,255,95,.12); background:transparent; }
table.tbl td.r { text-align:right; }
table.tbl th { text-align:left; padding:5px 8px; font-weight:600; color:#8fb59a; white-space:nowrap; border:none; border-bottom:1px solid var(--line); background:transparent; }
.tblwrap { overflow-x:auto; margin:6px 0 4px; padding:6px 10px; border:1px solid var(--line); border-radius:6px; background:rgba(2,20,9,.72); }
table.tbl td.t { font-weight:700; }
table.tbl tr.me td { background:rgba(61,255,95,.18); color:#fff; }
table.tbl tr.me td:first-child { box-shadow:inset 3px 0 0 var(--neon); }

.foot { display:grid; grid-template-columns:minmax(0,1.15fr) minmax(0,1.25fr) minmax(0,.9fr); gap:10px; margin-top:10px; }
.stats { display:flex; flex-wrap:wrap; gap:22px; align-items:center; }
.stat { display:flex; align-items:center; gap:10px; font-size:15px; line-height:1.2; }
.stat b { color:var(--neon); font-weight:700; }
.stat.bad b { color:#ff6b6b; }
.stat.warn b { color:#ffb020; }
.stat img.ic, .earn img.ic { width:34px; height:34px; object-fit:contain; flex:none; }
.earn { display:flex; flex-wrap:wrap; gap:26px; align-items:center; }
.earn .e { display:flex; align-items:center; gap:12px; font-size:16px; line-height:1.3; }
.earn svg.ic { width:34px; height:34px; flex:none; color:var(--neon); filter:drop-shadow(0 0 5px rgba(61,255,95,.6)); }
.brandp > .in { background-repeat:no-repeat; background-position:left center, 0 0; background-size:auto 135%, cover; }
.brandbox { display:flex; align-items:center; justify-content:flex-end; flex:1; text-align:right; min-height:54px; }
.brandbox .n { font-family:'Orbitron', sans-serif; font-size:24px; color:var(--neon); text-shadow:0 0 10px rgba(61,255,95,.6); }
.brandbox .t { font-size:12px; letter-spacing:.12em; color:#8cf0a1; font-weight:700; line-height:1.3; }

.update { margin:0 0 10px; padding:12px 16px; border:1px solid var(--neon); border-left:4px solid var(--neon); border-radius:6px; background:rgba(61,255,95,.10); box-shadow:0 0 16px rgba(61,255,95,.18); font-size:16px; }
.alert { margin:0 0 10px; padding:12px 16px; border:1px solid #ff4f86; border-left:4px solid #ff4f86; border-radius:6px; background:rgba(255,79,134,.10); box-shadow:0 0 16px rgba(255,79,134,.2); font-size:16px; }
.alert h4 { margin:0 0 6px; padding:0; font-size:17px; letter-spacing:.04em; color:#ff4f86; }
.nodeline { margin-top:6px; font-size:12.5px; color:#8fb59a; letter-spacing:.03em; }
.update h4 { margin:0 0 6px; padding:0; font-size:17px; letter-spacing:.04em; color:var(--neon); }
.update a { margin-left:10px; padding:2px 10px; border-radius:3px; background:var(--neon); color:#010703 !important; font-weight:700; font-size:13px; text-decoration:none; }
.bar { height:10px; margin-top:10px; border:1px solid var(--line); border-radius:6px; background:rgba(2,20,9,.8); overflow:hidden; }
.bar i { display:block; height:100%; background:linear-gradient(90deg, #1fae3f, var(--neon)); box-shadow:0 0 10px rgba(61,255,95,.6); }
.srow { display:flex; align-items:flex-start; gap:10px; padding:5px 0; font-size:16px; color:#dcefe1; }
.srow .led { margin-top:5px; }
div[data-testid="stMetric"] { padding:10px 14px; border:1px solid rgba(61,255,95,.28); border-radius:6px; background:rgba(2,20,9,.72); box-shadow:inset 3px 0 0 var(--neon); }
div[data-testid="stMetricLabel"] p { color:#dcefe1; letter-spacing:.06em; font-weight:600; }
div[data-testid="stMetricValue"] { color:var(--neon); font-weight:700; text-shadow:0 0 8px rgba(61,255,95,.4); }
@media (max-width:1050px) { .layout, .foot { grid-template-columns:minmax(0,1fr); } .cards, .cards.n3, .cards.n5 { grid-template-columns:repeat(2, minmax(0,1fr)); } .hdr { flex-wrap:wrap; } .brandbox { justify-content:flex-start; } }
@media (max-width:620px) { .cards, .cards.n3, .cards.n5 { grid-template-columns:minmax(0,1fr); } .netwrap { flex-direction:column; } }

/* ---- OS look: taskbar at the bottom (tabs), tray with clock, window title bars on panels ---- */
.block-container { padding-bottom:200px; }
.stTabs { margin-top:2px; }
.stTabs [role="tablist"], .stTabs [data-baseweb="tab-list"] { position:fixed; left:0; right:0; bottom:0; z-index:999; gap:8px; height:62px; box-sizing:border-box; align-items:center; padding:0 300px 0 84px; border-bottom:none; border-top:1px solid var(--neon); background:linear-gradient(180deg, rgba(4,26,12,.97), rgba(1,9,4,.99)); box-shadow:0 -8px 32px rgba(61,255,95,.16); overflow-x:auto; }
.stTabs [role="tablist"]::before { content:""; position:fixed; left:18px; bottom:9px; width:44px; height:44px; border-radius:12px; border:1px solid rgba(61,255,95,.55); background:rgba(61,255,95,.10) var(--logo, none) center/72% no-repeat; box-shadow:0 0 14px rgba(61,255,95,.35); }
.stTabs [role="tab"] { position:relative; clip-path:none; border-radius:10px; border:1px solid transparent; padding:6px 18px 6px 12px; background:transparent; height:46px; }
.stTabs [role="tab"]::before { width:26px; height:26px; }
.stTabs [role="tab"] p { font-size:16px; }
.stTabs [role="tab"]:hover { background:rgba(61,255,95,.08); border-color:rgba(61,255,95,.25); }
.stTabs [role="tab"][aria-selected="true"] { background:linear-gradient(180deg, rgba(61,255,95,.22), rgba(61,255,95,.06)); border-color:rgba(61,255,95,.6); box-shadow:0 0 14px rgba(61,255,95,.25); }
.stTabs [role="tab"][aria-selected="true"]::after { content:""; position:absolute; left:22%; right:22%; bottom:-1px; height:3px; border-radius:3px; background:var(--neon); box-shadow:0 0 8px var(--neon); }
.tray { position:fixed; right:18px; bottom:9px; z-index:1000; height:44px; box-sizing:border-box; display:flex; align-items:center; gap:12px; padding:0 16px; border:1px solid rgba(61,255,95,.40); border-radius:12px; background:rgba(2,16,7,.92); font-weight:700; font-size:15px; letter-spacing:.04em; color:#d3ecd9; white-space:nowrap; }
.tray .led { width:9px; height:9px; }
.tray .d { color:var(--mute); font-weight:600; }
.panel h4 { display:flex; align-items:center; padding-bottom:7px; margin:0 0 10px; border-bottom:1px solid rgba(61,255,95,.20); }
.panel h4::after { content:""; margin-left:auto; flex:none; width:46px; height:10px; opacity:.9;
  background:radial-gradient(circle at 5px 5px, #ff4f86 4px, transparent 4.6px), radial-gradient(circle at 23px 5px, #ffc247 4px, transparent 4.6px), radial-gradient(circle at 41px 5px, #3dff5f 4px, transparent 4.6px); }
/* ---- Start menu: the sidebar opens as a panel above the start button ---- */
#ks-start { position:fixed; left:18px; bottom:9px; z-index:1002; width:44px; height:44px; padding:0; cursor:pointer; border-radius:12px;
  border:1px solid rgba(61,255,95,.55); background:rgba(61,255,95,.10) var(--logo, none) center/72% no-repeat;
  box-shadow:0 0 14px rgba(61,255,95,.35); transition:background-color .15s, box-shadow .15s, transform .1s; }
#ks-start:hover { background-color:rgba(61,255,95,.22); box-shadow:0 0 20px rgba(61,255,95,.6); }
#ks-start:active { transform:scale(.94); }
body:has([data-testid="stSidebar"][data-collapsed="false"]) #ks-start { background-color:rgba(61,255,95,.28); border-color:var(--neon); box-shadow:0 0 22px rgba(61,255,95,.7); }
.stTabs [role="tablist"]::before { display:none; }
@media (min-width:821px) {
  section[data-testid="stSidebar"] { position:fixed !important; left:12px !important; top:auto !important; bottom:70px !important; z-index:1001;
    width:390px !important; min-width:390px !important; max-width:390px !important; height:min(78vh, 820px) !important;
    border:1px solid var(--neon); border-radius:14px; overflow:hidden; background:linear-gradient(180deg, rgba(5,32,15,.98), rgba(1,10,4,.99));
    box-shadow:0 0 34px rgba(61,255,95,.30), 0 18px 50px rgba(0,0,0,.6); transform-origin:bottom left; transition:opacity .16s ease, transform .16s ease !important; }
  section[data-testid="stSidebar"][data-collapsed="true"] { opacity:0; transform:translateY(14px) scale(.97) !important; pointer-events:none; }
  section[data-testid="stSidebar"] > div { width:100% !important; }
  [data-testid="stSidebarHeader"], [data-testid="stExpandSidebarButton"], [data-testid="stSidebarCollapsedControl"],
  [data-testid="stSidebarCollapseButton"], [data-testid="stSidebarResizeHandle"], section[data-testid="stSidebar"] [data-testid="stSidebarUserContent"] ~ div:empty { display:none !important; }
  [data-testid="stSidebarContent"] { padding-bottom:12px; background:linear-gradient(180deg, #05200f, #010a04) !important; }
  section[data-testid="stSidebar"] > div:first-child { background:#03150a !important; }
  [data-testid="stSidebarContent"]::before { content:"// START"; display:block; padding:14px 18px 8px; font-family:'Orbitron', sans-serif; font-size:14px;
    letter-spacing:.18em; color:var(--neon); text-shadow:0 0 8px rgba(61,255,95,.6); border-bottom:1px solid rgba(61,255,95,.25); }
}
[data-testid="stElementContainer"]:has(iframe[height="0"]), .element-container:has(iframe[height="0"]) { display:none; }
@media (max-width:820px) { .brandrow { position:static; width:100%; margin-top:12px; pointer-events:auto; } .block-container { padding-bottom:96px; } #ks-start { display:none; } [data-testid="stSidebarContent"] { padding-bottom:84px; } }
@media (max-width:1600px) { .stTabs [role="tablist"], .stTabs [data-baseweb="tab-list"] { gap:4px; padding-right:220px; } .stTabs [role="tab"] { padding:6px 12px 6px 9px; gap:7px; } .stTabs [role="tab"]::before { width:22px; height:22px; } .stTabs [role="tab"] p { font-size:14px; } .tray .d { display:none; } }
@media (max-width:1300px) { .stTabs [role="tab"]:not([aria-selected="true"]) p { display:none; } }
@media (max-width:820px) { .stTabs [role="tablist"], .stTabs [data-baseweb="tab-list"] { padding:0 10px 0 10px; } .stTabs [role="tablist"]::before, .tray { display:none; } .stTabs [role="tab"] p { font-size:13px; } }

/* ---- Start-up like a PC: boot (KERYX NODE OS) -> lock screen -> sign-in -> desktop. Once per browser session ---- */
#ks-boot { position:fixed; inset:0; z-index:100000; overflow:hidden; cursor:pointer; color:#eafff0; font-family:'Rajdhani', sans-serif;
  background:#000; transition:opacity .7s ease, background .9s ease; }
#ks-boot::before { content:""; position:absolute; inset:-40px; opacity:0; transition:opacity 1s ease; filter:blur(18px);
  background:radial-gradient(ellipse at 70% 80%, rgba(61,255,95,.35), transparent 55%), radial-gradient(ellipse at 20% 20%, rgba(45,182,255,.18), transparent 50%),
  linear-gradient(160deg, #04260f, #010a04 60%, #021a0b); }
#ks-boot.wall::before { opacity:1; }
#ks-boot.out { opacity:0; pointer-events:none; }
#ks-boot .ph { position:absolute; inset:0; display:flex; flex-direction:column; align-items:center; justify-content:center; opacity:0; visibility:hidden;
  transition:opacity .6s ease, transform .7s cubic-bezier(.2,.8,.2,1), visibility 0s linear .7s; }
#ks-boot.p-boot .ph.boot, #ks-boot.p-lock .ph.lock, #ks-boot.p-login .ph.login, #ks-boot.p-wel .ph.login { opacity:1; visibility:visible; transition:opacity .6s ease, transform .7s cubic-bezier(.2,.8,.2,1); }
/* boot */
#ks-boot .boot svg { width:110px; height:auto; overflow:visible; filter:drop-shadow(0 0 14px rgba(61,255,95,.7)); }
#ks-boot .boot .os { margin-top:22px; font-family:'Orbitron', sans-serif; font-weight:800; font-size:clamp(22px, 3vw, 34px); letter-spacing:.28em; color:#3dff5f;
  text-shadow:0 0 12px rgba(61,255,95,.6); padding-left:.28em; }
#ks-boot .spin { position:absolute; bottom:16%; width:40px; height:40px; }
#ks-boot .spin i { position:absolute; inset:0; animation:ksb-orbit 2.2s cubic-bezier(.5,.15,.5,.85) infinite; }
#ks-boot .spin i::after { content:""; position:absolute; left:50%; top:0; width:5px; height:5px; margin-left:-2.5px; border-radius:50%; background:#eafff0; box-shadow:0 0 6px #3dff5f; }
#ks-boot .spin i:nth-child(2) { animation-delay:.12s; } #ks-boot .spin i:nth-child(3) { animation-delay:.24s; }
#ks-boot .spin i:nth-child(4) { animation-delay:.36s; } #ks-boot .spin i:nth-child(5) { animation-delay:.48s; }
#ks-boot .spin.sm { position:relative; bottom:auto; width:26px; height:26px; flex:none; } #ks-boot .spin.sm i::after { width:4px; height:4px; }
@keyframes ksb-orbit { 0% { transform:rotate(0); opacity:0; } 8% { opacity:1; } 70% { opacity:1; } 80%,100% { transform:rotate(720deg); opacity:0; } }
/* lock screen */
#ks-boot .lock { justify-content:flex-start; padding-top:11vh; text-shadow:0 2px 18px rgba(0,0,0,.6); }
#ks-boot.p-login .ph.lock, #ks-boot.p-wel .ph.lock { transform:translateY(-100%); }
#ks-boot .lock .clk { font-size:clamp(70px, 10vw, 128px); font-weight:600; line-height:1; letter-spacing:.02em; }
#ks-boot .lock .dt { margin-top:8px; font-size:clamp(18px, 1.8vw, 24px); font-weight:500; color:#cfeedd; }
#ks-boot .lock .st { position:absolute; bottom:28px; right:32px; display:flex; gap:16px; align-items:center; font-size:14px; color:#cfeedd; }
#ks-boot .lock .st b { width:8px; height:8px; border-radius:50%; background:#3dff5f; box-shadow:0 0 8px #3dff5f; display:inline-block; margin-right:6px; }
/* sign-in */
#ks-boot .login { gap:14px; }
#ks-boot .login .av { width:150px; height:150px; border-radius:50%; display:flex; align-items:center; justify-content:center;
  background:radial-gradient(circle at 50% 35%, rgba(61,255,95,.25), rgba(2,18,8,.9)); border:2px solid rgba(61,255,95,.6); box-shadow:0 0 30px rgba(61,255,95,.3); }
#ks-boot .login .av svg { width:74px; height:auto; overflow:visible; }
#ks-boot .login .nm { font-size:28px; font-weight:600; margin-top:4px; }
#ks-boot .login .fld { width:min(300px, 80vw); height:38px; box-sizing:border-box; display:flex; align-items:center; padding:0 12px; border-radius:6px;
  background:rgba(255,255,255,.08); border:1px solid rgba(255,255,255,.22); border-bottom:2px solid rgba(61,255,95,.7); font-size:16px; letter-spacing:.04em; }
#ks-boot .login .fld .ph2 { color:rgba(234,255,240,.45); }
#ks-boot .login .fld .v:not(:empty) + .ph2 { display:none; }
#ks-boot .login .fld.p .v { letter-spacing:.3em; font-size:18px; }
#ks-boot .login .fld .c { width:1px; height:18px; background:#eafff0; margin-left:2px; opacity:0; }
#ks-boot .login .fld.on .c { animation:ksb-caret 1s steps(1) infinite; }
@keyframes ksb-caret { 50% { opacity:1; } }
#ks-boot .login .btn { width:min(300px, 80vw); height:38px; display:flex; align-items:center; justify-content:center; border-radius:6px; font-weight:700; letter-spacing:.08em;
  background:rgba(61,255,95,.18); border:1px solid rgba(61,255,95,.6); color:#eafff0; transition:background .15s, transform .15s; }
#ks-boot .login .btn.press { background:#3dff5f; color:#02140a; transform:scale(.97); }
#ks-boot .login .wel { display:none; align-items:center; gap:12px; font-size:22px; font-weight:600; margin-top:4px; }
#ks-boot.p-wel .login .fld, #ks-boot.p-wel .login .btn { display:none; }
#ks-boot.p-wel .login .wel { display:flex; }
#ks-boot .ver { position:absolute; bottom:18px; left:24px; font-size:12px; letter-spacing:.14em; color:rgba(207,238,221,.5); }
#ks-boot .skip { position:absolute; top:16px; right:22px; font-size:12px; letter-spacing:.12em; color:rgba(207,238,221,.45); }
@media (prefers-reduced-motion: reduce) { #ks-boot .spin i { animation-duration:4s; } }
</style>"""

# Start button: a real button in the taskbar that opens / closes the sidebar as a start menu.
# The script is copied into the page itself (not the component frame), so it keeps working when Streamlit redraws.
_START_JS = r"""
(function () {
  const d = document;
  // Browser translation (e.g. Edge/Chrome "translate this page") rewrites text nodes and breaks React updates
  // ("removeChild ... is not a child of this node"). The dashboard is in English on purpose: tell browsers not to translate.
  d.documentElement.setAttribute('translate', 'no');
  d.documentElement.classList.add('notranslate');
  if (!d.querySelector('meta[name="google"][content="notranslate"]')) {
    const m = d.createElement('meta'); m.name = 'google'; m.content = 'notranslate'; d.head.appendChild(m);
  }
  if (!window.__ksIdle) {   // pause decorative animations after 20 s without mouse/keyboard, or while the window is hidden
    window.__ksIdle = 1;
    const root = d.documentElement; let t = 0;
    const idle = () => root.classList.add('ks-idle');
    const wake = () => { root.classList.remove('ks-idle'); clearTimeout(t); t = setTimeout(idle, 20000); };
    ['mousemove', 'mousedown', 'keydown', 'wheel', 'touchstart'].forEach((ev) => d.addEventListener(ev, wake, { passive: true, capture: true }));
    d.addEventListener('visibilitychange', () => (d.hidden ? idle() : wake()));
    wake();
  }
  if (d.getElementById('ks-start')) return;
  const b = d.createElement('button');
  b.id = 'ks-start'; b.type = 'button'; b.title = 'Start menu (settings)'; b.setAttribute('aria-label', 'Start menu');
  d.body.appendChild(b);
  const bar = () => d.querySelector('section[data-testid="stSidebar"]');
  const isOpen = () => { const s = bar(); if (!s) return false;
    const c = s.getAttribute('data-collapsed'); if (c !== null) return c === 'false';
    return s.getBoundingClientRect().width > 60 && getComputedStyle(s).opacity !== '0'; };
  const pick = (sel) => { for (const q of sel) { const e = d.querySelector(q); if (e) return e.tagName === 'BUTTON' ? e : (e.querySelector('button') || e); } return null; };
  const toggle = () => { const t = isOpen()
      ? pick(['[data-testid="stSidebarCollapseButton"]', '[data-testid="stSidebarHeader"] button'])
      : pick(['[data-testid="stExpandSidebarButton"]', '[data-testid="stSidebarCollapsedControl"]']);
    if (t) t.click(); };
  b.addEventListener('click', (e) => { e.stopPropagation(); toggle(); });
  d.addEventListener('keydown', (e) => { if (e.key === 'Escape' && isOpen()) toggle(); });
  d.addEventListener('mousedown', (e) => {
    if (!isOpen() || window.innerWidth <= 820) return;
    const s = bar(); const t = e.target;
    if ((s && s.contains(t)) || b.contains(t) || (t.closest && t.closest('[data-baseweb="popover"], [role="listbox"], [role="dialog"], [data-baseweb="tooltip"]'))) return;
    toggle();
  }, true);
})();
"""
_BOOT_JS = r"""
(function () {
  const d = document;
  let seen = false; try { seen = sessionStorage.getItem('ks-booted') === '1'; sessionStorage.setItem('ks-booted', '1'); } catch (e) {}
  if (seen || d.getElementById('ks-boot')) return;
  const B = __BOOT__;
  const o = d.createElement('div'); o.id = 'ks-boot'; o.className = 'p-boot'; o.setAttribute('aria-hidden', 'true');
  o.innerHTML = B.html;
  d.body.appendChild(o);
  const q = (s) => o.querySelector(s);
  const now = new Date();
  try {
    q('.clk').textContent = now.toLocaleTimeString(B.loc, { hour: '2-digit', minute: '2-digit' });
    q('.dt').textContent = now.toLocaleDateString(B.loc, { weekday: 'long', day: 'numeric', month: 'long' });
  } catch (e) {}
  const k = (window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches) ? 0.35 : 1;
  const timers = [], at = (ms, f) => timers.push(setTimeout(f, ms * k));
  let done = false;
  const close = () => { if (done) return; done = true; timers.forEach(clearTimeout); o.classList.add('out'); setTimeout(() => o.remove(), 800); };
  const phase = (p) => { o.className = o.className.replace(/p-\w+/, 'p-' + p); };
  at(2600, () => { o.classList.add('wall'); phase('lock'); });
  at(4000, () => { phase('login'); q('.fld.u').classList.add('on'); });
  [...B.user].forEach((ch, i) => at(4500 + i * 130, () => { q('.fld.u .v').textContent += ch; }));
  const tp = 4500 + B.user.length * 130 + 250;
  at(tp, () => { q('.fld.u').classList.remove('on'); q('.fld.p').classList.add('on'); });
  Array.from({ length: 8 }).forEach((_, i) => at(tp + 150 + i * 70, () => { q('.fld.p .v').textContent += '\u2022'; }));
  const tb = tp + 150 + 8 * 70 + 300;
  at(tb, () => { q('.fld.p').classList.remove('on'); q('.btn').classList.add('press'); });
  at(tb + 250, () => phase('wel'));
  at(tb + 1700, close);
  o.addEventListener('click', close);
  d.addEventListener('keydown', close, { once: true });
})();
"""


def _boot_js() -> str:
    logo = ANIM_LOGO.replace('class="logo alogo"', 'class="alogo"').replace('<title>psst… some URLs have secrets</title>', '')
    spin = '<div class="spin">' + '<i></i>' * 5 + '</div>'
    html = (
        f'<div class="ph boot">{logo}<div class="os">KERYX NODE OS</div>{spin}</div>'
        '<div class="ph lock"><div class="clk"></div><div class="dt"></div>'
        f'<div class="st"><span><b></b>{esc(T("Node online"))}</span></div></div>'
        f'<div class="ph login"><div class="av">{logo}</div><div class="nm">user</div>'
        f'<div class="fld u"><span class="v"></span><span class="ph2">{esc(T("User name"))}</span><span class="c"></span></div>'
        f'<div class="fld p"><span class="v"></span><span class="ph2">{esc(T("Password"))}</span><span class="c"></span></div>'
        f'<div class="btn">{esc(T("Sign in"))}</div>'
        f'<div class="wel"><div class="spin sm">' + '<i></i>' * 5 + f'</div>{esc(T("Welcome"))}</div></div>'
        f'<div class="ver">KERYX NODE OS · v{esc(APP_VERSION)}</div><div class="skip">{esc(T("Click to skip"))}</div>')
    loc = {"de": "de-DE", "ru": "ru-RU", "zh": "zh-CN"}.get(core.LANG, "en-GB")
    data = {"html": html, "user": "user", "loc": loc}
    return _BOOT_JS.replace("__BOOT__", json.dumps(data, ensure_ascii=False).replace("<", "\\u003c"))  # no raw tags inside <script>


def inject_page_assets() -> None:
    """Puts the CSS, the start-button script and the icon styles into the page. Call once per run, right after set_page_config."""
    st.markdown(CSS, unsafe_allow_html=True)
    try:   # newer Streamlit runs the script directly in the page
        st.html(f"<script>{_START_JS}{_boot_js()}</script>", unsafe_allow_javascript=True)
    except TypeError:   # older Streamlit: run it from a component frame and copy it into the page
        components.html("<script>(function(){var d=window.parent.document;if(d.getElementById('ks-start-js'))return;"
                        "var s=d.createElement('script');s.id='ks-start-js';s.textContent=" + json.dumps(_START_JS + _boot_js()) + ";d.head.appendChild(s);})();</script>",
                        height=0)

    # Dynamic CSS parts: taskbar tab icons and the logo
    _dyn = "".join(
        f'.stTabs [role="tab"]:nth-of-type({i}) {{ --icon:url("{icon_uri(n)}"); }}'
        for i, n in enumerate(("shield", "coins", "chip", "cube", "brain", "plug", "brain", "gear"), start=1))
    if (_logo := asset_uri("logo")):
        _dyn += f':root {{ --logo:url("{_logo}"); }}'
    if _dyn:
        st.markdown(f"<style>{_dyn}</style>", unsafe_allow_html=True)


# --- 9. DARSTELLUNG: Bausteine ---
NEON, BLUE, PINK = "#3dff5f", "#2db6ff", "#ff4f86"


def esc(x) -> str:
    return htmlmod.escape(str(x), quote=True)


def num(x: float, nd: int = 2) -> str:
    """English number formatting: 1,287,496.37"""
    return f"{x:,.{nd}f}"


# Vector icons (24×24, drawn as neon lines): sharp on every screen and zoom level
ICONS = {
    "wallet": '<path d="M4 7.5h15.5a1.5 1.5 0 0 1 1.5 1.5v9.5a1.5 1.5 0 0 1-1.5 1.5H5a2 2 0 0 1-2-2V6.5A2.5 2.5 0 0 1 5.5 4H17v3.5"/>'
              '<path d="M21 11.5h-4.5a2 2 0 0 0 0 4H21"/><circle cx="16.8" cy="13.5" r=".6" fill="currentColor"/>',
    "coins": '<ellipse cx="10" cy="5.5" rx="6.5" ry="2.5"/><path d="M3.5 5.5v4c0 1.4 2.9 2.5 6.5 2.5s6.5-1.1 6.5-2.5v-4"/>'
             '<path d="M3.5 9.5v4c0 1.4 2.9 2.5 6.5 2.5"/><path d="M3.5 13.5v4c0 1.4 2.9 2.5 6.5 2.5"/>'
             '<ellipse cx="16.5" cy="14" rx="4.5" ry="1.9"/><path d="M12 14v4.3c0 1 2 1.9 4.5 1.9s4.5-.9 4.5-1.9V14"/>',
    "cube": '<path d="M12 2.8l8.2 4.6v9.2L12 21.2l-8.2-4.6V7.4z"/><path d="M3.8 7.4L12 12l8.2-4.6M12 12v9.2"/>',
    "gauge": '<path d="M3.6 17.5a8.6 8.6 0 1 1 16.8 0"/><path d="M12 16.2l4.2-5.6"/><circle cx="12" cy="16.6" r="1.6"/>'
             '<path d="M6.2 11.4l1.1.7M12 7.4v1.3M17.8 11.4l-1.1.7"/>',
    "thermo": '<path d="M9.5 4.5a2.5 2.5 0 0 1 5 0v9.3a4.5 4.5 0 1 1-5 0z"/><path d="M12 9v8"/><circle cx="12" cy="17.6" r="1.4" fill="currentColor"/>'
              '<path d="M17 6h2M17 9h2M17 12h2"/>',
    "chip": '<rect x="5.5" y="5.5" width="13" height="13" rx="1.5"/><rect x="9" y="9" width="6" height="6" rx=".6"/>'
            '<path d="M9 2.5v3M12 2.5v3M15 2.5v3M9 18.5v3M12 18.5v3M15 18.5v3M2.5 9h3M2.5 12h3M2.5 15h3M18.5 9h3M18.5 12h3M18.5 15h3"/>',
    "bolt": '<path d="M13.5 2.5L4.5 13.8h6.6l-1.3 7.7 9.7-12h-6.8z" fill="currentColor" fill-opacity=".22"/>',
    "ram": '<path d="M2.5 7.5h19v9h-19z"/><path d="M5.5 10h3v3.5h-3zM10.5 10h3v3.5h-3zM15.5 10h3v3.5h-3z"/>'
           '<path d="M5 16.5v2.5M8 16.5v2.5M11 16.5v2.5M14 16.5v2.5M17 16.5v2.5M20 16.5v2.5"/>',
    "pick": '<path d="M4 20.5l10.3-10.3"/><path d="M5.2 7.6C8.6 3.9 14.4 2.8 19.6 5.4c-3.6.3-6.6 2.4-8.4 5.4"/>'
            '<path d="M12.6 8.8l2.6 2.6"/><path d="M19.6 5.4c1.1 3 .6 6.3-1.2 8.8"/>',
    "clock": '<circle cx="12" cy="12" r="8.8"/><path d="M12 6.8V12l3.6 2.2"/>',
    "brain": '<path d="M11.2 4.6a2.8 2.8 0 0 0-5 1.1 2.8 2.8 0 0 0-2 4.1 3 3 0 0 0 .4 5 2.9 2.9 0 0 0 3.2 3.8 2.6 2.6 0 0 0 3.4 1.1z"/>'
             '<path d="M12.8 4.6a2.8 2.8 0 0 1 5 1.1 2.8 2.8 0 0 1 2 4.1 3 3 0 0 1-.4 5 2.9 2.9 0 0 1-3.2 3.8 2.6 2.6 0 0 1-3.4 1.1z"/>'
             '<path d="M11.2 4.6v15.1M12.8 4.6v15.1M7.6 9.2c1.2 0 2 .8 2 2M5.2 13.6c1.4-.3 2.8.4 3.2 1.8M16.4 9.2c-1.2 0-2 .8-2 2M18.8 13.6c-1.4-.3-2.8.4-3.2 1.8"/>',
    "cal": '<rect x="3.5" y="5" width="17" height="15.5" rx="2"/><path d="M3.5 9.8h17M8 3v4M16 3v4"/>'
           '<path d="M7.5 13.2h.01M12 13.2h.01M16.5 13.2h.01M7.5 16.8h.01M12 16.8h.01" stroke-width="2.4"/>',
    "target": '<circle cx="12" cy="12" r="8.8"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1.4" fill="currentColor"/>',
    "file": '<path d="M6 2.8h8.2l4.3 4.3v14.1H6z"/><path d="M14 2.8v4.5h4.5M9 12h6.5M9 15.5h6.5M9 8.5h2.5"/>',
    "gear": '<circle cx="12" cy="12" r="3.2"/><path d="M12 2.8l1.5 2.4 2.8-.6.6 2.8 2.4 1.5-1.3 2.6 1.3 2.6-2.4 1.5-.6 2.8-2.8-.6L12 21.2l-1.5-2.4-2.8.6-.6-2.8-2.4-1.5 1.3-2.6-1.3-2.6 2.4-1.5.6-2.8 2.8.6z"/>',
    "shield": '<path d="M12 2.5l8 3v6.2c0 4.8-3.3 8.3-8 9.8-4.7-1.5-8-5-8-9.8V5.5z"/><path d="M9.3 7.6v8.8M9.3 12.2l5.2-4.6M11.2 10.6l3.6 5.8"/>',
}
ICONS["plug"] = ('<path d="M8.5 2.8v4.4M15.5 2.8v4.4"/><path d="M6 7.2h12v3.6a6 6 0 0 1-12 0z"/>'
                 '<path d="M12 16.8v4.4"/><circle cx="12" cy="10.8" r="1.3" fill="currentColor"/>')
ICONS["coins_gold"] = ICONS["coins"]


def icon(name: str) -> str:
    gold = ' style="color:#ffc845;filter:drop-shadow(0 0 5px rgba(255,200,69,.6))"' if name == "coins_gold" else ""
    return (f'<svg class="ic"{gold} viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" '
            'stroke-linecap="round" stroke-linejoin="round">' + ICONS.get(name, ICONS["cube"]) + "</svg>")


def icon_uri(name: str, color: str = "#3dff5f") -> str:
    """The same icon as a CSS url() (used for the taskbar tabs)."""
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{color}" color="{color}" stroke-width="1.9" '
           f'stroke-linecap="round" stroke-linejoin="round">{ICONS[name]}</svg>')
    return "data:image/svg+xml," + urllib.parse.quote(svg)


def card(label: str, value: str, sub: str = "", ic: str = "cube", tip: str = "") -> str:
    label, sub, tip = T(label), T(sub) if sub else sub, T(tip) if tip else tip   # fixed texts are translated here
    sub_html = f'<div class="sub">{sub}</div>' if sub else ""
    return (f'<div class="cw" title="{esc(tip)}"><div class="card"><div class="in"><div class="ico">{icon(ic)}</div>'
            f'<div class="cbody"><div class="lbl">{label}</div><div class="val">{value}</div>{sub_html}</div></div></div></div>')


def cards(*items: str, vert: bool = False) -> str:
    cls = f"cards n{len(items)}" + (" vert" if vert else "")
    return f'<div class="{cls}">' + "".join(items) + "</div>"


def html_table(headers, rows, highlight=None) -> str:
    """Dark HTML table (independent of the Streamlit theme). '$' is escaped (otherwise LaTeX)."""
    def cell(x):
        return esc(x).replace("$", "&#36;")
    head = "".join(f"<th>{cell(T(h))}</th>" for h in headers)
    body = "".join(
        f'<tr class="{"me" if highlight == i else ""}">'
        + "".join(f'<td class="{"t" if j == 0 else ""}">{cell(c)}</td>' for j, c in enumerate(r)) + "</tr>"
        for i, r in enumerate(rows))
    return f'<div class="tblwrap"><table class="tbl full"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'



# --- Miner holder reward (bracket ladder as on keryx-labs.com) ---
# (min holding ratio = effective balance / gross 24 h production, share of the base reward kept in %, ≈ holding time)
# The part a miner does not keep is burned.
HOLDER_LADDER = [(0, 5, "under 10 days"), (10, 10, "10 days"), (20, 20, "20 days"), (30, 30, "1 month"),
                 (40, 40, "40 days"), (50, 50, "50 days"), (60, 60, "2 months"), (70, 70, "70 days"),
                 (80, 80, "80 days"), (90, 85, "3 months"), (100, 90, "100 days"), (110, 95, "110 days"),
                 (120, 100, "4 months")]


def holder_reward(balance: float, produced_day: float):
    """Holding ratio, current bracket index and KRX missing for the next bracket (local estimate)."""
    if not produced_day or produced_day <= 0 or balance is None:
        return None
    ratio = balance / produced_day
    idx = max(i for i, (need, _, _) in enumerate(HOLDER_LADDER) if ratio >= need)
    nxt = HOLDER_LADDER[idx + 1] if idx + 1 < len(HOLDER_LADDER) else None
    missing = max(nxt[0] * produced_day - balance, 0.0) if nxt else 0.0
    headroom = balance - HOLDER_LADDER[idx][0] * produced_day if idx else None  # KRX you can move before falling a bracket
    return {"ratio": ratio, "bracket": idx, "pct": HOLDER_LADDER[idx][1], "next": nxt, "missing": missing, "headroom": headroom}


def fmt_secs(v) -> str:
    """Seconds as "0.8 s", "42 s", "3 min 05 s" or "2 h 10 min"; "–" for None."""
    if v is None:
        return "–"
    if v < 10:
        return f"{v:.1f} s"
    if v < 60:
        return f"{v:.0f} s"
    if v < 3600:
        return f"{int(v // 60)} min {int(v % 60):02d} s"
    return f"{int(v // 3600)} h {int(v % 3600 // 60):02d} min"


def fmt_min(v: float) -> str:
    s = f"{v:.2f}"
    return s[:-1] if s.endswith("0") else s


def panel(title: str, inner: str, cls: str = "") -> str:
    return f'<div class="pw"><section class="panel {cls}"><div class="in"><h4>// {T(title)}</h4>{inner}</div></section></div>'


def srow(state: str, text: str, raw: bool = False) -> str:
    """state: ok | warn | bad"""
    led = "" if state == "ok" else f" {state}"
    text = T(text)
    return f'<div class="srow"><span class="led{led}"></span><span>{text if raw else esc(text)}</span></div>'


def nice_ymax(vmax: float) -> float:
    target = max(vmax * 1.2, 4)
    for cand in (8, 20, 40, 100, 200, 400, 600, 800, 1000, 1200, 1600, 2000, 3000, 4000, 6000):
        if cand >= target:
            return float(cand)
    return float(int(target / 1000 + 1) * 1000)


def svg_chart(series, ymax: float, xlabels, yticks: int = 4, w: int = 640, h: int = 118, ymin: float = 0.0, nd: int = 0) -> str:
    """series: [(name, color, [values])]; xlabels: [(anteil 0..1, text)]"""
    pl, pr, pt, pb = 46, 12, 12, 30
    iw, ih = w - pl - pr, h - pt - pb
    out = [f'<svg class="chart" viewBox="0 0 {w} {h}" preserveAspectRatio="xMidYMid meet">']
    for i in range(yticks + 1):
        y = pt + ih - ih * i / yticks
        out.append(f'<line class="grid" x1="{pl}" y1="{y:.1f}" x2="{w - pr}" y2="{y:.1f}"/>')
        out.append(f'<text x="{pl - 8}" y="{y + 4:.1f}" text-anchor="end">{ymin + (ymax - ymin) * i / yticks:.{nd}f}</text>')
    for frac, _t in xlabels:
        x = pl + iw * frac
        out.append(f'<line class="grid" x1="{x:.1f}" y1="{pt}" x2="{x:.1f}" y2="{pt + ih}"/>')
    for _name, color, vals in series:
        n = len(vals)
        if n < 2:
            continue
        pts = " ".join(
            f"{pl + iw * i / (n - 1):.1f},{pt + ih - (min(max(v, ymin), ymax) - ymin) / (ymax - ymin) * ih:.1f}"
            for i, v in enumerate(vals))
        # glow = a wide, faint line underneath (a drop-shadow filter here had to be re-rendered on every refresh)
        out.append(f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="7" stroke-opacity=".18" '
                   f'stroke-linejoin="round" stroke-linecap="round"/>')
        out.append(f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="2.2" '
                   f'stroke-linejoin="round" stroke-linecap="round"/>')
    for frac, text in xlabels:
        anchor = "start" if frac <= 0.02 else ("end" if frac >= 0.98 else "middle")
        out.append(f'<text x="{pl + iw * frac:.1f}" y="{h - 8}" text-anchor="{anchor}">{esc(text)}</text>')
    out.append("</svg>")
    return "".join(out)


def _nice_int(v) -> int:
    """Chart ceiling for small counts (at least 4, ~20 % headroom)."""
    return max(4, math.ceil(v * 1.2))


def legend(items) -> str:
    return '<div class="legend">' + "".join(
        f'<span><span class="dot" style="background:{c};box-shadow:0 0 6px {c}"></span>{esc(T(n))}</span>'
        for n, c in items) + "</div>"


SHIELD = ('<svg class="logo" viewBox="0 0 64 72" fill="none" stroke="#3dff5f" stroke-width="3" '
          'stroke-linejoin="round" stroke-linecap="round"><title>psst… some URLs have secrets</title><path d="M32 3L60 14v24c0 16-12 26-28 31C16 64 4 54 4 38V14z"/>'
          '<path d="M22 20v32M22 37l20-17M27 35l16 17"/></svg>')


ANIM_LOGO = (
    '<svg class="logo alogo" viewBox="0 0 64 72" fill="none" stroke-linejoin="round" stroke-linecap="round">'
    '<title>psst… some URLs have secrets</title>'
    '<defs><clipPath id="ks-shield"><path d="M32 3L60 14v24c0 16-12 26-28 31C16 64 4 54 4 38V14z"/></clipPath>'
    '<linearGradient id="ks-scan" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#3dff5f" stop-opacity="0"/>'
    '<stop offset="1" stop-color="#b6ffc4" stop-opacity=".55"/></linearGradient></defs>'
    '<path d="M32 3L60 14v24c0 16-12 26-28 31C16 64 4 54 4 38V14z" fill="rgba(61,255,95,.07)" stroke="#3dff5f" stroke-width="3.2"/>'
    '<path d="M32 9.5L54.5 18.3v19.7c0 12.8-9.6 21-22.5 25.2C19.1 59 9.5 50.8 9.5 38V18.3z" stroke="#3dff5f" stroke-width="1" opacity=".35"/>'
    '<g clip-path="url(#ks-shield)"><rect class="ks-scan" x="0" y="-14" width="64" height="14" fill="url(#ks-scan)" stroke="none"/></g>'
    '<path d="M23 20v32M23 37l19-17M28 35l15 17" stroke="#3dff5f" stroke-width="7.5"/>'
    '<path d="M23 20v32M23 37l19-17M28 35l15 17" stroke="#03150a" stroke-width="3.2"/>'
    '<path class="ks-sweep" d="M32 3L60 14v24c0 16-12 26-28 31C16 64 4 54 4 38V14z" pathLength="200" stroke="#eafff0" stroke-width="3.2" stroke-dasharray="22 178"/>'
    '</svg>')


ANIM_GLOBE = ('<svg class="aglobe" viewBox="0 0 200 112" fill="none" aria-hidden="true">'
              '<circle cx="100" cy="112" r="100" fill="rgba(61,255,95,.05)" stroke="#3dff5f" stroke-width="2"/>'
              '<ellipse cx="100" cy="77.8" rx="94.0" ry="11.3" stroke="#3dff5f" stroke-width="1" opacity=".55"/>'
              '<ellipse cx="100" cy="47.7" rx="76.6" ry="9.2" stroke="#3dff5f" stroke-width="1" opacity=".55"/>'
              '<ellipse cx="100" cy="25.4" rx="50.0" ry="6.0" stroke="#3dff5f" stroke-width="1" opacity=".55"/>'
              '<ellipse cx="100" cy="15.4" rx="25.9" ry="3.1" stroke="#3dff5f" stroke-width="1" opacity=".55"/>'
              '<ellipse cx="100" cy="112" rx="100" ry="12.0" stroke="#3dff5f" stroke-width="1.2" opacity=".7"/>'
              '<ellipse class="gm" style="animation-delay:-0s" cx="100" cy="112" rx="100" ry="100" stroke="#3dff5f" stroke-width="1.1"/>'
              '<ellipse class="gm" style="animation-delay:-2s" cx="100" cy="112" rx="100" ry="100" stroke="#3dff5f" stroke-width="1.1"/>'
              '<ellipse class="gm" style="animation-delay:-4s" cx="100" cy="112" rx="100" ry="100" stroke="#3dff5f" stroke-width="1.1"/>'
              '<ellipse class="gm" style="animation-delay:-6s" cx="100" cy="112" rx="100" ry="100" stroke="#3dff5f" stroke-width="1.1"/>'
              '<ellipse class="gm" style="animation-delay:-8s" cx="100" cy="112" rx="100" ry="100" stroke="#3dff5f" stroke-width="1.1"/>'
              '<ellipse class="gm" style="animation-delay:-10s" cx="100" cy="112" rx="100" ry="100" stroke="#3dff5f" stroke-width="1.1"/>'
              '<circle class="gn" style="--rx:94px;animation-duration:7s;animation-delay:0s" cx="100" cy="77.8" r="2.6" fill="#b6ffc4" stroke="none"/>'
              '<circle class="gn" style="--rx:77px;animation-duration:9s;animation-delay:-2.5s" cx="100" cy="47.7" r="2.6" fill="#b6ffc4" stroke="none"/>'
              '<circle class="gn" style="--rx:50px;animation-duration:6s;animation-delay:-5s" cx="100" cy="25.4" r="2.6" fill="#b6ffc4" stroke="none"/>'
              '<circle class="gn" style="--rx:99px;animation-duration:11s;animation-delay:-1s" cx="100" cy="98.1" r="2.6" fill="#b6ffc4" stroke="none"/>'
              '</svg>')


def header_html(active: bool, now: datetime) -> str:
    led = "" if active else " warn"
    text = T("System active") if active else T("Limited")
    wd = T(("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")[now.weekday()])
    logo = ANIM_LOGO   # the status (LED, text, clock) lives in the tray at the bottom right
    return (f'<div class="pw"><div class="panel hdrp"><div class="in"><div class="hdr"><div class="brand">{logo}<div><h1>KERYX NODE SENTINEL</h1>'
            f'<div class="subt">MINING · NODE · AI · ANALYTICS</div></div></div></div></div></div></div>'
            f'<div class="tray"><span class="led{led}"></span><span>{text}</span>'
            f'<span class="d">{wd} {now:%d.%m.%Y}</span><span>{now:%H:%M}</span></div>')


# --- open the dashboard on a phone / other device in the same network ---
def lan_url():
    """https://<this PC's address in the home network>:8443 (the HTTPS gateway), or None if there is no network."""
    from sentinel import lan_https
    return lan_https.url()


def qr_svg(text: str) -> str:
    """QR code as inline SVG (green on dark, like the dashboard). Empty if the optional segno package is missing."""
    try:
        import segno
    except ImportError:
        return ""
    import io
    buf = io.BytesIO()
    segno.make(text, error="m").save(buf, kind="svg", scale=6, border=2, dark="#3dff5f", light="#02140a", xmldecl=False, svgns=True)
    return buf.getvalue().decode("utf-8")
