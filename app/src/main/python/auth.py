# -*- coding: utf-8 -*-
"""
auth.py — Admin/roles/sessions + secure temporary upload tokens (V4 §5, §6).

Ported from web_media_live__8.py (AdminManager: PBKDF2-SHA256 100k iters, roles,
sessions, IP/user blocking, activity tracking) with the audited security fixes:
  * NO hardcoded admin/admin123. The admin is seeded from cfg admin_user/admin_pass
    on first run; if admin_pass is empty, a setup page is forced.
  * A persistent Flask secret is stored under data_dir/config (NOT regenerated
    every restart).
  * Fernet (cryptography) is optional; when absent, stores fall back to plaintext
    JSON with an "_encrypted": False envelope so the app still boots.

Temporary upload tokens (V4 §6) are admin-issued, short-lived, revocable,
size-limited, and validate uploads by extension AND cheap magic-byte sniffing.
"""
import os
import json
import time
import hashlib
import secrets
import threading

import config
import logging_mod

try:
    from cryptography.fernet import Fernet
except Exception:
    Fernet = None

# Magic bytes for the video containers we accept (V4 §6).
_MAGIC = {
    b"\x1a\x45\xdf\xa3": "matroska/webm",   # mkv / webm
    b"FLV": "flv",
    b"\x00\x00\x01\xba": "mpeg-ps",
    b"\x00\x00\x01\xb3": "mpeg",
    b"RIFF": "avi",
}
# ISO-BMFF (mp4/m4v/m4a) has ftyp at offset 4.
_FTYP = b"ftyp"


# --------------------------------------------------------------------------
# Encrypted JSON store helpers (web_media_live__8.py)
# --------------------------------------------------------------------------
class Crypto:
    @staticmethod
    def key_file():
        return os.path.join(config.PATHS["config"], ".encryption_key")

    @classmethod
    def get_key(cls):
        if Fernet is None:
            return None
        kf = cls.key_file()
        if os.path.exists(kf):
            with open(kf, "rb") as f:
                return f.read()
        key = Fernet.generate_key()
        try:
            with open(kf, "wb") as f:
                f.write(key)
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


def read_json_enc(path, default):
    if not os.path.exists(path):
        return default
    try:
        with open(path, "r", encoding="utf-8") as f:
            raw = json.load(f)
        dec = Crypto.decrypt(raw)
        return dec if dec is not None else default
    except Exception:
        return default


def write_json_enc(path, data):
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(Crypto.encrypt(data), f)
        os.chmod(path, 0o600)
    except OSError:
        pass


# --------------------------------------------------------------------------
# Persistent Flask secret (V4 §5 fix: not regenerated every restart)
# --------------------------------------------------------------------------
def load_or_create_secret():
    path = os.path.join(config.PATHS["config"], "flask_secret.key")
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                s = f.read().strip()
            if s:
                return s
        except OSError:
            pass
    s = secrets.token_hex(32)
    try:
        with open(path, "w", encoding="utf-8") as f:
            f.write(s)
        os.chmod(path, 0o600)
    except OSError:
        pass
    return s


