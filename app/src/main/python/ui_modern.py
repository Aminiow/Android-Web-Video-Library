# -*- coding: utf-8 -*-
"""
ui_modern.py — Polished responsive media library (V4 §2, "modern" interface).

Design system ported from web_media_live_templates.py (V3 premium glassmorphism):
cards/grid, search, sort, theme-aware (dark/light), RTL support, keyboard
shortcuts, audio/subtitle switching with time restore. A visible toggle link to
the legacy interface appears on every page.

All render_* functions take a single context dict built by server.py.
"""
from flask import render_template_string

_HEAD = r"""
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=Vazirmatn:wght@400;500;600;700&display=swap" rel="stylesheet">
<style>
:root{--font:'Inter',system-ui,-apple-system,'Segoe UI',sans-serif;--font-fa:'Vazirmatn','Inter',system-ui,sans-serif;
  --r-sm:12px;--r-md:18px;--r-lg:26px;--r-xl:34px;--r-pill:999px;--sp:clamp(14px,3.2vw,26px);--dur:.22s;
  --ease:cubic-bezier(.22,.61,.36,1);--blur:22px;}
html[data-theme="dark"]{--bg:#080a0f;--bg2:#0b0e15;--mesh1:rgba(124,107,255,.28);--mesh2:rgba(94,234,212,.16);
  --mesh3:rgba(255,120,180,.12);--glass:rgba(255,255,255,.05);--glass-2:rgba(255,255,255,.085);--glass-3:rgba(255,255,255,.13);
  --stroke:rgba(255,255,255,.10);--stroke-2:rgba(255,255,255,.20);--fg:#eef1f7;--fg-dim:#aab3c8;--fg-faint:#828ba0;
  --accent:#7c6bff;--accent-2:#a296ff;--accent-ink:#0a0a14;--ok:#4fe3c1;--warn:#ffbf5c;--err:#ff6b87;
  --shadow:0 24px 60px -20px rgba(0,0,0,.7),0 6px 20px -8px rgba(0,0,0,.5);--inner:inset 0 1px 0 rgba(255,255,255,.10);}
html[data-theme="light"]{--bg:#e7eaf3;--bg2:#f4f6fc;--mesh1:rgba(124,107,255,.30);--mesh2:rgba(94,234,212,.22);
  --mesh3:rgba(255,140,190,.20);--glass:rgba(255,255,255,.66);--glass-2:rgba(255,255,255,.82);--glass-3:rgba(255,255,255,.95);
  --stroke:rgba(20,22,35,.10);--stroke-2:rgba(20,22,35,.18);--fg:#12141d;--fg-dim:#4c5468;--fg-faint:#69718a;
  --accent:#5b4be0;--accent-2:#6f60ff;--accent-ink:#ffffff;--ok:#0f9d84;--warn:#9a6413;--err:#d64563;
  --shadow:0 24px 50px -22px rgba(30,35,70,.30),0 6px 18px -8px rgba(30,35,70,.18);--inner:inset 0 1px 0 rgba(255,255,255,.85);}
*{box-sizing:border-box;margin:0;padding:0}html{-webkit-text-size-adjust:100%}
body{font-family:var(--font);background:var(--bg);color:var(--fg);min-height:100vh;line-height:1.55;
  letter-spacing:-.005em;-webkit-font-smoothing:antialiased;padding:clamp(10px,2.4vw,26px);position:relative;overflow-x:hidden}
body[dir="rtl"]{font-family:var(--font-fa)}
body::before{content:"";position:fixed;inset:-25% -15%;z-index:-1;filter:blur(48px);
  background:radial-gradient(45% 45% at 16% 20%,var(--mesh1),transparent 62%),radial-gradient(42% 42% at 84% 14%,var(--mesh2),transparent 62%),
  radial-gradient(50% 50% at 72% 86%,var(--mesh3),transparent 62%),radial-gradient(40% 40% at 30% 90%,var(--mesh1),transparent 60%);
  animation:drift 26s var(--ease) infinite alternate}
@keyframes drift{to{transform:translate3d(2%,-2%,0) scale(1.04)}}
a{color:var(--accent-2);text-decoration:none}
svg.ic{width:1.25em;height:1.25em;stroke:currentColor;fill:none;stroke-width:1.7;stroke-linecap:round;stroke-linejoin:round;vertical-align:-.18em}
.wrap{max-width:1240px;margin:0 auto}
.glass{background:var(--glass);backdrop-filter:blur(var(--blur)) saturate(150%);-webkit-backdrop-filter:blur(var(--blur)) saturate(150%);
  border:1px solid var(--stroke);border-radius:var(--r-xl);box-shadow:var(--shadow),var(--inner)}
.topbar{display:flex;align-items:center;gap:14px;padding:14px 20px;margin-bottom:22px;border-radius:var(--r-lg);position:sticky;top:10px;z-index:20}
.brand{display:flex;align-items:center;gap:12px;font-weight:800;letter-spacing:-.02em;font-size:1.05rem}
.brand .logo{width:38px;height:38px;border-radius:13px;display:grid;place-items:center;color:var(--accent-ink);
  background:linear-gradient(135deg,var(--accent),var(--accent-2));box-shadow:0 8px 20px -6px var(--accent)}
.spacer{flex:1}
.iconbtn{width:42px;height:42px;border-radius:14px;display:grid;place-items:center;cursor:pointer;background:var(--glass-2);
  border:1px solid var(--stroke);color:var(--fg);transition:var(--dur) var(--ease)}
.iconbtn:hover{background:var(--glass-3);transform:translateY(-1px)}
.btn{display:inline-flex;align-items:center;justify-content:center;gap:9px;cursor:pointer;border:none;font-family:inherit;
  font-weight:600;font-size:.95rem;color:var(--accent-ink);padding:12px 22px;border-radius:var(--r-pill);
  background:linear-gradient(135deg,var(--accent),var(--accent-2));box-shadow:0 10px 24px -10px var(--accent),var(--inner);transition:var(--dur) var(--ease)}
.btn:hover{transform:translateY(-2px);filter:brightness(1.05)}
.btn.ghost{background:var(--glass-2);color:var(--fg);border:1px solid var(--stroke)}
.btn.danger{background:linear-gradient(135deg,var(--err),#ff8fa6);color:#fff}
.btn.ok{background:linear-gradient(135deg,var(--ok),#7af0d6);color:#052019}
.btn.sm{padding:8px 15px;font-size:.85rem}
input,select,textarea{font-family:inherit;font-size:.95rem;color:var(--fg);width:100%;background:var(--glass-2);
  border:1px solid var(--stroke);border-radius:var(--r-md);padding:12px 15px;transition:var(--dur) var(--ease)}
input:focus,select:focus{outline:none;border-color:var(--accent)}
label{color:var(--fg-dim);font-size:.82rem;font-weight:600}
.panel{background:var(--glass);border:1px solid var(--stroke);border-radius:var(--r-lg);padding:var(--sp);
  box-shadow:var(--shadow),var(--inner);margin-bottom:18px}
.panel h3{font-size:.82rem;text-transform:uppercase;letter-spacing:.09em;color:var(--fg-dim);margin-bottom:14px;font-weight:700}
.vlist{list-style:none;display:grid;grid-template-columns:1fr;gap:12px}
.vrow{display:flex;align-items:center;gap:14px;padding:14px 18px;border-radius:var(--r-md);background:var(--glass);
  border:1px solid var(--stroke);color:var(--fg);transition:var(--dur) var(--ease)}
.vrow:hover{transform:translateY(-2px);border-color:var(--stroke-2);background:var(--glass-2)}
.vrow .thumb{width:44px;height:44px;border-radius:12px;flex:none;display:grid;place-items:center;color:var(--accent-2);background:var(--glass-3);border:1px solid var(--stroke)}
.vrow .name{flex:1;font-weight:600;min-width:0;white-space:normal;word-break:break-word;overflow-wrap:anywhere}
.vrow .meta{color:var(--fg-faint);font-size:.8rem;flex:none}
.vrow.playing{border-color:var(--accent)}
.player{border-radius:var(--r-lg);overflow:hidden;background:#000;box-shadow:var(--shadow);position:relative}
.player video{width:100%;aspect-ratio:16/9;display:block;background:#000}
.subbar{width:100%;min-height:62px;padding:14px 22px;text-align:center;color:#fff;font-weight:500;font-size:clamp(1rem,2.1vw,1.5rem);
  line-height:1.4;white-space:pre-line;background:linear-gradient(0deg,rgba(0,0,0,.9),rgba(0,0,0,.55))}
.pl-controls{display:flex;gap:12px;flex-wrap:wrap;margin-top:16px}
.pl-controls .ctl{display:flex;align-items:center;gap:10px;background:var(--glass);border:1px solid var(--stroke);padding:8px 16px;border-radius:var(--r-pill)}
.pl-controls select{width:auto;min-width:150px;background:transparent;border:none;padding:6px}
.badge{font-size:.72rem;padding:3px 9px;border-radius:var(--r-pill);background:var(--glass-3);color:var(--accent-2);font-weight:700}
a.badge:hover{background:var(--accent);color:var(--accent-ink)}
.warn{margin-top:12px;color:var(--warn);font-size:.9rem;text-align:center;min-height:1.2em}
.pillnav{display:flex;gap:8px;flex-wrap:wrap}
.pillnav a,.tabs a{display:inline-flex;align-items:center;gap:7px;padding:9px 16px;border-radius:var(--r-pill);color:var(--fg-dim);
  border:1px solid var(--stroke);background:var(--glass);font-weight:600;font-size:.9rem;transition:var(--dur) var(--ease)}
.pillnav a:hover,.tabs a:hover{color:var(--fg);border-color:var(--stroke-2)}
.pillnav a.on,.tabs a.on{color:var(--accent-ink);background:linear-gradient(135deg,var(--accent),var(--accent-2));border-color:transparent}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:14px;margin-bottom:18px}
.stat{background:var(--glass);border:1px solid var(--stroke);border-radius:var(--r-lg);padding:22px;text-align:center}
.stat b{display:block;font-size:2rem;font-weight:800;color:var(--accent-2)}
.stat small{color:var(--fg-dim);font-weight:600}
table{width:100%;border-collapse:collapse;font-size:.9rem}
th,td{text-align:start;padding:12px 14px;border-bottom:1px solid var(--stroke)}
th{color:var(--fg-faint);font-weight:700;font-size:.74rem;text-transform:uppercase}
.pill{display:inline-flex;align-items:center;gap:6px;padding:4px 11px;border-radius:var(--r-pill);font-size:.76rem;font-weight:700}
.pill.on{color:var(--ok);background:rgba(79,227,193,.16)}.pill.off{color:var(--err);background:rgba(255,107,135,.16)}
code{background:var(--glass-3);padding:3px 9px;border-radius:9px;font-size:.85em;color:var(--accent-2);font-family:ui-monospace,monospace}
.center{text-align:center}.empty{color:var(--fg-dim);text-align:center;padding:60px 0}
.note{display:flex;align-items:center;gap:10px;padding:12px 18px;border-radius:var(--r-md);margin-bottom:18px;color:var(--warn);
  background:rgba(255,191,92,.12);border:1px solid rgba(255,191,92,.3)}
.form-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:16px}
.field{display:flex;flex-direction:column;gap:7px}
.check{display:flex;align-items:center;gap:11px;padding:12px 15px;background:var(--glass);border:1px solid var(--stroke);border-radius:var(--r-md);cursor:pointer}
.check input{width:auto}
.toggle-link{font-size:.82rem;padding:6px 12px}
#messages{max-height:220px;overflow:auto;background:var(--glass-2);border:1px solid var(--stroke);border-radius:var(--r-md);padding:14px;margin-bottom:12px;font-family:ui-monospace,monospace}
/* Requirement 2: full filename in the player header wraps, never clipped */
.player-title{font-weight:700;font-size:clamp(1.05rem,2.4vw,1.5rem);color:var(--fg);margin:0 0 12px;
  word-break:break-word;overflow-wrap:anywhere;white-space:normal}
/* Requirement 4: sticky top bar hide + floating restore button */
#wml-restore{display:none;position:fixed;top:12px;inset-inline-end:12px;z-index:2147483001}
body.topbar-hidden .topbar{display:none}
body.topbar-hidden #wml-restore{display:grid}
/* Requirement 4: stretch = video+subtitle region fills the whole page.
   Fullscreen API is used when available; this fixed-inset rule is the CSS
   fallback (and also styles the element while it is the native fullscreen root). */
#stretch-region{position:relative}
#stretch-region .exit-stretch{display:none}
body.stretched{overflow:hidden}
body.stretched #stretch-region{position:fixed;top:0;left:0;right:0;bottom:0;width:100vw;height:100vh;
  max-width:none;border-radius:0;margin:0;z-index:2147483000;background:#000;display:flex;flex-direction:column}
body.stretched #stretch-region .player{border-radius:0;flex:1;min-height:0;display:flex;flex-direction:column;background:#000}
body.stretched #stretch-region .player video{flex:1;min-height:0;height:auto;aspect-ratio:auto;object-fit:contain}
body.stretched #stretch-region .subbar{flex:none}
body.stretched #stretch-region .exit-stretch{display:inline-flex;position:absolute;top:14px;inset-inline-end:14px;z-index:5}
@media (prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}
@media (max-width:560px){.topbar{position:static;flex-wrap:wrap}.vlist{grid-template-columns:1fr}.grid{grid-template-columns:repeat(2,1fr)}}
</style>
<svg width="0" height="0" style="position:absolute" aria-hidden="true">
<symbol id="i-home" viewBox="0 0 24 24"><path d="M4 11l8-6 8 6"/><path d="M6 10v9h12v-9"/></symbol>
<symbol id="i-search" viewBox="0 0 24 24"><circle cx="11" cy="11" r="6"/><path d="M20 20l-3.5-3.5"/></symbol>
<symbol id="i-upload" viewBox="0 0 24 24"><path d="M12 16V5"/><path d="M8 9l4-4 4 4"/><path d="M5 19h14"/></symbol>
<symbol id="i-gear" viewBox="0 0 24 24"><circle cx="12" cy="12" r="3.2"/><path d="M12 3v2M12 19v2M4.5 4.5l1.4 1.4M18 18l1.4 1.4M3 12h2M19 12h2M4.5 19.5l1.4-1.4M18 6l1.4-1.4"/></symbol>
<symbol id="i-lock" viewBox="0 0 24 24"><rect x="5" y="10" width="14" height="10" rx="2.5"/><path d="M8 10V7a4 4 0 0 1 8 0v3"/></symbol>
<symbol id="i-play" viewBox="0 0 24 24"><path d="M8 5l11 7-11 7z" fill="currentColor" stroke="none"/></symbol>
<symbol id="i-sub" viewBox="0 0 24 24"><rect x="3" y="5" width="18" height="14" rx="3"/><path d="M7 13h4M13 13h4M7 16h6"/></symbol>
<symbol id="i-audio" viewBox="0 0 24 24"><path d="M4 10v4M8 7v10M12 4v16M16 8v8M20 11v2"/></symbol>
<symbol id="i-sun" viewBox="0 0 24 24"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4 12H2M22 12h-2M5 5l1.5 1.5M17.5 17.5L19 19M19 5l-1.5 1.5M6.5 17.5L5 19"/></symbol>
<symbol id="i-moon" viewBox="0 0 24 24"><path d="M20 14a8 8 0 1 1-10-10 6.5 6.5 0 0 0 10 10z"/></symbol>
<symbol id="i-users" viewBox="0 0 24 24"><circle cx="9" cy="8" r="3"/><path d="M3 20a6 6 0 0 1 12 0"/><path d="M16 5.5a3 3 0 0 1 0 5.5M21 20a6 6 0 0 0-4-5.6"/></symbol>
<symbol id="i-film" viewBox="0 0 24 24"><rect x="3" y="5" width="18" height="14" rx="2.5"/><path d="M8 5v14M16 5v14M3 12h18"/></symbol>
<symbol id="i-shield" viewBox="0 0 24 24"><path d="M12 3l7 3v5c0 4.5-3 8-7 10-4-2-7-5.5-7-10V6z"/><path d="M9 12l2 2 4-4"/></symbol>
<symbol id="i-db" viewBox="0 0 24 24"><ellipse cx="12" cy="6" rx="7" ry="3"/><path d="M5 6v12c0 1.7 3.1 3 7 3s7-1.3 7-3V6"/><path d="M5 12c0 1.7 3.1 3 7 3s7-1.3 7-3"/></symbol>
<symbol id="i-plus" viewBox="0 0 24 24"><path d="M12 5v14M5 12h14"/></symbol>
<symbol id="i-trash" viewBox="0 0 24 24"><path d="M4 7h16M9 7V5h6v2M6 7l1 13h10l1-13"/></symbol>
<symbol id="i-out" viewBox="0 0 24 24"><path d="M15 4h4v16h-4"/><path d="M11 8l-4 4 4 4M7 12h9"/></symbol>
<symbol id="i-refresh" viewBox="0 0 24 24"><path d="M4 12a8 8 0 0 1 14-5l2 2M20 12a8 8 0 0 1-14 5l-2-2"/><path d="M18 4v5h-5M6 20v-5h5"/></symbol>
<symbol id="i-close" viewBox="0 0 24 24"><path d="M6 6l12 12M18 6L6 18"/></symbol>
<symbol id="i-lang" viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c3 3 3 15 0 18M12 3c-3 3-3 15 0 18"/></symbol>
<symbol id="i-tv" viewBox="0 0 24 24"><rect x="3" y="6" width="18" height="12" rx="2"/><path d="M8 21h8M9 3l3 3 3-3"/></symbol>
<symbol id="i-expand" viewBox="0 0 24 24"><path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/></symbol>
<symbol id="i-eye-off" viewBox="0 0 24 24"><path d="M3 3l18 18M10.6 10.6a2.5 2.5 0 0 0 3.4 3.4"/><path d="M9.5 5.2A9 9 0 0 1 12 5c6 0 9 7 9 7a15 15 0 0 1-3.3 4M6.2 6.7A15 15 0 0 0 3 12s3 7 9 7a9 9 0 0 0 3.2-.6"/></symbol>
<symbol id="i-eye" viewBox="0 0 24 24"><path d="M2 12s3-7 10-7 10 7 10 7-3 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="2.5"/></symbol>
</svg>
<script>
(function(){var q=new URLSearchParams(location.search);var t=q.get('theme')||localStorage.getItem('wml-theme')||'%{start_theme}';document.documentElement.setAttribute('data-theme',t);})();
function toggleTheme(){var d=document.documentElement;var n=d.getAttribute('data-theme')==='dark'?'light':'dark';d.setAttribute('data-theme',n);localStorage.setItem('wml-theme',n);syncThemeIcon();}
function syncThemeIcon(){var dark=document.documentElement.getAttribute('data-theme')==='dark';var el=document.getElementById('theme-ic');if(el)el.setAttribute('href',dark?'#i-moon':'#i-sun');}
function toggleDir(){var b=document.body;var n=b.getAttribute('dir')==='rtl'?'ltr':'rtl';b.setAttribute('dir',n);localStorage.setItem('wml-dir',n);}
document.addEventListener('DOMContentLoaded',function(){var q=new URLSearchParams(location.search);var d=q.get('dir')||localStorage.getItem('wml-dir');if(d)document.body.setAttribute('dir',d);syncThemeIcon();});
</script>
<script>
(function(){
  var KH='wml-modern-topbar-hidden', KS='wml-modern-stretched';
  function get(k){try{return localStorage.getItem(k);}catch(e){return null;}}
  function set(k,v){try{localStorage.setItem(k,v);}catch(e){}}
  function isFs(){return !!(document.fullscreenElement||document.webkitFullscreenElement||document.msFullscreenElement);}
  function reqFs(el){var f=el.requestFullscreen||el.webkitRequestFullscreen||el.msRequestFullscreen;if(f){try{f.call(el);}catch(e){}}}
  function exitFs(){var f=document.exitFullscreen||document.webkitExitFullscreen||document.msExitFullscreen;if(f&&isFs()){try{f.call(document);}catch(e){}}}
  function unStretch(){document.body.classList.remove('stretched');set(KS,'0');}
  function setStretched(on){
    if(on){document.body.classList.add('stretched');var r=document.getElementById('stretch-region');if(r){reqFs(r);}}
    else{unStretch();exitFs();}
  }
  window.wmlToggleStretch=function(){setStretched(!document.body.classList.contains('stretched'));};
  window.wmlExitStretch=function(){unStretch();exitFs();};
  window.wmlHideBar=function(){document.body.classList.add('topbar-hidden');set(KH,'1');};
  window.wmlShowBar=function(){document.body.classList.remove('topbar-hidden');set(KH,'0');};
  document.addEventListener('DOMContentLoaded',function(){
    if(get(KH)==='1'){document.body.classList.add('topbar-hidden');}
    if(get(KS)==='1'){document.body.classList.add('stretched');}
  });
  ['fullscreenchange','webkitfullscreenchange'].forEach(function(ev){
    document.addEventListener(ev,function(){if(!isFs()){unStretch();}});
  });
  document.addEventListener('keydown',function(e){if(e.key==='Escape'&&document.body.classList.contains('stretched')){unStretch();}});
})();
</script>
"""


