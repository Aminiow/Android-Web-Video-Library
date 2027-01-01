# -*- coding: utf-8 -*-
"""
logging_mod.py — Session-scoped in-memory log ring buffer (V4 §7).

Features:
  * Levels: debug / info / warning / error.
  * Categories: server, network, playback, audio, subtitle, upload, cache,
    config, auth.
  * A fixed-capacity deque (ring buffer) so memory is bounded on Android.
  * Query API used by /api/logs: filter by level, category and free-text q.
  * clear() support.
  * NEVER logs passwords/tokens — a scrubbing pass drops obvious secrets.

Stdlib only. Thread-safe via a lock (Flask serves threaded requests).
"""
import time
import threading
from collections import deque

LEVELS = ("debug", "info", "warning", "error")
_LEVEL_RANK = {"debug": 10, "info": 20, "warning": 30, "error": 40}

CATEGORIES = (
    "server", "network", "playback", "audio", "subtitle",
    "upload", "cache", "config", "auth",
)

_BUFFER = deque(maxlen=2000)
_LOCK = threading.Lock()
_ENABLED = True

# Keys whose values must never be written verbatim into a log line.
_SENSITIVE_KEYS = ("password", "passwd", "pass", "token", "secret", "cookie",
                   "authorization", "admin_pass")
_SCRUB_MARK = "***"


def set_enabled(flag):
    global _ENABLED
    _ENABLED = bool(flag)


def _scrub(message):
    """Redact `key=value` / `key: value` pairs whose key looks sensitive."""
    text = str(message)
    low = text.lower()
    for key in _SENSITIVE_KEYS:
        idx = low.find(key)
        while idx != -1:
            # find the separator after the key, then blank the value up to the
            # next delimiter / end.
            sep = -1
            for cand in ("=", ":"):
                p = text.find(cand, idx)
                if p != -1 and (sep == -1 or p < sep):
                    sep = p
            if sep == -1:
                break
            start = sep + 1
            while start < len(text) and text[start] == " ":
                start += 1
            end = start
            while end < len(text) and text[end] not in " ,;&\n\t'\"}":
                end += 1
            if end > start:
                text = text[:start] + _SCRUB_MARK + text[end:]
                low = text.lower()
            idx = low.find(key, end)
    return text


def log(level, category, message, **extra):
    if not _ENABLED:
        return
    level = level if level in _LEVEL_RANK else "info"
    category = category if category in CATEGORIES else "server"
    entry = {
        "ts": time.time(),
        "time": time.strftime("%Y-%m-%d %H:%M:%S"),
        "level": level,
        "category": category,
        "message": _scrub(message),
    }
    if extra:
        entry["extra"] = {k: _scrub(v) for k, v in extra.items()}
    with _LOCK:
        _BUFFER.append(entry)


def debug(category, message, **extra):
    log("debug", category, message, **extra)


def info(category, message, **extra):
    log("info", category, message, **extra)


def warning(category, message, **extra):
    log("warning", category, message, **extra)


def error(category, message, **extra):
    log("error", category, message, **extra)


def query(level=None, category=None, q=None, limit=200):
    """Return matching entries, newest first."""
    min_rank = _LEVEL_RANK.get(level, 0) if level else 0
    needle = q.lower() if q else None
    out = []
    with _LOCK:
        snapshot = list(_BUFFER)
    for entry in reversed(snapshot):
        if min_rank and _LEVEL_RANK[entry["level"]] < min_rank:
            continue
        if category and entry["category"] != category:
            continue
        if needle and needle not in entry["message"].lower():
            continue
        out.append(entry)
        if len(out) >= limit:
            break
    return out


def clear():
    with _LOCK:
        _BUFFER.clear()


def stats():
    with _LOCK:
        counts = {c: 0 for c in CATEGORIES}
        levels = {l: 0 for l in LEVELS}
        for e in _BUFFER:
            counts[e["category"]] = counts.get(e["category"], 0) + 1
            levels[e["level"]] = levels.get(e["level"], 0) + 1
        return {"total": len(_BUFFER), "by_category": counts, "by_level": levels}
