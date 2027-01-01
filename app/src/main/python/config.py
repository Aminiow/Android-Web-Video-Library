# -*- coding: utf-8 -*-
"""
config.py — Runtime configuration + PENDING-config lifecycle (V4 §3).

Source lineage:
  * CFG defaults mirror web_media_live_3.10.py CLI defaults and
    web_media_live__8.py SERVER_CONFIG / ServerConfigManager.
  * The restart-required vs immediate split and the PENDING store implement the
    V4 server-lifecycle contract described in the V4 spec section 3.

This module is dependency-free (stdlib only) so it can be imported before Flask
exists and from both the Android (Chaquopy) and desktop runtimes.
"""
import os
import json
import copy

# --------------------------------------------------------------------------
# Key classification (V4 §3)
# --------------------------------------------------------------------------
# Changing these while the server is running is NOT applied live; it is stored
# as PENDING and only takes effect after a restart (stop+start or explicit
# restart).
RESTART_REQUIRED_KEYS = {"port", "host", "bind_mode", "video_path", "data_dir"}

# Everything else that a user can set is "immediate": safe to apply to the live
# process without restarting the WSGI server.
IMMEDIATE_KEYS = {
    "admin_user", "admin_pass", "global_textbox", "power_saver",
    "theme", "lang", "ui_mode", "admin_approve_ttl", "upload_max_files",
    "all_ips",
}

KNOWN_KEYS = RESTART_REQUIRED_KEYS | IMMEDIATE_KEYS

# bind_mode -> host binding (V4 §8: no mDNS; direct IP+port only).
BIND_HOST = {
    "lan": "0.0.0.0",
    "local": "127.0.0.1",
    "internet": "0.0.0.0",
}

# --------------------------------------------------------------------------
# Active configuration (what the running server actually uses).
# --------------------------------------------------------------------------
CFG = {
    "video_path": "",
    "port": 5000,
    "host": "0.0.0.0",
    "bind_mode": "lan",
    "admin_user": "admin",
    "admin_pass": "",
    "global_textbox": False,
    "power_saver": True,
    "data_dir": os.path.abspath("."),
    "theme": "dark",
    "lang": "en",
    # Default web interface. The Android app sends this (Settings > UI). "legacy"
    # is the compatibility default; "modern" makes the root serve the modern UI.
    "ui_mode": "legacy",
    # Seconds a phone-side pending-admin approval stays valid (V4 §5).
    "admin_approve_ttl": 120,
    # Maximum number of files a single upload token may accept.
    "upload_max_files": 10,
    # Interface IPv4 addresses passed by the Android app (NetworkUtils.activeIPv4),
    # so the web dashboard lists every real IP (LAN/VPN/mobile), not just the one
    # socket.connect() would pick. Updated on each start/configure.
    "all_ips": [],
}

# Pending restart-required settings that have not been applied to a live server.
PENDING = {}

# Derived filesystem layout, recomputed by setup_paths().
PATHS = {
    "base": "",
    "video_folder": "",
    "sub_cache": "",
    "audio_cache": "",
    "tracks_cache": "",
    "temp": "",
    "admins": "",
    "config": "",
    "users": "",
    "sessions": "",
    "tokens": "",
}


def _coerce(key, value):
    """Normalise a raw value coming from the Kotlin JSON blob."""
    if key == "port":
        try:
            return int(value)
        except (TypeError, ValueError):
            return CFG["port"]
    if key == "admin_approve_ttl":
        try:
            return int(value)
        except (TypeError, ValueError):
            return CFG["admin_approve_ttl"]
    if key == "upload_max_files":
        try:
            return int(value)
        except (TypeError, ValueError):
            return CFG["upload_max_files"]
    if key in ("global_textbox", "power_saver"):
        if isinstance(value, str):
            return value.lower() in ("true", "1", "on", "yes")
        return bool(value)
    if key == "all_ips":
        try:
            return [str(x) for x in value]
        except TypeError:
            return []
    return value


