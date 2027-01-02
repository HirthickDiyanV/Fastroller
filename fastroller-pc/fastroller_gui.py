#!/usr/bin/env python3
"""
Fastroller PC Desktop App
- Live USB (modern ADB) or Wi-Fi connection to Fastroller Android app
- Real-time Xbox 360 controller visualizer (ViGEmBus) + Hz / latency readout
- Live Accelerometer Tilt / Gyroscope Steering controls (angle, deadzone, gamma, invert, re-center)
- Built-in visual Custom Layout Maker (JSON & XML export, gyro steering flag)
"""

from __future__ import annotations

import argparse
import base64
from collections import deque
from dataclasses import dataclass, field
import hashlib
import json
import math
import os
import queue
import re
import struct
import subprocess
import sys
import tempfile
import threading
import time
import tkinter as tk
from tkinter import colorchooser, filedialog, messagebox, simpledialog, ttk
from typing import Dict, List, Optional, Tuple
import urllib.request
import webbrowser
from xml.sax.saxutils import escape as xml_escape
import zlib

import community_client as cc
import fastroller_cam as fcam
import fastroller_mic as fmic
import fastroller_pc as fp
import fastroller_qr as fqr
from fastroller_power import PowerControls
from fastroller_speaker import Speaker
from fastroller_web import WebApp

APP_VERSION = fp.APP_VERSION
GITHUB_RELEASES_API = "https://api.github.com/repos/HirthickDiyanV/Fastroller/releases/latest"


def _parse_version(tag: str) -> Tuple[int, ...]:
    nums = re.findall(r"\d+", str(tag or ""))
    return tuple(int(n) for n in nums[:4]) if nums else (0,)


def _fetch_latest_release(timeout: float = 6.0) -> Dict:
    req = urllib.request.Request(
        GITHUB_RELEASES_API,
        headers={
            "User-Agent": f"Fastroller-PC/{APP_VERSION}",
            "Accept": "application/vnd.github+json",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8", errors="replace"))
    tag = str(data.get("tag_name", "")).strip()
    asset_url = ""
    asset_size = 0
    asset_sha = ""
    for a in data.get("assets", []) or []:
        if str(a.get("name", "")).lower() == "fastroller-setup.exe":
            asset_url = str(a.get("browser_download_url", ""))
            asset_size = int(a.get("size", 0) or 0)
            dig = str(a.get("digest", "") or "").strip().lower()
            if dig.startswith("sha256:"):
                asset_sha = dig.split(":", 1)[1].strip()
            break
    return {
        "tag": tag,
        "version": _parse_version(tag),
        "url": str(data.get("html_url", "")),
        "notes": str(data.get("body", "") or "").strip(),
        "asset_url": asset_url,
        "asset_size": asset_size,
        "asset_sha256": asset_sha,
    }

THEMES: Dict[str, Dict[str, str]] = {
    "soft_dark": {
        "label": "Soft Dark",
        "bg": "#0d0d0f", "panel": "#17171a", "card": "#222226", "border": "#2a2a30",
        "border_hover": "#4a4a55", "fg": "#e4e4e7", "muted": "#91919c",
        "accent": "#2c2c33", "accent_hover": "#3a3a44", "on_accent": "#e4e4e7",
        "canvas": "#101013", "well_fill": "#141418", "well_rim": "#43434e",
        "well_cross": "#232329", "well_dz": "#2a2a33",
        "knob": "#d4d4d8", "knob_act": "#e8e8ee", "knob_rim": "#71717a",
        "knob_rim_act": "#a1a1aa", "knob_dim": "#b4b4bc", "knob_dim_act": "#c4c4cc",
        "btn_off": "#1a1a1f", "btn_off_rim": "#43434e", "bar_bg": "#141418",
        "bar_rim": "#3f3f48", "bar_fill": "#b4b4bc", "hover_target": "#e4e4e7",
        "is_light": "0",
    },
    "oled_black": {
        "label": "OLED Black",
        "bg": "#000000", "panel": "#0f0f11", "card": "#19191d", "border": "#27272e",
        "border_hover": "#484854", "fg": "#e4e4e7", "muted": "#8b8b96",
        "accent": "#2a2a32", "accent_hover": "#383842", "on_accent": "#e4e4e7",
        "canvas": "#050507", "well_fill": "#0a0a0c", "well_rim": "#3a3a44",
        "well_cross": "#1d1d22", "well_dz": "#27272e",
        "knob": "#d4d4d8", "knob_act": "#f4f4f5", "knob_rim": "#71717a",
        "knob_rim_act": "#a1a1aa", "knob_dim": "#b4b4bc", "knob_dim_act": "#d4d4d8",
        "btn_off": "#121216", "btn_off_rim": "#3a3a44", "bar_bg": "#0a0a0c",
        "bar_rim": "#36363f", "bar_fill": "#c4c4cc", "hover_target": "#e4e4e7",
        "is_light": "0",
    },
    "soft_light": {
        "label": "Soft Light",
        "bg": "#f5f5f7", "panel": "#eaeaef", "card": "#dcdce3", "border": "#c8c8d2",
        "border_hover": "#8b8b98", "fg": "#18181b", "muted": "#5c5c66",
        "accent": "#27272a", "accent_hover": "#3f3f46", "on_accent": "#f4f4f5",
        "canvas": "#eaeaef", "well_fill": "#f4f4f6", "well_rim": "#8c8c99",
        "well_cross": "#d8d8e0", "well_dz": "#c8c8d2",
        "knob": "#27272a", "knob_act": "#18181b", "knob_rim": "#52525b",
        "knob_rim_act": "#09090b", "knob_dim": "#3f3f46", "knob_dim_act": "#27272a",
        "btn_off": "#f4f4f6", "btn_off_rim": "#a1a1aa", "bar_bg": "#dcdce3",
        "bar_rim": "#a1a1aa", "bar_fill": "#3f3f46", "hover_target": "#18181b",
        "is_light": "1",
    },
    "slate_blue": {
        "label": "Midnight Slate",
        "bg": "#0b1018", "panel": "#131b27", "card": "#1c2738", "border": "#28364b",
        "border_hover": "#4a658c", "fg": "#e2e8f0", "muted": "#8fa0b5",
        "accent": "#2563eb", "accent_hover": "#3b82f6", "on_accent": "#f8fafc",
        "canvas": "#0e1520", "well_fill": "#111926", "well_rim": "#3c4f6b",
        "well_cross": "#1e2a3c", "well_dz": "#2b3c54",
        "knob": "#cbd5e1", "knob_act": "#f1f5f9", "knob_rim": "#60a5fa",
        "knob_rim_act": "#93c5fd", "knob_dim": "#94a3b8", "knob_dim_act": "#cbd5e1",
        "btn_off": "#151f2e", "btn_off_rim": "#384b66", "bar_bg": "#101722",
        "bar_rim": "#334763", "bar_fill": "#60a5fa", "hover_target": "#e2e8f0",
        "is_light": "0",
    },
    "carbon_red": {
        "label": "Racing Carbon",
        "bg": "#0f0e10", "panel": "#19171b", "card": "#242026", "border": "#332d35",
        "border_hover": "#6b4752", "fg": "#ede9eb", "muted": "#9a8f96",
        "accent": "#b91c1c", "accent_hover": "#dc2626", "on_accent": "#faf5f5",
        "canvas": "#121014", "well_fill": "#161318", "well_rim": "#4a3d45",
        "well_cross": "#262128", "well_dz": "#3b2c32",
        "knob": "#e2dce0", "knob_act": "#faf5f5", "knob_rim": "#ef4444",
        "knob_rim_act": "#f87171", "knob_dim": "#b8afb4", "knob_dim_act": "#d9d0d5",
        "btn_off": "#1a171c", "btn_off_rim": "#4a3d45", "bar_bg": "#141216",
        "bar_rim": "#463a42", "bar_fill": "#ef4444", "hover_target": "#faf5f5",
        "is_light": "0",
    },
    "nord_frost": {
        "label": "Nord Frost",
        "bg": "#242933", "panel": "#2e3440", "card": "#3b4252", "border": "#4c566a",
        "border_hover": "#81a1c1", "fg": "#eceff4", "muted": "#a3b1c6",
        "accent": "#5e81ac", "accent_hover": "#81a1c1", "on_accent": "#eceff4",
        "canvas": "#272d38", "well_fill": "#2b303b", "well_rim": "#5a6780",
        "well_cross": "#384050", "well_dz": "#465066",
        "knob": "#e5e9f0", "knob_act": "#eceff4", "knob_rim": "#88c0d0",
        "knob_rim_act": "#8fbcbb", "knob_dim": "#cbd5e1", "knob_dim_act": "#d8dee9",
        "btn_off": "#323846", "btn_off_rim": "#55627a", "bar_bg": "#282e38",
        "bar_rim": "#4c566a", "bar_fill": "#88c0d0", "hover_target": "#eceff4",
        "is_light": "0",
    },
}
THEME_ORDER = ["soft_dark", "oled_black", "soft_light", "slate_blue", "carbon_red", "nord_frost"]
THEME_LABELS = [THEMES[k]["label"] for k in THEME_ORDER]
THEME_LABEL_TO_ID = {THEMES[k]["label"]: k for k in THEME_ORDER}
_ACTIVE_THEME_ID = "soft_dark"
_THEME = dict(THEMES[_ACTIVE_THEME_ID])

BG = _THEME["bg"]
PANEL = _THEME["panel"]
CARD = _THEME["card"]
BORDER = _THEME["border"]
FG = _THEME["fg"]
MUTED = _THEME["muted"]
ACCENT = _THEME["accent"]
ACCENT_HOVER = _THEME["accent_hover"]
GREEN = "#2ea86f"
AMBER = "#c48b2d"
RED = "#c94a4a"
TEAL = "#2b8a82"
PURPLE = "#6f60a8"


# ---------------------------------------------------------------------------
# Pure-Python SDF Anti-Aliased PNG Sprites + Smooth Hover Polish (0 extra deps)
# ---------------------------------------------------------------------------
def _hex_to_rgb(h: str) -> Tuple[int, int, int]:
    s = str(h or "#222226").lstrip("#")
    if len(s) != 6:
        return (34, 34, 38)
    return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))


def _rgb_to_hex(rgb: Tuple[int, int, int]) -> str:
    return f"#{max(0, min(255, rgb[0])):02x}{max(0, min(255, rgb[1])):02x}{max(0, min(255, rgb[2])):02x}"


def _blend_hex(a: str, b: str, t: float) -> str:
    t = max(0.0, min(1.0, t))
    ra, ga, ba = _hex_to_rgb(a)
    rb, gb, bb = _hex_to_rgb(b)
    return _rgb_to_hex((
        int(round(ra + (rb - ra) * t)),
        int(round(ga + (gb - ga) * t)),
        int(round(ba + (bb - ba) * t)),
    ))


def _png_chunk(tag: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)


def _encode_rgba_png(w: int, h: int, rgba: bytearray) -> bytes:
    raw = bytearray()
    stride = w * 4
    for y in range(h):
        raw.append(0)
        raw.extend(rgba[y * stride : (y + 1) * stride])
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + _png_chunk(b"IHDR", ihdr) + _png_chunk(b"IDAT", zlib.compress(bytes(raw), 6)) + _png_chunk(b"IEND", b"")


def _cov(dist: float) -> float:
    # Smooth 1.15px anti-aliased edge coverage from signed distance
    return max(0.0, min(1.0, 0.5 - dist / 1.15))


def _render_aa_stick_well(r: int, th: Optional[Dict[str, str]] = None) -> bytes:
    t = th or _THEME
    size = r * 2 + 6
    cx = cy = (size - 1) * 0.5
    fill = _hex_to_rgb(t["well_fill"])
    rim = _hex_to_rgb(t["well_rim"])
    cross = _hex_to_rgb(t["well_cross"])
    dz_col = _hex_to_rgb(t["well_dz"])
    dz_r = max(6.0, r * 0.16)
    buf = bytearray(size * size * 4)
    idx = 0
    for y in range(size):
        dy = y - cy
        for x in range(size):
            dx = x - cx
            d = math.hypot(dx, dy)
            outer_a = _cov(d - r)
            if outer_a > 0.0:
                cr, cg, cb = fill
                # Subtle crosshairs inside well
                if abs(dx) < 0.7 or abs(dy) < 0.7:
                    ca = 0.75 * max(_cov(abs(dx) - 0.5), _cov(abs(dy) - 0.5)) * _cov(d - (r - 2.0))
                    if ca > 0.0:
                        cr = int(cr + (cross[0] - cr) * ca)
                        cg = int(cg + (cross[1] - cg) * ca)
                        cb = int(cb + (cross[2] - cb) * ca)
                # Subtle inner deadzone ring
                dz_a = _cov(abs(d - dz_r) - 0.6)
                if dz_a > 0.0:
                    cr = int(cr + (dz_col[0] - cr) * dz_a)
                    cg = int(cg + (dz_col[1] - cg) * dz_a)
                    cb = int(cb + (dz_col[2] - cb) * dz_a)
                # Crisp anti-aliased outer rim (2px ring)
                rim_a = _cov(abs(d - (r - 1.0)) - 1.0)
                if rim_a > 0.0:
                    cr = int(cr + (rim[0] - cr) * rim_a)
                    cg = int(cg + (rim[1] - cg) * rim_a)
                    cb = int(cb + (rim[2] - cb) * rim_a)
                buf[idx] = cr
                buf[idx + 1] = cg
                buf[idx + 2] = cb
                buf[idx + 3] = int(round(outer_a * 255))
            idx += 4
    return _encode_rgba_png(size, size, buf)


def _render_aa_knob(r: int, active: bool, th: Optional[Dict[str, str]] = None) -> bytes:
    t = th or _THEME
    size = r * 2 + 6
    cx = cy = (size - 1) * 0.5
    fill = _hex_to_rgb(t["knob_act"] if active else t["knob"])
    rim = _hex_to_rgb(t["knob_rim_act"] if active else t["knob_rim"])
    dimple = _hex_to_rgb(t["knob_dim_act"] if active else t["knob_dim"])
    dim_r = max(3.5, r * 0.42)
    buf = bytearray(size * size * 4)
    idx = 0
    for y in range(size):
        dy = y - cy
        for x in range(size):
            dx = x - cx
            d = math.hypot(dx, dy)
            outer_a = _cov(d - r)
            if outer_a > 0.0:
                cr, cg, cb = fill
                dim_a = _cov(d - dim_r)
                if dim_a > 0.0:
                    cr = int(cr + (dimple[0] - cr) * dim_a)
                    cg = int(cg + (dimple[1] - cg) * dim_a)
                    cb = int(cb + (dimple[2] - cb) * dim_a)
                rim_a = _cov(abs(d - (r - 0.9)) - 0.9)
                if rim_a > 0.0:
                    cr = int(cr + (rim[0] - cr) * rim_a)
                    cg = int(cg + (rim[1] - cg) * rim_a)
                    cb = int(cb + (rim[2] - cb) * rim_a)
                buf[idx] = cr
                buf[idx + 1] = cg
                buf[idx + 2] = cb
                buf[idx + 3] = int(round(outer_a * 255))
            idx += 4
    return _encode_rgba_png(size, size, buf)


def _render_aa_circle_btn(diameter: int, fill_hex: str, outline_hex: str) -> bytes:
    size = diameter + 4
    r = diameter * 0.5
    cx = cy = (size - 1) * 0.5
    fill = _hex_to_rgb(fill_hex)
    rim = _hex_to_rgb(outline_hex)
    buf = bytearray(size * size * 4)
    idx = 0
    for y in range(size):
        dy = y - cy
        for x in range(size):
            dx = x - cx
            d = math.hypot(dx, dy)
            outer_a = _cov(d - r)
            if outer_a > 0.0:
                cr, cg, cb = fill
                rim_a = _cov(abs(d - (r - 0.95)) - 0.95)
                if rim_a > 0.0:
                    cr = int(cr + (rim[0] - cr) * rim_a)
                    cg = int(cg + (rim[1] - cg) * rim_a)
                    cb = int(cb + (rim[2] - cb) * rim_a)
                buf[idx] = cr
                buf[idx + 1] = cg
                buf[idx + 2] = cb
                buf[idx + 3] = int(round(outer_a * 255))
            idx += 4
    return _encode_rgba_png(size, size, buf)


def _app_data_dir() -> str:
    exe_dir = os.path.dirname(os.path.abspath(sys.executable)) if getattr(sys, "frozen", False) else os.path.dirname(os.path.abspath(__file__))
    try:
        test_f = os.path.join(exe_dir, ".write_test")
        with open(test_f, "w") as _f:
            _f.write("")
        os.remove(test_f)
        return exe_dir
    except OSError:
        d = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "Fastroller")
        os.makedirs(d, exist_ok=True)
        return d


def _asset_path(name: str) -> str:
    if getattr(sys, "frozen", False):
        meipass = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(sys.executable)))
        cand = os.path.join(meipass, name)
        if os.path.exists(cand):
            return cand
        return os.path.join(os.path.dirname(os.path.abspath(sys.executable)), name)
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), name)


DATA_DIR = _app_data_dir()
SETTINGS_PATH = os.path.join(DATA_DIR, "settings.json")
ICON_ICO_PATH = _asset_path("fastroller.ico")
ICON_PNG_PATH = _asset_path("fastroller.png")
LAYOUTS_ROOT = os.path.join(DATA_DIR, "layouts")
PHONE_REMOTE_LAYOUT_DIR = "/sdcard/Android/data/uk.digitalsquid.fastroller/files/Custom layouts"

XBOX_BTN_OPTIONS: List[Tuple[str, str]] = [
    ("Default (by order)", ""),
    ("A / ✕ (Cross)", "A"),
    ("B / ○ (Circle)", "B"),
    ("X / □ (Square)", "X"),
    ("Y / △ (Triangle)", "Y"),
    ("LB / L1 (Left Bumper)", "LB"),
    ("RB / R1 (Right Bumper)", "RB"),
    ("BACK / Create (Share)", "BACK"),
    ("START / Options", "START"),
    ("L3 (Left Stick Click)", "L3"),
    ("R3 (Right Stick Click)", "R3"),
    ("GUIDE / PS Button", "GUIDE"),
    ("D-Pad UP", "DPAD_UP"),
    ("D-Pad DOWN", "DPAD_DOWN"),
    ("D-Pad LEFT", "DPAD_LEFT"),
    ("D-Pad RIGHT", "DPAD_RIGHT"),
    ("None (Local Only)", "NONE"),
    ("STEER (Enable/Disable Steering)", "STEER"),
    ("LT / L2 (Trigger Button)", "LT"),
    ("RT / R2 (Trigger Button)", "RT"),
    ("TP_CLICK (PS4/PS5 Touchpad Click)", "TP_CLICK"),
]
XBOX_BTN_OPTIONS.extend((name[4:], name) for name in fp.KEY_NAMES)
XBOX_LABEL_BY_KEY = {k: lbl for lbl, k in XBOX_BTN_OPTIONS}
XBOX_KEY_BY_LABEL = {lbl: k for lbl, k in XBOX_BTN_OPTIONS}

AXIS_OPTIONS: List[Tuple[str, str]] = [
    ("Default (by order)", ""),
    ("Left Stick X (LX)", "lx"),
    ("Left Stick Y (LY)", "ly"),
    ("Right Stick X (RX)", "rx"),
    ("Right Stick Y (RY)", "ry"),
    ("Xbox 360 LEFT TRIGGER (LT)", "lt"),
    ("Xbox 360 RIGHT TRIGGER (RT)", "rt"),
    ("None (Disabled)", "none"),
]
AXIS_LABEL_BY_KEY = {k: lbl for lbl, k in AXIS_OPTIONS}
AXIS_KEY_BY_LABEL = {lbl: k for lbl, k in AXIS_OPTIONS}


def _classic_grid(x: int, y: int, w: int, h: int, kind: str, text: str) -> Dict:
    return {
        "type": kind,
        "orientation": "both" if kind != "slider" else ("x" if w > h else ("y" if h > w else "both")),
        "text": text,
        "x": round(x / 4.0, 4),
        "y": round(y / 5.0, 4),
        "width": round(w / 4.0, 4),
        "height": round(h / 5.0, 4),
        "pedal": False,
        "autoReset": True,
        "autoResetPos": 0.0,
        "axis": "",
        "axisX": "",
        "axisY": "",
        "reset": False,
        "xbox": "",
    }


def make_builtin_phone_layouts() -> List[Dict]:
    """Mirror of built-in Joystick layouts generated inside Android App.java (4 root + 8 Classic Joysticks)."""
    c1 = [_classic_grid(0, 0, 4, 3, "button", "1"), _classic_grid(0, 3, 4, 2, "button", "2")]
    c2 = [_classic_grid(0, 0, 4, 2, "button", "1"), _classic_grid(0, 2, 2, 3, "button", "2"), _classic_grid(2, 2, 2, 3, "button", "3")]
    c3 = [_classic_grid(0, 0, 2, 2, "button", "1"), _classic_grid(2, 0, 2, 2, "button", "2"), _classic_grid(0, 2, 2, 3, "button", "3"), _classic_grid(2, 2, 2, 3, "button", "4")]
    c4 = [_classic_grid(0, 0, 2, 2, "button", "1"), _classic_grid(2, 0, 2, 2, "button", "2"), _classic_grid(0, 2, 2, 3, "button", "3"), _classic_grid(2, 2, 2, 2, "button", "4"), _classic_grid(2, 4, 2, 1, "button", "5")]
    c5 = [
        _classic_grid(1, 0, 2, 1, "button", "1"), _classic_grid(1, 1, 2, 2, "slider", ""),
        _classic_grid(0, 1, 1, 2, "slider", ""), _classic_grid(3, 0, 1, 1, "button", "2"),
        _classic_grid(0, 0, 1, 1, "button", "3"), _classic_grid(3, 1, 1, 2, "button", "4"),
        _classic_grid(0, 3, 1, 1, "button", "5"), _classic_grid(1, 3, 1, 1, "toggle", "6"),
        _classic_grid(2, 3, 1, 1, "toggle", "7"), _classic_grid(3, 3, 1, 1, "button", "8"),
        _classic_grid(0, 4, 1, 1, "toggle", "9"), _classic_grid(1, 4, 2, 1, "button", "10"),
        _classic_grid(3, 4, 1, 1, "button", "11"),
    ]
    c6 = [
        _classic_grid(0, 1, 4, 3, "slider", ""),
        _classic_grid(0, 4, 1, 1, "button", "1"), _classic_grid(1, 4, 2, 1, "button", "2"),
        _classic_grid(3, 4, 1, 1, "button", "3"), _classic_grid(0, 0, 1, 1, "button", "4"),
        _classic_grid(1, 0, 1, 1, "button", "5"), _classic_grid(2, 0, 1, 1, "button", "6"),
        _classic_grid(3, 0, 1, 1, "button", "7"),
    ]
    c7 = [
        _classic_grid(0, 1, 4, 3, "slider", ""),
        _classic_grid(0, 4, 1, 1, "button", "1"), _classic_grid(1, 4, 2, 1, "button", "2"),
        _classic_grid(3, 4, 1, 1, "toggle", "3"), _classic_grid(0, 0, 1, 1, "toggle", "4"),
        _classic_grid(1, 0, 1, 1, "button", "5"), _classic_grid(2, 0, 1, 1, "button", "6"),
        _classic_grid(3, 0, 1, 1, "toggle", "7"),
    ]
    c8 = [
        _classic_grid(1, 1, 2, 2, "slider", ""),
        _classic_grid(1, 0, 2, 1, "slider", ""), _classic_grid(0, 1, 1, 2, "slider", ""),
        _classic_grid(1, 3, 2, 1, "slider", ""), _classic_grid(3, 1, 1, 2, "slider", ""),
        _classic_grid(0, 3, 1, 1, "button", "1"), _classic_grid(3, 3, 1, 1, "button", "2"),
        _classic_grid(0, 4, 1, 1, "button", "3"), _classic_grid(1, 4, 1, 1, "button", "4"),
        _classic_grid(2, 4, 1, 1, "button", "5"), _classic_grid(3, 4, 1, 1, "button", "6"),
        _classic_grid(0, 0, 1, 1, "toggle", "7"), _classic_grid(3, 0, 1, 1, "toggle", "8"),
    ]
    return [
        {"name": "Formula Wheel", "volumeUp": "KEY_W", "volumeDown": "KEY_Q", "folder": "", "mode": "joystick", "steering": "accel", "horizontal": True, "items": [
            {'type': 'hud_f1', 'text': 'Formula', 'orientation': 'both', 'x': 0.25, 'y': 0.18, 'width': 0.34, 'height': 0.64, 'pedal': False, 'axis': '', 'axisX': '', 'axisY': '', 'xbox': '', 'reset': False},
            {'type': 'slider', 'text': 'BRAKE', 'topHoldPct': 4, 'orientation': 'y', 'x': 0.0, 'y': 0.0167, 'width': 0.24, 'height': 0.9706, 'pedal': True, 'axis': 'lt', 'axisX': '', 'axisY': 'lt', 'xbox': '', 'reset': False},
            {'type': 'slider', 'text': 'GAS', 'topHoldPct': 11, 'orientation': 'y', 'x': 0.76, 'y': 0.02, 'width': 0.24, 'height': 0.98, 'pedal': True, 'axis': 'rt', 'axisX': '', 'axisY': 'rt', 'xbox': '', 'reset': False},
            {'type': 'button', 'text': 'Shift -', 'orientation': 'both', 'x': 0.25, 'y': 0.01, 'width': 0.12, 'height': 0.16, 'pedal': False, 'axis': '', 'axisX': '', 'axisY': '', 'xbox': 'KEY_Q', 'reset': False},
            {'type': 'button', 'text': 'DRS', 'orientation': 'both', 'x': 0.376, 'y': 0.01, 'width': 0.12, 'height': 0.16, 'pedal': False, 'axis': '', 'axisX': '', 'axisY': '', 'xbox': 'KEY_D', 'reset': False},
            {'type': 'button', 'text': 'Radio', 'orientation': 'both', 'x': 0.502, 'y': 0.01, 'width': 0.12, 'height': 0.16, 'pedal': False, 'axis': '', 'axisX': '', 'axisY': '', 'xbox': 'KEY_R', 'reset': False},
            {'type': 'button', 'text': 'ERS', 'orientation': 'both', 'x': 0.6, 'y': 0.18, 'width': 0.15, 'height': 0.33, 'pedal': False, 'axis': '', 'axisX': '', 'axisY': '', 'xbox': 'KEY_E', 'reset': False, 'dialSteps': 12, 'dialKeys': 'V/C'},
            {'type': 'button', 'text': 'Shift +', 'orientation': 'both', 'x': 0.628, 'y': 0.01, 'width': 0.12, 'height': 0.16, 'pedal': False, 'axis': '', 'axisX': '', 'axisY': '', 'xbox': 'KEY_W', 'reset': False},
            {'type': 'button', 'text': 'BB -', 'orientation': 'both', 'x': 0.25, 'y': 0.83, 'width': 0.12, 'height': 0.16, 'pedal': False, 'axis': '', 'axisX': '', 'axisY': '', 'xbox': 'KEY_K', 'reset': False},
            {'type': 'button', 'text': 'BB +', 'orientation': 'both', 'x': 0.376, 'y': 0.83, 'width': 0.12, 'height': 0.16, 'pedal': False, 'axis': '', 'axisX': '', 'axisY': '', 'xbox': 'KEY_J', 'reset': False},
            {'type': 'button', 'text': 'DIFF -', 'orientation': 'both', 'x': 0.502, 'y': 0.83, 'width': 0.12, 'height': 0.16, 'pedal': False, 'axis': '', 'axisX': '', 'axisY': '', 'xbox': 'KEY_U', 'reset': False},
            {'type': 'button', 'text': 'DIFF +', 'orientation': 'both', 'x': 0.628, 'y': 0.83, 'width': 0.12, 'height': 0.16, 'pedal': False, 'axis': '', 'axisX': '', 'axisY': '', 'xbox': 'KEY_I', 'reset': False},
            {'type': 'button', 'text': 'PIT', 'orientation': 'both', 'x': 0.6, 'y': 0.52, 'width': 0.15, 'height': 0.14, 'pedal': False, 'axis': '', 'axisX': '', 'axisY': '', 'xbox': 'KEY_P', 'reset': False},
            {'type': 'button', 'text': 'MFD', 'orientation': 'both', 'x': 0.6, 'y': 0.67, 'width': 0.15, 'height': 0.15, 'pedal': False, 'axis': '', 'axisX': '', 'axisY': '', 'xbox': 'KEY_M', 'reset': False}]},
        {"name": "Racing Wheel (Pedals + Gyro)", "folder": "", "mode": "joystick", "steering": "gyro", "horizontal": True, "items": make_default_racing_items()},
        {"name": "Fighting Pad (Street Fighter)", "folder": "", "mode": "joystick", "steering": "accel", "horizontal": True, "items": make_default_fighting_items()},
        {"name": "Xbox Controller", "folder": "", "mode": "joystick", "steering": "accel", "horizontal": True, "items": make_default_xbox_items()},
        {"name": "PS5 DualSense", "folder": "", "mode": "joystick", "steering": "accel", "horizontal": True, "items": make_default_ps5_items()},
        {"name": "Classic Joystick 1 (2 Buttons)", "folder": "Classic Joysticks", "mode": "joystick", "steering": "accel", "horizontal": False, "items": c1},
        {"name": "Classic Joystick 2 (3 Buttons)", "folder": "Classic Joysticks", "mode": "joystick", "steering": "accel", "horizontal": False, "items": c2},
        {"name": "Classic Joystick 3 (4 Buttons)", "folder": "Classic Joysticks", "mode": "joystick", "steering": "accel", "horizontal": False, "items": c3},
        {"name": "Classic Joystick 4 (5 Buttons)", "folder": "Classic Joysticks", "mode": "joystick", "steering": "accel", "horizontal": False, "items": c4},
        {"name": "Classic Joystick 5 (Stick + 11 Btns)", "folder": "Classic Joysticks", "mode": "joystick", "steering": "accel", "horizontal": False, "items": c5},
        {"name": "Classic Joystick 6 (Large Stick + 7)", "folder": "Classic Joysticks", "mode": "joystick", "steering": "accel", "horizontal": False, "items": c6},
        {"name": "Classic Joystick 7 (Large Stick + Toggles)", "folder": "Classic Joysticks", "mode": "joystick", "steering": "accel", "horizontal": False, "items": c7},
        {"name": "Classic Joystick 8 (Crosshair + 4 Sliders)", "folder": "Classic Joysticks", "mode": "joystick", "steering": "accel", "horizontal": False, "items": c8},
    ]


def make_default_racing_items() -> List[Dict]:
    """Zero-overlap 16-control Racing Wheel layout (synced with Android App.java / LayoutEditorActivity.java)."""
    return [
        {"type": "slider", "orientation": "y", "text": "BRAKE", "x": 0.02, "y": 0.14, "width": 0.21, "height": 0.80, "pedal": True, "reset": False, "xbox": "", "axis": "lt", "axisX": "", "axisY": "lt"},
        {"type": "slider", "orientation": "y", "text": "GAS", "x": 0.77, "y": 0.14, "width": 0.21, "height": 0.80, "pedal": True, "reset": False, "xbox": "", "axis": "rt", "axisX": "", "axisY": "rt"},
        {"type": "button", "orientation": "both", "text": "LB", "x": 0.26, "y": 0.03, "width": 0.13, "height": 0.11, "pedal": False, "reset": False, "xbox": "LB", "axis": "", "axisX": "", "axisY": ""},
        {"type": "button", "orientation": "both", "text": "Guide", "x": 0.42, "y": 0.03, "width": 0.16, "height": 0.11, "pedal": False, "reset": False, "xbox": "GUIDE", "axis": "", "axisX": "", "axisY": ""},
        {"type": "button", "orientation": "both", "text": "RB", "x": 0.61, "y": 0.03, "width": 0.13, "height": 0.11, "pedal": False, "reset": False, "xbox": "RB", "axis": "", "axisX": "", "axisY": ""},
        {"type": "button", "orientation": "both", "text": "Back", "x": 0.26, "y": 0.17, "width": 0.14, "height": 0.11, "pedal": False, "reset": False, "xbox": "BACK", "axis": "", "axisX": "", "axisY": ""},
        {"type": "button", "orientation": "both", "text": "RST", "x": 0.43, "y": 0.17, "width": 0.14, "height": 0.11, "pedal": False, "reset": True, "xbox": "NONE", "axis": "", "axisX": "", "axisY": ""},
        {"type": "button", "orientation": "both", "text": "Start", "x": 0.60, "y": 0.17, "width": 0.14, "height": 0.11, "pedal": False, "reset": False, "xbox": "START", "axis": "", "axisX": "", "axisY": ""},
        {"type": "button", "orientation": "both", "text": "LS", "x": 0.26, "y": 0.31, "width": 0.14, "height": 0.11, "pedal": False, "reset": False, "xbox": "L3", "axis": "", "axisX": "", "axisY": ""},
        {"type": "button", "orientation": "both", "text": "RS", "x": 0.60, "y": 0.31, "width": 0.14, "height": 0.11, "pedal": False, "reset": False, "xbox": "R3", "axis": "", "axisX": "", "axisY": ""},
        {"type": "button", "orientation": "both", "text": "Y", "x": 0.44, "y": 0.36, "width": 0.12, "height": 0.14, "pedal": False, "reset": False, "xbox": "Y", "axis": "", "axisX": "", "axisY": ""},
        {"type": "button", "orientation": "both", "text": "X", "x": 0.29, "y": 0.49, "width": 0.12, "height": 0.14, "pedal": False, "reset": False, "xbox": "X", "axis": "", "axisX": "", "axisY": ""},
        {"type": "button", "orientation": "both", "text": "B", "x": 0.59, "y": 0.49, "width": 0.12, "height": 0.14, "pedal": False, "reset": False, "xbox": "B", "axis": "", "axisX": "", "axisY": ""},
        {"type": "button", "orientation": "both", "text": "A", "x": 0.44, "y": 0.62, "width": 0.12, "height": 0.14, "pedal": False, "reset": False, "xbox": "A", "axis": "", "axisX": "", "axisY": ""},
        {"type": "toggle", "orientation": "both", "text": "STEER", "x": 0.27, "y": 0.81, "width": 0.19, "height": 0.14, "pedal": False, "reset": False, "xbox": "STEER", "axis": "", "axisX": "", "axisY": ""},
        {"type": "slider", "orientation": "both", "text": "", "x": 0.54, "y": 0.77, "width": 0.17, "height": 0.20, "pedal": False, "reset": False, "xbox": "", "axis": "", "axisX": "", "axisY": ""},
        {"type": "hud_rpm", "orientation": "x", "text": "RPM", "x": 0.25, "y": 0.002, "width": 0.50, "height": 0.026, "pedal": False, "reset": False, "xbox": "", "axis": "", "axisX": "", "axisY": "", "alwaysShow": False},
        {"type": "hud_pod", "orientation": "both", "text": "HUD", "x": 0.405, "y": 0.286, "width": 0.19, "height": 0.068, "pedal": False, "reset": False, "xbox": "", "axis": "", "axisX": "", "axisY": "", "alwaysShow": False},
    ]


def make_default_fighting_items() -> List[Dict]:
    """Zero-overlap 14-control Fighting Pad (Street Fighter 3x3 arcade grid with Y+B & A+B combos — Ref SS/Update 3)."""
    def _btn(text: str, x: float, y: float, w: float, h: float, xbox: str) -> Dict:
        return {"type": "button", "orientation": "both", "text": text, "x": x, "y": y, "width": w, "height": h, "pedal": False, "reset": False, "xbox": xbox, "axis": "", "axisX": "", "axisY": ""}

    return [
        _btn("RT", 0.05, 0.03, 0.13, 0.15, "RT"),
        _btn("Back", 0.26, 0.04, 0.14, 0.10, "BACK"),
        _btn("Start", 0.42, 0.04, 0.14, 0.10, "START"),
        {"type": "slider", "orientation": "both", "text": "", "x": 0.07, "y": 0.30, "width": 0.22, "height": 0.38, "pedal": False, "reset": False, "xbox": "", "axis": "", "axisX": "lx", "axisY": "ly"},
        {"type": "slider", "orientation": "both", "text": "", "x": 0.32, "y": 0.56, "width": 0.17, "height": 0.29, "pedal": False, "reset": False, "xbox": "", "axis": "", "axisX": "rx", "axisY": "ry"},
        _btn("LB", 0.52, 0.22, 0.14, 0.22, "LB"),
        _btn("LT", 0.68, 0.22, 0.14, 0.22, "LT"),
        _btn("RB", 0.84, 0.22, 0.14, 0.22, "RB"),
        _btn("Y+B", 0.52, 0.47, 0.14, 0.22, "Y+B"),
        _btn("Y", 0.68, 0.47, 0.14, 0.22, "Y"),
        _btn("A+B", 0.84, 0.47, 0.14, 0.22, "A+B"),
        _btn("X", 0.52, 0.72, 0.14, 0.22, "X"),
        _btn("A", 0.68, 0.72, 0.14, 0.22, "A"),
        _btn("B", 0.84, 0.72, 0.14, 0.22, "B"),
    ]


def make_default_xbox_items() -> List[Dict]:
    """Zero-overlap 19-control Xbox Controller layout (matches Ref SS/Update 3/xbox.jpeg)."""
    def _btn(text: str, x: float, y: float, w: float, h: float, xbox: str) -> Dict:
        return {"type": "button", "orientation": "both", "text": text, "x": x, "y": y, "width": w, "height": h, "pedal": False, "reset": False, "xbox": xbox, "axis": "", "axisX": "", "axisY": ""}

    return [
        _btn("LT", 0.04, 0.03, 0.16, 0.10, "LT"),
        _btn("LB", 0.23, 0.03, 0.16, 0.10, "LB"),
        _btn("Guide", 0.42, 0.03, 0.16, 0.10, "GUIDE"),
        _btn("RB", 0.61, 0.03, 0.16, 0.10, "RB"),
        _btn("RT", 0.80, 0.03, 0.16, 0.10, "RT"),
        _btn("Back", 0.34, 0.20, 0.14, 0.10, "BACK"),
        _btn("Start", 0.52, 0.20, 0.14, 0.10, "START"),
        _btn("LS", 0.34, 0.33, 0.14, 0.10, "L3"),
        _btn("RS", 0.52, 0.33, 0.14, 0.10, "R3"),
        {"type": "slider", "orientation": "both", "text": "", "x": 0.08, "y": 0.26, "width": 0.20, "height": 0.34, "pedal": False, "reset": False, "xbox": "", "axis": "", "axisX": "lx", "axisY": "ly"},
        _btn("▲", 0.24, 0.62, 0.08, 0.13, "DPAD_UP"),
        _btn("◄", 0.14, 0.76, 0.09, 0.09, "DPAD_LEFT"),
        _btn("►", 0.33, 0.76, 0.09, 0.09, "DPAD_RIGHT"),
        _btn("▼", 0.24, 0.86, 0.08, 0.12, "DPAD_DOWN"),
        {"type": "slider", "orientation": "both", "text": "", "x": 0.47, "y": 0.63, "width": 0.19, "height": 0.32, "pedal": False, "reset": False, "xbox": "", "axis": "", "axisX": "rx", "axisY": "ry"},
        _btn("Y", 0.77, 0.22, 0.11, 0.18, "Y"),
        _btn("X", 0.67, 0.42, 0.11, 0.18, "X"),
        _btn("B", 0.87, 0.42, 0.11, 0.18, "B"),
        _btn("A", 0.77, 0.62, 0.11, 0.18, "A"),
    ]


def make_default_ps5_items() -> List[Dict]:
    """Zero-overlap 20-control PS5 DualSense layout (matches Ref SS/Update 3/ps5.jpeg)."""
    def _btn(text: str, x: float, y: float, w: float, h: float, xbox: str) -> Dict:
        return {"type": "button", "orientation": "both", "text": text, "x": x, "y": y, "width": w, "height": h, "pedal": False, "reset": False, "xbox": xbox, "axis": "", "axisX": "", "axisY": ""}

    return [
        _btn("L2", 0.06, 0.05, 0.14, 0.20, "LT"),
        _btn("L1", 0.22, 0.02, 0.15, 0.14, "LB"),
        _btn("R1", 0.63, 0.02, 0.15, 0.14, "RB"),
        _btn("R2", 0.80, 0.05, 0.14, 0.20, "RT"),
        _btn("L3", 0.23, 0.19, 0.11, 0.16, "L3"),
        _btn("CRT", 0.36, 0.19, 0.09, 0.14, "BACK"),
        _btn("OPT", 0.55, 0.19, 0.09, 0.14, "START"),
        _btn("R3", 0.66, 0.19, 0.11, 0.16, "R3"),
        {"type": "panel", "orientation": "both", "text": "PAD", "x": 0.37, "y": 0.38, "width": 0.26, "height": 0.28, "pedal": False, "reset": False, "xbox": "", "axis": "", "axisX": "", "axisY": ""},
        _btn("PS", 0.45, 0.72, 0.10, 0.18, "GUIDE"),
        _btn("▲", 0.11, 0.33, 0.09, 0.14, "DPAD_UP"),
        _btn("◄", 0.02, 0.48, 0.09, 0.14, "DPAD_LEFT"),
        _btn("►", 0.20, 0.48, 0.09, 0.14, "DPAD_RIGHT"),
        _btn("▼", 0.11, 0.63, 0.09, 0.14, "DPAD_DOWN"),
        _btn("△", 0.80, 0.33, 0.09, 0.14, "Y"),
        _btn("□", 0.71, 0.48, 0.09, 0.14, "X"),
        _btn("○", 0.89, 0.48, 0.09, 0.14, "B"),
        _btn("✕", 0.80, 0.63, 0.09, 0.14, "A"),
        {"type": "slider", "orientation": "both", "text": "", "x": 0.22, "y": 0.69, "width": 0.16, "height": 0.27, "pedal": False, "reset": False, "xbox": "", "axis": "", "axisX": "lx", "axisY": "ly"},
        {"type": "slider", "orientation": "both", "text": "", "x": 0.62, "y": 0.69, "width": 0.16, "height": 0.27, "pedal": False, "reset": False, "xbox": "", "axis": "", "axisX": "rx", "axisY": "ry"},
    ]


@dataclass
class PlayerSlot:
    """Isolated runtime + config state for one virtual Xbox 360 controller slot (P1-P4)."""
    slot_id: int
    conn_mode: str = "usb"
    serial: str = "auto"
    ip: str = "192.168.1."
    local_port: int = 3141
    remote_port: int = 3141
    live_cfg: fp.LiveConfig = field(default_factory=fp.LiveConfig)
    stop_event: threading.Event = field(default_factory=threading.Event)
    return_to_usb_event: threading.Event = field(default_factory=threading.Event)
    on_wifi_fallback: bool = False
    active_serial: str = ""
    worker_thread: Optional[threading.Thread] = None
    status_text: str = "DISCONNECTED"
    status_color: str = MUTED
    last_mode: str = "Idle"
    last_hz: float = 0.0
    last_axes: List[float] = field(default_factory=lambda: [0.0, 0.0, 0.0, 0.0, -1.0, -1.0])
    last_btns: List[bool] = field(default_factory=lambda: [False] * 15)
    last_has_gyro: bool = False
    last_has_steer_sw: bool = False
    last_steer_on: bool = True
    last_tp_text: str = "TP: --"

    def is_running(self) -> bool:
        return self.worker_thread is not None and self.worker_thread.is_alive()


def build_player_slots_from_settings(saved: Dict) -> Dict[int, PlayerSlot]:
    """Load P1-P4 slots from settings.json, auto-migrating legacy single-player top-level keys into P1."""
    raw_players = saved.get("players") if isinstance(saved.get("players"), dict) else {}
    slots: Dict[int, PlayerSlot] = {}
    for sid in (1, 2, 3, 4):
        src = raw_players.get(str(sid))
        if not isinstance(src, dict):
            # Migrate legacy single-player top-level keys into P1
            src = saved if (sid == 1 and not raw_players) else {}
        cfg = fp.LiveConfig(
            steering_mode="accel",  # Gyro steering removed; accelerometer tilt is drift-free.
            controller_type=str(src.get("controller_type", "auto")),
            tp_moves_mouse=bool(src.get("tp_moves_mouse", True)),
            tilt_angle=float(src.get("tilt_angle", saved.get("tilt_angle", 120.0) if sid == 1 else 120.0)),
            rot_angle=float(src.get("rot_angle", saved.get("rot_angle", 90.0) if sid == 1 else 90.0)),
            gamma=float(src.get("gamma", saved.get("gamma", 0.0) if sid == 1 else 0.0)),
            deadzone=float(src.get("deadzone", saved.get("deadzone", 0.02) if sid == 1 else 0.02)),
            invert_x=bool(src.get("invert_x", saved.get("invert_x", True) if sid == 1 else True)),
            invert_y=bool(src.get("invert_y", saved.get("invert_y", False) if sid == 1 else False)),
            lock_steer_y=bool(src.get("lock_steer_y", saved.get("lock_steer_y", True) if sid == 1 else True)),
            swap_sticks=bool(src.get("swap_sticks", saved.get("swap_sticks", False) if sid == 1 else False)),
            rumble_enabled=bool(src.get("rumble_enabled", saved.get("rumble_enabled", True) if sid == 1 else True)),
            rumble_strength=float(src.get("rumble_strength", saved.get("rumble_strength", 1.0) if sid == 1 else 1.0)),
            haptic_upshift=float(src.get("haptic_upshift", saved.get("haptic_upshift", 0.82) if sid == 1 else 0.82)),
            haptic_curb=float(src.get("haptic_curb", saved.get("haptic_curb", 0.51) if sid == 1 else 0.51)),
            haptic_offtrack=float(src.get("haptic_offtrack", saved.get("haptic_offtrack", 0.73) if sid == 1 else 0.73)),
            pointer_calibrated=bool(src.get("pointer_calibrated", False)),
            pointer_yaw_tl=float(src.get("pointer_yaw_tl", 0.40)),
            pointer_yaw_br=float(src.get("pointer_yaw_br", -0.40)),
            pointer_gx_tl=float(src.get("pointer_gx_tl", 0.0)),
            pointer_gy_tl=float(src.get("pointer_gy_tl", 0.30)),
            pointer_gx_br=float(src.get("pointer_gx_br", 0.0)),
            pointer_gy_br=float(src.get("pointer_gy_br", -0.30)),
            pointer_pitch_tl=float(src.get("pointer_pitch_tl", 0.30)),
            pointer_pitch_br=float(src.get("pointer_pitch_br", -0.30)),
            pointer_cal_mode=str(src.get("pointer_cal_mode", "4pt")) if str(src.get("pointer_cal_mode", "4pt")) in ("4pt", "2pt") else "4pt",
            pointer_cal_rays=[
                (float(r[0]), float(r[1]), float(r[2]))
                for r in (src.get("pointer_cal_rays", []) or [])
                if isinstance(r, (list, tuple)) and len(r) == 3
            ],
            pointer_smoothing=float(src.get("pointer_stability", 0.65)),
            laser_enabled=bool(src.get("laser_enabled", saved.get("laser_enabled", True))),
            laser_color=str(src.get("laser_color", saved.get("laser_color", "red"))),
            laser_radius=max(4, min(36, int(src.get("laser_radius", saved.get("laser_radius", 8))))),
            laser_moves_cursor=bool(src.get("laser_moves_cursor", saved.get("laser_moves_cursor", False))),
            transport_mode=str(src.get("transport_mode", saved.get("transport_mode", "udp"))).lower() if str(src.get("transport_mode", saved.get("transport_mode", "udp"))).lower() in ("udp", "tcp") else "udp",
            telemetry_enabled=bool(saved.get("telemetry_enabled", True)),
            telemetry_port=int(saved.get("telemetry_port", 20777)),
            telemetry_haptics=bool(saved.get("telemetry_haptics", True)),
        )
        slots[sid] = PlayerSlot(
            slot_id=sid,
            conn_mode=str(src.get("conn_mode", saved.get("conn_mode", "usb") if sid == 1 else "usb")),
            serial=str(src.get("serial", "auto")),
            ip=str(src.get("ip", saved.get("ip", "192.168.1.") if sid == 1 else "192.168.1.")),
            local_port=int(src.get("local_port", src.get("port", 3140 + sid))),
            remote_port=int(src.get("remote_port", 3141)),
            live_cfg=cfg,
        )
    return slots


def serialize_player_slots(slots: Dict[int, PlayerSlot]) -> Dict[str, Dict]:
    out: Dict[str, Dict] = {}
    for sid in (1, 2, 3, 4):
        sl = slots[sid]
        c = sl.live_cfg
        out[str(sid)] = {
            "conn_mode": sl.conn_mode,
            "serial": sl.serial,
            "ip": sl.ip,
            "local_port": int(sl.local_port),
            "remote_port": int(sl.remote_port),
            "steering_mode": c.steering_mode,
            "controller_type": c.controller_type,
            "tp_moves_mouse": bool(c.tp_moves_mouse),
            "tilt_angle": round(c.tilt_angle, 2),
            "rot_angle": round(c.rot_angle, 2),
            "deadzone": round(c.deadzone, 4),
            "gamma": round(c.gamma, 2),
            "invert_x": bool(c.invert_x),
            "invert_y": bool(c.invert_y),
            "lock_steer_y": bool(c.lock_steer_y),
            "swap_sticks": bool(c.swap_sticks),
            "rumble_enabled": bool(c.rumble_enabled),
            "rumble_strength": round(c.rumble_strength, 3),
            "haptic_upshift": round(c.haptic_upshift, 3),
            "haptic_curb": round(c.haptic_curb, 3),
            "haptic_offtrack": round(c.haptic_offtrack, 3),
            "pointer_calibrated": bool(c.pointer_calibrated),
            "pointer_yaw_tl": round(c.pointer_yaw_tl, 5),
            "pointer_yaw_br": round(c.pointer_yaw_br, 5),
            "pointer_gx_tl": round(c.pointer_gx_tl, 5),
            "pointer_gy_tl": round(c.pointer_gy_tl, 5),
            "pointer_gx_br": round(c.pointer_gx_br, 5),
            "pointer_gy_br": round(c.pointer_gy_br, 5),
            "pointer_pitch_tl": round(c.pointer_pitch_tl, 5),
            "pointer_pitch_br": round(c.pointer_pitch_br, 5),
            "pointer_cal_mode": str(c.pointer_cal_mode),
            "pointer_cal_rays": [[round(v, 6) for v in r] for r in c.pointer_cal_rays],
            "pointer_stability": round(c.pointer_smoothing, 3),
            "laser_enabled": bool(c.laser_enabled),
            "laser_color": str(c.laser_color),
            "laser_radius": int(c.laser_radius),
            "laser_moves_cursor": bool(c.laser_moves_cursor),
            "transport_mode": str(c.transport_mode),
        }
    return out


HUD_TYPE_OPTIONS: List[Tuple[str, str]] = [
    ("RPM Shift Lights (15 LEDs)", "hud_rpm"),
    ("Full Pod (Gear/Speed/DRS/ERS)", "hud_pod"),
    ("Gear Display", "hud_gear"),
    ("Speed + DRS", "hud_speed"),
    ("Formula Dashboard", "hud_f1"),
    ("ERS Battery Bar", "hud_ers"),
]
HUD_LABEL_BY_KEY = {k: lbl for lbl, k in HUD_TYPE_OPTIONS}
HUD_KEY_BY_LABEL = {lbl: k for lbl, k in HUD_TYPE_OPTIONS}


class _ToolTip:
    """Lightweight dark hover tooltip for explaining PC settings without clutter."""

    def __init__(self, widget: tk.Widget, text: str) -> None:
        self.widget = widget
        self.text = text
        self._tip: Optional[tk.Toplevel] = None
        self._after_id: Optional[str] = None
        widget.bind("<Enter>", self._schedule, add="+")
        widget.bind("<Leave>", self._hide, add="+")
        widget.bind("<ButtonPress>", self._hide, add="+")

    def _schedule(self, _e=None) -> None:
        self._cancel()
        self._after_id = self.widget.after(320, self._show)

    def _cancel(self) -> None:
        if self._after_id is not None:
            try:
                self.widget.after_cancel(self._after_id)
            except Exception:
                pass
            self._after_id = None

    def _show(self) -> None:
        if self._tip is not None:
            return
        try:
            x = self.widget.winfo_rootx() + 14
            y = self.widget.winfo_rooty() + self.widget.winfo_height() + 4
        except Exception:
            return
        tw = tk.Toplevel(self.widget)
        tw.wm_overrideredirect(True)
        tw.wm_geometry(f"+{x}+{y}")
        tw.configure(bg="#3f3f46")
        lbl = tk.Label(
            tw,
            text=self.text,
            bg="#141418",
            fg="#e2e8f0",
            font=("Segoe UI", 8),
            justify="left",
            wraplength=300,
            padx=9,
            pady=6,
        )
        lbl.pack(padx=1, pady=1)
        self._tip = tw

    def _hide(self, _e=None) -> None:
        self._cancel()
        if self._tip is not None:
            try:
                self._tip.destroy()
            except Exception:
                pass
            self._tip = None


def add_tip(widget: tk.Widget, text: str) -> tk.Widget:
    _ToolTip(widget, text)
    return widget


LASER_PALETTES: Dict[str, Tuple[str, str, str, str]] = {
    "red":     ("#6e0b14", "#ff1f2d", "#ff8a93", "#e4e4e7"),
    "green":   ("#0a5730", "#00e676", "#99ffd0", "#e4e4e7"),
    "cyan":    ("#08505e", "#00e5ff", "#a3f7ff", "#e4e4e7"),
    "yellow":  ("#635300", "#ffd600", "#fff199", "#e4e4e7"),
    "magenta": ("#5c0a49", "#ff2ea6", "#ff9cd5", "#f8fafc"),
    "white":   ("#52525b", "#e4e4e7", "#ffffff", "#ffffff"),
}
LASER_SWATCHES: List[Tuple[str, str, str]] = [
    ("Red", "red", "#ff1f2d"),
    ("Green", "green", "#00e676"),
    ("Cyan", "cyan", "#00e5ff"),
    ("Yellow", "yellow", "#ffd600"),
    ("Magenta", "magenta", "#ff2ea6"),
    ("White", "white", "#f4f4f5"),
]
LASER_COLOR_LABELS: Dict[str, str] = {lbl: key for lbl, key, _hx in LASER_SWATCHES}
LASER_LABEL_BY_COLOR: Dict[str, str] = {key: lbl for lbl, key, _hx in LASER_SWATCHES}


def _resolve_laser_palette(color: str) -> Tuple[str, str, str, str]:
    c = str(color or "red").strip().lower()
    if c in LASER_PALETTES:
        return LASER_PALETTES[c]
    if re.fullmatch(r"#[0-9a-f]{6}", c):
        return (
            _blend_hex(c, "#000000", 0.58),
            c,
            _blend_hex(c, "#ffffff", 0.55),
            "#f8fafc",
        )
    return LASER_PALETTES["red"]


def _laser_base_hex(color: str) -> str:
    return _resolve_laser_palette(color)[1]


class LaserPointerOverlay:
    """
    Click-through, topmost, no-activate glowing laser dot overlay for Windows.
    Works seamlessly over PowerPoint, Google Slides, PDFs, browsers, and screen share.
    """

    CHROMA = "#010203"

    def __init__(self, master: tk.Tk) -> None:
        self.master = master
        self._win: Optional[tk.Toplevel] = None
        self._canvas: Optional[tk.Canvas] = None
        self._hwnd: int = 0
        self._visible: bool = False
        self._cur_style: Tuple[str, int] = ("", 0)
        self._win_size: int = 64

    def _ensure_window(self, color: str, radius: int) -> None:
        radius = max(4, min(36, int(radius)))
        color_key = str(color or "red").strip().lower()
        win_size = radius * 2 + 8
        if self._win is None or not self._win.winfo_exists():
            win = tk.Toplevel(self.master)
            win.withdraw()
            win.overrideredirect(True)
            win.attributes("-topmost", True)
            win.configure(bg=self.CHROMA)
            try:
                win.attributes("-transparentcolor", self.CHROMA)
            except tk.TclError:
                pass
            cv = tk.Canvas(win, width=win_size, height=win_size, bg=self.CHROMA, highlightthickness=0, bd=0)
            cv.pack()
            win.update_idletasks()
            self._hwnd = 0
            try:
                import ctypes
                from ctypes import wintypes
                user32 = ctypes.windll.user32
                user32.GetParent.argtypes = (wintypes.HWND,)
                user32.GetParent.restype = wintypes.HWND
                user32.GetWindowLongW.argtypes = (wintypes.HWND, ctypes.c_int)
                user32.GetWindowLongW.restype = wintypes.LONG
                user32.SetWindowLongW.argtypes = (wintypes.HWND, ctypes.c_int, wintypes.LONG)
                user32.SetWindowLongW.restype = wintypes.LONG
                user32.SetWindowPos.argtypes = (wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.UINT)
                user32.SetWindowPos.restype = wintypes.BOOL
                hwnd = win.winfo_id()
                parent = user32.GetParent(hwnd)
                self._hwnd = int(parent if parent else hwnd)
                GWL_EXSTYLE = -20
                WS_EX_LAYERED = 0x00080000
                WS_EX_TRANSPARENT = 0x00000020
                WS_EX_TOPMOST = 0x00000008
                WS_EX_TOOLWINDOW = 0x00000080
                WS_EX_NOACTIVATE = 0x08000000
                ex = user32.GetWindowLongW(self._hwnd, GWL_EXSTYLE)
                user32.SetWindowLongW(
                    self._hwnd,
                    GWL_EXSTYLE,
                    ex | WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_TOPMOST | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE,
                )
            except Exception:
                pass
            self._win = win
            self._canvas = cv
            self._cur_style = ("", 0)

        if self._cur_style != (color_key, radius) and self._canvas is not None and self._win is not None:
            self._win_size = win_size
            self._canvas.config(width=win_size, height=win_size)
            self._canvas.delete("all")
            c_outer, c_mid, c_inner, c_core = _resolve_laser_palette(color_key)
            cx = cy = win_size / 2.0
            r_halo = float(radius)
            r_mid = max(2.0, radius * 0.58)
            r_in = max(1.5, radius * 0.36)
            r_core = max(1.2, radius * 0.22)
            # Crisp laser dot: tight outer glow + vibrant ring + bright inner halo + hot white core
            self._canvas.create_oval(cx - r_halo, cy - r_halo, cx + r_halo, cy + r_halo, fill=c_outer, outline=c_mid, width=1)
            self._canvas.create_oval(cx - r_mid, cy - r_mid, cx + r_mid, cy + r_mid, fill=c_mid, outline="")
            self._canvas.create_oval(cx - r_in, cy - r_in, cx + r_in, cy + r_in, fill=c_inner, outline="")
            self._canvas.create_oval(cx - r_core, cy - r_core, cx + r_core, cy + r_core, fill=c_core, outline="")
            self._cur_style = (color_key, radius)

    def show_at_abs(self, abs_x: int, abs_y: int, color: str = "red", radius: int = 8) -> None:
        self._ensure_window(color, radius)
        if self._win is None:
            return
        try:
            import ctypes
            user32 = ctypes.windll.user32
            vx = int(user32.GetSystemMetrics(76))  # SM_XVIRTUALSCREEN
            vy = int(user32.GetSystemMetrics(77))  # SM_YVIRTUALSCREEN
            vw = int(user32.GetSystemMetrics(78))  # SM_CXVIRTUALSCREEN
            vh = int(user32.GetSystemMetrics(79))  # SM_CYVIRTUALSCREEN
            if vw <= 0 or vh <= 0:
                vx, vy = 0, 0
                vw, vh = self.master.winfo_screenwidth(), self.master.winfo_screenheight()
        except Exception:
            vx, vy = 0, 0
            vw, vh = self.master.winfo_screenwidth(), self.master.winfo_screenheight()

        ax = max(0, min(65535, int(abs_x)))
        ay = max(0, min(65535, int(abs_y)))
        px = vx + int((ax / 65535.0) * max(1, vw - 1))
        py = vy + int((ay / 65535.0) * max(1, vh - 1))
        wx = px - self._win_size // 2
        wy = py - self._win_size // 2

        if self._hwnd:
            try:
                import ctypes
                # HWND_TOPMOST=-1, SWP_NOSIZE=0x1 | SWP_NOACTIVATE=0x10 | SWP_SHOWWINDOW=0x40
                ctypes.windll.user32.SetWindowPos(self._hwnd, -1, wx, wy, self._win_size, self._win_size, 0x0010 | 0x0040)
                if not self._visible:
                    self._win.deiconify()
                    self._visible = True
                return
            except Exception:
                pass
        self._win.geometry(f"{self._win_size}x{self._win_size}+{wx}+{wy}")
        if not self._visible:
            self._win.deiconify()
            self._win.lift()
            self._visible = True

    def hide(self) -> None:
        if self._visible and self._win is not None:
            try:
                self._win.withdraw()
            except Exception:
                pass
            self._visible = False

    def destroy(self) -> None:
        if self._win is not None:
            try:
                self._win.destroy()
            except Exception:
                pass
            self._win = None
            self._canvas = None
            self._hwnd = 0
            self._visible = False


class WinSystemTray:
    """
    Zero-dependency native Windows System Tray icon using Shell_NotifyIconW.
    Runs its Win32 message pump on a daemon thread and delivers actions via a
    thread-safe callback (never calls Tkinter directly).
    """

    WM_USER_TRAY = 0x8000 + 20  # WM_APP + 20
    WM_SHOW_EXISTING = 0x8000 + 21  # Single-instance IPC: restore existing window
    WM_LBUTTONUP = 0x0202
    WM_LBUTTONDBLCLK = 0x0203
    WM_RBUTTONUP = 0x0205
    WM_CLOSE = 0x0010
    WM_DESTROY = 0x0002

    NIM_ADD = 0x00000000
    NIM_MODIFY = 0x00000001
    NIM_DELETE = 0x00000002
    NIF_MESSAGE = 0x00000001
    NIF_ICON = 0x00000002
    NIF_TIP = 0x00000004
    NIF_INFO = 0x00000010
    NIIF_INFO = 0x00000001

    IMAGE_ICON = 1
    LR_LOADFROMFILE = 0x0010
    IDI_APPLICATION = 32512

    MF_STRING = 0x0000
    MF_CHECKED = 0x0008
    MF_SEPARATOR = 0x0800
    TPM_RIGHTBUTTON = 0x0002
    TPM_RETURNCMD = 0x0100
    TPM_NONOTIFY = 0x0080

    CMD_OPEN = 1001
    CMD_RECENTER = 1002
    CMD_TOGGLE_LASER = 1003
    CMD_EXIT = 1004

    def __init__(self, icon_path: str, tip: str, on_action, is_laser_on=None) -> None:
        self.icon_path = icon_path
        self.tip = tip[:127]
        self.on_action = on_action
        self.is_laser_on = is_laser_on or (lambda: True)
        self._hwnd = 0
        self._hicon = 0
        self._thread: Optional[threading.Thread] = None
        self._ready = threading.Event()
        self._stopping = False
        self._ok = False

    def start(self) -> bool:
        if os.name != "nt":
            return False
        self._thread = threading.Thread(target=self._run, name="FastrollerTray", daemon=True)
        self._thread.start()
        self._ready.wait(timeout=2.0)
        return self._ok

    def stop(self) -> None:
        self._stopping = True
        if self._hwnd:
            try:
                import ctypes
                from ctypes import wintypes
                user32 = ctypes.windll.user32
                user32.PostMessageW.argtypes = (wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
                user32.PostMessageW(self._hwnd, self.WM_CLOSE, 0, 0)
            except Exception:
                pass
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=1.5)

    def show_balloon(self, title: str, message: str) -> None:
        if not self._hwnd or os.name != "nt":
            return
        try:
            import ctypes
            shell32 = ctypes.windll.shell32
            nid = self._make_nid()
            nid.uFlags = self.NIF_INFO
            nid.szInfoTitle = title[:63]
            nid.szInfo = message[:255]
            nid.dwInfoFlags = self.NIIF_INFO
            shell32.Shell_NotifyIconW(self.NIM_MODIFY, ctypes.byref(nid))
        except Exception:
            pass

    def _make_nid(self):
        import ctypes
        from ctypes import wintypes

        class _GUID(ctypes.Structure):
            _fields_ = [
                ("Data1", wintypes.DWORD),
                ("Data2", wintypes.WORD),
                ("Data3", wintypes.WORD),
                ("Data4", ctypes.c_ubyte * 8),
            ]

        class _NOTIFYICONDATAW(ctypes.Structure):
            _fields_ = [
                ("cbSize", wintypes.DWORD),
                ("hWnd", wintypes.HWND),
                ("uID", wintypes.UINT),
                ("uFlags", wintypes.UINT),
                ("uCallbackMessage", wintypes.UINT),
                ("hIcon", wintypes.HICON),
                ("szTip", wintypes.WCHAR * 128),
                ("dwState", wintypes.DWORD),
                ("dwStateMask", wintypes.DWORD),
                ("szInfo", wintypes.WCHAR * 256),
                ("uTimeoutOrVersion", wintypes.UINT),
                ("szInfoTitle", wintypes.WCHAR * 64),
                ("dwInfoFlags", wintypes.DWORD),
                ("guidItem", _GUID),
                ("hBalloonIcon", wintypes.HICON),
            ]

        nid = _NOTIFYICONDATAW()
        nid.cbSize = ctypes.sizeof(_NOTIFYICONDATAW)
        nid.hWnd = self._hwnd
        nid.uID = 1
        return nid

    def _add_icon(self) -> bool:
        import ctypes
        shell32 = ctypes.windll.shell32
        nid = self._make_nid()
        nid.uFlags = self.NIF_MESSAGE | self.NIF_ICON | self.NIF_TIP
        nid.uCallbackMessage = self.WM_USER_TRAY
        nid.hIcon = self._hicon
        nid.szTip = self.tip
        return bool(shell32.Shell_NotifyIconW(self.NIM_ADD, ctypes.byref(nid)))

    def _delete_icon(self) -> None:
        if not self._hwnd:
            return
        try:
            import ctypes
            shell32 = ctypes.windll.shell32
            nid = self._make_nid()
            shell32.Shell_NotifyIconW(self.NIM_DELETE, ctypes.byref(nid))
        except Exception:
            pass

    def _show_menu(self) -> None:
        import ctypes
        from ctypes import wintypes
        user32 = ctypes.windll.user32
        hmenu = user32.CreatePopupMenu()
        if not hmenu:
            return
        try:
            user32.AppendMenuW(hmenu, self.MF_STRING, self.CMD_OPEN, "Open Fastroller")
            user32.SetMenuDefaultItem(hmenu, self.CMD_OPEN, 0)
            user32.AppendMenuW(hmenu, self.MF_STRING, self.CMD_RECENTER, "Re-center Pointer / Wheel")
            laser_flags = self.MF_STRING | (self.MF_CHECKED if self.is_laser_on() else 0)
            user32.AppendMenuW(hmenu, laser_flags, self.CMD_TOGGLE_LASER, "Slideshow Laser")
            user32.AppendMenuW(hmenu, self.MF_SEPARATOR, 0, None)
            user32.AppendMenuW(hmenu, self.MF_STRING, self.CMD_EXIT, "Exit Fastroller")

            pt = wintypes.POINT()
            user32.GetCursorPos(ctypes.byref(pt))
            user32.SetForegroundWindow(self._hwnd)
            cmd = user32.TrackPopupMenuEx(
                hmenu,
                self.TPM_RIGHTBUTTON | self.TPM_RETURNCMD | self.TPM_NONOTIFY,
                pt.x,
                pt.y,
                self._hwnd,
                None,
            )
            user32.PostMessageW(self._hwnd, 0, 0, 0)
            if cmd == self.CMD_OPEN:
                self.on_action("show")
            elif cmd == self.CMD_RECENTER:
                self.on_action("recenter")
            elif cmd == self.CMD_TOGGLE_LASER:
                self.on_action("toggle_laser")
            elif cmd == self.CMD_EXIT:
                self.on_action("exit")
        finally:
            user32.DestroyMenu(hmenu)

    def _run(self) -> None:
        import ctypes
        from ctypes import wintypes

        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        shell32 = ctypes.windll.shell32

        LRESULT = ctypes.c_ssize_t
        WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)

        user32.DefWindowProcW.argtypes = (wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
        user32.DefWindowProcW.restype = LRESULT
        kernel32.GetModuleHandleW.argtypes = (wintypes.LPCWSTR,)
        kernel32.GetModuleHandleW.restype = wintypes.HMODULE
        user32.RegisterClassW.restype = wintypes.ATOM
        user32.CreateWindowExW.argtypes = (
            wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
            ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
            wintypes.HWND, wintypes.HMENU, wintypes.HINSTANCE, wintypes.LPVOID,
        )
        user32.CreateWindowExW.restype = wintypes.HWND
        user32.LoadImageW.argtypes = (wintypes.HINSTANCE, wintypes.LPCWSTR, wintypes.UINT, ctypes.c_int, ctypes.c_int, wintypes.UINT)
        user32.LoadImageW.restype = wintypes.HANDLE
        user32.LoadIconW.argtypes = (wintypes.HINSTANCE, ctypes.c_void_p)
        user32.LoadIconW.restype = wintypes.HICON
        user32.DestroyIcon.argtypes = (wintypes.HICON,)
        user32.CreatePopupMenu.restype = wintypes.HMENU
        user32.AppendMenuW.argtypes = (wintypes.HMENU, wintypes.UINT, ctypes.c_size_t, wintypes.LPCWSTR)
        user32.SetMenuDefaultItem.argtypes = (wintypes.HMENU, wintypes.UINT, wintypes.UINT)
        user32.TrackPopupMenuEx.argtypes = (wintypes.HMENU, wintypes.UINT, ctypes.c_int, ctypes.c_int, wintypes.HWND, ctypes.c_void_p)
        user32.TrackPopupMenuEx.restype = wintypes.UINT
        user32.DestroyMenu.argtypes = (wintypes.HMENU,)
        user32.SetForegroundWindow.argtypes = (wintypes.HWND,)
        user32.PostMessageW.argtypes = (wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
        user32.DestroyWindow.argtypes = (wintypes.HWND,)
        user32.RegisterWindowMessageW.argtypes = (wintypes.LPCWSTR,)
        user32.RegisterWindowMessageW.restype = wintypes.UINT
        shell32.Shell_NotifyIconW.argtypes = (wintypes.DWORD, ctypes.c_void_p)
        shell32.Shell_NotifyIconW.restype = wintypes.BOOL

        wm_taskbar_created = user32.RegisterWindowMessageW("TaskbarCreated")

        class _WNDCLASSW(ctypes.Structure):
            _fields_ = [
                ("style", wintypes.UINT),
                ("lpfnWndProc", WNDPROC),
                ("cbClsExtra", ctypes.c_int),
                ("cbWndExtra", ctypes.c_int),
                ("hInstance", wintypes.HINSTANCE),
                ("hIcon", wintypes.HICON),
                ("hCursor", wintypes.HANDLE),
                ("hbrBackground", wintypes.HBRUSH),
                ("lpszMenuName", wintypes.LPCWSTR),
                ("lpszClassName", wintypes.LPCWSTR),
            ]

        def wnd_proc(hwnd, msg, wparam, lparam):
            if msg == self.WM_USER_TRAY:
                ev = lparam & 0xFFFF
                if ev in (self.WM_LBUTTONUP, self.WM_LBUTTONDBLCLK):
                    self.on_action("show")
                elif ev == self.WM_RBUTTONUP:
                    self._show_menu()
                return 0
            if wm_taskbar_created and msg == wm_taskbar_created:
                self._add_icon()
                return 0
            if msg == self.WM_SHOW_EXISTING:
                self.on_action("show")
                return 0
            if msg == self.WM_CLOSE:
                self._delete_icon()
                user32.DestroyWindow(hwnd)
                return 0
            if msg == self.WM_DESTROY:
                user32.PostQuitMessage(0)
                return 0
            return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

        self._wnd_proc_ref = WNDPROC(wnd_proc)
        hinst = kernel32.GetModuleHandleW(None)
        cls_name = f"FastrollerTrayWnd_{os.getpid()}_{id(self)}"
        wc = _WNDCLASSW()
        wc.lpfnWndProc = self._wnd_proc_ref
        wc.hInstance = hinst
        wc.lpszClassName = cls_name
        user32.RegisterClassW(ctypes.byref(wc))

        hwnd = user32.CreateWindowExW(0, cls_name, "FastrollerPC_TrayIPC", 0, 0, 0, 0, 0, None, None, hinst, None)
        if not hwnd:
            self._ready.set()
            return
        self._hwnd = int(hwnd)

        hicon = 0
        if self.icon_path and os.path.isfile(self.icon_path):
            hicon = user32.LoadImageW(None, self.icon_path, self.IMAGE_ICON, 16, 16, self.LR_LOADFROMFILE)
        if not hicon:
            hicon = user32.LoadIconW(None, ctypes.c_void_p(self.IDI_APPLICATION))
        self._hicon = hicon

        self._ok = self._add_icon()
        self._ready.set()
        if not self._ok:
            user32.DestroyWindow(hwnd)
            return

        msg = wintypes.MSG()
        while not self._stopping and user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))
        self._delete_icon()
        if self._hicon and self.icon_path and os.path.isfile(self.icon_path):
            try:
                user32.DestroyIcon(self._hicon)
            except Exception:
                pass
        self._hwnd = 0


def apply_tether_priority(ip,automatic):
    """Only change the IPv4 adapter whose USB gateway matches this phone."""
    import ipaddress,base64
    ip=ipaddress.IPv4Address(ip)
    if not ip.is_private or ip.is_loopback or ip.is_unspecified:
        raise ValueError("Invalid tether IP")
    system=os.path.join(os.environ["SystemRoot"],"System32","WindowsPowerShell","v1.0","powershell.exe")
    select = """
$ErrorActionPreference='Stop'
$matchesUsb = @(Get-NetIPConfiguration | Where-Object {
    $_.InterfaceDescription -match 'RNDIS|Remote NDIS|USB.*(NCM|Tether)|Mobile.*Remote' -and
    $_.IPv4DefaultGateway.NextHop -contains 'PHONE_IP'
})
if($matchesUsb.Count -ne 1){exit 2}
$idx = $matchesUsb[0].InterfaceIndex
""".replace("PHONE_IP",str(ip))
    change = "-AutomaticMetric Enabled" if automatic else "-AutomaticMetric Disabled -InterfaceMetric 500"
    verify = "$net.AutomaticMetric -eq 'Enabled'" if automatic else "$net.InterfaceMetric -eq 500"
    command = select + f"""
Set-NetIPInterface -InterfaceIndex $idx -AddressFamily IPv4 {change} -PolicyStore PersistentStore -ErrorAction Stop
Set-NetIPInterface -InterfaceIndex $idx -AddressFamily IPv4 {change} -PolicyStore ActiveStore -ErrorAction Stop
$net=Get-NetIPInterface -InterfaceIndex $idx -AddressFamily IPv4
if(!({verify})){{exit 3}}
"""
    encoded = base64.b64encode(command.encode("utf-16le")).decode("ascii")
    wrapper = select + """
$p=Start-Process -FilePath "$PSHOME\\powershell.exe" -Verb RunAs -WindowStyle Hidden -Wait -PassThru -ArgumentList '-NoProfile','-NonInteractive','-EncodedCommand','PAYLOAD'
exit $p.ExitCode
""".replace("PAYLOAD",encoded)
    result = subprocess.run([system,"-NoProfile","-NonInteractive","-Command",wrapper],
                            timeout=90,creationflags=subprocess.CREATE_NO_WINDOW,capture_output=True)
    if result.returncode:
        raise ValueError("No unique matching USB adapter." if result.returncode==2 else "Windows declined or could not apply the priority.")


class FastrollerGUI(tk.Tk):
    def __init__(self, start_in_tray: bool = False) -> None:
        super().__init__()
        self.title("Fastroller PC — Low-Latency Controller & Layout Maker")
        sw = max(800, self.winfo_screenwidth())
        sh = max(600, self.winfo_screenheight())
        win_w = min(1160, max(860, sw - 40))
        win_h = min(740, max(560, sh - 72))
        self.geometry(f"{win_w}x{win_h}")
        self.minsize(860, 540)
        self.configure(bg=BG)

        # Apply Fastroller icon globally (window titlebar + taskbar)
        try:
            if os.path.isfile(ICON_ICO_PATH):
                self.iconbitmap(default=ICON_ICO_PATH)
        except Exception:
            pass
        try:
            if os.path.isfile(ICON_PNG_PATH):
                self._icon_img = tk.PhotoImage(file=ICON_PNG_PATH)
                self.iconphoto(True, self._icon_img)
        except Exception:
            pass

        self.adb_path = fp.find_adb(None)
        self._saved = self._load_settings()
        try:
            fp.Dashboard.configure(self._saved.get("dashboard"))
        except (TypeError,ValueError):
            pass
        self.players: Dict[int, PlayerSlot] = build_player_slots_from_settings(self._saved)
        self.active_slot_id: int = 1
        self.live_cfg = self.players[1].live_cfg
        self.telemetry_listener = fp.F1TelemetryListener(self.live_cfg.telemetry_port)
        if self.live_cfg.telemetry_enabled:
            self.telemetry_listener.start()
        self._save_job: Optional[str] = None
        self._ui_ready = False
        self._closing = False

        # Thread-safe snapshot lock shared across all P1-P4 slots (unused slots stay completely idle)
        self._state_lock = threading.Lock()
        self._player_btn_widgets: Dict[int, tk.Button] = {}
        self._usb_phone_display_to_serial: Dict[str, str] = {"Auto (First USB Phone)": "auto"}

        # Layout maker state
        self.lm_grid_x = tk.IntVar(value=6)
        self.lm_grid_y = tk.IntVar(value=4)
        self.lm_name = tk.StringVar(value="Racing Wheel (Pedals + Gyro)")
        self.lm_folder_filter = tk.StringVar(value="[All Folders]")
        self.lm_mode = tk.StringVar(value="joystick")
        self.lm_steering = tk.StringVar(value="accel")
        self.lm_landscape = tk.BooleanVar(value=True)
        self.lm_vol_up = tk.StringVar(value="")
        self.lm_vol_down = tk.StringVar(value="")
        self.lm_tool = tk.StringVar(value="button:both:0")
        self.lm_items: List[Dict] = make_default_racing_items()
        self._lm_drag_item: Optional[Dict] = None
        self._lm_drag_off = (0.0, 0.0)
        self._lm_current_file: Optional[str] = None
        self._lm_current_folder: str = ""
        self._lm_phone_var = tk.StringVar(value="default")
        self._lm_phone_display_var = tk.StringVar(value="Default (PC Offline)")
        self._lm_phone_display_to_id: Dict[str, str] = {"Default (PC Offline)": "default"}
        self._phone_names: Dict[str, str] = {
            str(k): str(v).strip()
            for k, v in dict(self._saved.get("phone_names", {})).items()
            if str(v).strip()
        }
        self._lm_phone_files: List[str] = []
        self._lm_entry_meta: List[Tuple[str, object]] = []
        self._lm_tool_btns: Dict[str, Tuple[tk.Button, bool]] = {}
        self._known_adb_serials: List[str] = []
        self._adb_connected_map: Dict[str, str] = {}
        self._syncing_serials = set()
        self._last_sync_ts: Dict[str, float] = {}
        self._phone_list_dirty = False
        self._save_needed = False
        self._tel_connected_since: Optional[float] = None
        self._tel_guide_shown = False
        os.makedirs(LAYOUTS_ROOT, exist_ok=True)
        os.makedirs(os.path.join(LAYOUTS_ROOT, "default"), exist_ok=True)

        self._aa_sprites: Dict[tuple, tk.PhotoImage] = {}
        saved_theme = str(self._saved.get("theme", "soft_dark") or "soft_dark")
        if saved_theme not in THEMES:
            saved_theme = "soft_dark"
        self._theme_id = saved_theme
        self._set_theme_globals(saved_theme)
        self.var_theme_label = tk.StringVar(value=THEMES[saved_theme]["label"])
        self._configure_styles()
        self.iphone = WebApp(self, LAYOUTS_ROOT)
        self.speaker = Speaker(self)
        self.power_controls = PowerControls(self)
        self._build_ui()
        self._install_hover_polish(self)
        self._ui_ready = True
        self.protocol("WM_DELETE_WINDOW", self._on_close)

        # Bring window clearly to front on launch
        self.lift()
        self.attributes("-topmost", True)
        self.after(250, lambda: self.attributes("-topmost", False))
        self.focus_force()

        self._adb_status_text = "USB ADB: checking..."
        self._adb_status_color = MUTED
        self._adb_thread = threading.Thread(target=self._adb_poll_loop, daemon=True)
        self._adb_thread.start()

        self._laser_overlay = LaserPointerOverlay(self)
        self._laser_preview_until: float = 0.0
        self._in_tray = False
        self._tray_hint_shown = False
        self._tray_queue: "queue.SimpleQueue[str]" = queue.SimpleQueue()
        self._tray = WinSystemTray(
            icon_path=ICON_ICO_PATH,
            tip="Fastroller PC — Running in background",
            on_action=self._tray_queue.put,
            is_laser_on=lambda: bool(self.live_cfg.laser_enabled),
        )
        self._tray_ok = self._tray.start()
        self._update_queue: "queue.SimpleQueue[tuple]" = queue.SimpleQueue()
        self._update_busy = False
        if start_in_tray and self._tray_ok:
            self._hide_to_tray(show_balloon=False)
        self.after(33, self._ui_tick)
        self.after(60, self._laser_tick)
        if bool(self._saved.get("auto_update", True)):
            self.after(2500, lambda: self._check_for_updates(manual=False))

    def _set_theme_globals(self, theme_id: str) -> Dict[str, str]:
        global _ACTIVE_THEME_ID, _THEME, BG, PANEL, CARD, BORDER, FG, MUTED, ACCENT, ACCENT_HOVER
        tid = theme_id if theme_id in THEMES else "soft_dark"
        t = dict(THEMES[tid])
        _ACTIVE_THEME_ID = tid
        _THEME = t
        BG = t["bg"]
        PANEL = t["panel"]
        CARD = t["card"]
        BORDER = t["border"]
        FG = t["fg"]
        MUTED = t["muted"]
        ACCENT = t["accent"]
        ACCENT_HOVER = t["accent_hover"]
        return t

    def _apply_theme(self, theme_id: str, save: bool = True) -> None:
        tid = theme_id if theme_id in THEMES else "soft_dark"
        old = dict(_THEME)
        new = self._set_theme_globals(tid)
        self._theme_id = tid
        if hasattr(self, "var_theme_label"):
            self.var_theme_label.set(new["label"])
        self._aa_sprites.clear()
        self.configure(bg=BG)
        self._configure_styles()

        # Build exact color remap table (leaves semantic green/red/amber/teal/purple untouched!)
        cmap: Dict[str, str] = {}
        for k in ("bg", "panel", "card", "border", "border_hover", "fg", "muted",
                  "accent", "accent_hover", "on_accent", "canvas", "bar_bg", "bar_rim"):
            cmap[old[k].lower()] = new[k]
        # Catch common neutral shades hardcoded on a few labels
        if old.get("is_light") == "0":
            for extra in ("#d4d4d8", "#cbd5e1", "#e4e4e7"):
                cmap.setdefault(extra, new["fg"])
            for extra in ("#94a3b8", "#91919c"):
                cmap.setdefault(extra, new["muted"])
        else:
            cmap.setdefault("#18181b", new["fg"])
            cmap.setdefault("#5c5c66", new["muted"])

        def remap_color(val: object) -> Optional[str]:
            if not isinstance(val, str):
                return None
            return cmap.get(val.strip().lower())

        def recolor_tree(w: tk.Widget) -> None:
            for opt in ("bg", "fg", "highlightbackground", "highlightcolor",
                        "selectcolor", "activebackground", "activeforeground",
                        "insertbackground", "troughcolor"):
                try:
                    cur = str(w.cget(opt))
                except Exception:
                    continue
                nxt = remap_color(cur)
                if nxt and nxt.lower() != cur.lower():
                    try:
                        w.config(**{opt: nxt})
                    except Exception:
                        pass
            if isinstance(w, tk.Button) and hasattr(w, "_hover_base"):
                hb = remap_color(getattr(w, "_hover_base", ""))
                if hb:
                    w._hover_base = hb  # type: ignore[attr-defined]
            for child in w.winfo_children():
                recolor_tree(child)

        recolor_tree(self)
        if hasattr(self, "viz_canvas"):
            self.viz_canvas.config(bg=new["canvas"])
        if hasattr(self, "lbl_brand"):
            self.lbl_brand.config(bg=BG, fg=FG)
        if hasattr(self, "btn_check_upd"):
            self.btn_check_upd.config(bg=PANEL, fg=FG)
            self.btn_check_upd._hover_base = PANEL  # type: ignore[attr-defined]
        if hasattr(self, "lbl_version"):
            self.lbl_version.config(bg=BG, fg=MUTED)
        if hasattr(self, "_sidebar_refresh"):
            self._sidebar_refresh()
        self._update_player_bar()
        if hasattr(self, "_lm_tool_btns") and self._lm_tool_btns:
            self._lm_refresh_tool_buttons()
        if hasattr(self, "_comm_rows") and self._comm_rows and hasattr(self, "comm_inner"):
            try:
                self._comm_render_cards()
            except Exception:
                pass
        if hasattr(self, "lm_canvas"):
            try:
                self._lm_redraw()
            except Exception:
                pass
        if save:
            self._schedule_save()

    def _on_theme_selected(self, _e=None) -> None:
        lbl = self.var_theme_label.get()
        tid = THEME_LABEL_TO_ID.get(lbl, "soft_dark")
        if tid != self._theme_id:
            self._apply_theme(tid, save=True)

    def _configure_styles(self) -> None:
        style = ttk.Style(self)
        style.theme_use("clam")
        on_acc = _THEME.get("on_accent", FG)
        style.configure(".", background=BG, foreground=FG, font=("Segoe UI", 10))
        style.configure("TFrame", background=BG)
        style.configure("Panel.TFrame", background=PANEL)
        style.configure("TNotebook", background=BG, borderwidth=0, tabmargins=(4, 6, 4, 0))
        style.configure(
            "TNotebook.Tab",
            background=PANEL,
            foreground=MUTED,
            padding=(16, 6),
            font=("Segoe UI", 10, "bold"),
            borderwidth=0,
            focuscolor=PANEL,
        )
        style.map(
            "TNotebook.Tab",
            background=[("selected", ACCENT), ("active", CARD)],
            foreground=[("selected", on_acc), ("active", FG)],
            padding=[("selected", (18, 10))],
            expand=[("selected", (2, 4, 2, 0))],
            focuscolor=[("selected", ACCENT)],
        )
        style.configure("TLabel", background=PANEL, foreground=FG)
        style.configure("Muted.TLabel", background=PANEL, foreground=MUTED, font=("Segoe UI", 9))
        style.configure("Header.TLabel", background=BG, foreground=FG, font=("Segoe UI", 15, "bold"))
        style.configure("TCheckbutton", background=PANEL, foreground=FG)
        style.configure("TRadiobutton", background=PANEL, foreground=FG)
        style.configure(
            "Dark.TCombobox",
            fieldbackground=BG,
            background=CARD,
            foreground=FG,
            arrowcolor=FG,
            bordercolor=BORDER,
            selectbackground=ACCENT,
            selectforeground=on_acc,
        )
        style.map(
            "Dark.TCombobox",
            fieldbackground=[("readonly", BG)],
            foreground=[("readonly", FG)],
            background=[("readonly", CARD)],
        )
        border_hover = _THEME.get("border_hover", BORDER)
        for sb_style in ("Vertical.TScrollbar", "Horizontal.TScrollbar"):
            style.configure(
                sb_style,
                background=BORDER,
                troughcolor=PANEL,
                bordercolor=PANEL,
                lightcolor=BORDER,
                darkcolor=BORDER,
                arrowcolor=MUTED,
                gripcount=0,
                relief="flat",
                arrowsize=11,
                width=10,
            )
            style.map(
                sb_style,
                background=[("pressed", ACCENT_HOVER), ("active", border_hover)],
                arrowcolor=[("pressed", FG), ("active", FG)],
            )
        self.option_add("*TCombobox*Listbox.background", BG)
        self.option_add("*TCombobox*Listbox.foreground", FG)
        self.option_add("*TCombobox*Listbox.selectBackground", ACCENT)
        self.option_add("*TCombobox*Listbox.selectForeground", on_acc)

    def _build_ui(self) -> None:
        # Keep the native window free to track the mouse. Reflow the widget
        # tree once the size settles, skipping intermediate drag positions.
        surface = tk.Frame(self, bg=BG)
        pending = None
        size = None

        def fit_surface():
            nonlocal pending
            pending = None
            surface.place(x=0, y=0, width=self.winfo_width(), height=self.winfo_height())

        def on_resize(event):
            nonlocal pending, size
            new_size = (event.width, event.height)
            if new_size == size or min(new_size) <= 1:
                return
            initial = size is None
            size = new_size
            if pending is not None:
                self.after_cancel(pending)
            if initial:
                fit_surface()
            else:
                pending = self.after(90, fit_surface)

        # A normal root binding also receives every child Configure event.
        self.bindtags(("FastrollerWindow", *self.bindtags()))
        self.bind_class("FastrollerWindow", "<Configure>", on_resize)

        # Top banner
        top = tk.Frame(surface, bg=BG, padx=16, pady=10)
        top.pack(fill="x")
        self.lbl_brand = tk.Label(top, text="FASTROLLER", bg=BG, fg=FG, font=("Segoe UI", 16, "bold"))
        self.lbl_brand.pack(side="left")
        tk.Label(top, text="  ViGEmBus Receiver", bg=BG, fg=MUTED, font=("Segoe UI", 9)).pack(side="left", pady=(4, 0))
        self.lbl_status_pill = tk.Label(top, text="DISCONNECTED", bg=PANEL, fg=MUTED, font=("Segoe UI", 9, "bold"), padx=12, pady=4)
        self.lbl_status_pill.pack(side="right")
        btn_tray = tk.Button(top, text="Hide to Tray", bg=PANEL, fg=FG, relief="flat", font=("Segoe UI", 9), padx=9, pady=3, cursor="hand2", command=lambda: self._hide_to_tray(show_balloon=True))
        btn_tray.pack(side="right", padx=(0, 6))
        add_tip(btn_tray, "Hides Fastroller to the Windows System Tray. Controllers, F1 25 telemetry, rumble, and Slideshow Laser keep running in the background!")
        self.var_min_to_tray = tk.BooleanVar(value=bool(self._saved.get("minimize_to_tray", True)))
        cb_tray = tk.Checkbutton(top, text="Run in background", variable=self.var_min_to_tray, command=self._schedule_save, bg=BG, fg=MUTED, selectcolor=PANEL, activebackground=BG, activeforeground=FG, font=("Segoe UI", 9))
        cb_tray.pack(side="right", padx=(0, 8))
        add_tip(cb_tray, "When ON, clicking X hides Fastroller to the system tray instead of exiting. Right-click the tray icon -> Exit Fastroller to quit.")
        self.lbl_version = tk.Label(top, text=f"v{APP_VERSION}", bg=BG, fg=MUTED, font=("Segoe UI", 8))
        self.lbl_version.pack(side="right", padx=(0, 8), pady=(1, 0))
        self.btn_check_upd = tk.Button(top, text="Updates", bg=PANEL, fg=FG, relief="flat", font=("Segoe UI", 9), padx=9, pady=3, cursor="hand2", command=lambda: self._check_for_updates(manual=True))
        self.btn_check_upd.pack(side="right", padx=(0, 4))
        add_tip(self.btn_check_upd, f"Check GitHub Releases for updates (current: v{APP_VERSION}).")
        self.var_auto_update = tk.BooleanVar(value=bool(self._saved.get("auto_update", True)))
        cb_upd = tk.Checkbutton(top, text="Auto-update", variable=self.var_auto_update, command=self._schedule_save, bg=BG, fg=MUTED, selectcolor=PANEL, activebackground=BG, activeforeground=FG, font=("Segoe UI", 9))
        cb_upd.pack(side="right", padx=(0, 6))
        add_tip(cb_upd, "Automatically checks GitHub Releases on launch, downloads & verifies SHA-256, and prompts to install & restart. Turn OFF to stay 100% offline.")
        self.theme_combo = ttk.Combobox(top, textvariable=self.var_theme_label, values=THEME_LABELS, state="readonly", width=13, style="Dark.TCombobox")
        self.theme_combo.pack(side="right", padx=(0, 8))
        self.theme_combo.bind("<<ComboboxSelected>>", self._on_theme_selected)
        add_tip(self.theme_combo, "Switch Fastroller PC color theme instantly (saved automatically). Same 6 themes are available on Android Settings → Theme!")
        tk.Label(top, text="Theme:", bg=BG, fg=MUTED, font=("Segoe UI", 9)).pack(side="right", padx=(0, 4))

        # Permanent sidebar and a viewport sized independently of page requests.
        body_shell = tk.Frame(surface, bg=BG)
        body_shell.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        self._sidebar = tk.Frame(body_shell, bg=PANEL, width=186, highlightbackground=BORDER, highlightthickness=1)
        self._sidebar.pack(side="left", fill="y", padx=(0, 10))
        self._sidebar.pack_propagate(False)

        self._content_host = tk.Frame(body_shell, bg=BG)
        self._content_host.pack(side="left", fill="both", expand=True)

        class _SidebarNotebookShim:
            def __init__(self, app_ref: "FastrollerGUI") -> None:
                self._app = app_ref

            def select(self) -> str:
                return str(self._app._active_page)

            def nametowidget(self, name: object) -> tk.Widget:
                for p in self._app._nav_pages:
                    if str(p) == str(name):
                        return p
                return self._app._active_page

        self.notebook = _SidebarNotebookShim(self)  # type: ignore[assignment]

        tab_connection = tk.Frame(self._content_host, bg=BG)
        tab_ctrl = tk.Frame(self._content_host, bg=BG)
        tab_slide = tk.Frame(self._content_host, bg=BG)
        self._tab_speaker = tk.Frame(self._content_host, bg=BG)
        tab_mic = tk.Frame(self._content_host, bg=BG)
        tab_cam = tk.Frame(self._content_host, bg=BG)
        tab_layout = tk.Frame(self._content_host, bg=BG)
        tab_community = tk.Frame(self._content_host, bg=BG)
        tab_help = tk.Frame(self._content_host, bg=BG)
        self._tab_connection = tab_connection
        self._tab_slide = tab_slide
        self._tab_cam = tab_cam
        self._tab_layout = tab_layout
        self._tab_community = tab_community
        self._nav_pages: List[tk.Frame] = [
            tab_connection, tab_ctrl, tab_slide, tab_mic, tab_cam, tab_layout, tab_community, tab_help, self._tab_speaker
        ]
        self._active_page: tk.Frame = tab_connection
        self._sidebar_rows: Dict[tk.Frame, Tuple[tk.Frame, tk.Frame, tk.Label]] = {}
        self._sidebar_headers: List[tk.Label] = []
        self._sidebar_dividers: List[tk.Frame] = []

        self._community_loaded_once = False
        self._community = cc.CommunityClient()
        self._mic_rx = fmic.MicReceiver()
        self._mic_dev_map: Dict[str, int] = {}
        self._cam_rx = fcam.CamReceiver()
        self._cam_rx.want_preview = False
        self._cam_rx.start_snap_server()
        self._cam_pv_seq = -1
        self._cam_photo: Optional[tk.PhotoImage] = None
        self._cam_poll_job: Optional[str] = None
        self._cam_uc_installed = False
        self._player_btn_lists: Dict[int, List[tk.Button]] = {1: [], 2: [], 3: [], 4: []}
        self._lbl_active_players_list: List[tk.Label] = []
        self._qr_queue: "queue.Queue[Tuple[str, int]]" = queue.Queue()
        exe_dir = os.path.dirname(os.path.abspath(sys.executable)) if getattr(sys, "frozen", False) else os.path.dirname(os.path.abspath(__file__))
        self._qr_server = fqr.QRPairingServer(
            port=3146,
            apk_paths=(
                os.path.join(exe_dir, "Fastroller.apk"),
                os.path.join(os.path.dirname(exe_dir), "Fastroller.apk"),
                r"c:\Users\hirth\Downloads\DroidPad\Fastroller.apk",
            ),
            on_paired=lambda ip_addr, slot_id: self._qr_queue.put((ip_addr, slot_id)),
        )
        self._qr_server.power = self.power_controls.local_power
        self._qr_server.start()

        # Top standalone global Connection item (separate from PLAY)
        conn_row = tk.Frame(self._sidebar, bg=PANEL, cursor="hand2", height=38)
        conn_row.pack(fill="x", padx=6, pady=(12, 6))
        conn_row.pack_propagate(False)
        conn_bar = tk.Frame(conn_row, bg=PANEL, width=3)
        conn_bar.pack(side="left", fill="y", pady=6)
        conn_lbl = tk.Label(conn_row, text="Connection", bg=PANEL, fg=MUTED, font=("Segoe UI", 10), anchor="w", padx=10, cursor="hand2")
        conn_lbl.pack(side="left", fill="both", expand=True)
        self._sidebar_rows[tab_connection] = (conn_row, conn_bar, conn_lbl)

        def _bind_row(p: tk.Frame, r: tk.Frame, b: tk.Frame, l: tk.Label) -> None:
            def _click(_e=None) -> None:
                self._select_page(p)

            def _enter(_e=None) -> None:
                if self._active_page is not p:
                    r.config(bg=CARD)
                    l.config(bg=CARD, fg=FG)
                    b.config(bg=CARD)

            def _leave(_e=None) -> None:
                if self._active_page is not p:
                    r.config(bg=PANEL)
                    l.config(bg=PANEL, fg=MUTED)
                    b.config(bg=PANEL)

            for w in (r, b, l):
                w.bind("<Button-1>", _click)
                w.bind("<Enter>", _enter)
                w.bind("<Leave>", _leave)

        _bind_row(tab_connection, conn_row, conn_bar, conn_lbl)

        sep = tk.Frame(self._sidebar, bg=BORDER, height=1)
        sep.pack(fill="x", padx=12, pady=(2, 4))
        self._sidebar_dividers.append(sep)

        nav_groups = [
            ("PLAY", [
                ("Controller", tab_ctrl),
                ("Layout Maker", tab_layout),
                ("Community", tab_community),
            ]),
            ("PRESENT", [
                ("Slideshow", tab_slide),
            ]),
            ("MEDIA", [
                ("Microphone", tab_mic),
                ("Camera & Photo", tab_cam),
                ("PC Speaker", self._tab_speaker),
            ]),
            ("MORE", [
                ("Help & Guides", tab_help),
            ]),
        ]
        for gi, (group_title, items) in enumerate(nav_groups):
            glbl = tk.Label(
                self._sidebar, text=group_title, bg=PANEL, fg=MUTED,
                font=("Segoe UI", 8, "bold"), anchor="w", padx=14,
            )
            glbl.pack(fill="x", pady=(8 if gi == 0 else 12, 4))
            self._sidebar_headers.append(glbl)
            for label_txt, page in items:
                row = tk.Frame(self._sidebar, bg=PANEL, cursor="hand2", height=36)
                row.pack(fill="x", padx=6, pady=1)
                row.pack_propagate(False)
                bar = tk.Frame(row, bg=PANEL, width=3)
                bar.pack(side="left", fill="y", pady=6)
                lbl = tk.Label(row, text=label_txt, bg=PANEL, fg=MUTED, font=("Segoe UI", 10), anchor="w", padx=10, cursor="hand2")
                lbl.pack(side="left", fill="both", expand=True)
                self._sidebar_rows[page] = (row, bar, lbl)
                _bind_row(page, row, bar, lbl)

        self._build_connection_tab(tab_connection)
        self._build_controller_tab(tab_ctrl)
        self._build_slideshow_tab(tab_slide)
        self.speaker.show(self._tab_speaker)
        self._build_mic_tab(tab_mic)
        self._build_webcam_tab(tab_cam)
        self._build_layout_tab(tab_layout)
        self._build_community_tab(tab_community)
        self._build_help_tab(tab_help)
        self._select_page(tab_connection)
        self.bind_all("<space>", self._on_global_space_key)
        self.after(4000, self._lm_live_sync_tick)

    def _sidebar_refresh(self) -> None:
        if not hasattr(self, "_sidebar"):
            return
        self._sidebar.config(bg=PANEL, highlightbackground=BORDER)
        on_acc = _THEME.get("on_accent", FG)
        for glbl in self._sidebar_headers:
            glbl.config(bg=PANEL, fg=MUTED)
        for sep in getattr(self, "_sidebar_dividers", []):
            sep.config(bg=BORDER)
        for page, (row, bar, lbl) in self._sidebar_rows.items():
            if page is self._active_page:
                row.config(bg=ACCENT)
                bar.config(bg=on_acc)
                lbl.config(bg=ACCENT, fg=on_acc, font=("Segoe UI", 10, "bold"))
            else:
                row.config(bg=PANEL)
                bar.config(bg=PANEL)
                lbl.config(bg=PANEL, fg=MUTED, font=("Segoe UI", 10))

    def _select_page(self, page: tk.Frame) -> None:
        # Raising stacked frames still makes Tk lay out every hidden page on drag.
        # Unmap without destroying widgets so controls retain their state.
        if self._active_page is not page:
            self._active_page.place_forget()
        self._active_page = page
        page.place(x=0, y=0, relwidth=1, relheight=1)
        self._sidebar_refresh()
        self._on_notebook_tab_changed()

    @staticmethod
    def _bind_autohide_scrollbar(canvas: tk.Canvas, sb: ttk.Scrollbar, side: str = "right", fill: str = "y") -> None:
        state = {"shown": False, "pending": False, "need": False}

        def _apply() -> None:
            state["pending"] = False
            want = state["need"]
            if want == state["shown"]:
                return
            state["shown"] = want
            try:
                if want:
                    sb.pack(side=side, fill=fill)
                else:
                    sb.pack_forget()
            except Exception:
                pass

        def _scroll(first: str, last: str) -> None:
            sb.set(first, last)
            try:
                f, l = float(first), float(last)
                need = not (f <= 0.001 and l >= 0.999)
                if need != state["need"]:
                    state["need"] = need
                    if not state["pending"]:
                        state["pending"] = True
                        canvas.after_idle(_apply)
            except Exception:
                pass

        if fill == "y":
            canvas.configure(yscrollcommand=_scroll)
        else:
            canvas.configure(xscrollcommand=_scroll)

    def _make_scrollable_col(self, parent: tk.Frame, horiz: bool = False) -> Tuple[tk.Frame, tk.Frame]:
        outer = tk.Frame(parent, bg=BG)
        canvas = tk.Canvas(outer, bg=BG, highlightthickness=0)
        sb = ttk.Scrollbar(outer, orient="vertical", command=canvas.yview)
        sb_x = ttk.Scrollbar(outer, orient="horizontal", command=canvas.xview) if horiz else None
        inner = tk.Frame(canvas, bg=BG)
        win_id = canvas.create_window((0, 0), window=inner, anchor="nw")
        last_sz = {"w": -1, "sr_pending": False, "cw_pending": False, "cw": 0}

        def _sync_sr() -> None:
            last_sz["sr_pending"] = False
            try:
                bb = canvas.bbox("all")
                if bb:
                    canvas.configure(scrollregion=bb)
            except Exception:
                pass

        def _sync_cw() -> None:
            last_sz["cw_pending"] = False
            w = last_sz["cw"]
            if w <= 0:
                return
            try:
                if horiz:
                    req_w = inner.winfo_reqwidth()
                    target_w = max(w, req_w)
                else:
                    target_w = w
                if target_w != last_sz["w"]:
                    last_sz["w"] = target_w
                    canvas.itemconfigure(win_id, width=target_w)
            except Exception:
                pass

        def _on_inner_cfg(_e) -> None:
            if not last_sz["sr_pending"]:
                last_sz["sr_pending"] = True
                canvas.after_idle(_sync_sr)
            if horiz and not last_sz["cw_pending"]:
                last_sz["cw_pending"] = True
                canvas.after_idle(_sync_cw)

        def _on_canvas_cfg(e) -> None:
            last_sz["cw"] = int(e.width)
            if not last_sz["cw_pending"]:
                last_sz["cw_pending"] = True
                canvas.after_idle(_sync_cw)

        inner.bind("<Configure>", _on_inner_cfg)
        canvas.bind("<Configure>", _on_canvas_cfg)
        if sb_x is not None:
            self._bind_autohide_scrollbar(canvas, sb_x, side="bottom", fill="x")
        self._bind_autohide_scrollbar(canvas, sb, side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)

        def _on_wheel(ev) -> None:
            try:
                if inner.winfo_reqheight() > canvas.winfo_height():
                    canvas.yview_scroll(int(-1 * (ev.delta / 120)), "units")
            except Exception:
                pass

        def _on_shift_wheel(ev) -> None:
            if sb_x is None:
                return
            try:
                if inner.winfo_reqwidth() > canvas.winfo_width():
                    canvas.xview_scroll(int(-1 * (ev.delta / 120)), "units")
            except Exception:
                pass

        for w in (canvas, inner):
            w.bind("<Enter>", lambda _e: (canvas.bind_all("<MouseWheel>", _on_wheel), canvas.bind_all("<Shift-MouseWheel>", _on_shift_wheel)))
            w.bind("<Leave>", lambda _e: (canvas.unbind_all("<MouseWheel>"), canvas.unbind_all("<Shift-MouseWheel>")))
        return outer, inner

    def _build_player_bar(self, parent: tk.Frame, include_quick_btns: bool = False) -> tk.Frame:
        pbar = tk.Frame(parent, bg=PANEL, highlightbackground=BORDER, highlightthickness=1, padx=10, pady=6)
        tk.Label(pbar, text="Slot:", bg=PANEL, fg=MUTED, font=("Segoe UI", 9, "bold")).pack(side="left", padx=(0, 6))
        for sid in (1, 2, 3, 4):
            b = tk.Button(
                pbar,
                text=f"○ P{sid}",
                bg=ACCENT if sid == self.active_slot_id else CARD,
                fg=FG if sid == self.active_slot_id else MUTED,
                relief="flat",
                font=("Segoe UI", 9, "bold"),
                padx=12,
                pady=3,
                cursor="hand2",
                command=lambda s=sid: self._select_player_slot(s),
            )
            b.pack(side="left", padx=2)
            add_tip(b, f"Player {sid} virtual Xbox 360 controller slot. Idle slots spawn zero threads, sockets, or ViGEmBus pads.")
            self._player_btn_lists[sid].append(b)
            self._player_btn_widgets[sid] = b
        lbl_act = tk.Label(pbar, text="Active: 0 / 4", bg=PANEL, fg=MUTED, font=("Consolas", 9))
        lbl_act.pack(side="right", padx=(8, 2))
        self._lbl_active_players_list.append(lbl_act)
        self.lbl_active_players = lbl_act
        if include_quick_btns:
            btn_rec = tk.Button(pbar, text="Re-center", bg=AMBER, fg=FG, relief="flat", font=("Segoe UI", 9, "bold"), padx=10, pady=3, cursor="hand2", command=self._recenter)
            btn_rec.pack(side="right", padx=(4, 4))
            add_tip(btn_rec, "Sets your phone's current angle as straight-ahead (zeroes Gyro and Tilt steering, or centers pointing mouse).")
            btn_cal = tk.Button(pbar, text="Calibrate Pointer", bg=PURPLE, fg=FG, relief="flat", font=("Segoe UI", 9, "bold"), padx=9, pady=3, cursor="hand2", command=self._open_pointer_calibration)
            btn_cal.pack(side="right", padx=(0, 4))
            add_tip(btn_cal, "2-corner calibration (Top-Left -> Bottom-Right) for Pointing Mouse & Slideshow Laser.")
        return pbar

    def _build_connection_tab(self, parent: tk.Frame) -> None:
        parent.columnconfigure(0, weight=6)
        parent.columnconfigure(1, weight=5)
        parent.rowconfigure(0, weight=0)
        parent.rowconfigure(1, weight=1)

        pbar = self._build_player_bar(parent, include_quick_btns=False)
        pbar.grid(row=0, column=0, columnspan=2, sticky="ew", padx=6, pady=(8, 0))

        left_outer, left = self._make_scrollable_col(parent)
        left_outer.grid(row=1, column=0, sticky="nsew", padx=(6, 4), pady=8)

        # Connection card (moved off Controller tab so everything fits cleanly even on 1080p@150% DPI!)
        conn_card = tk.Frame(left, bg=PANEL, highlightbackground=BORDER, highlightthickness=1, padx=14, pady=12)
        conn_card.pack(fill="x", pady=(0, 8))
        self.lbl_conn_header = tk.Label(conn_card, text="Connection — Player 1 (Xbox 360)", bg=PANEL, fg=FG, font=("Segoe UI", 11, "bold"))
        self.lbl_conn_header.pack(anchor="w", pady=(0, 6))

        p1 = self.players[1]
        self.conn_mode = tk.StringVar(value=p1.conn_mode)
        mode_row = tk.Frame(conn_card, bg=PANEL)
        mode_row.pack(fill="x", pady=2)
        rb_usb = tk.Radiobutton(mode_row, text="USB (ADB - lowest lag)", variable=self.conn_mode, value="usb", command=self._sync_slot_conn_fields, bg=PANEL, fg=FG, selectcolor=BG, activebackground=PANEL, activeforeground=FG)
        rb_usb.pack(side="left", padx=(0, 14))
        add_tip(rb_usb, "Connects over USB using ADB port forwarding (lowest latency and zero Wi-Fi jitter). Turn on USB Debugging on your phone.")
        rb_wifi = tk.Radiobutton(mode_row, text="Wi-Fi IP", variable=self.conn_mode, value="wifi", command=self._sync_slot_conn_fields, bg=PANEL, fg=FG, selectcolor=BG, activebackground=PANEL, activeforeground=FG)
        rb_wifi.pack(side="left")
        tether = tk.Radiobutton(mode_row,text="USB tethering",variable=self.conn_mode,value="tether",
            command=self._detect_tether,bg=PANEL,fg=FG,selectcolor=BG,activebackground=PANEL,activeforeground=FG)
        tether.pack(side="left",padx=6)
        add_tip(tether,"Enable USB tethering in Android settings, then select this mode. If detection fails, enter the tether IP from Connect. No ADB required.")
        tk.Button(mode_row,text="Priority…",command=self._tether_priority,bg=CARD,fg=FG,
            relief="flat",padx=5,cursor="hand2").pack(side="left")
        self.controller_keyboard = tk.BooleanVar(value=bool(fp.Dashboard.style["keyboard"]))
        def keyboard_changed():
            fp.Dashboard.configure(dict(fp.Dashboard.style,keyboard=self.controller_keyboard.get()))
            self._save_settings()
        tk.Checkbutton(conn_card,text="Controller keyboard input • sends keys to the focused window",
            variable=self.controller_keyboard,command=keyboard_changed,bg=PANEL,fg=FG,selectcolor=BG,
            activebackground=PANEL,activeforeground=FG).pack(anchor="w")
        tk.Button(conn_card, textvariable=self.power_controls.label, command=self.power_controls.show,
                  bg=CARD, fg=FG, relief="flat", cursor="hand2", pady=5).pack(fill="x", pady=4)
        add_tip(rb_wifi, "Connects wirelessly to your phone's local Wi-Fi IP address shown in Fastroller on the phone.")

        usb_row = tk.Frame(conn_card, bg=PANEL)
        usb_row.pack(fill="x", pady=(4, 2))
        tk.Label(usb_row, text="USB Phone:", bg=PANEL, fg=MUTED).pack(side="left")
        self.var_usb_phone = tk.StringVar(value="Auto (First USB Phone)")
        self.usb_phone_combo = ttk.Combobox(usb_row, textvariable=self.var_usb_phone, values=["Auto (First USB Phone)"], state="readonly", style="Dark.TCombobox", width=26)
        self.usb_phone_combo.pack(side="left", padx=(6, 0), fill="x", expand=True)
        self.usb_phone_combo.bind("<<ComboboxSelected>>", lambda _e: self._sync_slot_conn_fields())
        add_tip(self.usb_phone_combo, "Pick a specific USB phone for this player slot (needed when plugging in 2+ phones over USB at once).")

        ip_row = tk.Frame(conn_card, bg=PANEL)
        ip_row.pack(fill="x", pady=6)
        tk.Label(ip_row, text="Phone IP:", bg=PANEL, fg=MUTED).pack(side="left")
        self.entry_ip = tk.Entry(ip_row, bg=BG, fg=FG, insertbackground=FG, relief="flat", width=15, font=("Consolas", 10))
        self.entry_ip.insert(0, p1.ip)
        self.entry_ip.bind("<FocusOut>", lambda _e: self._sync_slot_conn_fields())
        self.entry_ip.pack(side="left", padx=(6, 10), ipady=3)
        tk.Label(ip_row, text="Local Port:", bg=PANEL, fg=MUTED).pack(side="left")
        self.entry_port = tk.Entry(ip_row, bg=BG, fg=FG, insertbackground=FG, relief="flat", width=6, font=("Consolas", 10))
        self.entry_port.insert(0, str(p1.local_port))
        self.entry_port.bind("<FocusOut>", lambda _e: self._sync_slot_conn_fields())
        self.entry_port.pack(side="left", padx=6, ipady=3)
        add_tip(self.entry_port, "PC local TCP port for this slot (defaults: P1=3141, P2=3142, P3=3143, P4=3144).")
        self.transport_frame = tk.Frame(ip_row, bg=PANEL)
        tk.Label(self.transport_frame, text="Proto:", bg=PANEL, fg=MUTED).pack(side="left", padx=(0, 2))
        self.var_transport = tk.StringVar(value=p1.live_cfg.transport_mode.upper())
        self.transport_combo = ttk.Combobox(self.transport_frame, textvariable=self.var_transport, values=("UDP", "TCP"), state="readonly", style="Dark.TCombobox", width=5)
        self.transport_combo.pack(side="left")
        self.transport_combo.bind("<<ComboboxSelected>>", lambda _e: self._sync_cfg())
        add_tip(self.transport_combo, "UDP (default): lowest jitter on Wi-Fi, zero head-of-line blocking.")
        self._update_transport_visibility()

        btn_row = tk.Frame(conn_card, bg=PANEL)
        btn_row.pack(fill="x", pady=(6, 4))
        self.btn_connect = tk.Button(btn_row, text="Connect", bg=GREEN, fg=FG, relief="flat", font=("Segoe UI", 10, "bold"), padx=18, pady=6, cursor="hand2", command=self._start_connection)
        self.btn_connect.pack(side="left", padx=(0, 8))
        add_tip(self.btn_connect, "Starts the ViGEmBus virtual controller and connects to Fastroller on your phone.")
        self.btn_disconnect = tk.Button(btn_row, text="Disconnect", bg=RED, fg=FG, relief="flat", font=("Segoe UI", 10, "bold"), padx=14, pady=6, cursor="hand2", state="disabled", command=self._stop_connection)
        self.btn_disconnect.pack(side="left", padx=(0, 8))
        add_tip(self.btn_disconnect, "Stops reading from the phone and resets the virtual controller to neutral.")

        self.lbl_adb = tk.Label(conn_card, text="ADB: checking...", bg=PANEL, fg=MUTED, font=("Consolas", 9), anchor="w", justify="left")
        self.lbl_adb.pack(fill="x", pady=(6, 0))

        ctype_row = tk.Frame(conn_card, bg=PANEL)
        ctype_row.pack(fill="x", pady=(8, 0))
        tk.Label(ctype_row, text="Virtual Pad:", bg=PANEL, fg=MUTED).pack(side="left")
        self._ctype_opts = {
            "Auto (DS4 for PS5 Touchpad)": "auto",
            "Xbox 360 (XInput)": "xbox",
            "PS4 / PS5 DualSense (DS4)": "ds4",
        }
        self._ctype_lbl_by_key = {v: k for k, v in self._ctype_opts.items()}
        self.var_ctype = tk.StringVar(value=self._ctype_lbl_by_key.get(p1.live_cfg.controller_type, "Auto (DS4 for PS5 Touchpad)"))
        self.ctype_combo = ttk.Combobox(ctype_row, textvariable=self.var_ctype, values=list(self._ctype_opts.keys()), state="readonly", style="Dark.TCombobox", width=26)
        self.ctype_combo.pack(side="left", padx=(6, 0), fill="x", expand=True)
        self.ctype_combo.bind("<<ComboboxSelected>>", lambda _e: self._sync_cfg())
        add_tip(self.ctype_combo, "Auto uses Xbox 360 for Racing/Fighting/Xbox and switches cleanly to Virtual DualShock 4 when a PS5 touchpad is touched.")

        self.var_tp_mouse = tk.BooleanVar(value=p1.live_cfg.tp_moves_mouse)
        cb_tpm = tk.Checkbutton(conn_card, text="PS5 Touchpad also moves Windows mouse cursor", variable=self.var_tp_mouse, command=self._sync_cfg, bg=PANEL, fg="#d4d4d8", selectcolor=BG, activebackground=PANEL, activeforeground="#d4d4d8", font=("Segoe UI", 9))
        cb_tpm.pack(anchor="w", pady=(6, 0))
        self.var_usb_wifi_fallback = tk.BooleanVar(value=bool(self._saved.get("usb_wifi_fallback", True)))
        cb_fb = tk.Checkbutton(conn_card, text="Auto-fallback to Wi-Fi if USB drops", variable=self.var_usb_wifi_fallback, command=self._schedule_save, bg=PANEL, fg=MUTED, selectcolor=BG, activebackground=PANEL, activeforeground=FG, font=("Segoe UI", 9))
        cb_fb.pack(anchor="w", pady=(3, 0))
        self.var_usb_auto_return = tk.BooleanVar(value=bool(self._saved.get("usb_auto_return", True)))
        cb_ret = tk.Checkbutton(conn_card, text="Auto-return to USB (ADB) when plugged back in", variable=self.var_usb_auto_return, command=self._schedule_save, bg=PANEL, fg=MUTED, selectcolor=BG, activebackground=PANEL, activeforeground=FG, font=("Segoe UI", 9))
        cb_ret.pack(anchor="w", pady=(2, 0))

        mic_inline = tk.Frame(conn_card, bg=PANEL)
        mic_inline.pack(fill="x", pady=(10, 0))
        tk.Label(mic_inline, text="Mic:", bg=PANEL, fg=MUTED, font=("Segoe UI", 9, "bold")).pack(side="left")
        self.btn_mic_inline = tk.Button(mic_inline, text="Start Mic", bg=ACCENT, fg=_THEME["on_accent"], relief="flat", font=("Segoe UI", 8, "bold"), padx=10, pady=3, cursor="hand2", command=self._toggle_mic)
        self.btn_mic_inline.pack(side="left", padx=(6, 4))
        self.btn_mic_mute_inline = tk.Button(mic_inline, text="Mute", bg=BORDER, fg=FG, relief="flat", font=("Segoe UI", 8, "bold"), padx=9, pady=3, cursor="hand2", state="disabled", command=self._toggle_mic_mute)
        self.btn_mic_mute_inline.pack(side="left", padx=(0, 6))
        self.lbl_mic_inline = tk.Label(mic_inline, text="Mic via VB-CABLE (OFF)", bg=PANEL, fg=MUTED, font=("Segoe UI", 8), anchor="w")
        self.lbl_mic_inline.pack(side="left", fill="x", expand=True)

        # Right column: Smart QR Code (Connect Wi-Fi + Install APK)
        right_outer, right = self._make_scrollable_col(parent)
        right_outer.grid(row=1, column=1, sticky="nsew", padx=(4, 6), pady=8)

        qr_card = tk.Frame(right, bg=PANEL, highlightbackground=BORDER, highlightthickness=1, padx=14, pady=12)
        qr_card.pack(fill="x")
        tk.Label(qr_card, text="Scan with Phone Camera", bg=PANEL, fg=FG, font=("Segoe UI", 11, "bold")).pack(anchor="w")
        tk.Label(
            qr_card,
            text="Choose your phone, then scan the QR with its camera.",
            bg=PANEL, fg=MUTED, font=("Segoe UI", 8), wraplength=390, justify="left", anchor="w",
        ).pack(fill="x", pady=(2, 8))

        self.var_qr_mode = tk.StringVar(value="lan")
        qrow = tk.Frame(qr_card, bg=PANEL)
        qrow.pack(fill="x", pady=(0, 8))
        tk.Radiobutton(qrow, text="Android Wi-Fi", variable=self.var_qr_mode, value="lan", command=self._render_qr_card, bg=PANEL, fg=FG, selectcolor=BG, activebackground=PANEL, activeforeground=FG, font=("Segoe UI", 9)).pack(side="left", padx=(0, 10))
        tk.Radiobutton(qrow, text="Get APK", variable=self.var_qr_mode, value="github", command=self._render_qr_card, bg=PANEL, fg=FG, selectcolor=BG, activebackground=PANEL, activeforeground=FG, font=("Segoe UI", 9)).pack(side="left")

        tk.Radiobutton(qrow, text="Phone web / Keyboard", variable=self.var_qr_mode, value="iphone",
                       command=self._render_qr_card, bg=PANEL, fg=FG, selectcolor=BG,
                       activebackground=PANEL, activeforeground=FG, font=("Segoe UI", 9, "bold")).pack(side="left", padx=5)
        self.qr_canvas = tk.Canvas(qr_card, width=230, height=230, bg="#ffffff", highlightthickness=1, highlightbackground=BORDER)
        self.qr_canvas.pack(pady=(2, 8))

        self.lbl_qr_url = tk.Label(qr_card, text="", bg=PANEL, fg="#38bdf8", font=("Consolas", 8), wraplength=390, justify="center")
        self.lbl_qr_url.pack(fill="x")
        self.lbl_qr_subnet = tk.Label(qr_card, text="", bg=PANEL, fg=MUTED, font=("Segoe UI", 8), wraplength=390, justify="center")
        self.lbl_qr_subnet.pack(fill="x", pady=(3, 6))

        qr_btns = tk.Frame(qr_card, bg=PANEL)
        qr_btns.pack()
        tk.Button(qr_btns, text="Copy Link", bg=BORDER, fg=FG, relief="flat", font=("Segoe UI", 8, "bold"), padx=10, pady=3, cursor="hand2", command=self._copy_qr_url).pack(side="left", padx=4)
        tk.Button(qr_btns, text="Refresh IP", bg=BORDER, fg=FG, relief="flat", font=("Segoe UI", 8, "bold"), padx=10, pady=3, cursor="hand2", command=self._refresh_qr_card).pack(side="left", padx=4)
        self.iphone_stop = tk.Button(qr_card, text="Stop phone sharing", bg=BORDER, fg=FG,
                                     command=self._stop_iphone, relief="flat", pady=5)
        self._render_qr_card()

    def _web_buttons(self, sid):
        if self.active_slot_id == sid and not getattr(self, "_closing", False):
            running = self.players[sid].is_running()
            self.btn_connect.config(state="disabled" if running else "normal")
            self.btn_disconnect.config(state="normal" if running else "disabled")

    def _stop_iphone(self):
        self.iphone.stop()
        self.iphone_stop.pack_forget()
        self.var_qr_mode.set("lan")
        self._render_qr_card()

    def _refresh_qr_card(self) -> None:
        if hasattr(self, "_qr_server") and not self._qr_server.is_running():
            self._qr_server.start()
        self._render_qr_card()

    def _render_qr_card(self) -> None:
        if not hasattr(self, "qr_canvas"):
            return
        pc_ip = fqr.get_local_lan_ip()
        slot = self.active_slot_id
        if self.var_qr_mode.get() == "iphone":
            try:
                if pc_ip.startswith('127.'):
                    raise OSError('Join Wi-Fi and refresh the IP.')
                url = self.iphone.link(pc_ip, slot)
            except Exception as exc:
                self.qr_canvas.delete("all")
                self.lbl_qr_url.config(text="")
                self._current_qr_url = ""
                self.lbl_qr_subnet.config(text=f"Cannot start phone sharing: {exc}", fg=AMBER)
                return
            sub_txt = f"P{slot} · Pairing PIN {self.iphone.codes[slot]} · Scan and approve on PC. "
            sub_txt += "HTTPS" if url.startswith("https:") else "Use trusted Wi-Fi. HTTP is unencrypted."
            sub_col = MUTED
            self.iphone_stop.pack(fill="x", pady=5)
        elif self.var_qr_mode.get() == "github":
            url = fqr.GITHUB_APK_URL
            sub_txt = "Works on mobile data or any Wi-Fi — downloads latest Fastroller.apk from GitHub."
            sub_col = MUTED
        else:
            url = f"http://{pc_ip}:{self._qr_server.port}/go?slot={slot}"
            sl = self._active_slot()
            known_ip = sl.live_cfg.phone_wifi_ip or sl.ip
            if not self._qr_server.is_running():
                sub_txt = f"QR server port {self._qr_server.port} could not bind — click Refresh IP or close duplicate instance."
                sub_col = AMBER
            elif fqr.same_subnet_24(pc_ip, known_ip):
                sub_txt = f"PC Wi-Fi: {pc_ip} · Phone {known_ip} is on the SAME Wi-Fi!"
                sub_col = "#34d399"
            elif pc_ip.startswith("127."):
                sub_txt = "No Wi-Fi/LAN IP found — switch to Mobile Data QR or connect PC to Wi-Fi."
                sub_col = AMBER
            else:
                sub_txt = f"PC Wi-Fi: {pc_ip} · Connect phone to the same Wi-Fi (disable mobile data/VPN/guest isolation)."
                sub_col = MUTED
        self._current_qr_url = url
        self.lbl_qr_url.config(text=url.split("#")[0] if self.var_qr_mode.get() == "iphone" else url)
        self.lbl_qr_subnet.config(text=sub_txt, fg=sub_col)

        c = self.qr_canvas
        c.delete("all")
        try:
            mat = fqr.encode_qr(url)
            n = len(mat)
            quiet = 4
            cw = int(c["width"])
            cell = max(2, cw // (n + quiet * 2))
            total = (n + quiet * 2) * cell
            off = (cw - total) // 2
            c.create_rectangle(0, 0, cw, cw, fill="#ffffff", outline="")
            for r, row in enumerate(mat):
                y0 = off + (r + quiet) * cell
                for col, dark in enumerate(row):
                    if dark:
                        x0 = off + (col + quiet) * cell
                        c.create_rectangle(x0, y0, x0 + cell, y0 + cell, fill="#000000", outline="")
        except Exception as exc:
            c.create_text(115, 115, text=f"QR error:\n{exc}", fill="#111111", justify="center")

    def _copy_qr_url(self) -> None:
        url = getattr(self, "_current_qr_url", "")
        if not url:
            return
        try:
            self.clipboard_clear()
            self.clipboard_append(url)
            self.lbl_qr_subnet.config(text=f"Copied link: {url}", fg="#34d399")
        except Exception:
            pass

    def _build_controller_tab(self, parent: tk.Frame) -> None:
        parent.columnconfigure(0, weight=5)
        parent.columnconfigure(1, weight=6)
        parent.rowconfigure(0, weight=0)
        parent.rowconfigure(1, weight=1)

        pbar = self._build_player_bar(parent, include_quick_btns=False)
        pbar.grid(row=0, column=0, columnspan=2, sticky="ew", padx=6, pady=(8, 0))

        # Left column (SCROLLABLE — Rumble & Haptics NEVER clip on 1080p / 125% / 150% DPI!)
        left_outer, left = self._make_scrollable_col(parent)
        left_outer.grid(row=1, column=0, sticky="nsew", padx=(6, 4), pady=8)

        # Steering & Sensitivity card
        steer_card = tk.Frame(left, bg=PANEL, highlightbackground=BORDER, highlightthickness=1, padx=14, pady=10)
        steer_card.pack(fill="x", pady=(0, 8))
        tk.Label(steer_card, text="Steering & Controls", bg=PANEL, fg=FG, font=("Segoe UI", 11, "bold")).pack(anchor="w", pady=(0, 4))

        self.var_steer = tk.StringVar(value="accel")
        srow = tk.Frame(steer_card, bg=PANEL)
        srow.pack(fill="x", pady=(0, 4))
        tk.Label(srow, text="Mode: Tilt (Accelerometer — drift-free)", bg=PANEL, fg="#34d399", font=("Segoe UI", 9, "bold")).pack(side="left")

        self.var_angle = tk.DoubleVar(value=self.live_cfg.tilt_angle)
        self._add_slider(steer_card, "Tilt Angle (°)", self.var_angle, 30, 180, 1, "Total tilt angle from full left to full right.")

        self.var_deadzone = tk.DoubleVar(value=self.live_cfg.deadzone)
        self._add_slider(steer_card, "Deadzone", self.var_deadzone, 0.0, 0.25, 0.01, "Ignores tiny hand shake near straight ahead (0.00–0.25).")

        self.var_gamma = tk.DoubleVar(value=self.live_cfg.gamma)
        self._add_slider(steer_card, "Response Gamma", self.var_gamma, -80, 80, 1, "Steering curve: 0 = linear, positive = gentler near center, negative = faster turn-in.")

        self.var_inv_x = tk.BooleanVar(value=self.live_cfg.invert_x)
        self.var_inv_y = tk.BooleanVar(value=self.live_cfg.invert_y)
        self.var_swap = tk.BooleanVar(value=self.live_cfg.swap_sticks)
        self.var_lock_y = tk.BooleanVar(value=self.live_cfg.lock_steer_y)
        chk_row = tk.Frame(steer_card, bg=PANEL)
        chk_row.pack(fill="x", pady=(6, 0))
        cb_ix = tk.Checkbutton(chk_row, text="Invert X", variable=self.var_inv_x, command=self._sync_cfg, bg=PANEL, fg=FG, selectcolor=BG, activebackground=PANEL, activeforeground=FG)
        cb_ix.pack(side="left", padx=(0, 12))
        cb_iy = tk.Checkbutton(chk_row, text="Invert Y", variable=self.var_inv_y, command=self._sync_cfg, bg=PANEL, fg=FG, selectcolor=BG, activebackground=PANEL, activeforeground=FG)
        cb_iy.pack(side="left", padx=(0, 12))
        cb_sw = tk.Checkbutton(chk_row, text="Swap Sticks", variable=self.var_swap, command=self._sync_cfg, bg=PANEL, fg=FG, selectcolor=BG, activebackground=PANEL, activeforeground=FG)
        cb_sw.pack(side="left")
        lock_row = tk.Frame(steer_card, bg=PANEL)
        lock_row.pack(fill="x", pady=(2, 0))
        cb_ly = tk.Checkbutton(lock_row, text="Side-to-side steering only (Lock Left Stick Y = 0)", variable=self.var_lock_y, command=self._sync_cfg, bg=PANEL, fg="#d4d4d8", selectcolor=BG, activebackground=PANEL, activeforeground="#d4d4d8")
        cb_ly.pack(side="left")

        # Dedicated Rumble & F1 25 Haptics card (always reachable via scroll on any resolution!)
        rumble_card = tk.Frame(left, bg=PANEL, highlightbackground=BORDER, highlightthickness=1, padx=14, pady=10)
        rumble_card.pack(fill="x")
        rumble_row = tk.Frame(rumble_card, bg=PANEL)
        rumble_row.pack(fill="x", pady=(0, 4))
        self.var_rumble = tk.BooleanVar(value=self.live_cfg.rumble_enabled)
        cb_rmb = tk.Checkbutton(rumble_row, text="Phone Rumble (Xbox FFB)", variable=self.var_rumble, command=self._sync_cfg, bg=PANEL, fg=FG, selectcolor=BG, activebackground=PANEL, activeforeground=FG, font=("Segoe UI", 10, "bold"))
        cb_rmb.pack(side="left")
        btn_trmb = tk.Button(rumble_row, text="Test Rumble", bg=TEAL, fg=FG, relief="flat", font=("Segoe UI", 9, "bold"), padx=10, pady=3, cursor="hand2", command=self._test_rumble)
        btn_trmb.pack(side="right")
        self.var_rumble_str = tk.DoubleVar(value=self.live_cfg.rumble_strength * 100.0)
        self._add_slider(rumble_card, "Rumble Strength %", self.var_rumble_str, 0, 100, 5, "Scales game Xbox rumble intensity sent to your phone (0% = off, 100% = full).")
        self.var_hap_up = tk.DoubleVar(value=self.live_cfg.haptic_upshift * 100.0)
        self._add_slider(rumble_card, "Upshift Click %", self.var_hap_up, 0, 100, 2, "Vibration strength for F1 25 upshift cue (0% = off).")
        self.var_hap_curb = tk.DoubleVar(value=self.live_cfg.haptic_curb * 100.0)
        self._add_slider(rumble_card, "Curb Bump %", self.var_hap_curb, 0, 100, 2, "Vibration strength when tyres hit rumble strips/curbs in F1 25.")
        self.var_hap_off = tk.DoubleVar(value=self.live_cfg.haptic_offtrack * 100.0)
        self._add_slider(rumble_card, "Off-Track Buzz %", self.var_hap_off, 0, 100, 2, "Vibration strength on gravel, mud, sand, or grass in F1 25.")

        # Right column (also scrollable on very compact laptop screens!)
        right_outer, right = self._make_scrollable_col(parent)
        right_outer.grid(row=1, column=1, sticky="nsew", padx=(4, 6), pady=8)

        self.ver_banner = tk.Frame(right, bg="#451a03", highlightbackground="#f59e0b", highlightthickness=1, padx=10, pady=5)
        self.lbl_ver_notice = tk.Label(self.ver_banner, text="", bg="#451a03", fg="#fde68a", font=("Segoe UI", 9, "bold"), anchor="w")
        self.lbl_ver_notice.pack(side="left", fill="x", expand=True)
        self.btn_ver_upd = tk.Button(self.ver_banner, text="Check Updates", bg="#78350f", fg="#fef3c7", relief="flat", font=("Segoe UI", 8, "bold"), padx=8, pady=2, cursor="hand2", command=lambda: self._check_for_updates(manual=True))
        self.btn_ver_upd.pack(side="right", padx=(8, 0))
        self._ver_banner_shown = False
        self._last_incompat_notice = ""

        stats_card = tk.Frame(right, bg=PANEL, highlightbackground=BORDER, highlightthickness=1, padx=14, pady=8)
        stats_card.pack(fill="x", pady=(0, 10))
        self.stats_card = stats_card
        stats_row1 = tk.Frame(stats_card, bg=PANEL)
        stats_row1.pack(fill="x")
        self.lbl_mode = tk.Label(stats_row1, text="Mode: Idle", bg=PANEL, fg=FG, font=("Segoe UI", 10, "bold"), anchor="w")
        self.lbl_mode.pack(side="left", fill="x", expand=True)
        # Fixed-width monospace label (26 chars) so single/double/triple-digit Hz/ms/jitter NEVER shifts the panel!
        self.lbl_hz = tk.Label(
            stats_row1,
            text="  0.0 Hz ( --.- ms ± --.-)",
            bg=PANEL,
            fg="#34d399",
            font=("Consolas", 10, "bold"),
            width=26,
            anchor="e",
        )
        self.lbl_hz.pack(side="right", padx=(8, 0))
        stats_row2 = tk.Frame(stats_card, bg=PANEL)
        stats_row2.pack(fill="x", pady=(6, 0))
        self.lbl_gyro_badge = tk.Label(stats_row2, text="GYRO: --", bg=BG, fg=MUTED, font=("Consolas", 9, "bold"), width=11, anchor="center", padx=6, pady=2)
        self.lbl_gyro_badge.pack(side="left", padx=(0, 6))
        self.lbl_steer_badge = tk.Label(stats_row2, text="STEER: ON", bg=BG, fg="#34d399", font=("Consolas", 9, "bold"), width=10, anchor="center", padx=6, pady=2)
        self.lbl_steer_badge.pack(side="left", padx=(0, 6))
        self.lbl_tp_badge = tk.Label(stats_row2, text="TP: --", bg=BG, fg=MUTED, font=("Consolas", 9, "bold"), width=13, anchor="center", padx=6, pady=2)
        self.lbl_tp_badge.pack(side="left", padx=(0, 6))
        self.lbl_net_badge = tk.Label(stats_row2, text="NET: --", bg=BG, fg=MUTED, font=("Consolas", 9, "bold"), width=7, anchor="center", padx=6, pady=2)
        self.lbl_net_badge.pack(side="left")

        viz_card = tk.Frame(right, bg=PANEL, highlightbackground=BORDER, highlightthickness=1, padx=10, pady=10)
        viz_card.pack(fill="both", expand=True)
        tk.Label(viz_card, text="Live Virtual Xbox 360 Controller (ViGEmBus)", bg=PANEL, fg=FG, font=("Segoe UI", 11, "bold")).pack(anchor="w", padx=4, pady=(0, 6))
        self.viz_canvas = tk.Canvas(viz_card, bg=_THEME["canvas"], highlightthickness=0, height=260)
        self.viz_canvas.pack(fill="both", expand=True)

        log_card = tk.Frame(right, bg=PANEL, highlightbackground=BORDER, highlightthickness=1, padx=12, pady=8)
        log_card.pack(fill="x", pady=(10, 0))
        tel_top = tk.Frame(log_card, bg=PANEL)
        tel_top.pack(fill="x")
        self.var_tel_en = tk.BooleanVar(value=self.live_cfg.telemetry_enabled)
        tk.Checkbutton(tel_top, text="F1 25 Telemetry (UDP)", variable=self.var_tel_en, command=self._on_tel_toggle, bg=PANEL, fg="#d4d4d8", font=("Segoe UI", 9, "bold"), selectcolor=BG, activebackground=PANEL, activeforeground="#d4d4d8").pack(side="left")
        tk.Label(tel_top, text="Port:", bg=PANEL, fg=MUTED, font=("Segoe UI", 9)).pack(side="left", padx=(10, 2))
        self.entry_tel_port = tk.Entry(tel_top, bg=BG, fg=FG, insertbackground=FG, relief="flat", width=6, font=("Consolas", 9))
        self.entry_tel_port.insert(0, str(self.live_cfg.telemetry_port))
        self.entry_tel_port.bind("<FocusOut>", lambda _e: self._on_tel_toggle())
        self.entry_tel_port.pack(side="left", padx=(0, 8), ipady=2)
        self.var_tel_hap = tk.BooleanVar(value=self.live_cfg.telemetry_haptics)
        tk.Checkbutton(tel_top, text="Curb/Shift Haptics", variable=self.var_tel_hap, command=self._sync_cfg, bg=PANEL, fg=FG, font=("Segoe UI", 9), selectcolor=BG, activebackground=PANEL, activeforeground=FG).pack(side="left")
        tk.Button(tel_top, text="Setup Guide", bg=BORDER, fg="#e2e8f0", relief="flat", font=("Segoe UI", 9), padx=8, pady=2, cursor="hand2", command=self._show_tel_setup_guide).pack(side="right", padx=(6, 0))
        tk.Button(tel_top, text="Test HUD", bg=PURPLE, fg=FG, relief="flat", font=("Segoe UI", 9, "bold"), padx=10, pady=2, cursor="hand2", command=self._test_telemetry).pack(side="right")

        tk.Button(tel_top, text="Formula", bg=BORDER, fg=FG, relief="flat", command=self._dashboard_preferences).pack(side="right",padx=4)
        self.tel_canvas = tk.Canvas(log_card, bg="#101013", highlightthickness=0, height=12)
        self.tel_canvas.pack(fill="x", pady=(6, 4))
        self.lbl_tel_status = tk.Label(log_card, text=f"UDP: Waiting on port {self.live_cfg.telemetry_port} (enable F1 25 UDP Telemetry -> format 2025)", bg=PANEL, fg=MUTED, font=("Consolas", 9), anchor="w")
        self.lbl_tel_status.pack(fill="x")

    def _laser_cal_status_text(self, cfg: fp.LiveConfig) -> Tuple[str, str]:
        if cfg.pointer_calibrated and len(cfg.pointer_cal_rays) == 4:
            return ("Calibrated (4-Corner Projector 3D Ray) ✓", "#34d399")
        if cfg.pointer_calibrated and len(cfg.pointer_cal_rays) == 2:
            return ("Calibrated (2-Corner 3D Ray) ✓", "#34d399")
        if cfg.pointer_calibrated:
            return ("Calibrated (Legacy Gyro) ✓ — recalibrate for 3D Ray", "#fbbf24")
        return ("Using default beam — click Calibrate Pointer for exact screen edges", MUTED)

    def _build_slideshow_tab(self, parent: tk.Frame) -> None:
        outer, wrap = self._make_scrollable_col(parent)
        outer.pack(fill="both", expand=True, padx=14, pady=12)

        # Card 1: Laser Pointer & Color Picker
        laser_card = tk.Frame(wrap, bg=PANEL, highlightbackground=BORDER, highlightthickness=1, padx=18, pady=14)
        laser_card.pack(fill="x", pady=(0, 12))

        hdr = tk.Frame(laser_card, bg=PANEL)
        hdr.pack(fill="x", pady=(0, 10))
        tk.Label(hdr, text="Slideshow Laser Pointer", bg=PANEL, fg=FG, font=("Segoe UI", 13, "bold")).pack(side="left")
        self.btn_laser_preview = tk.Button(
            hdr, text="Preview Laser", bg=_laser_base_hex(self.live_cfg.laser_color), fg="#09090b" if self.live_cfg.laser_color in ("yellow", "white", "cyan", "green") else "#f8fafc",
            relief="flat", font=("Segoe UI", 9, "bold"), padx=14, pady=5, cursor="hand2", command=self._preview_laser,
        )
        self.btn_laser_preview.pack(side="right")

        toggles = tk.Frame(laser_card, bg=PANEL)
        toggles.pack(fill="x", pady=(0, 10))
        self.var_laser_en = tk.BooleanVar(value=self.live_cfg.laser_enabled)
        tk.Checkbutton(
            toggles, text="Enable glowing laser overlay", variable=self.var_laser_en, command=self._sync_cfg,
            bg=PANEL, fg=FG, font=("Segoe UI", 10, "bold"), selectcolor=BG, activebackground=PANEL, activeforeground=FG,
        ).pack(side="left", padx=(0, 18))
        self.var_laser_cursor = tk.BooleanVar(value=self.live_cfg.laser_moves_cursor)
        tk.Checkbutton(
            toggles, text="Also move Windows cursor", variable=self.var_laser_cursor, command=self._sync_cfg,
            bg=PANEL, fg=MUTED, font=("Segoe UI", 9), selectcolor=BG, activebackground=PANEL, activeforeground=FG,
        ).pack(side="left")

        # Color picker row (6 swatches + native color wheel + live preview dot)
        col_row = tk.Frame(laser_card, bg=PANEL)
        col_row.pack(fill="x", pady=(4, 10))
        tk.Label(col_row, text="Laser Color:", bg=PANEL, fg=MUTED, font=("Segoe UI", 9, "bold")).pack(side="left", padx=(0, 10))
        self._laser_swatch_btns: Dict[str, tk.Button] = {}
        for lbl, key, hx in LASER_SWATCHES:
            sb = tk.Button(
                col_row, text="", bg=hx, activebackground=hx, relief="flat", width=3, height=1,
                bd=0, highlightthickness=2, highlightbackground=BORDER, cursor="hand2",
                command=lambda k=key: self._set_laser_color(k),
            )
            sb.pack(side="left", padx=3, ipady=1)
            add_tip(sb, lbl)
            self._laser_swatch_btns[key] = sb

        tk.Button(
            col_row, text="Pick Color...", bg=CARD, fg=FG, relief="flat",
            font=("Segoe UI", 9, "bold"), padx=12, pady=3, cursor="hand2",
            command=self._pick_laser_color,
        ).pack(side="left", padx=(10, 8))
        self.lbl_laser_hex = tk.Label(col_row, text="", bg=PANEL, fg=MUTED, font=("Consolas", 9, "bold"))
        self.lbl_laser_hex.pack(side="left", padx=(0, 12))

        self.laser_preview_canvas = tk.Canvas(col_row, width=72, height=44, bg="#0a0a0c", highlightthickness=1, highlightbackground=BORDER)
        self.laser_preview_canvas.pack(side="right")

        self.var_laser_radius = tk.DoubleVar(value=float(self.live_cfg.laser_radius))
        self._add_slider(laser_card, "Laser Radius (px)", self.var_laser_radius, 4, 30, 1, "Outer radius of the glowing laser dot in pixels (4 = pinpoint, 8 = default, 30 = large).")
        self.var_ptr_stab = tk.DoubleVar(value=float(self.live_cfg.pointer_smoothing) * 100.0)
        self._add_slider(laser_card, "Pointer Stability %", self.var_ptr_stab, 0, 100, 5, "Adaptive anti-jitter filter for Slideshow Laser & Air Mouse.")

        self.var_laser_radius.trace_add("write", lambda *_: self._refresh_laser_swatch_ui())
        self._refresh_laser_swatch_ui()

        # Card 2: Projector Calibration & Presenter Tools
        cal_card = tk.Frame(wrap, bg=PANEL, highlightbackground=BORDER, highlightthickness=1, padx=18, pady=14)
        cal_card.pack(fill="x", pady=(0, 12))
        tk.Label(cal_card, text="Projector Calibration & Controls", bg=PANEL, fg=FG, font=("Segoe UI", 13, "bold")).pack(anchor="w", pady=(0, 4))
        self.lbl_slide_cal_status = tk.Label(cal_card, text="", bg=PANEL, fg=MUTED, font=("Segoe UI", 9, "bold"), anchor="w")
        self.lbl_slide_cal_status.pack(fill="x", pady=(0, 10))

        crow = tk.Frame(cal_card, bg=PANEL)
        crow.pack(fill="x", pady=(0, 10))
        tk.Button(
            crow, text="Calibrate Pointer (4-Corner Projector)", bg=PURPLE, fg=FG, relief="flat",
            font=("Segoe UI", 10, "bold"), padx=16, pady=7, cursor="hand2", command=self._open_pointer_calibration,
        ).pack(side="left", padx=(0, 10))
        tk.Button(
            crow, text="Re-center Beam", bg=AMBER, fg=FG, relief="flat",
            font=("Segoe UI", 10, "bold"), padx=16, pady=7, cursor="hand2", command=self._recenter,
        ).pack(side="left")

        tk.Label(
            cal_card,
            text=(
                "1. Connect your phone (Connection tab) and open a Slideshow layout on your phone.\n"
                "2. Standing wherever you'll present (even off to the side of a projector!), click Calibrate Pointer.\n"
                "3. Aim the top center edge of your phone at TL → TR → BR → BL and tap LASER / SPACE on each corner.\n"
                "4. Hold LASER (or toggle Lock) during your presentation to point cleanly over PowerPoint, Slides, or PDFs."
            ),
            bg=PANEL, fg=MUTED, font=("Segoe UI", 9), justify="left", anchor="w",
        ).pack(fill="x")
        self._refresh_slide_cal_label()

    def _set_laser_color(self, color_val: str) -> None:
        self.live_cfg.laser_color = str(color_val or "red").strip().lower()
        self._refresh_laser_swatch_ui()
        self._schedule_save()

    def _pick_laser_color(self) -> None:
        cur_hex = _laser_base_hex(self.live_cfg.laser_color)
        picked = colorchooser.askcolor(color=cur_hex, title="Pick Laser Pointer Color", parent=self)
        if picked and picked[1]:
            self._set_laser_color(picked[1].lower())

    def _refresh_laser_swatch_ui(self) -> None:
        cur = str(self.live_cfg.laser_color or "red").strip().lower()
        c_outer, c_mid, c_inner, c_core = _resolve_laser_palette(cur)
        if hasattr(self, "lbl_laser_hex"):
            lbl = LASER_LABEL_BY_COLOR.get(cur, cur.upper())
            self.lbl_laser_hex.config(text=f"{lbl} ({c_mid.upper()})")
        if hasattr(self, "_laser_swatch_btns"):
            for k, btn in self._laser_swatch_btns.items():
                btn.config(highlightbackground="#f8fafc" if k == cur else BORDER)
        if hasattr(self, "btn_laser_preview"):
            r, g, b = _hex_to_rgb(c_mid)
            lum = 0.299 * r + 0.587 * g + 0.114 * b
            self.btn_laser_preview.config(bg=c_mid, fg="#09090b" if lum > 150 else "#f8fafc")
        if hasattr(self, "laser_preview_canvas"):
            cv = self.laser_preview_canvas
            cv.delete("all")
            rad = max(4, min(18, int(round(self.var_laser_radius.get() if hasattr(self, "var_laser_radius") else self.live_cfg.laser_radius))))
            cx, cy = 36.0, 22.0
            cv.create_oval(cx - rad, cy - rad, cx + rad, cy + rad, fill=c_outer, outline=c_mid, width=1)
            rm = max(2.0, rad * 0.58)
            ri = max(1.5, rad * 0.36)
            rc = max(1.2, rad * 0.22)
            cv.create_oval(cx - rm, cy - rm, cx + rm, cy + rm, fill=c_mid, outline="")
            cv.create_oval(cx - ri, cy - ri, cx + ri, cy + ri, fill=c_inner, outline="")
            cv.create_oval(cx - rc, cy - rc, cx + rc, cy + rc, fill=c_core, outline="")

    def _refresh_slide_cal_label(self) -> None:
        if hasattr(self, "lbl_slide_cal_status"):
            txt, col = self._laser_cal_status_text(self.live_cfg)
            self.lbl_slide_cal_status.config(text=txt, fg=col)

    def _add_slider(self, parent: tk.Frame, label: str, var: tk.DoubleVar, lo: float, hi: float, res: float, tip: str = "") -> None:
        f = tk.Frame(parent, bg=PANEL)
        f.pack(fill="x", pady=3)
        lbl = tk.Label(f, text=label, bg=PANEL, fg=MUTED, width=18, anchor="w")
        lbl.pack(side="left")
        s = tk.Scale(
            f, from_=lo, to=hi, resolution=res, orient="horizontal", variable=var,
            bg=PANEL, fg=FG, troughcolor=BG, highlightthickness=0, activebackground=ACCENT,
            sliderlength=14, width=12,
            command=lambda _v: self._sync_cfg(),
        )
        s.pack(side="left", fill="x", expand=True)
        if tip:
            add_tip(lbl, tip)
            add_tip(s, tip)

    # ------------------------------------------------------------------
    # Tab 3: Lazy-Loaded Community Layouts (0 ms startup, 0 ms input lag)
    # ------------------------------------------------------------------
    def _build_community_tab(self, parent: tk.Frame) -> None:
        self._comm_game = tk.StringVar(value="All")
        self._comm_sort = tk.StringVar(value="newest")
        self._comm_search = tk.StringVar(value="")
        self._comm_rows: List[dict] = []
        self._comm_likes: set = set()
        self._comm_busy = False

        top = tk.Frame(parent, bg=PANEL, highlightbackground=BORDER, highlightthickness=1, padx=12, pady=8)
        top.pack(fill="x", padx=6, pady=(8, 6))
        tk.Label(top, text="Community Layouts", bg=PANEL, fg=FG, font=("Segoe UI", 11, "bold")).pack(side="left")
        self.lbl_comm_user = tk.Label(top, text="Not signed in", bg=PANEL, fg=MUTED, font=("Segoe UI", 9))
        self.lbl_comm_user.pack(side="left", padx=(12, 0))

        self.btn_comm_signout = tk.Button(top, text="Sign Out", bg=CARD, fg=MUTED, relief="flat", padx=9, pady=3, cursor="hand2", command=self._comm_sign_out)
        self.btn_comm_auth = tk.Button(top, text="Sign in with Google", bg=ACCENT, fg=FG, relief="flat", font=("Segoe UI", 9, "bold"), padx=11, pady=3, cursor="hand2", command=self._comm_sign_in)
        self.btn_comm_auth.pack(side="right", padx=(4, 0))
        self.btn_comm_upload = tk.Button(top, text="+ Share Current Layout", bg="#0f766e", fg=FG, relief="flat", font=("Segoe UI", 9, "bold"), padx=10, pady=3, cursor="hand2", command=self._comm_upload_dialog)
        self.btn_comm_upload.pack(side="right", padx=4)
        tk.Button(top, text="Setup", bg=CARD, fg="#d4d4d8", relief="flat", padx=9, pady=3, cursor="hand2", command=self._comm_setup_dialog).pack(side="right", padx=4)
        tk.Button(top, text="Web Hub", bg=CARD, fg="#cbd5e1", relief="flat", padx=9, pady=3, cursor="hand2", command=self._comm_open_hub).pack(side="right", padx=4)

        flt = tk.Frame(parent, bg=BG, padx=6, pady=2)
        flt.pack(fill="x")
        ent_s = tk.Entry(flt, textvariable=self._comm_search, bg=PANEL, fg=FG, insertbackground=FG, relief="flat", highlightthickness=1, highlightbackground=BORDER, font=("Segoe UI", 9))
        ent_s.pack(side="left", fill="x", expand=True, ipady=4, padx=(0, 8))
        ent_s.bind("<Return>", lambda _e: self._comm_refresh())
        tk.Label(flt, text="Game:", bg=BG, fg=MUTED, font=("Segoe UI", 9)).pack(side="left", padx=(0, 4))
        cb_g = ttk.Combobox(flt, textvariable=self._comm_game, values=cc.GAME_TAGS, state="readonly", width=11, style="Dark.TCombobox")
        cb_g.pack(side="left", padx=(0, 8))
        cb_g.bind("<<ComboboxSelected>>", lambda _e: self._comm_refresh())
        tk.Label(flt, text="Sort:", bg=BG, fg=MUTED, font=("Segoe UI", 9)).pack(side="left", padx=(0, 4))
        cb_so = ttk.Combobox(flt, textvariable=self._comm_sort, values=("newest", "likes", "downloads"), state="readonly", width=10, style="Dark.TCombobox")
        cb_so.pack(side="left", padx=(0, 8))
        cb_so.bind("<<ComboboxSelected>>", lambda _e: self._comm_refresh())
        tk.Button(flt, text="Refresh", bg=PANEL, fg=FG, relief="flat", padx=12, pady=3, cursor="hand2", command=self._comm_refresh).pack(side="left")

        self.lbl_comm_status = tk.Label(parent, text="Open this tab anytime to browse & share layouts (0 ms overhead while playing).", bg=BG, fg=MUTED, font=("Segoe UI", 9), anchor="w")
        self.lbl_comm_status.pack(fill="x", padx=10, pady=(4, 4))

        wrap = tk.Frame(parent, bg=BG)
        wrap.pack(fill="both", expand=True, padx=6, pady=(0, 6))
        self.comm_canvas = tk.Canvas(wrap, bg=BG, highlightthickness=0)
        sb = ttk.Scrollbar(wrap, orient="vertical", command=self.comm_canvas.yview)
        self.comm_inner = tk.Frame(self.comm_canvas, bg=BG)
        self.comm_inner.bind("<Configure>", lambda _e: self.comm_canvas.configure(scrollregion=self.comm_canvas.bbox("all")))
        self._comm_win = self.comm_canvas.create_window((0, 0), window=self.comm_inner, anchor="nw")
        self.comm_canvas.bind("<Configure>", lambda e: self.comm_canvas.itemconfigure(self._comm_win, width=e.width))
        self.comm_canvas.pack(side="left", fill="both", expand=True)
        self._bind_autohide_scrollbar(self.comm_canvas, sb)

    def _lm_live_sync_tick(self) -> None:
        if self._closing:
            return
        try:
            if not self._in_tray:
                cur = self.notebook.nametowidget(self.notebook.select())
                if cur is self._tab_layout:
                    dev = self._lm_phone_var.get() or "default"
                    with self._state_lock:
                        online = dev != "default" and self._adb_connected_map.get(dev) == "device"
                    if online:
                        self._schedule_auto_adb_sync(dev, force=False)
                        if hasattr(self, "lbl_lm_sync_status"):
                            self.lbl_lm_sync_status.config(text=f"● Live-synced with {self._phone_label(dev)}", fg=GREEN)
                    elif hasattr(self, "lbl_lm_sync_status"):
                        self.lbl_lm_sync_status.config(text="○ Offline — connect USB to auto-sync", fg=MUTED)
        except Exception:
            pass
        self.after(4000, self._lm_live_sync_tick)

    def _on_notebook_tab_changed(self, _ev=None) -> None:
        try:
            cur = self.notebook.nametowidget(self.notebook.select())
        except Exception:
            return
        if cur is self._tab_cam:
            self._cam_rx.want_preview = True
            self._cam_start_poll()
        else:
            self._cam_rx.want_preview = False
        if cur is self._tab_layout:
            dev = self._lm_phone_var.get() or "default"
            with self._state_lock:
                online = dev != "default" and self._adb_connected_map.get(dev) == "device"
            if online:
                self._schedule_auto_adb_sync(dev, force=True)
                if hasattr(self, "lbl_lm_sync_status"):
                    self.lbl_lm_sync_status.config(text=f"● Live-synced with {self._phone_label(dev)}", fg=GREEN)
            elif hasattr(self, "lbl_lm_sync_status"):
                self.lbl_lm_sync_status.config(text="○ Offline — connect USB to auto-sync", fg=MUTED)
        elif cur is self._tab_community and not self._community_loaded_once:
            self._community_loaded_once = True
            self._community.load_saved_session()
            self._comm_update_auth_ui()
            self._comm_refresh()

    def _comm_update_auth_ui(self) -> None:
        if self._community.is_signed_in():
            self.lbl_comm_user.config(text=f"Signed in as {self._community.display_name}", fg="#34d399")
            self.btn_comm_auth.pack_forget()
            if not self.btn_comm_signout.winfo_ismapped():
                self.btn_comm_signout.pack(side="right", padx=(4, 0))
        else:
            self.lbl_comm_user.config(text="Browsing as guest (sign in to upload/like)", fg=MUTED)
            self.btn_comm_signout.pack_forget()
            if not self.btn_comm_auth.winfo_ismapped():
                self.btn_comm_auth.pack(side="right", padx=(4, 0))

    def _comm_open_hub(self) -> None:
        url = self._community.hub_url or "https://github.com/HirthickDiyanV/Fastroller"
        webbrowser.open(url)

    def _comm_setup_dialog(self) -> None:
        cfg = self._community.reload_config()
        dlg = tk.Toplevel(self)
        dlg.title("Community Backend Setup")
        dlg.configure(bg=PANEL)
        dlg.geometry("490x260")
        dlg.transient(self)
        dlg.grab_set()
        tk.Label(dlg, text="Connect your Supabase project (see community/SETUP.md)", bg=PANEL, fg=FG, font=("Segoe UI", 10, "bold")).pack(anchor="w", padx=14, pady=(12, 6))
        v_url = tk.StringVar(value=cfg.get("supabase_url", ""))
        v_key = tk.StringVar(value=cfg.get("supabase_anon_key", ""))
        v_hub = tk.StringVar(value=cfg.get("hub_url", ""))
        for lbl, var in (("Supabase URL (https://xxx.supabase.co):", v_url), ("Public anon key (NEVER service_role!):", v_key), ("Web Hub URL (optional):", v_hub)):
            tk.Label(dlg, text=lbl, bg=PANEL, fg=MUTED, font=("Segoe UI", 9)).pack(anchor="w", padx=14)
            tk.Entry(dlg, textvariable=var, bg=BG, fg=FG, insertbackground=FG, relief="flat", highlightthickness=1, highlightbackground=BORDER).pack(fill="x", padx=14, pady=(2, 8), ipady=3)

        def save_and_reload() -> None:
            cc.save_config(v_url.get(), v_key.get(), v_hub.get())
            self._community.reload_config()
            dlg.destroy()
            self._comm_refresh()

        br = tk.Frame(dlg, bg=PANEL)
        br.pack(fill="x", padx=14, pady=(4, 12))
        tk.Button(br, text="Save & Connect", bg=GREEN, fg=FG, relief="flat", padx=14, pady=4, command=save_and_reload).pack(side="right", padx=(6, 0))
        tk.Button(br, text="Cancel", bg=BORDER, fg=FG, relief="flat", padx=12, pady=4, command=dlg.destroy).pack(side="right")

    def _comm_sign_in(self) -> None:
        if not self._community.is_configured():
            self._comm_setup_dialog()
            return
        self.lbl_comm_status.config(text="Opening Google sign-in in your browser...", fg="#d4d4d8")

        def done(ok: bool, msg: str) -> None:
            def ui() -> None:
                self._comm_update_auth_ui()
                self.lbl_comm_status.config(text=msg, fg="#34d399" if ok else RED)
                if ok:
                    self._comm_refresh()
                else:
                    messagebox.showwarning("Google Sign-In", msg)
            self.after(0, ui)

        self._community.sign_in_with_google(done)

    def _comm_sign_out(self) -> None:
        self._community.sign_out()
        self._comm_likes.clear()
        self._comm_update_auth_ui()
        self.lbl_comm_status.config(text="Signed out. Refresh token deleted from Windows DPAPI store.", fg=MUTED)
        self._comm_render_cards()

    def _comm_refresh(self) -> None:
        if self._comm_busy:
            return
        if not self._community.is_configured():
            self.lbl_comm_status.config(text="Community backend not configured yet — click 'Setup' (see community/SETUP.md).", fg=AMBER)
            self._comm_rows = []
            self._comm_render_cards(unconfigured=True)
            return
        self._comm_busy = True
        self.lbl_comm_status.config(text="Loading community layouts...", fg="#d4d4d8")
        game = self._comm_game.get()
        sort = self._comm_sort.get()
        search = self._comm_search.get()

        def worker() -> None:
            try:
                rows, likes = self._community.fetch_feed(game, sort, search)
                self.after(0, lambda: self._comm_on_feed(rows, likes, None))
            except Exception as exc:
                self.after(0, lambda: self._comm_on_feed([], set(), str(exc)))

        threading.Thread(target=worker, name="FastrollerCommFeed", daemon=True).start()

    def _comm_on_feed(self, rows: List[dict], likes: set, err: Optional[str]) -> None:
        self._comm_busy = False
        if err:
            self.lbl_comm_status.config(text=f"Error: {err}", fg=RED)
            return
        self._comm_rows = rows
        self._comm_likes = likes
        self.lbl_comm_status.config(text=f"{len(rows)} layout{'s' if len(rows) != 1 else ''} loaded", fg="#34d399")
        self._comm_render_cards()

    def _comm_draw_preview(self, canvas: tk.Canvas, payload: dict) -> None:
        if getattr(self, "_active_page", None) is not getattr(self, "_tab_community", None):
            return
        canvas.delete("all")
        cw = int(canvas.winfo_width())
        ch = int(canvas.winfo_height())
        if cw < 40:
            cw = int(float(canvas.cget("width") or 460))
        if ch < 40:
            ch = int(float(canvas.cget("height") or 190))

        frame_bg = _THEME["bar_bg"]
        screen_fill = _THEME["bg"]
        item_fill = _THEME["panel"]
        border_soft = _THEME["border"]
        border_strong = _THEME["well_rim"]
        fg_col = _THEME["fg"]
        muted_col = _THEME["muted"]

        canvas.config(bg=frame_bg)
        horiz = payload.get("horizontal", True) is not False
        pad = 8.0
        max_w = max(20.0, cw - pad * 2.0)
        max_h = max(20.0, ch - pad * 2.0)
        ratio = (16.0 / 9.0) if horiz else (9.0 / 16.0)
        if max_w / max_h > ratio:
            sh = max_h
            sw = sh * ratio
        else:
            sw = max_w
            sh = sw / ratio
        ox = (cw - sw) * 0.5
        oy = (ch - sh) * 0.5

        canvas.create_rectangle(ox, oy, ox + sw, oy + sh, fill=screen_fill, outline=border_strong, width=1.5)

        def draw_lbl(txt: str, cx: float, cy: float, mw: float, mh: float, col: str) -> None:
            s = str(txt or "").strip()
            if not s:
                return
            fsz = int(max(6, min(11, round(mh * 0.34))))
            max_chars = max(1, int(mw / max(4.5, fsz * 0.68)))
            if len(s) > max_chars:
                s = s[:max_chars]
            canvas.create_text(cx, cy, text=s, fill=col, font=("Segoe UI", fsz, "bold"))

        for it in (payload.get("items") or []):
            try:
                x = ox + float(it.get("x", 0)) * sw
                y = oy + float(it.get("y", 0)) * sh
                iw = max(6.0, float(it.get("width", 0.1)) * sw)
                ih = max(6.0, float(it.get("height", 0.12)) * sh)
                t = str(it.get("type", ""))
                pedal = bool(it.get("pedal", False))
                ori = str(it.get("orientation", "both"))
                lbl = str(it.get("text", "") or "").strip() or str(it.get("xbox", "") or "").strip()
                cx, cy = x + iw * 0.5, y + ih * 0.5

                if t == "slider" and not pedal and ori == "both":
                    r = min(iw, ih) * 0.45
                    canvas.create_oval(cx - r, cy - r, cx + r, cy + r, fill=item_fill, outline=fg_col, width=1.4)
                    canvas.create_line(cx - r * 0.72, cy, cx + r * 0.72, cy, fill=border_soft)
                    canvas.create_line(cx, cy - r * 0.72, cx, cy + r * 0.72, fill=border_soft)
                    kr = max(4.0, r * 0.30)
                    canvas.create_oval(cx - kr, cy - kr, cx + kr, cy + kr, fill=muted_col, outline="")
                    ax = str(it.get("axisX", "")).upper()
                    if ax in ("LX", "RX"):
                        draw_lbl("LS" if ax == "LX" else "RS", cx, cy, kr * 2.2, kr * 1.8, screen_fill)
                elif t == "panel":
                    canvas.create_rectangle(x, y, x + iw, y + ih, fill=item_fill, outline=fg_col, width=1.2)
                    draw_lbl(lbl or "TOUCHPAD", cx, cy, iw - 4, ih - 4, muted_col)
                elif t == "hud_rpm":
                    canvas.create_rectangle(x, y, x + iw, y + ih, fill=item_fill, outline=border_soft)
                    dots = 10
                    step = iw / dots
                    dr = max(1.5, min(ih * 0.36, step * 0.30))
                    for k in range(dots):
                        col = GREEN if k < 4 else (RED if k < 8 else fg_col)
                        dx = x + step * (k + 0.5)
                        canvas.create_oval(dx - dr, cy - dr, dx + dr, cy + dr, fill=col, outline="")
                elif t.startswith("hud_"):
                    canvas.create_rectangle(x, y, x + iw, y + ih, fill=item_fill, outline=muted_col, width=1)
                    draw_lbl(lbl or "HUD", cx, cy, iw - 2, ih - 2, muted_col)
                elif pedal:
                    canvas.create_rectangle(x, y, x + iw, y + ih, fill=item_fill, outline=fg_col, width=1.4)
                    canvas.create_rectangle(cx - 2.5, y + ih * 0.16, cx + 2.5, y + ih * 0.86, fill=border_strong, outline="")
                    draw_lbl(lbl or "PEDAL", cx, cy, iw - 4, ih * 0.34, fg_col)
                else:
                    canvas.create_rectangle(x, y, x + iw, y + ih, fill=item_fill, outline=fg_col if t == "toggle" else muted_col, width=1.4 if t == "toggle" else 1.0)
                    draw_lbl(lbl, cx, cy, iw - 3, ih - 2, fg_col)
            except Exception:
                continue

    def _comm_render_cards(self, unconfigured: bool = False) -> None:
        for ch in self.comm_inner.winfo_children():
            ch.destroy()
        if unconfigured:
            box = tk.Frame(self.comm_inner, bg=PANEL, highlightbackground=BORDER, highlightthickness=1, padx=20, pady=20)
            box.pack(fill="x", padx=4, pady=12)
            tk.Label(box, text="Set up Fastroller Layout Community", bg=PANEL, fg=FG, font=("Segoe UI", 12, "bold")).pack(anchor="w")
            tk.Label(
                box,
                text=(
                    "1. Create a free Supabase project and run community/schema.sql\n"
                    "2. Enable Google Sign-In in Supabase Auth (OAuth 2.0 + PKCE)\n"
                    "3. Click 'Setup' above and paste your Supabase URL + public anon key.\n\n"
                    "Sessions stay encrypted in Windows DPAPI and zero requests run until you open this tab."
                ),
                bg=PANEL, fg=MUTED, justify="left", font=("Segoe UI", 9),
            ).pack(anchor="w", pady=(8, 12))
            tk.Button(box, text="Open Setup", bg=ACCENT, fg=FG, relief="flat", padx=14, pady=5, cursor="hand2", command=self._comm_setup_dialog).pack(anchor="w")
            return
        if not self._comm_rows:
            tk.Label(self.comm_inner, text="No layouts found. Be the first to share one!", bg=BG, fg=MUTED, font=("Segoe UI", 10)).pack(pady=30)
            return

        for row in self._comm_rows:
            card = tk.Frame(self.comm_inner, bg=PANEL, highlightbackground=BORDER, highlightthickness=1, padx=12, pady=10)
            card.pack(fill="x", padx=4, pady=6)
            self._attach_card_hover(card)

            # Header row: Name + meta + actions
            top = tk.Frame(card, bg=PANEL)
            top.pack(fill="x")
            mid = tk.Frame(top, bg=PANEL)
            mid.pack(side="left", fill="both", expand=True)
            tk.Label(mid, text=str(row.get("name", "Untitled")), bg=PANEL, fg=FG, font=("Segoe UI", 11, "bold"), anchor="w").pack(fill="x")
            meta_txt = f"{row.get('game_tag', 'Other')}  ·  {'Landscape' if row.get('horizontal', True) else 'Portrait'}  ·  by {row.get('author_name', 'Player')}  ·  ♥ {row.get('likes_count', 0)}  ↓ {row.get('downloads', 0)}"
            tk.Label(mid, text=meta_txt, bg=PANEL, fg=MUTED, font=("Segoe UI", 8, "bold"), anchor="w").pack(fill="x", pady=(1, 2))
            desc_s = str(row.get("description") or "").strip()
            if desc_s:
                tk.Label(mid, text=desc_s, bg=PANEL, fg=FG, font=("Segoe UI", 9), anchor="w", justify="left", wraplength=600).pack(fill="x")

            right = tk.Frame(top, bg=PANEL)
            right.pack(side="right", padx=(10, 0))
            lid = str(row.get("id", ""))
            tk.Button(right, text="Install", bg=TEAL, fg="#ffffff", relief="flat", bd=0, font=("Segoe UI", 9, "bold"), padx=14, pady=5, cursor="hand2", command=lambda r=row: self._comm_install(r)).pack(side="left", padx=2)
            liked = lid in self._comm_likes
            tk.Button(right, text="♥ Liked" if liked else "♡ Like", bg=CARD, fg="#fde68a" if liked else FG, relief="flat", bd=0, padx=10, pady=5, cursor="hand2", command=lambda i=lid, lk=liked: self._comm_toggle_like(i, lk)).pack(side="left", padx=2)
            if self._community.is_signed_in() and str(row.get("author_id", "")) == self._community.user_id:
                tk.Button(right, text="Delete", bg=CARD, fg=RED, relief="flat", bd=0, padx=10, pady=5, cursor="hand2", command=lambda r=row: self._comm_delete(r)).pack(side="left", padx=2)
            elif self._community.is_signed_in():
                tk.Button(right, text="Report", bg=CARD, fg=MUTED, relief="flat", bd=0, padx=10, pady=5, cursor="hand2", command=lambda i=lid: self._comm_report(i)).pack(side="left", padx=2)

            # Full-width live layout preview with real button names
            payload = row.get("payload") if isinstance(row.get("payload"), dict) else {}
            pv = tk.Canvas(card, width=680, height=200, bg=_THEME["bar_bg"], highlightthickness=1, highlightbackground=BORDER)
            pv.pack(fill="x", pady=(8, 0))
            def _on_pv_cfg(_e, c=pv, p=payload):
                if getattr(self, "_active_page", None) is getattr(self, "_tab_community", None):
                    sz = (int(c.winfo_width()), int(c.winfo_height()))
                    if sz != getattr(c, "_last_pv_sz", None):
                        c._last_pv_sz = sz
                        self._comm_draw_preview(c, p)
            pv.bind("<Configure>", _on_pv_cfg)
            self._comm_draw_preview(pv, payload)
            self._install_hover_polish(card)

    def _comm_install(self, row: dict) -> None:
        try:
            payload = cc.validate_layout_payload(row.get("payload") or {})
            dest_dir = self._lm_phone_dir()
            fname = f"{self._lm_slug(payload['name'])}.json"
            dest = os.path.join(dest_dir, fname)
            with open(dest, "w", encoding="utf-8") as f:
                json.dump(payload, f, indent=2)
            self._lm_refresh_phone_layouts()
            dev = self._lm_phone_var.get() or "default"
            if dev != "default" and self._adb_connected_map.get(dev) == "device":
                self._schedule_auto_adb_sync(dev, force=True)
            lid = str(row.get("id", ""))
            if lid:
                threading.Thread(target=lambda: self._community.increment_downloads(lid), daemon=True).start()
            note = "Auto-syncing straight to your phone!" if (dev != "default" and self._adb_connected_map.get(dev) == "device") else "Connect your phone over USB to sync automatically."
            messagebox.showinfo("Installed", f"Saved '{payload['name']}' to your Phone Layout Panel:\n{dest}\n\n{note}")
        except Exception as exc:
            messagebox.showerror("Install Failed", str(exc))

    def _comm_toggle_like(self, layout_id: str, currently_liked: bool) -> None:
        if not self._community.is_signed_in():
            messagebox.showinfo("Sign In Required", "Sign in with Google to like community layouts.")
            return
        def worker() -> None:
            try:
                self._community.toggle_like(layout_id, currently_liked)
                self.after(0, self._comm_refresh)
            except Exception as exc:
                self.after(0, lambda: messagebox.showerror("Like Failed", str(exc)))
        threading.Thread(target=worker, daemon=True).start()

    def _comm_delete(self, row: dict) -> None:
        if not messagebox.askyesno("Delete Layout", f"Delete '{row.get('name')}' from Community Layouts?"):
            return
        lid = str(row.get("id", ""))
        def worker() -> None:
            try:
                self._community.delete_layout(lid)
                self.after(0, self._comm_refresh)
            except Exception as exc:
                self.after(0, lambda: messagebox.showerror("Delete Failed", str(exc)))
        threading.Thread(target=worker, daemon=True).start()

    def _comm_report(self, layout_id: str) -> None:
        reason = simpledialog.askstring("Report Layout", "Why are you reporting this layout?", parent=self)
        if not reason or len(reason.strip()) < 3:
            return
        def worker() -> None:
            try:
                self._community.report_layout(layout_id, reason)
                self.after(0, lambda: messagebox.showinfo("Reported", "Thank you — the report was submitted."))
            except Exception as exc:
                self.after(0, lambda: messagebox.showerror("Report Failed", str(exc)))
        threading.Thread(target=worker, daemon=True).start()

    def _comm_upload_dialog(self) -> None:
        if not self._community.is_configured():
            self._comm_setup_dialog()
            return
        if not self._community.is_signed_in():
            messagebox.showinfo("Sign In Required", "Click 'Sign in with Google' first to share a layout.")
            return
        if not self.lm_items:
            messagebox.showinfo("Empty Layout", "Open 'Custom Layout Maker' and create or load a layout with at least 1 control first.")
            return
        raw_payload = self._lm_build_payload()
        dlg = tk.Toplevel(self)
        dlg.title("Share Current Layout")
        dlg.configure(bg=PANEL)
        dlg.geometry("440x280")
        dlg.transient(self)
        dlg.grab_set()
        v_name = tk.StringVar(value=self.lm_name.get().strip() or "Custom Layout")
        v_game = tk.StringVar(value="F1 25")
        tk.Label(dlg, text="Layout Name:", bg=PANEL, fg=MUTED, font=("Segoe UI", 9)).pack(anchor="w", padx=14, pady=(12, 2))
        tk.Entry(dlg, textvariable=v_name, bg=BG, fg=FG, insertbackground=FG, relief="flat", highlightthickness=1, highlightbackground=BORDER).pack(fill="x", padx=14, ipady=3)
        tk.Label(dlg, text="Game / Category:", bg=PANEL, fg=MUTED, font=("Segoe UI", 9)).pack(anchor="w", padx=14, pady=(8, 2))
        ttk.Combobox(dlg, textvariable=v_game, values=cc.GAME_TAGS[1:], state="readonly", style="Dark.TCombobox").pack(fill="x", padx=14)
        tk.Label(dlg, text="Short Description:", bg=PANEL, fg=MUTED, font=("Segoe UI", 9)).pack(anchor="w", padx=14, pady=(8, 2))
        txt_desc = tk.Text(dlg, height=4, bg=BG, fg=FG, insertbackground=FG, relief="flat", highlightthickness=1, highlightbackground=BORDER, font=("Segoe UI", 9))
        txt_desc.pack(fill="x", padx=14)

        def publish() -> None:
            name = v_name.get().strip()
            game = v_game.get()
            desc = txt_desc.get("1.0", "end").strip()
            dlg.destroy()
            self.lbl_comm_status.config(text="Publishing layout...", fg="#d4d4d8")
            def worker() -> None:
                try:
                    self._community.upload_layout(name, game, desc, raw_payload)
                    self.after(0, self._comm_refresh)
                    self.after(0, lambda: messagebox.showinfo("Published!", f"'{name}' is now live in Community Layouts!"))
                except Exception as exc:
                    self.after(0, lambda: messagebox.showerror("Publish Failed", str(exc)))
            threading.Thread(target=worker, daemon=True).start()

        br = tk.Frame(dlg, bg=PANEL)
        br.pack(fill="x", padx=14, pady=10)
        tk.Button(br, text="Publish", bg="#0f766e", fg=FG, relief="flat", font=("Segoe UI", 9, "bold"), padx=14, pady=4, command=publish).pack(side="right", padx=(6, 0))
        tk.Button(br, text="Cancel", bg=BORDER, fg=FG, relief="flat", padx=12, pady=4, command=dlg.destroy).pack(side="right")

    def _build_help_tab(self, parent: tk.Frame) -> None:
        canvas = tk.Canvas(parent, bg=BG, highlightthickness=0)
        sb = ttk.Scrollbar(parent, orient="vertical", command=canvas.yview)
        inner = tk.Frame(canvas, bg=BG, padx=14, pady=12)
        inner.bind("<Configure>", lambda _e: canvas.configure(scrollregion=canvas.bbox("all")))
        win_id = canvas.create_window((0, 0), window=inner, anchor="nw")
        canvas.bind("<Configure>", lambda e: canvas.itemconfigure(win_id, width=e.width))
        canvas.pack(side="left", fill="both", expand=True)
        self._bind_autohide_scrollbar(canvas, sb)

        def add_card(title: str, accent: str, rows: List[Tuple[str, str]]) -> None:
            card = tk.Frame(inner, bg=PANEL, highlightbackground=BORDER, highlightthickness=1, padx=16, pady=12)
            card.pack(fill="x", pady=(0, 10))
            tk.Label(card, text=title, bg=PANEL, fg=accent, font=("Segoe UI", 12, "bold")).pack(anchor="w", pady=(0, 6))
            for k, v in rows:
                r = tk.Frame(card, bg=PANEL)
                r.pack(fill="x", pady=2)
                tk.Label(r, text=k, bg=PANEL, fg="#e2e8f0", font=("Segoe UI", 9, "bold"), width=26, anchor="nw", justify="left").pack(side="left")
                tk.Label(r, text=v, bg=PANEL, fg=MUTED, font=("Segoe UI", 9), anchor="w", justify="left", wraplength=740).pack(side="left", fill="x", expand=True)

        add_card("1. Connection & Steering Settings (Hover any control for a quick tooltip)", "#d4d4d8", [
            ("USB tethering", "Turn on tethering in Android USB settings, then choose USB tethering on the PC. Use the address on the Connect tab if needed. No USB debugging or shared Wi-Fi required."),
            ("USB (ADB) / Wi-Fi IP", "USB gives the lowest lag and zero Wi-Fi jitter (needs USB Debugging ON). Wi-Fi connects to the phone's IP address on the same network."),
            ("Phone IP / Port", "Used in Wi-Fi mode (Port default 3141). USB mode forwards localhost:3141 automatically."),
            ("Connect / Disconnect", "Connect opens the ViGEmBus virtual Xbox 360 controller and links to Fastroller on your phone. Disconnect resets all axes/buttons to neutral."),
            ("Re-center", "Sets your phone's current angle as straight ahead (resets both Gyro and Tilt zero offsets)."),
            ("Tilt vs Gyro Steering", "Tilt uses gravity (never drifts). Gyro rotates like a physical steering wheel (tap Re-center or RST if drift appears)."),
            ("Tilt / Gyro Angle (°)", "Degrees from full left to full right. Lower = faster/sharper steering, higher = smoother precision. Saved separately for Tilt & Gyro."),
            ("Deadzone", "Ignores tiny jitter near straight ahead (0.02–0.05 recommended for F1 25)."),
            ("Response Gamma", "0 = linear. Positive = softer around center, sharper at lock. Negative = sharper turn-in."),
            ("Invert X / Invert Y", "Invert X is ON by default so turning right steers right. Invert Y flips vertical axis when Y-lock is off."),
            ("Swap Sticks", "Swaps Left Stick and Right Stick outputs on the virtual Xbox 360 controller."),
            ("Side-to-side lock (Y = 0)", "ON by default so forward/back pitch or stray sliders never mix into Left Stick Y during racing."),
            ("Phone Rumble (Xbox FFB)", "Sends game vibration motors to your phone over USB/Wi-Fi. Use Strength % to scale and Test Rumble to verify."),
            ("Virtual Pad (Xbox / DS4)", "Auto uses Xbox 360 (XInput) for Racing/Fighting/Xbox and upgrades to real Virtual DualShock 4 (VDS4Gamepad) with 2-finger absolute touchpad (0..1919×0..941) & click when using PS5 DualSense."),
            ("Mouse / Trackpad / Slideshow", "Switch tabs directly on your phone — Fastroller restarts the session cleanly with the new mode. Trackpad & Simple Mouse provide Left, Middle, Right, Scroll, and tap-to-click."),
            ("Slideshow + Laser", "Landscape presenter remote with big Next/Prev buttons, hold-to-shine LASER, hands-free Lock toggle, and Center reset. Reuses your Mouse by pointing calibration!"),
            ("Background / System Tray", "With 'Run in background' ON (default), closing Fastroller (or clicking 'Hide to Tray') keeps controllers, telemetry, rumble, and Laser running in the tray at ~0% CPU. Launch with '--tray' to start minimized. Right-click the tray icon -> Exit Fastroller to quit."),
            ("Auto-Update (GitHub)", "With 'Auto-update' ON (default), Fastroller checks GitHub Releases on launch, verifies SHA-256, downloads Fastroller-Setup.exe, and asks before installing & restarting. Turn OFF to stay 100% offline; click 'Updates' anytime to check manually."),
            ("UDP / TCP Transport", "Default is UDP (no head-of-line blocking on Wi-Fi; drops stale packets cleanly using sequence numbers). USB (ADB) automatically uses ultra-low-latency TCP over the cable. Live jitter (± ms) and active transport show right in the stats bar."),
            ("Upshift / Curb / Off-Track %", "Tune each F1 25 haptic cue individually from 0% (off) to 100% (max). Changes sync live to the phone."),
            ("Update Interval (Phone)", "10 ms (100 Hz, default): sweet spot; already uses SENSOR_DELAY_FASTEST (<= 15 ms). USB: try 5 ms (200 Hz). Wi-Fi or 2–4 phones: stay at 8–10 ms. Clamped at 1 ms min."),
        ])

        add_card("2. F1 25 UDP Telemetry & Curb/Shift Haptics", "#d4d4d8", [
            ("Enable F1 25 Telemetry", "Listens for EA Sports F1 25 UDP packets (2025 format, supports both 22-car & 24-car grids) and forwards a tiny 18B HUD update to your phone at ~30 Hz."),
            ("UDP Port", "Default 20777. Must match F1 25 -> Settings -> Telemetry Settings -> UDP Port."),
            ("Curb / Shift Haptics", "Adds 3 distinct pulses: Upshift click (RPM ≥ 92% or higher suggested gear), Curb bump (rumble strip), and Off-track buzz (gravel/mud/sand/grass)."),
            ("Test HUD", "Streams a 3.2s demo rev sweep (120→315 km/h, gears 3→7, DRS, ERS, curb pulse) straight to your phone & PC strip."),
            ("Setup Guide", "Shows exact F1 25 settings: UDP Telemetry=On, Broadcast=Off, IP=127.0.0.1, Port=20777, Rate=30 Hz (or 60 Hz), Format=2025."),
        ])

        add_card("3. Custom Layout Maker Guide", "#34d399", [
            ("Multi-Controller (P1–P4)", "Click P1, P2, P3, or P4 at the top of Controller & Connection to connect multiple phones for local multiplayer (e.g. fighting games). Unused slots stay 100% idle with zero overhead."),
            ("Layout Folders", "Group layouts into folders (e.g. Classic Joysticks, Fighting Games). Use '+ Folder' or right-click -> 'Move to Folder...'. Folders stay synced when pushed via ADB."),
            ("Phone Layout Panel", "Each phone has its own isolated layout folder (layouts/<serial>/). Layouts are NEVER auto-copied to a new/unknown phone."),
            ("Friendly Phone Name (✎)", "Auto-detects your phone model (e.g. Redmi Note 13 5G). Click the ✎ button to rename it however you like — saved in settings.json."),
            ("Right-click a layout", "Right-click any saved layout in the sidebar to Edit, Duplicate, Push to THIS Phone (ADB), manually Copy to Another Phone, or Delete."),
            ("Add & Drag Controls", "Pick a control from the top palette (Button, Toggle, Pedal 0-100%, Joystick, Slider X, Trackpad) or F1 25 HUD palette, click Add, then drag anywhere."),
            ("Edit a Control (⚙ / Right-click)", "Click the white gear icon or right-click a control to change Label, Size %, Xbox 360 Button mapping, Axis X/Y, Pedal mode, Reset gyro flag, or Delete."),
            ("Pedal 0→100% Mode", "Tall spring-return pedal slider resting at 0%. Map BRAKE to LT and GAS to RT — always snaps back to 0 when you lift your finger."),
            ("Dual-Axis Joystick", "Set Axis X and Axis Y independently (LX, LY, RX, RY, LT, RT, or None) — e.g. RX/RY for camera look."),
            ("STEER Toggle Switch", "Map to 'STEER' (starts ON). Flipping OFF pauses steering cleanly at 0.0 without pressing any Xbox button."),
            ("Vol Keys (Physical Buttons)", "Click 'Vol Keys' in the top bar (or MENU -> Vol Keys on phone) to map Volume UP / DOWN — e.g. RB upshift & LB downshift."),
            ("F1 25 HUD Widgets", "Add RPM LEDs, HUD Pod, Gear, Speed, or ERS Bar. They are local-only (zero TCP lag) and let touches pass straight through during gameplay."),
            ("Live Test Mode (Phone)", "On the phone's Layout Editor, open MENU -> Test LIVE on PC to test even unsaved changes directly on your PC controller. Press Back to return."),
        ])

        add_card("4. About Fastroller", "#e4e4e7", [
            (f"Fastroller v{APP_VERSION}", "Made With Love, Hirthick Diyan V"),
            ("Contact", "hirthickdiyan.v@gmail.com"),
            ("Overview", "Low-latency Android steering wheel, Xbox 360 controller, spring-return pedals, F1 25 UDP telemetry HUD, and custom layout maker."),
            ("Privacy", "Runs 100% locally over USB or Wi-Fi. No accounts, no tracking, no internet required."),
            ("Original DroidPad", "William Shackleton (digitalsquid.co.uk)"),
            ("App Icon", "Sascha Lücking (from the Noun Project)"),
            ("Virtual Controller Driver", "ViGEmBus (Nefarius)"),
            ("License", "GNU General Public License v3 (GPL v3)"),
        ])

    def _build_mic_tab(self, parent: tk.Frame) -> None:
        sc_outer, sc_inner = self._make_scrollable_col(parent, horiz=True)
        sc_outer.pack(fill="both", expand=True)
        wrap = tk.Frame(sc_inner, bg=BG, padx=16, pady=14)
        wrap.pack(fill="both", expand=True)

        card = tk.Frame(wrap, bg=PANEL, highlightbackground=BORDER, highlightthickness=1, padx=18, pady=16)
        card.pack(fill="x")

        hdr = tk.Frame(card, bg=PANEL)
        hdr.pack(fill="x", pady=(0, 6))
        tk.Label(hdr, text="Phone Microphone (via VB-CABLE)", bg=PANEL, fg=FG, font=("Segoe UI", 13, "bold")).pack(side="left")
        self.lbl_mic_status = tk.Label(hdr, text="OFF", bg=PANEL, fg=MUTED, font=("Consolas", 10, "bold"))
        self.lbl_mic_status.pack(side="right")

        tk.Label(
            card,
            text="Streams low-latency 16-bit mono PCM on dedicated port 3145 — works standalone or alongside your controller with zero impact on steering lag.",
            bg=PANEL, fg=MUTED, font=("Segoe UI", 9), wraplength=760, justify="left", anchor="w",
        ).pack(fill="x", pady=(0, 12))

        self.frame_vb_banner = tk.Frame(card, bg="#451a03", highlightbackground="#f59e0b", highlightthickness=1, padx=12, pady=8)
        self.lbl_vb_banner = tk.Label(self.frame_vb_banner, text="", bg="#451a03", fg="#fde68a", font=("Segoe UI", 9, "bold"), anchor="w")
        self.lbl_vb_banner.pack(side="left", fill="x", expand=True)
        self.btn_vb_action = tk.Button(self.frame_vb_banner, text="Download VB-CABLE", bg="#78350f", fg="#fef3c7", relief="flat", font=("Segoe UI", 8, "bold"), padx=10, pady=4, cursor="hand2", command=self._mic_vb_action)
        self.btn_vb_action.pack(side="right", padx=(8, 0))
        self._mic_vb_installed = False

        dev_row = tk.Frame(card, bg=PANEL)
        dev_row.pack(fill="x", pady=(10, 8))
        tk.Label(dev_row, text="Output Device:", bg=PANEL, fg=FG, font=("Segoe UI", 9, "bold")).pack(side="left", padx=(0, 8))
        self.var_mic_dev = tk.StringVar(value="")
        self.mic_dev_combo = ttk.Combobox(dev_row, textvariable=self.var_mic_dev, state="readonly", style="Dark.TCombobox", width=44)
        self.mic_dev_combo.pack(side="left", fill="x", expand=True)
        self.mic_dev_combo.bind("<<ComboboxSelected>>", lambda _e: self._apply_mic_device())
        tk.Button(dev_row, text="Refresh", bg=BORDER, fg=FG, relief="flat", font=("Segoe UI", 9), padx=10, pady=4, cursor="hand2", command=self._refresh_mic_devices).pack(side="left", padx=(8, 0))

        self.mic_vu_canvas = tk.Canvas(card, height=18, bg=BG, highlightthickness=1, highlightbackground=BORDER)
        self.mic_vu_canvas.pack(fill="x", pady=(6, 12))
        self._mic_vu_rect = self.mic_vu_canvas.create_rectangle(0, 0, 0, 18, fill="#34d399", outline="")

        btn_row = tk.Frame(card, bg=PANEL)
        btn_row.pack(fill="x", pady=(0, 10))
        self.btn_mic_toggle = tk.Button(btn_row, text="Start Mic", bg=ACCENT, fg=_THEME["on_accent"], relief="flat", font=("Segoe UI", 10, "bold"), padx=18, pady=7, cursor="hand2", command=self._toggle_mic)
        self.btn_mic_toggle.pack(side="left", padx=(0, 8))
        self.btn_mic_mute = tk.Button(btn_row, text="Mute", bg=BORDER, fg=FG, relief="flat", font=("Segoe UI", 10, "bold"), padx=16, pady=7, cursor="hand2", state="disabled", command=self._toggle_mic_mute)
        self.btn_mic_mute.pack(side="left", padx=(0, 12))
        self.var_mic_autostart = tk.BooleanVar(value=bool(self._saved.get("mic_autostart", False)))
        tk.Checkbutton(
            btn_row, text="Auto-start Mic when connecting Controller",
            variable=self.var_mic_autostart, command=self._schedule_save,
            bg=PANEL, fg=FG, selectcolor=BG, activebackground=PANEL, activeforeground=FG, font=("Segoe UI", 9),
        ).pack(side="left")

        self.var_mic_gain = tk.DoubleVar(value=float(self._saved.get("mic_gain", 100.0)))
        self._add_slider(card, "PC Mic Gain %", self.var_mic_gain, 0, 200, 5, "Boosts or lowers phone microphone volume before sending to VB-CABLE / speakers.")
        self.var_mic_gain.trace_add("write", lambda *_: self._sync_mic_gain())

        tips = tk.Frame(wrap, bg=PANEL, highlightbackground=BORDER, highlightthickness=1, padx=18, pady=12)
        tips.pack(fill="x", pady=(12, 0))
        tk.Label(tips, text="How to use in Discord / Zoom / Games", bg=PANEL, fg=FG, font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(0, 4))
        tk.Label(
            tips,
            text=(
                "1. In Windows / Discord / Zoom / games, pick \"CABLE Output (VB-Audio Virtual Cable)\" as your Microphone.\n"
                "   (Why Windows also shows a \"CABLE Input\" speaker: VB-CABLE is a virtual patch cable — Fastroller sends\n"
                "    audio INTO \"CABLE Input\", and apps read your mic OUT of \"CABLE Output\". Never pick it as your speaker.)\n"
                "2. Open the Mic tab on your phone (or tap the top-right MIC pill inside any Controller layout).\n"
                "3. VB-CABLE is free donationware from www.vb-cable.com (Windows driver names cannot be renamed by Fastroller)."
            ),
            bg=PANEL, fg=MUTED, font=("Segoe UI", 9), justify="left", anchor="w",
        ).pack(fill="x")

        self._refresh_mic_devices()
        self._sync_mic_gain()

    def _refresh_mic_devices(self) -> None:
        devs, vb_id = fmic.list_output_devices()
        self._mic_dev_map = {}
        labels: List[str] = []
        default_lbl = ""
        for dev_id, lbl, is_vb in devs:
            key = lbl if lbl not in self._mic_dev_map else f"{lbl} (#{dev_id})"
            self._mic_dev_map[key] = dev_id
            labels.append(key)
            if is_vb and not default_lbl:
                default_lbl = key
        self.mic_dev_combo["values"] = labels
        if labels:
            cur = self.var_mic_dev.get()
            pick = default_lbl or (cur if cur in self._mic_dev_map else labels[0])
            self.var_mic_dev.set(pick)
        else:
            self.var_mic_dev.set("")
        self._mic_vb_installed = (vb_id is not None)
        if self._mic_vb_installed:
            self.frame_vb_banner.config(bg="#064e3b", highlightbackground="#34d399")
            self.lbl_vb_banner.config(text="VB-CABLE ready — select \"CABLE Output (VB-Audio Virtual Cable)\" as your mic in Discord, Zoom, or games.", bg="#064e3b", fg="#a7f3d0")
            self.btn_vb_action.config(text="Open Sound Settings", bg="#047857", fg="#ecfdf5")
        else:
            self.frame_vb_banner.config(bg="#451a03", highlightbackground="#f59e0b")
            self.lbl_vb_banner.config(text="VB-CABLE not installed — download free donationware from www.vb-cable.com (speakers work for testing).", bg="#451a03", fg="#fde68a")
            self.btn_vb_action.config(text="Download VB-CABLE", bg="#78350f", fg="#fef3c7")
        self.frame_vb_banner.pack(fill="x", pady=(0, 8), before=self.mic_dev_combo.master)
        self._apply_mic_device()

    def _mic_vb_action(self) -> None:
        if self._mic_vb_installed:
            try:
                subprocess.Popen(["control.exe", "mmsys.cpl,,1"])
            except Exception:
                pass
        else:
            webbrowser.open(fmic.VBCABLE_URL)

    def _apply_mic_device(self) -> None:
        lbl = self.var_mic_dev.get()
        dev_id = self._mic_dev_map.get(lbl)
        self._mic_rx.set_device(dev_id, lbl or "None")

    def _sync_mic_gain(self) -> None:
        if hasattr(self, "var_mic_gain") and hasattr(self, "_mic_rx"):
            try:
                self._mic_rx.gain = max(0.0, min(2.5, float(self.var_mic_gain.get()) / 100.0))
            except Exception:
                pass
            self._schedule_save()

    def _get_mic_target(self) -> Tuple[str, str, int, Optional[str]]:
        sl = self._active_slot()
        mode = sl.conn_mode
        if sl.on_wifi_fallback:
            mode = "wifi"
        wifi_ip = sl.ip if mode=="tether" else sl.live_cfg.phone_wifi_ip or sl.ip
        target_serial = None if sl.serial in ("", "auto") else sl.serial
        local_mic_port = fmic.MIC_REMOTE_PORT + (sl.slot_id - 1)
        return mode, wifi_ip, local_mic_port, target_serial

    def _toggle_mic(self) -> None:
        if self.iphone.microphone:
            messagebox.showinfo("iPhone", "Stop the live mic on the iPhone first.")
            return
        if self._mic_rx.is_running():
            self._mic_rx.stop()
            self.btn_mic_toggle.config(text="Start Mic", bg=ACCENT, fg=_THEME["on_accent"])
            self.btn_mic_mute.config(state="disabled", text="Mute")
            if hasattr(self, "btn_mic_inline"):
                self.btn_mic_inline.config(text="Start Mic", bg=ACCENT, fg=_THEME["on_accent"])
                self.btn_mic_mute_inline.config(state="disabled", text="Mute")
            if hasattr(self, "btn_cam_mic_toggle"):
                self.btn_cam_mic_toggle.config(text="Start Mic", bg=ACCENT, fg=_THEME["on_accent"])
                self.btn_cam_mic_mute.config(state="disabled", text="Mute")
        else:
            self._apply_mic_device()
            self._mic_rx.start(self.adb_path, self._get_mic_target)
            self.btn_mic_toggle.config(text="Stop Mic", bg=RED, fg=FG)
            self.btn_mic_mute.config(state="normal", text="Mute")
            if hasattr(self, "btn_mic_inline"):
                self.btn_mic_inline.config(text="Stop Mic", bg=RED, fg=FG)
                self.btn_mic_mute_inline.config(state="normal", text="Mute")
            if hasattr(self, "btn_cam_mic_toggle"):
                self.btn_cam_mic_toggle.config(text="Stop Mic", bg=RED, fg=FG)
                self.btn_cam_mic_mute.config(state="normal", text="Mute")

    def _toggle_mic_mute(self) -> None:
        self._mic_rx.muted = not self._mic_rx.muted
        txt = "Unmute" if self._mic_rx.muted else "Mute"
        bg = AMBER if self._mic_rx.muted else BORDER
        fg = "#111111" if self._mic_rx.muted else FG
        self.btn_mic_mute.config(text=txt, bg=bg, fg=fg)
        if hasattr(self, "btn_mic_mute_inline"):
            self.btn_mic_mute_inline.config(text=txt, bg=bg, fg=fg)
        if hasattr(self, "btn_cam_mic_mute"):
            self.btn_cam_mic_mute.config(text=txt, bg=bg, fg=fg)

    # ── Webcam tab (Unity Capture MIT + local MJPEG HTTP) ──────────────────────
    _CAM_RES_MAP = {
        "480p (640×480)": (640, 480),
        "720p (1280×720)": (1280, 720),
        "1080p (1920×1080)": (1920, 1080),
    }

    def _build_webcam_tab(self, parent: tk.Frame) -> None:
        sc_outer, sc_inner = self._make_scrollable_col(parent, horiz=True)
        sc_outer.pack(fill="both", expand=True)
        wrap = tk.Frame(sc_inner, bg=BG, padx=16, pady=14)
        wrap.pack(fill="both", expand=True)

        card = tk.Frame(wrap, bg=PANEL, highlightbackground=BORDER, highlightthickness=1, padx=18, pady=14)
        card.pack(fill="x")

        hdr = tk.Frame(card, bg=PANEL)
        hdr.pack(fill="x", pady=(0, 6))
        tk.Label(hdr, text="Camera & Photo (Webcam + Instant Snap)", bg=PANEL, fg=FG, font=("Segoe UI", 13, "bold")).pack(side="left")
        self.lbl_cam_status = tk.Label(hdr, text="Camera off", bg=PANEL, fg=MUTED, font=("Consolas", 10, "bold"))
        self.lbl_cam_status.pack(side="right")

        tk.Label(
            card,
            text="Stream as a virtual webcam (\"Fastroller Webcam\" in Zoom/Meet/Discord/OBS) or snap crisp photos straight to your clipboard & folder — all on port 3147 alongside Mic (port 3145).",
            bg=PANEL, fg=MUTED, font=("Segoe UI", 9), wraplength=820, justify="left", anchor="w",
        ).pack(fill="x", pady=(0, 10))

        self.frame_cam_banner = tk.Frame(card, bg="#451a03", highlightbackground="#f59e0b", highlightthickness=1, padx=12, pady=8)
        self.lbl_cam_banner = tk.Label(self.frame_cam_banner, text="", bg="#451a03", fg="#fde68a", font=("Segoe UI", 9, "bold"), anchor="w")
        self.lbl_cam_banner.pack(side="left", fill="x", expand=True)
        self.btn_cam_driver_refresh = tk.Button(self.frame_cam_banner, text="Refresh", bg=BORDER, fg=FG, relief="flat", font=("Segoe UI", 8, "bold"), padx=10, pady=4, cursor="hand2", command=self._refresh_cam_driver)
        self.btn_cam_driver_refresh.pack(side="right", padx=(6, 0))
        self.btn_cam_driver_action = tk.Button(self.frame_cam_banner, text="Install Virtual Camera", bg="#78350f", fg="#fef3c7", relief="flat", font=("Segoe UI", 8, "bold"), padx=10, pady=4, cursor="hand2", command=self._cam_driver_action)
        self.btn_cam_driver_action.pack(side="right", padx=(8, 0))
        self.frame_cam_banner.pack(fill="x", pady=(0, 10))

        # Top: larger centered live preview box (resizes cleanly to match portrait or landscape — 0% black bars!)
        pv_wrap = tk.Frame(card, bg=PANEL)
        pv_wrap.pack(fill="x", pady=(0, 12))
        pv_frame = tk.Frame(pv_wrap, bg=BG, highlightbackground=BORDER, highlightthickness=1, width=562, height=317)
        pv_frame.pack(anchor="center")
        pv_frame.pack_propagate(False)
        self._cam_pv_frame = pv_frame
        self._cam_pv_size = (562, 317)
        self.lbl_cam_preview = tk.Label(
            pv_frame,
            text="No webcam preview\n\nOpen the Camera & Photo tab on your phone\nthen click Start Webcam (or Snap Photo)",
            bg=BG, fg=MUTED, font=("Segoe UI", 9), justify="center",
        )
        self.lbl_cam_preview.pack(fill="both", expand=True)

        # Below: primary & camera controls
        ctl = tk.Frame(card, bg=PANEL)
        ctl.pack(fill="x")

        row_start = tk.Frame(ctl, bg=PANEL)
        row_start.pack(fill="x", pady=(0, 10))
        self.btn_cam_toggle = tk.Button(row_start, text="Start Webcam", bg=ACCENT, fg=_THEME["on_accent"], relief="flat", font=("Segoe UI", 10, "bold"), padx=14, pady=7, cursor="hand2", command=self._toggle_cam)
        self.btn_cam_toggle.pack(side="left", padx=(0, 6))
        self.btn_cam_snap = tk.Button(row_start, text="Snap Photo (Space)", bg=GREEN, fg="#0a0a0a", relief="flat", font=("Segoe UI", 10, "bold"), padx=14, pady=7, cursor="hand2", command=self._cam_snap_photo)
        self.btn_cam_snap.pack(side="left", padx=(0, 6))
        self.btn_cam_mic_toggle = tk.Button(row_start, text="Start Mic", bg=ACCENT, fg=_THEME["on_accent"], relief="flat", font=("Segoe UI", 10, "bold"), padx=12, pady=7, cursor="hand2", command=self._toggle_mic)
        self.btn_cam_mic_toggle.pack(side="left", padx=(0, 6))
        self.btn_cam_mic_mute = tk.Button(row_start, text="Mute", bg=BORDER, fg=FG, relief="flat", font=("Segoe UI", 10, "bold"), padx=10, pady=7, cursor="hand2", state="disabled", command=self._toggle_mic_mute)
        self.btn_cam_mic_mute.pack(side="left")

        self.lbl_cam_mic_status = tk.Label(ctl, text="Mic: OFF", bg=PANEL, fg=MUTED, font=("Consolas", 9))
        self.lbl_cam_mic_status.pack(anchor="w", pady=(0, 10))

        row_res = tk.Frame(ctl, bg=PANEL)
        row_res.pack(fill="x", pady=(0, 8))
        tk.Label(row_res, text="Resolution:", bg=PANEL, fg=FG, font=("Segoe UI", 9, "bold"), width=10, anchor="w").pack(side="left")
        saved_res = str(self._saved.get("cam_res", "720p (1280×720)"))
        if saved_res not in self._CAM_RES_MAP:
            saved_res = "720p (1280×720)"
        self.var_cam_res = tk.StringVar(value=saved_res)
        cb_res = ttk.Combobox(row_res, textvariable=self.var_cam_res, values=list(self._CAM_RES_MAP.keys()), state="readonly", style="Dark.TCombobox", width=20)
        cb_res.pack(side="left")
        cb_res.bind("<<ComboboxSelected>>", lambda _e: self._cam_apply_res())

        row_lens = tk.Frame(ctl, bg=PANEL)
        row_lens.pack(fill="x", pady=(0, 8))
        tk.Label(row_lens, text="Camera:", bg=PANEL, fg=FG, font=("Segoe UI", 9, "bold"), width=10, anchor="w").pack(side="left")
        self.var_cam_front = tk.BooleanVar(value=bool(self._saved.get("cam_front", True)))
        self.btn_cam_front = tk.Button(row_lens, text="Front", relief="flat", font=("Segoe UI", 9, "bold"), padx=12, pady=4, cursor="hand2", command=lambda: self._cam_set_camera(True))
        self.btn_cam_front.pack(side="left", padx=(0, 6))
        self.btn_cam_back = tk.Button(row_lens, text="Back", relief="flat", font=("Segoe UI", 9, "bold"), padx=12, pady=4, cursor="hand2", command=lambda: self._cam_set_camera(False))
        self.btn_cam_back.pack(side="left", padx=(0, 10))
        self.var_cam_torch = tk.BooleanVar(value=False)
        self.btn_cam_torch = tk.Button(row_lens, text="Torch: OFF", bg=CARD, fg=FG, relief="flat", font=("Segoe UI", 9), padx=10, pady=4, cursor="hand2", command=self._cam_toggle_torch)
        self.btn_cam_torch.pack(side="left")

        row_opts = tk.Frame(ctl, bg=PANEL)
        row_opts.pack(fill="x", pady=(2, 0))
        self.var_cam_mirror = tk.BooleanVar(value=bool(self._saved.get("cam_mirror", True)))
        self._cam_rx.mirror = bool(self.var_cam_mirror.get())
        tk.Checkbutton(
            row_opts, text="Mirror horizontally (selfie view)",
            variable=self.var_cam_mirror, command=self._cam_toggle_mirror,
            bg=PANEL, fg=FG, selectcolor=BG, activebackground=PANEL, activeforeground=FG, font=("Segoe UI", 9),
        ).pack(side="left", padx=(0, 10))
        self._cam_rot_deg = int(self._saved.get("cam_rotate_deg", 0)) % 360
        self._cam_rx.rotate_deg = self._cam_rot_deg
        self.btn_cam_rotate = tk.Button(row_opts, text=f"Rotate: {self._cam_rot_deg}°", bg=CARD, fg=FG, relief="flat", font=("Segoe UI", 9), padx=10, pady=3, cursor="hand2", command=self._cam_cycle_rotate)
        self.btn_cam_rotate.pack(side="left")

        # Instant Photo Snap card (optional Clipboard + optional Save folder)
        snap_card = tk.Frame(wrap, bg=PANEL, highlightbackground=BORDER, highlightthickness=1, padx=18, pady=12)
        snap_card.pack(fill="x", pady=(12, 0))
        snap_hdr = tk.Frame(snap_card, bg=PANEL)
        snap_hdr.pack(fill="x", pady=(0, 6))
        tk.Label(snap_hdr, text="Instant Photo Snap", bg=PANEL, fg=FG, font=("Segoe UI", 10, "bold")).pack(side="left")
        self.lbl_cam_photo_status = tk.Label(snap_hdr, text="No photo snapped yet", bg=PANEL, fg=MUTED, font=("Consolas", 9))
        self.lbl_cam_photo_status.pack(side="right")

        self.var_cam_photo_clip = tk.BooleanVar(value=bool(self._saved.get("cam_photo_clip", True)))
        self.var_cam_photo_save = tk.BooleanVar(value=bool(self._saved.get("cam_photo_save", True)))
        saved_pdir = str(self._saved.get("cam_photo_dir", "") or "").strip()
        self.var_cam_photo_dir = tk.StringVar(value=saved_pdir if saved_pdir else fcam.default_photo_dir())
        self._cam_photo_seq = 0
        self._cam_toast_win: Optional[tk.Toplevel] = None
        self._cam_toast_job: Optional[str] = None
        self._cam_toast_photo: Optional[tk.PhotoImage] = None
        self._cam_sync_photo_opts()

        opts_r = tk.Frame(snap_card, bg=PANEL)
        opts_r.pack(fill="x", pady=(0, 6))
        tk.Checkbutton(
            opts_r, text="Copy photo to Clipboard (Ctrl+V)",
            variable=self.var_cam_photo_clip, command=self._cam_sync_photo_opts,
            bg=PANEL, fg=FG, selectcolor=BG, activebackground=PANEL, activeforeground=FG, font=("Segoe UI", 9),
        ).pack(side="left", padx=(0, 18))
        tk.Checkbutton(
            opts_r, text="Save photo to folder",
            variable=self.var_cam_photo_save, command=self._cam_sync_photo_opts,
            bg=PANEL, fg=FG, selectcolor=BG, activebackground=PANEL, activeforeground=FG, font=("Segoe UI", 9),
        ).pack(side="left")

        dir_r = tk.Frame(snap_card, bg=PANEL)
        dir_r.pack(fill="x")
        tk.Label(dir_r, text="Save folder:", bg=PANEL, fg=MUTED, font=("Segoe UI", 9)).pack(side="left", padx=(0, 8))
        tk.Entry(dir_r, textvariable=self.var_cam_photo_dir, bg=BG, fg=FG, insertbackground=FG, relief="flat", font=("Consolas", 9)).pack(side="left", fill="x", expand=True, ipady=4, padx=(0, 6))
        tk.Button(dir_r, text="Browse...", bg=BORDER, fg=FG, relief="flat", font=("Segoe UI", 9), padx=10, pady=3, cursor="hand2", command=self._cam_browse_photo_dir).pack(side="left", padx=(0, 6))
        tk.Button(dir_r, text="Open", bg=CARD, fg=FG, relief="flat", font=("Segoe UI", 9), padx=10, pady=3, cursor="hand2", command=self._cam_open_photo_dir).pack(side="left")

        obs_bar = tk.Frame(wrap, bg=PANEL, highlightbackground=BORDER, highlightthickness=1, padx=18, pady=12)
        obs_bar.pack(fill="x", pady=(12, 0))
        tk.Label(obs_bar, text="OBS / Browser Source URL (no virtual camera driver needed)", bg=PANEL, fg=FG, font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(0, 4))
        bridge = self._cam_rx.obs
        self.obs_enable = tk.BooleanVar(value=False)
        tk.Checkbutton(obs_bar,text="Also send to OBS Virtual Camera (for apps missing Fastroller)",
            variable=self.obs_enable,command=lambda: setattr(bridge,"enabled",self.obs_enable.get()),
            bg=PANEL,fg=FG,selectcolor=BG,activebackground=PANEL,activeforeground=FG).pack(anchor="w")
        report = tk.Label(obs_bar,bg=PANEL,fg=MUTED)
        report.pack(anchor="w")
        def update_bridge():
            report.configure(text=bridge.status if bridge.enabled and self._cam_rx.running else
                "Install OBS Studio and leave its virtual camera stopped. Choose OBS Virtual Camera in your call.")
            report.after(750,update_bridge)
        update_bridge()
        obs_row = tk.Frame(obs_bar, bg=PANEL)
        obs_row.pack(fill="x")
        obs_url = f"http://127.0.0.1:{fcam.CAM_HTTP_PORT}/cam"
        self.var_cam_obs_url = tk.StringVar(value=obs_url)
        tk.Entry(obs_row, textvariable=self.var_cam_obs_url, state="readonly", readonlybackground=BG, fg=FG, relief="flat", font=("Consolas", 10), width=34).pack(side="left", ipady=4, padx=(0, 8))
        tk.Button(obs_row, text="Copy OBS URL", bg=BORDER, fg=FG, relief="flat", font=("Segoe UI", 9, "bold"), padx=12, pady=4, cursor="hand2", command=self._cam_copy_url).pack(side="left")
        tk.Label(
            obs_bar,
            text="Virtual camera powered by Unity Capture (MIT license, bundled with Fastroller). Install takes 1 UAC click and registers as \"Fastroller Webcam\".",
            bg=PANEL, fg=MUTED, font=("Segoe UI", 9), anchor="w", justify="left",
        ).pack(fill="x", pady=(6, 0))

        self._cam_update_lens_buttons()
        self._refresh_cam_driver()

    def _refresh_cam_driver(self) -> None:
        ok, name = fcam.is_unity_capture_installed()
        self._cam_uc_installed = ok
        if ok:
            self.frame_cam_banner.config(bg="#064e3b", highlightbackground="#34d399")
            self.lbl_cam_banner.config(text=f"Virtual Camera ready — select \"{name}\" in Zoom, Meet, Discord, Teams, or OBS.", bg="#064e3b", fg="#a7f3d0")
            self.btn_cam_driver_action.config(text="Re-register", bg="#047857", fg="#ecfdf5")
        else:
            self.frame_cam_banner.config(bg="#451a03", highlightbackground="#f59e0b")
            self.lbl_cam_banner.config(text="Virtual Camera not installed — click Install Virtual Camera (registers \"Fastroller Webcam\", 1 UAC prompt).", bg="#451a03", fg="#fde68a")
            self.btn_cam_driver_action.config(text="Install Virtual Camera", bg="#78350f", fg="#fef3c7")

    def _cam_driver_action(self) -> None:
        ok, msg = fcam.install_unity_capture(fcam.WEBCAM_NAME)
        if ok:
            messagebox.showinfo("Virtual Camera Installer", msg)
            self.after(2500, self._refresh_cam_driver)
        else:
            messagebox.showwarning("Virtual Camera", msg)

    def _get_cam_target(self) -> Tuple[str, str, str]:
        sl = self._active_slot()
        mode = "wifi" if sl.on_wifi_fallback else sl.conn_mode
        if mode=="tether":
            return sl.ip.strip(), "", ""
        if mode == "wifi":
            host = (sl.live_cfg.phone_wifi_ip or sl.ip or "").strip()
            return host, "", ""
        serial = "" if sl.serial in ("", "auto") else sl.serial
        return "127.0.0.1", self.adb_path, serial

    def _toggle_cam(self) -> None:
        if self.iphone.camera:
            messagebox.showinfo("iPhone", "Stop the webcam on the iPhone first.")
            return
        if self._cam_rx.running:
            self._cam_rx.stop()
            self.btn_cam_toggle.config(text="Start Webcam", bg=ACCENT, fg=_THEME["on_accent"])
            self.lbl_cam_status.config(text="Webcam off", fg=MUTED)
            self._cam_photo = None
            self.lbl_cam_preview.config(image="", text="Webcam stopped\n\nClick Start Webcam to reconnect")
            self.var_cam_torch.set(False)
            self.btn_cam_torch.config(text="Torch: OFF", bg=CARD, fg=FG)
        else:
            host, adb_path, serial = self._get_cam_target()
            if not host:
                messagebox.showwarning("Webcam", "Connect your phone via USB or enter its Wi-Fi IP in the Connection tab first.")
                return
            w, h = self._CAM_RES_MAP.get(self.var_cam_res.get(), (1280, 720))
            self._cam_rx.mirror = bool(self.var_cam_mirror.get())
            self._cam_rx.want_preview = True
            self._cam_pv_seq = -1
            self._cam_rx.start(host, adb_path=adb_path, serial=serial, resolution=(w, h), front=bool(self.var_cam_front.get()))
            self.btn_cam_toggle.config(text="Stop Webcam", bg=RED, fg=FG)
            self._cam_start_poll()

    def _cam_update_lens_buttons(self) -> None:
        front = bool(self.var_cam_front.get())
        self.btn_cam_front.config(bg=ACCENT if front else CARD, fg=_THEME["on_accent"] if front else FG)
        self.btn_cam_back.config(bg=ACCENT if not front else CARD, fg=_THEME["on_accent"] if not front else FG)
        self.btn_cam_torch.config(state="normal")
        on = bool(self.var_cam_torch.get())
        lbl = ("Flash: ON" if on else "Flash: OFF") if front else ("Torch: ON" if on else "Torch: OFF")
        self.btn_cam_torch.config(text=lbl, bg=AMBER if on else CARD, fg="#111111" if on else FG)

    def _cam_set_camera(self, front: bool) -> None:
        self.var_cam_front.set(front)
        self.var_cam_torch.set(False)
        self._cam_update_lens_buttons()
        if self._cam_rx.running:
            self._cam_rx.set_camera(front)
        self._schedule_save()

    def _cam_apply_res(self) -> None:
        w, h = self._CAM_RES_MAP.get(self.var_cam_res.get(), (1280, 720))
        if self._cam_rx.running:
            self._cam_rx.set_resolution(w, h)
        self._schedule_save()

    def _cam_toggle_torch(self) -> None:
        on = not bool(self.var_cam_torch.get())
        self.var_cam_torch.set(on)
        self._cam_update_lens_buttons()
        if self._cam_rx.running:
            self._cam_rx.set_torch(on)

    def _cam_toggle_mirror(self) -> None:
        self._cam_rx.mirror = bool(self.var_cam_mirror.get())
        self._cam_rx._last_pv_ms = 0.0
        self._schedule_save()

    def _cam_cycle_rotate(self) -> None:
        self._cam_rot_deg = (getattr(self, "_cam_rot_deg", 0) + 90) % 360
        self._cam_rx.rotate_deg = self._cam_rot_deg
        self._cam_rx._last_pv_ms = 0.0
        self.btn_cam_rotate.config(text=f"Rotate: {self._cam_rot_deg}°")
        self._schedule_save()

    def _cam_copy_url(self) -> None:
        try:
            self.clipboard_clear()
            self.clipboard_append(self.var_cam_obs_url.get())
        except Exception:
            pass

    def _cam_sync_photo_opts(self) -> None:
        if hasattr(self, "_cam_rx"):
            self._cam_rx.photo_clip = bool(self.var_cam_photo_clip.get())
            self._cam_rx.photo_save = bool(self.var_cam_photo_save.get())
            self._cam_rx.photo_dir = (self.var_cam_photo_dir.get() or fcam.default_photo_dir()).strip()
        self._schedule_save()

    def _cam_browse_photo_dir(self) -> None:
        cur = (self.var_cam_photo_dir.get() or fcam.default_photo_dir()).strip()
        chosen = filedialog.askdirectory(initialdir=cur if os.path.isdir(cur) else os.path.expanduser("~"), title="Choose folder for snapped photos")
        if chosen:
            self.var_cam_photo_dir.set(os.path.normpath(chosen))
            self._cam_sync_photo_opts()

    def _cam_open_photo_dir(self) -> None:
        d = (self.var_cam_photo_dir.get() or fcam.default_photo_dir()).strip()
        try:
            os.makedirs(d, exist_ok=True)
            os.startfile(d)
        except Exception as exc:
            messagebox.showwarning("Open Folder", str(exc))

    def _on_global_space_key(self, ev: tk.Event) -> None:
        if getattr(self, "_active_page", None) is not getattr(self, "_tab_cam", None):
            return
        w = ev.widget
        if isinstance(w, (tk.Entry, tk.Text, ttk.Combobox)):
            return
        self._cam_snap_photo()

    def _cam_snap_photo(self) -> None:
        self._cam_sync_photo_opts()
        if not self.var_cam_photo_clip.get() and not self.var_cam_photo_save.get():
            messagebox.showwarning("Snap Photo", "Enable at least one option: 'Copy photo to Clipboard' or 'Save photo to folder'.")
            return
        if not self._cam_rx.running:
            host, adb_path, serial = self._get_cam_target()
            if not host:
                messagebox.showwarning("Camera & Photo", "Connect your phone via USB or enter its Wi-Fi IP in the Connection tab first.")
                return
            w, h = self._CAM_RES_MAP.get(self.var_cam_res.get(), (1280, 720))
            self._cam_rx.mirror = bool(self.var_cam_mirror.get())
            self.lbl_cam_photo_status.config(text="Snapping photo from phone...", fg=AMBER)
            self._cam_rx.snap_once(host, adb_path=adb_path, serial=serial, resolution=(w, h), front=bool(self.var_cam_front.get()))
            return
        self.lbl_cam_photo_status.config(text="Snapping photo...", fg=AMBER)
        self._cam_rx.snap_photo()

    def _dismiss_photo_toast(self) -> None:
        if self._cam_toast_job is not None:
            try:
                self.after_cancel(self._cam_toast_job)
            except Exception:
                pass
            self._cam_toast_job = None
        if self._cam_toast_win is not None:
            try:
                self._cam_toast_win.destroy()
            except Exception:
                pass
            self._cam_toast_win = None
        self._cam_toast_photo = None

    def _show_photo_toast(self, status_text: str, photo_path: str, thumb_png: Optional[bytes]) -> None:
        self._dismiss_photo_toast()
        try:
            tw, th = 356, 108
            win = tk.Toplevel(self)
            win.overrideredirect(True)
            win.attributes("-topmost", True)
            win.configure(bg=BORDER)
            sx = self.winfo_screenwidth()
            sy = self.winfo_screenheight()
            win.geometry(f"{tw}x{th}+{max(8, sx - tw - 16)}+{max(8, sy - th - 58)}")

            inner = tk.Frame(win, bg=PANEL, padx=10, pady=10)
            inner.pack(fill="both", expand=True, padx=1, pady=1)

            # Accent strip on left (Snipping-Tool feel)
            strip = tk.Frame(inner, bg=GREEN, width=4)
            strip.pack(side="left", fill="y", padx=(0, 8))

            # Thumbnail preview (click opens photo!)
            pv_box = tk.Frame(inner, bg=BG, width=116, height=74)
            pv_box.pack(side="left", padx=(0, 10))
            pv_box.pack_propagate(False)
            pv_lbl = tk.Label(pv_box, bg=BG, fg=MUTED, text="Photo", cursor="hand2")
            pv_lbl.pack(fill="both", expand=True)
            if thumb_png:
                try:
                    b64 = base64.b64encode(thumb_png)
                    pimg = tk.PhotoImage(data=b64, format="png")
                    self._cam_toast_photo = pimg
                    pv_lbl.config(image=pimg, text="")
                except Exception:
                    pass
            if photo_path and os.path.isfile(photo_path):
                pv_lbl.bind("<Button-1>", lambda _e, p=photo_path: os.startfile(p))

            meta = tk.Frame(inner, bg=PANEL)
            meta.pack(side="left", fill="both", expand=True)
            hdr = tk.Frame(meta, bg=PANEL)
            hdr.pack(fill="x")
            tk.Label(hdr, text="Photo Snapped!", bg=PANEL, fg=FG, font=("Segoe UI", 10, "bold")).pack(side="left")
            tk.Button(hdr, text="✕", bg=PANEL, fg=MUTED, relief="flat", font=("Segoe UI", 9, "bold"), padx=4, pady=0, cursor="hand2", command=self._dismiss_photo_toast).pack(side="right")

            short_st = status_text.replace(" — ", "\n")
            tk.Label(meta, text=short_st, bg=PANEL, fg=MUTED, font=("Segoe UI", 8), justify="left", anchor="w", wraplength=185).pack(fill="x", pady=(2, 4))

            if photo_path and os.path.isfile(photo_path):
                btn_open = tk.Button(
                    meta, text="Open Folder", bg=CARD, fg=FG, relief="flat",
                    font=("Segoe UI", 8, "bold"), padx=8, pady=2, cursor="hand2",
                    command=lambda p=os.path.dirname(photo_path): (os.startfile(p), self._dismiss_photo_toast()),
                )
                btn_open.pack(anchor="w")

            self._cam_toast_win = win
            self._cam_toast_job = self.after(5500, self._dismiss_photo_toast)
        except Exception:
            pass

    def _cam_start_poll(self) -> None:
        if self._cam_poll_job is None:
            self._cam_poll_tick()

    def _cam_poll_tick(self) -> None:
        self._cam_poll_job = None
        if self._closing:
            return
        try:
            cur = self.notebook.nametowidget(self.notebook.select())
        except Exception:
            cur = None
        if cur is not self._tab_cam:
            self._cam_rx.want_preview = False
            return
        if self._cam_rx.running:
            col = "#34d399" if self._cam_rx.fps > 0 else AMBER
            self.lbl_cam_status.config(text=self._cam_rx.status_text, fg=col)
            if self._cam_rx.preview_seq != self._cam_pv_seq and self._cam_rx.preview_png:
                self._cam_pv_seq = self._cam_rx.preview_seq
                try:
                    b64 = base64.b64encode(self._cam_rx.preview_png)
                    photo = tk.PhotoImage(data=b64, format="png")
                    self._cam_photo = photo
                    # Resize preview frame cleanly to match exact image aspect ratio (0% black bars!)
                    pw, ph = photo.width(), photo.height()
                    if pw > 0 and ph > 0 and hasattr(self, "_cam_pv_frame"):
                        want_sz = (pw + 2, ph + 2)
                        if want_sz != getattr(self, "_cam_pv_size", None):
                            self._cam_pv_size = want_sz
                            self._cam_pv_frame.config(width=want_sz[0], height=want_sz[1])
                    self.lbl_cam_preview.config(image=photo, text="")
                except Exception:
                    pass
        self._cam_poll_job = self.after(33, self._cam_poll_tick)

    def _build_layout_tab(self, parent: tk.Frame) -> None:
        bar = tk.Frame(parent, bg=PANEL, highlightbackground=BORDER, highlightthickness=1, padx=12, pady=8)
        bar.pack(fill="x", padx=6, pady=(8, 6))

        tk.Label(bar, text="Name:", bg=PANEL, fg=MUTED).pack(side="left")
        tk.Entry(bar, textvariable=self.lm_name, bg=BG, fg=FG, insertbackground=FG, relief="flat", width=22).pack(side="left", padx=(4, 10), ipady=3)

        tk.Label(bar, text="Mode:", bg=PANEL, fg=MUTED).pack(side="left")
        ttk.Combobox(bar, textvariable=self.lm_mode, values=("joystick", "mouse", "trackpad", "touch", "slideshow"), state="readonly", width=10, style="Dark.TCombobox").pack(side="left", padx=(4, 10))

        tk.Checkbutton(bar, text="Landscape", variable=self.lm_landscape, bg=PANEL, fg=FG, selectcolor=BG, activebackground=PANEL, activeforeground=FG, command=self._draw_layout_canvas).pack(side="left", padx=6)
        tk.Button(bar, text="Vol Keys", bg=CARD, fg="#d4d4d8", relief="flat", padx=9, pady=3, command=self._lm_vol_keys_dialog).pack(side="left", padx=(4, 6))

        tk.Button(bar, text="Save As...", bg=BORDER, fg=FG, relief="flat", padx=10, pady=3, command=self._lm_save_json_as).pack(side="right", padx=3)
        tk.Button(bar, text="Export XML", bg=ACCENT, fg=FG, relief="flat", padx=10, pady=3, command=self._lm_export_xml).pack(side="right", padx=3)
        tk.Button(bar, text="Import JSON", bg=BORDER, fg=FG, relief="flat", padx=10, pady=3, command=self._lm_load_json).pack(side="right", padx=3)

        # Main split: Left per-phone layout panel | Right palette + canvas
        body = tk.Frame(parent, bg=BG)
        body.pack(fill="both", expand=True, padx=6, pady=(0, 6))

        # Per-phone isolated layout sidebar (never auto-copies between phones!)
        sidebar = tk.Frame(body, bg=PANEL, highlightbackground=BORDER, highlightthickness=1, width=230, padx=8, pady=8)
        sidebar.pack(side="left", fill="y", padx=(0, 6))
        sidebar.pack_propagate(False)

        tk.Label(sidebar, text="Phone Layout Panel", bg=PANEL, fg="#e4e4e7", font=("Segoe UI", 10, "bold")).pack(anchor="w")
        tk.Label(sidebar, text="Isolated per phone (no auto-copy)", bg=PANEL, fg=MUTED, font=("Segoe UI", 8)).pack(anchor="w", pady=(0, 6))

        phone_row = tk.Frame(sidebar, bg=PANEL)
        phone_row.pack(fill="x", pady=(0, 6))
        self.lm_phone_combo = ttk.Combobox(phone_row, textvariable=self._lm_phone_display_var, state="readonly", style="Dark.TCombobox")
        self.lm_phone_combo.pack(side="left", fill="x", expand=True)
        self.lm_phone_combo.bind("<<ComboboxSelected>>", self._lm_on_phone_selected)
        tk.Button(phone_row, text="✎", bg=CARD, fg="#d4d4d8", relief="flat", width=3, command=self._lm_rename_phone).pack(side="left", padx=(4, 0))
        tk.Button(phone_row, text="↻", bg=CARD, fg=FG, relief="flat", width=3, command=self._lm_refresh_phone_list).pack(side="left", padx=(3, 0))

        self.lm_phone_hint = tk.Label(sidebar, text="", bg=PANEL, fg=MUTED, font=("Consolas", 8), anchor="w")
        self.lm_phone_hint.pack(fill="x", pady=(0, 4))

        folder_row = tk.Frame(sidebar, bg=PANEL)
        folder_row.pack(fill="x", pady=(0, 4))
        self.lm_folder_combo = ttk.Combobox(folder_row, textvariable=self.lm_folder_filter, values=["[All Folders]", "(Root)"], state="readonly", style="Dark.TCombobox")
        self.lm_folder_combo.pack(side="left", fill="x", expand=True)
        self.lm_folder_combo.bind("<<ComboboxSelected>>", lambda _e: self._lm_refresh_phone_layouts())
        tk.Button(folder_row, text="+ Folder", bg=CARD, fg="#d4d4d8", relief="flat", padx=6, command=self._lm_create_folder).pack(side="left", padx=(4, 0))

        list_frame = tk.Frame(sidebar, bg=BG, highlightbackground=BORDER, highlightthickness=1)
        list_frame.pack(fill="both", expand=True)
        self.lm_layout_listbox = tk.Listbox(
            list_frame, bg=BG, fg=FG, selectbackground=ACCENT, selectforeground=FG,
            activestyle="none", relief="flat", borderwidth=0, font=("Segoe UI", 9),
        )
        self.lm_layout_listbox.pack(fill="both", expand=True, padx=2, pady=2)
        self.lm_layout_listbox.bind("<Double-Button-1>", lambda _e: self._lm_edit_selected_file())
        self.lm_layout_listbox.bind("<Button-3>", self._lm_show_layout_ctx_menu)

        self.lm_ctx_menu = tk.Menu(self, tearoff=0, bg=PANEL, fg=FG, activebackground=ACCENT, activeforeground=FG, relief="flat")
        self.lm_ctx_menu.add_command(label="Edit Layout", command=self._lm_edit_selected_file)
        self.lm_ctx_menu.add_command(label="Move to Folder...", command=self._lm_move_selected_to_folder)
        self.lm_ctx_menu.add_command(label="Duplicate in This Phone", command=self._lm_duplicate_selected_file)
        self.lm_ctx_menu.add_separator()
        self.lm_ctx_menu.add_command(label="Copy to Another Phone...", command=self._lm_copy_selected_to_other_phone)
        self.lm_ctx_menu.add_separator()
        self.lm_ctx_menu.add_command(label="Delete Layout", command=self._lm_delete_selected_file)

        tk.Label(sidebar, text="Right-click: edit/move/duplicate/delete", bg=PANEL, fg=MUTED, font=("Segoe UI", 8)).pack(anchor="w", pady=(4, 6))

        sbtn1 = tk.Frame(sidebar, bg=PANEL)
        sbtn1.pack(fill="x", pady=(0, 3))
        tk.Button(sbtn1, text="+ Wheel", bg=CARD, fg=FG, relief="flat", pady=4, command=self._lm_new_racing_layout).pack(side="left", fill="x", expand=True, padx=(0, 2))
        tk.Button(sbtn1, text="+ Fighting", bg=CARD, fg=FG, relief="flat", pady=4, command=self._lm_new_fighting_layout).pack(side="left", fill="x", expand=True, padx=(2, 0))
        sbtn2 = tk.Frame(sidebar, bg=PANEL)
        sbtn2.pack(fill="x", pady=(0, 3))
        tk.Button(sbtn2, text="+ Xbox", bg=CARD, fg="#34d399", relief="flat", pady=4, command=self._lm_new_xbox_layout).pack(side="left", fill="x", expand=True, padx=(0, 2))
        tk.Button(sbtn2, text="+ PS5", bg=CARD, fg="#a5b4fc", relief="flat", pady=4, command=self._lm_new_ps5_layout).pack(side="left", fill="x", expand=True, padx=(2, 0))
        tk.Button(sidebar, text="Save Layout (Auto-Syncs)", bg=GREEN, fg=FG, relief="flat", pady=5, command=self._lm_save_to_phone_folder).pack(fill="x", pady=(0, 4))
        self.lbl_lm_sync_status = tk.Label(sidebar, text="○ Offline — connect USB to auto-sync", bg=PANEL, fg=MUTED, font=("Segoe UI", 8), anchor="w")
        self.lbl_lm_sync_status.pack(fill="x")

        # Right side: control palette + canvas
        right_pane = tk.Frame(body, bg=BG)
        right_pane.pack(side="left", fill="both", expand=True)

        palette = tk.Frame(right_pane, bg=PANEL, highlightbackground=BORDER, highlightthickness=1, padx=8, pady=6)
        palette.pack(fill="x", pady=(0, 6))
        self._lm_tool_btns = {}
        for label, key in [
            ("Button", "button:both:0"),
            ("Rotary dial", "dial:both:0"),
            ("Toggle", "toggle:both:0"),
            ("Pedal 0-100%", "slider:y:1"),
            ("Joystick", "slider:both:0"),
            ("Slider X", "slider:x:0"),
            ("Trackpad", "panel:both:0"),
        ]:
            b = tk.Button(
                palette, text=label, bg=CARD, fg=FG, relief="flat", bd=0,
                highlightthickness=0, activebackground=ACCENT, activeforeground=FG,
                padx=10, pady=5, cursor="hand2", font=("Segoe UI", 9),
                command=lambda k=key: self._lm_select_tool(k),
            )
            b.pack(side="left", padx=2)
            self._lm_tool_btns[key] = (b, False)

        tk.Button(palette, text="Add", bg=TEAL, fg=FG, relief="flat", bd=0, padx=12, pady=5, cursor="hand2", command=self._lm_add_selected).pack(side="left", padx=6)
        tk.Button(palette, text="Clear", bg=RED, fg=FG, relief="flat", bd=0, padx=10, pady=5, cursor="hand2", command=self._lm_clear).pack(side="right", padx=2)

        hud_palette = tk.Frame(right_pane, bg=PANEL, highlightbackground=BORDER, highlightthickness=1, padx=8, pady=4)
        hud_palette.pack(fill="x", pady=(0, 6))
        tk.Label(hud_palette, text="F1 25 HUD:", bg=PANEL, fg=FG, font=("Segoe UI", 9, "bold")).pack(side="left", padx=(2, 6))
        for label, key in [
            ("RPM LEDs", "hud_rpm:x:0"),
            ("HUD Pod", "hud_pod:both:0"),
            ("Gear", "hud_gear:both:0"),
            ("Formula", "hud_f1:both:0"),
            ("Speed", "hud_speed:both:0"),
            ("ERS Bar", "hud_ers:x:0"),
        ]:
            b = tk.Button(
                hud_palette, text=label, bg=CARD, fg="#5eead4", relief="flat", bd=0,
                highlightthickness=0, activebackground=TEAL, activeforeground="#ffffff",
                padx=9, pady=4, cursor="hand2", font=("Segoe UI", 9),
                command=lambda k=key: self._lm_select_tool(k),
            )
            b.pack(side="left", padx=2)
            self._lm_tool_btns[key] = (b, True)

        self.lm_canvas = tk.Canvas(right_pane, bg="#06161d", highlightthickness=1, highlightbackground=BORDER)
        self.lm_canvas.pack(fill="both", expand=True)
        def _on_lm_cfg(e) -> None:
            if getattr(self, "_active_page", None) is not getattr(self, "_tab_layout", None):
                return
            sz = (int(e.width), int(e.height))
            if sz == getattr(self, "_lm_last_sz", None):
                return
            self._lm_last_sz = sz
            job = getattr(self, "_lm_redraw_job", None)
            if job is not None:
                try:
                    self.after_cancel(job)
                except Exception:
                    pass
            self._lm_redraw_job = self.after(16, self._draw_layout_canvas)
        self.lm_canvas.bind("<Configure>", _on_lm_cfg)
        self.lm_canvas.bind("<Button-1>", self._lm_press)
        self.lm_canvas.bind("<B1-Motion>", self._lm_drag)
        self.lm_canvas.bind("<ButtonRelease-1>", self._lm_release)
        self.lm_canvas.bind("<Button-3>", self._lm_canvas_right_click)

        tk.Label(parent, text="Drag controls freely. Click a gear icon (or right-click) to remap Xbox buttons, Axis X/Y, Pedal mode, HUD type, or delete. See 'Help & Guides' tab for the full walkthrough.", bg=BG, fg=MUTED, font=("Segoe UI", 9)).pack(anchor="w", padx=10, pady=(0, 4))
        self.lm_tool.set("button:both:0")
        self._lm_refresh_tool_buttons()
        self._lm_refresh_phone_list()
        self._draw_layout_canvas()

    def _lm_select_tool(self, key: str) -> None:
        self.lm_tool.set(key)
        self._lm_refresh_tool_buttons()

    def _lm_refresh_tool_buttons(self) -> None:
        cur = self.lm_tool.get()
        is_light = _THEME.get("is_light") == "1"
        for key, (btn, is_hud) in self._lm_tool_btns.items():
            sel = (key == cur)
            if is_hud:
                bg = TEAL if sel else CARD
                fg = "#ffffff" if sel else ("#0f766e" if is_light else "#5eead4")
            else:
                bg = FG if sel else CARD
                fg = BG if sel else FG
            font = ("Segoe UI", 9, "bold") if sel else ("Segoe UI", 9)
            try:
                btn.config(bg=bg, fg=fg, activebackground=bg, activeforeground=fg, font=font)
                btn._hover_base = bg  # type: ignore[attr-defined]
            except Exception:
                pass

    def _load_settings(self) -> Dict:
        try:
            if os.path.isfile(SETTINGS_PATH):
                with open(SETTINGS_PATH, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, dict):
                        return data
        except Exception:
            pass
        return {}

    def _active_slot(self) -> PlayerSlot:
        return self.players[self.active_slot_id]

    def _select_player_slot(self, slot_id: int) -> None:
        if slot_id not in self.players:
            return
        self._sync_slot_conn_fields()
        self.active_slot_id = slot_id
        sl = self.players[slot_id]
        self.live_cfg = sl.live_cfg

        # Temporarily suppress save triggers while loading slot values into UI widgets
        prev_ready = self._ui_ready
        self._ui_ready = False
        try:
            self.lbl_conn_header.config(text=f"Connection — Player {slot_id} (Xbox 360)")
            self.conn_mode.set(sl.conn_mode)
            self.entry_ip.delete(0, "end")
            self.entry_ip.insert(0, sl.ip)
            self.entry_port.delete(0, "end")
            self.entry_port.insert(0, str(sl.local_port))
            self._refresh_usb_phone_combo()
            self._render_qr_card()
            self.var_steer.set(sl.live_cfg.steering_mode)
            self.var_angle.set(sl.live_cfg.rot_angle if sl.live_cfg.steering_mode == "gyro" else sl.live_cfg.tilt_angle)
            self.var_deadzone.set(sl.live_cfg.deadzone)
            self.var_gamma.set(sl.live_cfg.gamma)
            self.var_inv_x.set(sl.live_cfg.invert_x)
            self.var_inv_y.set(sl.live_cfg.invert_y)
            self.var_lock_y.set(sl.live_cfg.lock_steer_y)
            self.var_swap.set(sl.live_cfg.swap_sticks)
            self.var_rumble.set(sl.live_cfg.rumble_enabled)
            self.var_rumble_str.set(sl.live_cfg.rumble_strength * 100.0)
            self.var_hap_up.set(sl.live_cfg.haptic_upshift * 100.0)
            self.var_hap_curb.set(sl.live_cfg.haptic_curb * 100.0)
            self.var_hap_off.set(sl.live_cfg.haptic_offtrack * 100.0)
            if hasattr(self, "var_ctype"):
                self.var_ctype.set(self._ctype_lbl_by_key.get(sl.live_cfg.controller_type, "Auto (DS4 for PS5 Touchpad)"))
            if hasattr(self, "var_tp_mouse"):
                self.var_tp_mouse.set(sl.live_cfg.tp_moves_mouse)
            if hasattr(self, "var_laser_en"):
                self.var_laser_en.set(sl.live_cfg.laser_enabled)
                self.var_laser_radius.set(float(sl.live_cfg.laser_radius))
                self.var_laser_cursor.set(sl.live_cfg.laser_moves_cursor)
                self.var_ptr_stab.set(float(sl.live_cfg.pointer_smoothing) * 100.0)
                self._refresh_laser_swatch_ui()
                self._refresh_slide_cal_label()
            if hasattr(self, "var_transport"):
                self.var_transport.set(sl.live_cfg.transport_mode.upper())
            self._update_transport_visibility()
            running = sl.is_running()
            self.btn_connect.config(state="disabled" if running else "normal")
            self.btn_disconnect.config(state="normal" if running else "disabled")
        finally:
            self._ui_ready = prev_ready
        self._update_player_bar()

    def _tether_priority(self):
        import ipaddress
        try:
            ip = ipaddress.IPv4Address(self.entry_ip.get().strip())
            if self.conn_mode.get()!="tether" or not ip.is_private:
                raise ValueError
        except ValueError:
            messagebox.showinfo("USB tethering","Select USB tethering first and wait for the phone IP.")
            return
        dialog = tk.Toplevel(self)
        dialog.title("USB tether priority")
        dialog.configure(bg=PANEL)
        tk.Label(dialog,text=f"Phone {ip}  •  Windows IPv4",bg=PANEL,fg=FG,
                 font=("Segoe UI",11,"bold")).pack(pady=12)
        tk.Label(dialog,wraplength=390,justify="left",bg=PANEL,fg=FG,text=(
            "Prefer Wi-Fi raises this USB network adapter’s metric to 500. "
            "Windows will prefer a lower-cost internet route while the phone stays reachable over USB. "
            "The phone can still provide internet if Wi-Fi drops. "
            "This affects the whole PC and needs administrator approval. "
            "Automatic returns the adapter to Windows-managed priority.")).pack(padx=18,pady=8)
        def change(automatic):
            dialog.destroy()
            def worker():
                try:
                    apply_tether_priority(ip,automatic)
                    result="Windows automatic priority restored." if automatic else "USB tether IPv4 metric is now 500."
                except (OSError,ValueError,subprocess.SubprocessError) as exc:
                    result="Could not verify the change. Check the USB tether IP and administrator approval. "+str(exc)[:140]
                if not getattr(self,"_closing",False):
                    self.after(0,lambda:messagebox.showinfo("USB tether priority",result))
            threading.Thread(target=worker,daemon=True).start()
        for text,auto in (("Prefer Wi-Fi",False),("Automatic",True)):
            tk.Button(dialog,text=text,command=lambda a=auto:change(a),bg=CARD,fg=FG,
                      relief="flat",pady=6).pack(fill="x",padx=18,pady=6)

    def _detect_tether(self):
        self._sync_slot_conn_fields()
        slot = self._active_slot()
        self.entry_ip.delete(0,"end")
        slot.ip = ""
        slot.live_cfg.phone_wifi_ip = ""
        self._set_slot_status(slot.slot_id,"Looking for tether IP…",AMBER)
        def done(address):
            if slot.conn_mode != "tether" or slot.is_running():
                return
            if slot is self._active_slot() and not self.entry_ip.get().strip():
                self.entry_ip.insert(0,address)
                self._sync_slot_conn_fields()
            self._set_slot_status(slot.slot_id,"Tether ready" if slot.ip else "Enter tether IP from phone",MUTED)
        def detect():
            import ipaddress
            address = ""
            try:
                result = subprocess.run(["powershell.exe","-NoProfile","-NonInteractive","-Command",
                    "Get-NetIPConfiguration | Where-Object { $_.InterfaceDescription -match 'RNDIS|Remote NDIS|USB.*(NCM|Tether)|Mobile.*Remote' } | ForEach-Object { $_.IPv4DefaultGateway.NextHop }"],
                    capture_output=True,text=True,timeout=10,creationflags=subprocess.CREATE_NO_WINDOW)
                ips = {ipaddress.IPv4Address(v.strip()) for v in result.stdout.splitlines() if v.strip()}
                if len(ips)==1:
                    ip = ips.pop()
                    if ip.is_private and not (ip.is_loopback or ip.is_unspecified):
                        address=str(ip)
            except (OSError,ValueError,subprocess.TimeoutExpired):
                pass
            if not getattr(self,"_closing",False):
                self.after(0,done,address)
        threading.Thread(target=detect,daemon=True).start()

    def _update_transport_visibility(self) -> None:
        if not hasattr(self, "transport_frame"):
            return
        if self.conn_mode.get() in ("wifi","tether"):
            if not self.transport_frame.winfo_ismapped():
                self.transport_frame.pack(side="left", padx=(6, 0))
        else:
            self.transport_frame.pack_forget()

    def _sync_slot_conn_fields(self) -> None:
        if not self._ui_ready:
            return
        sl = self._active_slot()
        sl.conn_mode = self.conn_mode.get()
        self._update_transport_visibility()
        sl.ip = self.entry_ip.get().strip()
        try:
            sl.local_port = max(1024, min(65535, int(self.entry_port.get().strip())))
        except Exception:
            pass
        if hasattr(self, "var_usb_phone"):
            chosen_disp = self.var_usb_phone.get()
            sl.serial = self._usb_phone_display_to_serial.get(chosen_disp, "auto")
        self._schedule_save()

    def _refresh_usb_phone_combo(self) -> None:
        if not hasattr(self, "usb_phone_combo"):
            return
        with self._state_lock:
            devs = list(self._adb_connected_map.items())
        mapping: Dict[str, str] = {"Auto (First USB Phone)": "auto"}
        vals: List[str] = ["Auto (First USB Phone)"]
        for s, st in devs:
            disp = f"{self._phone_label(s)} ({st})"
            if disp in mapping:
                disp = f"{self._phone_label(s)} [{s[-4:]}] ({st})"
            mapping[disp] = s
            vals.append(disp)
        cur_serial = self._active_slot().serial
        if cur_serial != "auto" and cur_serial not in mapping.values():
            disp = f"{self._phone_label(cur_serial)} (offline)"
            mapping[disp] = cur_serial
            vals.append(disp)
        self._usb_phone_display_to_serial = mapping
        self.usb_phone_combo["values"] = vals
        for d, s in mapping.items():
            if s == cur_serial:
                self.var_usb_phone.set(d)
                return
        self.var_usb_phone.set("Auto (First USB Phone)")

    def _update_player_bar(self) -> None:
        active_cnt = 0
        for sid in (1, 2, 3, 4):
            sl = self.players[sid]
            with self._state_lock:
                st = sl.status_text
            if sl.is_running() or st == "CONNECTED":
                active_cnt += 1
            btn = self._player_btn_widgets.get(sid)
            is_conn = (st == "CONNECTED")
            is_wifi_now = is_conn and (sl.on_wifi_fallback or sl.conn_mode == "wifi")
            dot_col = ("#38bdf8" if is_wifi_now else "#34d399") if is_conn else (AMBER if sl.is_running() else MUTED)
            is_sel = (sid == self.active_slot_id)
            tag_short = " iOS" if sid in self.iphone.sessions else (" TN" if sl.conn_mode=="tether" else " WF" if is_wifi_now else " USB") if is_conn else ""
            txt_btn = ("● " if is_conn else ("◐ " if sl.is_running() else "○ ")) + f"P{sid}{tag_short}"
            for b in self._player_btn_lists.get(sid, [btn] if btn else []):
                b.config(bg=ACCENT if is_sel else CARD, fg="#e4e4e7" if is_sel else dot_col, text=txt_btn)
        if hasattr(self, "lbl_active_players"):
            note = " (1P = zero extra overhead)" if active_cnt <= 1 else f" ({active_cnt}-player local mode)"
            for la in self._lbl_active_players_list:
                la.config(text=f"Active: {active_cnt} / 4{note}")

    def _save_settings(self) -> None:
        self._save_job = None
        if not self._ui_ready:
            return
        sl = self._active_slot()
        try:
            sl.local_port = max(1024, min(65535, int(self.entry_port.get().strip())))
        except Exception:
            pass
        sl.conn_mode = self.conn_mode.get()
        sl.ip = self.entry_ip.get().strip()
        p1 = self.players[1]
        data = {
            "conn_mode": p1.conn_mode,
            "ip": p1.ip,
            "port": p1.local_port,
            "steering_mode": p1.live_cfg.steering_mode,
            "tilt_angle": round(p1.live_cfg.tilt_angle, 2),
            "rot_angle": round(p1.live_cfg.rot_angle, 2),
            "deadzone": round(p1.live_cfg.deadzone, 4),
            "gamma": round(p1.live_cfg.gamma, 2),
            "invert_x": bool(p1.live_cfg.invert_x),
            "invert_y": bool(p1.live_cfg.invert_y),
            "lock_steer_y": bool(p1.live_cfg.lock_steer_y),
            "swap_sticks": bool(p1.live_cfg.swap_sticks),
            "rumble_enabled": bool(p1.live_cfg.rumble_enabled),
            "rumble_strength": round(p1.live_cfg.rumble_strength, 3),
            "telemetry_enabled": bool(self.telemetry_listener.port and p1.live_cfg.telemetry_enabled),
            "dashboard": fp.Dashboard.style,
            "telemetry_port": int(self.telemetry_listener.port),
            "telemetry_haptics": bool(p1.live_cfg.telemetry_haptics),
            "minimize_to_tray": bool(self.var_min_to_tray.get()) if hasattr(self, "var_min_to_tray") else True,
            "auto_update": bool(self.var_auto_update.get()) if hasattr(self, "var_auto_update") else True,
            "usb_wifi_fallback": bool(self.var_usb_wifi_fallback.get()) if hasattr(self, "var_usb_wifi_fallback") else True,
            "usb_auto_return": bool(self.var_usb_auto_return.get()) if hasattr(self, "var_usb_auto_return") else True,
            "mic_autostart": bool(self.var_mic_autostart.get()) if hasattr(self, "var_mic_autostart") else False,
            "mic_gain": round(float(self.var_mic_gain.get()), 1) if hasattr(self, "var_mic_gain") else 100.0,
            "cam_res": str(self.var_cam_res.get()) if hasattr(self, "var_cam_res") else "720p (1280×720)",
            "cam_front": bool(self.var_cam_front.get()) if hasattr(self, "var_cam_front") else True,
            "cam_mirror": bool(self.var_cam_mirror.get()) if hasattr(self, "var_cam_mirror") else True,
            "cam_rotate_deg": int(getattr(self, "_cam_rot_deg", 0)) % 360,
            "cam_photo_clip": bool(self.var_cam_photo_clip.get()) if hasattr(self, "var_cam_photo_clip") else True,
            "cam_photo_save": bool(self.var_cam_photo_save.get()) if hasattr(self, "var_cam_photo_save") else True,
            "cam_photo_dir": str(self.var_cam_photo_dir.get()) if hasattr(self, "var_cam_photo_dir") else fcam.default_photo_dir(),
            "theme": getattr(self, "_theme_id", "soft_dark"),
            "phone_names": dict(self._phone_names),
            "players": serialize_player_slots(self.players),
        }
        try:
            with open(SETTINGS_PATH, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
        except Exception:
            pass

    def _schedule_save(self) -> None:
        if not self._ui_ready:
            return
        if self._save_job is not None:
            try:
                self.after_cancel(self._save_job)
            except Exception:
                pass
        self._save_job = self.after(300, self._save_settings)

    def _on_steer_mode_switch(self) -> None:
        new_mode = self.var_steer.get()
        self.live_cfg.steering_mode = new_mode
        target_angle = self.live_cfg.rot_angle if new_mode == "gyro" else self.live_cfg.tilt_angle
        self.var_angle.set(target_angle)
        self._schedule_save()

    def _sync_cfg(self) -> None:
        if not self._ui_ready:
            return
        self.live_cfg.steering_mode = self.var_steer.get()
        if self.live_cfg.steering_mode == "gyro":
            self.live_cfg.rot_angle = float(self.var_angle.get())
        else:
            self.live_cfg.tilt_angle = float(self.var_angle.get())
        self.live_cfg.deadzone = float(self.var_deadzone.get())
        self.live_cfg.gamma = float(self.var_gamma.get())
        self.live_cfg.invert_x = self.var_inv_x.get()
        self.live_cfg.invert_y = self.var_inv_y.get()
        self.live_cfg.lock_steer_y = self.var_lock_y.get()
        self.live_cfg.swap_sticks = self.var_swap.get()
        self.live_cfg.rumble_enabled = self.var_rumble.get()
        self.live_cfg.rumble_strength = float(self.var_rumble_str.get()) / 100.0
        if hasattr(self, "var_hap_up"):
            self.live_cfg.haptic_upshift = float(self.var_hap_up.get()) / 100.0
            self.live_cfg.haptic_curb = float(self.var_hap_curb.get()) / 100.0
            self.live_cfg.haptic_offtrack = float(self.var_hap_off.get()) / 100.0
        if hasattr(self, "var_ctype"):
            self.live_cfg.controller_type = self._ctype_opts.get(self.var_ctype.get(), "auto")
        if hasattr(self, "var_tp_mouse"):
            self.live_cfg.tp_moves_mouse = self.var_tp_mouse.get()
        if hasattr(self, "var_laser_en"):
            self.live_cfg.laser_enabled = self.var_laser_en.get()
            self.live_cfg.laser_radius = int(round(self.var_laser_radius.get()))
            self.live_cfg.laser_moves_cursor = self.var_laser_cursor.get()
            self.live_cfg.pointer_smoothing = float(self.var_ptr_stab.get()) / 100.0
        if hasattr(self, "var_transport"):
            self.live_cfg.transport_mode = self.var_transport.get().strip().lower() or "udp"
        if hasattr(self, "var_tel_en"):
            self.live_cfg.telemetry_enabled = self.var_tel_en.get()
        if hasattr(self, "var_tel_hap"):
            self.live_cfg.telemetry_haptics = self.var_tel_hap.get()
        self._schedule_save()

    def _on_tel_toggle(self) -> None:
        try:
            new_port = int(self.entry_tel_port.get().strip())
        except Exception:
            new_port = 20777
        new_port = max(1024, min(65535, new_port))
        tel_en = self.var_tel_en.get()
        for sl in self.players.values():
            sl.live_cfg.telemetry_enabled = tel_en
            sl.live_cfg.telemetry_port = new_port
        if new_port != self.telemetry_listener.port:
            self.telemetry_listener.stop()
            self.telemetry_listener = fp.F1TelemetryListener(new_port)
        if tel_en:
            self.telemetry_listener.start()
        else:
            self.telemetry_listener.stop()
        self._schedule_save()

    def _dashboard_preferences(self):
        from tkinter import messagebox
        style = fp.Dashboard.style
        win = tk.Toplevel(self)
        win.title("Formula dashboard")
        win.configure(bg=PANEL)
        entries = []
        fields = [
            ("Pages in order", style["order"]),
            ("Swipe distance (5–50%)", round(style["swipe"]*100)),
            ("Return after seconds (0 off, max 120)",style["timeout"]),
            ("Brightness (20–100%)",round(style["brightness"]*100)),
            ("Accent + three LED colours", " ".join(f"{n:06X}" for n in [style["accent"],*style["lights"]]))]
        tk.Label(win,text="0 Race    1 Tyres    2 Temperatures    3 Damage    4 Strategy    5 Timing    6 Engine    7 MFD",
                 bg=PANEL,fg=FG).grid(row=0,columnspan=2,padx=16,pady=14)
        for i,(title,value) in enumerate(fields,1):
            tk.Label(win,text=title,bg=PANEL,fg=FG).grid(row=i,column=0,sticky="w",padx=12)
            field = tk.Entry(win,width=32,bg=BG,fg=FG,insertbackground=FG,relief="flat")
            field.insert(0,str(value))
            field.grid(row=i,column=1,padx=12,pady=4)
            entries.append(field)
        fahrenheit = tk.BooleanVar(value=style["fahrenheit"])
        warnings = tk.BooleanVar(value=style["warnings"])
        for i,(title,var) in enumerate([("Fahrenheit",fahrenheit),("Show warnings",warnings)]):
            tk.Checkbutton(win,text=title,variable=var,bg=PANEL,fg=FG,selectcolor=BG).grid(row=6,column=i)
        keyboard = tk.BooleanVar(value=style["keyboard"])
        tk.Checkbutton(win,text="Allow connected controllers to send keyboard keys to the focused window",
                       variable=keyboard,bg=PANEL,fg=FG,selectcolor=BG).grid(row=7,columnspan=2)
        tk.Label(win,text="Shift −/+  Q/W    DRS D    Radio R    ERS E    PIT P    MFD M\nBB +/−  J/K    DIFF +/−  I/U    MFD  Arrows and F1–F5\nERS dial   C / V     Volume down / up   Q / W",
                 bg=PANEL,fg=FG).grid(row=8,columnspan=2)
        def apply():
            try:
                order,swipe,timeout,level,colors = [field.get().strip() for field in entries]
                palette = [int(c.strip("#"),16) for c in colors.split()]
                fp.Dashboard.configure(dict(order=order,swipe=int(swipe)/100,timeout=int(timeout),
                    brightness=int(level)/100,accent=palette[0],lights=palette[1:],
                    fahrenheit=fahrenheit.get(),warnings=warnings.get(),keyboard=keyboard.get()))
            except (IndexError,ValueError) as exc:
                messagebox.showerror("Check dashboard settings",str(exc),parent=win)
                return
            self.controller_keyboard.set(keyboard.get())
            self._save_settings()
            win.destroy()
        tk.Button(win,text="Apply",command=apply,bg=CARD,fg=FG,relief="flat",padx=16,pady=6).grid(row=9,columnspan=2,pady=12)

    def _test_telemetry(self) -> None:
        fp.Dashboard.preview = time.monotonic()+15
        self.live_cfg.test_telemetry_start = time.perf_counter()

    def _test_rumble(self) -> None:
        self.live_cfg.test_rumble_until = time.perf_counter() + 0.45

    def _preview_laser(self) -> None:
        self._laser_preview_until = time.perf_counter() + 2.5

    def _laser_tick(self) -> None:
        if getattr(self, "_closing", False):
            return
        active_cfg = None
        for sl in self.players.values():
            if sl.live_cfg.laser_active and sl.live_cfg.laser_enabled:
                active_cfg = sl.live_cfg
                break
        if active_cfg is not None:
            self._laser_overlay.show_at_abs(
                active_cfg.laser_abs_x,
                active_cfg.laser_abs_y,
                color=active_cfg.laser_color,
                radius=active_cfg.laser_radius,
            )
            self.after(16, self._laser_tick)
            return
        now = time.perf_counter()
        if now < self._laser_preview_until:
            ang = (2.5 - (self._laser_preview_until - now)) * 3.8
            px = int(32767 + math.cos(ang) * 7500)
            py = int(32767 + math.sin(ang) * 5500)
            self._laser_overlay.show_at_abs(
                px,
                py,
                color=self.live_cfg.laser_color,
                radius=self.live_cfg.laser_radius,
            )
            self.after(16, self._laser_tick)
            return
        self._laser_overlay.hide()
        self.after(60, self._laser_tick)

    def _recenter(self) -> None:
        self.live_cfg.recenter_requested = True

    def _open_pointer_calibration(self) -> None:
        """Full-screen 2-corner (Top-Left -> Bottom-Right) calibration wizard for AbsMouse pointing."""
        cfg = self.live_cfg
        ov = tk.Toplevel(self)
        ov.title("Fastroller Pointer Calibration")
        ov.configure(bg="#020617")
        ov.attributes("-topmost", True)
        ov.attributes("-fullscreen", True)
        ov.attributes("-alpha", 0.94)
        ov.focus_force()

        sw = ov.winfo_screenwidth()
        sh = ov.winfo_screenheight()

        # Query real physical monitor resolution (bypasses Windows DPI scaling mismatch like 1536x864 on 1920x1080!)
        phys_w, phys_h = sw, sh
        if os.name == "nt":
            try:
                import ctypes
                from ctypes import wintypes

                class DEVMODEW(ctypes.Structure):
                    _fields_ = [
                        ("dmDeviceName", wintypes.WCHAR * 32),
                        ("dmSpecVersion", wintypes.WORD),
                        ("dmDriverVersion", wintypes.WORD),
                        ("dmSize", wintypes.WORD),
                        ("dmDriverExtra", wintypes.WORD),
                        ("dmFields", wintypes.DWORD),
                        ("dmPositionX", wintypes.LONG),
                        ("dmPositionY", wintypes.LONG),
                        ("dmDisplayOrientation", wintypes.DWORD),
                        ("dmDisplayFixedOutput", wintypes.DWORD),
                        ("dmColor", ctypes.c_short),
                        ("dmDuplex", ctypes.c_short),
                        ("dmYResolution", ctypes.c_short),
                        ("dmTTOption", ctypes.c_short),
                        ("dmCollate", ctypes.c_short),
                        ("dmFormName", wintypes.WCHAR * 32),
                        ("dmLogPixels", wintypes.WORD),
                        ("dmBitsPerPel", wintypes.DWORD),
                        ("dmPelsWidth", wintypes.DWORD),
                        ("dmPelsHeight", wintypes.DWORD),
                        ("dmDisplayFlags", wintypes.DWORD),
                        ("dmDisplayFrequency", wintypes.DWORD),
                    ]

                dm = DEVMODEW()
                dm.dmSize = ctypes.sizeof(DEVMODEW)
                if ctypes.windll.user32.EnumDisplaySettingsW(None, -1, ctypes.byref(dm)):
                    if dm.dmPelsWidth > 0 and dm.dmPelsHeight > 0:
                        phys_w, phys_h = int(dm.dmPelsWidth), int(dm.dmPelsHeight)
            except Exception:
                pass
        dpi_pct = int(round((phys_w / max(1, sw)) * 100.0 / 25.0) * 25) if phys_w > sw else 100
        res_label = f"{phys_w}×{phys_h}" + (f" ({dpi_pct}% DPI)" if dpi_pct != 100 else "")

        canvas = tk.Canvas(ov, bg="#020617", highlightthickness=0, width=sw, height=sh)
        canvas.pack(fill="both", expand=True)

        state = {
            "mode": cfg.pointer_cal_mode if cfg.pointer_cal_mode in ("4pt", "2pt") else "4pt",
            "step": 0,
            "rays": [],
            "yaw_tl": cfg.pointer_yaw_tl,
            "gx_tl": cfg.pointer_gx_tl,
            "gy_tl": cfg.pointer_gy_tl,
            "prev_btn": cfg.pointer_live_btn,
            "alive": True,
        }

        def corner_list() -> List[Tuple[str, int, int]]:
            if state["mode"] == "4pt":
                return [
                    ("TOP-LEFT", 28, 28),
                    ("TOP-RIGHT", sw - 28, 28),
                    ("BOTTOM-RIGHT", sw - 28, sh - 28),
                    ("BOTTOM-LEFT", 28, sh - 28),
                ]
            return [
                ("TOP-LEFT", 28, 28),
                ("BOTTOM-RIGHT", sw - 28, sh - 28),
            ]

        def draw_target() -> None:
            canvas.delete("all")
            corners = corner_list()
            total = len(corners)
            idx = min(state["step"], total - 1)
            cname, tx, ty = corners[idx]
            mode_tag = "4-Corner Projector (Side-Angle Safe)" if state["mode"] == "4pt" else "2-Corner Quick (Front)"
            title = f"STEP {idx + 1} OF {total}  —  Aim the phone's TOP EDGE at {cname}"
            live_ray = cfg.pointer_live_ray
            slot_connected = self._active_slot().is_running()
            if not slot_connected and live_ray is None:
                sensor_str = "⚠ Phone NOT connected! Connect in Slideshow / Pointing Mouse first."
                sensor_col = "#f87171"
            elif live_ray is not None:
                sensor_str = f"3D Ray ✓   ({live_ray[0]:+.2f}, {live_ray[1]:+.2f}, {live_ray[2]:+.2f})"
                sensor_col = "#34d399"
            else:
                sensor_str = f"Gyro Fallback   Yaw: {math.degrees(cfg.pointer_live_yaw):+5.1f}°   GX: {math.degrees(cfg.pointer_live_gx):+5.1f}°"
                sensor_col = "#fbbf24"
            if state["rays"] and live_ray is not None:
                dot = max(-1.0, min(1.0, sum(a * b for a, b in zip(state["rays"][0], live_ray))))
                delta_str = f"Angle from TL: {math.degrees(math.acos(dot)):5.1f}°   |   Captured: {len(state['rays'])}/{total}"
            elif idx > 0:
                dy_deg = math.degrees(abs(cfg.pointer_live_yaw - state["yaw_tl"]))
                dp_deg = math.degrees(math.hypot(cfg.pointer_live_gx - state["gx_tl"], cfg.pointer_live_gy - state["gy_tl"]))
                delta_str = f"Span from TL: Yaw Δ={dy_deg:4.1f}°  Pitch Δ={dp_deg:4.1f}°"
            else:
                delta_str = "Aim top edge (mic jack) straight at the crosshair like a real laser beam."

            # Draw faint markers for already-captured corners
            for ci, (_, mx, my) in enumerate(corners[:idx]):
                canvas.create_oval(mx - 10, my - 10, mx + 10, my + 10, outline="#34d399", width=2)
                canvas.create_text(mx, my + (24 if my < 100 else -24), text=f"#{ci + 1} ✓", fill="#34d399", font=("Segoe UI", 9, "bold"))

            # Glowing active crosshair reticle
            canvas.create_oval(tx - 26, ty - 26, tx + 26, ty + 26, outline="#f8fafc", width=3)
            canvas.create_oval(tx - 8, ty - 8, tx + 8, ty + 8, fill="#f87171", outline="")
            canvas.create_line(tx - 40, ty, tx + 40, ty, fill="#f8fafc", width=2)
            canvas.create_line(tx, ty - 40, tx, ty + 40, fill="#f8fafc", width=2)

            # Center instruction card
            cx, cy = sw // 2, sh // 2
            canvas.create_rectangle(cx - 380, cy - 132, cx + 380, cy + 128, fill="#101013", outline="#2e2e36", width=2)
            canvas.create_text(cx, cy - 102, text=mode_tag, fill="#38bdf8", font=("Segoe UI", 9, "bold"))
            canvas.create_text(cx, cy - 72, text=title, fill="#e4e4e7", font=("Segoe UI", 14, "bold"))
            canvas.create_text(cx, cy - 36, text="Tap LASER / Left on phone   OR   press SPACE / ENTER   OR   click Capture below", fill="#94a3b8", font=("Segoe UI", 10))
            canvas.create_text(cx, cy - 2, text=f"Screen: {res_label}   |   {sensor_str}", fill=sensor_col, font=("Consolas", 10, "bold"))
            canvas.create_text(cx, cy + 26, text=delta_str, fill="#d4d4d8", font=("Consolas", 10, "bold"))
            cal_txt, _cal_col = self._laser_cal_status_text(cfg)
            canvas.create_text(cx, cy + 50, text=f"{cal_txt}   |   Press ESC to cancel", fill="#64748b", font=("Segoe UI", 9))

        def close_ov(_e=None) -> None:
            state["alive"] = False
            try:
                ov.destroy()
            except Exception:
                pass

        def set_mode(new_mode: str) -> None:
            if new_mode not in ("4pt", "2pt"):
                return
            state["mode"] = new_mode
            state["step"] = 0
            state["rays"] = []
            draw_target()

        def reset_defaults() -> None:
            cfg.pointer_calibrated = False
            cfg.pointer_cal_rays = []
            cfg.pointer_ray_center = None
            cfg._ray_cache_key = None
            cfg.pointer_yaw_tl, cfg.pointer_yaw_br = 0.40, -0.40
            cfg.pointer_gx_tl, cfg.pointer_gy_tl = 0.0, 0.30
            cfg.pointer_gx_br, cfg.pointer_gy_br = 0.0, -0.30
            self._schedule_save()
            close_ov()
            messagebox.showinfo("Pointer Reset", "Reset laser / pointing mouse calibration to natural defaults.")

        def capture(_e=None) -> None:
            if not state["alive"]:
                return
            corners = corner_list()
            total = len(corners)
            live_ray = cfg.pointer_live_ray
            if live_ray is not None:
                state["rays"].append(tuple(live_ray))
                if state["step"] + 1 < total:
                    state["step"] += 1
                    draw_target()
                    return
                # Finalize 3D ray calibration!
                rays = state["rays"]
                cfg.pointer_cal_rays = rays
                cfg.pointer_cal_mode = state["mode"]
                cfg._ray_cache_key = None
                cache = fp._get_ray_projection_cache(cfg)
                if cache is None:
                    messagebox.showwarning(
                        "Corners Invalid / Too Close",
                        "Could not solve screen plane from those corners.\n"
                        "Sweep clearly around each corner target (TL → TR → BR → BL) with the phone's top edge aimed straight at the reticle.",
                        parent=ov,
                    )
                    state["step"] = 0
                    state["rays"] = []
                    draw_target()
                    return
                cfg.pointer_calibrated = True
                self._refresh_slide_cal_label()
                self._schedule_save()
                close_ov()
                kind_lbl = "4-Corner Projector Homography (side-angle corrected!)" if state["mode"] == "4pt" else "2-Corner Tangent Plane"
                messagebox.showinfo(
                    "Laser / Pointer Calibrated!",
                    f"Saved {kind_lbl} for {res_label}.\n"
                    "The imaginary laser now fires straight out of the top center of your phone!",
                )
                return

            # Legacy gyro fallback (older phone app without GAME_ROTATION_VECTOR)
            if state["step"] == 0:
                state["yaw_tl"] = float(cfg.pointer_live_yaw)
                state["gx_tl"] = float(cfg.pointer_live_gx)
                state["gy_tl"] = float(cfg.pointer_live_gy)
                state["step"] = 1
                state["mode"] = "2pt"
                draw_target()
            else:
                y_br = float(cfg.pointer_live_yaw)
                gx_br = float(cfg.pointer_live_gx)
                gy_br = float(cfg.pointer_live_gy)
                yaw_span = abs(y_br - state["yaw_tl"])
                pitch_span = math.hypot(gx_br - state["gx_tl"], gy_br - state["gy_tl"])
                if yaw_span < 0.06 or pitch_span < 0.06:
                    messagebox.showwarning(
                        "Angles Too Close",
                        f"Measured Yaw Δ={math.degrees(yaw_span):.1f}°, Pitch Δ={math.degrees(pitch_span):.1f}°.\n"
                        "Connect your phone in 'Slideshow' or 'Pointing Mouse' mode and clearly sweep TL → BR.",
                        parent=ov,
                    )
                    state["step"] = 0
                    draw_target()
                    return
                cfg.pointer_yaw_tl = state["yaw_tl"]
                cfg.pointer_yaw_br = y_br
                cfg.pointer_gx_tl = state["gx_tl"]
                cfg.pointer_gy_tl = state["gy_tl"]
                cfg.pointer_gx_br = gx_br
                cfg.pointer_gy_br = gy_br
                cfg.pointer_cal_mode = "2pt"
                cfg.pointer_cal_rays = []
                cfg.pointer_calibrated = True
                self._refresh_slide_cal_label()
                self._schedule_save()
                close_ov()
                messagebox.showinfo(
                    "Pointer Calibrated!",
                    f"Saved gyro-vector calibration for {res_label}:\n"
                    f"  Horizontal Yaw span: {math.degrees(yaw_span):.1f}°\n"
                    f"  Vertical Pitch span: {math.degrees(pitch_span):.1f}°",
                )

        # Floating buttons in center card
        bf = tk.Frame(ov, bg="#101013")
        bf.place(relx=0.5, rely=0.5, y=80, anchor="center")
        tk.Button(bf, text="Capture Corner (SPACE)", bg=GREEN, fg=FG, relief="flat", font=("Segoe UI", 10, "bold"), padx=14, pady=4, command=capture).pack(side="left", padx=5)
        tk.Button(bf, text="4-Corner (Projector)", bg="#0c4a6e", fg="#e0f2fe", relief="flat", font=("Segoe UI", 9, "bold"), padx=10, pady=4, command=lambda: set_mode("4pt")).pack(side="left", padx=4)
        tk.Button(bf, text="2-Corner (Quick)", bg=CARD, fg=FG, relief="flat", font=("Segoe UI", 9), padx=10, pady=4, command=lambda: set_mode("2pt")).pack(side="left", padx=4)
        tk.Button(bf, text="Reset", bg=BORDER, fg=FG, relief="flat", font=("Segoe UI", 9), padx=10, pady=4, command=reset_defaults).pack(side="left", padx=4)
        tk.Button(bf, text="Cancel (ESC)", bg=RED, fg=FG, relief="flat", font=("Segoe UI", 9, "bold"), padx=10, pady=4, command=close_ov).pack(side="left", padx=4)

        ov.bind("<space>", capture)
        ov.bind("<Return>", capture)
        ov.bind("<Escape>", close_ov)
        ov.protocol("WM_DELETE_WINDOW", close_ov)

        def poll() -> None:
            if not state["alive"]:
                return
            btn_now = bool(cfg.pointer_live_btn)
            if btn_now and not state["prev_btn"]:
                capture()
                if not state["alive"]:
                    return
            state["prev_btn"] = btn_now
            draw_target()
            ov.after(50, poll)

        poll()

    def _adb_poll_loop(self) -> None:
        while not self._closing:
            if not self.adb_path:
                txt, col = "ADB: not found", AMBER
            else:
                devs = fp.list_adb_devices(self.adb_path)
                if not devs:
                    txt, col = "USB ADB: no phone detected (plug in with USB Debugging ON)", MUTED
                else:
                    # Auto-fetch friendly phone name once per unknown connected serial
                    for s, st in devs:
                        if st == "device" and s not in self._phone_names:
                            friendly = fp.get_adb_device_name(self.adb_path, s)
                            if friendly:
                                self._phone_names[s] = friendly
                                self._phone_list_dirty = True
                                self._save_needed = True
                    desc = ", ".join(f"{self._phone_label(s)} ({st})" for s, st in devs)
                    col = "#34d399" if any(st == "device" for _s, st in devs) else AMBER
                    txt = f"USB ADB: {desc}"
            with self._state_lock:
                self._adb_status_text = txt
                self._adb_status_color = col
                if self.adb_path:
                    prev_map = dict(self._adb_connected_map)
                    self._adb_connected_map = dict(devs)
                    new_serials = [s for s, _st in devs]
                    if new_serials != self._known_adb_serials:
                        self._known_adb_serials = new_serials
                        self._phone_list_dirty = True
                    newly_ready = [s for s, st in devs if st == "device" and prev_map.get(s) != "device"]
                else:
                    newly_ready = []
            for s in newly_ready:
                self._schedule_auto_adb_sync(s, force=True)
            # Trigger seamless Wi-Fi → USB fall-forward if enabled
            if hasattr(self, "var_usb_auto_return") and self.var_usb_auto_return.get():
                ready_set = {s for s, st in devs if st == "device"} if self.adb_path else set()
                if ready_set:
                    for psl in self.players.values():
                        if psl.is_running() and psl.conn_mode == "usb" and psl.on_wifi_fallback:
                            want_s = None if psl.serial in ("", "auto") else psl.serial
                            if not want_s and psl.active_serial:
                                want_s = psl.active_serial
                            if want_s:
                                # Only fall forward when THIS slot's exact phone is plugged back in!
                                if want_s in ready_set:
                                    psl.return_to_usb_event.set()
                            else:
                                taken = self._other_active_usb_serials(psl.slot_id)
                                if ready_set - taken:
                                    psl.return_to_usb_event.set()
            time.sleep(2.0)

    def _other_active_usb_serials(self, exclude_slot_id: int) -> set:
        out = set()
        for other in self.players.values():
            if other.slot_id == exclude_slot_id or not other.is_running():
                continue
            if other.active_serial and other.conn_mode == "usb" and not other.on_wifi_fallback:
                out.add(other.active_serial)
        return out

    def _schedule_auto_adb_sync(self, serial: str, force: bool = False) -> None:
        if not self.adb_path or not serial or serial == "default":
            return
        now_t = time.time()
        with self._state_lock:
            if serial in self._syncing_serials:
                return
            if not force and (now_t - self._last_sync_ts.get(serial, 0.0)) < 10.0:
                return
            self._syncing_serials.add(serial)

        def _bg() -> None:
            try:
                local_dir = self._lm_phone_dir(serial)
                pushed, pulled, _msg = fp.sync_layouts_with_adb(self.adb_path, serial, local_dir, PHONE_REMOTE_LAYOUT_DIR)
                with self._state_lock:
                    self._last_sync_ts[serial] = time.time()
                    if pulled > 0:
                        self._phone_list_dirty = True
                    if pushed > 0 or pulled > 0:
                        self._adb_status_text = f"USB ADB: {self._phone_label(serial)} (synced +{pushed}/-{pulled} layouts)"
            finally:
                with self._state_lock:
                    self._syncing_serials.discard(serial)

        threading.Thread(target=_bg, daemon=True).start()

    def _start_connection(self, slot_id: Optional[int] = None) -> None:
        sid = self.active_slot_id if slot_id is None else slot_id
        sl = self.players[sid]
        if sl.is_running() or sid in self.iphone.sessions or sid in self.iphone.pending:
            return
        if sid == self.active_slot_id:
            self._sync_cfg()
            self._sync_slot_conn_fields()
        local_port = int(sl.local_port)
        remote_port = int(sl.remote_port or 3141)
        mode = sl.conn_mode
        ip = sl.ip.strip()
        target_serial = None if sl.serial in ("", "auto") else sl.serial
        if mode=="tether":
            import ipaddress
            try:
                addr=ipaddress.IPv4Address(ip)
                if not addr.is_private or addr.is_loopback or addr.is_unspecified: raise ValueError()
            except ValueError:
                messagebox.showerror("USB tethering","Enable USB tethering on Android. Tap Refresh in Fastroller Connect and enter the tether address under Phone IP.")
                return
        if mode == "wifi" and not ip:
            messagebox.showerror("Missing IP", f"Enter Player {sid}'s phone Wi-Fi IP address.")
            return

        sl.stop_event.clear()
        if sid == self.active_slot_id:
            self.btn_connect.config(state="disabled")
            self.btn_disconnect.config(state="normal")
        self._set_slot_status(sid, "CONNECTING...", AMBER)

        def worker() -> None:
            args = argparse.Namespace(
                host=None if mode == "usb" else ip,
                port=local_port,
                adb=self.adb_path,
                tilt_angle=sl.live_cfg.tilt_angle,
                rot_angle=sl.live_cfg.rot_angle,
                gamma=sl.live_cfg.gamma,
                deadzone=sl.live_cfg.deadzone,
                mouse_sensitivity=1.0,
                swap_sticks=sl.live_cfg.swap_sticks,
                stats=False,
            )

            def on_state(mode_label: str, frame: fp.FrameData, hz: float) -> None:
                if self._in_tray:
                    return
                lx, ly, rx, ry, lt, rt = fp.resolve_xbox_axes(frame, sl.live_cfg.swap_sticks)
                btns = fp.resolve_xbox_buttons(frame)
                with self._state_lock:
                    sl.last_mode = mode_label
                    sl.last_hz = hz
                    sl.last_has_gyro = frame.contains_gyro
                    sl.last_has_steer_sw = frame.has_steer_switch
                    sl.last_steer_on = frame.steer_enabled
                    sl.last_axes = [lx, ly, rx, ry, lt * 2.0 - 1.0, rt * 2.0 - 1.0]
                    sl.last_btns = btns
                    if frame.tp_click:
                        sl.last_tp_text = "TP: CLICK"
                    elif frame.tp_f1 and frame.tp_f2:
                        sl.last_tp_text = f"TP2: {frame.tp_f1[0]},{frame.tp_f1[1]}"
                    elif frame.tp_f1:
                        sl.last_tp_text = f"TP1: {frame.tp_f1[0]},{frame.tp_f1[1]}"
                    else:
                        sl.last_tp_text = "TP: --"
                    sl.status_text = "CONNECTED"
                    sl.status_color = "#34d399"

            def _valid_ipv4(cand: str) -> bool:
                parts = cand.strip().split(".")
                if len(parts) != 4:
                    return False
                try:
                    nums = [int(p) for p in parts]
                except ValueError:
                    return False
                return all(0 <= n <= 255 for n in nums) and cand.strip() not in ("0.0.0.0", "127.0.0.1")

            def _set_ui_mode(target_mode: str, display_ip: str = "") -> None:
                def _apply() -> None:
                    if sid != self.active_slot_id:
                        return
                    self.conn_mode.set(target_mode)
                    if target_mode == "wifi" and display_ip:
                        cur_box = self.entry_ip.get().strip()
                        if not _valid_ipv4(cur_box):
                            self.entry_ip.delete(0, "end")
                            self.entry_ip.insert(0, display_ip)
                    self._update_transport_visibility()
                try:
                    self.after(0, _apply)
                except Exception:
                    pass

            pad_holder: Dict[str, object] = {"xbox": None, "ds4": None}
            on_wifi_fallback = False
            sl.on_wifi_fallback = False
            had_usb_connect = False
            switching_to_usb = False

            def _get_fallback_ip() -> Optional[str]:
                if not (hasattr(self, "var_usb_wifi_fallback") and self.var_usb_wifi_fallback.get()):
                    return None
                for cand in (sl.live_cfg.phone_wifi_ip, ip):
                    if cand and _valid_ipv4(cand):
                        return cand.strip()
                return None

            def _pick_adb_serial() -> Optional[str]:
                # 1. Explicit serial chosen by user, OR this slot's already-bound phone (never steal another slot's phone!)
                pinned = target_serial or (sl.active_serial or None)
                if pinned:
                    return fp.try_setup_adb(self.adb_path, local_port, remote_port=remote_port, serial=pinned)
                # 2. First-time auto connect: exclude serials already owned by other running USB slots
                return fp.try_setup_adb(
                    self.adb_path,
                    local_port,
                    remote_port=remote_port,
                    serial=None,
                    exclude_serials=self._other_active_usb_serials(sid),
                )

            try:
                while not sl.stop_event.is_set():
                    use_wifi_now = (mode in ("wifi","tether")) or on_wifi_fallback
                    if use_wifi_now:
                        fb_ip = ip if mode in ("wifi","tether") else (_get_fallback_ip() or "")
                        if not fb_ip:
                            on_wifi_fallback = False
                            sl.on_wifi_fallback = False
                            _set_ui_mode("usb")
                            continue
                        target = fb_ip
                        connect_port = remote_port
                        if on_wifi_fallback:
                            self._set_slot_status(sid, f"USB LOST → WIFI ({fb_ip})...", AMBER)
                            _set_ui_mode("wifi", fb_ip)
                            sl.return_to_usb_event.clear()
                    else:
                        serial = _pick_adb_serial()
                        if not serial:
                            fb_ip = _get_fallback_ip() if had_usb_connect else None
                            if fb_ip:
                                on_wifi_fallback = True
                                sl.on_wifi_fallback = True
                                switching_to_usb = False
                                continue
                            switching_to_usb = False
                            wait_s = target_serial or sl.active_serial
                            wait_msg = f"WAITING FOR {self._phone_label(wait_s)}..." if wait_s else "WAITING FOR USB PHONE..."
                            self._set_slot_status(sid, wait_msg, AMBER)
                            sl.stop_event.wait(0.8)
                            continue
                        sl.active_serial = serial
                        self._schedule_auto_adb_sync(serial, force=False)
                        if switching_to_usb:
                            self._set_slot_status(sid, "USB BACK → CONNECTING ADB...", AMBER)
                            sl.stop_event.wait(0.15)
                        target = "127.0.0.1"
                        connect_port = local_port
                        had_usb_connect = True
                        sl.return_to_usb_event.clear()
                        _set_ui_mode("usb")
                    try:
                        sync_dir = self._lm_phone_dir(self._lm_phone_var.get() or "default")
                        handoff_ev = sl.return_to_usb_event if (on_wifi_fallback and mode == "usb") else None
                        conn_to = 1.8 if (on_wifi_fallback or switching_to_usb) else 2.5
                        fp.run_session(
                            target,
                            connect_port,
                            args,
                            stop_event=sl.stop_event,
                            live_cfg=sl.live_cfg,
                            on_state=on_state,
                            telemetry_listener=self.telemetry_listener,
                            sync_layouts_dir=sync_dir,
                            pad_holder=pad_holder,
                            handoff_event=handoff_ev,
                            connect_timeout=conn_to,
                        )
                        switching_to_usb = False
                        if sl.stop_event.is_set():
                            break
                        # Clean fall-forward back to USB (ADB) when THIS slot's phone cable returned!
                        if on_wifi_fallback and sl.return_to_usb_event.is_set():
                            sl.return_to_usb_event.clear()
                            if hasattr(self, "var_usb_auto_return") and self.var_usb_auto_return.get():
                                serial_chk = _pick_adb_serial()
                                if serial_chk:
                                    sl.active_serial = serial_chk
                                    on_wifi_fallback = False
                                    sl.on_wifi_fallback = False
                                    switching_to_usb = True
                                    _set_ui_mode("usb")
                                    self._set_slot_status(sid, "USB BACK → CONNECTING ADB...", AMBER)
                                    continue
                        # Session ended unexpectedly (e.g. USB cable pulled!) — try instant Wi-Fi fallback
                        if mode == "usb" and not on_wifi_fallback:
                            serial_chk = _pick_adb_serial()
                            fb_ip = _get_fallback_ip()
                            if not serial_chk and fb_ip:
                                on_wifi_fallback = True
                                sl.on_wifi_fallback = True
                                switching_to_usb = False
                                _set_ui_mode("wifi", fb_ip)
                                self._set_slot_status(sid, f"USB LOST → WIFI ({fb_ip})...", AMBER)
                                continue
                    except Exception as exc:
                        if not sl.stop_event.is_set():
                            if mode == "usb" and not on_wifi_fallback:
                                serial_chk = _pick_adb_serial()
                                fb_ip = _get_fallback_ip()
                                if not serial_chk and fb_ip:
                                    on_wifi_fallback = True
                                    sl.on_wifi_fallback = True
                                    switching_to_usb = False
                                    _set_ui_mode("wifi", fb_ip)
                                    self._set_slot_status(sid, f"USB LOST → WIFI ({fb_ip})...", AMBER)
                                    continue
                                if switching_to_usb:
                                    self._set_slot_status(sid, "USB BACK → CONNECTING ADB...", AMBER)
                                    sl.stop_event.wait(0.35)
                                    continue
                            elif on_wifi_fallback:
                                if hasattr(self, "var_usb_auto_return") and self.var_usb_auto_return.get():
                                    serial_chk = _pick_adb_serial()
                                    if serial_chk:
                                        sl.active_serial = serial_chk
                                        on_wifi_fallback = False
                                        sl.on_wifi_fallback = False
                                        switching_to_usb = True
                                        _set_ui_mode("usb")
                                        self._set_slot_status(sid, "USB BACK → CONNECTING ADB...", AMBER)
                                        continue
                                fb_ip = _get_fallback_ip() or target
                                self._set_slot_status(sid, f"USB LOST → WIFI ({fb_ip})...", AMBER)
                                sl.stop_event.wait(0.5)
                                continue
                            self._set_slot_status(sid, f"RETRYING ({str(exc)[:32]})", AMBER)
                            sl.stop_event.wait(0.6)
            finally:
                sl.on_wifi_fallback = False
                sl.active_serial = ""
                for key in ("xbox", "ds4"):
                    pad = pad_holder.get(key)
                    if pad is not None:
                        try:
                            pad.close()  # type: ignore[union-attr]
                        except Exception:
                            pass
                        pad_holder[key] = None
                if on_wifi_fallback and mode == "usb":
                    _set_ui_mode("usb")
            self._set_slot_status(sid, "DISCONNECTED", MUTED)
            with self._state_lock:
                sl.last_hz = 0.0
                sl.last_mode = "Idle"

        sl.worker_thread = threading.Thread(target=worker, daemon=True)
        sl.worker_thread.start()
        if hasattr(self, "var_mic_autostart") and self.var_mic_autostart.get() and hasattr(self, "_mic_rx") and not self._mic_rx.is_running():
            self._toggle_mic()
        self._update_player_bar()

    def _stop_connection(self, slot_id: Optional[int] = None) -> None:
        sid = self.active_slot_id if slot_id is None else slot_id
        sl = self.players[sid]
        self.iphone.disconnect(sid)
        sl.stop_event.set()
        if sid == self.active_slot_id:
            self.btn_connect.config(state="normal")
            self.btn_disconnect.config(state="disabled")
        self._set_slot_status(sid, "DISCONNECTED", MUTED)
        self._update_player_bar()

    def _set_slot_status(self, slot_id: int, text: str, color: str) -> None:
        with self._state_lock:
            self.players[slot_id].status_text = text
            self.players[slot_id].status_color = color

    def _ui_tick(self) -> None:
        # Drain native Windows System Tray actions safely on the main Tk thread
        while True:
            try:
                act = self._tray_queue.get_nowait()
            except queue.Empty:
                break
            if act == "show":
                self._restore_from_tray()
            elif act == "recenter":
                self._recenter()
            elif act == "toggle_laser":
                new_val = not self.live_cfg.laser_enabled
                self.live_cfg.laser_enabled = new_val
                if hasattr(self, "var_laser_en"):
                    self.var_laser_en.set(new_val)
                self._schedule_save()
            elif act == "exit":
                self._force_exit()
                return

        # Drain QR Wi-Fi auto-pairing events safely on the main Tk thread
        while True:
            try:
                qr_ip, qr_slot = self._qr_queue.get_nowait()
            except queue.Empty:
                break
            if qr_slot in self.players:
                self._select_player_slot(qr_slot)
                sl_q = self.players[qr_slot]
                sl_q.live_cfg.phone_wifi_ip = qr_ip
                sl_q.ip = qr_ip
                sl_q.conn_mode = "wifi"
                self.conn_mode.set("wifi")
                self.entry_ip.delete(0, "end")
                self.entry_ip.insert(0, qr_ip)
                self._update_transport_visibility()
                self._render_qr_card()
                if not sl_q.is_running():
                    self._start_connection(qr_slot)

        # Drain GitHub auto-updater events safely on the main Tk thread
        while True:
            try:
                ev = self._update_queue.get_nowait()
            except queue.Empty:
                break
            self._handle_update_event(ev)

        sl = self._active_slot()
        with self._state_lock:
            st = sl.status_text
            sc = sl.status_color
            mode = sl.last_mode
            hz = sl.last_hz
            axes = list(sl.last_axes)
            btns = list(sl.last_btns)
            has_gyro = sl.last_has_gyro
            has_sw = sl.last_has_steer_sw
            steer_on = sl.last_steer_on
            tp_txt = sl.last_tp_text
            adb_txt = self._adb_status_text
            adb_col = self._adb_status_color
            refresh_phones = self._phone_list_dirty
            self._phone_list_dirty = False
            do_save = self._save_needed
            self._save_needed = False

        if refresh_phones:
            self._lm_refresh_phone_list()
            self._refresh_usb_phone_combo()
            self._render_qr_card()
        if do_save:
            self._schedule_save()

        # Skip heavy GUI redraws while hidden in the tray (~0% background CPU)
        if self._in_tray:
            self.after(150, self._ui_tick)
            return

        self._update_player_bar()
        if st == "CONNECTED":
            tr = str(sl.live_cfg.active_transport or "")
            if tr == "iPhone":
                pill_txt, pill_col = f"P{sl.slot_id}: CONNECTED · Phone web", "#38bdf8"
            elif sl.conn_mode == "tether":
                pill_txt, pill_col = f"P{sl.slot_id}: CONNECTED · USB TETHER ({tr})", "#34d399"
            elif tr == "TCP (USB)" or (not sl.on_wifi_fallback and sl.conn_mode == "usb" and tr == "--"):
                pill_txt = f"P{sl.slot_id}: CONNECTED · USB (ADB)"
                pill_col = "#34d399"
            elif tr == "UDP":
                tag = "WI-FI FALLBACK (UDP)" if (sl.conn_mode == "usb" and sl.on_wifi_fallback) else "WI-FI (UDP)"
                pill_txt = f"P{sl.slot_id}: CONNECTED · {tag}"
                pill_col = "#38bdf8"
            elif tr == "TCP":
                tag = "WI-FI FALLBACK (TCP)" if (sl.conn_mode == "usb" and sl.on_wifi_fallback) else "WI-FI (TCP)"
                pill_txt = f"P{sl.slot_id}: CONNECTED · {tag}"
                pill_col = "#38bdf8"
            else:
                pill_txt = f"P{sl.slot_id}: CONNECTED"
                pill_col = sc
            self.lbl_status_pill.config(text=pill_txt, fg=pill_col)
        else:
            self.lbl_status_pill.config(text=f"P{sl.slot_id}: {st}", fg=sc)
        self.lbl_adb.config(text=adb_txt, fg=adb_col)
        self.lbl_mode.config(text=f"P{sl.slot_id} Mode: {mode}")
        self.lbl_gyro_badge.config(text="GYRO: READY" if has_gyro else "GYRO: --", fg="#34d399" if has_gyro else MUTED)
        if has_sw and not steer_on:
            self.lbl_steer_badge.config(text="STEER: OFF", fg=AMBER)
        else:
            self.lbl_steer_badge.config(text="STEER: ON", fg="#34d399")
        if hasattr(self, "_mic_rx") and hasattr(self, "lbl_mic_status"):
            mst = self._mic_rx.status_text
            msc = self._mic_rx.status_color
            self.lbl_mic_status.config(text=mst, fg=msc)
            if hasattr(self, "lbl_mic_inline"):
                short_m = "OFF" if not self._mic_rx.is_running() else ("MUTED" if self._mic_rx.muted else (f"LIVE {self._mic_rx.sample_rate // 1000}kHz" if self._mic_rx.sample_rate else "WAITING"))
                self.lbl_mic_inline.config(text=f"VB-CABLE Mic ({short_m})", fg=AMBER if self._mic_rx.muted else msc)
            if hasattr(self, "lbl_cam_mic_status"):
                self.lbl_cam_mic_status.config(text=f"Mic: {mst}", fg=AMBER if self._mic_rx.muted else msc)
            w = max(1, self.mic_vu_canvas.winfo_width())
            lv = 0.0 if (not self._mic_rx.is_running() or self._mic_rx.muted) else max(0.0, min(1.0, self._mic_rx.level))
            col_vu = "#ef4444" if lv > 0.85 else ("#f59e0b" if lv > 0.65 else "#34d399")
            self.mic_vu_canvas.coords(self._mic_vu_rect, 0, 0, int(w * lv), 18)
            self.mic_vu_canvas.itemconfig(self._mic_vu_rect, fill=col_vu)
        if hasattr(self, "_cam_rx") and self._cam_rx.last_photo_seq != getattr(self, "_cam_photo_seq", 0):
            self._cam_photo_seq = self._cam_rx.last_photo_seq
            st_p = self._cam_rx.last_photo_status
            if st_p:
                if hasattr(self, "lbl_cam_photo_status"):
                    pcol = AMBER if "error" in st_p.lower() or "enable" in st_p.lower() else "#34d399"
                    self.lbl_cam_photo_status.config(text=st_p, fg=pcol)
                self._show_photo_toast(st_p, self._cam_rx.last_photo_path, self._cam_rx.last_photo_thumb_png)
        if hasattr(self, "lbl_tp_badge"):
            self.lbl_tp_badge.config(text=tp_txt, fg="#d4d4d8" if tp_txt != "TP: --" else MUTED)
        if hasattr(self, "lbl_net_badge"):
            net = sl.live_cfg.active_transport
            if net == "UDP":
                self.lbl_net_badge.config(text="UDP", fg="#34d399")
            elif net == "TCP (USB)":
                self.lbl_net_badge.config(text="USB", fg="#e4e4e7")
            elif net == "TCP":
                self.lbl_net_badge.config(text="TCP", fg=AMBER)
            elif sl.conn_mode == "wifi":
                self.lbl_net_badge.config(text=f"{sl.live_cfg.transport_mode.upper()}: --", fg=MUTED)
            else:
                self.lbl_net_badge.config(text="USB: --", fg=MUTED)
        if hasattr(self, "ver_banner"):
            v_notice = sl.live_cfg.version_notice
            v_incompat = sl.live_cfg.version_incompatible
            if v_notice:
                bg_b = "#450a0a" if v_incompat else "#451a03"
                bd_b = "#ef4444" if v_incompat else "#f59e0b"
                fg_b = "#fecaca" if v_incompat else "#fde68a"
                bt_bg = "#7f1d1d" if v_incompat else "#78350f"
                self.ver_banner.config(bg=bg_b, highlightbackground=bd_b)
                self.lbl_ver_notice.config(text=f"⚠ {v_notice}", bg=bg_b, fg=fg_b)
                self.btn_ver_upd.config(bg=bt_bg, fg=fg_b)
                if not self._ver_banner_shown:
                    self.ver_banner.pack(fill="x", pady=(0, 8), before=self.stats_card)
                    self._ver_banner_shown = True
                if v_incompat and v_notice != self._last_incompat_notice:
                    self._last_incompat_notice = v_notice
                    messagebox.showwarning("Incompatible Version", v_notice)
            else:
                self._last_incompat_notice = ""
                if self._ver_banner_shown:
                    self.ver_banner.pack_forget()
                    self._ver_banner_shown = False

        if hz > 0.1:
            jit = min(999.9, max(0.0, sl.live_cfg.jitter_ms))
            hz_c = min(999.9, max(0.0, hz))
            ms_c = min(999.9, 1000.0 / hz)
            self.lbl_hz.config(text=f"{hz_c:5.1f} Hz ({ms_c:5.1f} ms ±{jit:5.1f})")
        else:
            self.lbl_hz.config(text="  0.0 Hz ( --.- ms ± --.-)")
        # Render ONLY the currently selected player slot's visualizer (zero extra draw cost for idle slots)
        self._draw_xbox_viz(axes, btns)
        self._draw_tel_strip()
        self.after(33, self._ui_tick)

    def _draw_tel_strip(self) -> None:
        if not hasattr(self, "tel_canvas"):
            return
        c = self.tel_canvas
        c.delete("all")
        w = max(150, c.winfo_width())
        h = max(10, c.winfo_height())
        snap = self.telemetry_listener.snapshot() if self.live_cfg.telemetry_enabled else fp.F1TelemetryState()
        demo_on = self.live_cfg.test_telemetry_start > 0.0
        if demo_on:
            el = time.perf_counter() - self.live_cfg.test_telemetry_start
            if el <= 3.2:
                ph = el / 3.2
                pct = int((ph * 3.0 % 1.0) * 100)
                snap = fp.F1TelemetryState(
                    active=True,
                    speed=int(120 + ph * 195),
                    gear=min(7, 3 + int(ph * 4)),
                    rpm_pct=pct,
                    rpm_bits=(1 << min(15, int(round(pct / 100.0 * 15)))) - 1,
                    drs_active=(phase := (ph >= 0.55)),
                    drs_allowed=(ph >= 0.3),
                    ers_pct=int(max(12, 92 - ph * 60)),
                    ers_mode=3 if phase else 1,
                    on_curb=(1.2 <= el <= 1.55),
                )
            else:
                self.live_cfg.test_telemetry_start = 0.0
                demo_on = False
        gap = 3
        lw = (w - gap * 14) / 15.0
        for i in range(15):
            lit = snap.active and (
                ((snap.rpm_bits & (1 << i)) != 0) if snap.rpm_bits else (snap.rpm_pct >= ((i + 1) * 100 // 16))
            )
            col = "#1a1a1a" if not lit else ("#22c55e" if i < 5 else ("#ef4444" if i < 10 else "#e4e4e7"))
            x0 = i * (lw + gap)
            c.create_rectangle(x0, 1, x0 + lw, h - 1, fill=col, outline="")

        if not self.live_cfg.telemetry_enabled:
            self._tel_connected_since = None
            self.lbl_tel_status.config(text="UDP Telemetry: disabled", fg=MUTED)
        elif self.telemetry_listener.error:
            self.lbl_tel_status.config(text=f"UDP Error ({self.live_cfg.telemetry_port}): {self.telemetry_listener.error}", fg=RED)
        elif snap.active:
            self._tel_connected_since = None
            g = "R" if snap.gear == -1 else ("N" if snap.gear == 0 else str(snap.gear))
            tags = []
            if snap.drs_active:
                tags.append("DRS ON")
            elif snap.drs_allowed:
                tags.append("DRS RDY")
            if snap.pit_limiter:
                tags.append("PIT")
            if snap.on_curb:
                tags.append("CURB")
            if snap.off_track:
                tags.append("OFF-TRACK")
            tag_s = ("  |  " + " ".join(tags)) if tags else ""
            prefix = "TEST HUD: " if demo_on else "LIVE: "
            self.lbl_tel_status.config(text=f"{prefix}{snap.speed} km/h  |  G{g}  |  RPM {snap.rpm_pct}%  |  ERS {snap.ers_pct}%{tag_s}", fg="#34d399")
        else:
            port = self.live_cfg.telemetry_port
            is_conn = any(sl.status_text == "CONNECTED" for sl in self.players.values())
            if is_conn:
                now_t = time.perf_counter()
                if self._tel_connected_since is None:
                    self._tel_connected_since = now_t
                waited = now_t - self._tel_connected_since
                self.lbl_tel_status.config(
                    text=f"⚠ No F1 25 UDP telemetry on port {port} — enable in-game (click 'Setup Guide')",
                    fg=AMBER,
                )
            else:
                self._tel_connected_since = None
                self.lbl_tel_status.config(
                    text=f"UDP: Waiting on port {port} — click 'Setup Guide' for F1 25 settings",
                    fg=MUTED,
                )

    def _show_tel_setup_guide(self, auto: bool = False) -> None:
        port = self.live_cfg.telemetry_port
        dlg = tk.Toplevel(self)
        dlg.title("F1 25 UDP Telemetry Setup Guide")
        dlg.configure(bg=PANEL)
        dlg.transient(self)
        dlg.resizable(False, False)

        hdr = "Telemetry is enabled in Fastroller, but no data arrived from F1 25 yet." if auto else "How to enable UDP Telemetry in F1 25"
        tk.Label(dlg, text=hdr, bg=PANEL, fg=AMBER if auto else "#d4d4d8", font=("Segoe UI", 10, "bold"), anchor="w", justify="left").pack(fill="x", padx=16, pady=(14, 6))
        tk.Label(dlg, text="In F1 25, go to:\n  Settings  →  Telemetry Settings  →  UDP Telemetry", bg=PANEL, fg=FG, font=("Segoe UI", 9), anchor="w", justify="left").pack(fill="x", padx=16, pady=(0, 8))

        card = tk.Frame(dlg, bg=BG, highlightbackground="#3f3f46", highlightthickness=1, padx=14, pady=10)
        card.pack(fill="x", padx=16, pady=(0, 8))
        rows = [
            ("UDP Telemetry", "On"),
            ("UDP Broadcast Mode", "Off"),
            ("UDP IP Address", "127.0.0.1"),
            ("UDP Port", str(port)),
            ("UDP Send Rate", "30 Hz  (or 60 Hz)"),
            ("UDP Format", "2025"),
        ]
        for idx, (k, v) in enumerate(rows):
            tk.Label(card, text=f"{k}:", bg=BG, fg=MUTED, font=("Consolas", 9), anchor="w", width=22).grid(row=idx, column=0, sticky="w", pady=2)
            tk.Label(card, text=v, bg=BG, fg="#34d399", font=("Consolas", 9, "bold"), anchor="w").grid(row=idx, column=1, sticky="w", pady=2)

        tk.Label(
            dlg,
            text="Note: F1 25 only sends telemetry once you leave the menu and drive on track.\nYou can also click 'Test HUD' anytime to preview the phone HUD and haptics.",
            bg=PANEL, fg=MUTED, font=("Segoe UI", 8), anchor="w", justify="left",
        ).pack(fill="x", padx=16, pady=(0, 10))
        tk.Button(dlg, text="Got it", bg=GREEN, fg=FG, relief="flat", font=("Segoe UI", 9, "bold"), padx=18, pady=5, command=dlg.destroy).pack(pady=(0, 14))

    def _draw_xbox_viz(self, axes: List[float], btns: List[bool]) -> None:
        c = self.viz_canvas
        c.delete("all")
        w = max(300, c.winfo_width())
        h = max(240, c.winfo_height())

        lx, ly, rx, ry = axes[0], axes[1], axes[2], axes[3]
        lt = max(0.0, min(1.0, (axes[4] + 1.0) * 0.5))
        rt = max(0.0, min(1.0, (axes[5] + 1.0) * 0.5))

        # Triggers (theme-matched neutral bars)
        self._draw_bar(c, 40, 26, 130, 14, lt, "LT", _THEME["bar_fill"])
        self._draw_bar(c, w - 170, 26, 130, 14, rt, "RT", _THEME["bar_fill"])

        # Sticks
        r = min(56, int(min(w, h) * 0.16))
        self._draw_stick(c, int(w * 0.27), int(h * 0.50), r, lx, ly, "LEFT STICK (STEER)")
        self._draw_stick(c, int(w * 0.73), int(h * 0.50), r, rx, ry, "RIGHT STICK")

        # Buttons strip (dual Xbox / PlayStation labels matching resolve_xbox_buttons order!)
        is_ds4 = ("DS4" in self._active_slot().last_mode) or (self._active_slot().live_cfg.controller_type == "ds4")
        if is_ds4:
            labels = ["✕", "○", "□", "△", "L1", "R1", "CR", "OP", "L3", "R3", "PS", "▲", "▼", "◄", "►"]
        else:
            labels = ["A", "B", "X", "Y", "LB", "RB", "BK", "ST", "L3", "R3", "GD", "▲", "▼", "◄", "►"]
        colors = [
            "#22c55e", "#ef4444", "#3b82f6", "#eab308",
            "#94a3b8", "#94a3b8", "#94a3b8", "#94a3b8",
            "#a855f7", "#a855f7", "#e4e4e7",
            "#d4d4d8", "#d4d4d8", "#d4d4d8", "#d4d4d8",
        ]
        bw = 30
        gap = 5
        total_w = len(labels) * bw + (len(labels) - 1) * gap
        sx = (w - total_w) // 2
        sy = h - 48
        for i, lbl in enumerate(labels):
            active = i < len(btns) and btns[i]
            x0 = sx + i * (bw + gap)
            fcol = colors[i] if active else _THEME["btn_off"]
            ocol = colors[i] if active else _THEME["btn_off_rim"]
            spr = self._get_aa_btn_sprite(bw, fcol, ocol)
            c.create_image(x0 + bw / 2, sy + bw / 2, image=spr)
            c.create_text(x0 + bw / 2, sy + bw / 2, text=lbl, fill=_THEME["canvas"] if active else MUTED, font=("Segoe UI", 8, "bold"))

    def _get_aa_well_sprite(self, r: int) -> tk.PhotoImage:
        key = ("well", int(r), self._theme_id)
        img = self._aa_sprites.get(key)
        if img is None:
            png = _render_aa_stick_well(int(r), _THEME)
            img = tk.PhotoImage(data=base64.b64encode(png).decode("ascii"))
            self._aa_sprites[key] = img
        return img

    def _get_aa_knob_sprite(self, r: int, active: bool) -> tk.PhotoImage:
        key = ("knob", int(r), bool(active), self._theme_id)
        img = self._aa_sprites.get(key)
        if img is None:
            png = _render_aa_knob(int(r), bool(active), _THEME)
            img = tk.PhotoImage(data=base64.b64encode(png).decode("ascii"))
            self._aa_sprites[key] = img
        return img

    def _get_aa_btn_sprite(self, diameter: int, fill_hex: str, outline_hex: str) -> tk.PhotoImage:
        key = ("btn", int(diameter), fill_hex, outline_hex)
        img = self._aa_sprites.get(key)
        if img is None:
            png = _render_aa_circle_btn(int(diameter), fill_hex, outline_hex)
            img = tk.PhotoImage(data=base64.b64encode(png).decode("ascii"))
            self._aa_sprites[key] = img
        return img

    def _attach_button_hover(self, btn: tk.Button) -> None:
        if getattr(btn, "_hover_bound", False):
            return
        btn._hover_bound = True  # type: ignore[attr-defined]
        btn._hover_job = None    # type: ignore[attr-defined]
        btn._hover_base = str(btn.cget("bg"))  # type: ignore[attr-defined]
        btn._hover_t = 0.0       # type: ignore[attr-defined]

        def step_anim(target_t: float) -> None:
            job = getattr(btn, "_hover_job", None)
            if job is not None:
                try:
                    btn.after_cancel(job)
                except Exception:
                    pass
                btn._hover_job = None  # type: ignore[attr-defined]

            def tick() -> None:
                if not btn.winfo_exists():
                    return
                cur_t = float(getattr(btn, "_hover_t", 0.0))
                delta = 0.24 if target_t > cur_t else -0.22
                nxt_t = target_t if abs(target_t - cur_t) <= abs(delta) else cur_t + delta
                btn._hover_t = nxt_t  # type: ignore[attr-defined]
                base = str(getattr(btn, "_hover_base", PANEL))
                try:
                    if nxt_t <= 0.001:
                        btn.config(bg=base)
                    else:
                        btn.config(bg=_blend_hex(base, _THEME["hover_target"], 0.14 * nxt_t))
                except tk.TclError:
                    return
                if abs(target_t - nxt_t) > 0.001:
                    btn._hover_job = btn.after(20, tick)  # type: ignore[attr-defined]
                else:
                    btn._hover_job = None  # type: ignore[attr-defined]

            tick()

        def on_enter(_e=None) -> None:
            if str(btn.cget("state")) == "disabled":
                return
            cur_t = float(getattr(btn, "_hover_t", 0.0))
            if cur_t <= 0.001:
                btn._hover_base = str(btn.cget("bg"))  # type: ignore[attr-defined]
            step_anim(1.0)

        def on_leave(_e=None) -> None:
            step_anim(0.0)

        btn.bind("<Enter>", on_enter, add="+")
        btn.bind("<Leave>", on_leave, add="+")

    def _attach_card_hover(self, card: tk.Frame) -> None:
        if getattr(card, "_card_hover_bound", False):
            return
        card._card_hover_bound = True  # type: ignore[attr-defined]
        card.bind("<Enter>", lambda _e: card.config(highlightbackground=_THEME["border_hover"]), add="+")
        card.bind("<Leave>", lambda _e: card.config(highlightbackground=BORDER), add="+")

    def _install_hover_polish(self, widget: tk.Widget) -> None:
        for child in widget.winfo_children():
            if isinstance(child, tk.Button):
                self._attach_button_hover(child)
            elif child.winfo_children():
                self._install_hover_polish(child)

    def _draw_stick(self, c: tk.Canvas, cx: int, cy: int, r: int, vx: float, vy: float, label: str) -> None:
        c.create_image(cx, cy, image=self._get_aa_well_sprite(r))
        # XInput polarity: vy > 0 is UP, so invert canvas Y
        dx = max(-r + 12, min(r - 12, vx * (r - 12)))
        dy = max(-r + 12, min(r - 12, -vy * (r - 12)))
        moving = (vx * vx + vy * vy) > 0.004
        c.create_image(cx + dx, cy + dy, image=self._get_aa_knob_sprite(12, moving))
        c.create_text(cx, cy + r + 18, text=f"{label}  ({vx:+.2f}, {vy:+.2f})", fill=MUTED, font=("Consolas", 8))

    def _draw_bar(self, c: tk.Canvas, x: int, y: int, w: int, h: int, val: float, label: str, color: str) -> None:
        c.create_rectangle(x, y, x + w, y + h, fill=_THEME["bar_bg"], outline=_THEME["bar_rim"])
        c.create_rectangle(x, y, x + int(w * val), y + h, fill=color, outline="")
        c.create_text(x + w / 2, y - 10, text=f"{label}: {int(val * 100)}%", fill=MUTED, font=("Consolas", 8))

    # --- Per-Phone Isolated Layout Storage (never auto-copies between phones!) ---
    def _lm_slug(self, name: str) -> str:
        s = "".join(ch if ch.isalnum() else "_" for ch in name.lower()).strip("_")
        while "__" in s:
            s = s.replace("__", "_")
        return s or "layout"

    def _lm_phone_dir(self, device_id: Optional[str] = None) -> str:
        dev = (device_id or self._lm_phone_var.get() or "default").strip() or "default"
        safe = "".join(ch for ch in dev if ch.isalnum() or ch in ("-", "_", ".")) or "default"
        path = os.path.join(LAYOUTS_ROOT, safe)
        os.makedirs(path, exist_ok=True)
        return path

    def _lm_list_phone_ids(self) -> List[str]:
        os.makedirs(LAYOUTS_ROOT, exist_ok=True)
        ids = set()
        for entry in os.listdir(LAYOUTS_ROOT):
            if os.path.isdir(os.path.join(LAYOUTS_ROOT, entry)):
                ids.add(entry)
        with self._state_lock:
            live_serials = list(self._known_adb_serials)
        for s in live_serials:
            # Create an EMPTY isolated folder for each newly discovered phone (never copy from another phone!)
            os.makedirs(os.path.join(LAYOUTS_ROOT, s), exist_ok=True)
            ids.add(s)
        ids.add("default")
        ordered = sorted(x for x in ids if x != "default") + ["default"]
        return ordered

    def _phone_label(self, device_id: str) -> str:
        if device_id == "default":
            return "Default (PC Offline)"
        return self._phone_names.get(device_id) or device_id

    def _lm_on_phone_selected(self, _e=None) -> None:
        disp = self._lm_phone_display_var.get()
        dev_id = self._lm_phone_display_to_id.get(disp, "default")
        self._lm_phone_var.set(dev_id)
        self._lm_refresh_phone_layouts()

    def _lm_rename_phone(self) -> None:
        dev = self._lm_phone_var.get() or "default"
        if dev == "default":
            messagebox.showinfo("Rename Phone", "Plug in or select a phone to give it a friendly name.")
            return
        cur_name = self._phone_names.get(dev, dev)
        new_name = simpledialog.askstring(
            "Rename Phone",
            f"Enter a friendly name for device\n({dev}):",
            initialvalue=cur_name,
            parent=self,
        )
        if new_name is None:
            return
        new_name = new_name.strip()
        if new_name:
            self._phone_names[dev] = new_name
        else:
            self._phone_names.pop(dev, None)
        self._schedule_save()
        self._lm_refresh_phone_list()

    def _lm_refresh_phone_list(self) -> None:
        if not hasattr(self, "lm_phone_combo"):
            return
        ids = self._lm_list_phone_ids()
        current = self._lm_phone_var.get()
        with self._state_lock:
            connected = [s for s, st in self._adb_connected_map.items() if st == "device"]
        if current not in ids:
            current = connected[0] if connected else ids[0]
            self._lm_phone_var.set(current)
        elif current == "default" and connected and not self._lm_phone_files:
            # Auto-select newly plugged-in phone panel (empty until user creates/saves layouts for it)
            current = connected[0]
            self._lm_phone_var.set(current)

        # Build unique friendly display labels mapped back to their real serial/folder IDs
        mapping: Dict[str, str] = {}
        display_vals: List[str] = []
        used: Dict[str, int] = {}
        for dev_id in ids:
            base = self._phone_label(dev_id)
            if base in used:
                used[base] += 1
                disp = f"{base} ({dev_id[-4:]})"
            else:
                used[base] = 1
                disp = base
            mapping[disp] = dev_id
            display_vals.append(disp)
            if dev_id == current:
                self._lm_phone_display_var.set(disp)
        self._lm_phone_display_to_id = mapping
        self.lm_phone_combo["values"] = display_vals
        self._lm_refresh_phone_layouts()

    def _lm_list_folders(self, device_id: Optional[str] = None) -> List[str]:
        base = self._lm_phone_dir(device_id)
        out: List[str] = []
        for entry in sorted(os.listdir(base)):
            full = os.path.join(base, entry)
            if os.path.isdir(full):
                out.append(entry)
        return out

    def _lm_create_folder(self) -> None:
        name = simpledialog.askstring("New Layout Folder", "Enter folder name (e.g. Fighting Games):", parent=self)
        if not name:
            return
        clean = "".join(ch for ch in name.strip() if ch not in '\\/:*?"<>|').strip()
        if not clean:
            return
        folder_path = os.path.join(self._lm_phone_dir(), clean)
        os.makedirs(folder_path, exist_ok=True)
        self.lm_folder_filter.set(clean)
        self._lm_refresh_phone_layouts()
        dev = self._lm_phone_var.get() or "default"
        if dev != "default" and self._adb_connected_map.get(dev) == "device":
            rdir = f"{PHONE_REMOTE_LAYOUT_DIR}/{clean}"
            threading.Thread(target=lambda: fp.mkdir_remote_adb_dir(self.adb_path, dev, rdir), daemon=True).start()

    def _lm_active_folder_name(self) -> str:
        val = self.lm_folder_filter.get()
        if val in ("[All Folders]", "(Root)", ""):
            return ""
        return val

    def _lm_refresh_phone_layouts(self) -> None:
        if not hasattr(self, "lm_layout_listbox"):
            return
        dev = self._lm_phone_var.get() or "default"
        base = self._lm_phone_dir(dev)
        with self._state_lock:
            st = self._adb_connected_map.get(dev)
        short_id = dev if len(dev) <= 10 else (dev[:6] + "…" + dev[-3:])
        if dev == "default":
            self.lm_phone_hint.config(text="PC template / offline", fg=MUTED)
        elif st == "device":
            self.lm_phone_hint.config(text=f"● Connected · {short_id}", fg="#34d399")
        else:
            self.lm_phone_hint.config(text=f"○ Offline · {short_id}", fg=AMBER)

        subfolders = self._lm_list_folders(dev)
        all_folders = sorted(set(subfolders) | {"Classic Joysticks"})
        combo_vals = ["[All Folders]", "(Root)"] + all_folders
        if hasattr(self, "lm_folder_combo"):
            self.lm_folder_combo["values"] = combo_vals
            if self.lm_folder_filter.get() not in combo_vals:
                self.lm_folder_filter.set("[All Folders]")

        flt = self.lm_folder_filter.get()
        found: List[Tuple[str, str]] = []  # (folder_name, full_path)
        for f in sorted(os.listdir(base)):
            full = os.path.join(base, f)
            if f.lower().endswith(".json") and os.path.isfile(full):
                if flt in ("[All Folders]", "(Root)"):
                    found.append(("", full))
        for sf in subfolders:
            if flt not in ("[All Folders]", sf):
                continue
            sf_path = os.path.join(base, sf)
            for f in sorted(os.listdir(sf_path)):
                full = os.path.join(sf_path, f)
                if f.lower().endswith(".json") and os.path.isfile(full):
                    found.append((sf, full))

        self._lm_phone_files = []
        self._lm_entry_meta = []
        self.lm_layout_listbox.delete(0, "end")

        # 1. Built-in presets matching Android App.java (4 root + Classic Joysticks folder)
        builtins = make_builtin_phone_layouts()
        for preset in builtins:
            pf = str(preset.get("folder", ""))
            if flt == "(Root)" and pf:
                continue
            if flt not in ("[All Folders]", "(Root)") and pf != flt:
                continue
            label = str(preset["name"])
            if pf and flt == "[All Folders]":
                label = f"[{pf}] {label}  • Built-in"
            else:
                label = f"{label}  • Built-in"
            self.lm_layout_listbox.insert("end", label)
            self._lm_entry_meta.append(("builtin", preset))

        # 2. Custom synced JSON files & folders from the phone
        for sf, full in found:
            label = os.path.basename(full)
            try:
                with open(full, "r", encoding="utf-8") as fh:
                    meta = json.load(fh)
                title = str(meta.get("name", "")).strip()
                if title:
                    label = title
            except Exception:
                pass
            if sf and flt == "[All Folders]":
                label = f"[{sf}] {label}"
            self.lm_layout_listbox.insert("end", label)
            self._lm_phone_files.append(full)
            self._lm_entry_meta.append(("file", full))

    def _lm_selected_meta(self) -> Optional[Tuple[str, object]]:
        sel = self.lm_layout_listbox.curselection()
        if not sel:
            return None
        idx = int(sel[0])
        if 0 <= idx < len(self._lm_entry_meta):
            return self._lm_entry_meta[idx]
        return None

    def _lm_selected_file(self) -> Optional[str]:
        m = self._lm_selected_meta()
        if m and m[0] == "file":
            return str(m[1])
        return None

    def _lm_show_layout_ctx_menu(self, event: tk.Event) -> None:
        idx = self.lm_layout_listbox.nearest(event.y)
        if 0 <= idx < len(self._lm_entry_meta):
            self.lm_layout_listbox.selection_clear(0, "end")
            self.lm_layout_listbox.selection_set(idx)
            self.lm_layout_listbox.activate(idx)
            self.lm_ctx_menu.tk_popup(event.x_root, event.y_root)

    def _lm_build_payload(self) -> Dict:
        horiz = bool(self.lm_landscape.get())
        folder_val = self._lm_current_folder or self._lm_active_folder_name()
        return {
            "name": self.lm_name.get().strip() or "Custom Layout",
            "folder": folder_val,
            "description": f"Custom {self.lm_mode.get()} (Tilt)",
            "mode": self.lm_mode.get(),
            "steering": "accel",
            "horizontal": horiz,
            "volumeUp": str(self.lm_vol_up.get()),
            "volumeDown": str(self.lm_vol_down.get()),
            "gridX": 1,
            "gridY": 1,
            "width": 1280 if horiz else 720,
            "height": 720 if horiz else 1280,
            "items": [
                {
                    "type": it["type"],
                    "gridSnap": False,
                    "x": round(it["x"], 4), "y": round(it["y"], 4),
                    "width": round(it["width"], 4), "height": round(it["height"], 4),
                    "text": it["text"], "textSize": 18,
                    "orientation": it["orientation"],
                    "pedal": bool(it.get("pedal", False)),
                    "topHoldPct": int(max(0, min(45, round(float(it.get("topHoldPct", 16)))))),
                    "autoReset": bool(it.get("autoReset", True)),
                    "autoResetPos": round(float(it.get("autoResetPos", -1.0 if it.get("pedal") else 0.0)), 3),
                    "axis": str(it.get("axis", "")),
                    "axisX": str(it.get("axisX", "")),
                    "axisY": str(it.get("axisY", "")),
                    "reset": bool(it.get("reset", False)),
                    "alwaysShow": bool(it.get("alwaysShow", False)),
                    "xbox": str(it.get("xbox", "")),
                    **{k: it[k] for k in ("dialSteps", "dialKeys") if k in it},
                }
                for it in self.lm_items
            ],
        }

    def _lm_load_from_path(self, path: str) -> None:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        self.lm_name.set(data.get("name", "Custom Layout"))
        base = os.path.abspath(self._lm_phone_dir())
        parent_dir = os.path.abspath(os.path.dirname(path))
        rel_folder = os.path.relpath(parent_dir, base) if parent_dir.startswith(base) else ""
        self._lm_current_folder = str(data.get("folder", "")).strip() or ("" if rel_folder in (".", "") else rel_folder.replace("\\", "/"))
        self.lm_mode.set(data.get("mode", "joystick"))
        self.lm_steering.set("accel")
        self.lm_landscape.set(bool(data.get("horizontal", True)))
        self.lm_vol_up.set(str(data.get("volumeUp", "")))
        self.lm_vol_down.set(str(data.get("volumeDown", "")))
        gx = max(1.0, float(data.get("gridX", 1)))
        gy = max(1.0, float(data.get("gridY", 1)))
        self.lm_items = []
        for i, o in enumerate(data.get("items", [])):
            snap = o.get("gridSnap", True)
            self.lm_items.append({
                "type": o.get("type", "button"),
                "orientation": o.get("orientation", "both"),
                "text": o.get("text", str(i + 1)),
                "x": float(o.get("x", 0)) / (gx if snap else 1.0),
                "y": float(o.get("y", 0)) / (gy if snap else 1.0),
                "width": max(0.05, float(o.get("width", 1)) / (gx if snap else 1.0)),
                "height": max(0.02, float(o.get("height", 1)) / (gy if snap else 1.0)),
                "pedal": bool(o.get("pedal", False)),
                "topHoldPct": int(max(0, min(45, round(float(o.get("topHoldPct", 16)))))),
                "autoReset": bool(o.get("autoReset", True)),
                "autoResetPos": float(o.get("autoResetPos", -1.0 if o.get("pedal", False) else 0.0)),
                "axis": str(o.get("axis", "")),
                "axisX": str(o.get("axisX", "")),
                "axisY": str(o.get("axisY", "")),
                "reset": bool(o.get("reset", False)),
                "alwaysShow": bool(o.get("alwaysShow", False)),
                "xbox": str(o.get("xbox", "")),
                **{k: o[k] for k in ("dialSteps", "dialKeys") if k in o},
            })
        self._lm_current_file = path
        self._draw_layout_canvas()

    def _lm_vol_keys_dialog(self) -> None:
        dlg = tk.Toplevel(self)
        dlg.title("Physical Volume Buttons")
        dlg.configure(bg=PANEL)
        dlg.transient(self)
        dlg.grab_set()
        opts = [("Normal Volume (Disabled)", "")] + [(lbl, k) for lbl, k in XBOX_BTN_OPTIONS if k]
        lbl_by_k = {k: lbl for lbl, k in opts}
        k_by_lbl = {lbl: k for lbl, k in opts}
        v_up = tk.StringVar(value=lbl_by_k.get(self.lm_vol_up.get().upper(), opts[0][0]))
        v_dn = tk.StringVar(value=lbl_by_k.get(self.lm_vol_down.get().upper(), opts[0][0]))
        tk.Label(dlg, text="Map phone Volume keys to Xbox 360 buttons\n(e.g. Vol Up → RB Upshift, Vol Down → LB Downshift):", bg=PANEL, fg=MUTED, justify="left").grid(row=0, column=0, columnspan=2, padx=14, pady=(12, 8), sticky="w")
        tk.Label(dlg, text="Volume UP:", bg=PANEL, fg="#d4d4d8", font=("Segoe UI", 9, "bold")).grid(row=1, column=0, padx=14, pady=6, sticky="w")
        ttk.Combobox(dlg, textvariable=v_up, values=[lbl for lbl, _k in opts], state="readonly", style="Dark.TCombobox", width=26).grid(row=1, column=1, padx=14, pady=6)
        tk.Label(dlg, text="Volume DOWN:", bg=PANEL, fg="#d4d4d8", font=("Segoe UI", 9, "bold")).grid(row=2, column=0, padx=14, pady=6, sticky="w")
        ttk.Combobox(dlg, textvariable=v_dn, values=[lbl for lbl, _k in opts], state="readonly", style="Dark.TCombobox", width=26).grid(row=2, column=1, padx=14, pady=6)

        def save_vk() -> None:
            self.lm_vol_up.set(k_by_lbl.get(v_up.get(), ""))
            self.lm_vol_down.set(k_by_lbl.get(v_dn.get(), ""))
            dlg.destroy()

        btns = tk.Frame(dlg, bg=PANEL)
        btns.grid(row=3, column=0, columnspan=2, pady=12)
        tk.Button(btns, text="Apply", bg=GREEN, fg=FG, relief="flat", padx=14, pady=4, command=save_vk).pack(side="left", padx=4)
        tk.Button(btns, text="Cancel", bg=BORDER, fg=FG, relief="flat", padx=14, pady=4, command=dlg.destroy).pack(side="left", padx=4)

    def _lm_new_racing_layout(self) -> None:
        self.lm_name.set("Racing Wheel (Pedals + Gyro)")
        self.lm_mode.set("joystick")
        self.lm_steering.set("accel")
        self.lm_landscape.set(True)
        self.lm_items = make_default_racing_items()
        self._lm_current_file = None
        self._lm_current_folder = self._lm_active_folder_name()
        self._draw_layout_canvas()

    def _lm_new_fighting_layout(self) -> None:
        self.lm_name.set("Fighting Pad (Street Fighter)")
        self.lm_mode.set("joystick")
        self.lm_steering.set("accel")
        self.lm_landscape.set(True)
        self.lm_items = make_default_fighting_items()
        self._lm_current_file = None
        self._lm_current_folder = self._lm_active_folder_name()
        self._draw_layout_canvas()

    def _lm_new_xbox_layout(self) -> None:
        self.lm_name.set("Xbox Controller")
        self.lm_mode.set("joystick")
        self.lm_steering.set("accel")
        self.lm_landscape.set(True)
        self.lm_items = make_default_xbox_items()
        self._lm_current_file = None
        self._lm_current_folder = self._lm_active_folder_name()
        self._draw_layout_canvas()

    def _lm_new_ps5_layout(self) -> None:
        self.lm_name.set("PS5 DualSense")
        self.lm_mode.set("joystick")
        self.lm_steering.set("accel")
        self.lm_landscape.set(True)
        self.lm_items = make_default_ps5_items()
        self._lm_current_file = None
        self._lm_current_folder = self._lm_active_folder_name()
        self._draw_layout_canvas()

    def _lm_move_selected_to_folder(self) -> None:
        path = self._lm_selected_file()
        if not path:
            return
        base = self._lm_phone_dir()
        existing = self._lm_list_folders()
        opts = ["(Root - No Folder)"] + existing + ["+ New Folder..."]
        dlg = tk.Toplevel(self)
        dlg.title("Move Layout to Folder")
        dlg.configure(bg=PANEL)
        dlg.transient(self)
        dlg.grab_set()
        tk.Label(dlg, text=f"Move '{os.path.basename(path)}' to:", bg=PANEL, fg=FG).pack(padx=14, pady=(12, 6))
        v_dst = tk.StringVar(value=opts[0])
        ttk.Combobox(dlg, textvariable=v_dst, values=opts, state="readonly", style="Dark.TCombobox", width=26).pack(padx=14, pady=4)

        def do_move() -> None:
            choice = v_dst.get()
            if choice == "(Root - No Folder)":
                target_folder = ""
            elif choice == "+ New Folder...":
                nm = simpledialog.askstring("New Folder", "Enter folder name:", parent=dlg)
                target_folder = "".join(ch for ch in (nm or "").strip() if ch not in '\\/:*?"<>|').strip()
                if not target_folder:
                    return
            else:
                target_folder = choice
            dst_dir = os.path.join(base, target_folder) if target_folder else base
            os.makedirs(dst_dir, exist_ok=True)
            dst_path = os.path.join(dst_dir, os.path.basename(path))
            try:
                with open(path, "r", encoding="utf-8") as fh:
                    data = json.load(fh)
                data["folder"] = target_folder
                with open(dst_path, "w", encoding="utf-8") as fh:
                    json.dump(data, fh, indent=2)
                if os.path.abspath(dst_path) != os.path.abspath(path):
                    old_rel = os.path.relpath(path, base).replace("\\", "/")
                    os.remove(path)
                    dev = self._lm_phone_var.get() or "default"
                    if dev != "default" and self._adb_connected_map.get(dev) == "device":
                        old_rem = f"{PHONE_REMOTE_LAYOUT_DIR}/{old_rel}"
                        threading.Thread(target=lambda: fp.delete_remote_adb_path(self.adb_path, dev, old_rem), daemon=True).start()
                if self._lm_current_file == path:
                    self._lm_current_file = dst_path
                    self._lm_current_folder = target_folder
                self._lm_refresh_phone_layouts()
                dev = self._lm_phone_var.get() or "default"
                if dev != "default" and self._adb_connected_map.get(dev) == "device":
                    self._schedule_auto_adb_sync(dev, force=True)
            except Exception as exc:
                messagebox.showerror("Move Failed", str(exc))
            dlg.destroy()

        tk.Button(dlg, text="Move", bg=GREEN, fg=FG, relief="flat", padx=16, pady=4, command=do_move).pack(pady=(8, 12))

    def _lm_save_to_phone_folder(self) -> Optional[str]:
        dev = self._lm_phone_var.get() or "default"
        base = self._lm_phone_dir(dev)
        target_folder = self._lm_active_folder_name() or self._lm_current_folder
        folder = os.path.join(base, target_folder) if target_folder else base
        os.makedirs(folder, exist_ok=True)
        name = self.lm_name.get().strip() or "Custom Layout"
        out_path = os.path.join(folder, f"{self._lm_slug(name)}.json")
        self._lm_current_folder = target_folder
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(self._lm_build_payload(), f, indent=2)
        self._lm_current_file = out_path
        self._lm_refresh_phone_layouts()
        if dev != "default" and self._adb_connected_map.get(dev) == "device":
            self._schedule_auto_adb_sync(dev, force=True)
        return out_path

    def _lm_remote_dir_for_file(self, path: str) -> str:
        base = os.path.abspath(self._lm_phone_dir())
        parent_dir = os.path.abspath(os.path.dirname(path))
        if parent_dir.startswith(base) and parent_dir != base:
            rel = os.path.relpath(parent_dir, base).replace("\\", "/")
            return f"{PHONE_REMOTE_LAYOUT_DIR}/{rel}"
        return PHONE_REMOTE_LAYOUT_DIR

    def _lm_save_and_push_current(self) -> None:
        path = self._lm_save_to_phone_folder()
        if not path:
            return
        dev = self._lm_phone_var.get() or "default"
        remote_dir = self._lm_remote_dir_for_file(path)
        ok, msg = fp.push_file_to_device(self.adb_path, dev, path, remote_dir)
        if ok:
            messagebox.showinfo("Synced to Phone", msg)
        else:
            messagebox.showwarning("Saved Locally Only", f"Saved to {dev}'s panel:\n{path}\n\n{msg}")

    def _lm_edit_selected_file(self) -> None:
        m = self._lm_selected_meta()
        if not m:
            return
        if m[0] == "builtin":
            p = dict(m[1])  # type: ignore[arg-type]
            self.lm_name.set(str(p.get("name", "Preset")))
            self.lm_mode.set(str(p.get("mode", "joystick")))
            self.lm_steering.set("accel")
            self.lm_landscape.set(bool(p.get("horizontal", True)))
            self.lm_vol_up.set(p.get("volumeUp",""))
            self.lm_vol_down.set(p.get("volumeDown",""))
            self.lm_items = [dict(it) for it in p.get("items", [])]
            self._lm_current_file = None
            self._lm_current_folder = str(p.get("folder", ""))
            self._draw_layout_canvas()
            return
        self._lm_load_from_path(str(m[1]))

    def _lm_duplicate_selected_file(self) -> None:
        path = self._lm_selected_file()
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            base_name = str(data.get("name", "Layout")).strip() or "Layout"
            data["name"] = f"{base_name} Copy"
            folder = os.path.dirname(path)
            target = os.path.join(folder, f"{self._lm_slug(data['name'])}.json")
            idx = 2
            while os.path.exists(target):
                target = os.path.join(folder, f"{self._lm_slug(data['name'])}_{idx}.json")
                idx += 1
            with open(target, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
            self._lm_refresh_phone_layouts()
            dev = self._lm_phone_var.get() or "default"
            if dev != "default" and self._adb_connected_map.get(dev) == "device":
                self._schedule_auto_adb_sync(dev, force=True)
        except Exception as exc:
            messagebox.showerror("Duplicate Failed", str(exc))

    def _lm_push_selected_file(self) -> None:
        path = self._lm_selected_file()
        if not path:
            return
        dev = self._lm_phone_var.get() or "default"
        remote_dir = self._lm_remote_dir_for_file(path)
        ok, msg = fp.push_file_to_device(self.adb_path, dev, path, remote_dir)
        if ok:
            messagebox.showinfo("Synced to Phone", msg)
        else:
            messagebox.showwarning("ADB Push Failed", msg)

    def _lm_copy_selected_to_other_phone(self) -> None:
        path = self._lm_selected_file()
        if not path:
            return
        cur = self._lm_phone_var.get() or "default"
        others = [p for p in self._lm_list_phone_ids() if p != cur]
        if not others:
            messagebox.showinfo("No Other Phones", "No other phone folders exist yet. Connect another phone over ADB or create a folder in layouts/.")
            return
        disp_to_id = {self._phone_label(p): p for p in others}
        disp_list = list(disp_to_id.keys())
        dlg = tk.Toplevel(self)
        dlg.title("Copy Layout to Another Phone")
        dlg.configure(bg=PANEL)
        dlg.transient(self)
        dlg.grab_set()
        tk.Label(dlg, text=f"Manually copy '{os.path.basename(path)}' to:", bg=PANEL, fg=FG).pack(padx=14, pady=(12, 6))
        v_dst = tk.StringVar(value=disp_list[0])
        ttk.Combobox(dlg, textvariable=v_dst, values=disp_list, state="readonly", style="Dark.TCombobox", width=26).pack(padx=14, pady=4)

        def do_copy() -> None:
            dst_id = disp_to_id[v_dst.get()]
            dst_dir = self._lm_phone_dir(dst_id)
            dst_file = os.path.join(dst_dir, os.path.basename(path))
            with open(path, "r", encoding="utf-8") as src, open(dst_file, "w", encoding="utf-8") as dst:
                dst.write(src.read())
            messagebox.showinfo("Copied", f"Copied only to '{v_dst.get()}'.\nNo other phones were affected.")
            dlg.destroy()

        tk.Button(dlg, text="Copy", bg=GREEN, fg=FG, relief="flat", padx=16, pady=4, command=do_copy).pack(pady=(8, 12))

    def _lm_delete_selected_file(self) -> None:
        path = self._lm_selected_file()
        if not path:
            return
        if not messagebox.askyesno("Delete Layout", f"Delete '{os.path.basename(path)}' from {self._phone_label(self._lm_phone_var.get())}?"):
            return
        try:
            dev = self._lm_phone_var.get() or "default"
            base = self._lm_phone_dir(dev)
            rel = os.path.relpath(path, base).replace("\\", "/")
            os.remove(path)
            if self._lm_current_file == path:
                self._lm_current_file = None
            self._lm_refresh_phone_layouts()
            if dev != "default" and self._adb_connected_map.get(dev) == "device":
                rem = f"{PHONE_REMOTE_LAYOUT_DIR}/{rel}"
                threading.Thread(target=lambda: fp.delete_remote_adb_path(self.adb_path, dev, rem), daemon=True).start()
        except Exception as exc:
            messagebox.showerror("Delete Failed", str(exc))

    # --- Layout Maker (free-form Ref SS style) ---
    def _lm_add_selected(self) -> None:
        t_type, t_ori, is_p = self.lm_tool.get().split(":")
        pedal = is_p == "1"
        if pedal:
            it = {"type": t_type, "orientation": t_ori, "text": "PEDAL", "x": 0.74, "y": 0.16, "width": 0.21, "height": 0.70, "pedal": True, "autoReset": True, "autoResetPos": -1.0, "axis": "rt", "reset": False, "xbox": ""}
        elif t_type == "dial":
            it = dict(type="button", text="DIAL", orientation="both", x=.42, y=.33,
                      width=.16, height=.34, pedal=False, axis="", reset=False,
                      xbox="KEY_E", dialSteps=12, dialKeys="V/C")
        elif t_type == "slider" and t_ori == "both":
            it = {"type": t_type, "orientation": t_ori, "text": "", "x": 0.54, "y": 0.74, "width": 0.16, "height": 0.21, "pedal": False, "autoReset": True, "autoResetPos": 0.0, "axis": "", "reset": False, "xbox": ""}
        elif t_type == "hud_rpm":
            it = {"type": "hud_rpm", "orientation": "x", "text": "RPM", "x": 0.25, "y": 0.006, "width": 0.50, "height": 0.028, "pedal": False, "autoReset": False, "autoResetPos": 0.0, "axis": "", "axisX": "", "axisY": "", "reset": False, "alwaysShow": False, "xbox": ""}
        elif t_type == "hud_pod":
            it = {"type": "hud_pod", "orientation": "both", "text": "HUD", "x": 0.405, "y": 0.286, "width": 0.19, "height": 0.068, "pedal": False, "autoReset": False, "autoResetPos": 0.0, "axis": "", "axisX": "", "axisY": "", "reset": False, "alwaysShow": False, "xbox": ""}
        elif t_type == "hud_gear":
            it = {"type": "hud_gear", "orientation": "both", "text": "GEAR", "x": 0.45, "y": 0.28, "width": 0.10, "height": 0.12, "pedal": False, "autoReset": False, "autoResetPos": 0.0, "axis": "", "axisX": "", "axisY": "", "reset": False, "alwaysShow": False, "xbox": ""}
        elif t_type == "hud_f1":
            it = {'type': 'hud_f1', 'text': 'Formula', 'orientation': 'both', 'x': 0.23, 'y': 0.17, 'width': 0.54, 'height': 0.66, 'pedal': False, 'axis': '', 'axisX': '', 'axisY': '', 'xbox': '', 'reset': False}
        elif t_type == "hud_speed":
            it = {"type": "hud_speed", "orientation": "both", "text": "SPEED", "x": 0.42, "y": 0.28, "width": 0.16, "height": 0.08, "pedal": False, "autoReset": False, "autoResetPos": 0.0, "axis": "", "axisX": "", "axisY": "", "reset": False, "alwaysShow": False, "xbox": ""}
        elif t_type == "hud_ers":
            it = {"type": "hud_ers", "orientation": "x", "text": "ERS", "x": 0.40, "y": 0.94, "width": 0.20, "height": 0.05, "pedal": False, "autoReset": False, "autoResetPos": 0.0, "axis": "", "axisX": "", "axisY": "", "reset": False, "alwaysShow": False, "xbox": ""}
        elif t_type == "toggle":
            it = {"type": t_type, "orientation": t_ori, "text": "STEER", "x": 0.30, "y": 0.80, "width": 0.18, "height": 0.14, "pedal": False, "autoReset": True, "autoResetPos": 0.0, "axis": "", "axisX": "", "axisY": "", "reset": False, "xbox": "STEER"}
        else:
            it = {"type": t_type, "orientation": t_ori, "text": str(len(self.lm_items) + 1), "x": 0.44, "y": 0.42, "width": 0.12, "height": 0.14, "pedal": False, "autoReset": True, "autoResetPos": 0.0, "axis": "", "reset": False, "xbox": ""}
        self.lm_items.append(it)
        self._draw_layout_canvas()

    def _draw_layout_canvas(self) -> None:
        c = self.lm_canvas
        c.delete("all")
        w = max(200, c.winfo_width())
        h = max(200, c.winfo_height())

        for it in self.lm_items:
            x0, y0 = it["x"] * w, it["y"] * h
            x1, y1 = (it["x"] + it["width"]) * w, (it["y"] + it["height"]) * h
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            t = it["type"]
            if t == "slider" and it.get("pedal") and it["orientation"] == "y":
                c.create_rectangle(x0 + 4, y0 + 4, x1 - 4, y1 - 4, fill="#141418", outline="#3f3f46", width=2)
                tw = max(8, min(18, (x1 - x0) * 0.15))
                raw_top = y0 + 18
                bot = y1 - 22
                full_h = max(10, bot - raw_top)
                top_pct = max(0.0, min(0.45, float(it.get("topHoldPct", 16)) / 100.0))
                t_top = raw_top + full_h * top_pct
                c.create_rectangle(cx - tw / 2, t_top, cx + tw / 2, bot, fill="#0f4c5c", outline="")
                c.create_rectangle(cx - 26, bot - 6, cx + 26, bot + 2, fill="#06b6d4", outline="")
                c.create_oval(cx - 3, t_top + 2, cx + 3, t_top + 8, fill="#3f3f46", outline="")
                a_tag = f" [{it.get('axis', '').upper()}]" if it.get("axis") else ""
                c.create_text(cx, y1 - 10, text=f"{it['text']}{a_tag} (0->100%)", fill="#e2e8f0", font=("Segoe UI", 8, "bold"))
            elif t == "slider" and it["orientation"] == "both":
                rad = min(x1 - x0, y1 - y0) * 0.45
                c.create_oval(cx - rad, cy - rad, cx + rad, cy + rad, fill="#141418", outline="#3f3f46", width=2)
                c.create_oval(cx - rad * 0.34, cy - rad * 0.34, cx + rad * 0.34, cy + rad * 0.34, fill="#06b6d4", outline="")
                if it.get("axisX") or it.get("axisY"):
                    ax_t = (it.get("axisX") or "DEF").upper()
                    ay_t = (it.get("axisY") or "DEF").upper()
                    c.create_text(cx, y1 - 10, text=f"{ax_t}/{ay_t}", fill="#d4d4d8", font=("Consolas", 8, "bold"))
            elif t.startswith("hud_"):
                continue  # HUD widgets are JSON-only local display elements
            elif t == "toggle":
                c.create_rectangle(x0 + 2, y0 + 2, x1 - 2, y1 - 2, fill="#141418", outline="#3f3f46", width=2)
                c.create_text(cx, y0 + 13, text=it["text"], fill="#e2e8f0", font=("Segoe UI", 9, "bold"))
                pw = min((x1 - x0) * 0.65, 52)
                ph = min((y1 - y0) * 0.34, 20)
                c.create_rectangle(cx - pw / 2, cy + 2 - ph / 2, cx + pw / 2, cy + 2 + ph / 2, fill="#06b6d4", outline="")
                c.create_oval(cx + pw / 2 - ph + 2, cy + 2 - ph / 2 + 2, cx + pw / 2 - 2, cy + 2 + ph / 2 - 2, fill="#05111a", outline="")
                if it.get("xbox") and y1-y0>48:
                    c.create_text(cx, y1 - 10, text=it["xbox"].removeprefix("KEY_"), fill="#d4d4d8", font=("Consolas", 8, "bold"))
            elif t == "panel":
                c.create_rectangle(x0 + 2, y0 + 2, x1 - 2, y1 - 2, fill="#141418", outline="#3f3f46", width=2)
                for gi in range(1, 10):
                    gx = x0 + gi * (x1 - x0) / 10.0
                    c.create_line(gx, y0 + 4, gx, y1 - 4, fill="#163242")
                for gj in range(1, 6):
                    gy = y0 + gj * (y1 - y0) / 6.0
                    c.create_line(x0 + 4, gy, x1 - 4, gy, fill="#163242")
                c.create_text(cx, cy, text="TOUCHPAD", fill="#94a3b8", font=("Segoe UI", 8, "bold"))
            elif it.get("dialSteps"):
                radius = min(x1-x0,y1-y0)*.45
                c.create_oval(cx-radius,cy-radius,cx+radius,cy+radius,fill="#ffd538",outline="#111827",width=3)
                ticks = min(24,it["dialSteps"])
                for i in range(ticks):
                    angle = math.tau*i/ticks
                    dx,dy = radius*math.sin(angle), -radius*math.cos(angle)
                    c.create_line(cx+dx,cy+dy,cx+.8*dx,cy+.8*dy,fill="#111827",width=2)
                c.create_text(cx,cy,text=f"{it['text']}\n{it['dialSteps']}",justify="center",fill="#111827")
            else:
                c.create_rectangle(x0 + 2, y0 + 2, x1 - 2, y1 - 2, fill="#141418", outline="#3f3f46", width=2)
                lbl = f"{it['text']}*" if (t == "button" and it.get("reset")) else it["text"]
                c.create_text(cx, cy, text=lbl, fill="#e2e8f0", font=("Segoe UI", 10, "bold"))
                if it.get("xbox"):
                    c.create_text(cx, y1 - 10, text=f"-> {it['xbox']}", fill="#d4d4d8", font=("Consolas", 8, "bold"))
            # Dashed white bounding box + gear badge (Ref SS style)
            c.create_rectangle(x0, y0, x1, y1, outline="#527086", dash=(5, 4), width=1.5)
            gr = max(6, min(10, int(min(x1 - x0, y1 - y0) * 0.4)))
            gx_c = x0 + gr + 2
            gy_c = min(y0 + 14, cy) if t.startswith("hud_") else y0 + 14
            c.create_oval(gx_c - gr, gy_c - gr, gx_c + gr, gy_c + gr, fill="#ffd451", outline="")
            c.create_text(gx_c, gy_c, text="⚙", fill="#111827", font=("Segoe UI", 8, "bold"))

    def _lm_press(self, event: tk.Event) -> None:
        w = max(1, self.lm_canvas.winfo_width())
        h = max(1, self.lm_canvas.winfo_height())
        self._lm_drag_item = None
        for it in reversed(self.lm_items):
            x0, y0 = it["x"] * w, it["y"] * h
            x1, y1 = (it["x"] + it["width"]) * w, (it["y"] + it["height"]) * h
            cy = (y0 + y1) / 2
            gr = max(6, min(10, int(min(x1 - x0, y1 - y0) * 0.4)))
            gx_c = x0 + gr + 2
            gy_c = min(y0 + 14, cy) if it["type"].startswith("hud_") else y0 + 14
            if abs(event.x - gx_c) <= 13 and abs(event.y - gy_c) <= 13:
                self._lm_edit_dialog(it)
                return
            pad = 8 if it["type"].startswith("hud_") else 0
            if x0 - pad <= event.x <= x1 + pad and y0 - pad <= event.y <= y1 + pad:
                self._lm_drag_item = it
                self._lm_drag_off = (event.x / w - it["x"], event.y / h - it["y"])
                return

    def _lm_canvas_right_click(self, event: tk.Event) -> None:
        w = max(1, self.lm_canvas.winfo_width())
        h = max(1, self.lm_canvas.winfo_height())
        for it in reversed(self.lm_items):
            x0, y0 = it["x"] * w, it["y"] * h
            x1, y1 = (it["x"] + it["width"]) * w, (it["y"] + it["height"]) * h
            pad = 8 if it["type"].startswith("hud_") else 0
            if x0 - pad <= event.x <= x1 + pad and y0 - pad <= event.y <= y1 + pad:
                self._lm_edit_dialog(it)
                return

    def _lm_drag(self, event: tk.Event) -> None:
        it = self._lm_drag_item
        if not it:
            return
        w = max(1, self.lm_canvas.winfo_width())
        h = max(1, self.lm_canvas.winfo_height())
        it["x"] = max(0.0, min(1.0 - it["width"], event.x / w - self._lm_drag_off[0]))
        # Allow dragging bottom of tall controls/pedals below the screen edge (keep top grip reachable!)
        it["y"] = max(0.0, min(0.88, event.y / h - self._lm_drag_off[1]))
        self._draw_layout_canvas()

    def _lm_release(self, _event: tk.Event) -> None:
        self._lm_drag_item = None

    def _lm_edit_dialog(self, it: Dict) -> None:
        dlg = tk.Toplevel(self)
        dlg.title(f"Edit {it['type']}")
        dlg.configure(bg=PANEL)
        dlg.transient(self)
        dlg.grab_set()

        v_txt = tk.StringVar(value=it["text"])
        v_w = tk.IntVar(value=max(5, int(round(it["width"] * 100))))
        v_h = tk.IntVar(value=max(2 if it["type"].startswith("hud_") else 6, int(round(it["height"] * 100))))
        v_pedal = tk.BooleanVar(value=bool(it.get("pedal", False)))
        v_top_pad = tk.IntVar(value=int(max(0, min(45, round(float(it.get("topHoldPct", 16)))))))
        v_rst = tk.BooleanVar(value=bool(it.get("reset", False)))
        v_always = tk.BooleanVar(value=bool(it.get("alwaysShow", False)))
        v_hud_lbl = tk.StringVar(value=HUD_LABEL_BY_KEY.get(it["type"], HUD_TYPE_OPTIONS[1][0]))
        cur_xbox_key = str(it.get("xbox", "")).upper()
        if cur_xbox_key not in XBOX_LABEL_BY_KEY:
            cur_xbox_key = ""
        v_xbox_lbl = tk.StringVar(value=XBOX_LABEL_BY_KEY[cur_xbox_key])
        cur_axis_key = str(it.get("axis", "")).lower()
        if cur_axis_key not in AXIS_LABEL_BY_KEY:
            cur_axis_key = ""
        cur_ax_x = str(it.get("axisX", "")).lower()
        if cur_ax_x not in AXIS_LABEL_BY_KEY:
            cur_ax_x = cur_axis_key if it.get("orientation") == "x" else ""
        cur_ax_y = str(it.get("axisY", "")).lower()
        if cur_ax_y not in AXIS_LABEL_BY_KEY:
            cur_ax_y = cur_axis_key if it.get("orientation") == "y" else ""
        v_axis_lbl = tk.StringVar(value=AXIS_LABEL_BY_KEY[cur_axis_key])
        v_ax_x_lbl = tk.StringVar(value=AXIS_LABEL_BY_KEY[cur_ax_x])
        v_ax_y_lbl = tk.StringVar(value=AXIS_LABEL_BY_KEY[cur_ax_y])

        r = 0
        tk.Label(dlg, text="Label:", bg=PANEL, fg=FG).grid(row=r, column=0, padx=12, pady=6, sticky="w")
        tk.Entry(dlg, textvariable=v_txt, bg=BG, fg=FG, insertbackground=FG, width=26).grid(row=r, column=1, padx=12, pady=6, sticky="we")
        r += 1
        tk.Label(dlg, text="Width (%):", bg=PANEL, fg=FG).grid(row=r, column=0, padx=12, pady=6, sticky="w")
        tk.Spinbox(dlg, from_=5, to=100, textvariable=v_w, bg=BG, fg=FG, buttonbackground=CARD, insertbackground=FG, relief="flat", highlightthickness=0, width=8).grid(row=r, column=1, padx=12, pady=6, sticky="w")
        r += 1
        tk.Label(dlg, text="Height (%):", bg=PANEL, fg=FG).grid(row=r, column=0, padx=12, pady=6, sticky="w")
        tk.Spinbox(dlg, from_=2 if it["type"].startswith("hud_") else 6, to=90, textvariable=v_h, bg=BG, fg=FG, buttonbackground=CARD, insertbackground=FG, relief="flat", highlightthickness=0, width=8).grid(row=r, column=1, padx=12, pady=6, sticky="w")
        r += 1

        if it["type"].startswith("hud_"):
            tk.Label(dlg, text="HUD Type:", bg=PANEL, fg=FG, font=("Segoe UI", 9, "bold")).grid(row=r, column=0, padx=12, pady=6, sticky="w")
            ttk.Combobox(dlg, textvariable=v_hud_lbl, values=[lbl for lbl, _k in HUD_TYPE_OPTIONS], state="readonly", style="Dark.TCombobox", width=26).grid(row=r, column=1, padx=12, pady=6, sticky="we")
            r += 1
            tk.Checkbutton(dlg, text="Always show (even when F1 25 is offline)", variable=v_always, bg=PANEL, fg=FG, selectcolor=BG, activebackground=PANEL, activeforeground=FG).grid(row=r, column=0, columnspan=2, padx=12, pady=4, sticky="w")
            r += 1

        if it["type"] == "slider":
            if it.get("orientation") == "both":
                tk.Label(dlg, text="Axis X (Left/Right):", bg=PANEL, fg=FG, font=("Segoe UI", 9, "bold")).grid(row=r, column=0, padx=12, pady=6, sticky="w")
                ax_x_cb = ttk.Combobox(dlg, textvariable=v_ax_x_lbl, values=[lbl for lbl, _k in AXIS_OPTIONS], state="readonly", style="Dark.TCombobox", width=26)
                ax_x_cb.grid(row=r, column=1, padx=12, pady=6, sticky="we")
                r += 1
                tk.Label(dlg, text="Axis Y (Up/Down):", bg=PANEL, fg=FG, font=("Segoe UI", 9, "bold")).grid(row=r, column=0, padx=12, pady=6, sticky="w")
                ax_y_cb = ttk.Combobox(dlg, textvariable=v_ax_y_lbl, values=[lbl for lbl, _k in AXIS_OPTIONS], state="readonly", style="Dark.TCombobox", width=26)
                ax_y_cb.grid(row=r, column=1, padx=12, pady=6, sticky="we")
                r += 1
                ax_prev = tk.Label(dlg, text=f"Selected: {cur_ax_x.upper() or 'DEF'} / {cur_ax_y.upper() or 'DEF'}", bg=PANEL, fg=FG, font=("Consolas", 9, "bold"))
                ax_prev.grid(row=r, column=0, columnspan=2, padx=12, pady=(0, 4), sticky="w")
                r += 1

                def on_ax_xy(_e=None) -> None:
                    kx = AXIS_KEY_BY_LABEL.get(v_ax_x_lbl.get(), "")
                    ky = AXIS_KEY_BY_LABEL.get(v_ax_y_lbl.get(), "")
                    it["axisX"] = kx
                    it["axisY"] = ky
                    ax_prev.config(text=f"Selected: {kx.upper() or 'DEF'} / {ky.upper() or 'DEF'}")
                    self._draw_layout_canvas()

                ax_x_cb.bind("<<ComboboxSelected>>", on_ax_xy)
                ax_y_cb.bind("<<ComboboxSelected>>", on_ax_xy)
            else:
                tk.Label(dlg, text="Axis Target:", bg=PANEL, fg=FG, font=("Segoe UI", 9, "bold")).grid(row=r, column=0, padx=12, pady=6, sticky="w")
                axis_cb = ttk.Combobox(dlg, textvariable=v_axis_lbl, values=[lbl for lbl, _k in AXIS_OPTIONS], state="readonly", style="Dark.TCombobox", width=26)
                axis_cb.grid(row=r, column=1, padx=12, pady=6, sticky="we")
                r += 1
                tk.Checkbutton(dlg, text="Pedal mode (0->100%, springs back to 0 on release)", variable=v_pedal, bg=PANEL, fg=FG, selectcolor=BG, activebackground=PANEL, activeforeground=FG).grid(row=r, column=0, columnspan=2, padx=12, pady=4, sticky="w")
                r += 1
                tk.Label(dlg, text="Top Rest Space % (above 100%):", bg=PANEL, fg=MUTED, font=("Segoe UI", 9)).grid(row=r, column=0, padx=12, pady=4, sticky="w")
                tk.Spinbox(dlg, from_=0, to=45, increment=2, textvariable=v_top_pad, bg=BG, fg=FG, buttonbackground=CARD, relief="flat", width=8).grid(row=r, column=1, padx=12, pady=4, sticky="w")
                r += 1

        if it["type"] in ("button", "toggle"):
            tk.Label(dlg, text="Gamepad / Keyboard:", bg=PANEL, fg=FG, font=("Segoe UI", 9, "bold")).grid(row=r, column=0, padx=12, pady=6, sticky="w")
            x_row = tk.Frame(dlg, bg=PANEL)
            x_row.grid(row=r, column=1, padx=12, pady=6, sticky="we")
            is_combo = ("+" in cur_xbox_key) or ("," in cur_xbox_key)
            combo_state = {"val": cur_xbox_key}
            xbox_cb = ttk.Combobox(x_row, textvariable=v_xbox_lbl, values=[lbl for lbl, _k in XBOX_BTN_OPTIONS], state="readonly", style="Dark.TCombobox", width=20)
            xbox_cb.pack(side="left", fill="x", expand=True)
            r += 1

            lbl_preview = tk.Label(dlg, text=f"Selected: {cur_xbox_key.removeprefix('KEY_') or 'Default (by order)'}", bg=PANEL, fg=FG, font=("Consolas", 9, "bold"))
            lbl_preview.grid(row=r, column=0, columnspan=2, padx=12, pady=(0, 4), sticky="w")
            r += 1

            def on_xbox_pick(_e=None) -> None:
                chosen = XBOX_KEY_BY_LABEL.get(v_xbox_lbl.get(), "")
                combo_state["val"] = chosen
                it["xbox"] = chosen
                lbl_preview.config(text=f"Selected: {chosen.removeprefix('KEY_') or 'Default (by order)'}")
                self._draw_layout_canvas()

            def open_combo_picker() -> None:
                c_keys = ["A", "B", "X", "Y", "LB", "RB", "LT", "RT", "BACK", "START", "L3", "R3", "GUIDE", "TP_CLICK", "DPAD_UP", "DPAD_DOWN", "DPAD_LEFT", "DPAD_RIGHT"]
                c_disp = {"A": "A / ✕", "B": "B / ○", "X": "X / □", "Y": "Y / △", "LB": "LB / L1", "RB": "RB / R1", "LT": "LT / L2", "RT": "RT / R2", "BACK": "BACK / CRT", "START": "START / OPT", "GUIDE": "GUIDE / PS"}
                cur_set = {p.strip().upper() for p in combo_state["val"].replace(",", "+").split("+") if p.strip()}
                cdlg = tk.Toplevel(dlg)
                cdlg.title("Combine Multiple Inputs (max 4)")
                cdlg.configure(bg=PANEL)
                cdlg.transient(dlg)
                cdlg.grab_set()
                tk.Label(cdlg, text="Tick up to 4 buttons to press simultaneously (e.g. Y + B):", bg=PANEL, fg=MUTED, font=("Segoe UI", 9)).pack(padx=12, pady=(10, 6))
                grid_f = tk.Frame(cdlg, bg=PANEL)
                grid_f.pack(padx=12, pady=4)
                vars_map: Dict[str, tk.BooleanVar] = {}
                for idx, ck in enumerate(c_keys):
                    bv = tk.BooleanVar(value=(ck in cur_set))
                    vars_map[ck] = bv
                    tk.Checkbutton(grid_f, text=c_disp.get(ck, ck), variable=bv, bg=PANEL, fg=FG, selectcolor=BG, activebackground=PANEL, activeforeground=FG, width=13, anchor="w").grid(row=idx // 3, column=idx % 3, sticky="w", padx=4, pady=2)

                def apply_combo() -> None:
                    picked = [ck for ck in c_keys if vars_map[ck].get()][:4]
                    val = "+".join(picked)
                    combo_state["val"] = val
                    it["xbox"] = val
                    if val in XBOX_LABEL_BY_KEY:
                        v_xbox_lbl.set(XBOX_LABEL_BY_KEY[val])
                    lbl_preview.config(text=f"Selected: {val or 'Default (by order)'}")
                    if len(picked) > 1 and len(v_txt.get().strip()) <= 4:
                        v_txt.set(val)
                    self._draw_layout_canvas()
                    cdlg.destroy()

                tk.Button(cdlg, text="Apply Combo", bg=GREEN, fg=FG, relief="flat", padx=14, pady=4, command=apply_combo).pack(pady=(8, 12))

            tk.Button(x_row, text="Combo...", bg=CARD, fg=FG, relief="flat", padx=8, pady=2, command=open_combo_picker).pack(side="left", padx=(4, 0))
            xbox_cb.bind("<<ComboboxSelected>>", on_xbox_pick)
            if is_combo:
                lbl_preview.config(text=f"Selected Combo: {cur_xbox_key}")

        if it["type"] == "button":
            tk.Checkbutton(dlg, text="Reset / Re-center gyro button", variable=v_rst, bg=PANEL, fg=FG, selectcolor=BG, activebackground=PANEL, activeforeground=FG).grid(row=r, column=0, columnspan=2, padx=12, pady=4, sticky="w")
            r += 1

        if it.get("dialSteps"):
            positions = tk.StringVar(value=str(it["dialSteps"]))
            keys = tk.StringVar(value=it.get("dialKeys","V/C"))
            for title, var in (("Positions",positions),("CW/CCW or A,B,C…",keys)):
                tk.Label(dlg,text=title,bg=PANEL,fg=FG).grid(row=r,column=0,sticky="w",padx=12)
                tk.Entry(dlg,textvariable=var,bg=BG,fg=FG,insertbackground=FG).grid(row=r,column=1,sticky="ew",pady=4)
                r += 1

        def apply() -> None:
            if it.get("dialSteps"):
                value = positions.get().strip()
                n = int(value) if value.isdecimal() and len(value)<=10 else 0
                raw = keys.get().upper().replace(" ","")
                slash = "/" in raw
                tokens = raw.split("/" if slash else ",")
                if not 2 <= n <= 2147483647 or len(tokens)!=(2 if slash else n) or any("KEY_"+k not in fp.KEY_NAMES for k in tokens):
                    messagebox.showerror("Dial","Use at least 2 positions and two direction keys (V/C) or one key per position (A,B,C).",parent=dlg)
                    return
                it.update(dialSteps=n,dialKeys=raw)
            it["text"] = v_txt.get().strip()
            it["width"] = max(0.05, min(1.00, v_w.get() / 100.0))
            min_h = 0.02 if it["type"].startswith("hud_") else 0.06
            it["height"] = max(min_h, min(1.50, v_h.get() / 100.0))
            if it["x"] + it["width"] > 1.0:
                it["x"] = 1.0 - it["width"]
            it["y"] = max(0.0, min(0.88, it["y"]))
            it["pedal"] = bool(v_pedal.get())
            it["topHoldPct"] = int(max(0, min(45, v_top_pad.get())))
            it["reset"] = bool(v_rst.get())
            it["alwaysShow"] = bool(v_always.get())
            if it["type"].startswith("hud_"):
                it["type"] = HUD_KEY_BY_LABEL.get(v_hud_lbl.get(), it["type"])
            if it["type"] in ("button", "toggle"):
                # Preserve multi-input combo value (e.g. "Y+B") unless user picked a single item in dropdown
                chosen = combo_state["val"] if "combo_state" in locals() else XBOX_KEY_BY_LABEL.get(v_xbox_lbl.get(), "")
                it["xbox"] = chosen
            else:
                it["xbox"] = ""
            if it["type"] == "slider" and it.get("orientation") == "both":
                it["axisX"] = AXIS_KEY_BY_LABEL.get(v_ax_x_lbl.get(), "")
                it["axisY"] = AXIS_KEY_BY_LABEL.get(v_ax_y_lbl.get(), "")
                it["axis"] = ""
            else:
                akey = AXIS_KEY_BY_LABEL.get(v_axis_lbl.get(), "")
                it["axis"] = akey
                if it.get("orientation") == "x":
                    it["axisX"] = akey
                elif it.get("orientation") == "y":
                    it["axisY"] = akey
            self._draw_layout_canvas()
            dlg.destroy()

        def delete() -> None:
            self.lm_items.remove(it)
            self._draw_layout_canvas()
            dlg.destroy()

        btns = tk.Frame(dlg, bg=PANEL)
        btns.grid(row=r, column=0, columnspan=2, pady=12)
        tk.Button(btns, text="Apply", bg=GREEN, fg=FG, relief="flat", padx=14, pady=4, command=apply).pack(side="left", padx=4)
        tk.Button(btns, text="Delete", bg=RED, fg=FG, relief="flat", padx=14, pady=4, command=delete).pack(side="left", padx=4)
        tk.Button(btns, text="Cancel", bg=BORDER, fg=FG, relief="flat", padx=14, pady=4, command=dlg.destroy).pack(side="left", padx=4)

    def _lm_clear(self) -> None:
        self.lm_items.clear()
        self._draw_layout_canvas()

    def _lm_save_json_as(self) -> None:
        path = filedialog.asksaveasfilename(
            initialdir=self._lm_phone_dir(),
            defaultextension=".json",
            filetypes=[("JSON Layout", "*.json")],
            initialfile=f"{self._lm_slug(self.lm_name.get())}.json",
        )
        if not path:
            return
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self._lm_build_payload(), f, indent=2)
        self._lm_current_file = path
        self._lm_refresh_phone_layouts()
        messagebox.showinfo("Saved", f"Saved JSON layout to:\n{path}")

    def _lm_load_json(self) -> None:
        path = filedialog.askopenfilename(
            initialdir=self._lm_phone_dir(),
            filetypes=[("JSON Layout", "*.json")],
        )
        if not path:
            return
        self._lm_load_from_path(path)

    def _lm_export_xml(self) -> None:
        path = filedialog.asksaveasfilename(defaultextension=".xml", filetypes=[("XML Layout", "*.xml")], initialfile="fastroller_layout.xml")
        if not path:
            return
        name = xml_escape(self.lm_name.get().strip() or "Custom Layout")
        lines = [
            f'<layout title="{name}" description="Custom {self.lm_mode.get()}" mode="{self.lm_mode.get()}" steering="accel" width="1" height="1">'
        ]
        for it in self.lm_items:
            t = it["type"]
            if t == "button":
                rst = ' reset="true"' if it.get("reset") else ""
                lines.append(f'  <button x="{it["x"]}" y="{it["y"]}" width="{it["width"]}" height="{it["height"]}"{rst}>{xml_escape(it["text"])}</button>')
            elif t.startswith("hud_"):
                continue  # HUD widgets are JSON-only local display elements
            elif t == "toggle":
                lines.append(f'  <toggle x="{it["x"]}" y="{it["y"]}" width="{it["width"]}" height="{it["height"]}">{xml_escape(it["text"])}</toggle>')
            else:
                p_attr = ' pedal="true"' if it.get("pedal") else ""
                lines.append(f'  <{t} x="{it["x"]}" y="{it["y"]}" width="{it["width"]}" height="{it["height"]}" type="{it["orientation"]}"{p_attr} />')
        lines.append("</layout>")
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        messagebox.showinfo("Exported", f"Exported XML layout to:\n{path}")

    def _check_for_updates(self, manual: bool = False) -> None:
        if self._update_busy:
            return
        self._update_busy = True
        if manual and hasattr(self, "btn_check_upd"):
            self.btn_check_upd.config(text="Checking...")

        def worker() -> None:
            try:
                info = _fetch_latest_release(timeout=6.0)
                cur = _parse_version(APP_VERSION)
                if info["version"] > cur and info["asset_url"]:
                    if manual or getattr(sys, "frozen", False):
                        self._download_update_worker(info)
                    else:
                        self._update_queue.put(("update_available_src", info))
                elif manual:
                    self._update_queue.put(("up_to_date", info["tag"] or f"v{APP_VERSION}"))
            except Exception as exc:
                if manual:
                    self._update_queue.put(("update_error", str(exc)))
            finally:
                self._update_queue.put(("update_done", None))

        threading.Thread(target=worker, name="FastrollerUpdater", daemon=True).start()

    def _download_update_worker(self, info: Dict) -> None:
        setup_path = os.path.join(tempfile.gettempdir(), "Fastroller-Setup-update.exe")
        tmp_path = setup_path + ".part"
        req = urllib.request.Request(
            info["asset_url"],
            headers={"User-Agent": f"Fastroller-PC/{APP_VERSION}"},
        )
        sha = hashlib.sha256()
        total_read = 0
        with urllib.request.urlopen(req, timeout=30.0) as resp, open(tmp_path, "wb") as out:
            while True:
                chunk = resp.read(65536)
                if not chunk:
                    break
                out.write(chunk)
                sha.update(chunk)
                total_read += len(chunk)
        if total_read < 5_000_000:
            try:
                os.remove(tmp_path)
            except OSError:
                pass
            raise RuntimeError("Downloaded update file looks incomplete.")
        expected = str(info.get("asset_sha256", "")).lower()
        actual = sha.hexdigest().lower()
        if expected and actual != expected:
            try:
                os.remove(tmp_path)
            except OSError:
                pass
            raise RuntimeError(f"SHA-256 mismatch (expected {expected[:12]}..., got {actual[:12]}...).")
        os.replace(tmp_path, setup_path)
        self._update_queue.put(("update_ready", (setup_path, info)))

    def _handle_update_event(self, ev: tuple) -> None:
        kind, payload = ev
        if kind == "update_done":
            self._update_busy = False
            if hasattr(self, "btn_check_upd"):
                self.btn_check_upd.config(text="Updates")
            return
        if kind == "up_to_date":
            messagebox.showinfo("Up to Date", f"You're running the latest Fastroller (v{APP_VERSION})!")
            return
        if kind == "update_error":
            messagebox.showwarning("Update Check Failed", f"Could not check GitHub for updates:\n{payload}")
            return
        if kind == "update_available_src":
            info = payload
            messagebox.showinfo(
                "Update Available",
                f"Fastroller {info['tag']} is available (running from source v{APP_VERSION}).\n\nDownload:\n{info['url']}",
            )
            return
        if kind == "update_ready":
            setup_path, info = payload
            if self._in_tray:
                self._restore_from_tray()
            if not getattr(sys, "frozen", False):
                messagebox.showinfo(
                    "Update Downloaded",
                    f"Fastroller {info['tag']} was downloaded and SHA-256 verified!\n\nInstaller:\n{setup_path}",
                )
                return
            notes_preview = (info.get("notes") or "")[:360]
            msg = (
                f"Fastroller {info['tag']} has been downloaded & SHA-256 verified!\n\n"
                f"{notes_preview}\n\n"
                "Install now and restart Fastroller?"
            )
            if messagebox.askyesno("Install Fastroller Update", msg):
                self._launch_updater_and_exit(setup_path)

    def _launch_updater_and_exit(self, setup_path: str) -> None:
        exe_path = os.path.abspath(sys.executable)
        exe_dir = os.path.dirname(exe_path) or tempfile.gettempdir()
        # Strip PyInstaller bootloader env vars so the relaunched --onefile exe
        # does NOT try to load python315.dll from the deleted parent _MEI* folder!
        clean_env = os.environ.copy()
        for k in list(clean_env.keys()):
            ku = k.upper()
            if ku == "_MEIPASS2" or ku.startswith("_PYI_"):
                clean_env.pop(k, None)
        clean_env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass and "PATH" in clean_env:
            mp_norm = os.path.normcase(os.path.normpath(meipass))
            parts = [
                p for p in clean_env["PATH"].split(os.pathsep)
                if p and os.path.normcase(os.path.normpath(p)) != mp_norm
            ]
            clean_env["PATH"] = os.pathsep.join(parts)

        # Preferred: run a tiny VBScript via wscript.exe (pure GUI subsystem —
        # NEVER flashes a console or Windows Terminal tab on Windows 11!).
        wscript = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "wscript.exe")
        if os.path.isfile(wscript):
            vbs_path = os.path.join(tempfile.gettempdir(), "fastroller_apply_update.vbs")
            vq = lambda s: s.replace('"', '""')
            vbs_lines = [
                "On Error Resume Next",
                "WScript.Sleep 2000",
                'Set sh = CreateObject("WScript.Shell")',
                'Set penv = sh.Environment("PROCESS")',
                'penv.Remove "_MEIPASS2"',
                'penv("PYINSTALLER_RESET_ENVIRONMENT") = "1"',
                f'sh.CurrentDirectory = "{vq(exe_dir)}"',
                f'sh.Run """{vq(setup_path)}"" /VERYSILENT /SUPPRESSMSGBOXES /NORESTART /CURRENTUSER", 0, True',
                f'sh.Run """{vq(exe_path)}""", 1, False',
                'CreateObject("Scripting.FileSystemObject").DeleteFile WScript.ScriptFullName, True',
            ]
            with open(vbs_path, "w", encoding="utf-16") as vf:
                vf.write("\r\n".join(vbs_lines) + "\r\n")
            subprocess.Popen(
                [wscript, "//B", "//NoLogo", vbs_path],
                cwd=exe_dir,
                env=clean_env,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                close_fds=True,
            )
            self._force_exit()
            return

        # Fallback: cmd.exe with CREATE_NO_WINDOW ONLY (NEVER combine with DETACHED_PROCESS,
        # which makes Windows ignore CREATE_NO_WINDOW and allocate a visible terminal tab!).
        bat_path = os.path.join(tempfile.gettempdir(), "fastroller_apply_update.bat")
        bat_lines = [
            "@echo off",
            'set "_MEIPASS2="',
            'set "PYINSTALLER_RESET_ENVIRONMENT=1"',
            'for /f "delims==" %%V in (\'set _PYI_ 2^>nul\') do set "%%V="',
            "ping 127.0.0.1 -n 3 >nul",
            f'start /wait "" "{setup_path}" /VERYSILENT /SUPPRESSMSGBOXES /NORESTART /CURRENTUSER',
            f'start "" /D "{exe_dir}" "{exe_path}"',
            'del "%~f0"',
        ]
        with open(bat_path, "w", encoding="utf-8") as bf:
            bf.write("\r\n".join(bat_lines) + "\r\n")
        si = None
        if hasattr(subprocess, "STARTUPINFO"):
            si = subprocess.STARTUPINFO()
            si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            si.wShowWindow = 0
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        subprocess.Popen(
            ["cmd.exe", "/c", bat_path],
            cwd=exe_dir,
            env=clean_env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            close_fds=True,
            startupinfo=si,
            creationflags=flags,
        )
        self._force_exit()

    def _hide_to_tray(self, show_balloon: bool = False) -> None:
        if not getattr(self, "_tray_ok", False):
            self.iconify()
            return
        self._in_tray = True
        self.withdraw()
        if show_balloon and not self._tray_hint_shown:
            self._tray_hint_shown = True
            self._tray.show_balloon(
                "Fastroller running in background",
                "Controllers, telemetry, and laser stay active. Click the tray icon to reopen or right-click to Exit.",
            )

    def _restore_from_tray(self) -> None:
        self._in_tray = False
        self.deiconify()
        self.lift()
        self.attributes("-topmost", True)
        self.after(150, lambda: self.attributes("-topmost", False))
        self.focus_force()

    def _on_close(self) -> None:
        if getattr(self, "_tray_ok", False) and hasattr(self, "var_min_to_tray") and self.var_min_to_tray.get():
            self._save_settings()
            self._hide_to_tray(show_balloon=True)
            return
        self._force_exit()

    def _power_colors(self):
        return BG, FG, PANEL, MUTED, ACCENT

    def _force_exit(self) -> None:
        self.iphone.stop()
        self.speaker.stop()
        self.power_controls.disable()
        try:
            self._cam_rx.stop_snap_server()
        except Exception:
            pass
        self._save_settings()
        self._closing = True
        if hasattr(self, "_tray"):
            self._tray.stop()
        for sl in self.players.values():
            sl.stop_event.set()
        # Wait briefly so worker threads run finally: -> xbox.close()/ds4.close() and unplug ViGEmBus cleanly!
        for sl in self.players.values():
            t = sl.worker_thread
            if t is not None and t.is_alive():
                t.join(timeout=1.5)
        if hasattr(self, "_qr_server"):
            self._qr_server.stop()
        if hasattr(self, "_mic_rx"):
            self._mic_rx.stop()
        if hasattr(self, "_cam_rx"):
            self._cam_rx.stop()
        self.telemetry_listener.stop()
        if hasattr(self, "_laser_overlay"):
            self._laser_overlay.destroy()
        self.destroy()


def _acquire_single_instance(notify_show: bool = True) -> Optional[int]:
    """
    Ensure only ONE Fastroller PC instance runs per Windows user session.
    Returns a kept-alive mutex handle if this is the primary instance, or None
    if another instance is already running (after asking it to come to front).
    """
    if os.name != "nt":
        return 1
    try:
        import ctypes
        from ctypes import wintypes

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.CreateMutexW.argtypes = (ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR)
        kernel32.CreateMutexW.restype = wintypes.HANDLE
        handle = kernel32.CreateMutexW(None, False, "Local\\FastrollerPC_SingleInstance")
        err = ctypes.get_last_error()
        if handle and err == 183:  # ERROR_ALREADY_EXISTS
            if notify_show:
                user32 = ctypes.windll.user32
                user32.FindWindowW.argtypes = (wintypes.LPCWSTR, wintypes.LPCWSTR)
                user32.FindWindowW.restype = wintypes.HWND
                user32.PostMessageW.argtypes = (wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
                user32.AllowSetForegroundWindow.argtypes = (wintypes.DWORD,)
                try:
                    user32.AllowSetForegroundWindow(0xFFFFFFFF)  # ASFW_ANY
                except Exception:
                    pass
                hwnd = user32.FindWindowW(None, "FastrollerPC_TrayIPC")
                if hwnd:
                    user32.PostMessageW(hwnd, WinSystemTray.WM_SHOW_EXISTING, 0, 0)
            kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
            kernel32.CloseHandle(handle)
            return None
        return int(handle) if handle else 1
    except Exception:
        return 1


_SINGLE_INSTANCE_HANDLE: Optional[int] = None


if __name__ == "__main__":
    start_tray = ("--tray" in sys.argv or "--minimized" in sys.argv)
    _SINGLE_INSTANCE_HANDLE = _acquire_single_instance(notify_show=not start_tray)
    if _SINGLE_INSTANCE_HANDLE is None:
        sys.exit(0)
    app = FastrollerGUI(start_in_tray=start_tray)
    app.mainloop()
