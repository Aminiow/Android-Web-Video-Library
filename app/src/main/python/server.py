# -*- coding: utf-8 -*-
"""
server.py — WebMediaLive V4 backend entry module (Android calls this "server").

Public entry points (V4 module contract):
    configure(cfg_json: str)   -> apply user settings (JSON string)
    start_server()             -> BLOCK in a WSGI server thread until stop_server()
    stop_server()              -> signal shutdown AND clear temporary caches
    get_status() -> dict       -> {running, port, host, ips, videos, active_users}

This module owns Flask routing, the two-UI interface selection, the server
lifecycle + PENDING-config API, cache cleanup on stop, auth/admin wiring, secure
upload tokens, the logging API, live stats, and the optional global text box.

Feature -> source lineage is documented per section and in the sibling modules.
"""
import os
import re
import time
import json
import threading

from flask import (
    Flask, request, send_file, redirect, abort, session, g,
    jsonify, url_for, Response,
)

import config
import logging_mod
import media
import auth
import ui_modern
import ui_legacy

# --------------------------------------------------------------------------
# Flask app + optional Socket.IO (GlobalTextBox_WebSocket_1.py)
# --------------------------------------------------------------------------
app = Flask(__name__)
app.config["DEBUG"] = False          # V4 §5: never debug
app.config["MAX_CONTENT_LENGTH"] = 3 * 1024 ** 3   # web_media_live__3.py

try:
    from flask_socketio import SocketIO, send as sio_send
    _HAVE_SOCKETIO = True
except Exception:
    _HAVE_SOCKETIO = False

socketio = None
_textbox_registered = False

# Seed config paths from defaults ONLY. Do NOT touch the filesystem at import:
# on Android the app source dir is read-only, so any write here would fail or
# (worse) persist the session secret to the wrong path and reset it every boot.
# Real init (secret, admin/token managers, runtime dirs) happens in configure()
# and start_server(), which run after data_dir is known.
config.setup_paths()
app.secret_key = None  # set for real in configure()/start_server()

# --------------------------------------------------------------------------
# Module singletons (rebuilt by configure / on first use against data_dir)
# --------------------------------------------------------------------------
admin_manager = None
access = auth.AccessControl()
tokens = None


def _ensure_singletons():
    """Build admin_manager/tokens against the current data_dir if not yet done."""
    global admin_manager, tokens
    if admin_manager is None:
        admin_manager = auth.AdminManager(os.path.join(config.PATHS["admins"], "admins.json"))
    if tokens is None:
        tokens = auth.UploadTokenManager(os.path.join(config.PATHS["tokens"], "upload_tokens.json"))

_server_cfg = dict({"max_users": 2, "max_uploaders": 1, "page_size": 50,
                    "sort_by": "name", "sort_dir": "asc", "allow_upload": True,
                    "power_saver": True})

_server = None
_server_thread = None
_running = False
_lifecycle_lock = threading.Lock()

# Active-stream guard so cache cleanup never races a mid-flight response (V4 §4).
_active_streams = 0
_streams_lock = threading.Lock()


def _cfg_file():
    return os.path.join(config.PATHS["config"], "server_config.json")


def get_server_cfg():
    global _server_cfg
    saved = auth.read_json_enc(_cfg_file(), {}) or {}
    merged = dict(_server_cfg)
    merged.update(saved)
    _server_cfg = merged
    return merged


def save_server_cfg(cfg):
    global _server_cfg
    _server_cfg = cfg
    auth.write_json_enc(_cfg_file(), cfg)


# --------------------------------------------------------------------------
# Jinja helper used by admin token tables
# --------------------------------------------------------------------------
@app.template_filter("ts")
def _ts_filter(value):
    try:
        return time.strftime("%Y-%m-%d %H:%M", time.localtime(float(value)))
    except Exception:
        return str(value)


# --------------------------------------------------------------------------
# Interface selection (V4 §2)
# --------------------------------------------------------------------------
def _pick_mode():
    # V4: the modern interface is a dedicated ROUTE (/modern), not a query var.
    # The chosen mode is remembered (session + cookie) so the shared sub-pages
    # (/settings, /upload, /admin, /video...) render consistently with the entry.
    path = request.path
    if path == "/modern":
        session["wml_mode"] = "modern"
        return "modern"
    if path == "/legacy":
        session["wml_mode"] = "legacy"
        return "legacy"
    cookie = request.cookies.get("wml_mode")
    if cookie in ("legacy", "modern"):
        return cookie
    saved = session.get("wml_mode")
    if saved in ("legacy", "modern"):
        return saved
    # No explicit browser choice yet -> honour the app's configured default
    # (Settings > UI, sent as ui_mode). Legacy is the compatibility fallback.
    default = config.CFG.get("ui_mode", "legacy")
    if default in ("legacy", "modern"):
        return default
    return "legacy"