def _head(ctx):
    return _HEAD.replace("%{start_theme}", ctx.get("start_theme", "dark"))


_TOPBAR = r"""
<div class="topbar glass">
  <div class="brand"><span class="logo"><svg class="ic"><use href="#i-play"/></svg></span> Video Library</div>
  <div class="spacer"></div>
  <div class="pillnav">
    <a class="on" href="/"><svg class="ic"><use href="#i-home"/></svg> Home</a>
    {% if allow_upload %}<a href="/upload"><svg class="ic"><use href="#i-upload"/></svg> Upload</a>{% endif %}
    <a href="/settings"><svg class="ic"><use href="#i-gear"/></svg> Settings</a>
    <a href="/admin"><svg class="ic"><use href="#i-lock"/></svg> Admin</a>
  </div>
  <a class="btn ghost toggle-link" href="{{ toggle_url }}"><svg class="ic"><use href="#i-tv"/></svg> {{ toggle_label }}</a>
  {% if selected_video %}<button class="iconbtn" onclick="wmlToggleStretch()" title="Stretch video to fullscreen"><svg class="ic"><use href="#i-expand"/></svg></button>{% endif %}
  <button class="iconbtn" onclick="wmlHideBar()" title="Hide top bar"><svg class="ic"><use href="#i-eye-off"/></svg></button>
  <button class="iconbtn" onclick="toggleDir()" title="LTR/RTL"><svg class="ic"><use href="#i-lang"/></svg></button>
  <button class="iconbtn" onclick="toggleTheme()" title="Theme"><svg class="ic"><use id="theme-ic" href="#i-moon"/></svg></button>
</div>
<button id="wml-restore" class="iconbtn" onclick="wmlShowBar()" title="Show top bar"><svg class="ic"><use href="#i-eye"/></svg></button>
"""

