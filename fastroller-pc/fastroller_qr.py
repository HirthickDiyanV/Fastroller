#!/usr/bin/env python3
"""
Pure-Python QR Code generator (ISO 18004 Byte mode, Versions 1-6, Error Correction M)
+ tiny LAN pairing / offline APK HTTP server for Fastroller PC (0 extra dependencies).
"""

from __future__ import annotations

import http.server
import os
import socket
import threading
import urllib.parse
from typing import Callable, List, Optional, Tuple

# ---------------------------------------------------------------------------
# ISO 18004 QR Code Encoder (Byte Mode, Level M, Versions 1-6: up to 106 bytes)
# ---------------------------------------------------------------------------
# (version, size, data_codewords, ec_codewords_per_block, num_blocks, align_coords)
_QR_VER_INFO = [
    (1, 21, 16, 10, 1, ()),
    (2, 25, 28, 16, 1, (6, 18)),
    (3, 29, 44, 26, 1, (6, 22)),
    (4, 33, 64, 18, 2, (6, 26)),
    (5, 37, 86, 24, 2, (6, 30)),
    (6, 41, 108, 16, 4, (6, 34)),
]

# Precompute GF(256) exp/log tables with primitive polynomial 0x11D
_GF_EXP = [0] * 512
_GF_LOG = [0] * 256
_x = 1
for _i in range(255):
    _GF_EXP[_i] = _x
    _GF_LOG[_x] = _i
    _x <<= 1
    if _x & 0x100:
        _x ^= 0x11D
for _i in range(255, 512):
    _GF_EXP[_i] = _GF_EXP[_i - 255]


def _gf_mul(a: int, b: int) -> int:
    if a == 0 or b == 0:
        return 0
    return _GF_EXP[_GF_LOG[a] + _GF_LOG[b]]


def _rs_gen_poly(degree: int) -> List[int]:
    g = [1]
    for i in range(degree):
        ng = [0] * (len(g) + 1)
        root = _GF_EXP[i]
        for j, coef in enumerate(g):
            ng[j] ^= coef
            ng[j + 1] ^= _gf_mul(coef, root)
        g = ng
    return g


def _rs_encode(data: List[int], ec_len: int) -> List[int]:
    gen = _rs_gen_poly(ec_len)
    buf = list(data) + [0] * ec_len
    for i in range(len(data)):
        coef = buf[i]
        if coef != 0:
            for j in range(1, len(gen)):
                buf[i + j] ^= _gf_mul(gen[j], coef)
    return buf[len(data):]


def _format_bits(ec_level_bits: int, mask_id: int) -> int:
    # Level M = 0b00
    data = ((ec_level_bits & 0x3) << 3) | (mask_id & 0x7)
    rem = data << 10
    for i in range(14, 9, -1):
        if rem & (1 << i):
            rem ^= 0x537 << (i - 10)
    return ((data << 10) | rem) ^ 0x5412


def _make_data_codewords(payload: bytes, ver_info: tuple) -> List[int]:
    _ver, _size, data_cap, ec_len, num_blocks, _align = ver_info
    bits: List[int] = []

    def push(val: int, n: int) -> None:
        for i in range(n - 1, -1, -1):
            bits.append((val >> i) & 1)

    push(0b0100, 4)          # Byte mode
    push(len(payload), 8)    # Length (8 bits for versions 1-9)
    for b in payload:
        push(b, 8)
    max_bits = data_cap * 8
    term = min(4, max_bits - len(bits))
    push(0, term)
    while len(bits) % 8 != 0:
        bits.append(0)
    cw: List[int] = []
    for i in range(0, len(bits), 8):
        v = 0
        for b in bits[i:i + 8]:
            v = (v << 1) | b
        cw.append(v)
    pad_bytes = (0xEC, 0x11)
    pi = 0
    while len(cw) < data_cap:
        cw.append(pad_bytes[pi & 1])
        pi += 1

    # Split into equal blocks (all Level M versions 1-6 have equal block sizes!)
    blk_sz = data_cap // num_blocks
    data_blocks = [cw[i * blk_sz:(i + 1) * blk_sz] for i in range(num_blocks)]
    ec_blocks = [_rs_encode(blk, ec_len) for blk in data_blocks]

    interleaved: List[int] = []
    for col in range(blk_sz):
        for blk in data_blocks:
            interleaved.append(blk[col])
    for col in range(ec_len):
        for ecb in ec_blocks:
            interleaved.append(ecb[col])
    return interleaved


