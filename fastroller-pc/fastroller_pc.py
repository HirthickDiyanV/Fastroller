#!/usr/bin/env python3
"""
Fastroller PC Receiver (ViGEmBus + Win32 SendInput)

Connects to Fastroller / DroidPad Android app over USB (ADB) or Wi-Fi
using the binary DPAD TCP protocol (port 3141) with TCP_NODELAY and
feeds:
  - Joystick mode  -> ViGEmBus virtual Xbox 360 controller (vgamepad)
  - Mouse mode     -> Win32 SendInput (relative mouse / trackpad)
  - AbsMouse mode  -> Win32 SendInput (absolute virtual desktop pointer)
  - Slideshow mode -> Win32 SendInput (keystrokes)
"""

from __future__ import annotations

import argparse
import ctypes
from ctypes import wintypes
import math
import os
import re
import select
import shutil
import socket
import struct
import subprocess
import sys
import time
from collections import deque
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

# Protocol constants (matching BinarySerialiser.java / dataDecode.hpp)
import json
from fastroller_f1 import Dashboard, shift_lights

APP_VERSION = "6.8.0"
# Shared button IDs 64+ with Android and the web layout editor.
KEY_CODES = dict(enumerate([65, 66, 67, 68, 69, 70, 71, 72, 73, 74, 75, 76, 77, 78, 79, 80, 81, 82, 83, 84, 85, 86, 87, 88, 89, 90, 48, 49, 50, 51, 52, 53, 54, 55, 56, 57, 112, 113, 114, 115, 116, 117, 118, 119, 120, 121, 122, 123, 32, 13, 38, 40, 37, 39],64))
KEY_NAMES = ['KEY_A', 'KEY_B', 'KEY_C', 'KEY_D', 'KEY_E', 'KEY_F', 'KEY_G', 'KEY_H', 'KEY_I', 'KEY_J', 'KEY_K', 'KEY_L', 'KEY_M', 'KEY_N', 'KEY_O', 'KEY_P', 'KEY_Q', 'KEY_R', 'KEY_S', 'KEY_T', 'KEY_U', 'KEY_V', 'KEY_W', 'KEY_X', 'KEY_Y', 'KEY_Z', 'KEY_0', 'KEY_1', 'KEY_2', 'KEY_3', 'KEY_4', 'KEY_5', 'KEY_6', 'KEY_7', 'KEY_8', 'KEY_9', 'KEY_F1', 'KEY_F2', 'KEY_F3', 'KEY_F4', 'KEY_F5', 'KEY_F6', 'KEY_F7', 'KEY_F8', 'KEY_F9', 'KEY_F10', 'KEY_F11', 'KEY_F12', 'KEY_SPACE', 'KEY_ENTER', 'KEY_UP', 'KEY_DOWN', 'KEY_LEFT', 'KEY_RIGHT']
PROTOCOL_VERSION = 1
MODE_SPEAKER = 6
MODE_KEYBOARD = 5
MODE_JS = 1
MODE_ABSMOUSE = 2
MODE_MOUSE = 3
MODE_SLIDE = 4

HEADER_FLAG_HAS_ACCEL = 0x1
HEADER_FLAG_HAS_GYRO = 0x2
HEADER_FLAG_STOP = 0x4

CMD_STOP = 1
CMD_RUMBLE = 2
CMD_TELEMETRY = 3
CMD_HAPTIC_CFG = 4
CMD_VERSION_WARN = 5
CMD_LAYOUT_SYNC_FILE = 6
RUMBLE_STRUCT = struct.Struct(">4sIBB")
TELEMETRY_STRUCT = struct.Struct(">4sIHbBBBBHb")  # 18 bytes: sig, cmd, speed, gear, rpmPct, ersPct, ersMode, flags, rpmBits, suggestedGear
HAPTIC_CFG_STRUCT = struct.Struct(">4sIBBB")      # 11 bytes: sig, cmd, upshiftPct, curbPct, offtrackPct
VERSION_WARN_HEAD = struct.Struct(">4sIBH")       # 11 bytes: sig, cmd, severity, utf8_len
LAYOUT_SYNC_HEAD = struct.Struct(">4sIHI")        # 14 bytes: sig, cmd, path_len, data_len

# F1 25 UDP Telemetry constants
F1_HEADER_STRUCT = struct.Struct("<HBBBBBQfIIBB")  # 29 bytes
F1_HEADER_SIZE = F1_HEADER_STRUCT.size
F1_CAR_TELEM_HEAD = struct.Struct("<HfffBbHBBH")   # first 22 bytes of CarTelemetryData
F1_CAR_STATUS_STRUCT = struct.Struct("<BBBBBfffHHBBHBBBbfffBfffB")  # 55 bytes

TEL_FLAG_DRS_ACTIVE = 0x01
TEL_FLAG_DRS_ALLOWED = 0x02
TEL_FLAG_PIT_LIMITER = 0x04
TEL_FLAG_UPSHIFT = 0x08
TEL_FLAG_ON_CURB = 0x10
TEL_FLAG_OFF_TRACK = 0x20
TEL_FLAG_HUD_ENABLED = 0x40
TEL_FLAG_HAPTICS_ENABLED = 0x80

ITEM_FLAG_BUTTON = 0x1
ITEM_FLAG_TOGGLE_BUTTON = 0x2 | ITEM_FLAG_BUTTON
ITEM_FLAG_SLIDER = 0x4
ITEM_FLAG_TRACKPAD = 0x8
ITEM_FLAG_HAS_X_AXIS = 0x10
ITEM_FLAG_HAS_Y_AXIS = 0x20
ITEM_FLAG_IS_RESET = 0x40
ITEM_FLAG_IS_PEDAL = 0x80
ITEM_FLAG_TP_F2 = 0x100

AXIS_CODE_TO_NAME = {
    1: "lx",
    2: "ly",
    3: "rx",
    4: "ry",
    5: "lt",
    6: "rt",
    7: "none",
}

HEADER_STRUCT = struct.Struct(">4sII10f")
HEADER_SIZE = HEADER_STRUCT.size  # 52 bytes
ELEMENT_STRUCT = struct.Struct(">Iiii")
ELEMENT_SIZE = ELEMENT_STRUCT.size  # 16 bytes

SLIDER_TOT = 16384.0
AXIS_SIZE = 32767.0
GAMMA_CONST = 6.0

def _resource_base_dir() -> str:
    if getattr(sys, "frozen", False):
        return getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(sys.executable)))
    return os.path.dirname(os.path.abspath(__file__))


def _app_exe_dir() -> str:
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


DEFAULT_ADB_PATHS = (
    os.path.join(_app_exe_dir(), "adb", "adb.exe"),
    os.path.join(_resource_base_dir(), "adb", "adb.exe"),
    r"C:\Program Files\DroidPad\data\adb\adb.exe",
    r"C:\Program Files (x86)\DroidPad\data\adb\adb.exe",
)


# ---------------------------------------------------------------------------
# Win32 SendInput (64-bit / 32-bit safe)
# ---------------------------------------------------------------------------
INPUT_MOUSE = 0
INPUT_KEYBOARD = 1

MOUSEEVENTF_MOVE = 0x0001
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_RIGHTDOWN = 0x0008
MOUSEEVENTF_RIGHTUP = 0x0010
MOUSEEVENTF_MIDDLEDOWN = 0x0020
MOUSEEVENTF_MIDDLEUP = 0x0040
MOUSEEVENTF_WHEEL = 0x0800
MOUSEEVENTF_HWHEEL = 0x1000
MOUSEEVENTF_VIRTUALDESK = 0x4000
MOUSEEVENTF_ABSOLUTE = 0x8000

KEYEVENTF_KEYUP = 0x0002

VK_CONTROL = 0x11
VK_UP = 0x26
VK_DOWN = 0x28
VK_HOME = 0x24
VK_END = 0x23
VK_ESCAPE = 0x1B
VK_F5 = 0x74

ULONG_PTR = ctypes.c_uint64 if ctypes.sizeof(ctypes.c_void_p) == 8 else ctypes.c_uint32


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [
        ("uMsg", wintypes.DWORD),
        ("wParamL", wintypes.WORD),
        ("wParamH", wintypes.WORD),
    ]


class _INPUT_UNION(ctypes.Union):
    _fields_ = [
        ("mi", MOUSEINPUT),
        ("ki", KEYBDINPUT),
        ("hi", HARDWAREINPUT),
    ]


class INPUT(ctypes.Structure):
    _fields_ = [
        ("type", wintypes.DWORD),
        ("u", _INPUT_UNION),
    ]


_SendInput = ctypes.windll.user32.SendInput
_SendInput.argtypes = (wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int)
_SendInput.restype = wintypes.UINT


class WinMouseKeyboard:
    def __init__(self) -> None:
        self.prev_buttons = (False, False, False)
        self.prev_abs: Optional[Tuple[int, int]] = None
        self.key_states: dict[int, bool] = {}

    def _send_events(self, events: List[INPUT]) -> bool:
        if not events:
            return True
        arr = (INPUT * len(events))(*events)
        return _SendInput(len(events), arr, ctypes.sizeof(INPUT)) == len(events)

    def _button_flags(self, left: bool, middle: bool, right: bool) -> int:
        pl, pm, pr = self.prev_buttons
        flags = 0
        if left != pl:
            flags |= MOUSEEVENTF_LEFTDOWN if left else MOUSEEVENTF_LEFTUP
        if middle != pm:
            flags |= MOUSEEVENTF_MIDDLEDOWN if middle else MOUSEEVENTF_MIDDLEUP
        if right != pr:
            flags |= MOUSEEVENTF_RIGHTDOWN if right else MOUSEEVENTF_RIGHTUP
        self.prev_buttons = (left, middle, right)
        return flags

    def send_mouse(self, dx: int, dy: int, left: bool, middle: bool, right: bool, wheel_clicks: int, hwheel_clicks: int = 0, wheel_raw: int = 0, hwheel_raw: int = 0) -> None:
        events: List[INPUT] = []
        bflags = self._button_flags(left, middle, right)
        if bflags:
            events.append(INPUT(type=INPUT_MOUSE, u=_INPUT_UNION(mi=MOUSEINPUT(0, 0, 0, bflags, 0, 0))))
        w_data = wheel_raw if wheel_raw else wheel_clicks * 120
        hw_data = hwheel_raw if hwheel_raw else hwheel_clicks * 120
        if w_data:
            events.append(INPUT(type=INPUT_MOUSE, u=_INPUT_UNION(mi=MOUSEINPUT(0, 0, w_data, MOUSEEVENTF_WHEEL, 0, 0))))
        if hw_data:
            events.append(INPUT(type=INPUT_MOUSE, u=_INPUT_UNION(mi=MOUSEINPUT(0, 0, hw_data, MOUSEEVENTF_HWHEEL, 0, 0))))
        if dx or dy:
            events.append(INPUT(type=INPUT_MOUSE, u=_INPUT_UNION(mi=MOUSEINPUT(dx, dy, 0, MOUSEEVENTF_MOVE, 0, 0))))
        self._send_events(events)

    def send_ctrl_wheel(self, wheel_clicks: int) -> None:
        if not wheel_clicks:
            return
        events: List[INPUT] = [
            INPUT(type=INPUT_KEYBOARD, u=_INPUT_UNION(ki=KEYBDINPUT(VK_CONTROL, 0, 0, 0, 0))),
            INPUT(type=INPUT_MOUSE, u=_INPUT_UNION(mi=MOUSEINPUT(0, 0, wheel_clicks * 120, MOUSEEVENTF_WHEEL, 0, 0))),
            INPUT(type=INPUT_KEYBOARD, u=_INPUT_UNION(ki=KEYBDINPUT(VK_CONTROL, 0, KEYEVENTF_KEYUP, 0, 0))),
        ]
        self._send_events(events)

    def send_abs_mouse(self, x: int, y: int, left: bool, middle: bool, right: bool, wheel_clicks: int) -> None:
        events: List[INPUT] = []
        bflags = self._button_flags(left, middle, right)
        if bflags:
            events.append(INPUT(type=INPUT_MOUSE, u=_INPUT_UNION(mi=MOUSEINPUT(0, 0, 0, bflags, 0, 0))))
        if wheel_clicks:
            events.append(INPUT(type=INPUT_MOUSE, u=_INPUT_UNION(mi=MOUSEINPUT(0, 0, wheel_clicks * 120, MOUSEEVENTF_WHEEL, 0, 0))))
        pos = (max(0, min(65535, x)), max(0, min(65535, y)))
        if pos != self.prev_abs:
            events.append(
                INPUT(
                    type=INPUT_MOUSE,
                    u=_INPUT_UNION(
                        mi=MOUSEINPUT(pos[0], pos[1], 0, MOUSEEVENTF_ABSOLUTE | MOUSEEVENTF_MOVE | MOUSEEVENTF_VIRTUALDESK, 0, 0)
                    ),
                )
            )
            self.prev_abs = pos
        self._send_events(events)

    def type_text(self, text):
        # Send UTF-16 code units as Unicode keyboard events, leaving the clipboard alone.
        raw = text.encode("utf-16-le")
        events = []
        for (unit,) in struct.iter_unpack("<H",raw):
            for flags in (4,4 | KEYEVENTF_KEYUP):
                events.append(INPUT(type=INPUT_KEYBOARD,u=_INPUT_UNION(ki=KEYBDINPUT(0,unit,flags,0,0))))
        for start in range(0,len(events),128):
            self._send_events(events[start:start+128])

    def controller_keys(self, codes):
        wanted = {KEY_CODES[c] for c in codes if c in KEY_CODES} if Dashboard.style.get("keyboard") else set()
        held = {vk for vk,pressed in self.key_states.items() if pressed}
        if held != wanted:
            # Physical scan codes are also consumed by games using DirectInput.
            for vk in sorted(held ^ wanted):
                down = vk in wanted
                scan = ctypes.windll.user32.MapVirtualKeyW(vk,0)
                flags = 0x0008 | (1 if 37 <= vk <= 40 else 0) | (0 if down else KEYEVENTF_KEYUP)
                event = INPUT(type=INPUT_KEYBOARD,u=_INPUT_UNION(ki=KEYBDINPUT(0,scan,flags,0,0)))
                if self._send_events([event]) is not False:
                    self.key_states[vk] = down

    def send_keys(self, key_map: List[Tuple[int, bool]]) -> None:
        events: List[INPUT] = []
        for vk, down in key_map:
            if self.key_states.get(vk, False) == down:
                continue
            self.key_states[vk] = down
            flags = (0 if down else KEYEVENTF_KEYUP) | (1 if 37 <= vk <= 40 else 0)
            events.append(INPUT(type=INPUT_KEYBOARD, u=_INPUT_UNION(ki=KEYBDINPUT(vk, ctypes.windll.user32.MapVirtualKeyW(vk, 0), flags, 0, 0))))
        self._send_events(events)