_PLAYER_JS = r"""
<script>
var embeddedCues={{ embedded_cues|tojson }}, videoFilename={{ selected_video|tojson }}, prefs={{ prefs|tojson }};
var video=document.getElementById('main-video'),source=document.getElementById('video-source'),subDisplay=document.getElementById('subtitle-display'),subSelect=document.getElementById('subtitle-select'),audioSelect=document.getElementById('audio-select'),warn=document.getElementById('subtitle-warning'),cues=embeddedCues||[];
function updSub(){if(!video)return;var t=video.currentTime||0,x='';for(var i=0;i<cues.length;i++){if(t>=cues[i].start&&t<=cues[i].end){x=cues[i].text;break}}subDisplay.textContent=x;}
if(video){video.addEventListener('timeupdate',updSub);video.addEventListener('seeked',updSub);}
function parseVTT(text){var L=text.split(/\r?\n/),c=[],i=0;function pt(s){s=s.trim().replace(',','.').split(':');return s.length==3?+s[0]*3600+ +s[1]*60+ +s[2]:s.length==2?+s[0]*60+ +s[1]:+s;}while(i<L.length){var ln=L[i];if(ln.indexOf('-->')<0){i++;continue}var p=ln.split('-->');var a=pt(p[0]),b=pt(p[1].trim().split(' ')[0]);i++;var bl=[];while(i<L.length&&L[i].trim()){bl.push(L[i].trim());i++}if(bl.length)c.push({start:a,end:b,text:bl.join('\n')});i++}return c;}
function loadSub(val){if(!val||val==='none'){cues=[];subDisplay.textContent='';return;}var url=val.indexOf('ext:')===0?('/subtitle/'+encodeURIComponent(val.slice(4))):('/subtitles/'+encodeURIComponent(videoFilename)+'/'+val+'.vtt');fetch(url).then(r=>r.text()).then(t=>{cues=parseVTT(t);updSub();}).catch(()=>warn.textContent='Failed to load subtitles');}
if(subSelect)subSelect.addEventListener('change',function(){var o=this.selectedOptions[0],k=o?o.dataset.kind:'';warn.textContent=k==='signs'?'Signs / on-screen text only.':k==='empty'?'Track appears empty.':k==='partial'?'Partial dialogue.':'';loadSub(this.value);});
if(audioSelect)audioSelect.addEventListener('change',function(){var s=video.currentTime;source.src='/video/'+encodeURIComponent(videoFilename)+'?audio='+this.value;video.load();video.addEventListener('loadedmetadata',function(){video.currentTime=s;},{once:true});});
if(video){video.addEventListener('loadedmetadata',function(){var w=video.videoWidth||0,q=w>=3000?'4K':w>=2000?'1440p':w>=1600?'Full HD':w>=1200?'HD':w>=900?'720p':w>0?'SD':'-';var b=document.getElementById('quality-badge');if(b)b.textContent=q+' / '+(video.videoHeight||0)+'p';if(prefs.start_muted)video.muted=true;if(prefs.default_volume)video.volume=Math.min(1,prefs.default_volume);});}
var si=document.getElementById('search-input');
if(si)si.addEventListener('input',function(){var v=this.value.toLowerCase();document.querySelectorAll('.searchable').forEach(function(el){el.style.display=el.dataset.name.indexOf(v)>-1?'':'none';});});
document.addEventListener('keydown',function(e){if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='k'){e.preventDefault();si&&si.focus();}if(e.key==='Escape'&&si){si.value='';si.dispatchEvent(new Event('input'));}});
</script>
"""

