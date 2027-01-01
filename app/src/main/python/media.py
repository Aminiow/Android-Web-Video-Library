# -*- coding: utf-8 -*-
"""
media.py — Media engine (V4 §1).

The core audio/subtitle pipeline is ported EXACTLY from
web_media_live_3.5.2.py:
    get_video_tracks()      -> ffprobe -print_format json -show_streams
    extract_subtitle_to_vtt -> ffmpeg -map 0:IDX -c:s webvtt
    remux_with_audio()      -> ffmpeg -map 0:v:0 -map 0:AIDX -c:v copy
                               -c:a copy (+ copy every subtitle stream)
    parse_vtt_for_server()  -> server-side WebVTT parser
Cache keys are SHA256(filename:track).

Regression fixes / additions restored on top of 3.5.2:
    * HTTP Range streaming + device detection  (web_media_live_3.5.1.py)
    * TRACKS_CACHE keyed by path+mtime+size     (web_media_live_3.7.py)
    * background probe + /probe_status state    (web_media_live_3.8.py)
    * hardware-aware probe budget               (web_media_live_3.9.py)
    * subtitle content classification + best auto-select, get_local_ips
                                                (web_media_live_3.10.py)
    * external sidecar subtitles (.srt/.ass/.ssa/.vtt)
                                                (web_media_live_6.py)

ALL ffmpeg/ffprobe calls degrade gracefully: on Android (Chaquopy) subprocess
execution may be blocked entirely, and the binaries may be missing. In that
case probes return empty tracks and direct streaming still works.
"""
import os
import re
import sys
import json
import time
import socket
import shutil
import hashlib
import threading
from contextlib import contextmanager

import config
import logging_mod

try:
    import psutil
except Exception:
    psutil = None

VIDEO_EXTENSIONS = {"mp4", "mkv", "webm", "m4v", "flv", "avi", "mov", "ts"}
SUB_EXTENSIONS = {"vtt", "srt", "ass", "ssa", "idx"}
AUDIO_EXTENSIONS = {"m4a", "mp3", "aac", "ogg", "wav", "flac"}

HIDDEN_NAMES = {
    "$RECYCLE.BIN", "System Volume Information", "pagefile.sys",
    ".DS_Store", "Thumbs.db", "desktop.ini", "@Recycle", ".thumbnails",
}

_MIME = {
    "mp4": "video/mp4", "m4v": "video/mp4", "m4a": "audio/mp4",
    "mkv": "video/x-matroska", "webm": "video/webm", "flv": "video/x-flv",
    "avi": "video/x-msvideo", "mov": "video/quicktime", "ts": "video/mp2t",
    "mp3": "audio/mpeg", "aac": "audio/aac", "ogg": "audio/ogg",
    "wav": "audio/wav", "flac": "audio/flac", "vtt": "text/vtt",
}


def mime_for(name):
    ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    return _MIME.get(ext, "application/octet-stream")


def _bin(name):
    """Resolve an ffmpeg/ffprobe binary, tolerating a missing PATH entry."""
    return shutil.which(name) or name


# --------------------------------------------------------------------------
# ffmpeg-kit bridge (V4) — on-device media processing.
# Android 10+ blocks subprocess of a bundled binary (W^X), so on Android we
# route ffmpeg/ffprobe through the ffmpeg-kit NATIVE library via Chaquopy
# (FFmpegBridge.kt). On desktop we keep the real subprocess path.
# --------------------------------------------------------------------------
def _get_bridge():
    try:
        from com.webmedialive.library import FFmpegBridge
        return FFmpegBridge
    except Exception:
        return None


def _use_bridge():
    """True only when the ffmpeg-kit Kotlin bridge is importable AND its
    native library loaded. The import fails on desktop (no Android classes),
    so this is the reliable platform gate; isAvailable() confirms the .so."""
    b = _get_bridge()
    try:
        return bool(b and b.isAvailable())
    except Exception:
        return False


_BRIDGE_RESOLVED = False
_BRIDGE = None


