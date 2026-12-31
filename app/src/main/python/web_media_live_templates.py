# -*- coding: utf-8 -*-
"""
WebMediaLive — Video Library (V3 · Premium Glassmorphism UI)
Design system applied from "MASTER UI&UX DESIGN PROMPT".
Dark glass + light glass, floating spatial surfaces, original SVG iconography,
sculpted buttons, refined typography (Inter + Vazirmatn), RTL support, micro-motion.
"""

# ---- Shared head: fonts, theme tokens, base, components, icon sprite ----
_HEAD = r"""
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=Vazirmatn:wght@400;500;600;700&display=swap" rel="stylesheet">
<style>
/* ============ DESIGN TOKENS ============ */
:root{
  --font:'Inter',system-ui,-apple-system,'Segoe UI',sans-serif;
  --font-fa:'Vazirmatn','Inter',system-ui,sans-serif;
  --r-sm:12px; --r-md:18px; --r-lg:26px; --r-xl:34px; --r-pill:999px;
  --sp:clamp(14px,3.2vw,26px);
  --dur:.22s; --ease:cubic-bezier(.22,.61,.36,1);
  --blur:22px;
}
html[data-theme="dark"]{
  --bg:#080a0f; --bg2:#0b0e15;
  --mesh1:rgba(124,107,255,.28); --mesh2:rgba(94,234,212,.16); --mesh3:rgba(255,120,180,.12);
  --glass:rgba(255,255,255,.05); --glass-2:rgba(255,255,255,.085); --glass-3:rgba(255,255,255,.13);
  --stroke:rgba(255,255,255,.10); --stroke-2:rgba(255,255,255,.20);
  --fg:#eef1f7; --fg-dim:#aab3c8; --fg-faint:#828ba0;
  --accent:#7c6bff; --accent-2:#a296ff; --accent-ink:#0a0a14;
  --ok:#4fe3c1; --warn:#ffbf5c; --err:#ff6b87;
  --shadow:0 24px 60px -20px rgba(0,0,0,.7),0 6px 20px -8px rgba(0,0,0,.5);
  --inner:inset 0 1px 0 rgba(255,255,255,.10);
}
html[data-theme="light"]{
  --bg:#e7eaf3; --bg2:#f4f6fc;
  --mesh1:rgba(124,107,255,.30); --mesh2:rgba(94,234,212,.22); --mesh3:rgba(255,140,190,.20);
  --glass:rgba(255,255,255,.66); --glass-2:rgba(255,255,255,.82); --glass-3:rgba(255,255,255,.95);
  --stroke:rgba(20,22,35,.10); --stroke-2:rgba(20,22,35,.18);
  --fg:#12141d; --fg-dim:#4c5468; --fg-faint:#69718a;
  --accent:#5b4be0; --accent-2:#6f60ff; --accent-ink:#ffffff;
  --ok:#0f9d84; --warn:#9a6413; --err:#d64563;
  --shadow:0 24px 50px -22px rgba(30,35,70,.30),0 6px 18px -8px rgba(30,35,70,.18);
  --inner:inset 0 1px 0 rgba(255,255,255,.85);
}
*{box-sizing:border-box;margin:0;padding:0}
html{-webkit-text-size-adjust:100%}
body{font-family:var(--font);background:var(--bg);color:var(--fg);min-height:100vh;
  line-height:1.55;letter-spacing:-.005em;-webkit-font-smoothing:antialiased;
  padding:clamp(10px,2.4vw,26px);position:relative;overflow-x:hidden}
body[dir="rtl"]{font-family:var(--font-fa)}
/* aurora mesh background */
body::before{content:"";position:fixed;inset:-25% -15%;z-index:-1;filter:blur(48px);opacity:1;
  background:
   radial-gradient(45% 45% at 16% 20%,var(--mesh1),transparent 62%),
   radial-gradient(42% 42% at 84% 14%,var(--mesh2),transparent 62%),
   radial-gradient(50% 50% at 72% 86%,var(--mesh3),transparent 62%),
   radial-gradient(40% 40% at 30% 90%,var(--mesh1),transparent 60%);
  animation:drift 26s var(--ease) infinite alternate}
@keyframes drift{to{transform:translate3d(2%, -2%,0) scale(1.04)}}
a{color:var(--accent-2);text-decoration:none}
svg.ic{width:1.25em;height:1.25em;stroke:currentColor;fill:none;stroke-width:1.7;stroke-linecap:round;stroke-linejoin:round;vertical-align:-.18em}

/* ============ SHELL ============ */
.wrap{max-width:1240px;margin:0 auto}
.glass{background:var(--glass);backdrop-filter:blur(var(--blur)) saturate(150%);
  -webkit-backdrop-filter:blur(var(--blur)) saturate(150%);
  border:1px solid var(--stroke);border-radius:var(--r-xl);box-shadow:var(--shadow),var(--inner)}
.topbar{display:flex;align-items:center;gap:14px;padding:14px 20px;margin-bottom:22px;
  border-radius:var(--r-lg);position:sticky;top:10px;z-index:20}
.brand{display:flex;align-items:center;gap:12px;font-weight:800;letter-spacing:-.02em;font-size:1.05rem}
.brand .logo{width:38px;height:38px;border-radius:13px;display:grid;place-items:center;color:var(--accent-ink);
  background:linear-gradient(135deg,var(--accent),var(--accent-2));box-shadow:0 8px 20px -6px var(--accent)}
.spacer{flex:1}
.iconbtn{width:42px;height:42px;border-radius:14px;display:grid;place-items:center;cursor:pointer;
  background:var(--glass-2);border:1px solid var(--stroke);color:var(--fg);transition:var(--dur) var(--ease)}
.iconbtn:hover{background:var(--glass-3);transform:translateY(-1px)}
.iconbtn:active{transform:translateY(0) scale(.96)}

/* ============ BUTTONS ============ */
.btn{display:inline-flex;align-items:center;justify-content:center;gap:9px;cursor:pointer;border:none;
  font-family:inherit;font-weight:600;font-size:.95rem;color:var(--accent-ink);
  padding:12px 22px;border-radius:var(--r-pill);
  background:linear-gradient(135deg,var(--accent),var(--accent-2));
  box-shadow:0 10px 24px -10px var(--accent),var(--inner);transition:var(--dur) var(--ease);position:relative}
.btn:hover{transform:translateY(-2px);box-shadow:0 16px 30px -12px var(--accent),var(--inner);filter:brightness(1.05)}
.btn:active{transform:translateY(0) scale(.98)}
.btn:focus-visible{outline:2px solid var(--accent-2);outline-offset:3px}
.btn.ghost{background:var(--glass-2);color:var(--fg);border:1px solid var(--stroke)}
.btn.ghost:hover{background:var(--glass-3)}
.btn.danger{background:linear-gradient(135deg,var(--err),#ff8fa6);color:#fff}
.btn.ok{background:linear-gradient(135deg,var(--ok),#7af0d6);color:#052019}
.btn.sm{padding:8px 15px;font-size:.85rem}
.btn[disabled]{opacity:.45;pointer-events:none}

/* ============ FIELDS ============ */
input,select,textarea{font-family:inherit;font-size:.95rem;color:var(--fg);width:100%;
  background:var(--glass-2);border:1px solid var(--stroke);border-radius:var(--r-md);padding:12px 15px;
  transition:var(--dur) var(--ease)}
input::placeholder{color:var(--fg-faint)}
input:focus,select:focus{outline:none;border-color:var(--accent);box-shadow:0 0 0 4px color-mix(in srgb,var(--accent) 22%,transparent)}
.search input{background:color-mix(in srgb,var(--bg) 55%,transparent);box-shadow:inset 0 2px 6px rgba(0,0,0,.18)}
html[data-theme="light"] .search input{box-shadow:inset 0 2px 6px rgba(30,35,70,.10)}
label{color:var(--fg-dim);font-size:.82rem;font-weight:600;letter-spacing:.01em}

/* ============ CARDS / PANELS ============ */
.panel{background:var(--glass);border:1px solid var(--stroke);border-radius:var(--r-lg);
  padding:var(--sp);box-shadow:var(--shadow),var(--inner);margin-bottom:18px;
  backdrop-filter:blur(14px) saturate(150%);-webkit-backdrop-filter:blur(14px) saturate(150%)}
.panel h3{font-size:.82rem;text-transform:uppercase;letter-spacing:.09em;color:var(--fg-dim);margin-bottom:14px;font-weight:700}

/* ============ VIDEO LIST ============ */
.vlist{list-style:none;display:flex;flex-direction:column;gap:10px}
.vrow{display:flex;align-items:center;gap:14px;padding:14px 18px;border-radius:var(--r-md);
  background:var(--glass);border:1px solid var(--stroke);backdrop-filter:blur(10px) saturate(140%);
  -webkit-backdrop-filter:blur(10px) saturate(140%);box-shadow:var(--inner);transition:var(--dur) var(--ease);color:var(--fg)}
.vrow:hover{transform:translateX(5px);border-color:var(--stroke-2);background:var(--glass-2)}
.vrow .thumb{width:44px;height:44px;border-radius:12px;flex:none;display:grid;place-items:center;color:var(--accent-2);
  background:var(--glass-3);border:1px solid var(--stroke)}
.vrow .name{flex:1;font-weight:600;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.vrow .meta{color:var(--fg-faint);font-size:.8rem;white-space:nowrap;font-variant-numeric:tabular-nums}
.vrow.playing{border-color:var(--accent);background:linear-gradient(90deg,color-mix(in srgb,var(--accent) 18%,transparent),transparent)}

/* ============ PLAYER ============ */
.player{border-radius:var(--r-lg);overflow:hidden;background:#000;box-shadow:var(--shadow);position:relative}
.player video{width:100%;aspect-ratio:16/9;display:block;background:#000}
.subbar{width:100%;min-height:62px;padding:14px 22px;text-align:center;color:#fff;font-weight:500;
  font-size:clamp(1rem,2.1vw,1.5rem);line-height:1.4;white-space:pre-line;
  background:linear-gradient(0deg,rgba(0,0,0,.9),rgba(0,0,0,.55));backdrop-filter:blur(6px)}
.subbar:empty::before{content:"No subtitles";color:rgba(255,255,255,.28);font-style:italic;font-size:.85em}
.pl-controls{display:flex;gap:12px;flex-wrap:wrap;margin-top:16px}
.pl-controls .ctl{display:flex;align-items:center;gap:10px;background:var(--glass);border:1px solid var(--stroke);
  padding:8px 16px;border-radius:var(--r-pill)}
.pl-controls select{width:auto;min-width:150px;background:transparent;border:none;padding:6px}
.badge{font-size:.72rem;padding:3px 9px;border-radius:var(--r-pill);background:var(--glass-3);color:var(--accent-2);font-weight:700;transition:var(--dur) var(--ease)}
a.badge:hover{background:var(--accent);color:var(--accent-ink)}
.warn{margin-top:12px;color:var(--warn);font-size:.9rem;text-align:center;min-height:1.2em}

/* ============ NAV PILLS / TABS ============ */
.pillnav{display:flex;gap:8px;flex-wrap:wrap}
.pillnav a,.tabs a{display:inline-flex;align-items:center;gap:7px;padding:9px 16px;border-radius:var(--r-pill);
  color:var(--fg-dim);border:1px solid var(--stroke);background:var(--glass);font-weight:600;font-size:.9rem;transition:var(--dur) var(--ease)}
.pillnav a:hover,.tabs a:hover{color:var(--fg);border-color:var(--stroke-2);transform:translateY(-1px)}
.pillnav a.on,.tabs a.on{color:var(--accent-ink);background:linear-gradient(135deg,var(--accent),var(--accent-2));border-color:transparent}

/* ============ STATS ============ */
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:14px;margin-bottom:18px}
.stat{background:var(--glass);border:1px solid var(--stroke);border-radius:var(--r-lg);padding:22px;text-align:center;position:relative;overflow:hidden}
.stat::after{content:"";position:absolute;inset:0;background:radial-gradient(60% 60% at 50% 0%,var(--mesh1),transparent 70%);opacity:.5}
.stat b{display:block;font-size:2rem;font-weight:800;letter-spacing:-.03em;color:var(--accent-2);position:relative;font-variant-numeric:tabular-nums}
.stat small{color:var(--fg-dim);position:relative;font-weight:600}

/* ============ TABLE ============ */
table{width:100%;border-collapse:collapse;font-size:.9rem}
th,td{text-align:start;padding:12px 14px;border-bottom:1px solid var(--stroke)}
th{color:var(--fg-faint);font-weight:700;font-size:.74rem;text-transform:uppercase;letter-spacing:.06em}
.pill{display:inline-flex;align-items:center;gap:6px;padding:4px 11px;border-radius:var(--r-pill);font-size:.76rem;font-weight:700}
.pill.on{color:var(--ok);background:color-mix(in srgb,var(--ok) 16%,transparent)}
.pill.off{color:var(--err);background:color-mix(in srgb,var(--err) 16%,transparent)}
code{background:var(--glass-3);padding:3px 9px;border-radius:9px;font-size:.85em;color:var(--accent-2);font-family:ui-monospace,monospace}

/* ============ MISC ============ */
.center{text-align:center}
.empty{color:var(--fg-dim);text-align:center;padding:60px 0}
.legacy{display:flex;align-items:center;gap:10px;padding:12px 18px;border-radius:var(--r-md);margin-bottom:18px;
  color:var(--warn);background:color-mix(in srgb,var(--warn) 12%,transparent);border:1px solid color-mix(in srgb,var(--warn) 30%,transparent)}
#global-box{margin-top:22px}
#messages{max-height:220px;overflow:auto;background:var(--glass-2);border:1px solid var(--stroke);border-radius:var(--r-md);padding:14px;margin-bottom:12px;font-family:ui-monospace,monospace;font-size:.9rem}
.form-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:16px}
.field{display:flex;flex-direction:column;gap:7px}
.check{display:flex;align-items:center;gap:11px;padding:12px 15px;background:var(--glass);border:1px solid var(--stroke);border-radius:var(--r-md);cursor:pointer}
.check input{width:auto}
.fade{animation:fade .5s var(--ease) both}
@keyframes fade{from{opacity:0;transform:translateY(10px)}to{opacity:1;transform:none}}
@media (prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}
@media (max-width:560px){
  .topbar{position:static;flex-wrap:nowrap;padding:10px 12px;gap:8px}
  .brand{font-size:.95rem}.brand .logo{width:34px;height:34px}
  .hide-sm{display:none}
  .pillnav a{padding:9px}
  .search{flex-direction:column!important}
  .search input{width:100%;min-width:0}
  .search button{width:100%}
  .pl-controls .ctl{width:100%;justify-content:space-between}
  .vrow .meta{display:none}
  .grid{grid-template-columns:repeat(2,1fr)}
}
</style>
<!-- original icon sprite -->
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
<symbol id="i-cpu" viewBox="0 0 24 24"><rect x="7" y="7" width="10" height="10" rx="2"/><path d="M10 3v2M14 3v2M10 19v2M14 19v2M3 10h2M3 14h2M19 10h2M19 14h2"/></symbol>
<symbol id="i-mem" viewBox="0 0 24 24"><rect x="4" y="7" width="16" height="10" rx="2"/><path d="M8 7v10M12 7v10M16 7v10"/></symbol>
<symbol id="i-film" viewBox="0 0 24 24"><rect x="3" y="5" width="18" height="14" rx="2.5"/><path d="M8 5v14M16 5v14M3 12h18"/></symbol>
<symbol id="i-shield" viewBox="0 0 24 24"><path d="M12 3l7 3v5c0 4.5-3 8-7 10-4-2-7-5.5-7-10V6z"/><path d="M9 12l2 2 4-4"/></symbol>
<symbol id="i-db" viewBox="0 0 24 24"><ellipse cx="12" cy="6" rx="7" ry="3"/><path d="M5 6v12c0 1.7 3.1 3 7 3s7-1.3 7-3V6"/><path d="M5 12c0 1.7 3.1 3 7 3s7-1.3 7-3"/></symbol>
<symbol id="i-plus" viewBox="0 0 24 24"><path d="M12 5v14M5 12h14"/></symbol>
<symbol id="i-trash" viewBox="0 0 24 24"><path d="M4 7h16M9 7V5h6v2M6 7l1 13h10l1-13"/></symbol>
<symbol id="i-out" viewBox="0 0 24 24"><path d="M15 4h4v16h-4"/><path d="M11 8l-4 4 4 4M7 12h9"/></symbol>
<symbol id="i-refresh" viewBox="0 0 24 24"><path d="M4 12a8 8 0 0 1 14-5l2 2M20 12a8 8 0 0 1-14 5l-2-2"/><path d="M18 4v5h-5M6 20v-5h5"/></symbol>
<symbol id="i-close" viewBox="0 0 24 24"><path d="M6 6l12 12M18 6L6 18"/></symbol>
<symbol id="i-lang" viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c3 3 3 15 0 18M12 3c-3 3-3 15 0 18"/></symbol>
</svg>
<script>
(function(){var q=new URLSearchParams(location.search);var t=q.get('theme')||localStorage.getItem('wml-theme')||'dark';document.documentElement.setAttribute('data-theme',t);})();
function toggleTheme(){var d=document.documentElement;var n=d.getAttribute('data-theme')==='dark'?'light':'dark';d.setAttribute('data-theme',n);localStorage.setItem('wml-theme',n);syncThemeIcon();}
function syncThemeIcon(){var dark=document.documentElement.getAttribute('data-theme')==='dark';var el=document.getElementById('theme-ic');if(el)el.setAttribute('href',dark?'#i-moon':'#i-sun');}
function toggleDir(){var b=document.body;var n=b.getAttribute('dir')==='rtl'?'ltr':'rtl';b.setAttribute('dir',n);localStorage.setItem('wml-dir',n);}
document.addEventListener('DOMContentLoaded',function(){var q=new URLSearchParams(location.search);var d=q.get('dir')||localStorage.getItem('wml-dir');if(d)document.body.setAttribute('dir',d);syncThemeIcon();});
</script>
"""