_INDEX = r"""<!DOCTYPE html><html lang="en" data-theme="dark"><head><title>Video Library</title>%%HEAD%%</head>
<body dir="ltr"><div class="wrap">
%%TOPBAR%%
{% if pending_restart %}<div class="note"><svg class="ic"><use href="#i-refresh"/></svg> Server settings changed and are pending a restart: {{ pending_keys }}. <a href="/admin?tab=config">Restart to apply</a></div>{% endif %}
<form class="search" method="GET" action="/" style="display:flex;gap:10px;max-width:660px;margin:0 auto 16px;flex-wrap:wrap">
  <input type="search" name="q" id="search-input" placeholder="Search files... (Ctrl+K)" value="{{ query }}" autocomplete="off" style="flex:1;min-width:200px">
  <input type="hidden" name="play" value="{{ selected_video or '' }}">
  <button class="btn" type="submit"><svg class="ic"><use href="#i-search"/></svg> Search</button>
</form>
<div class="center" style="margin-bottom:18px"><span class="badge">{{ total }} videos</span>
  <span style="display:inline-flex;gap:6px;margin-inline-start:12px">
  {% for k,label in [('name','Name'),('date','Date'),('size','Size')] %}
    <a class="badge" href="/?q={{ query }}&sort={{ k }}&dir={{ 'asc' if (sort_by!=k or sort_dir=='desc') else 'desc' }}">{{ label }}{% if sort_by==k %} {{ '^' if sort_dir=='asc' else 'v' }}{% endif %}</a>
  {% endfor %}</span></div>
{% if files %}
<ul class="vlist" id="video-list">
{% for it in files %}
  <li><a class="vrow searchable{% if it.name==selected_video %} playing{% endif %}"{% if it.name==selected_video %} id="selected-video"{% endif %} data-name="{{ it.name.lower() }}" href="/?q={{ query }}&play={{ it.name|urlencode }}&sort={{ sort_by }}&dir={{ sort_dir }}&page={{ page }}#player">
    <span class="thumb"><svg class="ic"><use href="#i-film"/></svg></span>
    <span class="name">{{ it.name }}</span><span class="meta">{{ it.size }}</span></a></li>
{% endfor %}</ul>
{% if pages > 1 %}
<div class="center" style="margin:18px 0"><a class="btn ghost sm" href="/?q={{ query }}&page={{ page-1 }}">Prev</a>
  <span class="badge">Page {{ page }} / {{ pages }}</span>
  <a class="btn ghost sm" href="/?q={{ query }}&page={{ page+1 }}">Next</a></div>{% endif %}
{% if selected_video %}
{% set ssel = none %}{% for t in subtitle_tracks %}{% if t.index == subtitle_param %}{% set ssel = t %}{% endif %}{% endfor %}
<div id="player" style="margin-top:26px">
  <div class="player-title">Now playing: {{ selected_video }}</div>
  <div id="stretch-region">
    <div class="player">
      <video id="main-video" controls playsinline preload="auto">
        <source src="/video/{{ selected_video|urlencode }}" id="video-source">
        {% if subtitle_param is not none and subtitle_param != 'none' %}<track kind="subtitles" src="/subtitles/{{ selected_video|urlencode }}/{{ subtitle_param }}.vtt" srclang="{{ ssel.language if ssel else 'und' }}" label="{{ ssel.title if ssel else 'Subtitles' }}" title="{{ ssel.title if ssel else 'Subtitles' }}" default>{% endif %}
      </video>
      <div id="subtitle-display" class="subbar"></div></div>
    <button class="btn ghost sm exit-stretch" onclick="wmlExitStretch()"><svg class="ic"><use href="#i-close"/></svg> Exit fullscreen</button>
  </div>
  <div class="pl-controls">
    <div class="ctl"><svg class="ic" style="color:var(--accent-2)"><use href="#i-audio"/></svg>
      <select id="audio-select">{% for t in audio_tracks %}<option value="{{ t.index }}" {% if audio_param==t.index %}selected{% endif %}>{{ t.title }}{% if t.language!='und' %} ({{ t.language }}){% endif %}</option>{% endfor %}{% if not audio_tracks %}<option value="">No audio tracks</option>{% endif %}</select></div>
    <div class="ctl"><svg class="ic" style="color:var(--accent-2)"><use href="#i-sub"/></svg>
      <select id="subtitle-select"><option value="none">None</option>
        {% for t in subtitle_tracks %}<option value="{{ t.index }}" {% if subtitle_param==t.index %}selected{% endif %} data-kind="{{ t.content_kind }}">{{ t.title }}{% if t.language!='und' %} ({{ t.language }}){% endif %}</option>{% endfor %}
        {% for e in external_subs %}<option value="ext:{{ e.name }}">{{ e.name }} (file)</option>{% endfor %}</select></div>
    <div class="ctl"><span id="quality-badge" class="badge">-</span></div>
    <div class="ctl"><button class="btn ghost sm" type="button" onclick="wmlToggleStretch()"><svg class="ic"><use href="#i-expand"/></svg> Stretch / Fullscreen</button></div>
    <div class="ctl"><button class="btn ghost sm" type="button" onclick="wmlHideBar()"><svg class="ic"><use href="#i-eye-off"/></svg> Hide bar</button></div></div>
  <div class="warn" id="subtitle-warning"></div>
  <p style="color:var(--fg-faint);font-size:.85rem;margin-top:10px">Subtitles are rendered server-side from the selected track, and also exposed to the player as a native track when the browser supports it.</p>
  <div class="pl-controls" style="margin-top:12px">
    <div class="ctl"><button class="btn ghost sm" type="button" onclick="window.scrollTo({top:0,behavior:'smooth'})"><svg class="ic"><use href="#i-home"/></svg> Back to top</button></div>
    <div class="ctl"><button class="btn ghost sm" type="button" onclick="var e=document.getElementById('selected-video'); if(e){e.scrollIntoView({behavior:'smooth'})}"><svg class="ic"><use href="#i-film"/></svg> Back to selected</button></div>
  </div></div>
%%PLAYERJS%%
{% endif %}
{% else %}
<div class="empty"><svg class="ic" style="width:2.4rem;height:2.4rem"><use href="#i-film"/></svg>
  <p style="margin-top:12px">{% if query %}No videos match "{{ query }}".{% else %}Library is empty - add files or use Upload.{% endif %}</p></div>
{% endif %}
{% if textbox_enabled %}
<div id="global-box" class="panel"><h3>Global Text Box</h3><div id="messages"></div>
  <div style="display:flex;gap:10px;flex-wrap:wrap"><input type="text" id="tb-name" placeholder="Your name" style="flex:0 0 160px;min-width:120px"><input type="text" id="tb-input" placeholder="Type a message..." style="flex:1;min-width:200px"><button class="btn" onclick="sendTB()">Send</button></div></div>
<script src="https://cdn.socket.io/4.6.1/socket.io.min.js"></script>
<script>
var s=io();
s.on('message',function(d){var m=document.getElementById('messages');if(!m)return;var p=document.createElement('div');var time=(d&&d.time!=null)?d.time:'';var name=(d&&d.name)||'Anonymous';var text=(d&&d.text!=null)?d.text:(typeof d==='string'?d:'');var ts=document.createElement('span');ts.textContent='['+time+'] ';var b=document.createElement('b');b.textContent=name;var tx=document.createElement('span');tx.textContent=': '+text;p.appendChild(ts);p.appendChild(b);p.appendChild(tx);m.appendChild(p);m.scrollTop=m.scrollHeight;});
function sendTB(){var i=document.getElementById('tb-input');var n=document.getElementById('tb-name');var name=(n&&n.value&&n.value.trim())||'Anonymous';if(n){n.value=name;try{localStorage.setItem('wml-tb-name',name);}catch(e){}}var t=i.value;if(t.trim()){s.send({name:name,text:t});i.value='';}}
(function(){var n=document.getElementById('tb-name');if(n){try{var v=localStorage.getItem('wml-tb-name');if(v)n.value=v;}catch(e){}}})();
document.getElementById('tb-input').addEventListener('keypress',function(e){if(e.key==='Enter')sendTB();});
</script>
{% endif %}
</div></body></html>"""