# --------------------------------------------------------------------------
# AdminManager (web_media_live__8.py)
# --------------------------------------------------------------------------
class AdminManager:
    def __init__(self, admin_file):
        self.admin_file = admin_file
        self.admins = read_json_enc(admin_file, {}) or {}
        self._pending_lock = threading.Lock()
        self.pending_file = os.path.join(os.path.dirname(admin_file), "admins_pending.json")
        self.pending = read_json_enc(self.pending_file, {}) or {}

    def _save_pending(self):
        try:
            write_json_enc(self.pending_file, self.pending)
        except OSError:
            pass

    def _prune_pending(self):
        now = time.time()
        expired = [k for k, v in self.pending.items() if v.get("expires", 0) < now]
        for k in expired:
            self.pending.pop(k, None)
        return expired

    def request_admin(self, username, password, role, by_ip=None, ttl=120):
        if not username:
            return False, "Username required"
        if len(password or "") < 6:
            return False, "Password must be >= 6 chars"
        with self._pending_lock:
            if username in self.admins:
                return False, "Admin already exists"
            if username in self.pending:
                return False, "Approval already pending"
            self.pending[username] = {
                "password_hash": self.hash_password(password),
                "role": role or "Admin",
                "by_ip": by_ip or "",
                "created": time.time(),
                "expires": time.time() + max(15, int(ttl)),
            }
            self._save_pending()
        logging_mod.info("auth", "pending admin requested: %s (%s) by_ip=%s"
                         % (username, role or "Admin", by_ip or ""))
        return True, "Approval required on the phone (expires in %ds)" % ttl

    def list_pending(self):
        with self._pending_lock:
            removed = self._prune_pending()
            if removed:
                self._save_pending()
            now = time.time()
            return [{"username": k, "role": v["role"], "by_ip": v.get("by_ip", ""),
                     "created": v["created"], "expires": v["expires"],
                     "seconds_left": int(max(0, v["expires"] - now))}
                    for k, v in self.pending.items()]

    def approve_pending(self, username):
        with self._pending_lock:
            rec = self.pending.get(username)
            if not rec:
                return False, "No pending request"
            self.pending.pop(username, None)
            self._save_pending()
            self.admins[username] = {
                "password_hash": rec["password_hash"],
                "role": rec["role"],
                "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                "last_login": None,
                "permissions": {
                    "can_manage_admins": rec["role"] == "Super Admin",
                    "can_change_config": True,
                    "can_clear_cache": True,
                    "can_manage_users": True,
                    "can_manage_uploads": True,
                    "can_issue_tokens": True,
                },
            }
            self._save()
        logging_mod.info("auth", "pending admin approved: %s (%s)" % (username, rec["role"]))
        return True, "Admin '%s' approved" % username

    def deny_pending(self, username):
        with self._pending_lock:
            existed = username in self.pending
            self.pending.pop(username, None)
            if existed:
                self._save_pending()
        return existed

    def _save(self):
        write_json_enc(self.admin_file, self.admins)

    def admin_exists(self, username=None):
        if username is None:
            return bool(self.admins)
        return username in self.admins

    def hash_password(self, password, salt=None):
        if salt is None:
            salt = os.urandom(32).hex()
        key = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"),
                                  salt.encode("utf-8"), 100000).hex()
        return "%s$%s" % (salt, key)

    def verify_password(self, password, hashed):
        try:
            salt, key = hashed.split("$")
            new_key = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"),
                                          salt.encode("utf-8"), 100000).hex()
            return secrets.compare_digest(key, new_key)
        except Exception:
            return False

    def create_admin(self, username, password, role="Admin", local=False):
        if not username or len(password) < 6:
            return False, "Username required and password must be >= 6 chars"
        if username in self.admins:
            return False, "Admin already exists"
        self.admins[username] = {
            "password_hash": self.hash_password(password),
            "role": role,
            "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "last_login": None,
            "local": bool(local),
            "permissions": {
                "can_manage_admins": role == "Super Admin",
                "can_change_config": True,
                "can_clear_cache": True,
                "can_manage_users": True,
                "can_manage_uploads": True,
                "can_issue_tokens": True,
            },
        }
        self._save()
        logging_mod.info("auth", "admin created: %s (%s)" % (username, role))
        return True, "Admin '%s' created" % username

    def reset_password(self, username, password):
        if username in self.admins and len(password) >= 6:
            self.admins[username]["password_hash"] = self.hash_password(password)
            self._save()
            return True
        return False

    def authenticate(self, username, password):
        if username not in self.admins:
            return False, "Invalid credentials"
        data = self.admins[username]
        if self.verify_password(password, data["password_hash"]):
            data["last_login"] = time.strftime("%Y-%m-%d %H:%M:%S")
            self._save()
            logging_mod.info("auth", "admin login: %s" % username)
            return True, data
        logging_mod.warning("auth", "failed admin login: %s" % username)
        return False, "Invalid credentials"

    def has_permission(self, username, perm):
        return bool(self.admins.get(username, {}).get("permissions", {}).get(perm))

    def _owner_admin(self):
        # The admin configured on the phone (Settings > Admin username) is always
        # protected, even for installs seeded before the `local` flag existed.
        return (config.CFG.get("admin_user") or "admin").strip()

    def delete_admin(self, username):
        if self.admins.get(username, {}).get("local") or username == self._owner_admin():
            return False, "This admin was created on the phone and cannot be deleted here"
        if len(self.admins) <= 1:
            return False, "Cannot delete the last admin"
        self.admins.pop(username, None)
        self._save()
        return True, "Deleted"

    def is_protected(self, username):
        return bool(self.admins.get(username, {}).get("local")) or username == self._owner_admin()

    def protected_admins(self):
        out = [u for u, rec in self.admins.items() if rec.get("local")]
        owner = self._owner_admin()
        if owner and owner not in out:
            out.append(owner)
        return out

    def seed_from_cfg(self):
        """Create/reset the admin from cfg on first run (V4 §5). Returns True if
        an admin now exists, False if a setup page must be forced."""
        user = (config.CFG.get("admin_user") or "admin").strip()
        pw = config.CFG.get("admin_pass") or ""
        if self.admin_exists():
            return True
        if len(pw) >= 6:
            self.create_admin(user, pw, "Super Admin", local=True)
            return True
        return False