PAGE_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en" data-theme="dark"><head>
<title>Video Library</title>%%HEAD%%
</head><body dir="ltr">
<div class="wrap">
 <div class="topbar glass">
   <div class="brand"><span class="logo"><svg class="ic"><use href="#i-play"/></svg></span> Video Library</div>
   <div class="spacer"></div>
   <div class="pillnav">
     <a class="on" href="/"><svg class="ic"><use href="#i-home"/></svg><span class="hide-sm">Home</span></a>
     {% if allow_upload %}<a href="/upload"><svg class="ic"><use href="#i-upload"/></svg><span class="hide-sm">Upload</span></a>{% endif %}
     <a href="/settings"><svg class="ic"><use href="#i-gear"/></svg><span class="hide-sm">Settings</span></a>
     <a href="/admin"><svg class="ic"><use href="#i-lock"/></svg><span class="hide-sm">Admin</span></a>
   </div>
   <button class="iconbtn" onclick="toggleDir()" title="LTR/RTL"><svg class="ic"><use href="#i-lang"/></svg></button>
   <button class="iconbtn" onclick="toggleTheme()" title="Theme"><svg class="ic"><use id="theme-ic" href="#i-moon"/></svg></button>
 </div>

 {% if legacy %}<div class="legacy"><svg class="ic"><use href="#i-film"/></svg> Legacy-TV mode active &nbsp;·&nbsp; <a href="/toggle_legacy">Switch to Modern</a></div>{% endif %}

 <form class="search" method="GET" action="/" id="search-form" style="display:flex;gap:10px;max-width:660px;margin:0 auto 16px;flex-wrap:wrap">
   <input type="search" name="q" id="search-input" placeholder="Search by filename…  (Ctrl+K)" value="{{ query }}" autocomplete="off" style="flex:1;min-width:200px">
   <input type="hidden" name="play" value="{{ selected_video or '' }}">
   <button class="btn" type="submit"><svg class="ic"><use href="#i-search"/></svg> Search</button>
   <button class="btn ghost" type="button" id="clear-btn">Clear</button>
 </form>

 <div class="center" style="margin-bottom:18px">
   <span class="badge">{{ total }} videos</span>
   <span style="display:inline-flex;gap:6px;margin-inline-start:12px">
     {% for k,label in [('name','Name'),('date','Date'),('size','Size')] %}
       <a class="badge" style="text-decoration:none;{{ 'background:var(--accent);color:var(--accent-ink)' if sort_by==k else '' }}" href="{{ url_for('index', q=query, sort=k, dir=('asc' if (sort_by!=k or sort_dir=='desc') else 'desc')) }}">{{ label }}{% if sort_by==k %} {{ '▲' if sort_dir=='asc' else '▼' }}{% endif %}</a>
     {% endfor %}
   </span>
 </div>

 {% if files %}
   <ul class="vlist" id="video-list">
   {% for it in files %}
     <li><a class="vrow searchable" data-name="{{ it.name.lower() }}{{ ' playing' if it.name==selected_video else '' }}" href="{{ url_for('index', q=query, play=it.name, sort=sort_by, dir=sort_dir, page=page) }}#player">
       <span class="thumb"><svg class="ic"><use href="#i-film"/></svg></span>
       <span class="name">{% if prefs.show_file_extensions %}{{ it.name }}{% else %}{{ it.name.rsplit('.',1)[0] }}{% endif %}</span>
       <span class="meta">{{ it.size }} · {{ it.date }}</span>
     </a></li>
   {% endfor %}
   </ul>

   {% if pages > 1 %}
   <div class="center" style="margin:18px 0;display:flex;gap:10px;justify-content:center;align-items:center">
     <a class="btn ghost sm {{ 'disabled' if page<=1 }}" style="{{ 'opacity:.4;pointer-events:none' if page<=1 }}" href="{{ url_for('index', q=query, sort=sort_by, dir=sort_dir, page=page-1) }}">‹ Prev</a>
     <span class="badge">Page {{ page }} / {{ pages }}</span>
     <a class="btn ghost sm" style="{{ 'opacity:.4;pointer-events:none' if page>=pages }}" href="{{ url_for('index', q=query, sort=sort_by, dir=sort_dir, page=page+1) }}">Next ›</a>
   </div>
   {% endif %}

   {% if selected_video %}
   <div id="player" class="fade" style="margin-top:26px">
     <div class="player">
       <video id="main-video" controls playsinline preload="auto" {% if prefs.start_muted %}muted{% endif %} {% if prefs.loop_video %}loop{% endif %}>
         <source src="{{ url_for('play_video', filename=selected_video) }}" id="video-source"></video>
       <div id="subtitle-display" class="subbar"></div>
     </div>
     <div class="pl-controls">
       <div class="ctl"><svg class="ic" style="color:var(--accent-2)"><use href="#i-audio"/></svg>
         <select id="audio-select">{% for t in audio_tracks %}<option value="{{ t.index }}" {% if audio_param==t.index %}selected{% endif %}>{{ t.title }}{% if t.language!='und' %} ({{ t.language }}){% endif %}</option>{% endfor %}{% if not audio_tracks %}<option value="">No audio</option>{% endif %}</select></div>
       <div class="ctl"><svg class="ic" style="color:var(--accent-2)"><use href="#i-sub"/></svg>
         <select id="subtitle-select"><option value="none">None</option>
           {% for t in subtitle_tracks %}<option value="{{ t.index }}" {% if subtitle_param==t.index %}selected{% endif %} data-kind="{{ t.content_kind }}">{{ t.title }}{% if t.language!='und' %} ({{ t.language }}){% endif %}{% if t.content_kind=='full' %} ✅{% elif t.content_kind=='partial' %} ⚠️{% elif t.content_kind=='signs' %} 🔇{% elif t.content_kind=='empty' %} ⛔{% endif %}</option>{% endfor %}</select></div>
       <div class="ctl"><span id="quality-badge" class="badge">—</span></div>
     </div>
     <div class="warn" id="subtitle-warning"></div>
   </div>
   {% endif %}

   <script>
     var embeddedCues={{ embedded_cues|tojson }}, videoFilename={{ selected_video|tojson }}, prefs={{ prefs|tojson }};
     var video=document.getElementById('main-video'),source=document.getElementById('video-source'),subDisplay=document.getElementById('subtitle-display'),subSelect=document.getElementById('subtitle-select'),audioSelect=document.getElementById('audio-select'),warn=document.getElementById('subtitle-warning'),cues=embeddedCues||[];
     function updSub(){if(!video)return;var t=video.currentTime||0,x='';for(var i=0;i<cues.length;i++){if(t>=cues[i].start&&t<=cues[i].end){x=cues[i].text;break}}subDisplay.textContent=x;}
     if(video){video.addEventListener('timeupdate',updSub);video.addEventListener('seeked',updSub);}
     function parseVTT(text){var L=text.split(/\r?\n/),c=[],i=0;function pt(s){s=s.trim().replace(',','.').split(':');return s.length==3?+s[0]*3600+ +s[1]*60+ +s[2]:s.length==2?+s[0]*60+ +s[1]:+s;}while(i<L.length){var ln=L[i];if(ln.indexOf('-->')<0){i++;continue}var p=ln.split('-->');var a=pt(p[0]),b=pt(p[1].trim().split(' ')[0]);i++;var bl=[];while(i<L.length&&L[i].trim()){bl.push(L[i].trim());i++}if(bl.length)c.push({start:a,end:b,text:bl.join('\n')});i++}return c;}
     function loadSub(idx){if(idx==='none'||!idx){cues=[];subDisplay.textContent='';return;}fetch('/subtitles/'+encodeURIComponent(videoFilename)+'/'+idx+'.vtt').then(r=>r.text()).then(t=>{cues=parseVTT(t);updSub();}).catch(()=>warn.textContent='Failed to load subtitles');}
     if(subSelect)subSelect.addEventListener('change',function(){var o=this.selectedOptions[0],k=o?o.dataset.kind:'';warn.textContent=k==='signs'?'⚠️ Signs / on-screen text only.':k==='empty'?'⛔ Track appears empty.':k==='partial'?'⚠️ Partial — some dialogue missing.':'';loadSub(this.value);});
     if(audioSelect)audioSelect.addEventListener('change',function(){var s=video.currentTime;source.src='/video/'+encodeURIComponent(videoFilename)+'?audio='+this.value;video.load();video.addEventListener('loadedmetadata',function(){video.currentTime=s;},{once:true});});
     if(video){video.addEventListener('loadedmetadata',function(){var w=video.videoWidth||0,q=w>=3000?'4K':w>=2000?'1440p':w>=1600?'Full HD':w>=1200?'HD':w>=900?'720p':w>0?'SD':'—';document.getElementById('quality-badge').textContent=q+' · '+(video.videoHeight||0)+'p';});if(prefs.start_muted)video.muted=true;if(prefs.default_volume)video.volume=Math.min(1,prefs.default_volume);}
     var si=document.getElementById('search-input');
     if(si)si.addEventListener('input',function(){var v=this.value.toLowerCase();document.querySelectorAll('.searchable').forEach(function(el){el.style.display=el.dataset.name.indexOf(v)>-1?'':'none';});});
     document.getElementById('clear-btn').addEventListener('click',function(){if(si){si.value='';si.dispatchEvent(new Event('input'));}});
     document.addEventListener('keydown',function(e){if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='k'){e.preventDefault();si&&si.focus();}if(e.key==='Escape'&&si){si.value='';si.dispatchEvent(new Event('input'));}});
   </script>
 {% else %}
   <div class="empty"><svg class="ic" style="width:2.4rem;height:2.4rem;color:var(--fg-faint)"><use href="#i-film"/></svg><p style="margin-top:12px">{% if query %}No videos match “{{ query }}”.{% else %}Library is empty — add files or use Upload.{% endif %}</p></div>
 {% endif %}

 {% if textbox_enabled %}
 <div id="global-box" class="panel"><h3>💬 Global Text Box</h3><div id="messages"></div>
   <div style="display:flex;gap:10px"><input type="text" id="tb-input" placeholder="Type a message…" style="flex:1"><button class="btn" onclick="sendTB()">Send</button></div></div>
 <script src="https://cdn.socket.io/4.6.1/socket.io.min.js"></script>
 <script>var s=io();s.on('message',function(d){var m=document.getElementById('messages'),p=document.createElement('div');p.textContent=d;m.appendChild(p);m.scrollTop=m.scrollHeight;});function sendTB(){var i=document.getElementById('tb-input');if(i.value.trim()){s.send(i.value);i.value='';}}document.getElementById('tb-input').addEventListener('keypress',function(e){if(e.key==='Enter')sendTB();});</script>
 {% endif %}