def render_index(ctx):
    tpl = (_INDEX.replace("%%HEAD%%", _head(ctx))
                 .replace("%%TOPBAR%%", _TOPBAR)
                 .replace("%%PLAYERJS%%", _PLAYER_JS))
    return render_template_string(tpl, **ctx)


_UPLOAD = r"""<!DOCTYPE html><html lang="en" data-theme="dark"><head><title>Upload</title>%%HEAD%%</head>
<body dir="ltr"><div class="wrap">%%TOPBAR%%
<div class="panel"><h3>Add media</h3>
  {% if message %}<div class="note">{{ message }}</div>{% endif %}
  {% if saved %}<div class="note" style="color:var(--ok);border-color:var(--ok)">Uploaded: {% for s in saved %}<code>{{ s }}</code> {% endfor %}</div>{% endif %}
  <div class="field" style="margin-bottom:14px"><label>Upload token</label>
    <div style="display:flex;gap:10px;flex-wrap:wrap">
      <input id="tok" placeholder="Enter upload token" value="{{ token or '' }}" autocomplete="off" style="flex:1;min-width:200px">
      <button class="btn ghost" type="button" id="verifybtn" onclick="verifyToken()"><svg class="ic"><use href="#i-shield"/></svg> Verify token</button>
    </div></div>
  <div id="tdetail" class="panel" style="display:none;margin-bottom:14px"></div>
  <div class="field" style="margin-bottom:14px"><label>Video files</label>
    <label class="check" style="border-style:dashed;padding:26px;flex-direction:column;gap:10px">
      <svg class="ic" style="width:2rem;height:2rem"><use href="#i-upload"/></svg>
      <span>Choose video files</span>
      <input type="file" id="files" multiple accept="video/*,.mkv,.mp4,.webm,.m4v" style="border:none;background:none;padding:0"></label></div>
  <ul id="filelist" style="list-style:none;display:flex;flex-direction:column;gap:8px;margin-bottom:14px"></ul>
  <div style="display:flex;gap:12px;flex-wrap:wrap">
    <button class="btn ghost sm" type="button" onclick="clearFiles()"><svg class="ic"><use href="#i-close"/></svg> Clear</button>
    <button class="btn" type="button" id="upbtn" onclick="startUpload()" disabled><svg class="ic"><use href="#i-upload"/></svg> Upload</button></div>
  <div id="prog" style="margin-top:14px;font-family:ui-monospace,monospace;font-size:.85rem"></div>
  <p style="color:var(--fg-faint);font-size:.85rem;margin-top:12px">Admin uploads only, unless a valid temporary token is supplied.</p>
  <noscript><form method="POST" enctype="multipart/form-data" action="/upload" style="display:flex;flex-direction:column;gap:10px;margin-top:14px">
    <input type="hidden" name="token" value="{{ token or '' }}">
    <input type="file" name="files" multiple accept="video/*,.mkv,.mp4,.webm,.m4v">
    <button class="btn sm" type="submit">Upload (no JS)</button></form></noscript>
</div>
<script>
var verified=false,chosen=[],uploading=false,finished=false;
function $(id){return document.getElementById(id);}
function refreshBtn(){var b=$('upbtn');if(b)b.disabled=!(verified&&chosen.length>0);}
function verifyToken(){
  var tok=($('tok').value||'').trim();
  var box=$('tdetail');box.style.display='block';
  if(!tok){box.innerHTML='<span class="pill off">no token</span>';return;}
  box.innerHTML='Checking...';
  fetch('/api/upload-token/verify?token='+encodeURIComponent(tok)).then(function(r){return r.json();}).then(function(d){
    if(d.valid){
      verified=true;$('verifybtn').disabled=true;$('tok').readOnly=true;
      box.innerHTML='<span class="pill on">valid</span> '+
        '<span class="badge">files left: '+(d.files_left!=null?d.files_left:(d.max_files-d.files_used))+'</span> '+
        '<span class="badge">MB left: '+(d.remaining_mb!=null?d.remaining_mb:'-')+'/'+(d.max_mb!=null?d.max_mb:'-')+' MB</span> '+
        '<span class="badge">expires in '+(d.expires_in!=null?d.expires_in:'-')+'s</span> '+
        (d.dest?'<span class="badge">dest: '+d.dest+'</span>':'');
      refreshBtn();
    }else{
      box.innerHTML='<span class="pill off">invalid</span> <span style="color:var(--fg-dim)">'+(d.reason||'unknown')+'</span>';
    }
  }).catch(function(){box.innerHTML='<span class="pill off">verify failed</span>';});
}
function renderList(){
  var ul=$('filelist');ul.innerHTML='';
  for(var i=0;i<chosen.length;i++){
    (function(idx){
      var li=document.createElement('li');li.className='vrow';
      var nm=document.createElement('span');nm.className='name';nm.textContent=chosen[idx].name;
      var rm=document.createElement('button');rm.className='btn ghost sm';rm.type='button';rm.textContent='×';
      rm.onclick=function(){chosen.splice(idx,1);renderList();refreshBtn();};
      li.appendChild(nm);li.appendChild(rm);ul.appendChild(li);
    })(i);
  }
}
function onPick(){
  var input=$('files');var fl=input.files||[];
  for(var i=0;i<fl.length;i++){chosen.push(fl[i]);}
  input.value='';renderList();refreshBtn();
}
function clearFiles(){chosen=[];renderList();refreshBtn();}
function startUpload(){
  if(!(verified&&chosen.length>0))return;
  var tok=($('tok').value||'').trim();
  var prog=$('prog');prog.innerHTML='';
  uploading=true;finished=false;$('upbtn').disabled=true;
  function next(i){
    if(i>=chosen.length){finished=true;uploading=false;prog.insertAdjacentHTML('beforeend','<div style="color:var(--ok);margin-top:8px">Upload complete (token revoked)</div>');return;}
    var f=chosen[i];
    var line=document.createElement('div');line.textContent=f.name+' — 0%';prog.appendChild(line);
    var fd=new FormData();fd.append('token',tok);fd.append('files',f,f.name);
    if(i===chosen.length-1){fd.append('final','1');}
    var xhr=new XMLHttpRequest();
    xhr.open('POST','/upload',true);
    xhr.upload.onprogress=function(e){if(e.lengthComputable){line.textContent=f.name+' — '+Math.round(e.loaded*100/e.total)+'%';}};
    xhr.onload=function(){
      var body=xhr.responseText||'';
      var bad=body.indexOf('Rejected')>-1||body.indexOf('busy')>-1||body.indexOf('revoked')>-1||body.indexOf('Invalid')>-1;
      var ok=(xhr.status===200)&&!bad;
      if(ok){line.textContent=f.name+' — done';line.style.color='var(--ok)';}
      else{line.textContent=f.name+' — failed ('+xhr.status+')';line.style.color='var(--err)';}
      next(i+1);
    };
    xhr.onerror=function(){line.textContent=f.name+' — error';line.style.color='var(--err)';next(i+1);};
    xhr.send(fd);
  }
  next(0);
}
function cancelUpload(){
  if(!uploading||finished)return;
  try{
    var tok=($('tok').value||'').trim();
    if(tok&&navigator.sendBeacon){var fd=new FormData();fd.append('token',tok);navigator.sendBeacon('/upload/cancel',fd);}
  }catch(e){}
}
window.addEventListener('pagehide',cancelUpload);
window.onbeforeunload=function(){if(uploading&&!finished){cancelUpload();}};
document.addEventListener('DOMContentLoaded',function(){var fi=$('files');if(fi)fi.addEventListener('change',onPick);refreshBtn();});
</script>
</div></body></html>"""


