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
import json
import os
import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk
from typing import Dict, List, Optional, Tuple
from xml.sax.saxutils import escape as xml_escape

import fastroller_pc as fp

BG = "#0f172a"
PANEL = "#1e293b"
CARD = "#162032"
BORDER = "#334155"
FG = "#f8fafc"
MUTED = "#94a3b8"
ACCENT = "#2563eb"
ACCENT_HOVER = "#3b82f6"
GREEN = "#16a34a"
AMBER = "#d97706"
RED = "#dc2626"
TEAL = "#0d9488"
PURPLE = "#7c3aed"


SETTINGS_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "settings.json")
LAYOUTS_ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "layouts")
PHONE_REMOTE_LAYOUT_DIR = "/sdcard/Android/data/uk.digitalsquid.fastroller/files/Custom layouts"

XBOX_BTN_OPTIONS: List[Tuple[str, str]] = [
    ("Default (by order)", ""),
    ("A", "A"),
    ("B", "B"),
    ("X", "X"),
    ("Y", "Y"),
    ("LB (Left Bumper)", "LB"),
    ("RB (Right Bumper)", "RB"),
    ("BACK / View", "BACK"),
    ("START / Menu", "START"),
    ("L3 (Left Stick Click)", "L3"),
    ("R3 (Right Stick Click)", "R3"),
    ("GUIDE", "GUIDE"),
    ("D-Pad UP", "DPAD_UP"),
    ("D-Pad DOWN", "DPAD_DOWN"),
    ("D-Pad LEFT", "DPAD_LEFT"),
    ("D-Pad RIGHT", "DPAD_RIGHT"),
    ("None (Local Only)", "NONE"),
    ("STEER (Enable/Disable Steering)", "STEER"),
]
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
    ]


