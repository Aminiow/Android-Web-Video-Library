# -*- coding: utf-8 -*-
"""
ui_legacy.py — The DEFAULT interface (V4 §2, "legacy").

Deliberately conservative so it works on old TV browsers and with a remote
(D-pad friendly): plain HTML tables, minimal inline CSS, NO css variables, NO
backdrop-filter, NO flex/grid-heavy layout, large readable text, minimal JS, and
a logical top-to-bottom focus order (no hover-only controls).

Functionality is real: browse, search, play, audio switch, subtitle switch and
an upload link. Audio/subtitle switching is SERVER-driven (the page reloads with
?play=&audio=/&subtitle= so the backend remuxes / extracts and re-renders),
which is the most compatible path for weak TV decoders.

Player layout is ported from web_media_live_3.5.3.py: video with a full-width
subtitle display panel flush underneath, plus native HTML5 <track> for the
selected embedded subtitle (both native and server-rendered panels present).
A sticky top bar carries a HIDE button (collapses the bar, reveals a floating
restore button) and a STRETCH button that expands the video+subtitle region to
fill the whole page. State persists in localStorage. Stretch uses the
Fullscreen API when available and a plain position:fixed inset fallback
otherwise (the fallback is what the legacy TV browser relies on).

Render functions take the same context dict as ui_modern.
"""
from flask import render_template_string

_STYLE = r"""
<style>
body{background:#101418;color:#f2f2f2;font-family:Arial,Helvetica,sans-serif;font-size:20px;
  margin:0;padding:16px;line-height:1.5}
a{color:#ffd15c}
h1{font-size:30px;margin:0 0 10px 0}
h2{font-size:24px;margin:18px 0 8px 0}
table{border-collapse:collapse;width:100%}
th,td{border:1px solid #3a444d;padding:12px 14px;text-align:left;font-size:20px}
th{background:#1c252c}
tr.playing{background:#243039}
input,select,button{font-size:20px;padding:10px;margin:4px 0;color:#101418;background:#f2f2f2;border:2px solid #3a444d}
button{cursor:pointer;background:#ffd15c;border:2px solid #a97f1f;color:#101418;font-weight:bold}
button:focus,input:focus,select:focus,a:focus{outline:4px solid #59a7ff}
video{width:100%;max-width:900px;background:#000;border:3px solid #3a444d}
.bar{margin:10px 0}
.toplinks a{margin-right:18px;font-size:20px}
.note{background:#2a2416;border:2px solid #a97f1f;padding:10px;margin:10px 0}
.err{background:#2a1616;border:2px solid #a94b4b;padding:10px;margin:10px 0}
.subbox{min-height:44px;background:#000;color:#fff;padding:10px;text-align:center;font-size:24px;border:2px solid #3a444d}
.pager a{margin:0 6px}
.small{font-size:16px;color:#b9c2c9}
/* Requirement 2: full filenames, wrap, never clipped */
.fname{word-break:break-word;overflow-wrap:anywhere;white-space:normal}
/* Player region: video + subtitle stack flush, full width (ported from 3.5.3) */
#stretch-region{width:100%;max-width:100%;background:#000;border:3px solid #3a444d}
#stretch-region video{display:block;width:100%;max-width:100%;height:auto;background:#000;border:0}
#stretch-region .subbox{width:100%;box-sizing:border-box;border-left:0;border-right:0;border-bottom:0}
/* Requirement 4: sticky top bar for the player page */
.playerbar{position:sticky;top:0;z-index:50;background:#1c252c;border:2px solid #3a444d;padding:10px 12px;margin:0 0 14px 0}
.playerbar .pb-title{font-size:22px;font-weight:bold;color:#ffd15c;display:inline-block;max-width:60%;vertical-align:middle;word-break:break-word;overflow-wrap:anywhere;white-space:normal}
.playerbar .pb-btns{float:right}
.playerbar button{margin:0 0 0 8px}
.clearfix{clear:both}
/* floating restore button (revealed when the bar is hidden) */
#restore-btn{display:none;position:fixed;top:10px;right:10px;z-index:60}
/* exit-stretch button lives inside the region, shown only while stretched */
#exit-stretch{display:none}
/* Stretch via CSS fixed-inset fallback (used by legacy TV browsers) */
body.stretched{overflow:hidden}
body.stretched #stretch-region{position:fixed;top:0;left:0;width:100%;height:100%;margin:0;border:0;z-index:9999;background:#000}
body.stretched #stretch-region video{height:62%;width:100%}
body.stretched #stretch-region .subbox{position:absolute;bottom:0;left:0;width:100%;font-size:28px}
body.stretched #stretch-region #exit-stretch{display:inline-block;position:absolute;top:10px;right:10px;z-index:10000}
</style>
"""