# --------------------------------------------------------------------------
# IP / user blocking + activity tracking (web_media_live__8.py)
# --------------------------------------------------------------------------
class AccessControl:
    def __init__(self):
        self.blocked_ips = set()
        self.blocked_users = set()
        self.ip_session_map = {}
        self.session_ip_map = {}
        self.user_last_active = {}
        self._lock = threading.Lock()

    def _blocked_file(self):
        return os.path.join(config.PATHS["config"], "blocked_ips.json")

    def load(self):
        with self._lock:
            self.blocked_ips = set(read_json_enc(self._blocked_file(), []) or [])

    def save(self):
        write_json_enc(self._blocked_file(), sorted(self.blocked_ips))

    def is_blocked_ip(self, ip):
        with self._lock:
            return ip in self.blocked_ips

    def block_ip(self, ip):
        if not ip:
            return
        with self._lock:
            self.blocked_ips.add(ip)
        self.save()
        logging_mod.info("auth", "blocked IP %s" % ip)

    def unblock_ip(self, ip):
        with self._lock:
            self.blocked_ips.discard(ip)
        self.save()
        logging_mod.info("auth", "unblocked IP %s" % ip)

    def block_user(self, uid):
        with self._lock:
            self.blocked_users.add(uid)
        logging_mod.info("auth", "blocked user %s" % uid[:8])

    def unblock_user(self, uid):
        with self._lock:
            self.blocked_users.discard(uid)

    def is_blocked_user(self, uid):
        with self._lock:
            return uid in self.blocked_users

    _IDLE_PRUNE = 15 * 60  # drop a "user" after 15 min of silence

    def _prune_locked(self, now):
        cutoff = now - self._IDLE_PRUNE
        for uid, last in list(self.user_last_active.items()):
            if now - last > cutoff:
                ip = self.ip_session_map.get(uid)
                self.user_last_active.pop(uid, None)
                self.ip_session_map.pop(uid, None)
                if ip and uid in self.session_ip_map.get(ip, set()):
                    self.session_ip_map[ip].discard(uid)

    def track(self, uid, ip):
        # The device's own localhost requests are not network users.
        if ip and (ip.startswith("127.") or ip == "::1" or ip == "localhost"):
            return
        now = time.time()
        with self._lock:
            self.user_last_active[uid] = now
            self.ip_session_map.setdefault(uid, ip)
            self.session_ip_map.setdefault(ip, set()).add(uid)
            self._prune_locked(now)

    def active_count(self):
        now = time.time()
        with self._lock:
            self._prune_locked(now)
            return len(self.user_last_active)

    def cleanup_inactive(self, max_idle=2 * 3600):
        now = time.time()
        with self._lock:
            for uid, last in list(self.user_last_active.items()):
                if now - last > max_idle:
                    self.blocked_users.discard(uid)
                    self.user_last_active.pop(uid, None)

    def users_snapshot(self):
        with self._lock:
            out = []
            for uid, last in self.user_last_active.items():
                ip = self.ip_session_map.get(uid, "?")
                out.append({"id": uid[:8], "ip": ip,
                            "last": time.strftime("%H:%M:%S", time.localtime(last)),
                            "blocked": (uid in self.blocked_users) or (ip in self.blocked_ips)})
            return out