def render_upload(ctx):
    return render_template_string(_UPLOAD.replace("%%HEAD%%", _head(ctx)).replace("%%TOPBAR%%", _TOPBAR), **ctx)


_SETTINGS = r"""<!DOCTYPE html><html lang="en" data-theme="dark"><head><title>Settings</title>%%HEAD%%</head>
<body dir="ltr"><div class="wrap">%%TOPBAR%%
<form method="POST" action="/settings">
 <div class="panel"><h3>Appearance</h3><div class="form-grid">
   <div class="field"><label>Theme</label><select name="theme"><option value="dark">Dark</option><option value="light">Light</option></select></div>
   <div class="field"><label>Sort by</label><select name="sort_by"><option value="name">Name</option><option value="date">Date</option><option value="size">Size</option></select></div>
   <div class="field"><label>Items per page</label><input type="number" name="page_size" min="5" max="500" value="{{ prefs.page_size }}"></div>
   <div class="field"><label>Subtitle size (%)</label><input type="number" name="subtitle_size" min="50" max="250" value="{{ prefs.subtitle_size }}"></div>
   <div class="field"><label>Default volume (0-1)</label><input type="number" step="0.05" min="0" max="1" name="default_volume" value="{{ prefs.default_volume }}"></div>
 </div></div>
 <div class="panel"><h3>Playback</h3><div class="form-grid">
   <label class="check"><input type="checkbox" name="autoplay" {% if prefs.autoplay %}checked{% endif %}> Autoplay next</label>
   <label class="check"><input type="checkbox" name="loop_video" {% if prefs.loop_video %}checked{% endif %}> Loop video</label>
   <label class="check"><input type="checkbox" name="start_muted" {% if prefs.start_muted %}checked{% endif %}> Start muted</label>
   <label class="check"><input type="checkbox" name="show_file_extensions" {% if prefs.show_file_extensions %}checked{% endif %}> Show extensions</label>
   <label class="check"><input type="checkbox" name="force_h264_only" {% if prefs.force_h264_only %}checked{% endif %}> H.264/MP4 only</label>
 </div></div>
 <div style="display:flex;gap:12px;justify-content:center;margin:8px 0 20px"><button class="btn" type="submit">Save settings</button><a class="btn ghost" href="/">Cancel</a></div>
</form></div></body></html>"""