# ---------------------------------------------------------------------------
# Protocol parsing
# ---------------------------------------------------------------------------
@dataclass
class FrameData:
    axes: List[float] = field(default_factory=list)        # normalized [-1, 1]
    pedals: List[float] = field(default_factory=list)      # normalized [0, 1] spring-return pedals (LT/RT)
    mapped_axes: dict = field(default_factory=dict)        # explicit axis overrides: {"lx"|"ly"|"rx"|"ry"|"lt"|"rt": float}
    touchpad: List[int] = field(default_factory=list)      # raw trackpad units
    tp_f1: Optional[Tuple[int, int]] = None                # DS4 pixel-exact finger 1 (0..1919, 0..941)
    tp_f2: Optional[Tuple[int, int]] = None                # DS4 pixel-exact finger 2 (0..1919, 0..941)
    tp_click: bool = False                                 # DS4 physical click / tap-to-click
    buttons: List[bool] = field(default_factory=list)
    button_targets: List[int] = field(default_factory=list)  # 0=positional, 1..15=Xbox btn, 16=NONE, 17=STEER, 18=LT, 19=RT, 20=TP_CLICK
    button_combos: List[Tuple[int, ...]] = field(default_factory=list)  # optional multi-input chords packed in (d2, d3)
    has_steer_switch: bool = False
    steer_enabled: bool = True
    contains_accel: bool = False
    contains_gyro: bool = False
    gyro_raw: float = 0.0
    raw_yaw: float = 0.0                                   # raw integrated yaw around gravity (gzn, radians)
    raw_gx: float = 0.0                                    # raw integrated gyro X (radians)
    raw_gy: float = 0.0                                    # raw integrated gyro Y (radians)
    raw_pitch: float = 0.0                                 # fallback gravity pitch (radians)
    has_ray: bool = False                                  # hardware-fused 3D top-edge ray from GAME_ROTATION_VECTOR
    ray: Tuple[float, float, float] = (0.0, 0.0, 0.0)
    reset: bool = False
    stopped: bool = False


@dataclass
class LiveConfig:
    steering_mode: str = "accel"   # accelerometer tilt (drift-free); gyro reserved for laser/pointer
    controller_type: str = "auto"  # "auto" (DS4 on PS5 touchpad, else Xbox), "xbox", or "ds4"
    tp_moves_mouse: bool = True    # Forward DS4/PS5 touchpad swipes to Windows mouse cursor too
    tilt_angle: float = 120.0
    rot_angle: float = 90.0
    gamma: float = 0.0
    deadzone: float = 0.02
    mouse_sensitivity: float = 1.0
    invert_x: bool = True
    invert_y: bool = False
    lock_steer_y: bool = True
    swap_sticks: bool = False
    recenter_requested: bool = False
    rumble_enabled: bool = True
    rumble_strength: float = 1.0
    haptic_upshift: float = 0.82
    haptic_curb: float = 0.51
    haptic_offtrack: float = 0.73
    test_rumble_until: float = 0.0
    telemetry_enabled: bool = True
    telemetry_port: int = 20777
    telemetry_haptics: bool = True
    test_telemetry_start: float = 0.0
    # Absolute pointing mouse calibration (2-corner Top-Left -> Bottom-Right using orthogonal gyro yaw + (gx, gy) pitch vector)
    pointer_calibrated: bool = False
    pointer_yaw_tl: float = 0.40
    pointer_yaw_br: float = -0.40
    pointer_gx_tl: float = 0.0
    pointer_gy_tl: float = 0.30
    pointer_gx_br: float = 0.0
    pointer_gy_br: float = -0.30
    pointer_pitch_tl: float = 0.30
    pointer_pitch_br: float = -0.30
    pointer_smoothing: float = 0.65  # Stability [0=snappy .. 1=ultra-steady] for 1-Euro adaptive anti-jitter filter
    pointer_live_yaw: float = 0.0
    pointer_live_gx: float = 0.0
    pointer_live_gy: float = 0.0
    pointer_live_pitch: float = 0.0
    pointer_live_btn: bool = False
    pointer_cal_mode: str = "4pt"  # "4pt" (projector / side-angle homography) or "2pt" (quick front)
    pointer_cal_rays: List[Tuple[float, float, float]] = field(default_factory=list)
    pointer_live_ray: Optional[Tuple[float, float, float]] = None
    pointer_ray_center: Optional[Tuple[float, float, float]] = None
    _ray_cache_key: Optional[tuple] = None
    _ray_cache_val: Optional[tuple] = None
    # Transport & live latency/jitter metrics (default UDP on Wi-Fi, auto TCP over USB ADB)
    transport_mode: str = "udp"
    active_transport: str = "--"
    jitter_ms: float = 0.0
    # Handshake version / protocol check state
    phone_app_version: str = ""
    phone_proto_version: int = 0
    phone_wifi_ip: str = ""
    version_notice: str = ""
    version_incompatible: bool = False
    # Slideshow Laser Pointer overlay settings & live state (reuses pointer calibration)
    laser_enabled: bool = True
    laser_color: str = "red"
    laser_radius: int = 8
    laser_moves_cursor: bool = False
    laser_active: bool = False
    laser_abs_x: int = 32767
    laser_abs_y: int = 32767


@dataclass
class F1TelemetryState:
    active: bool = False
    last_update: float = 0.0
    speed: int = 0
    gear: int = 0
    rpm: int = 0
    rpm_pct: int = 0
    rpm_bits: int = 0
    suggested_gear: int = 0
    drs_active: bool = False
    drs_allowed: bool = False
    pit_limiter: bool = False
    ers_pct: int = 0
    ers_mode: int = 0
    on_curb: bool = False
    off_track: bool = False

    def flags(self, hud_enabled: bool = True, haptics_enabled: bool = True) -> int:
        f = 0
        if self.drs_active:
            f |= TEL_FLAG_DRS_ACTIVE
        if self.drs_allowed:
            f |= TEL_FLAG_DRS_ALLOWED
        if self.pit_limiter:
            f |= TEL_FLAG_PIT_LIMITER
        if self.rpm_pct >= 92 or (self.suggested_gear > 0 and self.gear > 0 and self.suggested_gear > self.gear):
            f |= TEL_FLAG_UPSHIFT
        if self.on_curb:
            f |= TEL_FLAG_ON_CURB
        if self.off_track:
            f |= TEL_FLAG_OFF_TRACK
        if hud_enabled:
            f |= TEL_FLAG_HUD_ENABLED
        if haptics_enabled:
            f |= TEL_FLAG_HAPTICS_ENABLED
        return f

    def pack_dcmd(self, hud_enabled: bool = True, haptics_enabled: bool = True) -> bytes:
        return TELEMETRY_STRUCT.pack(
            b"DCMD",
            CMD_TELEMETRY,
            max(0, min(65535, int(self.speed))),
            max(-1, min(8, int(self.gear))),
            max(0, min(100, int(self.rpm_pct))),
            max(0, min(100, int(self.ers_pct))),
            max(0, min(3, int(self.ers_mode))),
            self.flags(hud_enabled=hud_enabled, haptics_enabled=haptics_enabled),
            max(0, min(65535, int(self.rpm_bits))),
            max(0, min(8, int(self.suggested_gear))),
        )


def parse_f1_udp_packet(data: bytes, state: F1TelemetryState, now: Optional[float] = None) -> bool:
    """
    Parse EA Sports F1 23/24/25 (and 2026 Season Pack) UDP packets into F1TelemetryState.
    Handles both 60-byte (22-car) and 58-byte (24-car) CarTelemetryData layouts automatically.
    Returns True if state was updated.
    """
    if len(data) < F1_HEADER_SIZE:
        return False
    _fmt, _yr, _maj, _min, _pver, pkt_id, _uid, _stime, _fid, _ofid, p_idx, _sp_idx = F1_HEADER_STRUCT.unpack_from(data, 0)
    t_now = time.perf_counter() if now is None else now

    if pkt_id == 6:  # Car Telemetry
        payload = len(data) - F1_HEADER_SIZE - 3
        if payload >= 24 * 60:
            entry_size, surf_off, max_cars = 60, 56, 24
        elif payload >= 24 * 58 and (payload % 58 == 0 or payload == 24 * 58 + 24):
            entry_size, surf_off, max_cars = 58, 54, 24
        elif payload >= 22 * 60:
            entry_size, surf_off, max_cars = 60, 56, 22
        elif payload >= 22 * 58:
            entry_size, surf_off, max_cars = 58, 54, 22
        else:
            return False
        if p_idx >= max_cars:
            return False
        base = F1_HEADER_SIZE + p_idx * entry_size
        if base + entry_size > len(data):
            return False
        speed, _thr, _str, _brk, _cl, gear, rpm, drs, rev_pct, rev_bits = F1_CAR_TELEM_HEAD.unpack_from(data, base)
        surfaces = data[base + surf_off : base + surf_off + 4]
        suggested = struct.unpack_from("<b", data, F1_HEADER_SIZE + max_cars * entry_size + 2)[0] if len(data) >= F1_HEADER_SIZE + max_cars * entry_size + 3 else 0
        state.speed = int(speed)
        state.gear = int(gear)
        state.rpm = int(rpm)
        state.rpm_pct = max(0, min(100, int(rev_pct)))
        state.rpm_bits = shift_lights(rev_bits,rev_pct,rpm,0)
        state.drs_active = bool(drs)
        state.suggested_gear = max(0, min(8, int(suggested)))
        state.on_curb = any(s == 1 for s in surfaces)
        state.off_track = any(s in (4, 5, 6, 7) for s in surfaces)
        state.active = True
        state.last_update = t_now
        return True

    if pkt_id == 7:  # Car Status
        payload = len(data) - F1_HEADER_SIZE
        entry_size = F1_CAR_STATUS_STRUCT.size  # 55 bytes
        if payload < entry_size:
            return False
        max_cars = payload // entry_size
        if p_idx >= max_cars:
            return False
        base = F1_HEADER_SIZE + p_idx * entry_size
        fields = F1_CAR_STATUS_STRUCT.unpack_from(data, base)
        pit_lim = fields[4]
        drs_allowed = fields[11]
        ers_store = fields[19]
        ers_mode = fields[20]
        state.pit_limiter = bool(pit_lim)
        state.drs_allowed = bool(drs_allowed)
        state.ers_pct = max(0, min(100, int(round((ers_store / 4_000_000.0) * 100.0))))
        state.ers_mode = max(0, min(3, int(ers_mode)))
        state.active = True
        state.last_update = t_now
        return True

    return False


class F1TelemetryListener:
    """Non-blocking background UDP listener for F1 25 telemetry (default port 20777)."""

    def __init__(self, port: int = 20777) -> None:
        self.port = int(port)
        self.dashboard = Dashboard()
        self.state = F1TelemetryState()
        self._lock = __import__("threading").Lock()
        self._stop = __import__("threading").Event()
        self._thread = None
        self.error: Optional[str] = None

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop.clear()
        self.error = None
        self._thread = __import__("threading").Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def snapshot(self) -> F1TelemetryState:
        with self._lock:
            s = self.state
            return F1TelemetryState(
                active=s.active and (time.perf_counter() - s.last_update <= 2.5),
                last_update=s.last_update,
                speed=s.speed,
                gear=s.gear,
                rpm=s.rpm,
                rpm_pct=s.rpm_pct,
                rpm_bits=s.rpm_bits,
                suggested_gear=s.suggested_gear,
                drs_active=s.drs_active,
                drs_allowed=s.drs_allowed,
                pit_limiter=s.pit_limiter,
                ers_pct=s.ers_pct,
                ers_mode=s.ers_mode,
                on_curb=s.on_curb,
                off_track=s.off_track,
            )

    def _loop(self) -> None:
        sock = None
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.bind(("0.0.0.0", self.port))
            sock.settimeout(0.2)
            while not self._stop.is_set():
                try:
                    data, _addr = sock.recvfrom(4096)
                except socket.timeout:
                    continue
                except OSError:
                    break
                self.dashboard.feed(data)
                with self._lock:
                    parse_f1_udp_packet(data, self.state)
        except OSError as exc:
            self.error = str(exc)
        finally:
            if sock is not None:
                try:
                    sock.close()
                except OSError:
                    pass


def clamp(v: float, lo: float = -1.0, hi: float = 1.0) -> float:
    return lo if v < lo else (hi if v > hi else v)


def apply_gamma(v: float, gamma_norm: float) -> float:
    if v == 0.0:
        return 0.0
    g = GAMMA_CONST ** gamma_norm
    return math.copysign(abs(v) ** g, v)


def apply_deadzone(v: float, deadzone: float) -> float:
    av = abs(v)
    if av <= deadzone:
        return 0.0
    return math.copysign((av - deadzone) / (1.0 - deadzone), v)


def accel_to_axes(ax: float, ay: float, az: float, tilt_angle: float, gamma_norm: float, deadzone: float) -> Tuple[float, float]:
    angle = tilt_angle if tilt_angle > 0 else 120.0
    rng = 360.0 / angle
    x = clamp((math.atan2(ax, math.sqrt(ay * ay + az * az)) / math.pi) * rng)
    y = clamp((math.atan2(ay, az) / math.pi) * rng)
    x = apply_deadzone(apply_gamma(x, gamma_norm), deadzone)
    y = apply_deadzone(apply_gamma(y, gamma_norm), deadzone)
    return (-x, -y)


class BufferedSocketReader:
    def __init__(self, sock: socket.socket) -> None:
        self.sock = sock
        self.buf = bytearray()
        self.pos = 0

    def _fill(self) -> None:
        if self.pos > 0:
            if self.pos == len(self.buf):
                self.buf.clear()
                self.pos = 0
            elif self.pos >= 4096:
                del self.buf[: self.pos]
                self.pos = 0
        chunk = self.sock.recv(8192)
        if not chunk:
            raise ConnectionError("Connection closed by phone")
        self.buf.extend(chunk)

    def peek_byte(self) -> int:
        while len(self.buf) - self.pos < 1:
            self._fill()
        return self.buf[self.pos]

    def read_exact(self, n: int) -> bytes:
        while len(self.buf) - self.pos < n:
            self._fill()
        end = self.pos + n
        out = bytes(memoryview(self.buf)[self.pos : end])
        self.pos = end
        if self.pos == len(self.buf):
            self.buf.clear()
            self.pos = 0
        return out

    def read_line(self) -> str:
        while True:
            idx = self.buf.find(b"\n", self.pos)
            if idx != -1:
                line = bytes(memoryview(self.buf)[self.pos : idx]).decode("utf-8", errors="replace")
                self.pos = idx + 1
                if self.pos == len(self.buf):
                    self.buf.clear()
                    self.pos = 0
                return line
            self._fill()


class BytesReader:
    """Zero-overhead reader adapter for decoding UDP DPAD datagrams."""
    __slots__ = ("data", "pos")

    def __init__(self, data: bytes) -> None:
        self.data = data
        self.pos = 0

    def read_exact(self, n: int) -> bytes:
        end = self.pos + n
        if end > len(self.data):
            raise ConnectionError("Truncated UDP packet")
        out = self.data[self.pos : end]
        self.pos = end
        return out


