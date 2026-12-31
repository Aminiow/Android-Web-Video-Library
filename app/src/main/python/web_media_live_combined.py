# -*- coding: utf-8 -*-
"""
WebMediaLive — Video Library (COMBINED BUILD)
=============================================
One merged Flask + Socket.IO backend that consolidates every capability found in
../Sources/*.py into a single app that runs inside the Android APK via Chaquopy.

Each section below is tagged with the source version(s) it was merged from.
See ../README.md for the full feature -> version map.

Public entry points called from Kotlin (ServerService.kt):
    configure(dict)   -> apply user settings
    start_server()    -> block serving HTTP on the configured host/port
    stop_server()     -> graceful shutdown
"""

# ---------------------------------------------------------------------------
# SECTION 1 — Imports & graceful optional deps
#   (psutil/Fernet/socketio are optional so the app still boots if a wheel
#    is missing on a given ABI)
# ---------------------------------------------------------------------------
import os
import re
import io
import json
import time
import uuid
import socket
import hashlib
import secrets
import shutil
import threading
from contextlib import contextmanager

from flask import (
    Flask, render_template_string, request, send_file, send_from_directory,
    url_for, session, redirect, abort, Response, jsonify,
)

try:
    import psutil
except Exception:
    psutil = None

try:
    from cryptography.fernet import Fernet
except Exception:
    Fernet = None

try:
    from flask_socketio import SocketIO, send
    _HAVE_SOCKETIO = True
except Exception:
    _HAVE_SOCKETIO = False

app = Flask(__name__)
app.secret_key = secrets.token_hex(32)   # __8: random secret (was hardcoded "secret123")

# ---------------------------------------------------------------------------
# SECTION 2 — Runtime configuration (set by configure()). Defaults mirror
#   web_media_live_3.10.py CLI defaults + __8 SERVER_CONFIG.
# ---------------------------------------------------------------------------
CFG = {
    "video_path": "",
    "host": "0.0.0.0",
    "port": 5000,
    "bind_mode": "lan",
    "admin_user": "admin",
    "admin_pass": "",
    "global_textbox": False,
    "power_saver": True,
    "data_dir": os.path.abspath("."),
}

VIDEO_EXTENSIONS = {"mp4", "mkv", "webm", "m4v", "flv"}   # __8 widened set
SUB_EXTENSIONS = {"vtt", "srt", "ass", "ssa", "idx"}
AUDIO_EXTENSIONS = {"m4a", "mp3", "aac", "ogg", "wav", "flac"}

# Hidden/system names to skip when browsing (web_media_live__3.py HIDDEN_NAMES)
HIDDEN_NAMES = {
    "$RECYCLE.BIN", "System Volume Information", "pagefile.sys",
    ".DS_Store", "Thumbs.db", "desktop.ini", "@Recycle", ".thumbnails",
}

_server = None            # werkzeug server handle for stop_server()
_server_thread = None

# Caches live under the app's private data dir (configure sets data_dir).
SUBTITLE_CACHE = None
AUDIO_CACHE = None
TRACKS_CACHE = None
DATA_DIRS = {}


def _make_dirs():
    global SUBTITLE_CACHE, AUDIO_CACHE, TRACKS_CACHE, DATA_DIRS
    base = CFG["data_dir"]
    SUBTITLE_CACHE = os.path.join(base, "sub_cache")
    AUDIO_CACHE = os.path.join(base, "audio_cache")
    TRACKS_CACHE = os.path.join(base, "tracks_cache")
    DATA_DIRS = {
        "admins": os.path.join(base, "admins"),
        "config": os.path.join(base, "config"),
        "users": os.path.join(base, "users"),
        "sessions": os.path.join(base, "sessions"),
    }
    for d in [SUBTITLE_CACHE, AUDIO_CACHE, TRACKS_CACHE] + list(DATA_DIRS.values()):
        os.makedirs(d, exist_ok=True)


def configure(settings):
    """Called from Kotlin before start_server(). Applies all user settings.
    Accepts a JSON string (preferred, from Kotlin) or a dict."""
    if isinstance(settings, str):
        try:
            settings = json.loads(settings)
        except Exception:
            settings = {}
    elif not isinstance(settings, dict):
        try:
            settings = dict(settings)   # tolerate a Java Map if one is passed
        except Exception:
            settings = {}
    for k, v in (settings or {}).items():
        if k in CFG:
            CFG[k] = v
    app.config["VIDEO_FOLDER"] = os.path.abspath(os.path.expanduser(CFG["video_path"]))
    _make_dirs()
    # Seed the admin account from the in-app password.
    global admin_manager
    admin_manager = AdminManager(os.path.join(DATA_DIRS["admins"], "admins.json"))
    if len(CFG["admin_pass"]) >= 6:
        if not admin_manager.admin_exists(CFG["admin_user"]):
            admin_manager.create_admin(CFG["admin_user"], CFG["admin_pass"], "Super Admin")
        else:
            admin_manager.reset_password(CFG["admin_user"], CFG["admin_pass"])


def _sha(*parts):
    return hashlib.sha256(":".join(str(p) for p in parts).encode("utf-8")).hexdigest()