# --------------------------------------------------------------------------
# Per-user preferences (web_media_live__8.py)
# --------------------------------------------------------------------------
DEFAULT_PREFS = {
    "theme": "dark", "font_size": "medium", "view_mode": "grid",
    "sort_by": "name", "sort_dir": "asc", "page_size": 50,
    "autoplay": True, "preload_next": False, "loop_video": False,
    "start_muted": False, "default_volume": 1.0, "audio_boost": False,
    "subtitle_size": 100, "show_hidden": False, "show_file_extensions": True,
    "force_h264_only": False, "power_saver": True, "buffer_limit_enabled": True,
}


def user_settings_file(user_id):
    return os.path.join(config.PATHS["users"], "%s.json" % user_id)


def load_user_settings(user_id):
    data = read_json_enc(user_settings_file(user_id), {}) or {}
    merged = dict(DEFAULT_PREFS)
    merged.update(data)
    return merged


def save_user_settings(user_id, prefs):
    write_json_enc(user_settings_file(user_id), prefs)


# --------------------------------------------------------------------------
# Secure temporary upload tokens (V4 §6)
# --------------------------------------------------------------------------
class TokenError(Exception):
    pass


class UploadTokenManager:
    def __init__(self, store_file):
        self.store_file = store_file
        self._lock = threading.Lock()
        self.tokens = read_json_enc(store_file, {}) or {}

    def _save(self):
        write_json_enc(self.store_file, self.tokens)

    def issue(self, issued_by, dest_folder=None, max_bytes=2 * 1024 ** 3,
              ttl_seconds=3600, label="", token=None, max_files=10):
        if token:
            candidate = str(token).strip().replace(" ", "")
            if candidate and candidate not in self.tokens:
                token = candidate
            else:
                token = secrets.token_urlsafe(24)
        else:
            token = secrets.token_urlsafe(24)
        now = time.time()
        rec = {
            "token": token,
            "issued_by": issued_by,
            "dest_folder": dest_folder or config.PATHS["video_folder"],
            "max_bytes": int(max_bytes),
            "created": now,
            "expires": now + int(ttl_seconds),
            "revoked": False,
            "used": 0,
            "label": label,
            "max_files": max(1, int(max_files)),
            "files_used": 0,
            "bytes_used": 0,
            "used_by_ips": [],
            "outcome": "",
            "uploaded_files": [],
        }
        with self._lock:
            self.tokens[token] = rec
            self._save()
        logging_mod.info("upload", "issued upload token by %s (ttl=%ss)" % (issued_by, ttl_seconds))
        return rec

    def revoke(self, token):
        with self._lock:
            if token in self.tokens:
                self.tokens[token]["revoked"] = True
                self._save()
                return True
        return False

    def list(self):
        now = time.time()
        with self._lock:
            out = []
            for rec in self.tokens.values():
                item = dict(rec)
                item["expired"] = rec["expires"] < now
                item["max_mb"] = round(rec.get("max_bytes", 0) / 1024 / 1024, 1)
                item["bytes_used_mb"] = round(rec.get("bytes_used", 0) / 1024 / 1024, 1)
                item["remaining_mb"] = round(max(0, rec.get("max_bytes", 0) - rec.get("bytes_used", 0)) / 1024 / 1024, 1)
                item["files_used"] = rec.get("files_used", 0)
                item["max_files"] = rec.get("max_files", 1)
                item["expires_in"] = int(max(0, rec["expires"] - now))
                item["used_by_ips"] = rec.get("used_by_ips", [])
                item["ever_used"] = rec.get("files_used", 0) > 0
                # outcome: used (uploaded), manual-revoked, or expired-unused
                if rec.get("files_used", 0) > 0:
                    item["outcome"] = "used"
                elif rec.get("revoked"):
                    item["outcome"] = "revoked-unused"
                elif item["expired"]:
                    item["outcome"] = "expired-unused"
                else:
                    item["outcome"] = "active"
                out.append(item)
            return out

    def validate(self, token):
        """Return the token record or raise TokenError."""
        with self._lock:
            rec = self.tokens.get(token)
        if not rec:
            raise TokenError("invalid token")
        if rec.get("revoked"):
            raise TokenError("token revoked")
        if rec["expires"] < time.time():
            raise TokenError("token expired")
        if rec.get("files_used", 0) >= rec.get("max_files", 1):
            raise TokenError("file limit reached")
        return rec

    def mark_used(self, token):
        with self._lock:
            if token in self.tokens:
                self.tokens[token]["used"] += 1
                self._save()

    def record(self, token, nbytes=0, ip=None):
        with self._lock:
            if token in self.tokens:
                rec = self.tokens[token]
                rec["files_used"] = rec.get("files_used", 0) + 1
                rec["bytes_used"] = rec.get("bytes_used", 0) + int(nbytes or 0)
                rec["outcome"] = "used"
                if ip:
                    ips = rec.setdefault("used_by_ips", [])
                    if ip not in ips:
                        ips.append(ip)
                self._save()
                return rec
        return None

    def note_files(self, token, names):
        """Remember the files saved under this token so an aborted upload can be rolled back."""
        if not names:
            return
        with self._lock:
            rec = self.tokens.get(token)
            if not rec:
                return
            lst = rec.setdefault("uploaded_files", [])
            for n in names:
                if n not in lst:
                    lst.append(n)
            self._save()

    def cancel(self, token):
        """Delete any files uploaded under this token and revoke it. Returns count removed."""
        with self._lock:
            rec = self.tokens.get(token)
            if not rec:
                return 0
            dest = rec.get("dest_folder") or config.PATHS["video_folder"]
            names = list(rec.get("uploaded_files", []))
            rec["revoked"] = True
            rec["outcome"] = rec.get("outcome") or "cancelled"
            rec["uploaded_files"] = []
            self._save()
        removed = 0
        for n in names:
            try:
                p = os.path.join(dest, n)
                if os.path.isfile(p):
                    os.remove(p)
                    removed += 1
            except OSError:
                pass
        return removed