def _ui(mode):
    return ui_legacy if mode == "legacy" else ui_modern


# --------------------------------------------------------------------------
# Request guard + activity tracking (web_media_live__8.py)
# --------------------------------------------------------------------------
@app.before_request
def _guard():
    if getattr(g, "_counted_stream", False):
        return
    ip = request.remote_addr
    if access.is_blocked_ip(ip):
        logging_mod.info("auth", "blocked request from %s" % ip)
        abort(403)
    uid = _current_user_id()
    if access.is_blocked_user(uid) and request.path.startswith(("/video", "/subtitles")):
        abort(403)
    # The phone's own localhost polls (its native screens / health checks) must NOT
    # be counted as network users, otherwise the active-user count balloons with
    # throwaway session ids from 127.0.0.1. Only count real remote clients.
    if not _is_loopback(ip):
        access.track(uid, ip)
    g.mode = _pick_mode()
    # Track an in-flight streaming response for the cache-cleanup guard.
    if request.path.startswith(("/video", "/subtitles", "/subtitle", "/audio")):
        global _active_streams
        with _streams_lock:
            _active_streams += 1
        g._counted_stream = True


@app.after_request
def _after(resp):
    if getattr(g, "_counted_stream", False):
        global _active_streams
        with _streams_lock:
            _active_streams = max(0, _active_streams - 1)
    # Persist the mode ONLY when the user deliberately visited a mode route, so a
    # fresh browser still honours the app's configured ui_mode default instead of
    # being locked to whatever the very first request resolved to.
    if request.path in ("/modern", "/legacy") and g.get("mode"):
        resp.set_cookie("wml_mode", g.get("mode"), max_age=31536000, httponly=True)
    return resp


def _is_loopback(ip):
    return bool(ip) and (ip.startswith("127.") or ip == "::1" or ip == "localhost")


def _current_user_id():
    # Stable per-browser id via a long-lived signed session cookie. Browsers that
    # keep cookies reuse the same id; separate browsers on the same IP stay distinct.
    if "user_id" not in session:
        session["user_id"] = os.urandom(8).hex()
        session.permanent = True
    return session["user_id"]


# --------------------------------------------------------------------------
# Context builder shared by both UIs
# --------------------------------------------------------------------------
def _base_ctx():
    mode = g.get("mode") or "legacy"
    return {
        "mode": mode,
        "toggle_url": "/legacy" if mode == "modern" else "/modern",
        "toggle_label": ("Legacy / TV view" if mode == "modern" else "Modern view"),
        "allow_upload": bool(get_server_cfg().get("allow_upload")),
        "prefs": auth.load_user_settings(_current_user_id()),
        "textbox_enabled": bool(config.CFG.get("global_textbox")) and socketio is not None,
        "start_theme": config.CFG.get("theme", "dark"),
        "pending_restart": config.has_pending(),
        "pending_keys": ", ".join(config.pending_keys()),
    }


# --------------------------------------------------------------------------
# Routes — library + player
# --------------------------------------------------------------------------
@app.route("/")
@app.route("/modern")
@app.route("/legacy")
def index():
    query = request.args.get("q", "")
    selected = request.args.get("play")
    audio_param = request.args.get("audio", type=int)
    subtitle_param = request.args.get("subtitle", type=int)

    cfg = get_server_cfg()
    folder = media.video_folder()
    all_files = media.get_video_files()
    filtered = [f for f in all_files if query.lower() in f.lower()] if query else list(all_files)
    prefs = auth.load_user_settings(_current_user_id())

    sort_by = request.args.get("sort", prefs.get("sort_by", cfg["sort_by"]))
    sort_dir = request.args.get("dir", prefs.get("sort_dir", cfg["sort_dir"]))
    items = []
    for f in filtered:
        m = media.file_meta(folder, f)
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
    audio_tracks, subtitle_tracks, external_subs, embedded_cues = [], [], [], []
    sel_sub = subtitle_param

    if final_video:
        vpath = os.path.join(folder, final_video)
        tracks = media.get_video_tracks(vpath)
        audio_tracks = tracks["audio"]
        subtitle_tracks = tracks["subtitle"]
        external_subs = tracks.get("external", [])
        media.start_probe(vpath, final_video)

        if sel_sub is None and subtitle_tracks:
            sel_sub = media.best_subtitle_index(subtitle_tracks)
        if isinstance(sel_sub, str) and sel_sub.startswith("ext:"):
            vtt = media.ensure_external_vtt(sel_sub[4:])
        elif sel_sub is not None and sel_sub != "none":
            vtt = media.ensure_subtitle_vtt(final_video, vpath, sel_sub)
        else:
            vtt = None
        if vtt and os.path.exists(vtt):
            try:
                with open(vtt, "r", encoding="utf-8", errors="ignore") as f:
                    embedded_cues = media.parse_vtt_for_server(f.read())
            except Exception:
                embedded_cues = []

    ctx = _base_ctx()
    ctx.update(query=query, all_files=all_files, files=page_items, total=total,
               page=page, pages=pages, sort_by=sort_by, sort_dir=sort_dir,
               selected_video=final_video, audio_tracks=audio_tracks,
               audio_param=audio_param, subtitle_tracks=subtitle_tracks,
               subtitle_param=(sel_sub if final_video else None),
               external_subs=external_subs, embedded_cues=embedded_cues)
    return _ui(ctx["mode"]).render_index(ctx)