# ---------------------------------------------------------------------------
# SECTION 3 — Fernet encryption helper  (web_media_live__8.py)
# ---------------------------------------------------------------------------
class Crypto:
    @staticmethod
    def key_file():
        return os.path.join(DATA_DIRS["config"], ".encryption_key")

    @classmethod
    def get_key(cls):
        kf = cls.key_file()
        if Fernet is None:
            return None
        if os.path.exists(kf):
            with open(kf, "rb") as f:
                return f.read()
        key = Fernet.generate_key()
        with open(kf, "wb") as f:
            f.write(key)
        try:
            os.chmod(kf, 0o600)
        except OSError:
            pass
        return key

    @classmethod
    def encrypt(cls, data):
        key = cls.get_key()
        if key is None:
            return {"_encrypted": False, "data": data}
        token = Fernet(key).encrypt(json.dumps(data).encode("utf-8"))
        return {"_encrypted": True, "method": "aes256", "data": token.decode("utf-8")}

    @classmethod
    def decrypt(cls, envelope):
        if not isinstance(envelope, dict) or not envelope.get("_encrypted"):
            return envelope.get("data") if isinstance(envelope, dict) else envelope
        key = cls.get_key()
        if key is None:
            return None
        try:
            return json.loads(Fernet(key).decrypt(envelope["data"].encode("utf-8")))
        except Exception:
            return None


def _read_json_enc(path, default):
    if not os.path.exists(path):
        return default
    try:
        with open(path, "r", encoding="utf-8") as f:
            raw = json.load(f)
        dec = Crypto.decrypt(raw)
        return dec if dec is not None else default
    except Exception:
        return default


def _write_json_enc(path, data):
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(Crypto.encrypt(data), f)
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass
    except Exception:
        pass


# ---------------------------------------------------------------------------
# SECTION 4 — AdminManager: PBKDF2 password hashing, roles, permissions
#   (web_media_live__8.py — the headline security system)
# ---------------------------------------------------------------------------
class AdminManager:
    def __init__(self, admin_file):
        self.admin_file = admin_file
        self.admins = _read_json_enc(admin_file, {})

    def _save(self):
        _write_json_enc(self.admin_file, self.admins)

    def admin_exists(self, username):
        return username in self.admins

    def hash_password(self, password, salt=None):
        if salt is None:
            salt = os.urandom(32).hex()
        key = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"),
                                  salt.encode("utf-8"), 100000).hex()
        return f"{salt}${key}"

    def verify_password(self, password, hashed):
        try:
            salt, key = hashed.split("$")
            new_key = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"),
                                          salt.encode("utf-8"), 100000).hex()
            return secrets.compare_digest(key, new_key)
        except Exception:
            return False

    def create_admin(self, username, password, role="Admin"):
        if username in self.admins:
            return False, "Admin already exists"
        self.admins[username] = {
            "password_hash": self.hash_password(password),
            "role": role,
            "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "last_login": None,
            "permissions": {
                "can_manage_admins": role == "Super Admin",
                "can_change_config": True,
                "can_clear_cache": True,
                "can_manage_users": True,
                "can_manage_uploads": True,
            },
        }
        self._save()
        return True, f"Admin '{username}' created"

    def reset_password(self, username, password):
        if username in self.admins:
            self.admins[username]["password_hash"] = self.hash_password(password)
            self._save()

    def authenticate(self, username, password):
        if username not in self.admins:
            return False, "Invalid credentials"
        data = self.admins[username]
        if self.verify_password(password, data["password_hash"]):
            data["last_login"] = time.strftime("%Y-%m-%d %H:%M:%S")
            self._save()
            return True, data
        return False, "Invalid credentials"

    def has_permission(self, username, perm):
        return bool(self.admins.get(username, {}).get("permissions", {}).get(perm))

    def delete_admin(self, username):
        if len(self.admins) <= 1:
            return False, "Cannot delete the last admin"
        self.admins.pop(username, None)
        self._save()
        return True, "Deleted"


# ---------------------------------------------------------------------------
# SECTION 5 — IP / user blocking + activity tracking (web_media_live__8.py)
# ---------------------------------------------------------------------------
blocked_ips = set()
blocked_users = set()
ip_session_map = {}
session_ip_map = {}
user_last_active = {}


def _blocked_file():
    return os.path.join(DATA_DIRS["config"], "blocked_ips.json")


def load_blocked_ips():
    global blocked_ips
    blocked_ips = set(_read_json_enc(_blocked_file(), []) or [])


def save_blocked_ips():
    _write_json_enc(_blocked_file(), sorted(blocked_ips))


def update_activity(user_id):
    user_last_active[user_id] = time.time()


def cleanup_inactive_users(max_idle_seconds=2 * 3600):
    now = time.time()
    for uid, last in list(user_last_active.items()):
        if now - last > max_idle_seconds:
            blocked_users.discard(uid)
            user_last_active.pop(uid, None)


# ---------------------------------------------------------------------------
# SECTION 6 — Per-user preferences (encrypted) + defaults (web_media_live__8.py)
# ---------------------------------------------------------------------------
DEFAULT_PREFS = {
    "theme": "dark", "font_size": "medium", "view_mode": "list",
    "sort_by": "name", "sort_dir": "asc", "page_size": 50,
    "autoplay": True, "preload_next": False, "loop_video": False,
    "start_muted": False, "default_volume": 1.0, "audio_boost": False,
    "subtitle_size": 100, "show_hidden": False, "show_file_extensions": True,
    "legacy_tv_mode": False, "force_h264_only": False,
    "power_saver": True, "buffer_limit_enabled": True,
}


def user_settings_file(user_id):
    return os.path.join(DATA_DIRS["users"], f"{user_id}.json")


def load_user_settings(user_id):
    data = _read_json_enc(user_settings_file(user_id), {}) or {}
    merged = dict(DEFAULT_PREFS)
    merged.update(data)
    return merged


def save_user_settings(user_id, prefs):
    _write_json_enc(user_settings_file(user_id), prefs)


def current_user_id():
    if "user_id" not in session:
        session["user_id"] = os.urandom(8).hex()
    return session["user_id"]