def _set_win_low_latency(enable: bool) -> None:
    """Set Windows scheduler timer resolution to 1 ms & ABOVE_NORMAL priority (zero stutter)."""
    if os.name != "nt":
        return
    try:
        winmm = ctypes.windll.winmm
        if enable:
            winmm.timeBeginPeriod(1)
        else:
            winmm.timeEndPeriod(1)
    except Exception:
        pass
    if enable:
        try:
            k32 = ctypes.windll.kernel32
            k32.GetCurrentProcess.restype = wintypes.HANDLE
            k32.SetPriorityClass.argtypes = (wintypes.HANDLE, wintypes.DWORD)
            k32.SetPriorityClass(k32.GetCurrentProcess(), 0x00008000)  # ABOVE_NORMAL_PRIORITY_CLASS
        except Exception:
            pass


def _set_low_delay_tos(s: socket.socket) -> None:
    try:
        s.setsockopt(socket.IPPROTO_IP, socket.IP_TOS, 0x10)  # IPTOS_LOWDELAY
    except OSError:
        pass


def parse_mode_line(line: str) -> Tuple[int, int, int, int, bool]:
    m_mode = re.search(r"<MODE>(.*?)</MODE>", line)
    m_spec = re.search(r"<MODESPEC>(.*?)</MODESPEC>", line)
    if not m_mode or not m_spec:
        raise ValueError(f"Invalid mode handshake line: {line!r}")

    mode_str = m_mode.group(1)
    if mode_str == "speaker":
        mode_type = MODE_SPEAKER
    elif mode_str == "keyboard":
        mode_type = MODE_KEYBOARD
    elif mode_str.startswith("mouse"):
        mode_type = MODE_MOUSE
    elif mode_str.startswith("absmouse"):
        mode_type = MODE_ABSMOUSE
    elif mode_str.startswith("slide"):
        mode_type = MODE_SLIDE
    else:
        mode_type = MODE_JS

    parts = [int(p) for p in m_spec.group(1).split(",")]
    num_raw = parts[0] if len(parts) > 0 else 1
    num_axes = parts[1] if len(parts) > 1 else 0
    num_buttons = parts[2] if len(parts) > 2 else 0
    supports_binary = "<SUPPORTSBINARY>" in line
    return mode_type, num_raw, num_axes, num_buttons, supports_binary


def parse_version_tags(line: str) -> Tuple[str, int]:
    """Extract optional <APPVER=...> and <PROTO=...> tags from the phone handshake line."""
    m_ver = re.search(r"<APPVER=([^>]+)>", line)
    m_proto = re.search(r"<PROTO=(\d+)>", line)
    app_ver = m_ver.group(1).strip() if m_ver else ""
    proto = int(m_proto.group(1)) if m_proto else 0
    return app_ver, proto


def _parse_semver_tuple(ver: str) -> Tuple[int, ...]:
    nums = re.findall(r"\d+", str(ver or ""))
    return tuple(int(n) for n in nums[:4]) if nums else (0,)


def evaluate_version_match(phone_ver: str, phone_proto: int, pc_ver: str = APP_VERSION, pc_proto: int = PROTOCOL_VERSION) -> Tuple[bool, str]:
    """
    Returns (incompatible, notice).
    - incompatible=True ONLY when both advertise PROTO and they differ (breaking wire change).
    - Same PROTO with different app versions connects normally with a gentle warning notice.
    """
    if phone_proto > 0 and phone_proto != pc_proto:
        older = "Phone" if phone_proto < pc_proto else "PC"
        return (
            True,
            f"Protocol mismatch (Phone P{phone_proto} vs PC P{pc_proto}) — update {older} app to connect.",
        )
    if not phone_ver:
        return (
            False,
            f"Legacy Phone app (no version tag) · PC v{pc_ver} — update Phone app for latest features.",
        )
    pv = _parse_semver_tuple(phone_ver)
    cv = _parse_semver_tuple(pc_ver)
    max_len = max(len(pv), len(cv))
    pv_pad = pv + (0,) * (max_len - len(pv))
    cv_pad = cv + (0,) * (max_len - len(cv))
    if pv_pad < cv_pad:
        return (
            False,
            f"Phone v{phone_ver} is older than PC v{pc_ver} — update Phone app (Settings → Updates).",
        )
    if pv_pad > cv_pad:
        return (
            False,
            f"PC v{pc_ver} is older than Phone v{phone_ver} — click Updates to upgrade PC.",
        )
    return (False, "")


def pack_version_warn(severity: int, message: str) -> bytes:
    """Pack CMD_VERSION_WARN (DCMD cmd=5) for phones advertising the <WARN> capability tag."""
    msg_bytes = str(message or "").encode("utf-8", errors="replace")[:512]
    return VERSION_WARN_HEAD.pack(b"DCMD", CMD_VERSION_WARN, 1 if severity else 0, len(msg_bytes)) + msg_bytes


def pack_layout_sync_file(rel_path: str, data: bytes) -> Optional[bytes]:
    """Pack CMD_LAYOUT_SYNC_FILE (DCMD cmd=6) for phones advertising <SYNC>."""
    norm = str(rel_path or "").replace("\\", "/").lstrip("/")
    if not norm or ".." in norm.split("/") or len(data) > 262144:
        return None
    pb = norm.encode("utf-8", errors="replace")
    if len(pb) > 256:
        return None
    return LAYOUT_SYNC_HEAD.pack(b"DCMD", CMD_LAYOUT_SYNC_FILE, len(pb), len(data)) + pb + data


def decode_text_line(line: str, tilt_angle: float, gamma_norm: float, deadzone: float) -> FrameData:
    frame = FrameData()
    if "<STOP>" in line:
        frame.stopped = True
        return frame
    s = line.find("[")
    e = line.find("]")
    if s == -1 or e == -1 or e <= s:
        return frame
    for token in line[s + 1 : e].split(";"):
        if not token:
            continue
        if token.startswith("{") and token.endswith("}"):
            kind = token[1:2]
            if kind in ("A", "S"):
                for part in token[2:-1].split(","):
                    if part:
                        frame.axes.append(clamp(float(part) / SLIDER_TOT))
            elif kind in ("C", "T"):
                for idx, part in enumerate(token[2:-1].split(",")):
                    if part:
                        val = int(float(part))
                        if idx == 1:
                            val = -val
                        frame.touchpad.append(val)
            else:
                vals = token[1:-1].split(",")
                if len(vals) == 3:
                    ax, ay, az = float(vals[0]), float(vals[1]), float(vals[2])
                    x, y = accel_to_axes(ax, ay, az, tilt_angle, gamma_norm, deadzone)
                    frame.axes.extend((x, y))
                    frame.contains_accel = True
        else:
            frame.buttons.append(token == "1")
    return frame


def decode_binary_packet(
    reader: BufferedSocketReader,
    tilt_angle: float,
    rot_angle: float,
    gamma_norm: float,
    deadzone: float,
) -> FrameData:
    hdr_bytes = reader.read_exact(HEADER_SIZE)
    sig, num_elems, flags, ax, ay, az, gx, gy, gz, gzn, _rx, _ry, _rz = HEADER_STRUCT.unpack(hdr_bytes)
    if sig != b"DPAD":
        raise ValueError(f"Unexpected binary header: {sig!r}")
    if num_elems > 256:
        raise ValueError(f"Suspicious element count: {num_elems}")

    frame = FrameData()
    if flags & HEADER_FLAG_STOP:
        frame.stopped = True
        return frame

    has_accel = bool(flags & HEADER_FLAG_HAS_ACCEL)
    has_gyro = bool(flags & HEADER_FLAG_HAS_GYRO)
    if has_accel:
        x, y = accel_to_axes(ax, ay, az, tilt_angle, gamma_norm, deadzone)
        frame.axes.extend((x, y))
        frame.contains_accel = True
        # Gimbal-free gravity pitch angle (radians) for accurate vertical pointing mouse
        frame.raw_pitch = math.atan2(ay, math.sqrt(ax * ax + az * az))
    if has_gyro:
        half_rad = math.radians(rot_angle if rot_angle > 0 else 90.0) / 2.0
        g_val = gzn if has_accel else gz
        frame.gyro_raw = g_val
        frame.raw_yaw = g_val
        frame.raw_gx = gx
        frame.raw_gy = gy
        frame.axes.append(clamp(g_val / half_rad))
        frame.contains_gyro = True
    # Unpack optional 3D unit pointer ray packed in header bytes 44..51 (does not touch UDP seq at 40..43!)
    rx16, ry16, rz16, r_magic = struct.unpack(">hhhH", hdr_bytes[44:52])
    if r_magic == 0x5259:  # "RY"
        rn = math.sqrt(rx16 * rx16 + ry16 * ry16 + rz16 * rz16)
        if rn > 1e-3:
            frame.ray = (rx16 / rn, ry16 / rn, rz16 / rn)
            frame.has_ray = True

    if num_elems > 0:
        raw_elems = reader.read_exact(num_elems * ELEMENT_SIZE)
        for e_flags, d1, d2, d3 in ELEMENT_STRUCT.iter_unpack(raw_elems):
            if e_flags & ITEM_FLAG_BUTTON:
                pressed = bool(d1)
                frame.buttons.append(pressed)
                code = d2 if 0 <= d2 <= 20 or d2 in KEY_CODES else 0
                combo_codes = [code]
                if d3 != 0:
                    for shift in (0, 8, 16):
                        extra = (d3 >> shift) & 0xFF
                        if 1 <= extra <= 20 and extra not in combo_codes:
                            combo_codes.append(extra)
                frame.button_targets.append(code)
                frame.button_combos.append(tuple(combo_codes))
                if 17 in combo_codes:
                    frame.has_steer_switch = True
                    frame.steer_enabled = pressed
                if 20 in combo_codes and pressed:
                    frame.tp_click = True
                if (e_flags & ITEM_FLAG_IS_RESET) and pressed:
                    frame.reset = True
            if e_flags & ITEM_FLAG_SLIDER:
                is_pedal = bool(e_flags & ITEM_FLAG_IS_PEDAL)
                x_code = d3 & 0xFF
                y_code = (d3 >> 8) & 0xFF
                if e_flags & ITEM_FLAG_HAS_X_AXIS:
                    val_x = clamp(d1 / SLIDER_TOT, 0.0, 1.0) if is_pedal else apply_deadzone(clamp(d1 / SLIDER_TOT), deadzone)
                    tname = AXIS_CODE_TO_NAME.get(x_code)
                    if tname == "none":
                        pass
                    elif tname in ("lx", "ly", "rx", "ry", "lt", "rt"):
                        if tname in ("lt", "rt") and not is_pedal:
                            val_x = clamp((val_x + 1.0) * 0.5, 0.0, 1.0)
                        frame.mapped_axes[tname] = val_x
                    elif is_pedal:
                        frame.pedals.append(val_x)
                    else:
                        frame.axes.append(val_x)
                if e_flags & ITEM_FLAG_HAS_Y_AXIS:
                    val_y = clamp(d2 / SLIDER_TOT, 0.0, 1.0) if is_pedal else apply_deadzone(clamp(d2 / SLIDER_TOT), deadzone)
                    tname = AXIS_CODE_TO_NAME.get(y_code)
                    if tname == "none":
                        pass
                    elif tname in ("lx", "ly", "rx", "ry", "lt", "rt"):
                        if tname in ("lt", "rt") and not is_pedal:
                            val_y = clamp((val_y + 1.0) * 0.5, 0.0, 1.0)
                        frame.mapped_axes[tname] = val_y
                    elif is_pedal:
                        frame.pedals.append(val_y)
                    else:
                        frame.axes.append(val_y)
            if e_flags & ITEM_FLAG_TRACKPAD:
                if e_flags & ITEM_FLAG_TP_F2:
                    frame.tp_f2 = (max(0, min(1919, int(d1))), max(0, min(941, int(d2))))
                else:
                    if e_flags & ITEM_FLAG_HAS_X_AXIS:
                        frame.touchpad.append(d1)
                    if e_flags & ITEM_FLAG_HAS_Y_AXIS:
                        frame.touchpad.append(-d2)
                    if d3 != 0:
                        if d3 & (1 << 21):
                            frame.tp_f1 = (max(0, min(1919, d3 & 0x7FF)), max(0, min(941, (d3 >> 11) & 0x3FF)))
                        if d3 & (1 << 22):
                            frame.tp_click = True
    return frame


def resolve_xbox_buttons(frame: FrameData) -> List[bool]:
    """
    Resolve FrameData buttons into exact Xbox 360 order (15 bools):
      0=A, 1=B, 2=X, 3=Y, 4=LB, 5=RB, 6=BACK, 7=START, 8=L3, 9=R3,
      10=GUIDE, 11=DPAD_UP, 12=DPAD_DOWN, 13=DPAD_LEFT, 14=DPAD_RIGHT
    Shared by both XboxOutput.send() and the PC GUI visualizer so they always match.
    """
    resolved = [False] * 15
    targets = frame.button_targets
    combos = frame.button_combos
    pos_idx = 0
    for i, pressed in enumerate(frame.buttons):
        c_list = combos[i] if i < len(combos) else ((targets[i] if i < len(targets) else 0),)
        primary = c_list[0] if c_list else 0
        if primary == 0 and len(c_list) == 1:
            if pos_idx < 15 and pressed:
                resolved[pos_idx] = True
            pos_idx += 1
            continue
        for code in c_list:
            if code in (16, 17, 18, 19, 20):
                continue  # 16=NONE, 17=STEER, 18=LT, 19=RT, 20=TP_CLICK (never press regular Xbox btn)
            if 1 <= code <= 15 and pressed:
                resolved[code - 1] = True
    return resolved


def resolve_xbox_axes(frame: FrameData, swap_sticks: bool = False) -> Tuple[float, float, float, float, float, float]:
    """
    Resolve FrameData axes/pedals + explicit mapped_axes into exact XInput polarity:
      (lx, ly, rx, ry, lt, rt) where ly/ry are positive UP, lt/rt are [0..1].
    Shared by both XboxOutput.send() and the PC GUI visualizer so they always match.
    """
    axes = frame.axes
    pedals = frame.pedals
    lx = axes[0] if len(axes) > 0 else 0.0
    ly = axes[1] if len(axes) > 1 else 0.0
    rx = axes[2] if len(axes) > 2 else 0.0
    ry = axes[3] if len(axes) > 3 else 0.0

    if len(pedals) >= 2:
        lt = clamp(pedals[0], 0.0, 1.0)
        rt = clamp(pedals[1], 0.0, 1.0)
    elif len(pedals) == 1:
        lt = 0.0
        rt = clamp(pedals[0], 0.0, 1.0)
    else:
        lt = clamp((axes[4] + 1.0) * 0.5, 0.0, 1.0) if len(axes) > 4 else 0.0
        rt = clamp((axes[5] + 1.0) * 0.5, 0.0, 1.0) if len(axes) > 5 else 0.0

    # Apply explicit per-axis overrides (from dual-axis joystick axisX/axisY or single-axis target)
    m = frame.mapped_axes
    if "lx" in m:
        lx = clamp(m["lx"])
    if "ly" in m:
        ly = clamp(m["ly"])
    if "rx" in m:
        rx = clamp(m["rx"])
    if "ry" in m:
        ry = clamp(m["ry"])
    if "lt" in m:
        lt = clamp(m["lt"], 0.0, 1.0)
    if "rt" in m:
        rt = clamp(m["rt"], 0.0, 1.0)

    # Digital trigger buttons / combos (codes 18=LT, 19=RT, e.g. Fighting Pad / Y+RT) drive full 1.0 trigger press
    targets = frame.button_targets
    combos = frame.button_combos
    for i, pressed in enumerate(frame.buttons):
        if not pressed:
            continue
        c_list = combos[i] if i < len(combos) else ((targets[i] if i < len(targets) else 0),)
        for code in c_list:
            if code == 18:
                lt = 1.0
            elif code == 19:
                rt = 1.0

    # Android/DroidPad Y axis is positive down; XInput thumbstick Y is positive up.
    ly = -ly
    ry = -ry

    if swap_sticks:
        lx, ly, rx, ry = rx, ry, lx, ly

    return lx, ly, rx, ry, lt, rt


