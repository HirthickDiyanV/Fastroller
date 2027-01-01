"""
Zero-dependency Fastroller Layout Community client (Supabase REST + OAuth 2.0 PKCE + Windows DPAPI).

Design guarantees:
- Lazy: makes ZERO network requests until the user opens the Community tab.
- Secure: uses OAuth 2.0 + PKCE via system browser loopback (no passwords, no embedded WebView).
- Persistent: stores refresh token encrypted with Windows DPAPI (bound to current Windows user).
- Safe: ships ONLY the public anon key (protected by Supabase RLS) and strictly validates layout JSON.
"""

from __future__ import annotations

import base64
import ctypes
from ctypes import wintypes
import hashlib
import http.server
import json
import os
import secrets
import threading
import time
from typing import Callable, Dict, List, Optional, Set, Tuple
import urllib.error
import urllib.parse
import urllib.request
import webbrowser

# Built-in public defaults (safe publishable key protected by Supabase RLS).
# Can be overridden in %LOCALAPPDATA%\Fastroller\community_config.json.
DEFAULT_SUPABASE_URL = "https://xtwzujpnkgbzzvaydiaq.supabase.co"
DEFAULT_SUPABASE_ANON_KEY = "sb_publishable_dEpFZC0Z7ODYXg4PS_hxyw_MsHWhaIY"
DEFAULT_HUB_URL = "https://hirthickdiyanv.github.io/Fastroller/"

MAX_LAYOUT_BYTES = 32768
GAME_TAGS = ("All", "F1 25", "Racing", "Fighting", "FPS", "Trackpad", "Slideshow", "Other")
ALLOWED_ITEM_TYPES = {
    "button", "toggle", "slider", "panel", "touchpanel",
    "hud_f1", "hud_rpm", "hud_gear", "hud_speed", "hud_drs", "hud_ers", "hud_pit",
}


def _app_data_dir() -> str:
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    path = os.path.join(base, "Fastroller")
    os.makedirs(path, exist_ok=True)
    return path


def config_path() -> str:
    return os.path.join(_app_data_dir(), "community_config.json")


def _auth_token_path() -> str:
    return os.path.join(_app_data_dir(), "community_auth.bin")