def bridge():
    """Lazily resolve the ffmpeg-kit bridge (importable + native lib loaded)."""
    global _BRIDGE, _BRIDGE_RESOLVED
    if not _BRIDGE_RESOLVED:
        _BRIDGE = _get_bridge() if _use_bridge() else None
        _BRIDGE_RESOLVED = True
        try:
            logging_mod.info("server", "media backend: %s" % ("ffmpeg-kit bridge" if _BRIDGE else "subprocess"))
        except Exception:
            pass
    return _BRIDGE


def ffmpeg_available():
    return bridge() is not None or shutil.which("ffmpeg") is not None


def ffprobe_available():
    return bridge() is not None or shutil.which("ffprobe") is not None


def run_ffmpeg(cmd, timeout=600):
    """Execute an ffmpeg command (list). Returns True on success.

    Routes through ffmpeg-kit on Android, subprocess on desktop.
    """
    b = bridge()
    if b is not None:
        try:
            return int(b.runFFmpeg(list(cmd)[1:])) == 0
        except Exception as e:
            logging_mod.warning("server", "ffmpeg-kit bridge error: %s" % e)
            return False
    return subprocess_ok(cmd, timeout=timeout)


def probe_streams_json(cmd):
    """Return ffprobe -show_streams JSON text for a command list.

    On Android the ffmpeg-kit bridge ignores the argv and probes the file
    referenced by the command (last element) via getMediaInformation, which
    yields an ffprobe-shaped {"streams":[...]} document.
    """
    b = bridge()
    if b is not None:
        try:
            return b.probeJson(str(cmd[-1])) or "{}"
        except Exception as e:
            logging_mod.warning("server", "ffmpeg-kit probe error: %s" % e)
            return ""
    return subprocess_run(cmd)


def _sha(*parts):
    return hashlib.sha256(":".join(str(p) for p in parts).encode("utf-8")).hexdigest()


def subprocess_run(cmd, timeout=180):
    """Run a media command, returning stdout text or '' on ANY failure.

    This is the single choke-point for ffmpeg/ffprobe so that a blocked
    subprocess (Android 10+) or a missing binary degrades to '' instead of
    raising.
    """
    import subprocess
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        if r.returncode != 0:
            logging_mod.debug("server", "media cmd rc=%s" % r.returncode)
            return ""
        return r.stdout or ""
    except FileNotFoundError:
        logging_mod.warning("server", "ffmpeg/ffprobe not found on device")
        return ""
    except Exception as e:
        logging_mod.warning("server", "media subprocess error: %s" % e)
        return ""


def subprocess_ok(cmd, timeout=300):
    """Run a media command purely for its side effect (writes a file)."""
    import subprocess
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return r.returncode == 0
    except Exception as e:
        logging_mod.warning("server", "media subprocess error: %s" % e)
        return False


@contextmanager
def timed(label):
    t0 = time.perf_counter()
    try:
        yield
    finally:
        logging_mod.debug("cache", "[TIMING] %s: %.3fs" % (label, time.perf_counter() - t0))


# --------------------------------------------------------------------------
# Library browsing helpers (web_media_live__2.py / __3.py)
# --------------------------------------------------------------------------
def video_folder():
    return config.PATHS.get("video_folder") or ""


def get_video_files(folder=None):
    folder = folder or video_folder()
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
        logging_mod.warning("network", "list error: %s" % e)
    return sorted(out, key=str.lower)


def format_size(n):
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB":
            return ("%d %s" % (n, unit)) if unit == "B" else ("%.1f %s" % (n, unit))
        n /= 1024.0
    return ""


def file_meta(folder, name):
    try:
        st = os.stat(os.path.join(folder, name))
        return {"size": format_size(st.st_size), "bytes": st.st_size,
                "mtime": st.st_mtime,
                "date": time.strftime("%Y-%m-%d", time.localtime(st.st_mtime))}
    except OSError:
        return {"size": "", "bytes": 0, "mtime": 0, "date": ""}