</div>
</body></html>""".replace("%%HEAD%%", _HEAD).replace("prefsTheme", "'{{ prefs.theme }}'")

UPLOAD_TEMPLATE = r"""<!DOCTYPE html><html lang="en" data-theme="dark"><head><title>Upload</title>%%HEAD%%</head>
<body dir="ltr"><div class="wrap">
 <div class="topbar glass"><div class="brand"><span class="logo"><svg class="ic"><use href="#i-upload"/></svg></span> Upload</div><div class="spacer"></div>
   <div class="pillnav"><a href="/"><svg class="ic"><use href="#i-home"/></svg> Home</a></div>
   <button class="iconbtn" onclick="toggleTheme()"><svg class="ic"><use id="theme-ic" href="#i-moon"/></svg></button></div>
 <div class="panel fade"><h3>Add media</h3>
   {% if saved %}<div class="legacy" style="color:var(--ok);background:color-mix(in srgb,var(--ok) 12%,transparent);border-color:color-mix(in srgb,var(--ok) 30%,transparent)">✅ Uploaded: {% for s in saved %}<code>{{ s }}</code> {% endfor %}</div>{% endif %}
   <form method="POST" enctype="multipart/form-data">
     <label class="check" style="border-style:dashed;padding:34px;justify-content:center;flex-direction:column;gap:10px">
       <svg class="ic" style="width:2rem;height:2rem;color:var(--accent-2)"><use href="#i-upload"/></svg>
       <span>Choose video / subtitle files</span>
       <input type="file" name="files" multiple accept="video/*,.mkv,.srt,.ass,.vtt" style="border:none;background:none;padding:0">
     </label>
     <div style="margin-top:16px"><button class="btn" type="submit"><svg class="ic"><use href="#i-upload"/></svg> Upload</button></div>
   </form>
   <p style="color:var(--fg-faint);font-size:.85rem;margin-top:12px">Max ~3 GB per request.</p>
 </div>