# ---------------------------------------------------------------------------
# Virtual Xbox 360 Controller Output (ViGEmBus via vgamepad)
# ---------------------------------------------------------------------------
class XboxOutput:
    def __init__(self, swap_sticks: bool = False) -> None:
        import vgamepad as vg

        self.vg = vg
        self.pad = vg.VX360Gamepad()
        self.swap_sticks = swap_sticks
        self.button_map = [
            vg.XUSB_BUTTON.XUSB_GAMEPAD_A,
            vg.XUSB_BUTTON.XUSB_GAMEPAD_B,
            vg.XUSB_BUTTON.XUSB_GAMEPAD_X,
            vg.XUSB_BUTTON.XUSB_GAMEPAD_Y,
            vg.XUSB_BUTTON.XUSB_GAMEPAD_LEFT_SHOULDER,
            vg.XUSB_BUTTON.XUSB_GAMEPAD_RIGHT_SHOULDER,
            vg.XUSB_BUTTON.XUSB_GAMEPAD_BACK,
            vg.XUSB_BUTTON.XUSB_GAMEPAD_START,
            vg.XUSB_BUTTON.XUSB_GAMEPAD_LEFT_THUMB,
            vg.XUSB_BUTTON.XUSB_GAMEPAD_RIGHT_THUMB,
            vg.XUSB_BUTTON.XUSB_GAMEPAD_GUIDE,
            vg.XUSB_BUTTON.XUSB_GAMEPAD_DPAD_UP,
            vg.XUSB_BUTTON.XUSB_GAMEPAD_DPAD_DOWN,
            vg.XUSB_BUTTON.XUSB_GAMEPAD_DPAD_LEFT,
            vg.XUSB_BUTTON.XUSB_GAMEPAD_DPAD_RIGHT,
        ]
        self._last_state: Optional[tuple] = None
        print("[ViGEmBus] Virtual Xbox 360 controller connected.")

    def send(self, frame: FrameData) -> None:
        lx, ly, rx, ry, lt, rt = resolve_xbox_axes(frame, self.swap_sticks)
        btn_tuple = tuple(resolve_xbox_buttons(frame))
        state = (
            round(lx * 32767),
            round(ly * 32767),
            round(rx * 32767),
            round(ry * 32767),
            round(lt * 255),
            round(rt * 255),
            btn_tuple,
        )
        if state == self._last_state:
            return
        self._last_state = state

        self.pad.left_joystick_float(x_value_float=lx, y_value_float=ly)
        self.pad.right_joystick_float(x_value_float=rx, y_value_float=ry)
        self.pad.left_trigger_float(value_float=lt)
        self.pad.right_trigger_float(value_float=rt)

        for idx, xbtn in enumerate(self.button_map):
            if btn_tuple[idx]:
                self.pad.press_button(button=xbtn)
            else:
                self.pad.release_button(button=xbtn)
        self.pad.update()

    def reset(self) -> None:
        self._last_state = None
        self.pad.reset()
        self.pad.update()

    def register_rumble(self, callback) -> None:
        self._rumble_target = callback
        if getattr(self, "_rumble_registered", False):
            return
        def _cb(client, target, large_motor, small_motor, led_number, user_data):
            fn = getattr(self, "_rumble_target", None)
            if fn is not None:
                try:
                    fn(int(large_motor) & 0xFF, int(small_motor) & 0xFF)
                except Exception:
                    pass
        self._rumble_cb_ref = _cb
        self.pad.register_notification(callback_function=_cb)
        self._rumble_registered = True

    def unregister_rumble(self) -> None:
        self._rumble_target = None
        if not getattr(self, "_rumble_registered", False):
            return
        self._rumble_cb_ref = None
        self._rumble_registered = False
        try:
            self.pad.unregister_notification()
        except Exception:
            pass

    def close(self) -> None:
        """Immediately unplug the virtual Xbox 360 / DS4 controller from ViGEmBus (no waiting for GC)."""
        self.unregister_rumble()
        try:
            self.reset()
        except Exception:
            pass
        pad = getattr(self, "pad", None)
        if pad is not None:
            try:
                from vgamepad.win import vigem_client as vcli
                if getattr(pad, "_devicep", None) is not None and getattr(pad, "_busp", None) is not None:
                    vcli.vigem_target_remove(pad._busp, pad._devicep)
                    vcli.vigem_target_free(pad._devicep)
                    pad._devicep = None
                    pad._busp = None
                    pad.cmp_func = None
            except Exception:
                pass
            self.pad = None


# ---------------------------------------------------------------------------
# Virtual DualShock 4 / PS5 DualSense Output (ViGEmBus VDS4Gamepad — Native 2-Finger Touchpad!)
# ---------------------------------------------------------------------------
class DS4Output:
    """Real PlayStation virtual controller with 2-finger absolute touchpad (0..1919 x 0..941) & click."""

    def __init__(self, swap_sticks: bool = False) -> None:
        import vgamepad as vg

        self.vg = vg
        self.pad = vg.VDS4Gamepad()
        self.swap_sticks = swap_sticks
        # Map resolve_xbox_buttons indices 0..10 to DS4_BUTTONS (D-Pad handled via directional_pad)
        self.btn_map = [
            vg.DS4_BUTTONS.DS4_BUTTON_CROSS,          # 0: A / Cross
            vg.DS4_BUTTONS.DS4_BUTTON_CIRCLE,         # 1: B / Circle
            vg.DS4_BUTTONS.DS4_BUTTON_SQUARE,         # 2: X / Square
            vg.DS4_BUTTONS.DS4_BUTTON_TRIANGLE,       # 3: Y / Triangle
            vg.DS4_BUTTONS.DS4_BUTTON_SHOULDER_LEFT,  # 4: LB / L1
            vg.DS4_BUTTONS.DS4_BUTTON_SHOULDER_RIGHT, # 5: RB / R1
            vg.DS4_BUTTONS.DS4_BUTTON_SHARE,          # 6: BACK / Create / Share
            vg.DS4_BUTTONS.DS4_BUTTON_OPTIONS,        # 7: START / Options
            vg.DS4_BUTTONS.DS4_BUTTON_THUMB_LEFT,     # 8: L3
            vg.DS4_BUTTONS.DS4_BUTTON_THUMB_RIGHT,    # 9: R3
        ]
        self._dpad_lut = {
            (False, False, False, False): vg.DS4_DPAD_DIRECTIONS.DS4_BUTTON_DPAD_NONE,
            (True,  False, False, False): vg.DS4_DPAD_DIRECTIONS.DS4_BUTTON_DPAD_NORTH,
            (True,  False, False, True):  vg.DS4_DPAD_DIRECTIONS.DS4_BUTTON_DPAD_NORTHEAST,
            (False, False, False, True):  vg.DS4_DPAD_DIRECTIONS.DS4_BUTTON_DPAD_EAST,
            (False, True,  False, True):  vg.DS4_DPAD_DIRECTIONS.DS4_BUTTON_DPAD_SOUTHEAST,
            (False, True,  False, False): vg.DS4_DPAD_DIRECTIONS.DS4_BUTTON_DPAD_SOUTH,
            (False, True,  True,  False): vg.DS4_DPAD_DIRECTIONS.DS4_BUTTON_DPAD_SOUTHWEST,
            (False, False, True,  False): vg.DS4_DPAD_DIRECTIONS.DS4_BUTTON_DPAD_WEST,
            (True,  False, True,  False): vg.DS4_DPAD_DIRECTIONS.DS4_BUTTON_DPAD_NORTHWEST,
        }
        self._last_state: Optional[tuple] = None
        print("[ViGEmBus] Virtual DualShock 4 / PS5 controller connected (native touchpad enabled).")

    def send(self, frame: FrameData) -> None:
        lx, ly, rx, ry, lt, rt = resolve_xbox_axes(frame, self.swap_sticks)
        btn_tuple = tuple(resolve_xbox_buttons(frame))
        f1 = frame.tp_f1
        f2 = frame.tp_f2
        tp_click = bool(frame.tp_click)
        state = (
            round(lx * 127), round(ly * 127),
            round(rx * 127), round(ry * 127),
            round(lt * 255), round(rt * 255),
            btn_tuple, f1, f2, tp_click,
        )
        if state == self._last_state:
            return
        self._last_state = state

        # DS4 HID Y-axis is positive DOWN (opposite of XInput +1 = UP)
        self.pad.left_joystick_float(x_value_float=lx, y_value_float=-ly)
        self.pad.right_joystick_float(x_value_float=rx, y_value_float=-ry)
        self.pad.left_trigger_float(value_float=lt)
        self.pad.right_trigger_float(value_float=rt)

        for idx, dbtn in enumerate(self.btn_map):
            if btn_tuple[idx]:
                self.pad.press_button(button=dbtn)
            else:
                self.pad.release_button(button=dbtn)

        # PS / Guide special button (index 10)
        if btn_tuple[10]:
            self.pad.press_special_button(special_button=self.vg.DS4_SPECIAL_BUTTONS.DS4_SPECIAL_BUTTON_PS)
        else:
            self.pad.release_special_button(special_button=self.vg.DS4_SPECIAL_BUTTONS.DS4_SPECIAL_BUTTON_PS)

        # Touchpad physical click button
        if tp_click:
            self.pad.press_special_button(special_button=self.vg.DS4_SPECIAL_BUTTONS.DS4_SPECIAL_BUTTON_TOUCHPAD)
        else:
            self.pad.release_special_button(special_button=self.vg.DS4_SPECIAL_BUTTONS.DS4_SPECIAL_BUTTON_TOUCHPAD)

        # D-Pad hat (up=11, down=12, left=13, right=14)
        dpad_dir = self._dpad_lut.get((btn_tuple[11], btn_tuple[12], btn_tuple[13], btn_tuple[14]), self.vg.DS4_DPAD_DIRECTIONS.DS4_BUTTON_DPAD_NONE)
        self.pad.directional_pad(direction=dpad_dir)

        # Native 2-finger absolute PlayStation touchpad (0..1919 x 0..941)
        self.pad.touchpad(finger1=f1, finger2=f2)
        self.pad.update()

    def reset(self) -> None:
        self._last_state = None
        self.pad.touchpad(finger1=None, finger2=None)
        self.pad.reset()
        self.pad.update()

    def register_rumble(self, callback) -> None:
        self._rumble_target = callback
        if getattr(self, "_rumble_registered", False):
            return
        def _cb(client, target, large_motor, small_motor, led_number, user_data):
            fn = getattr(self, "_rumble_target", None)
            if fn is not None:
                try:
                    fn(int(large_motor) & 0xFF, int(small_motor) & 0xFF)
                except Exception:
                    pass
        self._rumble_cb_ref = _cb
        self.pad.register_notification(callback_function=_cb)
        self._rumble_registered = True

    def unregister_rumble(self) -> None:
        self._rumble_target = None
        if not getattr(self, "_rumble_registered", False):
            return
        self._rumble_cb_ref = None
        self._rumble_registered = False
        try:
            self.pad.unregister_notification()
        except Exception:
            pass

    def close(self) -> None:
        """Immediately unplug the virtual Xbox 360 / DS4 controller from ViGEmBus (no waiting for GC)."""
        self.unregister_rumble()
        try:
            self.reset()
        except Exception:
            pass
        pad = getattr(self, "pad", None)
        if pad is not None:
            try:
                from vgamepad.win import vigem_client as vcli
                if getattr(pad, "_devicep", None) is not None and getattr(pad, "_busp", None) is not None:
                    vcli.vigem_target_remove(pad._busp, pad._devicep)
                    vcli.vigem_target_free(pad._devicep)
                    pad._devicep = None
                    pad._busp = None
                    pad.cmp_func = None
            except Exception:
                pass
            self.pad = None


# ---------------------------------------------------------------------------
# ADB helper (USB mode)
# ---------------------------------------------------------------------------
def find_adb(explicit: Optional[str]) -> Optional[str]:
    if explicit and os.path.isfile(explicit):
        return explicit
    on_path = shutil.which("adb")
    if on_path:
        return on_path
    for p in DEFAULT_ADB_PATHS:
        if os.path.isfile(p):
            return p
    return None


def ensure_adb_server(adb_path: Optional[str]) -> bool:
    """Start the ADB daemon detached (DEVNULL pipes) if port 5037 isn't listening."""
    try:
        with socket.create_connection(("127.0.0.1", 5037), timeout=0.4):
            return True
    except OSError:
        pass
    if not adb_path:
        return False
    try:
        kwargs = {
            "stdin": subprocess.DEVNULL,
            "stdout": subprocess.DEVNULL,
            "stderr": subprocess.DEVNULL,
            "close_fds": True,
        }
        if hasattr(subprocess, "CREATE_NO_WINDOW"):
            kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW | getattr(subprocess, "DETACHED_PROCESS", 0)
        subprocess.Popen([adb_path, "start-server"], **kwargs)
        for _ in range(25):
            time.sleep(0.2)
            try:
                with socket.create_connection(("127.0.0.1", 5037), timeout=0.4):
                    return True
            except OSError:
                continue
    except Exception:
        pass
    return False


def _adb_query(cmd: str, timeout: float = 2.0) -> Optional[str]:
    """Query the local ADB server directly over TCP 127.0.0.1:5037 (zero subprocesses)."""
    payload = cmd.encode("utf-8")
    msg = f"{len(payload):04x}".encode("ascii") + payload
    try:
        with socket.create_connection(("127.0.0.1", 5037), timeout=timeout) as s:
            s.sendall(msg)
            status = s.recv(4)
            if status != b"OKAY":
                return None
            length_raw = s.recv(4)
            if len(length_raw) < 4:
                return ""
            length = int(length_raw.decode("ascii"), 16)
            data = bytearray()
            while len(data) < length:
                chunk = s.recv(min(4096, length - len(data)))
                if not chunk:
                    break
                data.extend(chunk)
            return data.decode("utf-8", errors="replace")
    except (OSError, ValueError):
        return None


def list_adb_devices(adb_path: Optional[str]) -> List[Tuple[str, str]]:
    if not ensure_adb_server(adb_path):
        return []
    text = _adb_query("host:devices")
    if not text:
        return []
    out: List[Tuple[str, str]] = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        parts = line.split()
        if len(parts) >= 2:
            out.append((parts[0], parts[1]))
    return out