def safe_filename(folder, name):
    base, ext = os.path.splitext(name)
    cand, i = name, 1
    while os.path.exists(os.path.join(folder, cand)):
        cand = "%s (%d)%s" % (base, i, ext)
        i += 1
    return cand


# --------------------------------------------------------------------------
# Hardware-aware probe budget (web_media_live_3.9.py)
# --------------------------------------------------------------------------
def _detect_probe_params(video_path):
    try:
        total_gb = psutil.virtual_memory().total / (1024 ** 3) if psutil else 4
    except Exception:
        total_gb = 4
    cores = os.cpu_count() or 4
    probesize = 32 if total_gb >= 8 else (16 if total_gb >= 4 else 8)
    probesize *= 1.5 if cores >= 8 else (0.5 if cores <= 2 else 1)
    try:
        if os.path.getsize(video_path) < 100 * 1024 * 1024:
            probesize *= 0.5
    except OSError:
        pass
    probesize = int(min(max(probesize * 1024 * 1024, 500 * 1024), 64 * 1024 * 1024))
    analyzeduration = int(min(max(probesize / (1024 * 1024), 0.5), 10) * 1_000_000)
    return analyzeduration, probesize


# --------------------------------------------------------------------------
# Subtitle content classification (web_media_live_3.10.py)
# --------------------------------------------------------------------------
_ASS_POS = re.compile(r"\{\\[aA]n[1-9]\}|\{\\[pP]os\(")
_URL = re.compile(r"(https?://|www\.)\S+", re.I)
_BRACKET = re.compile(r"^\s*[\[\(\{].*?[\]\)\}]\s*$")
_MUSIC = re.compile(r"[\u266a\u266b\u266c\u2669]")
_NUMERIC = re.compile(r"^[\d\s\.,:;\-\u2013\u2014/]+$")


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
    """Server-side WebVTT parser -> [{start,end,text}] (web_media_live_3.5.2.py)."""
    lines = text.split("\n")
    cues = []
    i = 0

    def pt(s):
        s = s.replace(",", ".").split(":")
        if len(s) == 3:
            return float(s[0]) * 3600 + float(s[1]) * 60 + float(s[2])
        if len(s) == 2:
            return float(s[0]) * 60 + float(s[1])
        return float(s)

    while i < len(lines):
        line = lines[i].strip()
        if "-->" not in line:
            i += 1
            continue
        parts = line.split("-->")
        if len(parts) != 2:
            i += 1
            continue
        start_str = parts[0].strip()
        end_str = parts[1].strip().split()[0]
        try:
            start = pt(start_str)
            end = pt(end_str)
        except Exception:
            i += 1
            continue
        i += 1
        block = []
        while i < len(lines) and lines[i].strip() != "":
            block.append(lines[i].strip())
            i += 1
        if block:
            cues.append({"start": start, "end": end, "text": "\n".join(block)})
        i += 1
    return cues


# --------------------------------------------------------------------------
# Core engine (web_media_live_3.5.2.py)
# --------------------------------------------------------------------------
def extract_subtitle_to_vtt(video_path, track_index, output_path):
    """ffmpeg -map 0:IDX -c:s webvtt (web_media_live_3.5.2.py)."""
    cmd = [_bin("ffmpeg"), "-y", "-i", video_path,
           "-map", "0:%s" % track_index, "-c:s", "webvtt", output_path]
    if not run_ffmpeg(cmd):
        return False
    return os.path.exists(output_path)


def analyze_subtitle_track(video_path, track_index):
    """Extract to temp VTT and classify content (web_media_live_3.10.py)."""
    vtt_path = os.path.join(config.PATHS["sub_cache"], _sha(video_path, track_index) + ".vtt")
    if not os.path.exists(vtt_path):
        if not extract_subtitle_to_vtt(video_path, track_index, vtt_path):
            return "unknown", {"cue_count": 0, "dialogue_count": 0, "signs_count": 0}
    try:
        with open(vtt_path, "r", encoding="utf-8", errors="ignore") as f:
            cues = parse_vtt_for_server(f.read())
    except Exception:
        return "unknown", {"cue_count": 0, "dialogue_count": 0, "signs_count": 0}
    return _classify_cues(cues)