def _range_response(path, mimetype):
    """Manual HTTP Range generator (web_media_live_3.5.1.py)."""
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
        chunk = 256 * 1024
        with open(path, "rb") as f:
            f.seek(start)
            remaining = end - start + 1
            while remaining > 0:
                data = f.read(min(chunk, remaining))
                if not data:
                    break
                if config.CFG.get("power_saver"):
                    time.sleep(0.003)
                remaining -= len(data)
                yield data

    if range_hdr:
        headers["Content-Range"] = "bytes %d-%d/%d" % (start, end, file_size)
        return Response(gen(), status=206, headers=headers, mimetype=mimetype)
    return send_file(path, mimetype=mimetype, conditional=True)


@app.route("/video/<path:filename>")
def play_video(filename):
    folder = media.video_folder()
    orig = os.path.join(folder, filename)
    if not os.path.isfile(orig):
        abort(404)
    mime = media.mime_for(filename)
    prefs = auth.load_user_settings(_current_user_id())
    if prefs.get("force_h264_only"):
        if os.path.splitext(filename)[1].lower() not in (".mp4", ".m4v"):
            return "Format not supported (H.264 only). Disable in Settings.", 415

    audio_track = request.args.get("audio", type=int)
    if audio_track is None:
        # Direct streaming: send_file with conditional Range support.
        return send_file(orig, mimetype=mime, conditional=True)

    # Server-side remux to swap the audio track, then stream the cache file.
    cache_key = media._sha(filename, audio_track)
    ext = filename.rsplit(".", 1)[1].lower()
    cache_path = os.path.join(config.PATHS["audio_cache"], "%s.%s" % (cache_key, ext))
    if not os.path.exists(cache_path):
        logging_mod.info("audio", "remux %s track %s" % (filename, audio_track))
        if not media.remux_with_audio(orig, audio_track, cache_path):
            return "Failed to remux audio track (ffmpeg unavailable?)", 500
    return _range_response(cache_path, media.mime_for(cache_path))


@app.route("/subtitles/<path:video_filename>/<int:track_index>.vtt")
def serve_subtitle(video_filename, track_index):
    vpath = os.path.join(media.video_folder(), video_filename)
    if not os.path.isfile(vpath):
        abort(404)
    vtt = media.ensure_subtitle_vtt(video_filename, vpath, track_index)
    if not vtt:
        return "Failed to extract subtitle", 500
    return send_file(vtt, mimetype="text/vtt", conditional=True)


@app.route("/subtitle/<path:name>")
def serve_external_subtitle(name):
    vtt = media.ensure_external_vtt(name)
    if not vtt:
        abort(404)
    return send_file(vtt, mimetype="text/vtt", conditional=True)


@app.route("/audio/<path:filename>/<int:track>")
def audio_track(filename, track):
    """Stream a single audio track extracted to m4a (web_media_live__7.py)."""
    vpath = os.path.join(media.video_folder(), filename)
    if not os.path.isfile(vpath):
        abort(404)
    out = os.path.join(config.PATHS["audio_cache"], media._sha(filename, "a", track) + ".m4a")
    if not os.path.exists(out):
        ok = media.subprocess_ok([media._bin("ffmpeg"), "-y", "-i", vpath, "-map", "0:%d" % track,
                                  "-vn", "-c:a", "aac", "-b:a", "192k", out])
        if not ok or not os.path.exists(out):
            return "Failed to extract audio (ffmpeg unavailable?)", 503
    return send_file(out, mimetype="audio/mp4", conditional=True)