def get_adb_device_name(adb_path: Optional[str], serial: str) -> Optional[str]:
    """Return friendly phone marketing name / model via ADB (zero console flash)."""
    if not adb_path or not serial or serial == "default":
        return None
    kwargs = {"capture_output": True, "text": True, "timeout": 4}
    if hasattr(subprocess, "CREATE_NO_WINDOW"):
        kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
    for prop in ("ro.product.marketname", "ro.product.model"):
        try:
            res = subprocess.run([adb_path, "-s", serial, "shell", "getprop", prop], **kwargs)
            name = (res.stdout or "").strip()
            if res.returncode == 0 and name and name.lower() != "unknown":
                return name
        except Exception:
            continue
    return None


def push_file_to_device(adb_path: Optional[str], serial: str, local_path: str, remote_dir: str) -> Tuple[bool, str]:
    """Push a single layout file to a specific ADB device serial without flashing a console window."""
    if not adb_path:
        return False, "ADB executable not found."
    if not serial or serial == "default":
        return False, "Select a connected ADB phone serial first."
    devs = dict(list_adb_devices(adb_path))
    if devs.get(serial) != "device":
        return False, f"Phone '{serial}' is not connected/authorized over USB ADB."
    kwargs = {"capture_output": True, "text": True, "timeout": 15}
    if hasattr(subprocess, "CREATE_NO_WINDOW"):
        kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
    try:
        subprocess.run([adb_path, "-s", serial, "shell", f'mkdir -p "{remote_dir}"'], **kwargs)
        remote_file = f"{remote_dir}/{os.path.basename(local_path)}"
        res = subprocess.run([adb_path, "-s", serial, "push", local_path, remote_file], **kwargs)
        if res.returncode == 0:
            return True, f"Pushed to {serial}:\n{remote_file}"
        err = (res.stderr or res.stdout or "Unknown ADB error").strip()
        return False, f"ADB push failed:\n{err}"
    except Exception as exc:
        return False, f"ADB push error:\n{exc}"


def delete_remote_adb_path(adb_path: Optional[str], serial: str, remote_path: str) -> bool:
    """Remove a single synced layout file from the phone over USB ADB."""
    if not adb_path or not serial or serial == "default" or not remote_path:
        return False
    kwargs = {"capture_output": True, "text": True, "timeout": 8}
    if hasattr(subprocess, "CREATE_NO_WINDOW"):
        kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
    try:
        res = subprocess.run([adb_path, "-s", serial, "shell", f'rm -f "{remote_path}"'], **kwargs)
        return res.returncode == 0
    except Exception:
        return False


def mkdir_remote_adb_dir(adb_path: Optional[str], serial: str, remote_dir: str) -> bool:
    """Create a layout folder on the phone over USB ADB so empty folders mirror 1:1."""
    if not adb_path or not serial or serial == "default" or not remote_dir:
        return False
    kwargs = {"capture_output": True, "text": True, "timeout": 8}
    if hasattr(subprocess, "CREATE_NO_WINDOW"):
        kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
    try:
        res = subprocess.run([adb_path, "-s", serial, "shell", f'mkdir -p "{remote_dir}"'], **kwargs)
        return res.returncode == 0
    except Exception:
        return False


def sync_layouts_with_adb(
    adb_path: Optional[str],
    serial: str,
    local_dir: str,
    remote_dir: str,
) -> Tuple[int, int, str]:
    """Two-way newest-wins sync of .json/.xml layouts AND folders between PC and USB ADB phone.

    Runs strictly off the gameplay hot path (0% runtime lag). Skips unchanged files.
    """
    if not adb_path or not serial or serial == "default":
        return 0, 0, "skipped"
    kwargs = {"capture_output": True, "text": True, "timeout": 12}
    if hasattr(subprocess, "CREATE_NO_WINDOW"):
        kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
    os.makedirs(local_dir, exist_ok=True)
    remote_base = remote_dir.rstrip("/")
    try:
        subprocess.run([adb_path, "-s", serial, "shell", f'mkdir -p "{remote_base}"'], **kwargs)
    except Exception:
        return 0, 0, "adb mkdir failed"

    # 0. Mirror remote folders (including empty ones) so PC Layout Maker shows folders identically
    folders_changed = 0
    try:
        res_d = subprocess.run([adb_path, "-s", serial, "shell", f'find "{remote_base}" -mindepth 1 -type d'], **kwargs)
        for line in (res_d.stdout or "").splitlines():
            full_d = line.strip()
            if not full_d.startswith(remote_base + "/"):
                continue
            rel_d = full_d[len(remote_base) + 1 :].replace("\\", "/")
            if not rel_d or ".." in rel_d.split("/"):
                continue
            ld = os.path.join(local_dir, *rel_d.split("/"))
            if not os.path.isdir(ld):
                os.makedirs(ld, exist_ok=True)
                folders_changed += 1
    except Exception:
        pass

    # 1. Scan remote files in ONE adb shell call (size, mtime, path)
    remote_files: Dict[str, Tuple[int, float]] = {}
    try:
        cmd_sh = (
            f'find "{remote_base}" -type f '
            r'\( -name "*.json" -o -name "*.xml" \) '
            f'-exec stat -c "%s %Y %n" {{}} +'
        )
        res = subprocess.run([adb_path, "-s", serial, "shell", cmd_sh], **kwargs)
        for line in (res.stdout or "").splitlines():
            parts = line.strip().split(" ", 2)
            if len(parts) != 3:
                continue
            try:
                sz = int(parts[0])
                mt = float(parts[1])
            except ValueError:
                continue
            full_p = parts[2].strip()
            if not full_p.startswith(remote_base + "/"):
                continue
            rel = full_p[len(remote_base) + 1 :].replace("\\", "/")
            if not rel or ".." in rel.split("/"):
                continue
            remote_files[rel] = (sz, mt)
    except Exception:
        pass

    # 2. Scan local files
    local_files: Dict[str, Tuple[int, float]] = {}
    for root, _dirs, files in os.walk(local_dir):
        for fn in files:
            low = fn.lower()
            if not (low.endswith(".json") or low.endswith(".xml")):
                continue
            lp = os.path.join(root, fn)
            rel = os.path.relpath(lp, local_dir).replace("\\", "/")
            try:
                st = os.stat(lp)
                local_files[rel] = (int(st.st_size), float(st.st_mtime))
            except OSError:
                continue

    pushed = 0
    pulled = 0
    all_rels = sorted(set(local_files.keys()) | set(remote_files.keys()))
    for rel in all_rels:
        l_info = local_files.get(rel)
        r_info = remote_files.get(rel)
        l_path = os.path.join(local_dir, *rel.split("/"))
        r_path = f"{remote_base}/{rel}"
        r_parent = os.path.dirname(r_path).replace("\\", "/")

        if l_info and r_info:
            lsz, lmt = l_info
            rsz, rmt = r_info
            if lsz == rsz and abs(lmt - rmt) <= 2.0:
                continue
            if lmt > rmt + 2.0:
                try:
                    if r_parent != remote_base:
                        subprocess.run([adb_path, "-s", serial, "shell", f'mkdir -p "{r_parent}"'], **kwargs)
                    pr = subprocess.run([adb_path, "-s", serial, "push", l_path, r_path], **kwargs)
                    if pr.returncode == 0:
                        pushed += 1
                except Exception:
                    pass
            elif rmt > lmt + 2.0:
                try:
                    os.makedirs(os.path.dirname(l_path), exist_ok=True)
                    pr = subprocess.run([adb_path, "-s", serial, "pull", r_path, l_path], **kwargs)
                    if pr.returncode == 0:
                        pulled += 1
                except Exception:
                    pass
        elif l_info and not r_info:
            try:
                if r_parent != remote_base:
                    subprocess.run([adb_path, "-s", serial, "shell", f'mkdir -p "{r_parent}"'], **kwargs)
                pr = subprocess.run([adb_path, "-s", serial, "push", l_path, r_path], **kwargs)
                if pr.returncode == 0:
                    pushed += 1
            except Exception:
                pass
        elif r_info and not l_info:
            try:
                os.makedirs(os.path.dirname(l_path), exist_ok=True)
                pr = subprocess.run([adb_path, "-s", serial, "pull", r_path, l_path], **kwargs)
                if pr.returncode == 0:
                    pulled += 1
            except Exception:
                pass

    return pushed, pulled + folders_changed, f"Synced (pushed {pushed}, pulled {pulled})"


def try_setup_adb(
    adb_path: Optional[str],
    local_port: int,
    remote_port: int = 3141,
    serial: Optional[str] = None,
    exclude_serials=None,
) -> Optional[str]:
    devices = [s for s, state in list_adb_devices(adb_path) if state == "device"]
    if not devices:
        return None
    if serial:
        if serial not in devices:
            return None
        target_serial = serial
    else:
        excl = set(exclude_serials or ())
        avail = [s for s in devices if s not in excl]
        if not avail:
            return None
        target_serial = avail[0]
    cmd = f"host-serial:{target_serial}:forward:tcp:{int(local_port)};tcp:{int(remote_port)}"
    payload = cmd.encode("utf-8")
    msg = f"{len(payload):04x}".encode("ascii") + payload
    try:
        with socket.create_connection(("127.0.0.1", 5037), timeout=2.0) as s:
            s.sendall(msg)
            if s.recv(4) != b"OKAY":
                return None
            # Some ADB versions reply with a second OKAY or length+port
            resp = s.recv(4)
            if resp and resp not in (b"OKAY",):
                return target_serial
            return target_serial
    except OSError:
        return None


# ---------------------------------------------------------------------------
# Main session loop
# ---------------------------------------------------------------------------
# ---------------------------------------------------------------------------
# Real 3D Top-Edge Laser Ray math (ray-plane + 4-corner projector homography)
# ---------------------------------------------------------------------------
def _v_dot(a: Tuple[float, float, float], b: Tuple[float, float, float]) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _v_cross(a: Tuple[float, float, float], b: Tuple[float, float, float]) -> Tuple[float, float, float]:
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def _v_norm(a: Tuple[float, float, float]) -> Tuple[float, float, float]:
    ln = math.sqrt(a[0] * a[0] + a[1] * a[1] + a[2] * a[2])
    if ln < 1e-9:
        return (0.0, 1.0, 0.0)
    return (a[0] / ln, a[1] / ln, a[2] / ln)


def _make_tangent_basis(center: Tuple[float, float, float]) -> Tuple[Tuple[float, float, float], Tuple[float, float, float], Tuple[float, float, float]]:
    """Build orthonormal (forward=center, right, up) basis using world +Z as up."""
    f = _v_norm(center)
    world_up = (0.0, 0.0, 1.0)
    if abs(_v_dot(f, world_up)) > 0.96:
        world_up = (0.0, 1.0, 0.0)
    r = _v_norm(_v_cross(f, world_up))
    u = _v_norm(_v_cross(r, f))
    return f, r, u


def _solve_homography_8x8(
    src: List[Tuple[float, float]],
    dst: List[Tuple[float, float]],
) -> Optional[List[float]]:
    """Solve 3x3 projective homography H (h22=1) mapping src[i] -> dst[i] for 4 points."""
    A: List[List[float]] = []
    for (x, y), (u, v) in zip(src, dst):
        A.append([x, y, 1.0, 0.0, 0.0, 0.0, -u * x, -u * y, u])
        A.append([0.0, 0.0, 0.0, x, y, 1.0, -v * x, -v * y, v])
    n = 8
    for col in range(n):
        piv = max(range(col, n), key=lambda r: abs(A[r][col]))
        if abs(A[piv][col]) < 1e-10:
            return None
        if piv != col:
            A[col], A[piv] = A[piv], A[col]
        div = A[col][col]
        for j in range(col, n + 1):
            A[col][j] /= div
        for r in range(n):
            if r == col:
                continue
            fac = A[r][col]
            if fac != 0.0:
                for j in range(col, n + 1):
                    A[r][j] -= fac * A[col][j]
    return [A[i][n] for i in range(n)] + [1.0]


def _get_ray_projection_cache(cfg: LiveConfig) -> Optional[tuple]:
    rays = cfg.pointer_cal_rays
    if not rays:
        return None
    key = (cfg.pointer_cal_mode, tuple((round(r[0], 5), round(r[1], 5), round(r[2], 5)) for r in rays))
    if cfg._ray_cache_key == key:
        return cfg._ray_cache_val
    val = None
    if len(rays) == 4:
        c = _v_norm((
            sum(r[0] for r in rays),
            sum(r[1] for r in rays),
            sum(r[2] for r in rays),
        ))
        f, right, up = _make_tangent_basis(c)
        pts = []
        ok = True
        for r in rays:
            d = _v_dot(r, f)
            if d < 0.08:
                ok = False
                break
            pts.append((_v_dot(r, right) / d, _v_dot(r, up) / d))
        if ok:
            H = _solve_homography_8x8(pts, [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)])
            if H is not None:
                val = ("4pt", f, right, up, H)
    elif len(rays) == 2:
        c = _v_norm((rays[0][0] + rays[1][0], rays[0][1] + rays[1][1], rays[0][2] + rays[1][2]))
        f, right, up = _make_tangent_basis(c)
        d0 = _v_dot(rays[0], f)
        d1 = _v_dot(rays[1], f)
        if d0 > 0.08 and d1 > 0.08:
            x0, y0 = _v_dot(rays[0], right) / d0, _v_dot(rays[0], up) / d0
            x1, y1 = _v_dot(rays[1], right) / d1, _v_dot(rays[1], up) / d1
            if abs(x1 - x0) > 0.03 and abs(y1 - y0) > 0.03:
                val = ("2pt", f, right, up, (x0, y0, x1, y1))
    cfg._ray_cache_key = key
    cfg._ray_cache_val = val
    return val


def map_ray_to_abs(
    ray: Tuple[float, float, float],
    cfg: LiveConfig,
) -> Tuple[int, int]:
    """
    Map the phone's 3D top-edge ray (+Y axis out of the mic jack) to screen (0..65535, 0..65535).
    - 4-Corner Homography: handles ANY projector size, distance, or standing OFF TO THE SIDE (cancels keystone!).
    - 2-Corner Tangent Plane: exact tan(theta) laser physics, immune to wrist roll/twist.
    - Uncalibrated Default: natural +/-22° H x +/-14° V cone around the Re-center ray.
    """
    r = _v_norm(ray)
    cache = _get_ray_projection_cache(cfg) if cfg.pointer_calibrated else None
    if cache is not None:
        kind = cache[0]
        f, right, up = cache[1], cache[2], cache[3]
        denom = _v_dot(r, f)
        if denom > 0.05:
            px = _v_dot(r, right) / denom
            py = _v_dot(r, up) / denom
            if kind == "4pt":
                H = cache[4]
                w = H[6] * px + H[7] * py + H[8]
                if abs(w) > 1e-6:
                    u = (H[0] * px + H[1] * py + H[2]) / w
                    v = (H[3] * px + H[4] * py + H[5]) / w
                    return (
                        int(clamp(u, 0.0, 1.0) * 65535.0),
                        int(clamp(v, 0.0, 1.0) * 65535.0),
                    )
            else:
                x0, y0, x1, y1 = cache[4]
                u = (px - x0) / (x1 - x0)
                v = (py - y0) / (y1 - y0)
                return (
                    int(clamp(u, 0.0, 1.0) * 65535.0),
                    int(clamp(v, 0.0, 1.0) * 65535.0),
                )
    # Uncalibrated default: natural laser cone centered on Re-center ray (auto-initializes on first frame)
    if cfg.pointer_ray_center is None:
        cfg.pointer_ray_center = r
    f, right, up = _make_tangent_basis(cfg.pointer_ray_center)
    denom = max(0.1, _v_dot(r, f))
    px = _v_dot(r, right) / denom
    py = _v_dot(r, up) / denom
    half_h = math.tan(math.radians(22.0))
    half_v = math.tan(math.radians(14.0))
    u = 0.5 + px / (2.0 * half_h)
    v = 0.5 - py / (2.0 * half_v)
    return (
        int(clamp(u, 0.0, 1.0) * 65535.0),
        int(clamp(v, 0.0, 1.0) * 65535.0),
    )