# ---------------------------------------------------------------------------
# SECTION 7 — Legacy-TV detection (web_media_live__9.py)
# ---------------------------------------------------------------------------
def is_legacy_tv(user_agent):
    if not user_agent:
        return True
    ua = user_agent.lower()
    tv_patterns = ["samsungtv", "lgtv", "smarttv", "vizio", "tizen", "webos", "panasonic",
                   "sharp", "philips", "sony", "kdl", "bravia", "xiaomi tv", "applecoremedia",
                   "playstation 3", "ps3", "playstation 4", "ps4", "xbox 360", "xbox one",
                   "netcast", "smart-tv", "hbbtv", "ce-html"]
    modern = ["chrome/", "firefox/", "safari/537", "edg/", "opr/", "crios/", "fxios/", "gsa/"]
    is_tv = any(p in ua for p in tv_patterns)
    is_modern = any(m in ua for m in modern)
    if not is_tv and not is_modern:
        if "trident/" in ua:
            return True
        if "safari/" in ua and "version/3" in ua:
            return True
    return is_tv and not is_modern


def _no_cache(resp):
    resp.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    resp.headers["Pragma"] = "no-cache"
    resp.headers["Expires"] = "0"
    return resp


# ---------------------------------------------------------------------------
# SECTION 8 — Media engine
# ---------------------------------------------------------------------------
def get_video_files(folder=None):
    folder = folder or app.config.get("VIDEO_FOLDER", "")
    out = []
    if not folder or not os.path.isdir(folder):
        return out
    try:
        for name in os.listdir(folder):
            if name in HIDDEN_NAMES or name.startswith("."):
                continue
            full = os.path.join(folder, name)
            if not os.path.isfile(full) or "." not in name:
                continue
            if name.rsplit(".", 1)[1].lower() in VIDEO_EXTENSIONS:
                out.append(name)
    except Exception as e:
        print("list error:", e)
    return sorted(out, key=str.lower)


def _detect_probe_params(video_path):
    """Adaptive ffprobe budget by RAM/CPU/network (web_media_live_3.9.py)."""
    try:
        if psutil:
            total_gb = psutil.virtual_memory().total / (1024 ** 3)
        else:
            total_gb = 4
    except Exception:
        total_gb = 4
    cores = os.cpu_count() or 4
    probesize = {True: 32, False: 16}.get(total_gb >= 8, 8)
    probesize = probesize * (1.5 if cores >= 8 else 0.5 if cores <= 2 else 1)
    try:
        if os.path.getsize(video_path) < 100 * 1024 * 1024:
            probesize *= 0.5
    except OSError:
        pass
    probesize = int(min(max(probesize * 1024 * 1024, 500 * 1024), 64 * 1024 * 1024))
    analyzeduration = int(min(max(probesize / (1024 * 1024), 0.5), 10) * 1_000_000)
    return analyzeduration, probesize


@contextmanager
def timed(label):
    t0 = time.perf_counter()
    try:
        yield
    finally:
        print(f"[TIMING] {label}: {time.perf_counter() - t0:.3f}s")   # web_media_live_3.7.py


# --- subtitle content classification (web_media_live_3.10.py) ---
_ASS_POS = re.compile(r"\{\\[aA]n[1-9]\}|\{\\[pP]os\(")
_URL = re.compile(r"(https?://|www\.)\S+", re.I)
_BRACKET = re.compile(r"^\s*[\[\(\{].*?[\]\)\}]\s*$")
_MUSIC = re.compile(r"[♪♫♬♩]")
_NUMERIC = re.compile(r"^[\d\s\.,:;\-–—/]+$")


def _strip_ass(text):
    return re.sub(r"\{.*?\}", "", text)


def _looks_like_sign(raw):
    t = _strip_ass(raw).strip()
    if _ASS_POS.search(raw) or _URL.search(t) or _MUSIC.search(t):
        return True
    if _NUMERIC.match(t) or _BRACKET.match(t) or (len(t) <= 4 and t.isupper()):
        return True
    return False


def _classify_cues(cues):
    if len(cues) < 5:
        return "empty", {"cue_count": len(cues), "dialogue_count": 0, "signs_count": 0}
    dialogue = sum(1 for c in cues if not _looks_like_sign(c["text"]))
    signs = len(cues) - dialogue
    ratio = dialogue / len(cues)
    if len(cues) >= 20 and ratio >= 0.6:
        kind = "full"
    elif ratio >= 0.25 and dialogue >= 10:
        kind = "partial"
    else:
        kind = "signs"
    return kind, {"cue_count": len(cues), "dialogue_count": dialogue, "signs_count": signs}


def parse_vtt_for_server(text):
    """Server-side WebVTT parser -> [{start,end,text}] (web_media_live_3.5.3.py)."""
    lines, cues, i = text.split("\n"), [], 0

    def pt(s):
        s = s.replace(",", ".").split(":")
        if len(s) == 3:
            return float(s[0]) * 3600 + float(s[1]) * 60 + float(s[2])
        if len(s) == 2:
            return float(s[0]) * 60 + float(s[1])
        return float(s)

    while i < len(lines):
        ln = lines[i].strip()
        if "-->" not in ln:
            i += 1
            continue
        parts = ln.split("-->")
        if len(parts) != 2:
            i += 1
            continue
        try:
            start, end = pt(parts[0].strip()), pt(parts[1].strip().split()[0])
        except Exception:
            i += 1
            continue
        i += 1
        block = []
        while i < len(lines) and lines[i].strip():
            block.append(lines[i].strip())
            i += 1
        if block:
            cues.append({"start": start, "end": end, "text": "\n".join(block)})
        i += 1
    return cues


def _ffprobe_bin(name):
    return shutil.which(name) or name