@app.route("/tracks/<path:filename>")
def get_tracks_api(filename):
    vpath = os.path.join(media.video_folder(), filename)
    if not os.path.isfile(vpath):
        abort(404)
    return jsonify(media.get_video_tracks(vpath))


@app.route("/probe_status/<path:filename>")
def probe_status(filename):
    return jsonify(media.probe_status(filename))


@app.route("/probe/<path:filename>", methods=["POST"])
def probe_start(filename):
    vpath = os.path.join(media.video_folder(), filename)
    if os.path.isfile(vpath):
        media.start_probe(vpath, filename)
    return jsonify(media.probe_status(filename))


# --------------------------------------------------------------------------
# Settings (the interface toggle is the /modern and /legacy routes above)
# --------------------------------------------------------------------------
@app.route("/settings", methods=["GET", "POST"])
def settings():
    uid = _current_user_id()
    prefs = auth.load_user_settings(uid)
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
        auth.save_user_settings(uid, prefs)
        return redirect(url_for("index"))
    ctx = _base_ctx()
    ctx["prefs"] = prefs
    return _ui(ctx["mode"]).render_settings(ctx)


# --------------------------------------------------------------------------
# Uploads (V4 §6): admin-only by default, or via a valid temporary token
# --------------------------------------------------------------------------
@app.route("/upload", methods=["GET", "POST"])
def upload():
    cfg = get_server_cfg()
    admin_user = session.get("admin_user")
    token_value = request.values.get("token", "").strip()
    token_rec = None
    if token_value:
        try:
            token_rec = tokens.validate(token_value)
        except auth.TokenError as e:
            return _upload_page(message="Upload rejected: %s" % e)

    if not admin_user and not token_rec:
        if not cfg.get("allow_upload"):
            return _upload_page(message="Uploads are disabled by the administrator.")
        return _upload_page(message="Administrator login or a valid upload token is required.")

    dest = (token_rec or {}).get("dest_folder") or media.video_folder()
    max_bytes = (token_rec or {}).get("max_bytes", 3 * 1024 ** 3)

    if request.method == "POST":
        # A valid upload token is explicit authorization; do NOT gate token uploads
        # by the active-user count (that was rejecting the 2nd/3rd sequential files).
        if not token_rec and not admin_user and access.active_count() >= int(cfg.get("max_users", 2)):
            return _upload_page(message="Server busy: too many active users right now.")
        # The client uploads files one at a time and marks the LAST request final=1;
        # the token is only revoked on finalize (or once its file limit is reached).
        final = str(request.values.get("final", "")).lower() in ("1", "true", "yes", "on")
        saved = []
        rejected = []
        for key, fs in request.files.items(multi=True):
            if not fs or not fs.filename:
                continue
            head = fs.stream.read(16)
            fs.stream.seek(0)
            try:
                safe, ext, fmt = auth.validate_upload(fs.filename, head, media.VIDEO_EXTENSIONS)
            except auth.TokenError as e:
                rejected.append("%s: %s" % (fs.filename, e))
                continue
            # Measure the real payload size (multipart parts often omit
            # content_length) before touching disk.
            try:
                fs.stream.seek(0, os.SEEK_END)
                size = fs.stream.tell()
                fs.stream.seek(0)
            except Exception:
                size = int(fs.content_length or 0)
            if token_rec:
                remaining = max(0, int(token_rec.get("max_bytes", 0)) - int(token_rec.get("bytes_used", 0)))
                if size and size > remaining:
                    rejected.append("%s: exceeds remaining size limit" % safe)
                    continue
            elif size and size > max_bytes:
                rejected.append("%s: exceeds size limit" % safe)
                continue
            unique = media.safe_filename(dest, safe)
            target = auth.safe_destination(dest, unique)
            fs.save(target)
            saved.append(unique)
            if token_rec:
                tokens.record(token_rec["token"], size, ip=request.remote_addr)
                tokens.note_files(token_rec["token"], [unique])
            logging_mod.info("upload", "saved %s (%s) via %s" % (
                unique, fmt, "token" if token_rec else "admin"))
        msg = ("Rejected: " + "; ".join(rejected)) if rejected else ""
        if token_rec and saved:
            rec_now = next((t for t in tokens.list() if t["token"] == token_rec["token"]), token_rec)
            limit_hit = rec_now.get("files_used", 0) >= rec_now.get("max_files", 1)
            if final or limit_hit:
                tokens.revoke(token_rec["token"])
                logging_mod.info("upload", "token %s... revoked after upload" % token_rec["token"][:8])
                if not msg:
                    msg = "Upload complete. The upload token has been revoked."
            elif not msg:
                msg = "Uploaded %d file(s); send the rest or the token stays valid until it expires." % len(saved)
        return _upload_page(saved=saved, message=msg, token=token_value)
    return _upload_page(token=token_value)