def render_settings(ctx):
    return render_template_string(_SETTINGS.replace("%%HEAD%%", _head(ctx)).replace("%%TOPBAR%%", _TOPBAR), **ctx)


_ADMIN_LOGIN = r"""<!DOCTYPE html><html lang="en" data-theme="dark"><head><title>Admin Login</title>%%HEAD%%</head>
<body dir="ltr"><div class="wrap" style="max-width:420px;margin:40px auto">
<div class="panel" style="padding:34px"><div class="brand" style="justify-content:center;margin-bottom:8px"><span class="logo"><svg class="ic"><use href="#i-lock"/></svg></span> Admin</div>
  <p class="center" style="color:var(--fg-dim);margin-bottom:20px">Sign in to manage the server</p>
  {% if error %}<div class="note" style="color:var(--err);border-color:var(--err)">{{ error }}</div>{% endif %}
  <form method="POST" action="/admin" style="display:flex;flex-direction:column;gap:14px">
    <input name="username" placeholder="username" autocomplete="username">
    <input name="password" type="password" placeholder="password" autocomplete="current-password">
    <button class="btn" type="submit" name="login" value="1">Login</button></form>
  <div class="center" style="margin-top:18px"><a href="/">Back to library</a></div></div>
</div></body></html>"""


def render_admin_login(ctx):
    return render_template_string(_ADMIN_LOGIN.replace("%%HEAD%%", _head(ctx)), **ctx)


_ADMIN = r"""<!DOCTYPE html><html lang="en" data-theme="dark"><head><title>Admin Panel</title>%%HEAD%%</head>
<body dir="ltr"><div class="wrap">%%TOPBAR%%
<div class="tabs" style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:20px">
  {% for t,ic,lbl in [('dashboard','i-db','Dashboard'),('users','i-users','Users'),('config','i-gear','Config'),('tokens','i-upload','Upload tokens'),('admins','i-shield','Admins'),('iplist','i-lock','IP list'),('logs','i-refresh','Logs')] %}
    <a class="{{ 'on' if tab==t }}" href="/admin?tab={{ t }}"><svg class="ic"><use href="#{{ ic }}"/></svg> {{ lbl }}</a>
  {% endfor %}</div>
{% if admin_msg %}<div class="note"><svg class="ic"><use href="#i-refresh"/></svg> {{ admin_msg }}</div>{% endif %}
{% if tab=='dashboard' %}
<div class="grid">
  <div class="stat"><b id="au">{{ stats.active_users }}</b><small>Active users</small></div>
  <div class="stat"><b>{{ stats.videos }}</b><small>Videos</small></div>
  <div class="stat"><b id="cpu">{{ (stats.cpu_percent|round|int) if stats.cpu_percent is not none else '-' }}%</b><small>CPU %</small></div>
  <div class="stat"><b id="ram">{{ (stats.ram_percent|round|int) if stats.ram_percent is not none else '-' }}%</b><small>RAM %</small></div></div>
<div class="panel"><h3>LAN URLs</h3><p>{% for ip in stats.ips %}<code>http://{{ ip }}:{{ port }}</code> {% else %}<span style="color:var(--fg-faint)">none</span>{% endfor %}</p></div>
<div class="panel"><h3>Actions</h3><div style="display:flex;gap:10px;flex-wrap:wrap">
  <form method="POST" action="/admin"><button class="btn ghost sm" name="clear_cache" value="1">Clear caches</button></form>
  <form method="POST" action="/admin"><button class="btn ghost sm" name="clear_inactive" value="1">Clear inactive</button></form>
  <form method="POST" action="/admin"><button class="btn danger sm" name="logout" value="1">Logout</button></form></div></div>
{% endif %}
{% if tab=='users' %}
<div class="panel"><h3>Active users ({{ users|length }})</h3><table><tr><th>User</th><th>IP</th><th>Last seen</th><th>State</th><th>Action</th></tr>
  {% for u in users %}<tr><td><code>{{ u.id }}</code></td><td>{{ u.ip }}</td><td>{{ u.last }}</td><td>{% if u.blocked %}<span class="pill off">blocked</span>{% else %}<span class="pill on">active</span>{% endif %}</td><td>{% if u.blocked %}<span class="pill off">blocked</span>{% elif u.ip and u.ip != '?' %}<form method="POST" action="/admin" style="display:inline"><input type="hidden" name="ip_address" value="{{ u.ip }}"><button class="btn danger sm" name="block_ip" value="1">Block</button></form>{% else %}<span style="color:var(--fg-faint)">—</span>{% endif %}</td></tr>{% else %}<tr><td colspan="5">none</td></tr>{% endfor %}</table></div>
{% endif %}
{% if tab=='config' %}
<div class="panel"><h3>Server config</h3><form method="POST" action="/admin"><div class="form-grid">
  <div class="field"><label>Max users</label><input type="number" name="max_users" value="{{ cfg.max_users }}"></div>
  <div class="field"><label>Max uploaders</label><input type="number" name="max_uploaders" value="{{ cfg.max_uploaders }}"></div>
  <div class="field"><label>Page size</label><input type="number" name="page_size" value="{{ cfg.page_size }}"></div>
  <label class="check"><input type="checkbox" name="allow_upload" {% if cfg.allow_upload %}checked{% endif %}> Allow uploads</label></div>
  <div style="margin-top:16px"><button class="btn" name="save_config" value="1">Save config</button></div></form></div>
{% if pending %}<div class="panel"><h3>Pending restart-required settings</h3><p>{% for k,v in pending.items() %}<code>{{ k }}={{ v }}</code> {% endfor %}</p>
  <form method="POST" action="/admin"><button class="btn ok" name="apply_restart" value="1">Apply pending & restart</button></form></div>{% endif %}
{% endif %}
{% if tab=='tokens' %}
<div class="panel"><h3>Issue temporary upload token</h3>
  <form method="POST" action="/admin" style="display:flex;gap:10px;flex-wrap:wrap">
    <input type="hidden" name="tab" value="tokens">
    <div class="field" style="flex:1;min-width:120px"><label>Max size (MB)</label><input name="token_max_mb" type="number" value="2048"></div>
    <div class="field" style="flex:1;min-width:120px"><label>Max files</label><input name="token_max_files" type="number" value="10"></div>
    <input name="token_ttl" type="number" value="3600" placeholder="TTL seconds" style="flex:1;min-width:120px">
    <input name="token_dest" placeholder="destination folder (optional)" style="flex:2;min-width:180px">
    <input name="token_custom" id="token_custom" placeholder="leave empty to auto-generate" style="flex:2;min-width:180px">
    <button class="btn ghost sm" type="button" onclick="var s='';var c='ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789';for(var i=0;i<32;i++){s+=c.charAt(Math.floor(Math.random()*c.length))}document.getElementById('token_custom').value=s"><svg class="ic"><use href="#i-refresh"/></svg> Generate random</button>
    <button class="btn sm" name="issue_token" value="1">Issue</button></form>
  <p style="color:var(--fg-faint);font-size:.85rem;margin-top:10px">Set a TTL, size and file limits and optional destination. Leave the custom token empty to auto-generate one, or use &ldquo;Generate random&rdquo; to fill a random value.</p>
  <table style="margin-top:16px"><tr><th>Token</th><th>By</th><th>Files</th><th>Size</th><th>Expires</th><th>State</th><th>Used-by</th><th>Action</th></tr>
  {% for t in tokens %}<tr><td><code style="word-break:break-all">{{ t.token }}</code> <button class="btn ghost sm" type="button" data-t="{{ t.token }}" onclick="copyToken(this)">Copy</button></td><td>{{ t.issued_by }}</td>
    <td>{{ t.files_used }}/{{ t.max_files }}</td><td>{{ t.bytes_used_mb }}/{{ t.max_mb }} MB</td><td>{{ t.expires_in }}s</td>
    <td>{% if t.revoked %}<span class="pill off">revoked</span>{% elif t.expired %}<span class="pill off">expired</span>{% else %}<span class="pill on">active</span>{% endif %}</td>
    <td>{{ t.used_by_ips|join(', ') if t.used_by_ips else '—' }}</td>
    <td>{% if not t.revoked and not t.expired %}<form method="POST" action="/admin" style="display:inline"><input type="hidden" name="tab" value="tokens"><input type="hidden" name="token" value="{{ t.token }}"><button class="btn danger sm" name="revoke_token" value="1">Revoke</button></form>{% else %}<span class="pill off">{{ t.outcome }}</span>{% endif %}</td></tr>{% else %}<tr><td colspan="8">no tokens</td></tr>{% endfor %}</table></div>
<script>
function copyToken(btn){var v=btn.getAttribute('data-t');function done(){btn.textContent='Copied';setTimeout(function(){btn.textContent='Copy';},1500);}
  if(navigator.clipboard&&navigator.clipboard.writeText){navigator.clipboard.writeText(v).then(done).catch(function(){fallback(v,done);});}else{fallback(v,done);}}
function fallback(text,cb){var ta=document.createElement('textarea');ta.value=text;ta.style.position='fixed';ta.style.opacity='0';document.body.appendChild(ta);ta.focus();ta.select();try{document.execCommand('copy');cb();}catch(e){}document.body.removeChild(ta);}
</script>
{% endif %}
{% if tab=='admins' %}
<div class="panel"><h3>Admins</h3><table><tr><th>Username</th><th></th></tr>{% for a in admins %}<tr><td>{{ a }}</td><td style="text-align:end">{% if a in protected_admins %}<span style="color:var(--fg-faint);font-size:.8rem">(protected)</span>{% elif admins|length>1 %}<form method="POST" action="/admin" style="display:inline"><input type="hidden" name="tab" value="admins"><input type="hidden" name="username" value="{{ a }}"><button class="btn danger sm" name="delete_admin" value="1">Delete</button></form>{% endif %}</td></tr>{% endfor %}</table>
  <form method="POST" action="/admin" style="display:flex;gap:10px;flex-wrap:wrap;margin-top:16px"><input type="hidden" name="tab" value="admins"><input name="username" placeholder="new admin" style="flex:1;min-width:140px"><input name="password" placeholder="password" type="password" style="flex:1;min-width:140px"><button class="btn sm" name="create_admin" value="1">Add admin</button></form></div>
{% endif %}
{% if tab=='iplist' %}
<div class="panel"><h3>Block / manage IPs</h3><form method="POST" action="/admin" style="display:flex;gap:10px;flex-wrap:wrap"><input name="ip_address" placeholder="e.g. 192.168.1.50" style="flex:1;min-width:180px"><button class="btn danger sm" name="block_ip" value="1">Block</button></form>
  <div style="margin-top:14px">{% for ip in blocked %}<span class="pill off">{{ ip }} <form method="POST" action="/admin" style="display:inline"><input type="hidden" name="ip_address" value="{{ ip }}"><button class="btn ghost sm" name="unblock_ip" value="1">x</button></form></span> {% else %}none blocked{% endfor %}</div></div>
{% endif %}
{% if tab=='logs' %}
<div class="panel"><h3>Session logs</h3><div id="logs" style="max-height:420px;overflow:auto;font-family:ui-monospace,monospace;font-size:.85rem"></div>
  <form method="POST" action="/admin" style="margin-top:12px"><button class="btn ghost sm" name="clear_logs" value="1">Clear logs</button></form></div>
<script>function loadLogs(){fetch('/api/logs?limit=200').then(r=>r.json()).then(function(d){var el=document.getElementById('logs');if(!el)return;el.innerHTML=d.logs.map(function(e){return '<div style="color:'+(e.level=='error'?'var(--err)':e.level=='warning'?'var(--warn)':'var(--fg-dim)')+'">['+e.time+'] '+e.category+'/'+e.level+': '+e.message+'</div>'}).join('')}).catch(function(){});}loadLogs();setInterval(loadLogs,5000);</script>
{% endif %}
<script>setInterval(function(){fetch('/api/live-stats').then(r=>r.json()).then(function(d){var a=document.getElementById('au');if(a)a.textContent=d.active_users;var c=document.getElementById('cpu');if(c)c.textContent=(d.cpu_percent==null?'-':Math.round(d.cpu_percent)+'%');var m=document.getElementById('ram');if(m)m.textContent=(d.ram_percent==null?'-':Math.round(d.ram_percent)+'%');}).catch(function(){});},3000);</script>
</div></body></html>"""