def map_pointer_to_abs(
    yaw: float,
    gx: float,
    gy: float,
    cfg: LiveConfig,
    yaw_offset: float = 0.0,
    gx_offset: float = 0.0,
    gy_offset: float = 0.0,
) -> Tuple[int, int]:
    """
    Map raw integrated gyro (yaw=gzn, pitch vector=(gx, gy)) to Win32 virtual-desktop
    coordinates (0..65535, 0..65535) using 2-corner Top-Left -> Bottom-Right projection.
    Automatically works in ANY orientation (portrait, landscape, reverse landscape),
    ANY screen resolution, sitting distance, or tilt — ZERO sign flips!
    """
    dy = cfg.pointer_yaw_br - cfg.pointer_yaw_tl
    if abs(dy) < 0.02:
        dy = -0.80
    u = ((yaw - yaw_offset) - cfg.pointer_yaw_tl) / dy

    pdx = cfg.pointer_gx_br - cfg.pointer_gx_tl
    pdy = cfg.pointer_gy_br - cfg.pointer_gy_tl
    denom = pdx * pdx + pdy * pdy
    if denom < 0.002:
        # Fallback if legacy calibration has no gyro pitch vector
        pdx, pdy, denom = 0.0, -0.60, 0.36
    v = (((gx - gx_offset) - cfg.pointer_gx_tl) * pdx + ((gy - gy_offset) - cfg.pointer_gy_tl) * pdy) / denom
    return (
        int(clamp(u, 0.0, 1.0) * 65535.0),
        int(clamp(v, 0.0, 1.0) * 65535.0),
    )


def smooth_pointer_step(
    prev: Optional[Tuple[float, float]],
    tx: int,
    ty: int,
    stability: float,
) -> Tuple[float, float]:
    """
    Adaptive 1-Euro-style anti-jitter filter with smooth micro-deadband.
    - When holding steady on a target: kills hand tremor completely (rock-solid dot/cursor).
    - When moving quickly across the screen: ramps alpha up for instant, snappy response.
    stability: 0.0 (ultra snappy) .. 1.0 (ultra steady), default 0.65.
    """
    ftx, fty = float(tx), float(ty)
    if prev is None:
        return (ftx, fty)
    st = clamp(float(stability), 0.0, 1.0)
    dx = ftx - prev[0]
    dy = fty - prev[1]
    dist = math.hypot(dx, dy)
    # Micro-deadband in virtual desktop units (0..65535): ~3.4px on 1080p at default 0.65
    dead = st * 220.0
    if dist <= dead or dist < 1e-6:
        return prev
    eff = dist - dead
    ratio = eff / dist
    # Speed-adaptive alpha: gentle when slow/still, snappy on deliberate sweeps
    slow_alpha = 0.36 - st * 0.31   # 0.36 -> 0.05 (at 0.65: 0.158)
    fast_alpha = 0.90 - st * 0.28   # 0.90 -> 0.62 (at 0.65: 0.718)
    speed_t = clamp(eff / 2400.0, 0.0, 1.0)
    alpha = slow_alpha + (fast_alpha - slow_alpha) * speed_t
    return (
        prev[0] + alpha * dx * ratio,
        prev[1] + alpha * dy * ratio,
    )


def apply_steering_override(
    frame: FrameData,
    cfg: LiveConfig,
    gyro_zero: float,
    tilt_zero: Tuple[float, float] = (0.0, 0.0),
) -> Tuple[float, float, List[float], float, Tuple[float, float]]:
    """
    Returns (lx, ly, slider_axes, new_gyro_zero, new_tilt_zero) for Joystick mode.
    """
    axes = frame.axes
    if frame.contains_accel and frame.contains_gyro:
        raw_ax = axes[0] if len(axes) > 0 else 0.0
        raw_ay = axes[1] if len(axes) > 1 else 0.0
        sliders = axes[3:]
    elif frame.contains_accel:
        raw_ax = axes[0] if len(axes) > 0 else 0.0
        raw_ay = axes[1] if len(axes) > 1 else 0.0
        sliders = axes[2:]
    elif frame.contains_gyro:
        raw_ax = 0.0
        raw_ay = 0.0
        sliders = axes[1:]
    else:
        raw_ax = 0.0
        raw_ay = 0.0
        sliders = axes

    if cfg.recenter_requested or frame.reset:
        gyro_zero = frame.gyro_raw
        tilt_zero = (raw_ax, raw_ay)
        cfg.recenter_requested = False

    accel_x = clamp(raw_ax - tilt_zero[0])
    accel_y = clamp(raw_ay - tilt_zero[1])

    rem_sliders = sliders
    if frame.has_steer_switch and not frame.steer_enabled:
        lx, ly = 0.0, 0.0
    else:
        # Accelerometer tilt steering only (drift-free); gyro reserved for laser/pointer.
        lx = accel_x
        ly = 0.0 if cfg.lock_steer_y else accel_y

    if cfg.invert_x:
        lx = -lx
    if cfg.invert_y:
        ly = -ly
    return lx, ly, rem_sliders, gyro_zero, tilt_zero


KEYBOARD_SPECIAL = dict(Backspace=8, Tab=9, Enter=13, Esc=27, Space=32, End=35, Home=36,
                        Left=37, Up=38, Right=39, Down=40, Delete=46)
KEYBOARD_SPECIAL.update({f"F{i}":111+i for i in range(1,13)})


def keyboard_session(sock, reader, permitted, stop_event, handoff_event, on_state):
    """Reliable keyboard frames on the controller TCP channel. Zero length is a heartbeat."""
    io = WinMouseKeyboard()
    sock.settimeout(2)
    previous = False
    last_update = 0
    def stopped():
        return any(event is not None and event.is_set() for event in (stop_event,handoff_event))
    while not stopped():
        size, = struct.unpack(">H", reader.read_exact(2))
        if size>8192:
            raise ValueError("Invalid keyboard frame")
        raw = reader.read_exact(size) if size else b""
        if stopped():
            break
        allowed = bool(permitted and permitted())
        if raw and allowed and previous:
            try:
                msg = json.loads(raw)
                if not isinstance(msg,dict):
                    raise ValueError()
                key = KEYBOARD_SPECIAL.get(msg.get("key"))
                text = msg.get("text")
                if key:
                    io.send_keys([(key,True),(key,False)])
                elif isinstance(text,str) and 0<len(text)<=1024 and all(ord(c)>=32 for c in text):
                    io.type_text(text)
                else:
                    raise ValueError()
            except (ValueError,TypeError,RecursionError):
                raise ValueError("Invalid keyboard input") from None
        sock.sendall(b"q" if allowed else b"p")
        previous = allowed
        now = time.monotonic()
        if on_state and now-last_update>.2:
            on_state("Keyboard",FrameData(),0.0)
            last_update = now