</div></body></html>""".replace("%%HEAD%%", _HEAD).replace("prefsTheme", "'dark'")

SETTINGS_TEMPLATE = r"""<!DOCTYPE html><html lang="en" data-theme="dark"><head><title>Settings</title>%%HEAD%%</head>
<body dir="ltr"><div class="wrap">
 <div class="topbar glass"><div class="brand"><span class="logo"><svg class="ic"><use href="#i-gear"/></svg></span> Settings</div><div class="spacer"></div>
   <div class="pillnav"><a href="/"><svg class="ic"><use href="#i-home"/></svg> Library</a></div>
   <button class="iconbtn" onclick="toggleTheme()"><svg class="ic"><use id="theme-ic" href="#i-moon"/></svg></button></div>
 <form method="POST" action="/settings">
  <div class="panel fade"><h3>Appearance</h3><div class="form-grid">
    <div class="field"><label>Theme (UI default)</label><select name="theme"><option value="dark" {% if prefs.theme=='dark' %}selected{% endif %}>Dark glass</option><option value="oled" {% if prefs.theme=='oled' %}selected{% endif %}>OLED</option><option value="light" {% if prefs.theme=='light' %}selected{% endif %}>Light glass</option></select></div>
    <div class="field"><label>Font size</label><select name="font_size"><option value="small" {% if prefs.font_size=='small' %}selected{% endif %}>Small</option><option value="medium" {% if prefs.font_size=='medium' %}selected{% endif %}>Medium</option><option value="large" {% if prefs.font_size=='large' %}selected{% endif %}>Large</option></select></div>
    <div class="field"><label>Default sort</label><select name="sort_by"><option value="name" {% if prefs.sort_by=='name' %}selected{% endif %}>Name</option><option value="date" {% if prefs.sort_by=='date' %}selected{% endif %}>Date</option><option value="size" {% if prefs.sort_by=='size' %}selected{% endif %}>Size</option></select></div>
    <div class="field"><label>Items per page</label><input type="number" name="page_size" min="5" max="500" value="{{ prefs.page_size }}"></div>
    <div class="field"><label>Subtitle size (%)</label><input type="number" name="subtitle_size" min="50" max="250" value="{{ prefs.subtitle_size }}"></div>
    <div class="field"><label>Default volume (0–1)</label><input type="number" step="0.05" min="0" max="1" name="default_volume" value="{{ prefs.default_volume }}"></div>
  </div></div>
  <div class="panel fade"><h3>Playback</h3><div class="form-grid">
    <label class="check"><input type="checkbox" name="autoplay" {% if prefs.autoplay %}checked{% endif %}> Autoplay next</label>
    <label class="check"><input type="checkbox" name="loop_video" {% if prefs.loop_video %}checked{% endif %}> Loop video</label>
    <label class="check"><input type="checkbox" name="start_muted" {% if prefs.start_muted %}checked{% endif %}> Start muted</label>
    <label class="check"><input type="checkbox" name="audio_boost" {% if prefs.audio_boost %}checked{% endif %}> Audio boost</label>
    <label class="check"><input type="checkbox" name="preload_next" {% if prefs.preload_next %}checked{% endif %}> Preload next</label>
    <label class="check"><input type="checkbox" name="show_file_extensions" {% if prefs.show_file_extensions %}checked{% endif %}> Show extensions</label>
  </div></div>
  <div class="panel fade"><h3>Compatibility</h3><div class="form-grid">
    <label class="check"><input type="checkbox" name="force_h264_only" {% if prefs.force_h264_only %}checked{% endif %}> H.264/MP4 only (legacy TV)</label>
    <label class="check"><input type="checkbox" name="power_saver" {% if prefs.power_saver %}checked{% endif %}> Power-saver I/O</label>
  </div></div>
  <div style="display:flex;gap:12px;justify-content:center;margin:8px 0 20px"><button class="btn" type="submit"><svg class="ic"><use href="#i-shield"/></svg> Save settings</button><a class="btn ghost" href="/">Cancel</a></div>
 </form>