def get_video_tracks(video_path):
    """ffprobe track detection with on-disk cache (3.1/3.7/3.9/3.10).

    Returns {"audio": [...], "subtitle": [...], "external": [...]}.
    Never raises: if ffprobe is unavailable the lists are empty and the caller
    falls back to plain streaming.
    """
    try:
        st = os.stat(video_path)
        key = _sha(video_path, int(st.st_mtime), st.st_size)
    except OSError:
        key = _sha(video_path)
    cache_file = os.path.join(config.PATHS["tracks_cache"], key + ".json")
    if os.path.exists(cache_file):
        try:
            with open(cache_file, "r", encoding="utf-8") as f:
                cached = json.load(f)
            cached.setdefault("external", get_external_subtitles(video_path))
            return cached
        except Exception:
            pass

    audio, subs = [], []
    if ffprobe_available():
        analyzeduration, probesize = _detect_probe_params(video_path)
        cmd = [_bin("ffprobe"), "-v", "quiet",
               "-analyzeduration", str(analyzeduration), "-probesize", str(probesize),
               "-print_format", "json", "-show_streams", video_path]
        with timed("ffprobe " + os.path.basename(video_path)):
            res = probe_streams_json(cmd)
        data = json.loads(res) if res else {}
        for s in data.get("streams", []):
            tags = s.get("tags") or {}
            lang = tags.get("language", "und")
            title = tags.get("title")
            ctype = s.get("codec_type")
            if ctype == "audio":
                audio.append({"index": s.get("index"), "language": lang,
                              "codec": s.get("codec_name", "unknown"),
                              "channels": s.get("channels"),
                              "title": title or ("Audio %d" % (len(audio) + 1))})
            elif ctype == "subtitle":
                subs.append({"index": s.get("index"), "language": lang,
                             "codec": s.get("codec_name", "unknown"),
                             "title": title or ("Subtitle %d" % (len(subs) + 1))})
        for info in subs:
            kind, stats = analyze_subtitle_track(video_path, info["index"])
            info.update({"content_kind": kind}, **stats)

    external = get_external_subtitles(video_path)
    result = {"audio": audio, "subtitle": subs, "external": external}
    try:
        with open(cache_file, "w", encoding="utf-8") as f:
            json.dump(result, f)
    except Exception:
        pass
    return result


def remux_with_audio(video_path, audio_track_index, output_path):
    """Server-side audio remux keeping video + all subtitles
    (web_media_live_3.5.2.py)."""
    if not ffmpeg_available():
        return False
    data = json.loads(probe_streams_json([_bin("ffprobe"), "-v", "quiet",
                                          "-print_format", "json",
                                          "-show_streams", video_path]) or "{}")
    sub_idx = [str(s["index"]) for s in data.get("streams", [])
               if s.get("codec_type") == "subtitle"]
    cmd = [_bin("ffmpeg"), "-y", "-i", video_path, "-map", "0:v:0",
           "-map", "0:%s" % audio_track_index, "-c:v", "copy", "-c:a", "copy"]
    for idx in sub_idx:
        cmd += ["-map", "0:%s" % idx, "-c:s", "copy"]
    cmd.append(output_path)
    if not run_ffmpeg(cmd, timeout=600):
        return False
    return os.path.exists(output_path)


# --------------------------------------------------------------------------
# External sidecar subtitles (web_media_live_6.py)
# --------------------------------------------------------------------------
_EXT_SUB_RE = re.compile(r"\.([a-z]{2,3})\.(vtt|srt|ass|ssa)$", re.I)


def get_external_subtitles(vpath):
    """Sidecar subtitle files next to a video (web_media_live_6.py)."""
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


def best_subtitle_index(subtitle_tracks):
    """Auto-select the highest-value subtitle track (web_media_live_3.10.py)."""
    if not subtitle_tracks:
        return None
    priority = {"full": 0, "partial": 1, "unknown": 2, "signs": 3, "empty": 4}
    best = min(subtitle_tracks,
               key=lambda t: priority.get(t.get("content_kind", "unknown"), 99))
    return best.get("index")