@app.route("/upload/cancel", methods=["POST"])
def upload_cancel():
    """Abort an in-progress token upload: delete any partial files it saved and
    revoke the token, so an abandoned upload (e.g. 1 of 3 sent) leaves nothing."""
    token_value = request.values.get("token", "").strip()
    if not token_value:
        return jsonify({"ok": False, "reason": "no token"}), 400
    removed = tokens.cancel(token_value)
    logging_mod.info("upload", "upload cancelled for token %s... (%d files removed)" % (token_value[:8], removed))
    return jsonify({"ok": True, "removed": removed})


def _upload_page(saved=None, message="", token=""):
    ctx = _base_ctx()
    ctx.update(saved=saved or [], message=message, token=token)
    return _ui(ctx["mode"]).render_upload(ctx)


# --------------------------------------------------------------------------
# Setup (forced when no admin exists) + Admin panel (web_media_live__8.py)
# --------------------------------------------------------------------------
@app.route("/setup", methods=["GET", "POST"])
def setup():
    if admin_manager.admin_exists():
        return redirect(url_for("admin_panel"))
    if request.method == "POST":
        ok, msg = admin_manager.create_admin(
            request.form.get("username", "").strip(),
            request.form.get("password", ""), "Super Admin")
        if ok:
            session["admin_user"] = request.form.get("username", "").strip()
            logging_mod.info("auth", "initial admin created via setup")
            return redirect(url_for("admin_panel"))
        return _setup_page(error=msg)
    return _setup_page()


def _setup_page(error=""):
    ctx = _base_ctx()
    ctx["error"] = error
    return _ui(ctx["mode"]).render_setup(ctx)


@app.route("/admin", methods=["GET", "POST"])
def admin_panel():
    if request.method == "POST" and "logout" in request.form:
        session.pop("admin_user", None)
        return redirect(url_for("admin_panel"))

    admin_user = session.get("admin_user")
    if not admin_user:
        if not admin_manager.admin_exists():
            return redirect(url_for("setup"))
        if request.method == "POST" and "login" in request.form:
            ok, res = admin_manager.authenticate(
                request.form.get("username", "").strip(), request.form.get("password", ""))
            if ok:
                session["admin_user"] = request.form.get("username", "").strip()
                admin_user = session["admin_user"]
            else:
                return _admin_login(res)
        else:
            return _admin_login("")

    if request.method == "POST":
        _admin_actions(admin_user)

    ctx = _base_ctx()
    ctx.update(admin_user=admin_user, stats=get_server_stats(), port=config.CFG["port"],
               tab=request.values.get("tab") or request.args.get("tab", "dashboard"),
               admin_msg=session.pop("_admin_msg", ""),
               active_users=access.active_count(), blocked=sorted(access.blocked_ips),
               users=access.users_snapshot(), cfg=get_server_cfg(),
               admins=list(admin_manager.admins.keys()),
               protected_admins=admin_manager.protected_admins(),
               pending=config.pending_public(),
               tokens=tokens.list(),
               role=admin_manager.admins.get(admin_user, {}).get("role", "Admin"))
    return _ui(ctx["mode"]).render_admin(ctx)


def _admin_login(error=""):
    ctx = _base_ctx()
    ctx["error"] = error
    return _ui(ctx["mode"]).render_admin_login(ctx)