def load_config() -> Dict[str, str]:
    cfg = {
        "supabase_url": DEFAULT_SUPABASE_URL.rstrip("/"),
        "supabase_anon_key": DEFAULT_SUPABASE_ANON_KEY.strip(),
        "hub_url": DEFAULT_HUB_URL.strip(),
    }
    p = config_path()
    if os.path.isfile(p):
        try:
            with open(p, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                if data.get("supabase_url"):
                    cfg["supabase_url"] = str(data["supabase_url"]).strip().rstrip("/")
                if data.get("supabase_anon_key"):
                    cfg["supabase_anon_key"] = str(data["supabase_anon_key"]).strip()
                if data.get("hub_url"):
                    cfg["hub_url"] = str(data["hub_url"]).strip()
        except Exception:
            pass
    return cfg


def save_config(supabase_url: str, supabase_anon_key: str, hub_url: str = "") -> None:
    data = {
        "supabase_url": supabase_url.strip().rstrip("/"),
        "supabase_anon_key": supabase_anon_key.strip(),
        "hub_url": hub_url.strip(),
    }
    with open(config_path(), "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


# ---------------------------------------------------------------------------
# Windows DPAPI encryption for persistent refresh tokens (zero extra packages)
# ---------------------------------------------------------------------------
class _DATA_BLOB(ctypes.Structure):
    _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]


def _dpapi_encrypt(plaintext: bytes) -> bytes:
    if os.name != "nt":
        return plaintext
    crypt32 = ctypes.windll.crypt32
    kernel32 = ctypes.windll.kernel32
    in_buf = ctypes.create_string_buffer(plaintext, len(plaintext))
    in_blob = _DATA_BLOB(len(plaintext), in_buf)
    out_blob = _DATA_BLOB()
    if not crypt32.CryptProtectData(ctypes.byref(in_blob), "FastrollerCommunity", None, None, None, 0, ctypes.byref(out_blob)):
        raise OSError("Windows DPAPI CryptProtectData failed")
    try:
        return ctypes.string_at(out_blob.pbData, out_blob.cbData)
    finally:
        kernel32.LocalFree(out_blob.pbData)


def _dpapi_decrypt(ciphertext: bytes) -> bytes:
    if os.name != "nt":
        return ciphertext
    crypt32 = ctypes.windll.crypt32
    kernel32 = ctypes.windll.kernel32
    in_buf = ctypes.create_string_buffer(ciphertext, len(ciphertext))
    in_blob = _DATA_BLOB(len(ciphertext), in_buf)
    out_blob = _DATA_BLOB()
    if not crypt32.CryptUnprotectData(ctypes.byref(in_blob), None, None, None, None, 0, ctypes.byref(out_blob)):
        raise OSError("Windows DPAPI CryptUnprotectData failed")
    try:
        return ctypes.string_at(out_blob.pbData, out_blob.cbData)
    finally:
        kernel32.LocalFree(out_blob.pbData)


# ---------------------------------------------------------------------------
# Strict data-only layout validator
# ---------------------------------------------------------------------------
def validate_layout_payload(raw: dict) -> dict:
    if not isinstance(raw, dict):
        raise ValueError("Layout JSON must be an object.")
    items = raw.get("items")
    if not isinstance(items, list) or not (1 <= len(items) <= 80):
        raise ValueError("Layout must contain between 1 and 80 controls.")
    clean_items: List[dict] = []
    for it in items:
        if not isinstance(it, dict):
            raise ValueError("Each layout control must be an object.")
        t = str(it.get("type", "button")).strip().lower()
        if t not in ALLOWED_ITEM_TYPES:
            raise ValueError(f"Unsupported control type: {t}")
        item = dict(it)
        item["type"] = t
        item["x"] = max(-0.5, min(1.5, float(it.get("x", 0.0))))
        item["y"] = max(-0.5, min(1.5, float(it.get("y", 0.0))))
        item["width"] = max(0.03, min(1.5, float(it.get("width", 0.12))))
        item["height"] = max(0.03, min(1.5, float(it.get("height", 0.16))))
        item["text"] = str(it.get("text", ""))[:32]
        clean_items.append(item)

    mode = str(raw.get("mode", "joystick")).strip().lower()
    if mode not in ("joystick", "mouse", "absmouse", "slide"):
        mode = "joystick"
    steering = "gyro" if str(raw.get("steering", "accel")).strip().lower() == "gyro" else "accel"
    out = {
        "name": str(raw.get("name", "Custom Layout")).strip()[:60] or "Custom Layout",
        "mode": mode,
        "steering": steering,
        "horizontal": bool(raw.get("horizontal", True)),
        "gridX": 1,
        "gridY": 1,
        "width": 1280,
        "height": 720,
        "items": clean_items,
    }
    encoded = json.dumps(out, separators=(",", ":")).encode("utf-8")
    if len(encoded) > MAX_LAYOUT_BYTES:
        raise ValueError(f"Layout exceeds 32 KB limit ({len(encoded)} bytes).")
    return out


# ---------------------------------------------------------------------------
# Main Community Client
# ---------------------------------------------------------------------------
class CommunityClient:
    def __init__(self) -> None:
        self._cfg = load_config()
        self._access_token: str = ""
        self._refresh_token: str = ""
        self._expires_at: float = 0.0
        self.user_id: str = ""
        self.display_name: str = ""
        self._session_loaded: bool = False
        self._auth_server: Optional[http.server.HTTPServer] = None

    def reload_config(self) -> Dict[str, str]:
        self._cfg = load_config()
        return self._cfg

    @property
    def supabase_url(self) -> str:
        return self._cfg.get("supabase_url", "")

    @property
    def anon_key(self) -> str:
        return self._cfg.get("supabase_anon_key", "")

    @property
    def hub_url(self) -> str:
        return self._cfg.get("hub_url", "")

    def is_configured(self) -> bool:
        return bool(self.supabase_url.startswith("https://") and len(self.anon_key) > 20)

    def is_signed_in(self) -> bool:
        return bool(self._refresh_token and self.user_id)

    # --- Token persistence (DPAPI encrypted) ---
    def _save_session(self, data: dict) -> None:
        self._access_token = str(data.get("access_token", ""))
        self._refresh_token = str(data.get("refresh_token", self._refresh_token))
        expires_in = float(data.get("expires_in", 3600))
        self._expires_at = time.time() + max(60.0, expires_in - 60.0)
        user = data.get("user") or {}
        if user.get("id"):
            self.user_id = str(user["id"])
        meta = user.get("user_metadata") or {}
        if meta.get("full_name") or meta.get("name"):
            self.display_name = str(meta.get("full_name") or meta.get("name"))[:40]
        elif not self.display_name:
            self.display_name = "Player"

        blob = json.dumps({
            "refresh_token": self._refresh_token,
            "user_id": self.user_id,
            "display_name": self.display_name,
        }).encode("utf-8")
        with open(_auth_token_path(), "wb") as f:
            f.write(_dpapi_encrypt(blob))

    def load_saved_session(self) -> bool:
        """Lazily loads encrypted refresh token from disk (NO network call)."""
        if self._session_loaded:
            return self.is_signed_in()
        self._session_loaded = True
        p = _auth_token_path()
        if not os.path.isfile(p):
            return False
        try:
            raw = _dpapi_decrypt(open(p, "rb").read())
            data = json.loads(raw.decode("utf-8"))
            self._refresh_token = str(data.get("refresh_token", ""))
            self.user_id = str(data.get("user_id", ""))
            self.display_name = str(data.get("display_name", "Player"))
            return self.is_signed_in()
        except Exception:
            self.sign_out()
            return False

    def sign_out(self) -> None:
        self._access_token = ""
        self._refresh_token = ""
        self._expires_at = 0.0
        self.user_id = ""
        self.display_name = ""
        p = _auth_token_path()
        if os.path.isfile(p):
            try:
                os.remove(p)
            except OSError:
                pass

    # --- HTTP helpers ---
    def _http_json(
        self,
        method: str,
        path: str,
        body: Optional[dict] = None,
        auth: bool = False,
        extra_headers: Optional[Dict[str, str]] = None,
        timeout: float = 10.0,
    ):
        if not self.is_configured():
            raise RuntimeError("Community backend is not configured yet (see community/SETUP.md).")
        url = self.supabase_url + path
        headers = {
            "apikey": self.anon_key,
            "Accept": "application/json",
            "User-Agent": "Fastroller-PC-Community/1.0",
        }
        if auth:
            token = self._ensure_access_token()
            headers["Authorization"] = f"Bearer {token}"
        elif self._access_token and time.time() < self._expires_at:
            headers["Authorization"] = f"Bearer {self._access_token}"
        if extra_headers:
            headers.update(extra_headers)
        data = None
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read()
                if not raw:
                    return None
                return json.loads(raw.decode("utf-8", errors="replace"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:260]
            raise RuntimeError(f"HTTP {exc.code}: {detail}") from exc

    def _ensure_access_token(self) -> str:
        self.load_saved_session()
        if self._access_token and time.time() < self._expires_at:
            return self._access_token
        if not self._refresh_token:
            raise RuntimeError("Please sign in with Google first.")
        res = self._http_json(
            "POST",
            "/auth/v1/token?grant_type=refresh_token",
            body={"refresh_token": self._refresh_token},
            auth=False,
        )
        if not isinstance(res, dict) or not res.get("access_token"):
            self.sign_out()
            raise RuntimeError("Session expired — please sign in with Google again.")
        self._save_session(res)
        return self._access_token

    # --- OAuth 2.0 + PKCE Google Sign-In via loopback browser ---
    def sign_in_with_google(
        self,
        on_done: Callable[[bool, str], None],
        timeout_sec: float = 120.0,
    ) -> None:
        if not self.is_configured():
            on_done(False, "Community backend is not configured yet.")
            return

        verifier = base64.urlsafe_b64encode(secrets.token_bytes(32)).rstrip(b"=").decode("ascii")
        challenge = base64.urlsafe_b64encode(
            hashlib.sha256(verifier.encode("ascii")).digest()
        ).rstrip(b"=").decode("ascii")

        captured: Dict[str, str] = {}
        done_evt = threading.Event()

        class _CallbackHandler(http.server.BaseHTTPRequestHandler):
            def log_message(self, format, *args):
                return

            def do_GET(self):
                parsed = urllib.parse.urlparse(self.path)
                if parsed.path != "/callback":
                    self.send_response(404)
                    self.end_headers()
                    return
                qs = urllib.parse.parse_qs(parsed.query)
                if "code" in qs:
                    captured["code"] = qs["code"][0]
                    html = "<html><body style='background:#000;color:#fff;font-family:sans-serif;text-align:center;padding-top:60px'><h2>Signed in to Fastroller!</h2><p>You can close this tab and return to Fastroller PC.</p></body></html>"
                else:
                    captured["error"] = (qs.get("error_description") or qs.get("error") or ["Sign-in cancelled"])[0]
                    html = "<html><body style='background:#000;color:#f87171;font-family:sans-serif;text-align:center;padding-top:60px'><h2>Sign-in failed</h2><p>Return to Fastroller PC to retry.</p></body></html>"
                body = html.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                done_evt.set()

        srv = http.server.HTTPServer(("127.0.0.1", 0), _CallbackHandler)
        srv.timeout = 0.5
        port = srv.server_address[1]
        redirect_uri = f"http://127.0.0.1:{port}/callback"
        params = urllib.parse.urlencode({
            "provider": "google",
            "redirect_to": redirect_uri,
            "code_challenge": challenge,
            "code_challenge_method": "s256",
        })
        auth_url = f"{self.supabase_url}/auth/v1/authorize?{params}"

        def worker() -> None:
            try:
                webbrowser.open(auth_url)
                deadline = time.time() + timeout_sec
                while not done_evt.is_set() and time.time() < deadline:
                    srv.handle_request()
                if "error" in captured:
                    on_done(False, captured["error"])
                    return
                code = captured.get("code")
                if not code:
                    on_done(False, "Sign-in timed out. Please try again.")
                    return
                tok = self._http_json(
                    "POST",
                    "/auth/v1/token?grant_type=pkce",
                    body={"auth_code": code, "code_verifier": verifier},
                    auth=False,
                )
                if not isinstance(tok, dict) or not tok.get("access_token"):
                    on_done(False, "Could not complete Google sign-in.")
                    return
                self._save_session(tok)
                on_done(True, f"Signed in as {self.display_name}")
            except Exception as exc:
                on_done(False, str(exc))
            finally:
                try:
                    srv.server_close()
                except Exception:
                    pass

        threading.Thread(target=worker, name="FastrollerOAuth", daemon=True).start()

    # --- Feed & Actions ---
    def fetch_feed(self, game_tag: str = "All", sort: str = "newest", search: str = "") -> Tuple[List[dict], Set[str]]:
        order_map = {
            "newest": "created_at.desc",
            "likes": "likes_count.desc,created_at.desc",
            "downloads": "downloads.desc,created_at.desc",
        }
        q = [f"order={order_map.get(sort, 'created_at.desc')}", "limit=60"]
        if game_tag and game_tag != "All":
            q.append("game_tag=eq." + urllib.parse.quote(game_tag))
        rows = self._http_json("GET", "/rest/v1/layouts_feed?" + "&".join(q), auth=False) or []
        term = search.strip().lower()
        if term:
            rows = [
                r for r in rows
                if term in str(r.get("name", "")).lower()
                or term in str(r.get("description", "")).lower()
                or term in str(r.get("author_name", "")).lower()
                or term in str(r.get("game_tag", "")).lower()
            ]
        my_likes: Set[str] = set()
        if self.load_saved_session():
            try:
                lk = self._http_json(
                    "GET",
                    f"/rest/v1/layout_likes?select=layout_id&user_id=eq.{urllib.parse.quote(self.user_id)}",
                    auth=True,
                ) or []
                my_likes = {str(x["layout_id"]) for x in lk if "layout_id" in x}
            except Exception:
                pass
        return rows, my_likes

    def increment_downloads(self, layout_id: str) -> None:
        try:
            self._http_json(
                "POST",
                "/rest/v1/rpc/increment_downloads",
                body={"target_layout_id": layout_id},
                auth=False,
            )
        except Exception:
            pass

    def toggle_like(self, layout_id: str, currently_liked: bool) -> None:
        if currently_liked:
            self._http_json(
                "DELETE",
                f"/rest/v1/layout_likes?layout_id=eq.{urllib.parse.quote(layout_id)}&user_id=eq.{urllib.parse.quote(self.user_id)}",
                auth=True,
            )
        else:
            self._http_json(
                "POST",
                "/rest/v1/layout_likes",
                body={"layout_id": layout_id, "user_id": self.user_id},
                auth=True,
            )

    def upload_layout(self, name: str, game_tag: str, description: str, raw_payload: dict) -> dict:
        payload = validate_layout_payload(raw_payload)
        clean_name = name.strip()[:60] or payload["name"]
        payload["name"] = clean_name
        body = {
            "author_id": self.user_id,
            "name": clean_name,
            "game_tag": game_tag if game_tag in GAME_TAGS and game_tag != "All" else "Other",
            "mode": payload["mode"],
            "steering": payload["steering"],
            "horizontal": payload["horizontal"],
            "description": description.strip()[:400],
            "payload": payload,
        }
        res = self._http_json(
            "POST",
            "/rest/v1/layouts",
            body=body,
            auth=True,
            extra_headers={"Prefer": "return=representation"},
        )
        return res[0] if isinstance(res, list) and res else body

    def delete_layout(self, layout_id: str) -> None:
        self._http_json(
            "DELETE",
            f"/rest/v1/layouts?id=eq.{urllib.parse.quote(layout_id)}",
            auth=True,
        )

    def report_layout(self, layout_id: str, reason: str) -> None:
        self._http_json(
            "POST",
            "/rest/v1/layout_reports",
            body={"layout_id": layout_id, "reason": reason.strip()[:300]},
            auth=True,
        )