class FastrollerGUI(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Fastroller PC — Low-Latency Controller & Layout Maker")
        self.geometry("1120x740")
        self.minsize(960, 650)
        self.configure(bg=BG)

        self.adb_path = fp.find_adb(None)
        self._saved = self._load_settings()
        self.live_cfg = fp.LiveConfig(
            steering_mode=self._saved.get("steering_mode", "accel"),
            tilt_angle=float(self._saved.get("tilt_angle", 120.0)),
            rot_angle=float(self._saved.get("rot_angle", 90.0)),
            gamma=float(self._saved.get("gamma", 0.0)),
            deadzone=float(self._saved.get("deadzone", 0.02)),
            invert_x=bool(self._saved.get("invert_x", True)),
            invert_y=bool(self._saved.get("invert_y", False)),
            lock_steer_y=bool(self._saved.get("lock_steer_y", True)),
            swap_sticks=bool(self._saved.get("swap_sticks", False)),
            rumble_enabled=bool(self._saved.get("rumble_enabled", True)),
            rumble_strength=float(self._saved.get("rumble_strength", 1.0)),
        )
        self._save_job: Optional[str] = None
        self._ui_ready = False
        self.stop_event = threading.Event()
        self._closing = False
        self.worker_thread: Optional[threading.Thread] = None
        self.connected = False

        # Thread-safe snapshot for visualizer
        self._state_lock = threading.Lock()
        self._last_mode = "Idle"
        self._last_hz = 0.0
        self._last_axes: List[float] = [0.0, 0.0, 0.0, 0.0, -1.0, -1.0]
        self._last_btns: List[bool] = [False] * 15
        self._last_has_gyro = False
        self._last_has_steer_sw = False
        self._last_steer_on = True
        self._status_text = "Disconnected"
        self._status_color = MUTED

        # Layout maker state
        self.lm_grid_x = tk.IntVar(value=6)
        self.lm_grid_y = tk.IntVar(value=4)
        self.lm_name = tk.StringVar(value="Racing Wheel (Pedals + Gyro)")
        self.lm_mode = tk.StringVar(value="joystick")
        self.lm_steering = tk.StringVar(value="gyro")
        self.lm_landscape = tk.BooleanVar(value=True)
        self.lm_tool = tk.StringVar(value="button:both:0")
        self.lm_items: List[Dict] = make_default_racing_items()
        self._lm_drag_item: Optional[Dict] = None
        self._lm_drag_off = (0.0, 0.0)
        self._lm_current_file: Optional[str] = None
        self._lm_phone_var = tk.StringVar(value="default")
        self._lm_phone_files: List[str] = []
        self._known_adb_serials: List[str] = []
        self._adb_connected_map: Dict[str, str] = {}
        self._phone_list_dirty = False
        os.makedirs(LAYOUTS_ROOT, exist_ok=True)
        os.makedirs(os.path.join(LAYOUTS_ROOT, "default"), exist_ok=True)

        self._configure_styles()
        self._build_ui()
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

        self.after(33, self._ui_tick)

    def _configure_styles(self) -> None:
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure(".", background=BG, foreground=FG, font=("Segoe UI", 10))
        style.configure("TFrame", background=BG)
        style.configure("Panel.TFrame", background=PANEL)
        style.configure("TNotebook", background=BG, borderwidth=0)
        style.configure("TNotebook.Tab", background=PANEL, foreground=MUTED, padding=(16, 8), font=("Segoe UI", 10, "bold"))
        style.map("TNotebook.Tab", background=[("selected", ACCENT)], foreground=[("selected", FG)])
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
            arrowcolor="#38bdf8",
            bordercolor=BORDER,
            selectbackground=ACCENT,
            selectforeground=FG,
        )
        style.map(
            "Dark.TCombobox",
            fieldbackground=[("readonly", BG)],
            foreground=[("readonly", FG)],
            background=[("readonly", CARD)],
        )
        self.option_add("*TCombobox*Listbox.background", BG)
        self.option_add("*TCombobox*Listbox.foreground", FG)
        self.option_add("*TCombobox*Listbox.selectBackground", ACCENT)
        self.option_add("*TCombobox*Listbox.selectForeground", FG)

    def _build_ui(self) -> None:
        # Top banner
        top = tk.Frame(self, bg=BG, padx=16, pady=10)
        top.pack(fill="x")
        tk.Label(top, text="FASTROLLER", bg=BG, fg="#60a5fa", font=("Segoe UI", 16, "bold")).pack(side="left")
        tk.Label(top, text="  Low-Latency ViGEmBus Receiver & Layout Maker", bg=BG, fg=MUTED, font=("Segoe UI", 10)).pack(side="left", pady=(4, 0))
        self.lbl_status_pill = tk.Label(top, text="DISCONNECTED", bg=PANEL, fg=MUTED, font=("Segoe UI", 9, "bold"), padx=12, pady=4)
        self.lbl_status_pill.pack(side="right")

        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill="both", expand=True, padx=14, pady=(0, 12))

        tab_conn = tk.Frame(self.notebook, bg=BG)
        tab_layout = tk.Frame(self.notebook, bg=BG)
        self.notebook.add(tab_conn, text="  Controller & Connection  ")
        self.notebook.add(tab_layout, text="  Custom Layout Maker  ")

        self._build_controller_tab(tab_conn)
        self._build_layout_tab(tab_layout)

    def _build_controller_tab(self, parent: tk.Frame) -> None:
        parent.columnconfigure(0, weight=5)
        parent.columnconfigure(1, weight=6)
        parent.rowconfigure(0, weight=1)

        # Left column: Connection + Steering controls
        left = tk.Frame(parent, bg=BG, padx=6, pady=8)
        left.grid(row=0, column=0, sticky="nsew")

        # Connection card
        conn_card = tk.Frame(left, bg=PANEL, highlightbackground=BORDER, highlightthickness=1, padx=14, pady=12)
        conn_card.pack(fill="x", pady=(0, 10))
        tk.Label(conn_card, text="Connection", bg=PANEL, fg=FG, font=("Segoe UI", 11, "bold")).pack(anchor="w", pady=(0, 6))

        self.conn_mode = tk.StringVar(value=self._saved.get("conn_mode", "usb"))
        mode_row = tk.Frame(conn_card, bg=PANEL)
        mode_row.pack(fill="x", pady=2)
        tk.Radiobutton(mode_row, text="USB (ADB - lowest lag)", variable=self.conn_mode, value="usb", command=self._schedule_save, bg=PANEL, fg=FG, selectcolor=BG, activebackground=PANEL, activeforeground=FG).pack(side="left", padx=(0, 14))
        tk.Radiobutton(mode_row, text="Wi-Fi IP", variable=self.conn_mode, value="wifi", command=self._schedule_save, bg=PANEL, fg=FG, selectcolor=BG, activebackground=PANEL, activeforeground=FG).pack(side="left")

        ip_row = tk.Frame(conn_card, bg=PANEL)
        ip_row.pack(fill="x", pady=6)
        tk.Label(ip_row, text="Phone IP:", bg=PANEL, fg=MUTED).pack(side="left")
        self.entry_ip = tk.Entry(ip_row, bg=BG, fg=FG, insertbackground=FG, relief="flat", width=18, font=("Consolas", 10))
        self.entry_ip.insert(0, self._saved.get("ip", "192.168.1."))
        self.entry_ip.bind("<FocusOut>", lambda _e: self._schedule_save())
        self.entry_ip.pack(side="left", padx=(6, 12), ipady=3)
        tk.Label(ip_row, text="Port:", bg=PANEL, fg=MUTED).pack(side="left")
        self.entry_port = tk.Entry(ip_row, bg=BG, fg=FG, insertbackground=FG, relief="flat", width=6, font=("Consolas", 10))
        self.entry_port.insert(0, str(self._saved.get("port", 3141)))
        self.entry_port.bind("<FocusOut>", lambda _e: self._schedule_save())
        self.entry_port.pack(side="left", padx=6, ipady=3)

        btn_row = tk.Frame(conn_card, bg=PANEL)
        btn_row.pack(fill="x", pady=(6, 4))
        self.btn_connect = tk.Button(btn_row, text="Connect", bg=GREEN, fg=FG, relief="flat", font=("Segoe UI", 10, "bold"), padx=16, pady=6, cursor="hand2", command=self._start_connection)
        self.btn_connect.pack(side="left", padx=(0, 8))
        self.btn_disconnect = tk.Button(btn_row, text="Disconnect", bg=RED, fg=FG, relief="flat", font=("Segoe UI", 10, "bold"), padx=14, pady=6, cursor="hand2", state="disabled", command=self._stop_connection)
        self.btn_disconnect.pack(side="left", padx=(0, 8))
        tk.Button(btn_row, text="Re-center", bg=AMBER, fg=FG, relief="flat", font=("Segoe UI", 10, "bold"), padx=12, pady=6, cursor="hand2", command=self._recenter).pack(side="right")

        self.lbl_adb = tk.Label(conn_card, text="ADB: checking...", bg=PANEL, fg=MUTED, font=("Consolas", 9), anchor="w", justify="left")
        self.lbl_adb.pack(fill="x", pady=(6, 0))

        # Steering & Sensitivity card
        steer_card = tk.Frame(left, bg=PANEL, highlightbackground=BORDER, highlightthickness=1, padx=14, pady=12)
        steer_card.pack(fill="both", expand=True)
        tk.Label(steer_card, text="Steering & Controls", bg=PANEL, fg=FG, font=("Segoe UI", 11, "bold")).pack(anchor="w", pady=(0, 6))

        self.var_steer = tk.StringVar(value=self.live_cfg.steering_mode)
        srow = tk.Frame(steer_card, bg=PANEL)
        srow.pack(fill="x", pady=(0, 6))
        tk.Radiobutton(srow, text="Tilt (Accelerometer)", variable=self.var_steer, value="accel", command=self._on_steer_mode_switch, bg=PANEL, fg=FG, selectcolor=BG, activebackground=PANEL, activeforeground=FG).pack(side="left", padx=(0, 12))
        tk.Radiobutton(srow, text="Gyro Steering (Wheel)", variable=self.var_steer, value="gyro", command=self._on_steer_mode_switch, bg=PANEL, fg=FG, selectcolor=BG, activebackground=PANEL, activeforeground=FG).pack(side="left")

        init_angle = self.live_cfg.rot_angle if self.live_cfg.steering_mode == "gyro" else self.live_cfg.tilt_angle
        self.var_angle = tk.DoubleVar(value=init_angle)
        self._add_slider(steer_card, "Tilt / Gyro Angle (°)", self.var_angle, 30, 180, 1)

        self.var_deadzone = tk.DoubleVar(value=self.live_cfg.deadzone)
        self._add_slider(steer_card, "Deadzone", self.var_deadzone, 0.0, 0.25, 0.01)

        self.var_gamma = tk.DoubleVar(value=self.live_cfg.gamma)
        self._add_slider(steer_card, "Response Gamma", self.var_gamma, -80, 80, 1)

        self.var_inv_x = tk.BooleanVar(value=self.live_cfg.invert_x)
        self.var_inv_y = tk.BooleanVar(value=self.live_cfg.invert_y)
        self.var_swap = tk.BooleanVar(value=self.live_cfg.swap_sticks)
        self.var_lock_y = tk.BooleanVar(value=self.live_cfg.lock_steer_y)
        chk_row = tk.Frame(steer_card, bg=PANEL)
        chk_row.pack(fill="x", pady=(8, 0))
        tk.Checkbutton(chk_row, text="Invert X", variable=self.var_inv_x, command=self._sync_cfg, bg=PANEL, fg=FG, selectcolor=BG, activebackground=PANEL, activeforeground=FG).pack(side="left", padx=(0, 12))
        tk.Checkbutton(chk_row, text="Invert Y", variable=self.var_inv_y, command=self._sync_cfg, bg=PANEL, fg=FG, selectcolor=BG, activebackground=PANEL, activeforeground=FG).pack(side="left", padx=(0, 12))
        tk.Checkbutton(chk_row, text="Swap Sticks", variable=self.var_swap, command=self._sync_cfg, bg=PANEL, fg=FG, selectcolor=BG, activebackground=PANEL, activeforeground=FG).pack(side="left")
        lock_row = tk.Frame(steer_card, bg=PANEL)
        lock_row.pack(fill="x", pady=(4, 0))
        tk.Checkbutton(lock_row, text="Side-to-side steering only (Lock Left Stick Y = 0)", variable=self.var_lock_y, command=self._sync_cfg, bg=PANEL, fg="#22d3ee", selectcolor=BG, activebackground=PANEL, activeforeground="#22d3ee").pack(side="left")

        # Haptic Rumble card section (Xbox 360 FFB -> Phone vibration over ADB / Wi-Fi)
        tk.Frame(steer_card, bg=BORDER, height=1).pack(fill="x", pady=(12, 8))
        rumble_row = tk.Frame(steer_card, bg=PANEL)
        rumble_row.pack(fill="x")
        self.var_rumble = tk.BooleanVar(value=self.live_cfg.rumble_enabled)
        tk.Checkbutton(rumble_row, text="Phone Rumble (Xbox FFB)", variable=self.var_rumble, command=self._sync_cfg, bg=PANEL, fg=FG, selectcolor=BG, activebackground=PANEL, activeforeground=FG).pack(side="left")
        tk.Button(rumble_row, text="Test Rumble", bg=TEAL, fg=FG, relief="flat", font=("Segoe UI", 9, "bold"), padx=10, pady=3, cursor="hand2", command=self._test_rumble).pack(side="right")
        self.var_rumble_str = tk.DoubleVar(value=self.live_cfg.rumble_strength * 100.0)
        self._add_slider(steer_card, "Rumble Strength %", self.var_rumble_str, 0, 100, 5)

        # Right column: Telemetry + Live Xbox 360 Visualizer
        right = tk.Frame(parent, bg=BG, padx=6, pady=8)
        right.grid(row=0, column=1, sticky="nsew")

        stats_card = tk.Frame(right, bg=PANEL, highlightbackground=BORDER, highlightthickness=1, padx=14, pady=10)
        stats_card.pack(fill="x", pady=(0, 10))
        self.lbl_mode = tk.Label(stats_card, text="Mode: Idle", bg=PANEL, fg=FG, font=("Segoe UI", 10, "bold"))
        self.lbl_mode.pack(side="left")
        self.lbl_gyro_badge = tk.Label(stats_card, text="GYRO: --", bg=BG, fg=MUTED, font=("Consolas", 9, "bold"), padx=8, pady=2)
        self.lbl_gyro_badge.pack(side="left", padx=(12, 6))
        self.lbl_steer_badge = tk.Label(stats_card, text="STEER: ON", bg=BG, fg="#34d399", font=("Consolas", 9, "bold"), padx=8, pady=2)
        self.lbl_steer_badge.pack(side="left", padx=(0, 8))
        self.lbl_hz = tk.Label(stats_card, text="0.0 Hz  (-- ms/pkt)", bg=PANEL, fg="#34d399", font=("Consolas", 10, "bold"))
        self.lbl_hz.pack(side="right")

        viz_card = tk.Frame(right, bg=PANEL, highlightbackground=BORDER, highlightthickness=1, padx=10, pady=10)
        viz_card.pack(fill="both", expand=True)
        tk.Label(viz_card, text="Live Virtual Xbox 360 Controller (ViGEmBus)", bg=PANEL, fg=FG, font=("Segoe UI", 11, "bold")).pack(anchor="w", padx=4, pady=(0, 6))
        self.viz_canvas = tk.Canvas(viz_card, bg="#0b1120", highlightthickness=0, height=340)
        self.viz_canvas.pack(fill="both", expand=True)

        log_card = tk.Frame(right, bg=PANEL, highlightbackground=BORDER, highlightthickness=1, padx=10, pady=6)
        log_card.pack(fill="x", pady=(10, 0))
        self.lbl_hint = tk.Label(
            log_card,
            text="Tip: For USB mode, enable USB Debugging, plug in phone, and tap 'Allow' on the prompt.",
            bg=PANEL, fg=MUTED, font=("Segoe UI", 9), anchor="w", justify="left",
        )
        self.lbl_hint.pack(fill="x")

    def _add_slider(self, parent: tk.Frame, label: str, var: tk.DoubleVar, lo: float, hi: float, res: float) -> None:
        f = tk.Frame(parent, bg=PANEL)
        f.pack(fill="x", pady=3)
        tk.Label(f, text=label, bg=PANEL, fg=MUTED, width=18, anchor="w").pack(side="left")
        s = tk.Scale(
            f, from_=lo, to=hi, resolution=res, orient="horizontal", variable=var,
            bg=PANEL, fg=FG, troughcolor=BG, highlightthickness=0, activebackground=ACCENT,
            command=lambda _v: self._sync_cfg(),
        )
        s.pack(side="left", fill="x", expand=True)

    def _build_layout_tab(self, parent: tk.Frame) -> None:
        bar = tk.Frame(parent, bg=PANEL, highlightbackground=BORDER, highlightthickness=1, padx=12, pady=8)
        bar.pack(fill="x", padx=6, pady=(8, 6))

        tk.Label(bar, text="Name:", bg=PANEL, fg=MUTED).pack(side="left")
        tk.Entry(bar, textvariable=self.lm_name, bg=BG, fg=FG, insertbackground=FG, relief="flat", width=22).pack(side="left", padx=(4, 10), ipady=3)

        tk.Label(bar, text="Mode:", bg=PANEL, fg=MUTED).pack(side="left")
        ttk.Combobox(bar, textvariable=self.lm_mode, values=("joystick", "mouse", "trackpad", "touch", "slideshow"), state="readonly", width=10, style="Dark.TCombobox").pack(side="left", padx=(4, 10))

        tk.Label(bar, text="Steering:", bg=PANEL, fg=MUTED).pack(side="left")
        ttk.Combobox(bar, textvariable=self.lm_steering, values=("gyro", "accel"), state="readonly", width=7, style="Dark.TCombobox").pack(side="left", padx=(4, 10))

        tk.Checkbutton(bar, text="Landscape", variable=self.lm_landscape, bg=PANEL, fg=FG, selectcolor=BG, activebackground=PANEL, activeforeground=FG, command=self._draw_layout_canvas).pack(side="left", padx=6)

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

        tk.Label(sidebar, text="Phone Layout Panel", bg=PANEL, fg="#38bdf8", font=("Segoe UI", 10, "bold")).pack(anchor="w")
        tk.Label(sidebar, text="Isolated per phone (no auto-copy)", bg=PANEL, fg=MUTED, font=("Segoe UI", 8)).pack(anchor="w", pady=(0, 6))

        phone_row = tk.Frame(sidebar, bg=PANEL)
        phone_row.pack(fill="x", pady=(0, 6))
        self.lm_phone_combo = ttk.Combobox(phone_row, textvariable=self._lm_phone_var, state="readonly", style="Dark.TCombobox")
        self.lm_phone_combo.pack(side="left", fill="x", expand=True)
        self.lm_phone_combo.bind("<<ComboboxSelected>>", lambda _e: self._lm_refresh_phone_layouts())
        tk.Button(phone_row, text="↻", bg=CARD, fg=FG, relief="flat", width=3, command=self._lm_refresh_phone_list).pack(side="left", padx=(4, 0))

        self.lm_phone_hint = tk.Label(sidebar, text="", bg=PANEL, fg=MUTED, font=("Consolas", 8), anchor="w")
        self.lm_phone_hint.pack(fill="x", pady=(0, 4))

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
        self.lm_ctx_menu.add_command(label="Duplicate in This Phone", command=self._lm_duplicate_selected_file)
        self.lm_ctx_menu.add_separator()
        self.lm_ctx_menu.add_command(label="Push to THIS Phone (ADB)", command=self._lm_push_selected_file)
        self.lm_ctx_menu.add_command(label="Copy to Another Phone...", command=self._lm_copy_selected_to_other_phone)
        self.lm_ctx_menu.add_separator()
        self.lm_ctx_menu.add_command(label="Delete Layout", command=self._lm_delete_selected_file)

        tk.Label(sidebar, text="Right-click a layout to edit/push/copy", bg=PANEL, fg=MUTED, font=("Segoe UI", 8)).pack(anchor="w", pady=(4, 6))

        sbtn1 = tk.Frame(sidebar, bg=PANEL)
        sbtn1.pack(fill="x", pady=(0, 4))
        tk.Button(sbtn1, text="+ New Wheel", bg=CARD, fg=FG, relief="flat", pady=4, command=self._lm_new_racing_layout).pack(side="left", fill="x", expand=True, padx=(0, 3))
        tk.Button(sbtn1, text="Save", bg=GREEN, fg=FG, relief="flat", pady=4, command=self._lm_save_to_phone_folder).pack(side="left", fill="x", expand=True, padx=(3, 0))
        tk.Button(sidebar, text="Push Current to This Phone (ADB)", bg=TEAL, fg=FG, relief="flat", pady=5, command=self._lm_save_and_push_current).pack(fill="x")

        # Right side: control palette + canvas
        right_pane = tk.Frame(body, bg=BG)
        right_pane.pack(side="left", fill="both", expand=True)

        palette = tk.Frame(right_pane, bg=PANEL, highlightbackground=BORDER, highlightthickness=1, padx=8, pady=6)
        palette.pack(fill="x", pady=(0, 6))
        for label, key in [
            ("Button", "button:both:0"),
            ("Toggle", "toggle:both:0"),
            ("Pedal 0-100%", "slider:y:1"),
            ("Joystick", "slider:both:0"),
            ("Slider X", "slider:x:0"),
            ("Trackpad", "panel:both:0"),
        ]:
            tk.Radiobutton(
                palette, text=label, value=key, variable=self.lm_tool,
                indicatoron=0, bg=CARD, fg=FG, selectcolor=ACCENT, relief="flat",
                padx=9, pady=4, cursor="hand2",
            ).pack(side="left", padx=2)

        tk.Button(palette, text="Add", bg=TEAL, fg=FG, relief="flat", padx=12, pady=4, command=self._lm_add_selected).pack(side="left", padx=6)
        tk.Button(palette, text="Clear", bg=RED, fg=FG, relief="flat", padx=10, pady=4, command=self._lm_clear).pack(side="right", padx=2)

        self.lm_canvas = tk.Canvas(right_pane, bg="#06161d", highlightthickness=1, highlightbackground=BORDER)
        self.lm_canvas.pack(fill="both", expand=True)
        self.lm_canvas.bind("<Configure>", lambda _e: self._draw_layout_canvas())
        self.lm_canvas.bind("<Button-1>", self._lm_press)
        self.lm_canvas.bind("<B1-Motion>", self._lm_drag)
        self.lm_canvas.bind("<ButtonRelease-1>", self._lm_release)
        self.lm_canvas.bind("<Button-3>", self._lm_canvas_right_click)

        tk.Label(parent, text="Drag controls freely. Click a gear icon (or right-click a control) to remap Xbox 360 buttons, axis, pedal mode, size, or delete. Each phone has its own isolated layout folder.", bg=BG, fg=MUTED, font=("Segoe UI", 9)).pack(anchor="w", padx=10, pady=(0, 4))
        self.lm_tool.set("button:both:0")
        self._lm_refresh_phone_list()
        self._draw_layout_canvas()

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

    def _save_settings(self) -> None:
        self._save_job = None
        if not self._ui_ready:
            return
        try:
            port_val = int(self.entry_port.get().strip())
        except Exception:
            port_val = 3141
        data = {
            "conn_mode": self.conn_mode.get(),
            "ip": self.entry_ip.get().strip(),
            "port": port_val,
            "steering_mode": self.live_cfg.steering_mode,
            "tilt_angle": round(self.live_cfg.tilt_angle, 2),
            "rot_angle": round(self.live_cfg.rot_angle, 2),
            "deadzone": round(self.live_cfg.deadzone, 4),
            "gamma": round(self.live_cfg.gamma, 2),
            "invert_x": bool(self.live_cfg.invert_x),
            "invert_y": bool(self.live_cfg.invert_y),
            "lock_steer_y": bool(self.live_cfg.lock_steer_y),
            "swap_sticks": bool(self.live_cfg.swap_sticks),
            "rumble_enabled": bool(self.live_cfg.rumble_enabled),
            "rumble_strength": round(self.live_cfg.rumble_strength, 3),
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
        self._schedule_save()

    def _test_rumble(self) -> None:
        self.live_cfg.test_rumble_until = time.perf_counter() + 0.45

    def _recenter(self) -> None:
        self.live_cfg.recenter_requested = True

    def _adb_poll_loop(self) -> None:
        while not self._closing:
            if not self.adb_path:
                txt, col = "ADB: not found", AMBER
            else:
                devs = fp.list_adb_devices(self.adb_path)
                if not devs:
                    txt, col = "USB ADB: no phone detected (plug in with USB Debugging ON)", MUTED
                else:
                    desc = ", ".join(f"{s} ({st})" for s, st in devs)
                    col = "#34d399" if any(st == "device" for _s, st in devs) else AMBER
                    txt = f"USB ADB: {desc}"
            with self._state_lock:
                self._adb_status_text = txt
                self._adb_status_color = col
                if self.adb_path:
                    self._adb_connected_map = dict(devs)
                    new_serials = [s for s, _st in devs]
                    if new_serials != self._known_adb_serials:
                        self._known_adb_serials = new_serials
                        self._phone_list_dirty = True
            time.sleep(2.0)

    def _start_connection(self) -> None:
        if self.worker_thread and self.worker_thread.is_alive():
            return
        self._sync_cfg()
        try:
            port = int(self.entry_port.get().strip())
        except ValueError:
            messagebox.showerror("Invalid Port", "Please enter a valid TCP port number (default 3141).")
            return

        mode = self.conn_mode.get()
        ip = self.entry_ip.get().strip()
        if mode == "wifi" and not ip:
            messagebox.showerror("Missing IP", "Enter your phone's Wi-Fi IP address.")
            return

        self.stop_event.clear()
        self.btn_connect.config(state="disabled")
        self.btn_disconnect.config(state="normal")
        self._set_status("CONNECTING...", AMBER)

        def worker() -> None:
            args = argparse.Namespace(
                host=None if mode == "usb" else ip,
                port=port,
                adb=self.adb_path,
                tilt_angle=self.live_cfg.tilt_angle,
                rot_angle=self.live_cfg.rot_angle,
                gamma=self.live_cfg.gamma,
                deadzone=self.live_cfg.deadzone,
                mouse_sensitivity=1.0,
                swap_sticks=self.live_cfg.swap_sticks,
                stats=False,
            )

            def on_state(mode_label: str, frame: fp.FrameData, hz: float) -> None:
                with self._state_lock:
                    self._last_mode = mode_label
                    self._last_hz = hz
                    self._last_has_gyro = frame.contains_gyro
                    self._last_has_steer_sw = frame.has_steer_switch
                    self._last_steer_on = frame.steer_enabled
                    lx, ly, rx, ry, lt, rt = fp.resolve_xbox_axes(frame, self.live_cfg.swap_sticks)
                    self._last_axes = [lx, ly, rx, ry, lt * 2.0 - 1.0, rt * 2.0 - 1.0]
                    self._last_btns = fp.resolve_xbox_buttons(frame)
                    self._status_text = "CONNECTED"
                    self._status_color = "#34d399"

            while not self.stop_event.is_set():
                target = ip if mode == "wifi" else None
                if mode == "usb":
                    serial = fp.try_setup_adb(self.adb_path, port)
                    if not serial:
                        self._set_status("WAITING FOR USB PHONE...", AMBER)
                        self.stop_event.wait(1.2)
                        continue
                    target = "127.0.0.1"
                try:
                    fp.run_session(target, port, args, stop_event=self.stop_event, live_cfg=self.live_cfg, on_state=on_state)
                except Exception as exc:
                    if not self.stop_event.is_set():
                        self._set_status(f"RETRYING ({str(exc)[:32]})", AMBER)
                        self.stop_event.wait(1.0)
            self._set_status("DISCONNECTED", MUTED)
            with self._state_lock:
                self._last_hz = 0.0
                self._last_mode = "Idle"

        self.worker_thread = threading.Thread(target=worker, daemon=True)
        self.worker_thread.start()

    def _stop_connection(self) -> None:
        self.stop_event.set()
        self.btn_connect.config(state="normal")
        self.btn_disconnect.config(state="disabled")
        self._set_status("DISCONNECTED", MUTED)

    def _set_status(self, text: str, color: str) -> None:
        with self._state_lock:
            self._status_text = text
            self._status_color = color

    def _ui_tick(self) -> None:
        with self._state_lock:
            st = self._status_text
            sc = self._status_color
            mode = self._last_mode
            hz = self._last_hz
            axes = list(self._last_axes)
            btns = list(self._last_btns)
            has_gyro = self._last_has_gyro
            has_sw = self._last_has_steer_sw
            steer_on = self._last_steer_on
            adb_txt = self._adb_status_text
            adb_col = self._adb_status_color
            refresh_phones = self._phone_list_dirty
            self._phone_list_dirty = False

        if refresh_phones:
            self._lm_refresh_phone_list()

        self.lbl_status_pill.config(text=st, fg=sc)
        self.lbl_adb.config(text=adb_txt, fg=adb_col)
        self.lbl_mode.config(text=f"Mode: {mode}")
        self.lbl_gyro_badge.config(text="GYRO: READY" if has_gyro else "GYRO: --", fg="#34d399" if has_gyro else MUTED)
        if has_sw and not steer_on:
            self.lbl_steer_badge.config(text="STEER: OFF", fg=AMBER)
        else:
            self.lbl_steer_badge.config(text="STEER: ON", fg="#34d399")
        if hz > 0.1:
            self.lbl_hz.config(text=f"{hz:5.1f} Hz  ({1000.0 / hz:4.1f} ms/pkt)")
        else:
            self.lbl_hz.config(text="0.0 Hz  (-- ms/pkt)")
        self._draw_xbox_viz(axes, btns)
        self.after(33, self._ui_tick)

    def _draw_xbox_viz(self, axes: List[float], btns: List[bool]) -> None:
        c = self.viz_canvas
        c.delete("all")
        w = max(300, c.winfo_width())
        h = max(240, c.winfo_height())

        lx, ly, rx, ry = axes[0], axes[1], axes[2], axes[3]
        lt = max(0.0, min(1.0, (axes[4] + 1.0) * 0.5))
        rt = max(0.0, min(1.0, (axes[5] + 1.0) * 0.5))

        # Triggers
        self._draw_bar(c, 40, 26, 130, 14, lt, "LT", "#38bdf8")
        self._draw_bar(c, w - 170, 26, 130, 14, rt, "RT", "#38bdf8")

        # Sticks
        r = min(56, int(min(w, h) * 0.16))
        self._draw_stick(c, int(w * 0.27), int(h * 0.50), r, lx, ly, "LEFT STICK (STEER)")
        self._draw_stick(c, int(w * 0.73), int(h * 0.50), r, rx, ry, "RIGHT STICK")

        # Buttons strip (exact Xbox 360 order matching resolve_xbox_buttons!)
        labels = ["A", "B", "X", "Y", "LB", "RB", "BK", "ST", "L3", "R3", "GD", "▲", "▼", "◄", "►"]
        colors = [
            "#22c55e", "#ef4444", "#3b82f6", "#eab308",
            "#94a3b8", "#94a3b8", "#94a3b8", "#94a3b8",
            "#a855f7", "#a855f7", "#38bdf8",
            "#22d3ee", "#22d3ee", "#22d3ee", "#22d3ee",
        ]
        bw = 30
        gap = 5
        total_w = len(labels) * bw + (len(labels) - 1) * gap
        sx = (w - total_w) // 2
        sy = h - 48
        for i, lbl in enumerate(labels):
            active = i < len(btns) and btns[i]
            x0 = sx + i * (bw + gap)
            c.create_oval(x0, sy, x0 + bw, sy + bw, fill=colors[i] if active else "#1e293b", outline=colors[i] if active else "#475569", width=2)
            c.create_text(x0 + bw / 2, sy + bw / 2, text=lbl, fill="#0f172a" if active else MUTED, font=("Segoe UI", 8, "bold"))

    def _draw_stick(self, c: tk.Canvas, cx: int, cy: int, r: int, vx: float, vy: float, label: str) -> None:
        c.create_oval(cx - r, cy - r, cx + r, cy + r, fill="#111827", outline="#475569", width=2)
        c.create_line(cx - r, cy, cx + r, cy, fill="#1f2937")
        c.create_line(cx, cy - r, cx, cy + r, fill="#1f2937")
        # XInput polarity: vy > 0 is UP, so invert canvas Y
        dx = max(-r + 12, min(r - 12, vx * (r - 12)))
        dy = max(-r + 12, min(r - 12, -vy * (r - 12)))
        c.create_oval(cx + dx - 12, cy + dy - 12, cx + dx + 12, cy + dy + 12, fill="#3b82f6", outline="#93c5fd", width=2)
        c.create_text(cx, cy + r + 18, text=f"{label}  ({vx:+.2f}, {vy:+.2f})", fill=MUTED, font=("Consolas", 8))

    def _draw_bar(self, c: tk.Canvas, x: int, y: int, w: int, h: int, val: float, label: str, color: str) -> None:
        c.create_rectangle(x, y, x + w, y + h, fill="#111827", outline="#475569")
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

    def _lm_refresh_phone_list(self) -> None:
        if not hasattr(self, "lm_phone_combo"):
            return
        ids = self._lm_list_phone_ids()
        current = self._lm_phone_var.get()
        self.lm_phone_combo["values"] = ids
        with self._state_lock:
            connected = [s for s, st in self._adb_connected_map.items() if st == "device"]
        if current not in ids:
            self._lm_phone_var.set(connected[0] if connected else ids[0])
        elif current == "default" and connected and not self._lm_phone_files:
            # Auto-select newly plugged-in phone panel (empty until user creates/saves layouts for it)
            self._lm_phone_var.set(connected[0])
        self._lm_refresh_phone_layouts()

    def _lm_refresh_phone_layouts(self) -> None:
        if not hasattr(self, "lm_layout_listbox"):
            return
        dev = self._lm_phone_var.get() or "default"
        folder = self._lm_phone_dir(dev)
        with self._state_lock:
            st = self._adb_connected_map.get(dev)
        if dev == "default":
            self.lm_phone_hint.config(text="PC template / offline", fg=MUTED)
        elif st == "device":
            self.lm_phone_hint.config(text="● Connected via USB ADB", fg="#34d399")
        else:
            self.lm_phone_hint.config(text="○ Offline (saved locally)", fg=AMBER)

        files = sorted(
            f for f in os.listdir(folder)
            if f.lower().endswith(".json") and os.path.isfile(os.path.join(folder, f))
        )
        self._lm_phone_files = [os.path.join(folder, f) for f in files]
        self.lm_layout_listbox.delete(0, "end")
        for full in self._lm_phone_files:
            label = os.path.basename(full)
            try:
                with open(full, "r", encoding="utf-8") as fh:
                    meta = json.load(fh)
                title = str(meta.get("name", "")).strip()
                if title:
                    label = title
            except Exception:
                pass
            self.lm_layout_listbox.insert("end", label)

    def _lm_selected_file(self) -> Optional[str]:
        sel = self.lm_layout_listbox.curselection()
        if not sel:
            return None
        idx = int(sel[0])
        if 0 <= idx < len(self._lm_phone_files):
            return self._lm_phone_files[idx]
        return None

    def _lm_show_layout_ctx_menu(self, event: tk.Event) -> None:
        idx = self.lm_layout_listbox.nearest(event.y)
        if idx >= 0 and idx < len(self._lm_phone_files):
            self.lm_layout_listbox.selection_clear(0, "end")
            self.lm_layout_listbox.selection_set(idx)
            self.lm_layout_listbox.activate(idx)
            self.lm_ctx_menu.tk_popup(event.x_root, event.y_root)

    def _lm_build_payload(self) -> Dict:
        horiz = bool(self.lm_landscape.get())
        return {
            "name": self.lm_name.get().strip() or "Custom Layout",
            "description": f"Custom {self.lm_mode.get()} ({'Gyro Steering' if self.lm_steering.get() == 'gyro' else 'Tilt'})",
            "mode": self.lm_mode.get(),
            "steering": self.lm_steering.get(),
            "horizontal": horiz,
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
                    "autoReset": bool(it.get("autoReset", True)),
                    "autoResetPos": round(float(it.get("autoResetPos", -1.0 if it.get("pedal") else 0.0)), 3),
                    "axis": str(it.get("axis", "")),
                    "axisX": str(it.get("axisX", "")),
                    "axisY": str(it.get("axisY", "")),
                    "reset": bool(it.get("reset", False)),
                    "xbox": str(it.get("xbox", "")),
                }
                for it in self.lm_items
            ],
        }

    def _lm_load_from_path(self, path: str) -> None:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        self.lm_name.set(data.get("name", "Custom Layout"))
        self.lm_mode.set(data.get("mode", "joystick"))
        self.lm_steering.set(data.get("steering", "accel"))
        self.lm_landscape.set(bool(data.get("horizontal", True)))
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
                "height": max(0.06, float(o.get("height", 1)) / (gy if snap else 1.0)),
                "pedal": bool(o.get("pedal", False)),
                "autoReset": bool(o.get("autoReset", True)),
                "autoResetPos": float(o.get("autoResetPos", -1.0 if o.get("pedal", False) else 0.0)),
                "axis": str(o.get("axis", "")),
                "axisX": str(o.get("axisX", "")),
                "axisY": str(o.get("axisY", "")),
                "reset": bool(o.get("reset", False)),
                "xbox": str(o.get("xbox", "")),
            })
        self._lm_current_file = path
        self._draw_layout_canvas()

    def _lm_new_racing_layout(self) -> None:
        self.lm_name.set("Racing Wheel (Pedals + Gyro)")
        self.lm_mode.set("joystick")
        self.lm_steering.set("gyro")
        self.lm_landscape.set(True)
        self.lm_items = make_default_racing_items()
        self._lm_current_file = None
        self._draw_layout_canvas()

    def _lm_save_to_phone_folder(self) -> Optional[str]:
        dev = self._lm_phone_var.get() or "default"
        folder = self._lm_phone_dir(dev)
        name = self.lm_name.get().strip() or "Custom Layout"
        out_path = os.path.join(folder, f"{self._lm_slug(name)}.json")
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(self._lm_build_payload(), f, indent=2)
        self._lm_current_file = out_path
        self._lm_refresh_phone_layouts()
        return out_path

    def _lm_save_and_push_current(self) -> None:
        path = self._lm_save_to_phone_folder()
        if not path:
            return
        dev = self._lm_phone_var.get() or "default"
        ok, msg = fp.push_file_to_device(self.adb_path, dev, path, PHONE_REMOTE_LAYOUT_DIR)
        if ok:
            messagebox.showinfo("Synced to Phone", msg)
        else:
            messagebox.showwarning("Saved Locally Only", f"Saved to {dev}'s panel:\n{path}\n\n{msg}")

    def _lm_edit_selected_file(self) -> None:
        path = self._lm_selected_file()
        if path:
            self._lm_load_from_path(path)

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
        except Exception as exc:
            messagebox.showerror("Duplicate Failed", str(exc))

    def _lm_push_selected_file(self) -> None:
        path = self._lm_selected_file()
        if not path:
            return
        dev = self._lm_phone_var.get() or "default"
        ok, msg = fp.push_file_to_device(self.adb_path, dev, path, PHONE_REMOTE_LAYOUT_DIR)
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
        dlg = tk.Toplevel(self)
        dlg.title("Copy Layout to Another Phone")
        dlg.configure(bg=PANEL)
        dlg.transient(self)
        dlg.grab_set()
        tk.Label(dlg, text=f"Manually copy '{os.path.basename(path)}' to:", bg=PANEL, fg=FG).pack(padx=14, pady=(12, 6))
        v_dst = tk.StringVar(value=others[0])
        ttk.Combobox(dlg, textvariable=v_dst, values=others, state="readonly", style="Dark.TCombobox", width=26).pack(padx=14, pady=4)

        def do_copy() -> None:
            dst_dir = self._lm_phone_dir(v_dst.get())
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
        if not messagebox.askyesno("Delete Layout", f"Delete '{os.path.basename(path)}' from {self._lm_phone_var.get()}?"):
            return
        try:
            os.remove(path)
            if self._lm_current_file == path:
                self._lm_current_file = None
            self._lm_refresh_phone_layouts()
        except Exception as exc:
            messagebox.showerror("Delete Failed", str(exc))

    # --- Layout Maker (free-form Ref SS style) ---
    def _lm_add_selected(self) -> None:
        t_type, t_ori, is_p = self.lm_tool.get().split(":")
        pedal = is_p == "1"
        if pedal:
            it = {"type": t_type, "orientation": t_ori, "text": "PEDAL", "x": 0.74, "y": 0.16, "width": 0.21, "height": 0.70, "pedal": True, "autoReset": True, "autoResetPos": -1.0, "axis": "rt", "reset": False, "xbox": ""}
        elif t_type == "slider" and t_ori == "both":
            it = {"type": t_type, "orientation": t_ori, "text": "", "x": 0.54, "y": 0.74, "width": 0.16, "height": 0.21, "pedal": False, "autoReset": True, "autoResetPos": 0.0, "axis": "", "reset": False, "xbox": ""}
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
                c.create_rectangle(x0 + 4, y0 + 4, x1 - 4, y1 - 4, fill="#0b1822", outline="#0e7490", width=2)
                tw = max(8, min(18, (x1 - x0) * 0.15))
                c.create_rectangle(cx - tw / 2, y0 + 18, cx + tw / 2, y1 - 22, fill="#0f4c5c", outline="")
                c.create_rectangle(cx - 26, y1 - 28, cx + 26, y1 - 20, fill="#06b6d4", outline="")
                a_tag = f" [{it.get('axis', '').upper()}]" if it.get("axis") else ""
                c.create_text(cx, y1 - 10, text=f"{it['text']}{a_tag} (0->100%)", fill="#e2e8f0", font=("Segoe UI", 8, "bold"))
            elif t == "slider" and it["orientation"] == "both":
                rad = min(x1 - x0, y1 - y0) * 0.45
                c.create_oval(cx - rad, cy - rad, cx + rad, cy + rad, fill="#0b1822", outline="#0e7490", width=2)
                c.create_oval(cx - rad * 0.34, cy - rad * 0.34, cx + rad * 0.34, cy + rad * 0.34, fill="#06b6d4", outline="")
                if it.get("axisX") or it.get("axisY"):
                    ax_t = (it.get("axisX") or "DEF").upper()
                    ay_t = (it.get("axisY") or "DEF").upper()
                    c.create_text(cx, y1 - 10, text=f"{ax_t}/{ay_t}", fill="#22d3ee", font=("Consolas", 8, "bold"))
            elif t == "toggle":
                c.create_rectangle(x0 + 2, y0 + 2, x1 - 2, y1 - 2, fill="#0b1822", outline="#0e7490", width=2)
                c.create_text(cx, y0 + 13, text=it["text"], fill="#e2e8f0", font=("Segoe UI", 9, "bold"))
                pw = min((x1 - x0) * 0.65, 52)
                ph = min((y1 - y0) * 0.34, 20)
                c.create_rectangle(cx - pw / 2, cy + 2 - ph / 2, cx + pw / 2, cy + 2 + ph / 2, fill="#06b6d4", outline="")
                c.create_oval(cx + pw / 2 - ph + 2, cy + 2 - ph / 2 + 2, cx + pw / 2 - 2, cy + 2 + ph / 2 - 2, fill="#05111a", outline="")
                if it.get("xbox"):
                    c.create_text(cx, y1 - 10, text=f"-> {it['xbox']}", fill="#22d3ee", font=("Consolas", 8, "bold"))
            else:
                c.create_rectangle(x0 + 2, y0 + 2, x1 - 2, y1 - 2, fill="#0b1822", outline="#0e7490", width=2)
                lbl = f"{it['text']}*" if (t == "button" and it.get("reset")) else it["text"]
                c.create_text(cx, cy - (5 if it.get("xbox") else 0), text=lbl, fill="#e2e8f0", font=("Segoe UI", 10, "bold"))
                if it.get("xbox"):
                    c.create_text(cx, y1 - 10, text=f"-> {it['xbox']}", fill="#22d3ee", font=("Consolas", 8, "bold"))
            # Dashed white bounding box + gear badge (Ref SS style)
            c.create_rectangle(x0, y0, x1, y1, outline="#ffffff", dash=(5, 4), width=1.5)
            c.create_oval(x0 + 4, y0 + 4, x0 + 24, y0 + 24, fill="#ffffff", outline="")
            c.create_text(x0 + 14, y0 + 14, text="⚙", fill="#0b1822", font=("Segoe UI", 9, "bold"))

    def _lm_press(self, event: tk.Event) -> None:
        w = max(1, self.lm_canvas.winfo_width())
        h = max(1, self.lm_canvas.winfo_height())
        self._lm_drag_item = None
        for it in reversed(self.lm_items):
            x0, y0 = it["x"] * w, it["y"] * h
            x1, y1 = (it["x"] + it["width"]) * w, (it["y"] + it["height"]) * h
            if x0 + 2 <= event.x <= x0 + 26 and y0 + 2 <= event.y <= y0 + 26:
                self._lm_edit_dialog(it)
                return
            if x0 <= event.x <= x1 and y0 <= event.y <= y1:
                self._lm_drag_item = it
                self._lm_drag_off = (event.x / w - it["x"], event.y / h - it["y"])
                return

    def _lm_canvas_right_click(self, event: tk.Event) -> None:
        w = max(1, self.lm_canvas.winfo_width())
        h = max(1, self.lm_canvas.winfo_height())
        for it in reversed(self.lm_items):
            x0, y0 = it["x"] * w, it["y"] * h
            x1, y1 = (it["x"] + it["width"]) * w, (it["y"] + it["height"]) * h
            if x0 <= event.x <= x1 and y0 <= event.y <= y1:
                self._lm_edit_dialog(it)
                return

    def _lm_drag(self, event: tk.Event) -> None:
        it = self._lm_drag_item
        if not it:
            return
        w = max(1, self.lm_canvas.winfo_width())
        h = max(1, self.lm_canvas.winfo_height())
        it["x"] = max(0.0, min(1.0 - it["width"], event.x / w - self._lm_drag_off[0]))
        it["y"] = max(0.0, min(1.0 - it["height"], event.y / h - self._lm_drag_off[1]))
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
        v_h = tk.IntVar(value=max(6, int(round(it["height"] * 100))))
        v_pedal = tk.BooleanVar(value=bool(it.get("pedal", False)))
        v_rst = tk.BooleanVar(value=bool(it.get("reset", False)))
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
        tk.Spinbox(dlg, from_=5, to=50, textvariable=v_w, bg=BG, fg=FG, width=8).grid(row=r, column=1, padx=12, pady=6, sticky="w")
        r += 1
        tk.Label(dlg, text="Height (%):", bg=PANEL, fg=FG).grid(row=r, column=0, padx=12, pady=6, sticky="w")
        tk.Spinbox(dlg, from_=6, to=90, textvariable=v_h, bg=BG, fg=FG, width=8).grid(row=r, column=1, padx=12, pady=6, sticky="w")
        r += 1

        if it["type"] == "slider":
            if it.get("orientation") == "both":
                tk.Label(dlg, text="Axis X (Left/Right):", bg=PANEL, fg="#22d3ee", font=("Segoe UI", 9, "bold")).grid(row=r, column=0, padx=12, pady=6, sticky="w")
                ax_x_cb = ttk.Combobox(dlg, textvariable=v_ax_x_lbl, values=[lbl for lbl, _k in AXIS_OPTIONS], state="readonly", style="Dark.TCombobox", width=26)
                ax_x_cb.grid(row=r, column=1, padx=12, pady=6, sticky="we")
                r += 1
                tk.Label(dlg, text="Axis Y (Up/Down):", bg=PANEL, fg="#22d3ee", font=("Segoe UI", 9, "bold")).grid(row=r, column=0, padx=12, pady=6, sticky="w")
                ax_y_cb = ttk.Combobox(dlg, textvariable=v_ax_y_lbl, values=[lbl for lbl, _k in AXIS_OPTIONS], state="readonly", style="Dark.TCombobox", width=26)
                ax_y_cb.grid(row=r, column=1, padx=12, pady=6, sticky="we")
                r += 1
                ax_prev = tk.Label(dlg, text=f"Selected: {cur_ax_x.upper() or 'DEF'} / {cur_ax_y.upper() or 'DEF'}", bg=PANEL, fg="#34d399", font=("Consolas", 9, "bold"))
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
                tk.Label(dlg, text="Axis Target:", bg=PANEL, fg="#22d3ee", font=("Segoe UI", 9, "bold")).grid(row=r, column=0, padx=12, pady=6, sticky="w")
                axis_cb = ttk.Combobox(dlg, textvariable=v_axis_lbl, values=[lbl for lbl, _k in AXIS_OPTIONS], state="readonly", style="Dark.TCombobox", width=26)
                axis_cb.grid(row=r, column=1, padx=12, pady=6, sticky="we")
                r += 1
                tk.Checkbutton(dlg, text="Pedal mode (0->100%, springs back to 0 on release)", variable=v_pedal, bg=PANEL, fg=FG, selectcolor=BG, activebackground=PANEL, activeforeground=FG).grid(row=r, column=0, columnspan=2, padx=12, pady=4, sticky="w")
                r += 1

        if it["type"] in ("button", "toggle"):
            tk.Label(dlg, text="Xbox 360 Button:", bg=PANEL, fg="#22d3ee", font=("Segoe UI", 9, "bold")).grid(row=r, column=0, padx=12, pady=6, sticky="w")
            xbox_cb = ttk.Combobox(dlg, textvariable=v_xbox_lbl, values=[lbl for lbl, _k in XBOX_BTN_OPTIONS], state="readonly", style="Dark.TCombobox", width=26)
            xbox_cb.grid(row=r, column=1, padx=12, pady=6, sticky="we")
            r += 1

            def on_xbox_pick(_e=None) -> None:
                chosen = XBOX_KEY_BY_LABEL.get(v_xbox_lbl.get(), "")
                it["xbox"] = chosen
                lbl_preview.config(text=f"Selected: {chosen or 'Default (by order)'}")
                self._draw_layout_canvas()

            xbox_cb.bind("<<ComboboxSelected>>", on_xbox_pick)
            lbl_preview = tk.Label(dlg, text=f"Selected: {cur_xbox_key or 'Default (by order)'}", bg=PANEL, fg="#34d399", font=("Consolas", 9, "bold"))
            lbl_preview.grid(row=r, column=0, columnspan=2, padx=12, pady=(0, 4), sticky="w")
            r += 1

        if it["type"] == "button":
            tk.Checkbutton(dlg, text="Reset / Re-center gyro button", variable=v_rst, bg=PANEL, fg=FG, selectcolor=BG, activebackground=PANEL, activeforeground=FG).grid(row=r, column=0, columnspan=2, padx=12, pady=4, sticky="w")
            r += 1

        def apply() -> None:
            it["text"] = v_txt.get().strip()
            it["width"] = max(0.05, min(0.50, v_w.get() / 100.0))
            it["height"] = max(0.06, min(0.90, v_h.get() / 100.0))
            if it["x"] + it["width"] > 1.0:
                it["x"] = 1.0 - it["width"]
            if it["y"] + it["height"] > 1.0:
                it["y"] = 1.0 - it["height"]
            it["pedal"] = bool(v_pedal.get())
            it["reset"] = bool(v_rst.get())
            it["xbox"] = XBOX_KEY_BY_LABEL.get(v_xbox_lbl.get(), "")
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
        path = filedialog.askopenfilename(initialdir=self._lm_phone_dir(), filetypes=[("JSON Layout", "*.json")])
        if not path:
            return
        self._lm_load_from_path(path)

    def _lm_export_xml(self) -> None:
        path = filedialog.asksaveasfilename(defaultextension=".xml", filetypes=[("XML Layout", "*.xml")], initialfile="fastroller_layout.xml")
        if not path:
            return
        name = xml_escape(self.lm_name.get().strip() or "Custom Layout")
        lines = [
            f'<layout title="{name}" description="Custom {self.lm_mode.get()}" mode="{self.lm_mode.get()}" steering="{self.lm_steering.get()}" width="1" height="1">'
        ]
        for it in self.lm_items:
            t = it["type"]
            if t == "button":
                rst = ' reset="true"' if it.get("reset") else ""
                lines.append(f'  <button x="{it["x"]}" y="{it["y"]}" width="{it["width"]}" height="{it["height"]}"{rst}>{xml_escape(it["text"])}</button>')
            elif t == "toggle":
                lines.append(f'  <toggle x="{it["x"]}" y="{it["y"]}" width="{it["width"]}" height="{it["height"]}">{xml_escape(it["text"])}</toggle>')
            else:
                p_attr = ' pedal="true"' if it.get("pedal") else ""
                lines.append(f'  <{t} x="{it["x"]}" y="{it["y"]}" width="{it["width"]}" height="{it["height"]}" type="{it["orientation"]}"{p_attr} />')
        lines.append("</layout>")
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        messagebox.showinfo("Exported", f"Exported XML layout to:\n{path}")

    def _on_close(self) -> None:
        self._save_settings()
        self._closing = True
        self.stop_event.set()
        self.destroy()


if __name__ == "__main__":
    app = FastrollerGUI()
    app.mainloop()