_TOP = r"""
<div class="toplinks">
  <a href="/">Library</a>
  {% if allow_upload %}<a href="/upload">Upload</a>{% endif %}
  <a href="/settings">Settings</a>
  <a href="/admin">Admin</a>
  <a href="{{ toggle_url }}">{{ toggle_label }}</a>
</div>
<hr>
"""

# Shared plain-JS controller for the sticky bar (hide/restore) and the stretch
# toggle (Fullscreen API when available, position:fixed fallback otherwise).
# Null-guarded so it is harmless on pages without a player. State persists in
# localStorage. No modern syntax beyond ES5 (var, function, addEventListener).
_CONTROL_JS = r"""
<script>
(function(){
  var KH='wml-legacy-topbar-hidden', KS='wml-legacy-stretched';
  function get(k){try{return localStorage.getItem(k);}catch(e){return null;}}
  function set(k,v){try{localStorage.setItem(k,v);}catch(e){}}
  var bar=document.getElementById('playerbar');
  var restore=document.getElementById('restore-btn');
  var region=document.getElementById('stretch-region');
  var stretchBtn=document.getElementById('stretch-btn');
  var exitBtn=document.getElementById('exit-stretch');

  function setBarHidden(h){
    if(bar){bar.style.display=h?'none':'';}
    if(restore){restore.style.display=h?'inline-block':'none';}
    set(KH,h?'1':'0');
  }
  function isFs(){return !!(document.fullscreenElement||document.webkitFullscreenElement||document.msFullscreenElement);}
  function reqFs(el){var f=el.requestFullscreen||el.webkitRequestFullscreen||el.msRequestFullscreen;if(f){try{f.call(el);}catch(e){}}}
  function exitFs(){var f=document.exitFullscreen||document.webkitExitFullscreen||document.msExitFullscreen;if(f&&isFs()){try{f.call(document);}catch(e){}}}
  function setStretched(on){
    var b=document.body;
    if(on){ if((' '+b.className+' ').indexOf(' stretched ')<0){b.className+=' stretched';} if(region){reqFs(region);} }
    else { b.className=(' '+b.className+' ').replace(' stretched ',' ').replace(/^\s+|\s+$/g,''); exitFs(); }
    set(KS,on?'1':'0');
  }
  if(stretchBtn){stretchBtn.onclick=function(){setStretched((' '+document.body.className+' ').indexOf(' stretched ')<0);};}
  if(exitBtn){exitBtn.onclick=function(){setStretched(false);};}
  document.addEventListener('fullscreenchange',function(){if(!isFs()){var b=document.body;b.className=(' '+b.className+' ').replace(' stretched ',' ').replace(/^\s+|\s+$/g,'');set(KS,'0');}});
  document.addEventListener('webkitfullscreenchange',function(){if(!isFs()){var b=document.body;b.className=(' '+b.className+' ').replace(' stretched ',' ').replace(/^\s+|\s+$/g,'');set(KS,'0');}});
  document.addEventListener('keydown',function(e){if(e.key==='Escape'&&(' '+document.body.className+' ').indexOf(' stretched ')>=0){setStretched(false);}});
  // restore persisted state on load
  setBarHidden(get(KH)==='1');
  if(get(KS)==='1'){setStretched(true);}
})();
</script>
"""