def get_video_tracks(video_path):
    """ffprobe track detection with on-disk cache (3.1/3.7/3.9/3.10)."""
    try:
        st = os.stat(video_path)
        key = _sha(video_path, int(st.st_mtime), st.st_size)
    except OSError:
        key = _sha(video_path)
    cache_file = os.path.join(TRACKS_CACHE, key + ".json")
    if os.path.exists(cache_file):
        try:
            with open(cache_file, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass

    analyzeduration, probesize = _detect_probe_params(video_path)
    audio, subs = [], []
    try:
        cmd = [_ffprobe_bin("ffprobe"), "-v", "quiet",
               "-analyzeduration", str(analyzeduration), "-probesize", str(probesize),
               "-print_format", "json", "-show_streams", video_path]
        with timed("ffprobe " + os.path.basename(video_path)):
            res = subprocess_run(cmd)
        data = json.loads(res) if res else {}
        for s in data.get("streams", []):
            tags = s.get("tags") or {}
            lang = tags.get("language", "und")
            title = tags.get("title")
            if s.get("codec_type") == "audio":
                audio.append({"index": s.get("index"), "language": lang,
                              "codec": s.get("codec_name", "unknown"),
                              "channels": s.get("channels"),
                              "title": title or f"Audio {len(audio) + 1}"})
            elif s.get("codec_type") == "subtitle":
                info = {"index": s.get("index"), "language": lang,
                        "codec": s.get("codec_name", "unknown"),
                        "title": title or f"Subtitle {len(subs) + 1}"}
                subs.append(info)
        # classify subtitle content (3.10)
        for info in subs:
            kind, stats = analyze_subtitle_track(video_path, info["index"])
            info.update({"content_kind": kind}, **stats)
    except Exception as e:
        print("ffprobe error:", e)

    result = {"audio": audio, "subtitle": subs}
    try:
        with open(cache_file, "w", encoding="utf-8") as f:
            json.dump(result, f)
    except Exception:
        pass
    return result


def subprocess_run(cmd):
    import subprocess
    try:
        r = subprocess.run(cmd, capture_output=True, text=True)
        return r.stdout
    except FileNotFoundError:
        print("ERROR: ffmpeg/ffprobe not found on this device.")
        return ""
    except Exception as e:
        print("subprocess error:", e)
        return ""


def extract_subtitle_to_vtt(video_path, track_index, output_path):
    import subprocess
    try:
        r = subprocess.run([_ffprobe_bin("ffmpeg"), "-y", "-i", video_path,
                            "-map", f"0:{track_index}", "-c:s", "webvtt", output_path],
                           capture_output=True, text=True)
        return r.returncode == 0 and os.path.exists(output_path)
    except Exception as e:
        print("subtitle extract error:", e)
        return False


def analyze_subtitle_track(video_path, track_index):
    """Extract to temp VTT and classify content (web_media_live_3.10.py)."""
    vtt_path = os.path.join(SUBTITLE_CACHE, _sha(video_path, track_index) + ".vtt")
    if not os.path.exists(vtt_path):
        if not extract_subtitle_to_vtt(video_path, track_index, vtt_path):
            return "unknown", {"cue_count": 0, "dialogue_count": 0, "signs_count": 0}
    try:
        with open(vtt_path, "r", encoding="utf-8", errors="ignore") as f:
            cues = parse_vtt_for_server(f.read())
    except Exception:
        return "unknown", {"cue_count": 0, "dialogue_count": 0, "signs_count": 0}
    return _classify_cues(cues)


def remux_with_audio(video_path, audio_track_index, output_path):
    """Server-side audio remux (web_media_live_3.2.py)."""
    import subprocess
    try:
        data = json.loads(subprocess_run([_ffprobe_bin("ffprobe"), "-v", "quiet",
                                          "-print_format", "json", "-show_streams", video_path]) or "{}")
        sub_idx = [str(s["index"]) for s in data.get("streams", []) if s.get("codec_type") == "subtitle"]
        cmd = [_ffprobe_bin("ffmpeg"), "-y", "-i", video_path, "-map", "0:v:0",
               "-map", f"0:{audio_track_index}", "-c:v", "copy", "-c:a", "copy"]
        for idx in sub_idx:
            cmd += ["-map", f"0:{idx}", "-c:s", "copy"]
        cmd.append(output_path)
        r = subprocess.run(cmd, capture_output=True, text=True)
        return r.returncode == 0 and os.path.exists(output_path)
    except Exception as e:
        print("remux error:", e)
        return False


def get_local_ips():
    """Dependency-free LAN IPv4 discovery (web_media_live_3.10.py)."""
    ips = set()
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ips.add(s.getsockname()[0]); s.close()
    except Exception:
        pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ips.add(info[4][0])
    except Exception:
        pass
    out = []
    for ip in ips:
        if ip.startswith("127.") or ip.startswith("169.254."):
            continue
        out.append(ip)

    def rank(ip):
        if ip.startswith("192.168."): return 0
        if ip.startswith("10."): return 1
        if ip.startswith("172."): return 2
        return 3
    return sorted(out, key=rank)


# --- background probing (web_media_live_3.8.py) ---
_probe_lock = threading.Lock()
_probe_state = {}


def _run_probe(video_path, filename):
    with _probe_lock:
        _probe_state[filename] = {"status": "running", "started": time.time()}
    try:
        get_video_tracks(video_path)   # writes cache + pre-extracts non-junk subs
        with _probe_lock:
            _probe_state[filename] = {"status": "done", "started": time.time(),
                                      "finished": time.time()}
    except Exception as e:
        with _probe_lock:
            _probe_state[filename] = {"status": "error", "error": str(e)}


def start_probe(video_path, filename):
    with _probe_lock:
        st = _probe_state.get(filename)
        if st and st.get("status") == "running":
            return
    threading.Thread(target=_run_probe, args=(video_path, filename), daemon=True).start()


# ---------------------------------------------------------------------------
# SECTION 9 — HTTP Range streaming (web_media_live__2.py / 3.5.1.py)
# ---------------------------------------------------------------------------
def stream_with_range(path, mimetype):
    file_size = os.path.getsize(path)
    start, end = 0, file_size - 1
    range_hdr = request.headers.get("Range")
    headers = {"Accept-Ranges": "bytes", "Content-Type": mimetype}
    if range_hdr:
        m = re.match(r"bytes=(\d+)-(\d*)", range_hdr)
        if m:
            start = int(m.group(1))
            end = int(m.group(2)) if m.group(2) else file_size - 1
            end = min(end, file_size - 1)

    def gen():
        CHUNK = 256 * 1024
        with open(path, "rb") as f:
            f.seek(start)
            remaining = end - start + 1
            while remaining > 0:
                data = f.read(min(CHUNK, remaining))
                if not data:
                    break
                if CFG["power_saver"]:
                    time.sleep(0.003)
                remaining -= len(data)
                yield data

    if range_hdr:
        headers["Content-Range"] = f"bytes {start}-{end}/{file_size}"
        return Response(gen(), status=206, headers=headers, mimetype=mimetype)
    return send_file(path, mimetype=mimetype, conditional=True)


# ---------------------------------------------------------------------------
# SECTION 10 — Routes
# ---------------------------------------------------------------------------
@app.before_request
def _guard_and_track():
    load_blocked_ips_once()
    uid = current_user_id()
    ip = request.remote_addr
    if ip in blocked_ips:
        abort(403)
    if uid in blocked_users and request.path.startswith("/video"):
        abort(403)
    update_activity(uid)
    ip_session_map.setdefault(uid, ip)
    session_ip_map.setdefault(ip, set()).add(uid)
    # legacy auto-detect (web_media_live__9.py)
    if "legacy_tv_mode" not in session:
        if is_legacy_tv(request.headers.get("User-Agent", "")):
            session["legacy_tv_mode"] = True


_blocked_loaded = False


def load_blocked_ips_once():
    global _blocked_loaded
    if not _blocked_loaded:
        load_blocked_ips()
        _blocked_loaded = True


# ---------------------------------------------------------------------------
# SECTION 9b — V2 extra merge helpers
#   format_size/file_meta  (web_media_live__2.py)
#   get_external_subtitles (web_media_live__5.py)
#   safe_filename dedupe   (web_media_live__2.py)
#   persisted SERVER_CFG   (web_media_live__8.py ServerConfigManager)
# ---------------------------------------------------------------------------
def format_size(n):
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024.0
    return ""


def file_meta(folder, name):
    try:
        st = os.stat(os.path.join(folder, name))
        return {"size": format_size(st.st_size), "bytes": st.st_size, "mtime": st.st_mtime,
                "date": time.strftime("%Y-%m-%d", time.localtime(st.st_mtime))}
    except OSError:
        return {"size": "", "bytes": 0, "mtime": 0, "date": ""}


def safe_filename(folder, name):
    base, ext = os.path.splitext(name)
    cand, i = name, 1
    while os.path.exists(os.path.join(folder, cand)):
        cand = f"{base} ({i}){ext}"
        i += 1
    return cand


_EXT_SUB_RE = re.compile(r"\.([a-z]{2,3})\.(vtt|srt|ass|ssa)$", re.I)


def get_external_subtitles(vpath):
    """Sidecar subtitle files next to a video (web_media_live__5.py)."""
    d = os.path.dirname(vpath)
    stem = os.path.splitext(os.path.basename(vpath))[0]
    out = []
    try:
        for n in os.listdir(d):
            if n.startswith(stem) and n != os.path.basename(vpath):
                m = _EXT_SUB_RE.search(n)
                if m:
                    out.append({"name": n, "lang": m.group(1), "ext": m.group(2).lower()})
    except OSError:
        pass
    return out


SERVER_CFG_DEFAULTS = {
    "max_users": 2, "max_uploaders": 1, "page_size": 50,
    "sort_by": "name", "sort_dir": "asc", "allow_upload": True,
    "power_saver": True,
}
_server_cfg = None


def _cfg_path():
    return os.path.join(DATA_DIRS.get("config", os.path.abspath(".")), "server_config.json")


def get_server_cfg():
    global _server_cfg
    if _server_cfg is None:
        saved = _read_json_enc(_cfg_path(), {}) or {}
        d = dict(SERVER_CFG_DEFAULTS)
        d.update(saved)
        _server_cfg = d
    return _server_cfg


def save_server_cfg(cfg):
    global _server_cfg
    _server_cfg = cfg
    _write_json_enc(_cfg_path(), cfg)


# active-user concurrency gate (web_media_live__2.py / __3.py)
_active_streams = set()


@app.route("/")
def index():
    query = request.args.get("q", "")
    selected = request.args.get("play")
    audio_param = request.args.get("audio", type=int)
    subtitle_param = request.args.get("subtitle", type=int)

    cfg = get_server_cfg()
    folder = app.config["VIDEO_FOLDER"]
    all_files = get_video_files()
    filtered = [f for f in all_files if query.lower() in f.lower()] if query else list(all_files)
    prefs = load_user_settings(current_user_id())

    sort_by = request.args.get("sort", prefs.get("sort_by", cfg["sort_by"]))
    sort_dir = request.args.get("dir", prefs.get("sort_dir", cfg["sort_dir"]))
    items = []
    for f in filtered:
        m = file_meta(folder, f)
        m["name"] = f
        items.append(m)
    if sort_by == "date":
        items.sort(key=lambda x: x["mtime"], reverse=(sort_dir == "desc"))
    elif sort_by == "size":
        items.sort(key=lambda x: x["bytes"], reverse=(sort_dir == "desc"))
    else:
        items.sort(key=lambda x: x["name"].lower(), reverse=(sort_dir == "desc"))

    per = int(prefs.get("page_size") or cfg["page_size"] or 50)
    total = len(items)
    pages = max(1, (total + per - 1) // per)
    page = min(max(1, request.args.get("page", 1, type=int)), pages)
    page_items = items[(page - 1) * per: page * per]

    final_video = selected if selected and selected in all_files else None
    audio_tracks, subtitle_tracks, embedded_cues = [], [], []

    if final_video:
        vpath = os.path.join(app.config["VIDEO_FOLDER"], final_video)
        tracks = get_video_tracks(vpath)
        audio_tracks, subtitle_tracks = tracks["audio"], tracks["subtitle"]

        sel_sub = subtitle_param
        if sel_sub is None and subtitle_tracks:
            priority = {"full": 0, "partial": 1, "unknown": 2, "signs": 3, "empty": 4}
            best = min(subtitle_tracks, key=lambda t: priority.get(t.get("content_kind", "unknown"), 99))
            sel_sub = best["index"]

        if sel_sub is not None:
            vtt_path = os.path.join(SUBTITLE_CACHE, _sha(final_video, sel_sub) + ".vtt")
            if not os.path.exists(vtt_path):
                extract_subtitle_to_vtt(vpath, sel_sub, vtt_path)
            if os.path.exists(vtt_path):
                with open(vtt_path, "r", encoding="utf-8", errors="ignore") as f:
                    embedded_cues = parse_vtt_for_server(f.read())

    return render_template_string(
        PAGE_TEMPLATE, query=query, all_files=all_files, files=page_items,
        total=total, page=page, pages=pages, sort_by=sort_by, sort_dir=sort_dir,
        allow_upload=bool(cfg.get("allow_upload")),
        selected_video=final_video, audio_tracks=audio_tracks, audio_param=audio_param,
        subtitle_tracks=subtitle_tracks, subtitle_param=sel_sub if final_video else None,
        embedded_cues=embedded_cues, prefs=prefs, legacy=session.get("legacy_tv_mode", False),
        textbox_enabled=bool(CFG.get("global_textbox")) and _HAVE_SOCKETIO,
    )


@app.route("/video/<path:filename>")
def play_video(filename):
    orig = os.path.join(app.config["VIDEO_FOLDER"], filename)
    if not os.path.isfile(orig):
        abort(404)
    prefs = load_user_settings(current_user_id())
    if prefs.get("force_h264_only") or session.get("legacy_tv_mode"):
        ext = os.path.splitext(filename)[1].lower()
        if prefs.get("force_h264_only") and ext not in (".mp4", ".m4v"):
            return "Format not supported (H.264 only). Disable in Settings.", 415

    audio_track = request.args.get("audio", type=int)
    if audio_track is None:
        return stream_with_range(orig, "video/mp4")
    cache_key = _sha(filename, audio_track)
    ext = filename.rsplit(".", 1)[1].lower()
    cache_path = os.path.join(AUDIO_CACHE, f"{cache_key}.{ext}")
    if not os.path.exists(cache_path):
        if not remux_with_audio(orig, audio_track, cache_path):
            return "Failed to remux audio track", 500
    return stream_with_range(cache_path, "video/mp4")


@app.route("/subtitles/<path:video_filename>/<int:track_index>.vtt")
def serve_subtitle(video_filename, track_index):
    vpath = os.path.join(app.config["VIDEO_FOLDER"], video_filename)
    if not os.path.isfile(vpath):
        abort(404)
    cache_path = os.path.join(SUBTITLE_CACHE, _sha(video_filename, track_index) + ".vtt")
    if not os.path.exists(cache_path):
        if not extract_subtitle_to_vtt(vpath, track_index, cache_path):
            return "Failed to extract subtitle", 500
    resp = send_file(cache_path, mimetype="text/vtt")
    return _no_cache(resp) if session.get("legacy_tv_mode") else resp


@app.route("/audio/<path:filename>/<int:track>")
def audio_track(filename, track):
    """Stream just one audio track extracted to m4a (web_media_live__7.py)."""
    vpath = os.path.join(app.config["VIDEO_FOLDER"], filename)
    if not os.path.isfile(vpath):
        abort(404)
    out = os.path.join(AUDIO_CACHE, _sha(filename, "a", track) + ".m4a")
    if not os.path.exists(out):
        import subprocess
        try:
            r = subprocess.run([_ffprobe_bin("ffmpeg"), "-y", "-i", vpath, "-map", f"0:{track}",
                                "-vn", "-c:a", "aac", "-b:a", "192k", out],
                               capture_output=True, text=True)
            if r.returncode != 0 or not os.path.exists(out):
                return "Failed to extract audio", 500
        except FileNotFoundError:
            return "ffmpeg not available on device", 503
    return send_file(out, mimetype="audio/mp4")


@app.route("/subtitle/<path:name>")
def serve_external_subtitle(name):
    """Serve a sidecar subtitle converted to WebVTT (web_media_live__5.py)."""
    spath = os.path.join(app.config["VIDEO_FOLDER"], name)
    if not os.path.isfile(spath):
        abort(404)
    if spath.lower().endswith(".vtt"):
        return send_file(spath, mimetype="text/vtt")
    out = os.path.join(SUBTITLE_CACHE, _sha(name) + ".vtt")
    if not os.path.exists(out):
        if not extract_subtitle_to_vtt(spath, 0, out):
            return "Failed to convert subtitle", 500
    return send_file(out, mimetype="text/vtt")


@app.route("/toggle_legacy")
def toggle_legacy():
    session["legacy_tv_mode"] = not session.get("legacy_tv_mode", False)
    return redirect(request.referrer or url_for("index"))


MAX_UPLOAD_BYTES = 3 * 1024 ** 3  # web_media_live__3.py
app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD_BYTES


@app.route("/upload", methods=["GET", "POST"])
def upload():
    cfg = get_server_cfg()
    if not cfg.get("allow_upload"):
        return "Uploads disabled by admin.", 403
    uid = current_user_id()
    if request.method == "POST":
        if len(_active_streams) >= int(cfg.get("max_uploaders", 1)):
            return "Server busy: too many uploads right now.", 429
        _active_streams.add(uid)
        folder = app.config["VIDEO_FOLDER"]
        saved = []
        try:
            for key, fs in request.files.items(multi=True):
                if not fs or not fs.filename:
                    continue
                name = safe_filename(folder, os.path.basename(fs.filename))
                if name.rsplit(".", 1)[-1].lower() in VIDEO_EXTENSIONS | SUB_EXTENSIONS:
                    fs.save(os.path.join(folder, name))
                    saved.append(name)
        finally:
            _active_streams.discard(uid)
        return render_template_string(UPLOAD_TEMPLATE, saved=saved, allow_upload=True)
    return render_template_string(UPLOAD_TEMPLATE, saved=[], allow_upload=True)


@app.route("/tracks/<path:filename>")
def get_tracks_api(filename):
    vpath = os.path.join(app.config["VIDEO_FOLDER"], filename)
    if not os.path.isfile(vpath):
        abort(404)
    return jsonify(get_video_tracks(vpath))


@app.route("/probe_status/<path:filename>")
def probe_status(filename):
    with _probe_lock:
        st = _probe_state.get(filename, {"status": "idle"})
    return jsonify(st)


@app.route("/settings", methods=["GET", "POST"])
def settings():
    uid = current_user_id()
    prefs = load_user_settings(uid)
    if request.method == "POST":
        for k in list(prefs.keys()):
            if k in request.form:
                v = request.form[k]
                if isinstance(prefs[k], bool):
                    prefs[k] = v in ("true", "on", "1")
                elif isinstance(prefs[k], (int, float)):
                    try:
                        prefs[k] = type(prefs[k])(v)
                    except ValueError:
                        pass
                else:
                    prefs[k] = v
        save_user_settings(uid, prefs)
        return redirect(url_for("index"))
    return render_template_string(SETTINGS_TEMPLATE, prefs=prefs)


@app.route("/api/preferences")
def api_preferences():
    return jsonify(load_user_settings(current_user_id()))


# --- admin (web_media_live__8.py) ---
@app.route("/admin", methods=["GET", "POST"])
def admin_panel():
    if request.method == "POST" and "logout" in request.form:
        session.pop("admin_user", None)
        return redirect(url_for("admin_panel"))
    admin_user = session.get("admin_user")
    if not admin_user:
        if request.method == "POST" and "login" in request.form:
            ok, res = admin_manager.authenticate(
                request.form.get("username", "").strip(), request.form.get("password", ""))
            if ok:
                session["admin_user"] = request.form.get("username", "").strip()
                admin_user = session["admin_user"]
            else:
                return render_template_string(ADMIN_LOGIN_TEMPLATE, error=res)
        else:
            return render_template_string(ADMIN_LOGIN_TEMPLATE, error="")
    # actions
    if request.method == "POST":
        if "block_ip" in request.form:
            blocked_ips.add(request.form.get("ip_address", "").strip())
            save_blocked_ips()
        elif "unblock_ip" in request.form:
            blocked_ips.discard(request.form.get("ip_address", "").strip())
            save_blocked_ips()
        elif "clear_inactive" in request.form:
            cleanup_inactive_users()
        elif "save_config" in request.form:
            cfg = get_server_cfg()
            for k in ("max_users", "max_uploaders", "page_size"):
                if k in request.form:
                    try:
                        cfg[k] = int(request.form[k])
                    except ValueError:
                        pass
            cfg["allow_upload"] = request.form.get("allow_upload") in ("on", "true", "1")
            save_server_cfg(cfg)
        elif "create_admin" in request.form:
            admin_manager.create_admin(request.form.get("username", "").strip(),
                                       request.form.get("password", ""),
                                       request.form.get("role", "Admin"))
        elif "delete_admin" in request.form:
            admin_manager.delete_admin(request.form.get("username", "").strip())
        elif "clear_cache" in request.form and admin_manager.has_permission(admin_user, "can_clear_cache"):
            for d in (SUBTITLE_CACHE, AUDIO_CACHE, TRACKS_CACHE):
                shutil.rmtree(d, ignore_errors=True)
                os.makedirs(d, exist_ok=True)
    tab = request.args.get("tab", "dashboard")
    stats = get_server_stats()
    users = []
    for uid, last in user_last_active.items():
        users.append({"id": uid[:8], "ip": ip_session_map.get(uid, "?"),
                      "last": time.strftime("%H:%M:%S", time.localtime(last)),
                      "blocked": uid in blocked_users})
    return render_template_string(
        ADMIN_TEMPLATE, admin_user=admin_user, stats=stats, port=CFG["port"], tab=tab,
        active_users=len(user_last_active), blocked=sorted(blocked_ips), users=users,
        cfg=get_server_cfg(), admins=list(admin_manager.admins.keys()),
        role=admin_manager.admins.get(admin_user, {}).get("role", "Admin"),
    )


@app.route("/api/live-stats")
def live_stats():
    return jsonify(get_server_stats())


@app.route("/status")
def status():
    return jsonify({"active_users": len(user_last_active),
                    "blocked_ips": len(blocked_ips),
                    "videos": len(get_video_files())})


_cpu_prev = None  # (total, idle) snapshot for delta CPU%


def _proc_ram_percent():
    """Read MemTotal/MemAvailable from /proc/meminfo (works on Android, no psutil)."""
    try:
        info = {}
        with open("/proc/meminfo", "r") as f:
            for line in f:
                parts = line.split(":")
                if len(parts) == 2:
                    info[parts[0].strip()] = parts[1].strip()
        total = int(info["MemTotal"].split()[0])
        avail = int(info.get("MemAvailable", info.get("MemFree", "0 0")).split()[0])
        if total > 0:
            return round((total - avail) * 100.0 / total, 1)
    except Exception:
        pass
    return None


def _cpu_from_loadavg():
    """Approximate CPU pressure from /proc/loadavg (readable even when the
    getloadavg() syscall and /proc/stat are blocked by SELinux on some devices)."""
    ncpu = max(1, (os.cpu_count() or 1))
    try:
        with open("/proc/loadavg", "r") as f:
            la = float(f.read().split()[0])
        return round(min(100.0, la / ncpu * 100.0), 1)
    except Exception:
        pass
    try:
        la = os.getloadavg()[0]
        return round(min(100.0, la / ncpu * 100.0), 1)
    except Exception:
        return None


def _self_cpu_percent():
    """Process CPU% from /proc/self/stat (always readable, even when /proc/stat,
    /proc/loadavg and getloadavg() are blocked by SELinux on MIUI/etc.)."""
    try:
        clk = os.sysconf("SC_CLK_TCK") if hasattr(os, "sysconf") else 100
        def snap():
            with open("/proc/self/stat", "r") as f:
                d = f.read()
            r = d.rfind(")")
            fs = d[r + 2:].split()          # fs[0]=state(field3)
            return int(fs[11]) + int(fs[12])  # utime + stime
        a = snap(); t0 = time.perf_counter()
        time.sleep(0.12)
        b = snap(); t1 = time.perf_counter()
        dt = t1 - t0
        if dt > 0:
            pct = (b - a) / clk / dt * 100.0
            return round(max(0.0, min(100.0, pct)), 1)
    except Exception:
        return None
    return None


def _proc_cpu_percent():
    """Aggregate CPU% via two /proc/stat samples; fall back to load avg, then
    to a /proc/self/stat process sample (works on locked-down Android)."""
    global _cpu_prev
    try:
        with open("/proc/stat", "r") as f:
            first = f.readline().split()
        vals = [int(x) for x in first[1:]]
        idle = vals[3] + (vals[4] if len(vals) > 4 else 0)   # idle + iowait
        total = sum(vals)
        if _cpu_prev is not None:
            dtotal = total - _cpu_prev[0]
            didle = idle - _cpu_prev[1]
            _cpu_prev = (total, idle)
            if dtotal > 0:
                return round((dtotal - didle) * 100.0 / dtotal, 1)
        else:
            _cpu_prev = (total, idle)
    except Exception:
        _cpu_prev = None
    v = _cpu_from_loadavg()
    if v is not None:
        return v
    return _self_cpu_percent()


def get_server_stats():
    out = {"time": time.strftime("%Y-%m-%d %H:%M:%S"), "active_users": len(user_last_active),
           "videos": len(get_video_files()), "ips": get_local_ips()}
    if psutil:
        try:
            out["cpu_percent"] = psutil.cpu_percent()
            out["ram_percent"] = psutil.virtual_memory().percent
            return out
        except Exception:
            pass
    # Fallback for Android (no psutil wheel): read /proc directly.
    out["cpu_percent"] = _proc_cpu_percent()
    out["ram_percent"] = _proc_ram_percent()
    return out


# ---------------------------------------------------------------------------
# SECTION 11 — Global Text Box (GlobalTextBox_WebSocket_1.py) via Socket.IO
# ---------------------------------------------------------------------------
socketio = None
if _HAVE_SOCKETIO:
    socketio = SocketIO(app, async_mode="threading", cors_allowed_origins="*")

    @socketio.on("message")
    def handle_message(msg):
        print("[global-textbox]", msg)
        send(msg, broadcast=True)


# ---------------------------------------------------------------------------
# SECTION 12 — Server lifecycle (called from Kotlin)
# ---------------------------------------------------------------------------
def start_server():
    """Blocks serving until stop_server() is called. Called on a worker thread."""
    from werkzeug.serving import make_server
    global _server
    # Always serve the Flask `app`. In async_mode="threading", Flask-SocketIO registers
    # its /socket.io route on the app itself, so the SocketIO object is NOT a WSGI app.
    _server = make_server(CFG["host"], int(CFG["port"]), app, threaded=True)
    print("Video Library combined server on http://%s:%s" % (CFG["host"], CFG["port"]))
    print("LAN URLs:", get_local_ips())
    _server.serve_forever()


def stop_server():
    global _server
    if _server is not None:
        _server.shutdown()
        _server = None


# admin_manager must exist even before configure() (for import-time safety)
admin_manager = AdminManager(os.path.join(os.path.abspath("."), "admins.json"))

# Import templates from a sibling module to keep this file readable.
from web_media_live_templates import (  # noqa: E402
    PAGE_TEMPLATE, SETTINGS_TEMPLATE, ADMIN_TEMPLATE, ADMIN_LOGIN_TEMPLATE, UPLOAD_TEMPLATE,
)