# --------------------------------------------------------------------------
# Upload validation (V4 §6): extension + magic sniff + sanitize + traversal
# --------------------------------------------------------------------------
def sniff_video(head_bytes):
    """Cheap content check for a video container; returns a format name or None."""
    if len(head_bytes) >= 12 and head_bytes[4:8] == _FTYP:
        return "iso-bmff"
    for magic, name in _MAGIC.items():
        if head_bytes.startswith(magic):
            return name
    return None


def validate_upload(filename, head_bytes, allowed_ext):
    from werkzeug.utils import secure_filename
    safe = secure_filename(filename or "")
    if not safe or safe.startswith("."):
        raise TokenError("unsafe filename")
    if "/" in safe or "\\" in safe or ".." in safe:
        raise TokenError("path traversal detected")
    ext = safe.rsplit(".", 1)[-1].lower() if "." in safe else ""
    if ext not in allowed_ext:
        raise TokenError("file type not allowed: %s" % ext)
    fmt = sniff_video(head_bytes)
    if fmt is None:
        raise TokenError("content is not a recognised video container")
    return safe, ext, fmt


def safe_destination(dest_folder, filename):
    """Resolve a destination inside an admin-chosen folder, blocking traversal."""
    base = os.path.abspath(dest_folder)
    target = os.path.abspath(os.path.join(base, filename))
    if os.path.commonpath([base, target]) != base:
        raise TokenError("destination outside allowed folder")
    return target