def _admin_actions(admin_user):
    form = request.form
    if "block_ip" in form:
        access.block_ip(form.get("ip_address", "").strip())
    elif "unblock_ip" in form:
        access.unblock_ip(form.get("ip_address", "").strip())
    elif "clear_inactive" in form:
        access.cleanup_inactive()
    elif "clear_cache" in form and admin_manager.has_permission(admin_user, "can_clear_cache"):
        media.clear_caches()
    elif "clear_logs" in form:
        logging_mod.clear()
    elif "save_config" in form:
        cfg = get_server_cfg()
        for k in ("max_users", "max_uploaders", "page_size"):
            if k in form:
                try:
                    cfg[k] = int(form[k])
                except ValueError:
                    pass
        cfg["allow_upload"] = form.get("allow_upload") in ("on", "true", "1")
        save_server_cfg(cfg)
        logging_mod.info("config", "server config saved")
    elif "apply_restart" in form:
        applied = config.merge_pending_to_active()
        logging_mod.info("config", "applied pending on restart-request: %s" % applied)
    elif "create_admin" in form and admin_manager.has_permission(admin_user, "can_manage_admins"):
        try:
            ttl = int(config.CFG.get("admin_approve_ttl", 120))
        except (ValueError, TypeError):
            ttl = 120
        admin_manager.request_admin(form.get("username", "").strip(),
                                    form.get("password", ""), form.get("role", "Admin"),
                                    by_ip=request.remote_addr, ttl=ttl)
        session["_admin_msg"] = "Admin requested — approval required on the phone (expires in %ds)." % ttl
    elif "delete_admin" in form and admin_manager.has_permission(admin_user, "can_manage_admins"):
        admin_manager.delete_admin(form.get("username", "").strip())
    elif "issue_token" in form and admin_manager.has_permission(admin_user, "can_issue_tokens"):
        try:
            ttl = int(form.get("token_ttl", 3600))
        except ValueError:
            ttl = 3600
        # Size is entered in MB; fall back to a raw-bytes value for compatibility.
        if "token_max_mb" in form:
            try:
                mx = int(float(form.get("token_max_mb", 2048)) * 1024 * 1024)
            except (ValueError, TypeError):
                mx = 2048 * 1024 * 1024
        else:
            try:
                mx = int(form.get("token_max", 2 * 1024 ** 3))
            except ValueError:
                mx = 2 * 1024 ** 3
        try:
            mfiles = int(form.get("token_max_files", config.CFG.get("upload_max_files", 10)))
        except (ValueError, TypeError):
            mfiles = config.CFG.get("upload_max_files", 10)
        tokens.issue(admin_user, dest_folder=form.get("token_dest", "").strip() or None,
                     max_bytes=mx, ttl_seconds=ttl, max_files=mfiles,
                     token=(form.get("token_custom", "").strip() or None))
    elif "revoke_token" in form:
        tokens.revoke(form.get("token", ""))
        session["_admin_msg"] = "Token revoked."


# --------------------------------------------------------------------------
# Device-local (in-process) bridge for the Android app: pending admin approvals.
# These are called directly via Chaquopy (Python.getInstance().getModule("server")),
# NOT over HTTP, so they are reachable only from the owning device.
# --------------------------------------------------------------------------
def list_pending_admins():
    _ensure_singletons()
    return admin_manager.list_pending()


def approve_pending_admin(username):
    _ensure_singletons()
    return admin_manager.approve_pending(username)


def deny_pending_admin(username):
    _ensure_singletons()
    return admin_manager.deny_pending(username)


def list_pending_admins_json():
    """JSON-string form for the Kotlin/Chaquopy bridge (avoids object conversion)."""
    _ensure_singletons()
    return json.dumps(admin_manager.list_pending())


def approve_pending_admin_json(username):
    _ensure_singletons()
    ok, msg = admin_manager.approve_pending(username)
    return json.dumps({"ok": bool(ok), "msg": msg})


# --------------------------------------------------------------------------
# APIs for the Android app + admin dashboard
# --------------------------------------------------------------------------
@app.route("/api/upload-token/verify")
def api_token_verify():
    """Validate an upload token and return its limits/details (JSON)."""
    tok = (request.args.get("token") or "").strip()
    if not tok:
        return jsonify({"valid": False, "reason": "no token provided"})
    rec = None
    for r in tokens.list():
        if r.get("token") == tok:
            rec = r
            break
    if rec is None:
        return jsonify({"valid": False, "reason": "unknown token"})
    files_left = max(0, int(rec.get("max_files", 0)) - int(rec.get("files_used", 0)))
    base = {"files_left": files_left, "files_used": rec.get("files_used", 0),
            "max_files": rec.get("max_files", 0), "bytes_used_mb": rec.get("bytes_used_mb", 0),
            "max_mb": rec.get("max_mb", 0), "remaining_mb": rec.get("remaining_mb", 0),
            "expires_in": rec.get("expires_in", 0), "dest": rec.get("dest_folder", ""),
            "label": rec.get("label", "")}
    if rec.get("revoked"):
        base.update({"valid": False, "reason": "This token has been revoked."})
        return jsonify(base)
    if rec.get("expired"):
        base.update({"valid": False, "reason": "This token has expired."})
        return jsonify(base)
    if files_left <= 0:
        base.update({"valid": False, "reason": "File limit reached for this token."})
        return jsonify(base)
    base.update({"valid": True, "reason": ""})
    return jsonify(base)