</div></body></html>""".replace("%%HEAD%%", _HEAD).replace("prefsTheme", "'{{ prefs.theme }}'")

ADMIN_LOGIN_TEMPLATE = r"""<!DOCTYPE html><html lang="en" data-theme="dark"><head><title>Admin Login</title>%%HEAD%%</head>
<body dir="ltr"><div class="wrap" style="max-width:420px;margin:40px auto">
 <div class="panel fade" style="padding:34px"><div class="brand" style="justify-content:center;margin-bottom:8px"><span class="logo"><svg class="ic"><use href="#i-lock"/></svg></span> Admin</div>
   <p class="center" style="color:var(--fg-dim);margin-bottom:20px">Sign in to manage the server</p>
   {% if error %}<div class="legacy" style="color:var(--err);background:color-mix(in srgb,var(--err) 12%,transparent);border-color:color-mix(in srgb,var(--err) 30%,transparent)">{{ error }}</div>{% endif %}
   <form method="POST" style="display:flex;flex-direction:column;gap:14px">
     <input name="username" placeholder="username" autocomplete="username">
     <input name="password" type="password" placeholder="password" autocomplete="current-password">
     <button class="btn" type="submit" name="login" value="1"><svg class="ic"><use href="#i-shield"/></svg> Login</button></form>
   <div class="center" style="margin-top:18px"><a href="/">← Back to library</a></div>
 </div>