def run_session(
    host: str,
    port: int,
    args: argparse.Namespace,
    stop_event=None,
    live_cfg: Optional[LiveConfig] = None,
    on_state=None,
    telemetry_listener: Optional[F1TelemetryListener] = None,
    sync_layouts_dir: Optional[str] = None,
    pad_holder: Optional[Dict[str, object]] = None,
    handoff_event=None,
    connect_timeout: float = 2.5,
    keyboard_permitted=None,
    speaker_source=None,
) -> None:
    sock = socket.create_connection((host, port), timeout=connect_timeout)
    sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 65536)
    sock.settimeout(0.35)

    cfg = live_cfg or LiveConfig(
        steering_mode=getattr(args, "steering", "accel"),
        tilt_angle=args.tilt_angle,
        rot_angle=args.rot_angle,
        gamma=args.gamma,
        deadzone=args.deadzone,
        mouse_sensitivity=args.mouse_sensitivity,
        invert_x=getattr(args, "invert_x", True),
        invert_y=getattr(args, "invert_y", False),
        lock_steer_y=getattr(args, "lock_steer_y", True),
        swap_sticks=args.swap_sticks,
    )

    reader = BufferedSocketReader(sock)
    mode_line = reader.read_line()
    mode_type, _num_raw, num_axes, num_buttons, supports_binary = parse_mode_line(mode_line)
    phone_ver, phone_proto = parse_version_tags(mode_line)
    m_ip = re.search(r"<IP=(\d{1,3}(?:\.\d{1,3}){3})>", mode_line)
    if m_ip:
        cand_ip = m_ip.group(1).strip()
        if cand_ip not in ("0.0.0.0", "127.0.0.1"):
            cfg.phone_wifi_ip = cand_ip
    supports_warn = "<WARN>" in mode_line
    incompatible, notice = evaluate_version_match(phone_ver, phone_proto)
    cfg.phone_app_version = phone_ver
    cfg.phone_proto_version = phone_proto
    cfg.version_incompatible = incompatible
    cfg.version_notice = notice
    if notice:
        print(f"[Version] {notice}")
    if incompatible:
        if supports_warn:
            try:
                sock.sendall(pack_version_warn(1, notice))
            except OSError:
                pass
        try:
            sock.sendall(b"<STOP>\n")
        except OSError:
            pass
        if supports_warn:
            time.sleep(0.05)
        try:
            sock.close()
        except OSError:
            pass
        raise RuntimeError(notice)
    wants_ds4 = "<DS4>" in mode_line
    supports_udp = "<UDP>" in mode_line
    supports_sync = "<SYNC>" in mode_line
    is_usb = host in ("127.0.0.1", "localhost", "::1")
    _set_low_delay_tos(sock)
    if mode_type == MODE_SPEAKER:
        with sock:
            if "<PCM1>" not in mode_line or speaker_source is None:
                raise ValueError("Unsupported speaker session")
            cfg.active_transport = "TCP (USB)" if is_usb else "TCP"
            speaker_source(sock, stop_event, handoff_event, on_state)
        return
    if mode_type == MODE_KEYBOARD:
        with sock:
            if "<KEYS1>" not in mode_line:
                raise ValueError("Unsupported keyboard version")
            cfg.active_transport = "TCP (USB)" if is_usb else "TCP"
            cfg.jitter_ms = 0.0
            keyboard_session(sock,reader,keyboard_permitted,stop_event,handoff_event,on_state)
        return

    udp_sock: Optional[socket.socket] = None
    last_udp_seq = 0
    pref_transport = str(getattr(cfg, "transport_mode", "udp")).lower()
    want_udp = (pref_transport == "udp") and supports_binary and supports_udp and (not is_usb)

    if supports_binary:
        if want_udp:
            sock.sendall(b"<BINARY><UDP>\n")
            try:
                us = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                us.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 65536)
                _set_low_delay_tos(us)
                us.settimeout(0.18)
                got_ok = False
                for _ in range(3):
                    us.sendto(b"HI", (host, port))
                    try:
                        ack, peer = us.recvfrom(16)
                        if peer == sock.getpeername() and ack.startswith(b"OK"):
                            us.connect(peer)
                            got_ok = True
                            break
                    except socket.timeout:
                        continue
                if got_ok:
                    us.setblocking(False)
                    udp_sock = us
                else:
                    us.close()
            except OSError:
                if udp_sock is not None:
                    try:
                        udp_sock.close()
                    except OSError:
                        pass
                    udp_sock = None
        else:
            sock.sendall(b"<BINARY>\n")

    cfg.active_transport = "UDP" if udp_sock is not None else ("TCP (USB)" if is_usb else "TCP")
    cfg.jitter_ms = 0.0
    if notice and supports_warn:
        try:
            sock.sendall(pack_version_warn(0, notice))
        except OSError:
            pass
    _set_win_low_latency(True)

    # One-shot background layout sync over Wi-Fi (USB uses 2-way ADB sync off-socket).
    # Zero runtime lag during play: runs once on connect in a daemon thread.
    def _send_wifi_layout_sync() -> None:
        if not sync_layouts_dir or not os.path.isdir(sync_layouts_dir):
            return
        sent = 0
        for root, _dirs, files in os.walk(sync_layouts_dir):
            for fn in sorted(files):
                if sent >= 64 or (stop_event and stop_event.is_set()):
                    return
                low = fn.lower()
                if not (low.endswith(".json") or low.endswith(".xml")):
                    continue
                lp = os.path.join(root, fn)
                try:
                    if os.path.getsize(lp) > 262144:
                        continue
                    with open(lp, "rb") as fh:
                        blob = fh.read()
                except OSError:
                    continue
                rel = os.path.relpath(lp, sync_layouts_dir).replace("\\", "/")
                pkt = pack_layout_sync_file(rel, blob)
                if not pkt:
                    continue
                with send_lock:
                    try:
                        sock.sendall(pkt)
                        sent += 1
                    except OSError:
                        return
        if sent > 0:
            print(f"[Sync] Pushed {sent} layout(s) to phone over Wi-Fi.")

    mode_names = {MODE_JS: "Joystick (Xbox 360)", MODE_MOUSE: "Mouse", MODE_ABSMOUSE: "AbsMouse", MODE_SLIDE: "Slideshow"}
    mode_label = mode_names.get(mode_type, str(mode_type))
    print(f"[Connected] {host}:{port} | {cfg.active_transport} | Mode: {mode_label} | axes={num_axes}, buttons={num_buttons}")

    xbox: Optional[XboxOutput] = None
    ds4: Optional[DS4Output] = None
    winio = WinMouseKeyboard()
    last_rumble_sent = (0, 0)
    last_rumble_time = 0.0
    send_lock = __import__("threading").Lock()

    if (not is_usb) and supports_sync and sync_layouts_dir and os.path.isdir(sync_layouts_dir):
        __import__("threading").Thread(target=_send_wifi_layout_sync, daemon=True).start()

    def send_rumble_packet(large: int, small: int, force: bool = False) -> None:
        nonlocal last_rumble_sent, last_rumble_time
        if not cfg.rumble_enabled:
            large, small = 0, 0
        else:
            s = max(0.0, min(1.0, cfg.rumble_strength))
            large = max(0, min(255, int(large * s)))
            small = max(0, min(255, int(small * s)))
        now_t = time.perf_counter()
        is_stop = (large == 0 and small == 0)
        if not force and not is_stop and (now_t - last_rumble_time < 0.025) and (large, small) == last_rumble_sent:
            return
        if not force and (large, small) == last_rumble_sent:
            return
        last_rumble_sent = (large, small)
        last_rumble_time = now_t
        pkt = RUMBLE_STRUCT.pack(b"DCMD", CMD_RUMBLE, large, small)
        with send_lock:
            try:
                sock.sendall(pkt)
            except OSError:
                pass

    prev_frame = FrameData()
    smooth_abs: Optional[Tuple[float, float]] = None
    gyro_x_offset = 0.0
    gyro_px_offset = 0.0
    gyro_py_offset = 0.0
    gyro_js_zero = 0.0
    tilt_js_zero = (0.0, 0.0)
    tp_gest_active = False
    tp_gest_mode = ""  # "", "scroll", "pinch"
    tp_gest_start_mid = (0.0, 0.0)
    tp_gest_start_dist = 0.0
    tp_gest_prev_mid = (0.0, 0.0)
    tp_gest_prev_dist = 0.0
    tp_gest_prev_t = 0.0
    tp_gest_start_t = 0.0
    tp_gest_moved = 0.0
    tp_scroll_acc = 0.0
    tp_hscroll_acc = 0.0
    tp_vel_y = 0.0
    tp_vel_x = 0.0
    tp_spd_y = 0.0
    tp_spd_x = 0.0
    tp_inertia_t = 0.0
    tp_pinch_acc = 0.0
    tp_rclick_until = 0.0

    pkt_count = 0
    stats_start = time.perf_counter()
    current_hz = 0.0
    last_tel_send = 0.0
    last_dash = None
    last_cb_t = 0.0
    last_pkt_t = 0.0
    mean_dt_ms = 0.0
    last_haptic_cfg: Optional[Tuple[int, int, int]] = None

    def maybe_send_haptic_cfg() -> None:
        nonlocal last_haptic_cfg
        tup = (
            max(0, min(100, int(round(cfg.haptic_upshift * 100.0)))),
            max(0, min(100, int(round(cfg.haptic_curb * 100.0)))),
            max(0, min(100, int(round(cfg.haptic_offtrack * 100.0)))),
        )
        if tup == last_haptic_cfg:
            return
        last_haptic_cfg = tup
        pkt = HAPTIC_CFG_STRUCT.pack(b"DCMD", CMD_HAPTIC_CFG, tup[0], tup[1], tup[2])
        with send_lock:
            try:
                sock.sendall(pkt)
            except OSError:
                pass

    def send_telemetry_packet(tstate: F1TelemetryState) -> None:
        pkt = tstate.pack_dcmd(hud_enabled=cfg.telemetry_enabled, haptics_enabled=cfg.telemetry_haptics)
        with send_lock:
            try:
                sock.sendall(pkt)
            except OSError:
                pass

    is_handoff = False
    try:
        maybe_send_haptic_cfg()
        if mode_type == MODE_JS:
            want_ds4_pad = cfg.controller_type == "ds4" or (cfg.controller_type == "auto" and wants_ds4)
            if want_ds4_pad:
                if pad_holder is not None and pad_holder.get("ds4") is not None:
                    ds4 = pad_holder["ds4"]  # type: ignore[assignment]
                else:
                    if pad_holder is not None and pad_holder.get("xbox") is not None:
                        try:
                            pad_holder["xbox"].close()  # type: ignore[union-attr]
                        except Exception:
                            pass
                        pad_holder["xbox"] = None
                    ds4 = DS4Output(swap_sticks=cfg.swap_sticks)
                    if pad_holder is not None:
                        pad_holder["ds4"] = ds4
                ds4.register_rumble(lambda l, s: send_rumble_packet(l, s))
                mode_label = "PS4 / PS5 DualSense (DS4)"
            else:
                if pad_holder is not None and pad_holder.get("xbox") is not None:
                    xbox = pad_holder["xbox"]  # type: ignore[assignment]
                else:
                    if pad_holder is not None and pad_holder.get("ds4") is not None:
                        try:
                            pad_holder["ds4"].close()  # type: ignore[union-attr]
                        except Exception:
                            pass
                        pad_holder["ds4"] = None
                    xbox = XboxOutput(swap_sticks=cfg.swap_sticks)
                    if pad_holder is not None:
                        pad_holder["xbox"] = xbox
                xbox.register_rumble(lambda l, s: send_rumble_packet(l, s))

        while True:
            now_loop = time.perf_counter()
            maybe_send_haptic_cfg()
            if cfg.test_rumble_until > 0.0:
                if now_loop < cfg.test_rumble_until:
                    send_rumble_packet(220, 180, force=True)
                else:
                    cfg.test_rumble_until = 0.0
                    send_rumble_packet(0, 0, force=True)

            # Forward F1 25 UDP Telemetry (or 3s HUD preview sweep) at max ~30 Hz
            if now_loop - last_tel_send >= 0.033:
                if cfg.test_telemetry_start > 0.0:
                    elapsed_t = now_loop - cfg.test_telemetry_start
                    if elapsed_t <= 3.2:
                        phase = elapsed_t / 3.2
                        pct = int((phase * 3.0 % 1.0) * 100)
                        bits = (1 << min(15, int(round(pct / 100.0 * 15)))) - 1
                        gear = min(7, 3 + int(phase * 4))
                        demo = F1TelemetryState(
                            active=True,
                            last_update=now_loop,
                            speed=int(120 + phase * 195),
                            gear=gear,
                            rpm_pct=pct,
                            rpm_bits=bits,
                            suggested_gear=gear + 1 if pct >= 90 else 0,
                            drs_allowed=(phase >= 0.3),
                            drs_active=(phase >= 0.55),
                            ers_pct=int(max(12, 92 - phase * 60)),
                            ers_mode=3 if phase >= 0.55 else 1,
                            on_curb=(1.2 <= elapsed_t <= 1.55),
                        )
                        send_telemetry_packet(demo)
                        last_tel_send = now_loop
                    else:
                        cfg.test_telemetry_start = 0.0
                elif cfg.telemetry_enabled and telemetry_listener is not None:
                    snap = telemetry_listener.snapshot()
                    if snap.active:
                        send_telemetry_packet(snap)
                        last_tel_send = now_loop
                if "<F1HUD>" in mode_line and telemetry_listener and cfg.telemetry_enabled:
                    dash = telemetry_listener.dashboard.read()
                    if dash and dash is not last_dash:
                        last_dash = dash
                        raw = json.dumps(dash, separators=(",",":")).encode()
                        with send_lock:
                            sock.sendall(struct.pack(">4sIH",b"DCMD",7,len(raw))+raw)
                    last_tel_send = now_loop

            if stop_event is not None and stop_event.is_set():
                break
            if handoff_event is not None and handoff_event.is_set():
                is_handoff = True
                break
            if last_pkt_t > 0.0 and (now_loop - last_pkt_t) > 1.8:
                raise ConnectionResetError("Input stream timed out")

            gamma_norm = -cfg.gamma / 100.0
            if udp_sock is not None:
                try:
                    ready, _, _ = select.select([udp_sock, sock], [], [], 0.015)
                except (OSError, ValueError):
                    break
                if not ready:
                    continue
                if sock in ready:
                    try:
                        ctrl = sock.recv(256)
                    except OSError:
                        break
                    if not ctrl or b"<STOP>" in ctrl:
                        print("[Phone] Session stopped by user.")
                        break
                if udp_sock not in ready:
                    continue
                try:
                    raw_dgram, _ = udp_sock.recvfrom(2048)
                except OSError:
                    continue
                if len(raw_dgram) < HEADER_SIZE or raw_dgram[:4] != b"DPAD":
                    continue
                seq = struct.unpack_from(">I", raw_dgram, 40)[0]
                if last_udp_seq != 0 and seq != 0 and 0 < ((last_udp_seq - seq) & 0xFFFFFFFF) < 0x80000000:
                    continue  # Drop stale out-of-order UDP packet!
                if seq != 0:
                    last_udp_seq = seq
                frame = decode_binary_packet(BytesReader(raw_dgram), cfg.tilt_angle, cfg.rot_angle, gamma_norm, cfg.deadzone)
            else:
                try:
                    first = reader.peek_byte()
                except socket.timeout:
                    continue
                if first == ord("D"):
                    frame = decode_binary_packet(reader, cfg.tilt_angle, cfg.rot_angle, gamma_norm, cfg.deadzone)
                elif first == ord("["):
                    frame = decode_text_line(reader.read_line(), cfg.tilt_angle, gamma_norm, cfg.deadzone)
                elif first == ord("<"):
                    if "<STOP>" in reader.read_line():
                        break
                    continue
                else:
                    reader.read_exact(1)
                    continue

            if frame.stopped:
                print("[Phone] Session stopped by user.")
                break

            pkt_now = time.perf_counter()
            if last_pkt_t > 0.0:
                dt_ms = (pkt_now - last_pkt_t) * 1000.0
                if 0.2 <= dt_ms <= 200.0:
                    if mean_dt_ms <= 0.0:
                        mean_dt_ms = dt_ms
                    else:
                        dev = abs(dt_ms - mean_dt_ms)
                        mean_dt_ms = mean_dt_ms * 0.9 + dt_ms * 0.1
                        cfg.jitter_ms = cfg.jitter_ms * 0.85 + dev * 0.15
            last_pkt_t = pkt_now
            emit_ui = (on_state is not None) and (pkt_now - last_cb_t >= 0.016)
            if emit_ui:
                last_cb_t = pkt_now

            if mode_type == MODE_JS and (xbox is not None or ds4 is not None):
                # In "auto" mode, automatically switch to real Virtual DualShock 4 (native 2-finger touchpad!)
                # the instant a layout sends PlayStation touchpad contacts/clicks (e.g. PS5 DualSense).
                if cfg.controller_type == "auto" and ds4 is None and (frame.tp_f1 is not None or frame.tp_f2 is not None or frame.tp_click):
                    if xbox is not None:
                        send_rumble_packet(0, 0, force=True)
                        xbox.close()
                        xbox = None
                        if pad_holder is not None:
                            pad_holder["xbox"] = None
                    ds4 = DS4Output(swap_sticks=cfg.swap_sticks)
                    if pad_holder is not None:
                        pad_holder["ds4"] = ds4
                    ds4.register_rumble(lambda l, s: send_rumble_packet(l, s))
                    mode_label = "PS4 / PS5 DualSense (DS4)"
                if winio.key_states or any(code >= 64 for code in frame.button_targets):
                    winio.controller_keys(code for code,pressed in zip(frame.button_targets,frame.buttons) if pressed)
                lx, ly, rem_sliders, gyro_js_zero, tilt_js_zero = apply_steering_override(frame, cfg, gyro_js_zero, tilt_js_zero)
                mapped = FrameData(
                    axes=[lx, ly] + rem_sliders,
                    pedals=frame.pedals,
                    mapped_axes=frame.mapped_axes,
                    touchpad=frame.touchpad,
                    tp_f1=frame.tp_f1,
                    tp_f2=frame.tp_f2,
                    tp_click=frame.tp_click,
                    buttons=frame.buttons,
                    button_targets=frame.button_targets,
                    button_combos=frame.button_combos,
                    has_steer_switch=frame.has_steer_switch,
                    steer_enabled=frame.steer_enabled,
                    contains_accel=frame.contains_accel,
                    contains_gyro=frame.contains_gyro,
                    gyro_raw=frame.gyro_raw,
                    reset=frame.reset,
                )
                if ds4 is not None:
                    ds4.swap_sticks = cfg.swap_sticks
                    ds4.send(mapped)
                    if cfg.tp_moves_mouse and frame.tp_f1 is not None and prev_frame.tp_f1 is not None:
                        tdx = int((frame.tp_f1[0] - prev_frame.tp_f1[0]) * cfg.mouse_sensitivity * 0.85)
                        tdy = int((frame.tp_f1[1] - prev_frame.tp_f1[1]) * cfg.mouse_sensitivity * 0.85)
                        if tdx or tdy:
                            winio.send_mouse(tdx, tdy, False, False, False, 0)
                elif xbox is not None:
                    xbox.swap_sticks = cfg.swap_sticks
                    xbox.send(mapped)
                    if cfg.tp_moves_mouse and frame.tp_f1 is not None and prev_frame.tp_f1 is not None:
                        tdx = int((frame.tp_f1[0] - prev_frame.tp_f1[0]) * cfg.mouse_sensitivity * 0.85)
                        tdy = int((frame.tp_f1[1] - prev_frame.tp_f1[1]) * cfg.mouse_sensitivity * 0.85)
                        if tdx or tdy:
                            winio.send_mouse(tdx, tdy, False, False, False, 0)
                if on_state is not None:
                    on_state(mode_label, mapped, current_hz)
            elif mode_type == MODE_MOUSE:
                dx = dy = wheel = hwheel = wheel_raw = hwheel_raw = pinch_wheel = 0
                now_g = time.perf_counter()
                if frame.tp_f1 is not None and frame.tp_f2 is not None:
                    # Two-finger Trackpad gestures: Pixel-smooth Scroll (V/H + inertia) & Pinch-to-Zoom (Ctrl+Wheel)
                    fx1, fy1 = frame.tp_f1[0] / 1919.0, frame.tp_f1[1] / 941.0
                    fx2, fy2 = frame.tp_f2[0] / 1919.0, frame.tp_f2[1] / 941.0
                    mid = ((fx1 + fx2) * 0.5, (fy1 + fy2) * 0.5)
                    dist = math.hypot((fx2 - fx1) * 1.8, fy2 - fy1)
                    if not tp_gest_active:
                        tp_gest_active = True
                        tp_gest_mode = ""
                        tp_gest_start_mid = mid
                        tp_gest_prev_mid = mid
                        tp_gest_start_dist = dist
                        tp_gest_prev_dist = dist
                        tp_gest_start_t = now_g
                        tp_gest_prev_t = now_g
                        tp_gest_moved = 0.0
                        tp_scroll_acc = 0.0
                        tp_hscroll_acc = 0.0
                        tp_vel_y = 0.0
                        tp_vel_x = 0.0
                        tp_spd_y = 0.0
                        tp_spd_x = 0.0
                        tp_pinch_acc = 0.0
                    else:
                        dt_g = clamp(now_g - tp_gest_prev_t, 0.002, 0.08)
                        d_mx = mid[0] - tp_gest_prev_mid[0]
                        d_my = mid[1] - tp_gest_prev_mid[1]
                        d_dist = dist - tp_gest_prev_dist
                        tp_gest_prev_mid = mid
                        tp_gest_prev_dist = dist
                        tp_gest_prev_t = now_g
                        tp_gest_moved += abs(d_mx) + abs(d_my) + abs(d_dist)

                        if tp_gest_mode == "":
                            tot_dist = abs(dist - tp_gest_start_dist)
                            tot_mid = math.hypot((mid[0] - tp_gest_start_mid[0]) * 1.4, mid[1] - tp_gest_start_mid[1])
                            if tot_dist > 0.055 and tot_dist > tot_mid * 0.85:
                                tp_gest_mode = "pinch"
                            elif tot_mid > 0.025:
                                tp_gest_mode = "scroll"

                        if tp_gest_mode == "pinch":
                            tp_pinch_acc += d_dist / 0.075
                            if abs(tp_pinch_acc) >= 1.0:
                                pinch_wheel = int(tp_pinch_acc)
                                tp_pinch_acc -= pinch_wheel
                        elif tp_gest_mode == "scroll":
                            # Precision + Velocity Acceleration curve (smoothly scales from 0.6x precise to 4.5x fast flick!)
                            tp_spd_y = tp_spd_y * 0.55 + (abs(d_my) / dt_g) * 0.45
                            tp_spd_x = tp_spd_x * 0.55 + (abs(d_mx) / dt_g) * 0.45
                            gain_y = clamp(0.60 + 0.45 * (tp_spd_y ** 1.45), 0.60, 4.5)
                            gain_x = clamp(0.60 + 0.45 * (tp_spd_x ** 1.45), 0.60, 4.5)
                            # High-resolution sub-notch deltas (Windows smooth scroll — no chunky 120-unit jumps!)
                            ry = d_my * 1450.0 * gain_y
                            rx = -d_mx * 1150.0 * gain_x
                            tp_scroll_acc += ry
                            tp_hscroll_acc += rx
                            if abs(tp_scroll_acc) >= 1.0:
                                wheel_raw = int(tp_scroll_acc)
                                tp_scroll_acc -= wheel_raw
                            if abs(tp_hscroll_acc) >= 1.0:
                                hwheel_raw = int(tp_hscroll_acc)
                                tp_hscroll_acc -= hwheel_raw
                            # EMA velocity for smooth coasting inertia after lift
                            tp_vel_y = tp_vel_y * 0.50 + (ry / dt_g) * 0.50
                            tp_vel_x = tp_vel_x * 0.50 + (rx / dt_g) * 0.50
                else:
                    if tp_gest_active:
                        # Quick two-finger tap fires Right-click
                        if tp_gest_mode == "" and tp_gest_moved < 0.06 and (now_g - tp_gest_start_t) < 0.24:
                            tp_rclick_until = now_g + 0.08
                        # Start inertia coast if lifting cleanly from a fast scroll flick (slow drags stop immediately!)
                        if tp_gest_mode == "scroll" and (abs(tp_vel_y) > 360.0 or abs(tp_vel_x) > 360.0):
                            tp_inertia_t = now_g
                        else:
                            tp_vel_y = 0.0
                            tp_vel_x = 0.0
                        tp_gest_active = False
                        tp_gest_mode = ""
                        tp_scroll_acc = 0.0
                        tp_hscroll_acc = 0.0
                        tp_spd_y = 0.0
                        tp_spd_x = 0.0
                        tp_pinch_acc = 0.0

                    if frame.tp_f1 is not None:
                        # Touching the pad immediately cancels any active coasting inertia
                        tp_vel_y = 0.0
                        tp_vel_x = 0.0
                    elif tp_vel_y != 0.0 or tp_vel_x != 0.0:
                        dt_i = clamp(now_g - tp_inertia_t, 0.002, 0.05)
                        tp_inertia_t = now_g
                        decay = math.exp(-dt_i * 5.2)
                        tp_vel_y *= decay
                        tp_vel_x *= decay
                        if abs(tp_vel_y) < 35.0:
                            tp_vel_y = 0.0
                        if abs(tp_vel_x) < 35.0:
                            tp_vel_x = 0.0
                        tp_scroll_acc += tp_vel_y * dt_i
                        tp_hscroll_acc += tp_vel_x * dt_i
                        if abs(tp_scroll_acc) >= 1.0:
                            wheel_raw = int(tp_scroll_acc)
                            tp_scroll_acc -= wheel_raw
                        if abs(tp_hscroll_acc) >= 1.0:
                            hwheel_raw = int(tp_hscroll_acc)
                            tp_hscroll_acc -= hwheel_raw

                    if frame.tp_f1 is not None and prev_frame.tp_f1 is not None and prev_frame.tp_f2 is None:
                        # Pixel-exact continuous single-finger cursor tracking (zero jump!)
                        dx = int((frame.tp_f1[0] - prev_frame.tp_f1[0]) * cfg.mouse_sensitivity * 0.95)
                        dy = int((frame.tp_f1[1] - prev_frame.tp_f1[1]) * cfg.mouse_sensitivity * 0.95)
                        if len(frame.touchpad) >= 3 and len(prev_frame.touchpad) >= 3:
                            wheel = int(frame.touchpad[2] / 1400) - int(prev_frame.touchpad[2] / 1400)
                    elif frame.tp_f1 is None and len(frame.touchpad) >= 2:
                        # Trackpad layout with no finger touching: keep cursor perfectly still!
                        # (Prevents falling through to accelerometer tilt noise when resting on a table.)
                        if len(frame.touchpad) >= 3 and len(prev_frame.touchpad) >= 3:
                            wheel = int(frame.touchpad[2] / 1400) - int(prev_frame.touchpad[2] / 1400)
                    elif len(frame.axes) >= 2 and len(frame.touchpad) < 2:
                        dx = int(frame.axes[0] * cfg.mouse_sensitivity * 25.0)
                        dy = int(frame.axes[1] * cfg.mouse_sensitivity * 25.0)
                        if len(frame.touchpad) == 1 and len(prev_frame.touchpad) == 1:
                            wheel = int(frame.touchpad[0] / 1400) - int(prev_frame.touchpad[0] / 1400)

                bl = (frame.buttons[0] if len(frame.buttons) > 0 else False) or frame.tp_click
                bm = frame.buttons[1] if len(frame.buttons) > 1 else False
                br = (frame.buttons[2] if len(frame.buttons) > 2 else False) or (now_g < tp_rclick_until)
                if pinch_wheel:
                    winio.send_ctrl_wheel(pinch_wheel)
                winio.send_mouse(dx, dy, bl, bm, br, wheel, hwheel, wheel_raw=wheel_raw, hwheel_raw=hwheel_raw)
                if emit_ui:
                    on_state(mode_label, frame, current_hz)
            elif mode_type == MODE_ABSMOUSE:
                raw_yaw = frame.raw_yaw if frame.contains_gyro else (frame.axes[0] if len(frame.axes) > 0 else 0.0)
                raw_gx = frame.raw_gx
                raw_gy = frame.raw_gy
                raw_pitch = frame.raw_pitch if frame.contains_accel else (frame.axes[1] if len(frame.axes) > 1 else 0.0)
                cfg.pointer_live_yaw = raw_yaw
                cfg.pointer_live_gx = raw_gx
                cfg.pointer_live_gy = raw_gy
                cfg.pointer_live_pitch = raw_pitch
                cfg.pointer_live_ray = frame.ray if frame.has_ray else None
                bl = frame.buttons[0] if len(frame.buttons) > 0 else False
                bm = frame.buttons[1] if len(frame.buttons) > 1 else False
                br = frame.buttons[2] if len(frame.buttons) > 2 else False
                cfg.pointer_live_btn = bl

                if frame.reset or cfg.recenter_requested:
                    mid_yaw = (cfg.pointer_yaw_tl + cfg.pointer_yaw_br) * 0.5
                    mid_gx = (cfg.pointer_gx_tl + cfg.pointer_gx_br) * 0.5
                    mid_gy = (cfg.pointer_gy_tl + cfg.pointer_gy_br) * 0.5
                    gyro_x_offset = raw_yaw - mid_yaw
                    gyro_px_offset = raw_gx - mid_gx
                    gyro_py_offset = raw_gy - mid_gy
                    if frame.has_ray:
                        cfg.pointer_ray_center = frame.ray
                    cfg.recenter_requested = False

                if frame.has_ray:
                    tx, ty = map_ray_to_abs(frame.ray, cfg)
                else:
                    tx, ty = map_pointer_to_abs(raw_yaw, raw_gx, raw_gy, cfg, yaw_offset=gyro_x_offset, gx_offset=gyro_px_offset, gy_offset=gyro_py_offset)
                smooth_abs = smooth_pointer_step(smooth_abs, tx, ty, cfg.pointer_smoothing)
                abs_x = int(clamp(smooth_abs[0], 0.0, 65535.0))
                abs_y = int(clamp(smooth_abs[1], 0.0, 65535.0))
                wheel = 0
                if len(frame.touchpad) == 1 and len(prev_frame.touchpad) == 1:
                    wheel = int(frame.touchpad[0] / 1400) - int(prev_frame.touchpad[0] / 1400)
                winio.send_abs_mouse(abs_x, abs_y, bl, bm, br, wheel)
                if emit_ui:
                    on_state(mode_label, frame, current_hz)
            elif mode_type == MODE_SLIDE:
                b = frame.buttons
                pb = prev_frame.buttons
                if len(b) >= 8:
                    winio.send_keys(
                        [
                            (VK_UP, b[1]),
                            (VK_DOWN, b[0]),
                            (VK_F5, b[2]),
                            (VK_ESCAPE, b[3]),
                            (ord("W"), b[4] ^ (pb[4] if len(pb) >= 8 else False)),
                            (ord("B"), b[5] ^ (pb[5] if len(pb) >= 8 else False)),
                            (VK_HOME, b[6]),
                            (VK_END, b[7]),
                        ]
                    )
                # Always track live gyro values so Calibrate Pointer works inside Slideshow + Laser too
                raw_yaw = frame.raw_yaw if frame.contains_gyro else (frame.axes[0] if len(frame.axes) > 0 else 0.0)
                raw_gx = frame.raw_gx
                raw_gy = frame.raw_gy
                raw_pitch = frame.raw_pitch if frame.contains_accel else (frame.axes[1] if len(frame.axes) > 1 else 0.0)
                cfg.pointer_live_yaw = raw_yaw
                cfg.pointer_live_gx = raw_gx
                cfg.pointer_live_gy = raw_gy
                cfg.pointer_live_pitch = raw_pitch
                cfg.pointer_live_ray = frame.ray if frame.has_ray else None
                cfg.pointer_live_btn = b[8] if len(b) > 8 else False

                if frame.reset or cfg.recenter_requested:
                    mid_yaw = (cfg.pointer_yaw_tl + cfg.pointer_yaw_br) * 0.5
                    mid_gx = (cfg.pointer_gx_tl + cfg.pointer_gx_br) * 0.5
                    mid_gy = (cfg.pointer_gy_tl + cfg.pointer_gy_br) * 0.5
                    gyro_x_offset = raw_yaw - mid_yaw
                    gyro_px_offset = raw_gx - mid_gx
                    gyro_py_offset = raw_gy - mid_gy
                    if frame.has_ray:
                        cfg.pointer_ray_center = frame.ray
                    cfg.recenter_requested = False

                laser_hold = b[8] if len(b) > 8 else False
                laser_lock = b[9] if len(b) > 9 else False
                if cfg.laser_enabled and (laser_hold or laser_lock):
                    if frame.has_ray:
                        tx, ty = map_ray_to_abs(frame.ray, cfg)
                    else:
                        tx, ty = map_pointer_to_abs(
                            raw_yaw,
                            raw_gx,
                            raw_gy,
                            cfg,
                            yaw_offset=gyro_x_offset,
                            gx_offset=gyro_px_offset,
                            gy_offset=gyro_py_offset,
                        )
                    smooth_abs = smooth_pointer_step(smooth_abs, tx, ty, cfg.pointer_smoothing)
                    abs_x = int(clamp(smooth_abs[0], 0.0, 65535.0))
                    abs_y = int(clamp(smooth_abs[1], 0.0, 65535.0))
                    cfg.laser_active = True
                    cfg.laser_abs_x = abs_x
                    cfg.laser_abs_y = abs_y
                    if cfg.laser_moves_cursor:
                        winio.send_abs_mouse(abs_x, abs_y, False, False, False, 0)
                else:
                    cfg.laser_active = False
                    smooth_abs = None
                if emit_ui:
                    on_state(mode_label, frame, current_hz)

            prev_frame = frame
            pkt_count += 1
            now = time.perf_counter()
            elapsed = now - stats_start
            if elapsed >= 0.5:
                current_hz = pkt_count / elapsed
                pkt_count = 0
                stats_start = now
                if args.stats:
                    print(f"\r[Stats] {current_hz:6.1f} Hz ({1000.0 / current_hz:5.2f} ms/pkt)   ", end="", flush=True)
    finally:
        winio.controller_keys(())
        cfg.laser_active = False
        cfg.active_transport = "--"
        cfg.jitter_ms = 0.0
        if not cfg.version_incompatible:
            cfg.phone_app_version = ""
            cfg.phone_proto_version = 0
            cfg.version_notice = ""
        _set_win_low_latency(False)
        if udp_sock is not None:
            try:
                udp_sock.close()
            except OSError:
                pass
        if args.stats:
            print()
        if xbox is not None:
            send_rumble_packet(0, 0, force=True)
            xbox._rumble_target = None
            if pad_holder is None:
                xbox.close()
        if ds4 is not None:
            send_rumble_packet(0, 0, force=True)
            ds4._rumble_target = None
            if pad_holder is None:
                ds4.close()
        try:
            with send_lock:
                user_stopped = stop_event is not None and stop_event.is_set()
                end_tag = b"<HANDOFF>\n" if (not user_stopped and (is_handoff or pad_holder is not None)) else b"<STOP>\n"
                sock.sendall(end_tag)
        except OSError:
            pass
        sock.close()