_INDEX = r"""<!DOCTYPE html><html lang="en"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Video Library</title>""" + _STYLE + r"""</head><body>
<h1>Video Library</h1>
""" + _TOP + r"""
{% if pending_restart %}<div class="note">Some server settings are pending a restart: {{ pending_keys }}</div>{% endif %}
<form method="GET" action="/" class="bar">
  <label for="q">Search:</label>
  <input id="q" type="text" name="q" value="{{ query }}" size="30">
  <button type="submit">Search</button>
</form>
<p class="small">{{ total }} videos</p>
<p class="small">Sort:
  <a href="/?q={{ query }}&sort=name">Name</a> |
  <a href="/?q={{ query }}&sort=date">Date</a> |
  <a href="/?q={{ query }}&sort=size">Size</a>
</p>
{% if files %}
<table>
  <tr><th>Name</th><th>Size</th><th>Date</th></tr>
  {% for it in files %}
  <tr{% if it.name==selected_video %} class="playing" id="selected-video"{% endif %}>
    <td class="fname"><a href="/?play={{ it.name|urlencode }}">{{ it.name }}</a></td>
    <td>{{ it.size }}</td><td>{{ it.date }}</td></tr>
  {% endfor %}
</table>
{% if pages > 1 %}
<p class="pager">
  {% if page > 1 %}<a href="/?q={{ query }}&page={{ page-1 }}">Previous</a>{% endif %}
  Page {{ page }} of {{ pages }}
  {% if page < pages %}<a href="/?q={{ query }}&page={{ page+1 }}">Next</a>{% endif %}
</p>
{% endif %}
{% else %}
<p>No videos found. {% if query %}Try a different search.{% else %}Add files or use Upload.{% endif %}</p>
{% endif %}

{% if selected_video %}
<div id="playerbar" class="playerbar">
  <span class="pb-btns">
    <button type="button" id="stretch-btn">Stretch / Fullscreen</button>
    <button type="button" id="hide-bar-btn" onclick="(function(){var b=document.getElementById('playerbar'),r=document.getElementById('restore-btn');try{localStorage.setItem('wml-legacy-topbar-hidden','1');}catch(e){}b.style.display='none';r.style.display='inline-block';})()">Hide bar</button>
  </span>
  <span class="pb-title">Now playing: {{ selected_video }}</span>
  <div class="clearfix"></div>
</div>
<button type="button" id="restore-btn" onclick="(function(){var b=document.getElementById('playerbar'),r=document.getElementById('restore-btn');try{localStorage.setItem('wml-legacy-topbar-hidden','0');}catch(e){}b.style.display='';r.style.display='none';})()">Show bar</button>

{% set ssel = none %}{% for t in subtitle_tracks %}{% if t.index == subtitle_param %}{% set ssel = t %}{% endif %}{% endfor %}
<div id="stretch-region">
  <video id="main-video" src="/video/{{ selected_video|urlencode }}{{ ('?audio=' ~ audio_param) if audio_param is not none else '' }}" controls preload="auto">
    {% if subtitle_param is not none and subtitle_param != 'none' %}<track kind="subtitles" src="/subtitles/{{ selected_video|urlencode }}/{{ subtitle_param }}.vtt" srclang="{{ ssel.language if ssel else 'und' }}" label="{{ ssel.title if ssel else 'Subtitles' }}" title="{{ ssel.title if ssel else 'Subtitles' }}" default>{% endif %}
    Your browser does not support HTML5 video.
  </video>
  <div id="subtitle-display" class="subbox">&nbsp;</div>
  <button type="button" id="exit-stretch">Exit fullscreen</button>
</div>

<form method="GET" action="/" class="bar">
  <input type="hidden" name="play" value="{{ selected_video }}">
  {% if audio_param is not none %}<input type="hidden" name="audio" value="{{ audio_param }}">{% endif %}
  <label for="audio">Audio track:</label>
  <select id="audio" name="audio">
    {% for t in audio_tracks %}<option value="{{ t.index }}" {% if audio_param==t.index %}selected{% endif %}>{{ t.title }}{% if t.language!='und' %} ({{ t.language }}){% endif %}</option>{% endfor %}
    {% if not audio_tracks %}<option value="">No audio tracks</option>{% endif %}
  </select>
  <label for="subtitle">Subtitle:</label>
  <select id="subtitle" name="subtitle">
    <option value="none">None</option>
    {% for t in subtitle_tracks %}<option value="{{ t.index }}" {% if subtitle_param==t.index %}selected{% endif %}>{{ t.title }}{% if t.language!='und' %} ({{ t.language }}){% endif %}</option>{% endfor %}
    {% for e in external_subs %}<option value="ext:{{ e.name }}">{{ e.name }}</option>{% endfor %}
  </select>
  <button type="submit">Apply</button>
</form>
{% if subtitle_param is not none %}<p class="small">Subtitles are rendered server-side from the selected track, and also exposed to the player as a native track when the browser supports it.</p>{% endif %}
<p class="bar">
  <button type="button" onclick="window.scrollTo(0,0)">Back to top</button>
  <button type="button" onclick="var e=document.getElementById('selected-video'); if(e){e.scrollIntoView();}">Back to selected</button>
</p>
<script>
var cues={{ embedded_cues|tojson }};
var v=document.getElementById('main-video'),d=document.getElementById('subtitle-display');
function upd(){if(!v)return;var t=v.currentTime||0,x='';for(var i=0;i<cues.length;i++){if(t>=cues[i].start&&t<=cues[i].end){x=cues[i].text;break}}d.textContent=x||' ';}
if(v){v.addEventListener('timeupdate',upd);v.addEventListener('seeked',upd);}
</script>
""" + _CONTROL_JS + r"""
{% endif %}

{% if textbox_enabled %}
<h2>Global Text Box</h2>
<div id="messages" class="subbox" style="text-align:left;height:160px;overflow:auto"></div>
<form onsubmit="sendTB();return false" class="bar">
  <input id="tb-name" type="text" size="16" placeholder="Your name">
  <input id="tb-input" type="text" size="40" placeholder="Type a message">
  <button type="submit">Send</button>
</form>
<script src="https://cdn.socket.io/4.6.1/socket.io.min.js"></script>
<script>
(function(){
  var NK='wml-tb-name';
  var nameEl=document.getElementById('tb-name');
  try{var sv=localStorage.getItem(NK);if(sv&&nameEl){nameEl.value=sv;}}catch(e){}
  if(nameEl){nameEl.onchange=function(){try{localStorage.setItem(NK,nameEl.value);}catch(e){}};}
  var s=io();
  s.on('message',function(x){
    var m=document.getElementById('messages');if(!m)return;
    var nm='?',tx='',tm='';
    if(x&&typeof x==='object'){nm=x.name||'?';tx=x.text==null?'':x.text;tm=x.time||'';}
    else{tx=(x==null?'':String(x));}
    var line=document.createElement('div');
    var pre=document.createElement('span');pre.textContent='['+tm+'] ';
    var b=document.createElement('b');b.textContent=nm;
    line.appendChild(pre);line.appendChild(b);line.appendChild(document.createTextNode(': '+tx));
    m.appendChild(line);m.scrollTop=m.scrollHeight;
  });
  window.sendTB=function(){
    var i=document.getElementById('tb-input');if(!i||!i.value.trim()){return;}
    var nEl=document.getElementById('tb-name');
    var nm=(nEl&&nEl.value.trim())?nEl.value.trim():'Anonymous';
    try{localStorage.setItem(NK,nm);}catch(e){}
    s.send({name:nm,text:i.value});
    i.value='';
  };
})();
</script>
{% endif %}
</body></html>"""