def ensure_subtitle_vtt(video_filename, vpath, track_index, cat="subtitle"):
    """Return a cached VTT path for an embedded track, extracting if needed."""
    out = os.path.join(config.PATHS["sub_cache"], _sha(video_filename, track_index) + ".vtt")
    if not os.path.exists(out):
        logging_mod.info(cat, "extracting subtitle %s track %s" % (video_filename, track_index))
        if not extract_subtitle_to_vtt(vpath, track_index, out):
            return None
    return out if os.path.exists(out) else None


def ensure_external_vtt(sub_name):
    """Convert a sidecar subtitle to WebVTT, caching the result."""
    spath = os.path.join(video_folder(), sub_name)
    if not os.path.isfile(spath):
        return None
    if spath.lower().endswith(".vtt"):
        return spath
    out = os.path.join(config.PATHS["sub_cache"], _sha(sub_name) + ".vtt")
    if not os.path.exists(out):
        if not extract_subtitle_to_vtt(spath, 0, out):
            return None
    return out if os.path.exists(out) else None


# --------------------------------------------------------------------------
# Background probe (web_media_live_3.8.py)
# --------------------------------------------------------------------------
_probe_lock = threading.Lock()
_probe_state = {}


def _run_probe(video_path, filename):
    with _probe_lock:
        _probe_state[filename] = {"status": "running", "started": time.time()}
    try:
        get_video_tracks(video_path)
        with _probe_lock:
            _probe_state[filename] = {"status": "done",
                                      "started": time.time(), "finished": time.time()}
        logging_mod.info("cache", "probe done: %s" % filename)
    except Exception as e:
        with _probe_lock:
            _probe_state[filename] = {"status": "error", "error": str(e)}


def start_probe(video_path, filename):
    with _probe_lock:
        st = _probe_state.get(filename)
        if st and st.get("status") == "running":
            return
    threading.Thread(target=_run_probe, args=(video_path, filename), daemon=True).start()


def probe_status(filename):
    with _probe_lock:
        return dict(_probe_state.get(filename, {"status": "idle"}))


# --------------------------------------------------------------------------
# Device detection (web_media_live_3.5.1.py)
# --------------------------------------------------------------------------
def detect_client(user_agent):
    ua = (user_agent or "").lower()
    if any(x in ua for x in ("iphone", "ipod")):
        device = "ios-phone"
    elif "ipad" in ua or ("macintosh" in ua and "mobile" in ua):
        device = "ios-tablet"
    elif "android" in ua and "mobile" in ua:
        device = "android-phone"
    elif "android" in ua:
        device = "android-tablet"
    elif any(x in ua for x in ("smart-tv", "smarttv", "appletv", "roku",
                               "googletv", "hbbtv", "tizen", "web0s")):
        device = "tv"
    elif "mobile" in ua:
        device = "mobile"
    else:
        device = "desktop"
    return {"device": device, "ua": ua[:160]}


# --------------------------------------------------------------------------
# LAN IP discovery (web_media_live_3.10.py) — no mDNS.
# --------------------------------------------------------------------------
def get_local_ips():
    ips = set()
    # Prefer the interface list the Android app enumerated (covers LAN + VPN + mobile),
    # so the dashboard doesn't show only the socket.connect() primary (e.g. the VPN IP).
    try:
        for ip in (config.CFG.get("all_ips") or []):
            if ip:
                ips.add(ip)
    except Exception:
        pass
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ips.add(s.getsockname()[0])
        s.close()
    except Exception:
        pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ips.add(info[4][0])
    except Exception:
        pass
    out = [ip for ip in ips if not ip.startswith("127.") and not ip.startswith("169.254.")]

    def rank(ip):
        if ip.startswith("192.168."):
            return 0
        if ip.startswith("10."):
            return 1
        if ip.startswith("172."):
            return 2
        return 3
    return sorted(out, key=rank)