@app.route("/api/videos")
def api_videos():
    """Native-app library list: name + size + date + mtime per video."""
    folder = media.video_folder()
    vids = []
    try:
        for f in media.get_video_files():
            m = media.file_meta(folder, f)
            m["name"] = f
            vids.append(m)
    except Exception:
        pass
    return jsonify({"videos": vids})


@app.route("/api/config")
def api_config():
    return jsonify({"active": config.active_public(),
                    "pending": config.pending_public(),
                    "restart_required": config.restart_required()})


@app.route("/api/live-stats")
def api_live_stats():
    return jsonify(get_server_stats())


@app.route("/api/logs")
def api_logs():
    return jsonify({
        "logs": logging_mod.query(
            level=request.args.get("level"),
            category=request.args.get("cat"),
            q=request.args.get("q"),
            limit=request.args.get("limit", 200, type=int)),
        "stats": logging_mod.stats(),
        "levels": list(logging_mod.LEVELS),
        "categories": list(logging_mod.CATEGORIES),
    })


@app.route("/api/logs/clear", methods=["POST"])
def api_logs_clear():
    logging_mod.clear()
    return jsonify({"ok": True})


@app.route("/api/preferences")
def api_preferences():
    return jsonify(auth.load_user_settings(_current_user_id()))


@app.route("/api/status")
@app.route("/status")
def status():
    return jsonify(get_status())


# --------------------------------------------------------------------------
# System stats (web_media_live__8.py + Android /proc fallbacks)
# --------------------------------------------------------------------------
_cpu_prev = None


def _proc_ram_percent():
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


def _proc_cpu_percent():
    global _cpu_prev
    try:
        with open("/proc/stat", "r") as f:
            first = f.readline().split()
        vals = [int(x) for x in first[1:]]
        idle = vals[3] + (vals[4] if len(vals) > 4 else 0)
        total = sum(vals)
        if _cpu_prev is not None:
            dtotal = total - _cpu_prev[0]
            didle = idle - _cpu_prev[1]
            _cpu_prev = (total, idle)
            if dtotal > 0:
                return round((dtotal - didle) * 100.0 / dtotal, 1)
        _cpu_prev = (total, idle)
    except Exception:
        _cpu_prev = None
    ncpu = max(1, (os.cpu_count() or 1))
    try:
        with open("/proc/loadavg", "r") as f:
            la = float(f.read().split()[0])
        return round(min(100.0, la / ncpu * 100.0), 1)
    except Exception:
        return None


def _rint(v):
    """Round a percent float to a clean integer (None passthrough)."""
    try:
        return None if v is None else int(round(float(v)))
    except (TypeError, ValueError):
        return None


def get_server_stats():
    out = {"time": time.strftime("%Y-%m-%d %H:%M:%S"),
           "active_users": access.active_count(),
           "videos": len(media.get_video_files()),
           "ips": media.get_local_ips(),
           "running": _running, "port": config.CFG["port"], "host": config.CFG["host"]}
    # On-device (Android) bridge first: MIUI blocks /proc/stat, /proc/loadavg and
    # getloadavg() for apps, so the Kotlin SystemStats sampler is the reliable source.
    try:
        acpu = media.android_cpu_percent()
    except Exception:
        acpu = None
    try:
        aram = media.android_ram_percent()
    except Exception:
        aram = None
    if acpu is not None or aram is not None:
        out["cpu_percent"] = _rint(acpu if acpu is not None else _proc_cpu_percent())
        out["ram_percent"] = _rint(aram if aram is not None else _proc_ram_percent())
        return out
    if media.psutil:
        try:
            out["cpu_percent"] = _rint(media.psutil.cpu_percent())
            out["ram_percent"] = _rint(media.psutil.virtual_memory().percent)
            return out
        except Exception:
            pass
    out["cpu_percent"] = _rint(_proc_cpu_percent())
    out["ram_percent"] = _rint(_proc_ram_percent())
    return out


# --------------------------------------------------------------------------
# Error handlers (render in the active interface)
# --------------------------------------------------------------------------
@app.errorhandler(403)
def _e403(e):
    return _error_page(403, "Forbidden", "Access denied."), 403


@app.errorhandler(404)
def _e404(e):
    return _error_page(404, "Not Found", "The requested resource was not found."), 404