def render_index(ctx):
    return render_template_string(_INDEX, **ctx)


_UPLOAD = r"""<!DOCTYPE html><html lang="en"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Upload</title>""" + _STYLE + r"""</head><body>
<h1>Upload</h1>
<div class="toplinks"><a href="/">Library</a> <a href="{{ toggle_url }}">{{ toggle_label }}</a></div><hr>
{% if message %}<div class="err">{{ message }}</div>{% endif %}
{% if saved %}<div class="note">Uploaded: {% for s in saved %}<span class="fname">{{ s }}</span> {% endfor %}</div>{% endif %}
<form method="POST" action="/upload" enctype="multipart/form-data" id="upform">
  <input type="hidden" name="token" id="tokfield" value="{{ token or '' }}">
  <p>Upload token:</p>
  <input type="text" id="tok" size="40" placeholder="Enter upload token" value="{{ token or '' }}">
  <button type="button" id="verifybtn">Verify token</button>
  <div id="tdetail" class="small"></div>
  <p>Select video file(s):</p>
  <input type="file" name="files" id="files" multiple accept="video/*,.mkv,.mp4,.webm">
  <button type="button" id="clearbtn">Clear</button>
  <ul id="filelist" style="list-style:none;padding-left:0"></ul>
  <div id="prog"></div>
  <p><button type="submit" id="upbtn" disabled>Upload</button></p>
</form>
<p class="small">Admin uploads only, unless a valid temporary upload token is provided. Without JavaScript the form posts all selected files at once.</p>
<script>
(function(){
  function $(id){return document.getElementById(id);}
  var verified=false, chosen=[], uploading=false, complete=false;
  function badReason(t){var k=['Rejected','busy','revoked','Invalid'];for(var i=0;i<k.length;i++){if(t&&t.indexOf(k[i])>=0){return true;}}return false;}
  function refreshUp(){var b=$('upbtn');if(b){b.disabled=!(verified&&chosen.length>0);}}
  function renderList(){
    var ul=$('filelist');if(!ul)return;ul.innerHTML='';
    for(var i=0;i<chosen.length;i++){
      var li=document.createElement('li');li.className='fname';
      var span=document.createElement('span');span.textContent=chosen[i].name;
      var x=document.createElement('button');x.type='button';x.className='small';x.textContent='×';
      x.setAttribute('data-i',String(i));
      x.onclick=function(){var idx=parseInt(this.getAttribute('data-i'),10);chosen.splice(idx,1);renderList();refreshUp();};
      li.appendChild(x);li.appendChild(document.createTextNode(' '+chosen[i].name));
      ul.appendChild(li);
    }
    refreshUp();
  }
  function verify(){
    var tk=$('tok').value;$('tokfield').value=tk;
    var td=$('tdetail');
    if(!tk){td.textContent='Enter a token first.';return;}
    td.textContent='Verifying...';
    fetch('/api/upload-token/verify?token='+encodeURIComponent(tk)).then(function(r){return r.json()}).then(function(d){
      if(!d.valid){td.innerHTML='<span class="err" style="display:inline-block">Invalid token'+(d.reason?(' — '+d.reason):'')+'</span>';verified=false;refreshUp();return;}
      verified=true;
      td.innerHTML='Valid. Files left: '+(d.files_left==null?'-':d.files_left)+
        ' &middot; MB left: '+(d.remaining_mb==null?'-':d.remaining_mb)+
        ' &middot; Expires in: '+(d.expires_in==null?'-':(d.expires_in+'s'))+
        ' &middot; Destination: '+(d.dest||'default');
      var vb=$('verifybtn');if(vb){vb.disabled=true;}
      var ti=$('tok');if(ti){ti.disabled=true;}
      refreshUp();
    }).catch(function(){td.textContent='Verify failed.';verified=false;refreshUp();});
  }
  var vb=$('verifybtn');if(vb){vb.onclick=verify;}
  var inp=$('files');
  if(inp){inp.onchange=function(){
    if(!inp.files){return;}
    for(var i=0;i<inp.files.length;i++){chosen.push(inp.files[i]);}
    try{inp.value='';}catch(e){}
    renderList();
  };}
  var cb=$('clearbtn');if(cb){cb.onclick=function(){chosen=[];renderList();};}
  function cancelPartial(){
    if(uploading && !complete){
      try{
        var fd=new FormData();fd.append('token',$('tokfield').value||$('tok').value);
        navigator.sendBeacon('/upload/cancel',fd);
      }catch(e){}
    }
  }
  window.onbeforeunload=function(){cancelPartial();};
  window.addEventListener('pagehide',cancelPartial);
  var form=$('upform');
  if(form && window.XMLHttpRequest){
    form.onsubmit=function(ev){
      ev.preventDefault();
      if(!verified || chosen.length===0){return false;}
      var tk=$('tok').value;$('tokfield').value=tk;
      var prog=$('prog');prog.innerHTML='';
      uploading=true;complete=false;
      var btn=$('upbtn');if(btn){btn.disabled=true;}
      function line(f){var d=document.createElement('div');d.className='fname';d.textContent=f.name+' — 0%';prog.appendChild(d);return d;}
      function next(idx){
        if(idx>=chosen.length){complete=true;uploading=false;prog.appendChild(document.createTextNode('Upload complete (token revoked)'));return;}
        var f=chosen[idx];var el=line(f);
        var fd=new FormData();fd.append('token',tk);fd.append('files',f);
        if(idx===chosen.length-1){fd.append('final','1');}
        var xhr=new XMLHttpRequest();
        xhr.open('POST','/upload',true);
        xhr.upload.onprogress=function(e){if(e.lengthComputable){el.textContent=f.name+' — '+Math.round((e.loaded/e.total)*100)+'%';}};
        xhr.onload=function(){
          if(xhr.status===200 && !badReason(xhr.responseText)){el.textContent=f.name+' — 100%';}
          else{el.textContent=f.name+' — failed';}
          next(idx+1);
        };
        xhr.onerror=function(){el.textContent=f.name+' — failed';next(idx+1);};
        xhr.send(fd);
      }
      next(0);
      return false;
    };
  }
})();
</script>
</body></html>"""