def _mask_fn(mask_id: int, r: int, c: int) -> bool:
    if mask_id == 0:
        return (r + c) % 2 == 0
    if mask_id == 1:
        return r % 2 == 0
    if mask_id == 2:
        return c % 3 == 0
    if mask_id == 3:
        return (r + c) % 3 == 0
    if mask_id == 4:
        return ((r // 2) + (c // 3)) % 2 == 0
    if mask_id == 5:
        return ((r * c) % 2 + (r * c) % 3) == 0
    if mask_id == 6:
        return (((r * c) % 2) + ((r * c) % 3)) % 2 == 0
    return (((r + c) % 2) + ((r * c) % 3)) % 2 == 0


def _penalty_score(mat: List[List[int]]) -> int:
    n = len(mat)
    score = 0
    # Rule 1: runs of >= 5 same-color modules
    for r in range(n):
        run = 1
        for c in range(1, n):
            if mat[r][c] == mat[r][c - 1]:
                run += 1
            else:
                if run >= 5:
                    score += run - 2
                run = 1
        if run >= 5:
            score += run - 2
    for c in range(n):
        run = 1
        for r in range(1, n):
            if mat[r][c] == mat[r - 1][c]:
                run += 1
            else:
                if run >= 5:
                    score += run - 2
                run = 1
        if run >= 5:
            score += run - 2
    # Rule 2: 2x2 blocks
    for r in range(n - 1):
        for c in range(n - 1):
            v = mat[r][c]
            if v == mat[r][c + 1] == mat[r + 1][c] == mat[r + 1][c + 1]:
                score += 3
    # Rule 3: finder-like patterns
    p1 = (1, 0, 1, 1, 1, 0, 1, 0, 0, 0, 0)
    p2 = (0, 0, 0, 0, 1, 0, 1, 1, 1, 0, 1)
    for r in range(n):
        row = mat[r]
        for c in range(n - 10):
            seg = tuple(row[c:c + 11])
            if seg == p1 or seg == p2:
                score += 40
    for c in range(n):
        for r in range(n - 10):
            seg = tuple(mat[r + k][c] for k in range(11))
            if seg == p1 or seg == p2:
                score += 40
    # Rule 4: dark ratio balance
    dark = sum(sum(row) for row in mat)
    pct = (dark * 100) // (n * n)
    score += abs(pct - 50) // 5 * 10
    return score


def encode_qr(text: str) -> List[List[bool]]:
    """Return a square bool matrix (True = dark module) encoding text in ISO 18004 QR Level M."""
    payload = text.encode("utf-8")
    ver_info = None
    for info in _QR_VER_INFO:
        # 4-bit mode + 8-bit length + 8*len <= data_cap*8
        if 2 + len(payload) <= info[2]:
            ver_info = info
            break
    if ver_info is None:
        raise ValueError(f"QR text too long ({len(payload)} bytes; max 106)")
    _ver, n, _cap, _ec, _blocks, align = ver_info
    codewords = _make_data_codewords(payload, ver_info)

    base = [[0] * n for _ in range(n)]
    reserved = [[False] * n for _ in range(n)]

    def set_res(r: int, c: int, val: int) -> None:
        base[r][c] = val
        reserved[r][c] = True

    def place_finder(top: int, left: int) -> None:
        for dr in range(-1, 8):
            for dc in range(-1, 8):
                r, c = top + dr, left + dc
                if not (0 <= r < n and 0 <= c < n):
                    continue
                if 0 <= dr <= 6 and 0 <= dc <= 6:
                    dark = (
                        dr in (0, 6) or dc in (0, 6)
                        or (2 <= dr <= 4 and 2 <= dc <= 4)
                    )
                    set_res(r, c, 1 if dark else 0)
                else:
                    set_res(r, c, 0)

    place_finder(0, 0)
    place_finder(0, n - 7)
    place_finder(n - 7, 0)

    # Timing patterns
    for i in range(8, n - 8):
        set_res(6, i, 1 if i % 2 == 0 else 0)
        set_res(i, 6, 1 if i % 2 == 0 else 0)

    # Alignment patterns
    for ar in align:
        for ac in align:
            if (ar == 6 and ac == 6) or (ar == 6 and ac == n - 7) or (ar == n - 7 and ac == 6):
                continue
            for dr in range(-2, 3):
                for dc in range(-2, 3):
                    dark = (abs(dr) == 2 or abs(dc) == 2 or (dr == 0 and dc == 0))
                    set_res(ar + dr, ac + dc, 1 if dark else 0)

    # Dark module
    set_res(4 * _ver + 9, 8, 1)

    # Reserve format info strips
    for i in range(9):
        if i != 6:
            reserved[8][i] = True
            reserved[i][8] = True
    for i in range(8):
        reserved[8][n - 1 - i] = True
        reserved[n - 1 - i][8] = True

    # Place data bits in zig-zag order
    bits: List[int] = []
    for cw in codewords:
        for i in range(7, -1, -1):
            bits.append((cw >> i) & 1)
    bi = 0
    up = True
    col = n - 1
    while col > 0:
        if col == 6:
            col -= 1
        rows = range(n - 1, -1, -1) if up else range(n)
        for r in rows:
            for dc in (0, -1):
                c = col + dc
                if not reserved[r][c]:
                    base[r][c] = bits[bi] if bi < len(bits) else 0
                    bi += 1
        up = not up
        col -= 2

    best_mat = None
    best_score = 10**9
    for mask_id in range(8):
        mat = [row[:] for row in base]
        for r in range(n):
            for c in range(n):
                if not reserved[r][c] and _mask_fn(mask_id, r, c):
                    mat[r][c] ^= 1
        fmt = _format_bits(0b00, mask_id)  # EC Level M = 00
        # Place format bits around finders
        for i in range(15):
            bit = (fmt >> i) & 1
            # Vertical strip (top-left + bottom-left)
            if i < 6:
                mat[i][8] = bit
            elif i < 8:
                mat[i + 1][8] = bit
            else:
                mat[n - 15 + i][8] = bit
            # Horizontal strip (top-right + top-left)
            if i < 8:
                mat[8][n - 1 - i] = bit
            elif i < 9:
                mat[8][15 - i - 1 + 1] = bit
            else:
                mat[8][15 - i - 1] = bit
        sc = _penalty_score(mat)
        if sc < best_score:
            best_score = sc
            best_mat = mat

    return [[bool(v) for v in row] for row in best_mat]


def get_local_lan_ip() -> str:
    """Best-effort detection of this PC's active LAN IPv4 address."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            if ip and not ip.startswith("127."):
                return ip
    except OSError:
        pass
    try:
        host_ip = socket.gethostbyname(socket.gethostname())
        if host_ip and not host_ip.startswith("127."):
            return host_ip
    except OSError:
        pass
    return "127.0.0.1"


def same_subnet_24(ip_a: str, ip_b: str) -> bool:
    pa = (ip_a or "").strip().split(".")
    pb = (ip_b or "").strip().split(".")
    if len(pa) != 4 or len(pb) != 4:
        return False
    return pa[:3] == pb[:3] and pa[0] != "127" and pb[0] != "127"


GITHUB_APK_URL = "https://github.com/HirthickDiyanV/Fastroller/releases/latest/download/Fastroller.apk"


class QRPairingServer:
    """
    Lightweight local HTTP server on port 3146:
      - GET /go?slot=N      -> smart landing page (Connect in Fastroller + Download APK)
      - GET /paired?slot=N  -> called by Fastroller Android deep-link to auto-connect PC!
      - GET /Fastroller.apk -> offline local APK install (falls back to GitHub redirect)
    """

    def __init__(
        self,
        port: int = 3146,
        apk_paths: Tuple[str, ...] = (),
        on_paired: Optional[Callable[[str, int], None]] = None,
    ) -> None:
        self.port = port
        self.apk_paths = apk_paths
        self.on_paired = on_paired
        self._httpd: Optional[http.server.ThreadingHTTPServer] = None
        self._thread: Optional[threading.Thread] = None

    def find_apk(self) -> Optional[str]:
        for p in self.apk_paths:
            if p and os.path.isfile(p):
                return p
        return None

    def is_running(self) -> bool:
        return self._httpd is not None and self._thread is not None and self._thread.is_alive()

    def start(self) -> bool:
        if self.is_running():
            return True
        srv = self

        class _Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, _fmt, *_args) -> None:
                pass

            def do_POST(self) -> None:
                if self.path != "/power" or not hasattr(srv, "power"):
                    self.send_error(404)
                    return
                self.connection.settimeout(4)
                size = self.headers.get("Content-Length", "")
                if not size.isdigit() or len(size)>3 or int(size)>150:
                    self.send_error(400)
                    return
                line = self.rfile.read(int(size))
                if not line.isascii():
                    self.send_error(400)
                    return
                result = srv.power(line.decode()).encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(result)))
                self.end_headers()
                self.wfile.write(result)

            def do_HEAD(self) -> None:
                parsed = urllib.parse.urlparse(self.path)
                if parsed.path == "/favicon.ico":
                    self.send_response(204)
                    self.end_headers()
                    return
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.end_headers()

            def do_GET(self) -> None:
                parsed = urllib.parse.urlparse(self.path)
                if parsed.path == "/favicon.ico":
                    self.send_response(204)
                    self.end_headers()
                    return
                qs = urllib.parse.parse_qs(parsed.query)
                try:
                    slot = max(1, min(4, int(qs.get("slot", ["1"])[0])))
                except ValueError:
                    slot = 1
                client_ip = str(self.client_address[0] or "").strip()
                pc_ip = get_local_lan_ip()
                ctrl_port = 3141

                if parsed.path == "/paired":
                    if srv.on_paired and client_ip and not client_ip.startswith("127."):
                        srv.on_paired(client_ip, slot)
                    body = b"OK"
                    self.send_response(200)
                    self.send_header("Content-Type", "text/plain")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    try:
                        self.wfile.write(body)
                    except OSError:
                        pass
                    return

                if parsed.path == "/Fastroller.apk":
                    apk_path = srv.find_apk()
                    if apk_path:
                        size = os.path.getsize(apk_path)
                        self.send_response(200)
                        self.send_header("Content-Type", "application/vnd.android.package-archive")
                        self.send_header("Content-Disposition", 'attachment; filename="Fastroller.apk"')
                        self.send_header("Content-Length", str(size))
                        self.end_headers()
                        try:
                            with open(apk_path, "rb") as fh:
                                while True:
                                    chunk = fh.read(65536)
                                    if not chunk:
                                        break
                                    self.wfile.write(chunk)
                        except OSError:
                            pass
                        return
                    self.send_response(302)
                    self.send_header("Location", GITHUB_APK_URL)
                    self.end_headers()
                    return

                # Smart /go landing page (both Connect + Install APK from one QR!)
                deep_link = f"fastroller://connect?host={pc_ip}&port={ctrl_port}&qrport={srv.port}&slot={slot}"
                apk_href = "/Fastroller.apk" if srv.find_apk() else GITHUB_APK_URL
                apk_note = "Offline download directly from your PC (instant!)" if srv.find_apk() else "Latest release from GitHub"
                html = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Fastroller — Connect &amp; Install</title>
<style>
body{{margin:0;background:#0d0d0f;color:#e4e4e7;font-family:system-ui,-apple-system,sans-serif;display:flex;min-height:100vh;align-items:center;justify-content:center;padding:20px;box-sizing:border-box}}
.card{{max-width:380px;width:100%;background:#17171a;border:1px solid #2e2e36;border-radius:14px;padding:24px;text-align:center}}
h1{{margin:0 0 6px;font-size:22px;letter-spacing:.5px}}
p{{margin:0 0 18px;color:#a1a1aa;font-size:14px;line-height:1.45}}
a.btn{{display:block;padding:13px 16px;border-radius:10px;text-decoration:none;font-weight:700;font-size:15px;margin-bottom:10px}}
.primary{{background:#2ea86f;color:#051b11}}
.sec{{background:#2c2c33;color:#f4f4f5;border:1px solid #43434e}}
.meta{{font-size:12px;color:#71717a;margin-top:8px}}
</style></head><body><div class="card">
<h1>FASTROLLER</h1>
<p>PC found at <b>{pc_ip}</b> (Player {slot}).<br>Already have the app? Tap connect below. New here? Install the APK first.</p>
<a class="btn primary" href="{deep_link}">Open Fastroller &amp; Connect</a>
<a class="btn sec" href="{apk_href}">Download Fastroller.apk</a>
<div class="meta">{apk_note} · Phone IP: {client_ip}</div>
</div>
<script>setTimeout(function(){{window.location.href="{deep_link}";}},250);</script>
</body></html>""".encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(html)))
                self.end_headers()
                try:
                    self.wfile.write(html)
                except OSError:
                    pass

        class _ReuseServer(http.server.ThreadingHTTPServer):
            allow_reuse_address = True

        try:
            self._httpd = _ReuseServer(("0.0.0.0", self.port), _Handler)
            self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True, name="FastrollerQR")
            self._thread.start()
            return True
        except OSError:
            self._httpd = None
            self._thread = None
            return False

    def stop(self) -> None:
        if self._httpd is not None:
            try:
                self._httpd.shutdown()
                self._httpd.server_close()
            except Exception:
                pass
            self._httpd = None
        self._thread = None