def parse_raw(raw):
    """Accept a JSON string, a dict, or a Java Map-ish object -> plain dict."""
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except Exception:
            return {}
    elif not isinstance(raw, dict):
        try:
            raw = dict(raw)
        except Exception:
            return {}
    if not isinstance(raw, dict):
        return {}
    return {k: v for k, v in raw.items() if k in KNOWN_KEYS}


def configure(raw, running=False):
    """Apply user settings.

    * Immediate keys are written straight into CFG (live process).
    * Restart-required keys go to CFG when the server is *not* running, and to
      PENDING when it *is* running (they must not affect the live server).
    Returns the dict of restart-required keys that were deferred to PENDING.
    """
    data = parse_raw(raw)
    deferred = {}
    for key, value in data.items():
        value = _coerce(key, value)
        if key in RESTART_REQUIRED_KEYS:
            if running:
                if CFG.get(key) != value:
                    PENDING[key] = value
                    deferred[key] = value
                else:
                    PENDING.pop(key, None)
            else:
                CFG[key] = value
        else:
            CFG[key] = value
    # bind_mode drives host unless host was given explicitly.
    if not data.get("host") and data.get("bind_mode"):
        if not running:
            CFG["host"] = BIND_HOST.get(CFG["bind_mode"], CFG["host"])
        else:
            PENDING["host"] = BIND_HOST.get(CFG["bind_mode"], CFG["host"])
    setup_paths()
    return deferred


def setup_paths():
    """(Re)compute directory layout from CFG and create cache/config dirs."""
    base = os.path.abspath(os.path.expanduser(CFG.get("data_dir") or os.path.abspath(".")))
    vp = CFG.get("video_path") or ""
    video_folder = os.path.abspath(os.path.expanduser(vp)) if vp else ""

    PATHS["base"] = base
    PATHS["video_folder"] = video_folder
    PATHS["sub_cache"] = os.path.join(base, "sub_cache")
    PATHS["audio_cache"] = os.path.join(base, "audio_cache")
    PATHS["tracks_cache"] = os.path.join(base, "tracks_cache")
    PATHS["temp"] = os.path.join(base, "temp")
    PATHS["admins"] = os.path.join(base, "admins")
    PATHS["config"] = os.path.join(base, "config")
    PATHS["users"] = os.path.join(base, "users")
    PATHS["sessions"] = os.path.join(base, "sessions")
    PATHS["tokens"] = os.path.join(base, "tokens")
    return PATHS


def create_runtime_dirs():
    """Create the directories the server writes to (never the video folder)."""
    created = []
    for key in ("sub_cache", "audio_cache", "tracks_cache", "temp",
                "admins", "config", "users", "sessions", "tokens"):
        d = PATHS.get(key)
        if d:
            try:
                os.makedirs(d, exist_ok=True)
                created.append(d)
            except OSError:
                pass
    return created


# --------------------------------------------------------------------------
# PENDING accessors (V4 §3)
# --------------------------------------------------------------------------
def has_pending():
    return bool(PENDING)


def pending_keys():
    return sorted(PENDING.keys())


def restart_required():
    return bool(PENDING)


def merge_pending_to_active():
    """Apply every pending restart-required key to CFG at once (single restart).
    Called on stop+start or an explicit restart. Returns the keys applied."""
    applied = list(PENDING.keys())
    for key, value in PENDING.items():
        CFG[key] = value
    PENDING.clear()
    if "bind_mode" in applied and "host" not in applied:
        CFG["host"] = BIND_HOST.get(CFG["bind_mode"], CFG["host"])
    setup_paths()
    return applied


def active_public():
    """A copy of the live config safe to expose over /api/config."""
    out = copy.deepcopy(CFG)
    # Never leak the admin password over an API.
    out["admin_pass"] = "***" if out.get("admin_pass") else ""
    return out


def pending_public():
    return copy.deepcopy(PENDING)


def get(key, default=None):
    return CFG.get(key, default)