def render_upload(ctx):
    return render_template_string(_UPLOAD, **ctx)


_SETTINGS = r"""<!DOCTYPE html><html lang="en"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Settings</title>""" + _STYLE + r"""</head><body>
<h1>Settings</h1>
<div class="toplinks"><a href="/">Library</a> <a href="{{ toggle_url }}">{{ toggle_label }}</a></div><hr>
<form method="POST" action="/settings">
  <p>Items per page:<br><input type="number" name="page_size" min="5" max="500" value="{{ prefs.page_size }}"></p>
  <p>Subtitle size (%):<br><input type="number" name="subtitle_size" min="50" max="250" value="{{ prefs.subtitle_size }}"></p>
  <p><label><input type="checkbox" name="autoplay" {% if prefs.autoplay %}checked{% endif %}> Autoplay next</label></p>
  <p><label><input type="checkbox" name="start_muted" {% if prefs.start_muted %}checked{% endif %}> Start muted</label></p>
  <p><label><input type="checkbox" name="force_h264_only" {% if prefs.force_h264_only %}checked{% endif %}> H.264/MP4 only</label></p>
  <p><button type="submit">Save</button> <a href="/">Cancel</a></p>
</form>
</body></html>"""


def render_settings(ctx):
    return render_template_string(_SETTINGS, **ctx)