def main() -> int:
    parser = argparse.ArgumentParser(description="Fastroller PC Receiver (ViGEmBus Xbox 360 + Win32 Input)")
    parser.add_argument("--host", help="Phone IP address (omit to auto-detect USB via ADB)")
    parser.add_argument("--port", type=int, default=3141, help="TCP port (default: 3141)")
    parser.add_argument("--adb", help="Path to adb.exe")
    parser.add_argument("--tilt-angle", type=float, default=120.0, help="Full tilt angle in degrees (default: 120)")
    parser.add_argument("--rot-angle", type=float, default=90.0, help="Full gyro angle in degrees (default: 90)")
    parser.add_argument("--gamma", type=float, default=0.0, help="Tilt gamma [-100..100] (default: 0)")
    parser.add_argument("--deadzone", type=float, default=0.02, help="Stick deadzone [0..0.5] (default: 0.02)")
    parser.add_argument("--mouse-sensitivity", type=float, default=1.0, help="Mouse sensitivity multiplier (default: 1.0)")
    parser.add_argument("--swap-sticks", action="store_true", help="Map tilt to right stick and first slider to left stick")
    parser.add_argument("--stats", action="store_true", help="Show live packet rate (Hz and ms/pkt)")
    args = parser.parse_args()

    adb_path = find_adb(args.adb)
    print("========================================")
    print(" Fastroller PC Receiver (ViGEmBus)")
    print("========================================")
    print(f"Port: {args.port} | Tilt: {args.tilt_angle} deg | Deadzone: {args.deadzone}")
    if adb_path:
        print(f"ADB:  {adb_path}")
    print("Press Ctrl+C to quit.\n")

    try:
        while True:
            target_host = args.host
            if not target_host:
                serial = try_setup_adb(adb_path, args.port)
                if serial:
                    print(f"[USB] Forwarded ADB device {serial} -> 127.0.0.1:{args.port}")
                    target_host = "127.0.0.1"
                else:
                    print("[Waiting] No USB ADB device found. Plug in phone (USB debugging ON) or pass --host <phone-ip>.")
                    time.sleep(2.0)
                    continue

            try:
                run_session(target_host, args.port, args)
            except (ConnectionError, OSError, ValueError) as exc:
                print(f"[Retry] {exc}")
                time.sleep(1.0)
    except KeyboardInterrupt:
        print("\nExiting Fastroller PC Receiver.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