# --------------------------------------------------------------------------
# Legacy-TV detection (web_media_live__9.py)
# --------------------------------------------------------------------------
def is_legacy_tv(user_agent):
    if not user_agent:
        return True
    ua = user_agent.lower()
    tv_patterns = ["samsungtv", "lgtv", "smarttv", "vizio", "tizen", "webos",
                   "panasonic", "sharp", "philips", "sony", "kdl", "bravia",
                   "xiaomi tv", "applecoremedia", "playstation 3", "ps3",
                   "playstation 4", "ps4", "xbox 360", "xbox one", "netcast",
                   "smart-tv", "hbbtv", "ce-html"]
    modern = ["chrome/", "firefox/", "safari/537", "edg/", "opr/", "crios/",
              "fxios/", "gsa/"]
    is_tv = any(p in ua for p in tv_patterns)
    is_modern = any(m in ua for m in modern)
    if not is_tv and not is_modern:
        if "trident/" in ua:
            return True
        if "safari/" in ua and "version/3" in ua:
            return True
    return is_tv and not is_modern


# --------------------------------------------------------------------------
# Cache cleanup (V4 §4)
# --------------------------------------------------------------------------
CACHE_DIRS = ("sub_cache", "audio_cache", "tracks_cache", "temp")


def clear_caches():
    """Delete generated caches only — never user media, uploads, config/auth."""
    removed = []
    for key in CACHE_DIRS:
        d = config.PATHS.get(key)
        if not d or not os.path.isdir(d):
            continue
        # Safety: never touch the video folder or the data base.
        if os.path.abspath(d) in (os.path.abspath(video_folder()),
                                  os.path.abspath(config.PATHS["base"])):
            continue
        try:
            shutil.rmtree(d, ignore_errors=True)
            os.makedirs(d, exist_ok=True)
            removed.append(os.path.basename(d))
        except Exception as e:
            logging_mod.warning("cache", "clear %s failed: %s" % (d, e))
    logging_mod.info("cache", "cleared caches: %s" % (", ".join(removed) or "none"))
    return removed


def cleanup_stale_temp(max_age_seconds=3600):
    """Remove abandoned temp files from prior sessions on startup."""
    removed = 0
    temp = config.PATHS.get("temp")
    if not temp or not os.path.isdir(temp):
        return 0
    cutoff = time.time() - max_age_seconds
    for name in os.listdir(temp):
        full = os.path.join(temp, name)
        try:
            if os.path.isfile(full) and os.path.getmtime(full) < cutoff:
                os.remove(full)
                removed += 1
        except OSError:
            pass
    if removed:
        logging_mod.info("cache", "removed %d stale temp files" % removed)
    return removed


# --------------------------------------------------------------------------
# On-device system stats bridge (V4) — MIUI / Android 16 SELinux blocks
# /proc/stat, /proc/loadavg and getloadavg() for untrusted apps, so
# psutil.cpu_percent() and server._proc_cpu_percent() return None on the phone.
# SystemStats.kt samples the readable /proc/self/stat on a daemon thread and
# caches a real per-process CPU% (and a bonus RAM%). These helpers expose it.
# --------------------------------------------------------------------------
def _system_stats_bridge():
    """Return the SystemStats Kotlin object, or None (e.g. on desktop)."""
    try:
        from com.webmedialive.library import SystemStats
        return SystemStats
    except Exception:
        return None


def android_cpu_percent():
    """On-device process CPU% via the Kotlin /proc/self/stat sampler.

    Returns a float (>= 0.0) when the bridge is ready, else None.
    """
    b = _system_stats_bridge()
    if b is None:
        return None
    try:
        if not b.isReady():
            return None
        v = float(b.cpuPercent())
        return v if v >= 0.0 else None
    except Exception:
        return None


def android_ram_percent():
    """On-device RAM used% via the Kotlin bridge (bonus; RAM works in Python).

    Returns a float (>= 0.0) when available, else None.
    """
    b = _system_stats_bridge()
    if b is None:
        return None
    try:
        v = float(b.ramPercent())
        return v if v >= 0.0 else None
    except Exception:
        return None