def render_admin(ctx):
    return render_template_string(_ADMIN.replace("%%HEAD%%", _head(ctx)).replace("%%TOPBAR%%", _TOPBAR), **ctx)


_SETUP = r"""<!DOCTYPE html><html lang="en" data-theme="dark"><head><title>Setup</title>%%HEAD%%</head>
<body dir="ltr"><div class="wrap" style="max-width:460px;margin:40px auto">
<div class="panel" style="padding:34px"><div class="brand" style="justify-content:center;margin-bottom:8px"><span class="logo"><svg class="ic"><use href="#i-shield"/></svg></span> Initial setup</div>
  <p class="center" style="color:var(--fg-dim);margin-bottom:20px">No administrator exists yet. Create one to continue.</p>
  {% if error %}<div class="note" style="color:var(--err);border-color:var(--err)">{{ error }}</div>{% endif %}
  <form method="POST" action="/setup" style="display:flex;flex-direction:column;gap:14px">
    <input name="username" placeholder="admin username" value="admin" autocomplete="username">
    <input name="password" type="password" placeholder="password (min 6 chars)" autocomplete="new-password">
    <button class="btn" type="submit">Create admin</button></form></div>
</div></body></html>"""


def render_setup(ctx):
    return render_template_string(_SETUP.replace("%%HEAD%%", _head(ctx)), **ctx)


_ERROR = r"""<!DOCTYPE html><html lang="en" data-theme="dark"><head><title>{{ code }}</title>%%HEAD%%</head>
<body dir="ltr"><div class="wrap" style="max-width:520px;margin:60px auto;text-align:center">
<div class="panel"><h3>{{ code }} · {{ name }}</h3><p style="color:var(--fg-dim)">{{ message }}</p>
  <p style="margin-top:16px"><a class="btn ghost sm" href="/">Back to library</a></p></div></div></body></html>"""


def render_error(ctx):
    return render_template_string(_ERROR.replace("%%HEAD%%", _head(ctx)), **ctx)