</div></body></html>""".replace("%%HEAD%%", _HEAD).replace("prefsTheme", "'dark'")

ADMIN_TEMPLATE = r"""<!DOCTYPE html><html lang="en" data-theme="dark"><head><title>Admin Panel</title>%%HEAD%%</head>
<body dir="ltr"><div class="wrap">
 <div class="topbar glass"><div class="brand"><span class="logo"><svg class="ic"><use href="#i-shield"/></svg></span> Admin · {{ admin_user }}</div><div class="spacer"></div>
   <div class="pillnav"><a href="/"><svg class="ic"><use href="#i-home"/></svg> Library</a></div>
   <button class="iconbtn" onclick="toggleTheme()"><svg class="ic"><use id="theme-ic" href="#i-moon"/></svg></button></div>
 <div class="tabs" style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:20px">
   {% for t,ic,lbl in [('dashboard','i-db','Dashboard'),('users','i-users','Users'),('config','i-gear','Config'),('admins','i-shield','Admins'),('iplist','i-lock','IP list')] %}
     <a class="{{ 'on' if tab==t }}" href="?tab={{ t }}"><svg class="ic"><use href="#{{ ic }}"/></svg> {{ lbl }}</a>
   {% endfor %}
 </div>

 {% if tab=='dashboard' %}
 <div class="grid fade">
   <div class="stat"><b id="au">{{ stats.active_users }}</b><small>Active users</small></div>
   <div class="stat"><b>{{ stats.videos }}</b><small>Videos</small></div>
   <div class="stat"><b id="cpu">{{ stats.cpu_percent if stats.cpu_percent is not none else '-' }}</b><small>CPU %</small></div>
   <div class="stat"><b id="ram">{{ stats.ram_percent if stats.ram_percent is not none else '-' }}</b><small>RAM %</small></div>
 </div>
 <div class="panel"><h3>LAN URLs</h3><p>{% for ip in stats.ips %}<code>http://{{ ip }}:{{ port }}</code> {% else %}<span style="color:var(--fg-faint)">none</span>{% endfor %}</p></div>
 <div class="panel"><h3>Actions</h3><div style="display:flex;gap:10px;flex-wrap:wrap">
   <form method="POST"><button class="btn ghost sm" name="clear_cache" value="1"><svg class="ic"><use href="#i-refresh"/></svg> Clear caches</button></form>
   <form method="POST"><button class="btn ghost sm" name="clear_inactive" value="1"><svg class="ic"><use href="#i-users"/></svg> Clear inactive</button></form>
   <form method="POST"><button class="btn danger sm" name="logout" value="1"><svg class="ic"><use href="#i-out"/></svg> Logout</button></form>
 </div></div>
 {% endif %}

 {% if tab=='users' %}
 <div class="panel fade"><h3>Active users ({{ users|length }})</h3>
   <table><tr><th>User</th><th>IP</th><th>Last seen</th><th>State</th></tr>
   {% for u in users %}<tr><td><code>{{ u.id }}</code></td><td>{{ u.ip }}</td><td>{{ u.last }}</td><td>{% if u.blocked %}<span class="pill off">blocked</span>{% else %}<span class="pill on">active</span>{% endif %}</td></tr>{% else %}<tr><td colspan="4" style="color:var(--fg-faint)">none</td></tr>{% endfor %}</table></div>
 {% endif %}

 {% if tab=='config' %}
 <div class="panel fade"><h3>Server config</h3><form method="POST"><div class="form-grid">
   <div class="field"><label>Max users</label><input type="number" name="max_users" value="{{ cfg.max_users }}"></div>
   <div class="field"><label>Max uploaders</label><input type="number" name="max_uploaders" value="{{ cfg.max_uploaders }}"></div>
   <div class="field"><label>Page size</label><input type="number" name="page_size" value="{{ cfg.page_size }}"></div>
   <label class="check"><input type="checkbox" name="allow_upload" {% if cfg.allow_upload %}checked{% endif %}> Allow uploads</label>
 </div><div style="margin-top:16px"><button class="btn" name="save_config" value="1"><svg class="ic"><use href="#i-shield"/></svg> Save config</button></div></form></div>
 {% endif %}

 {% if tab=='admins' %}
 <div class="panel fade"><h3>Admins</h3>
   <table><tr><th>Username</th><th></th></tr>{% for a in admins %}<tr><td>{{ a }}</td><td style="text-align:end">{% if admins|length>1 %}<form method="POST" style="display:inline"><input type="hidden" name="username" value="{{ a }}"><button class="btn danger sm" name="delete_admin" value="1"><svg class="ic"><use href="#i-trash"/></svg></button></form>{% endif %}</td></tr>{% endfor %}</table>
   <form method="POST" style="display:flex;gap:10px;flex-wrap:wrap;margin-top:16px"><input name="username" placeholder="new admin" style="flex:1;min-width:140px"><input name="password" placeholder="password" type="password" style="flex:1;min-width:140px"><button class="btn sm" name="create_admin" value="1"><svg class="ic"><use href="#i-plus"/></svg> Add admin</button></form></div>
 {% endif %}

 {% if tab=='iplist' %}
 <div class="panel fade"><h3>Block / manage IPs</h3>
   <form method="POST" style="display:flex;gap:10px;flex-wrap:wrap"><input name="ip_address" placeholder="e.g. 192.168.1.50" style="flex:1;min-width:180px"><button class="btn danger sm" name="block_ip" value="1"><svg class="ic"><use href="#i-close"/></svg> Block</button></form>
   <div style="margin-top:14px">{% for ip in blocked %}<span class="pill off">{{ ip }} <form method="POST" style="display:inline"><input type="hidden" name="ip_address" value="{{ ip }}"><button class="btn ghost sm" name="unblock_ip" value="1" style="padding:2px 8px">✕</button></form></span> {% else %}<span style="color:var(--fg-faint)">none blocked</span>{% endfor %}</div></div>
 {% endif %}

 <script>setInterval(function(){fetch('/api/live-stats').then(r=>r.json()).then(function(d){var a=document.getElementById('au');if(a)a.textContent=d.active_users;var c=document.getElementById('cpu');if(c)c.textContent=(d.cpu_percent==null?'-':d.cpu_percent);var m=document.getElementById('ram');if(m)m.textContent=(d.ram_percent==null?'-':d.ram_percent);}).catch(function(){});},3000);</script>
</div></body></html>""".replace("%%HEAD%%", _HEAD).replace("prefsTheme", "'dark'")