@app.errorhandler(413)
def _e413(e):
    return _error_page(413, "Too Large", "Upload exceeds the server size limit."), 413


def _error_page(code, name, message):
    mode = g.get("mode") or "legacy"
    return _ui(mode).render_error({"code": code, "name": name, "message": message,
                                   "start_theme": "dark"})


# --------------------------------------------------------------------------
# Global text box (V4 §9) — Socket.IO broadcast, only when enabled
# --------------------------------------------------------------------------
def _enable_textbox():
    global socketio, _textbox_registered
    if socketio is not None or not _HAVE_SOCKETIO:
        return
    socketio = SocketIO(app, async_mode="threading", cors_allowed_origins="*")
    if not _textbox_registered:
        @socketio.on("message")
        def _handle_message(msg):
            logging_mod.debug("network", "global-textbox message")
            if isinstance(msg, dict):
                name = (str(msg.get("name") or "").strip() or "Anonymous")[:40]
                text = str(msg.get("text", ""))
            else:
                name, text = "Anonymous", str(msg)
            if not text.strip():
                return
            sio_send({"name": name, "text": text[:2000],
                      "time": time.strftime("%H:%M:%S")}, broadcast=True)
        _textbox_registered = True


# --------------------------------------------------------------------------
# Lifecycle (V4 §3, §4) — called from Kotlin
# --------------------------------------------------------------------------
def configure(cfg_json):
    """Apply user settings. cfg_json is a JSON string (or dict)."""
    was_running = _running
    config.configure(cfg_json, running=was_running)
    config.create_runtime_dirs()
    app.secret_key = auth.load_or_create_secret()

    # Rebuild singletons against the (possibly new) data dir.
    global admin_manager, access, tokens
    admin_manager = auth.AdminManager(os.path.join(config.PATHS["admins"], "admins.json"))
    access = auth.AccessControl()
    access.load()
    tokens = auth.UploadTokenManager(os.path.join(config.PATHS["tokens"], "upload_tokens.json"))
    get_server_cfg()

    admin_manager.seed_from_cfg()

    if config.CFG.get("global_textbox"):
        _enable_textbox()

    media.cleanup_stale_temp()
    logging_mod.info("config", "configure applied (running=%s, pending=%s)"
                     % (was_running, config.pending_keys()))
    return True


def start_server():
    """Block serving HTTP until stop_server() is called (worker thread in Kotlin)."""
    from werkzeug.serving import make_server
    global _server, _running
    with _lifecycle_lock:
        if _running:
            return
        config.merge_pending_to_active()   # apply any pending from a prior stop
        config.create_runtime_dirs()
        app.secret_key = auth.load_or_create_secret()
        _ensure_singletons()
        admin_manager.seed_from_cfg()
        access.load()
        if config.CFG.get("global_textbox"):
            _enable_textbox()
        media.cleanup_stale_temp()
        host = config.CFG["host"] or "0.0.0.0"
        port = int(config.CFG["port"])
        _server = make_server(host, port, app, threaded=True)
        _running = True
        logging_mod.info("server", "listening on http://%s:%s" % (host, port))
        logging_mod.info("server", "LAN URLs: %s" % media.get_local_ips())
    try:
        _server.serve_forever()
    finally:
        with _lifecycle_lock:
            _running = False


def stop_server():
    """Signal shutdown AND clear temporary caches (V4 §4)."""
    global _server, _running
    with _lifecycle_lock:
        srv = _server
        _server = None
    if srv is not None:
        try:
            srv.shutdown()
        except Exception:
            pass
    _running = False
    logging_mod.info("server", "stop requested; waiting for active streams")
    _wait_for_streams(timeout=6.0)
    media.clear_caches()
    logging_mod.info("server", "stopped and caches cleared")


def _wait_for_streams(timeout=6.0):
    """Best-effort: give in-flight streaming responses a moment to finish before
    deleting caches, guarded by the active-stream counter."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        with _streams_lock:
            if _active_streams == 0:
                return True
        time.sleep(0.2)
    with _streams_lock:
        remaining = _active_streams
    if remaining:
        logging_mod.warning("cache", "%d stream(s) still active at stop; skipping risky delete"
                            % remaining)
        return False
    return True


def get_status():
    return {
        "running": bool(_running and _server is not None),
        "port": int(config.CFG["port"]),
        "host": config.CFG["host"],
        "ips": media.get_local_ips(),
        "videos": len(media.get_video_files()),
        "active_users": access.active_count(),
    }