_ADMIN_LOGIN = r"""<!DOCTYPE html><html lang="en"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Admin Login</title>""" + _STYLE + r"""</head><body>
<h1>Admin Login</h1>
<div class="toplinks"><a href="/">Library</a></div><hr>
{% if error %}<div class="err">{{ error }}</div>{% endif %}
<form method="POST" action="/admin">
  <p>Username:<br><input name="username" autocomplete="username"></p>
  <p>Password:<br><input name="password" type="password" autocomplete="current-password"></p>
  <p><button type="submit" name="login" value="1">Login</button></p>
</form>
</body></html>"""


def render_admin_login(ctx):
    return render_template_string(_ADMIN_LOGIN, **ctx)


_ADMIN = r"""<!DOCTYPE html><html lang="en"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Admin</title>""" + _STYLE + r"""</head><body>
<h1>Admin &middot; {{ admin_user }}</h1>
<div class="toplinks">
  <a href="/admin?tab=dashboard">Dashboard</a>
  <a href="/admin?tab=users">Users</a>
  <a href="/admin?tab=config">Config</a>
  <a href="/admin?tab=tokens">Tokens</a>
  <a href="/admin?tab=admins">Admins</a>
  <a href="/admin?tab=iplist">IP list</a>
  <a href="/admin?tab=logs">Logs</a>
  <a href="/">Library</a>
</div><hr>
{% if admin_msg %}<div class="note">{{ admin_msg }}</div>{% endif %}
{% if tab=='dashboard' %}
<table><tr><th>Active users</th><th>Videos</th><th>CPU %</th><th>RAM %</th></tr>
<tr><td id="au">{{ stats.active_users }}</td><td>{{ stats.videos }}</td>
<td id="cpu">{{ (stats.cpu_percent|round|int) if stats.cpu_percent is not none else '-' }}%</td>
<td id="ram">{{ (stats.ram_percent|round|int) if stats.ram_percent is not none else '-' }}%</td></tr></table>
<h2>LAN URLs</h2><p>{% for ip in stats.ips %}http://{{ ip }}:{{ port }} &nbsp; {% else %}none{% endfor %}</p>
<form method="POST" action="/admin"><p><button name="clear_cache" value="1">Clear caches</button>
  <button name="clear_inactive" value="1">Clear inactive</button>
  <button name="logout" value="1">Logout</button></p></form>
{% endif %}
{% if tab=='users' %}
<table><tr><th>User</th><th>IP</th><th>Last seen</th><th>State</th><th>Action</th></tr>
{% for u in users %}<tr><td>{{ u.id }}</td><td>{{ u.ip }}</td><td>{{ u.last }}</td><td>{{ 'blocked' if u.blocked else 'active' }}</td><td>{% if u.blocked %}<span>blocked</span>{% elif u.ip and u.ip != '?' %}<form method="POST" action="/admin" style="display:inline"><input type="hidden" name="ip_address" value="{{ u.ip }}"><button name="block_ip" value="1">Block</button></form>{% else %}<span class="small">—</span>{% endif %}</td></tr>{% else %}<tr><td colspan="5">none</td></tr>{% endfor %}</table>
{% endif %}
{% if tab=='config' %}
<form method="POST" action="/admin">
  <p>Max users:<br><input type="number" name="max_users" value="{{ cfg.max_users }}"></p>
  <p>Max uploaders:<br><input type="number" name="max_uploaders" value="{{ cfg.max_uploaders }}"></p>
  <p>Page size:<br><input type="number" name="page_size" value="{{ cfg.page_size }}"></p>
  <p><label><input type="checkbox" name="allow_upload" {% if cfg.allow_upload %}checked{% endif %}> Allow uploads</label></p>
  <p><button name="save_config" value="1">Save config</button></p></form>
{% if pending %}<div class="note">Pending restart: {% for k,v in pending.items() %}{{ k }}={{ v }} {% endfor %}
  <form method="POST" action="/admin"><p><button name="apply_restart" value="1">Apply pending &amp; restart</button></p></form></div>{% endif %}
{% endif %}
{% if tab=='tokens' %}
<form method="POST" action="/admin">
  <input type="hidden" name="tab" value="tokens">
  <p>TTL seconds:<br><input type="number" name="token_ttl" value="3600"></p>
  <p>Max size (MB):<br><input type="number" name="token_max_mb" value="2048"></p>
  <p>Max files:<br><input type="number" name="token_max_files" value="10"></p>
  <p>Destination folder (optional):<br><input type="text" name="token_dest" size="40"></p>
  <p>Custom token (optional, leave empty to auto-generate):<br><input type="text" id="token_custom" name="token_custom" size="40" placeholder="leave empty to auto-generate">
  <button type="button" onclick="var s='';var c='ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789';for(var i=0;i<32;i++){s+=c.charAt(Math.floor(Math.random()*c.length))}document.getElementById('token_custom').value=s">Generate random</button></p>
  <p><button name="issue_token" value="1">Issue token</button></p></form>
<p class="small">A custom token is optional; leave it empty to auto-generate one.</p>
<table><tr><th>Token</th><th>By</th><th>Files</th><th>Size</th><th>Expires in</th><th>State</th><th>Used-by</th><th>Action</th></tr>
{% for t in tokens %}<tr><td><span style="font-family:monospace">{{ t.token }}</span> <button type="button" data-t="{{ t.token }}" onclick="var t=this.getAttribute('data-t');try{navigator.clipboard.writeText(t)}catch(e){var i=document.createElement('input');i.value=t;document.body.appendChild(i);i.select();document.execCommand('copy');document.body.removeChild(i)}this.textContent='Copied'">Copy</button></td><td>{{ t.issued_by }}</td>
<td>{{ t.files_used }}/{{ t.max_files }}</td>
<td>{{ t.bytes_used_mb }}/{{ t.max_mb }} MB</td>
<td>{{ t.expires_in }}s</td>
<td>{{ 'revoked' if t.revoked else ('expired' if t.expired else 'active') }}</td>
<td>{{ t.used_by_ips|join(', ') if t.used_by_ips else '—' }}</td>
<td>{% if not t.revoked and not t.expired %}<form method="POST" action="/admin"><input type="hidden" name="tab" value="tokens"><input type="hidden" name="token" value="{{ t.token }}"><button name="revoke_token" value="1">Revoke</button></form>{% else %}<span class="small">{{ t.outcome }}</span>{% endif %}</td></tr>{% else %}<tr><td colspan="8">no tokens</td></tr>{% endfor %}</table>
{% endif %}
{% if tab=='admins' %}
<table><tr><th>Username</th><th></th></tr>{% for a in admins %}<tr><td>{{ a }}</td><td>{% if a not in protected_admins and admins|length>1 %}<form method="POST" action="/admin"><input type="hidden" name="tab" value="admins"><input type="hidden" name="username" value="{{ a }}"><button name="delete_admin" value="1">Delete</button></form>{% elif a in protected_admins %}<span class="small">(protected)</span>{% endif %}</td></tr>{% endfor %}</table>
<form method="POST" action="/admin"><input type="hidden" name="tab" value="admins"><p>New admin:<br><input name="username" placeholder="username"></p>
  <p>Password:<br><input name="password" type="password"></p>
  <p><button name="create_admin" value="1">Add admin</button></p></form>
{% endif %}
{% if tab=='iplist' %}
<form method="POST" action="/admin"><p>Block IP:<br><input name="ip_address" size="24"><button name="block_ip" value="1">Block</button></p></form>
<p>{% for ip in blocked %}{{ ip }} <form method="POST" action="/admin" style="display:inline"><input type="hidden" name="ip_address" value="{{ ip }}"><button name="unblock_ip" value="1">unblock</button></form> {% else %}none blocked{% endfor %}</p>
{% endif %}
{% if tab=='logs' %}
<div id="logs" class="subbox" style="text-align:left;height:360px;overflow:auto;color:#f2f2f2"></div>
<form method="POST" action="/admin"><p><button name="clear_logs" value="1">Clear logs</button></p></form>
<script>function loadLogs(){fetch('/api/logs?limit=200').then(function(r){return r.json()}).then(function(d){var el=document.getElementById('logs');if(!el)return;var h='';for(var i=0;i<d.logs.length;i++){var e=d.logs[i];h+='['+e.time+'] '+e.category+'/'+e.level+': '+e.message+'\n'}el.textContent=h}).catch(function(){});}loadLogs();setInterval(loadLogs,5000);</script>
{% endif %}
<script>setInterval(function(){fetch('/api/live-stats').then(function(r){return r.json()}).then(function(d){var a=document.getElementById('au');if(a)a.textContent=(d.active_users==null?'-':Math.round(d.active_users));var c=document.getElementById('cpu');if(c)c.textContent=(d.cpu_percent==null?'-':Math.round(d.cpu_percent)+'%');var m=document.getElementById('ram');if(m)m.textContent=(d.ram_percent==null?'-':Math.round(d.ram_percent)+'%');}).catch(function(){});},4000);</script>
</body></html>"""


def render_admin(ctx):
    return render_template_string(_ADMIN, **ctx)


_SETUP = r"""<!DOCTYPE html><html lang="en"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Setup</title>""" + _STYLE + r"""</head><body>
<h1>Initial setup</h1>
<p>No administrator exists yet. Create one to continue.</p>
{% if error %}<div class="err">{{ error }}</div>{% endif %}
<form method="POST" action="/setup">
  <p>Username:<br><input name="username" value="admin" autocomplete="username"></p>
  <p>Password (min 6):<br><input name="password" type="password" autocomplete="new-password"></p>
  <p><button type="submit">Create admin</button></p>
</form>
</body></html>"""


def render_setup(ctx):
    return render_template_string(_SETUP, **ctx)


_ERROR = r"""<!DOCTYPE html><html lang="en"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{{ code }}</title>""" + _STYLE + r"""</head><body>
<h1>{{ code }} &middot; {{ name }}</h1>
<p>{{ message }}</p>
<p><a href="/">Back to library</a></p>
</body></html>"""


def render_error(ctx):
    return render_template_string(_ERROR, **ctx)
