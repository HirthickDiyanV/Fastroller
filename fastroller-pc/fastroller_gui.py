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


class FastrollerGUI(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Fastroller PC — Low-Latency Controller & Layout Maker")
        self.geometry("980x680")
        self.minsize(880, 620)
        self.configure(bg=BG)

        self.adb_path = fp.find_adb(None)
        self.live_cfg = fp.LiveConfig()
        self.stop_event = threading.Event()
        self._closing = False
        self.worker_thread: Optional[threading.Thread] = None
        self.connected = False

        # Thread-safe snapshot for visualizer
        self._state_lock = threading.Lock()
        self._last_mode = "Idle"
        self._last_hz = 0.0
        self._last_axes: List[float] = [0.0, 0.0, 0.0, 0.0, 0.0, 0.0]
        self._last_btns: List[bool] = [False] * 12
        self._last_has_gyro = False
        self._status_text = "Disconnected"
        self._status_color = MUTED

        # Layout maker state
        self.lm_grid_x = tk.IntVar(value=6)
        self.lm_grid_y = tk.IntVar(value=4)
        self.lm_name = tk.StringVar(value="Gyro Wheel")
        self.lm_mode = tk.StringVar(value="joystick")
        self.lm_steering = tk.StringVar(value="gyro")
        self.lm_landscape = tk.BooleanVar(value=True)
        self.lm_tool = tk.StringVar(value="button:both")
        self.lm_items: List[Dict] = [
            {"type": "slider", "orientation": "y", "text": "BRAKE", "x": 0.01, "y": 0.14, "width": 0.24, "height": 0.72, "pedal": True, "reset": False},
            {"type": "slider", "orientation": "y", "text": "GAS", "x": 0.75, "y": 0.14, "width": 0.24, "height": 0.72, "pedal": True, "reset": False},
            {"type": "button", "orientation": "both", "text": "Guide", "x": 0.42, "y": 0.03, "width": 0.15, "height": 0.10, "pedal": False, "reset": False},
            {"type": "button", "orientation": "both", "text": "Back", "x": 0.36, "y": 0.15, "width": 0.13, "height": 0.10, "pedal": False, "reset": False},
            {"type": "button", "orientation": "both", "text": "Start", "x": 0.51, "y": 0.15, "width": 0.13, "height": 0.10, "pedal": False, "reset": False},
            {"type": "button", "orientation": "both", "text": "X", "x": 0.40, "y": 0.43, "width": 0.11, "height": 0.18, "pedal": False, "reset": False},
            {"type": "button", "orientation": "both", "text": "Y", "x": 0.52, "y": 0.40, "width": 0.11, "height": 0.18, "pedal": False, "reset": False},
            {"type": "button", "orientation": "both", "text": "B", "x": 0.40, "y": 0.63, "width": 0.11, "height": 0.18, "pedal": False, "reset": False},
            {"type": "button", "orientation": "both", "text": "A", "x": 0.52, "y": 0.77, "width": 0.11, "height": 0.18, "pedal": False, "reset": False},
            {"type": "toggle", "orientation": "both", "text": "STEER", "x": 0.36, "y": 0.83, "width": 0.14, "height": 0.15, "pedal": False, "reset": False},
            {"type": "slider", "orientation": "both", "text": "", "x": 0.64, "y": 0.72, "width": 0.10, "height": 0.22, "pedal": False, "reset": False},
        ]
        self._lm_drag_item: Optional[Dict] = None
        self._lm_drag_off = (0.0, 0.0)

        self._configure_styles()
        self._build_ui()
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

        self.conn_mode = tk.StringVar(value="usb")
        mode_row = tk.Frame(conn_card, bg=PANEL)
        mode_row.pack(fill="x", pady=2)
        tk.Radiobutton(mode_row, text="USB (ADB - lowest lag)", variable=self.conn_mode, value="usb", bg=PANEL, fg=FG, selectcolor=BG, activebackground=PANEL, activeforeground=FG).pack(side="left", padx=(0, 14))
        tk.Radiobutton(mode_row, text="Wi-Fi IP", variable=self.conn_mode, value="wifi", bg=PANEL, fg=FG, selectcolor=BG, activebackground=PANEL, activeforeground=FG).pack(side="left")

        ip_row = tk.Frame(conn_card, bg=PANEL)
        ip_row.pack(fill="x", pady=6)
        tk.Label(ip_row, text="Phone IP:", bg=PANEL, fg=MUTED).pack(side="left")
        self.entry_ip = tk.Entry(ip_row, bg=BG, fg=FG, insertbackground=FG, relief="flat", width=18, font=("Consolas", 10))
        self.entry_ip.insert(0, "192.168.1.")
        self.entry_ip.pack(side="left", padx=(6, 12), ipady=3)
        tk.Label(ip_row, text="Port:", bg=PANEL, fg=MUTED).pack(side="left")
        self.entry_port = tk.Entry(ip_row, bg=BG, fg=FG, insertbackground=FG, relief="flat", width=6, font=("Consolas", 10))
        self.entry_port.insert(0, "3141")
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

        self.var_steer = tk.StringVar(value="accel")
        srow = tk.Frame(steer_card, bg=PANEL)
        srow.pack(fill="x", pady=(0, 6))
        tk.Radiobutton(srow, text="Tilt (Accelerometer)", variable=self.var_steer, value="accel", command=self._sync_cfg, bg=PANEL, fg=FG, selectcolor=BG, activebackground=PANEL, activeforeground=FG).pack(side="left", padx=(0, 12))
        tk.Radiobutton(srow, text="Gyro Steering (Wheel)", variable=self.var_steer, value="gyro", command=self._sync_cfg, bg=PANEL, fg=FG, selectcolor=BG, activebackground=PANEL, activeforeground=FG).pack(side="left")

        self.var_angle = tk.DoubleVar(value=120.0)
        self._add_slider(steer_card, "Tilt / Gyro Angle (°)", self.var_angle, 30, 180, 1)

        self.var_deadzone = tk.DoubleVar(value=0.02)
        self._add_slider(steer_card, "Deadzone", self.var_deadzone, 0.0, 0.25, 0.01)

        self.var_gamma = tk.DoubleVar(value=0.0)
        self._add_slider(steer_card, "Response Gamma", self.var_gamma, -80, 80, 1)

        self.var_inv_x = tk.BooleanVar(value=False)
        self.var_inv_y = tk.BooleanVar(value=False)
        self.var_swap = tk.BooleanVar(value=False)
        chk_row = tk.Frame(steer_card, bg=PANEL)
        chk_row.pack(fill="x", pady=(8, 0))
        tk.Checkbutton(chk_row, text="Invert X", variable=self.var_inv_x, command=self._sync_cfg, bg=PANEL, fg=FG, selectcolor=BG, activebackground=PANEL, activeforeground=FG).pack(side="left", padx=(0, 12))
        tk.Checkbutton(chk_row, text="Invert Y", variable=self.var_inv_y, command=self._sync_cfg, bg=PANEL, fg=FG, selectcolor=BG, activebackground=PANEL, activeforeground=FG).pack(side="left", padx=(0, 12))
        tk.Checkbutton(chk_row, text="Swap Sticks", variable=self.var_swap, command=self._sync_cfg, bg=PANEL, fg=FG, selectcolor=BG, activebackground=PANEL, activeforeground=FG).pack(side="left")

        # Right column: Telemetry + Live Xbox 360 Visualizer
        right = tk.Frame(parent, bg=BG, padx=6, pady=8)
        right.grid(row=0, column=1, sticky="nsew")

        stats_card = tk.Frame(right, bg=PANEL, highlightbackground=BORDER, highlightthickness=1, padx=14, pady=10)
        stats_card.pack(fill="x", pady=(0, 10))
        self.lbl_mode = tk.Label(stats_card, text="Mode: Idle", bg=PANEL, fg=FG, font=("Segoe UI", 10, "bold"))
        self.lbl_mode.pack(side="left")
        self.lbl_gyro_badge = tk.Label(stats_card, text="GYRO: --", bg=BG, fg=MUTED, font=("Consolas", 9, "bold"), padx=8, pady=2)
        self.lbl_gyro_badge.pack(side="left", padx=12)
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
        tk.Entry(bar, textvariable=self.lm_name, bg=BG, fg=FG, insertbackground=FG, relief="flat", width=16).pack(side="left", padx=(4, 10), ipady=3)

        tk.Label(bar, text="Mode:", bg=PANEL, fg=MUTED).pack(side="left")
        tk.OptionMenu(bar, self.lm_mode, "joystick", "mouse", "trackpad", "touch", "slideshow").pack(side="left", padx=(4, 10))

        tk.Label(bar, text="Steering:", bg=PANEL, fg=MUTED).pack(side="left")
        tk.OptionMenu(bar, self.lm_steering, "gyro", "accel").pack(side="left", padx=(4, 10))

        tk.Checkbutton(bar, text="Landscape", variable=self.lm_landscape, bg=PANEL, fg=FG, selectcolor=BG, activebackground=PANEL, activeforeground=FG, command=self._draw_layout_canvas).pack(side="left", padx=6)

        tk.Label(bar, text="Grid:", bg=PANEL, fg=MUTED).pack(side="left", padx=(6, 2))
        tk.Spinbox(bar, from_=2, to=10, width=3, textvariable=self.lm_grid_x, bg=BG, fg=FG, command=self._draw_layout_canvas).pack(side="left")
        tk.Label(bar, text="x", bg=PANEL, fg=MUTED).pack(side="left", padx=2)
        tk.Spinbox(bar, from_=2, to=10, width=3, textvariable=self.lm_grid_y, bg=BG, fg=FG, command=self._draw_layout_canvas).pack(side="left")

        palette = tk.Frame(parent, bg=PANEL, padx=12, pady=6)
        palette.pack(fill="x", padx=6, pady=(0, 6))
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
                padx=10, pady=5, cursor="hand2",
            ).pack(side="left", padx=3)

        tk.Button(palette, text="Add", bg=TEAL, fg=FG, relief="flat", padx=12, pady=5, command=self._lm_add_selected).pack(side="left", padx=8)
        tk.Button(palette, text="Save JSON", bg=GREEN, fg=FG, relief="flat", padx=12, pady=5, command=self._lm_save_json).pack(side="right", padx=3)
        tk.Button(palette, text="Export XML", bg=ACCENT, fg=FG, relief="flat", padx=12, pady=5, command=self._lm_export_xml).pack(side="right", padx=3)
        tk.Button(palette, text="Load JSON", bg=BORDER, fg=FG, relief="flat", padx=12, pady=5, command=self._lm_load_json).pack(side="right", padx=3)
        tk.Button(palette, text="Clear", bg=RED, fg=FG, relief="flat", padx=10, pady=5, command=self._lm_clear).pack(side="right", padx=3)

        self.lm_canvas = tk.Canvas(parent, bg="#06161d", highlightthickness=1, highlightbackground=BORDER)
        self.lm_canvas.pack(fill="both", expand=True, padx=6, pady=(0, 6))
        self.lm_canvas.bind("<Configure>", lambda _e: self._draw_layout_canvas())
        self.lm_canvas.bind("<Button-1>", self._lm_press)
        self.lm_canvas.bind("<B1-Motion>", self._lm_drag)
        self.lm_canvas.bind("<ButtonRelease-1>", self._lm_release)

        tk.Label(parent, text="Drag any control freely to reposition. Click its gear icon to edit label, Pedal 0-100% spring-return, size, Reset flag, or delete.", bg=BG, fg=MUTED, font=("Segoe UI", 9)).pack(anchor="w", padx=10, pady=(0, 4))
        self.lm_tool.set("button:both:0")
        self._draw_layout_canvas()

    def _sync_cfg(self) -> None:
        self.live_cfg.steering_mode = self.var_steer.get()
        if self.live_cfg.steering_mode == "gyro":
            self.live_cfg.rot_angle = float(self.var_angle.get())
        else:
            self.live_cfg.tilt_angle = float(self.var_angle.get())
        self.live_cfg.deadzone = float(self.var_deadzone.get())
        self.live_cfg.gamma = float(self.var_gamma.get())
        self.live_cfg.invert_x = self.var_inv_x.get()
        self.live_cfg.invert_y = self.var_inv_y.get()
        self.live_cfg.swap_sticks = self.var_swap.get()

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
                    ax = list(frame.axes[:6])
                    while len(ax) < 6:
                        ax.append(0.0)
                    # Reflect true 0..1 pedal values in the LT/RT visualizer bars
                    if len(frame.pedals) >= 2:
                        ax[4] = frame.pedals[0] * 2.0 - 1.0
                        ax[5] = frame.pedals[1] * 2.0 - 1.0
                    elif len(frame.pedals) == 1:
                        ax[4] = -1.0
                        ax[5] = frame.pedals[0] * 2.0 - 1.0
                    self._last_axes = ax
                    bt = list(frame.buttons[:12])
                    while len(bt) < 12:
                        bt.append(False)
                    self._last_btns = bt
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
            adb_txt = self._adb_status_text
            adb_col = self._adb_status_color

        self.lbl_status_pill.config(text=st, fg=sc)
        self.lbl_adb.config(text=adb_txt, fg=adb_col)
        self.lbl_mode.config(text=f"Mode: {mode}")
        self.lbl_gyro_badge.config(text="GYRO: READY" if has_gyro else "GYRO: --", fg="#34d399" if has_gyro else MUTED)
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

        # Buttons strip
        labels = ["A", "B", "X", "Y", "LB", "RB", "BK", "ST", "L3", "R3"]
        colors = ["#22c55e", "#ef4444", "#3b82f6", "#eab308", "#94a3b8", "#94a3b8", "#94a3b8", "#94a3b8", "#a855f7", "#a855f7"]
        bw = 36
        gap = 8
        total_w = len(labels) * bw + (len(labels) - 1) * gap
        sx = (w - total_w) // 2
        sy = h - 54
        for i, lbl in enumerate(labels):
            active = i < len(btns) and btns[i]
            x0 = sx + i * (bw + gap)
            c.create_oval(x0, sy, x0 + bw, sy + bw, fill=colors[i] if active else "#1e293b", outline=colors[i] if active else "#475569", width=2)
            c.create_text(x0 + bw / 2, sy + bw / 2, text=lbl, fill="#0f172a" if active else MUTED, font=("Segoe UI", 9, "bold"))

    def _draw_stick(self, c: tk.Canvas, cx: int, cy: int, r: int, vx: float, vy: float, label: str) -> None:
        c.create_oval(cx - r, cy - r, cx + r, cy + r, fill="#111827", outline="#475569", width=2)
        c.create_line(cx - r, cy, cx + r, cy, fill="#1f2937")
        c.create_line(cx, cy - r, cx, cy + r, fill="#1f2937")
        dx = max(-r + 12, min(r - 12, vx * (r - 12)))
        dy = max(-r + 12, min(r - 12, vy * (r - 12)))
        c.create_oval(cx + dx - 12, cy + dy - 12, cx + dx + 12, cy + dy + 12, fill="#3b82f6", outline="#93c5fd", width=2)
        c.create_text(cx, cy + r + 18, text=f"{label}  ({vx:+.2f}, {vy:+.2f})", fill=MUTED, font=("Consolas", 8))

    def _draw_bar(self, c: tk.Canvas, x: int, y: int, w: int, h: int, val: float, label: str, color: str) -> None:
        c.create_rectangle(x, y, x + w, y + h, fill="#111827", outline="#475569")
        c.create_rectangle(x, y, x + int(w * val), y + h, fill=color, outline="")
        c.create_text(x + w / 2, y - 10, text=f"{label}: {int(val * 100)}%", fill=MUTED, font=("Consolas", 8))

    # --- Layout Maker (free-form Ref SS style) ---
    def _lm_add_selected(self) -> None:
        t_type, t_ori, is_p = self.lm_tool.get().split(":")
        pedal = is_p == "1"
        if pedal:
            it = {"type": t_type, "orientation": t_ori, "text": "PEDAL", "x": 0.74, "y": 0.16, "width": 0.22, "height": 0.68, "pedal": True, "reset": False}
        elif t_type == "slider" and t_ori == "both":
            it = {"type": t_type, "orientation": t_ori, "text": "", "x": 0.60, "y": 0.65, "width": 0.11, "height": 0.24, "pedal": False, "reset": False}
        elif t_type == "toggle":
            it = {"type": t_type, "orientation": t_ori, "text": "STEER", "x": 0.38, "y": 0.80, "width": 0.14, "height": 0.15, "pedal": False, "reset": False}
        else:
            it = {"type": t_type, "orientation": t_ori, "text": str(len(self.lm_items) + 1), "x": 0.44, "y": 0.42, "width": 0.12, "height": 0.16, "pedal": False, "reset": False}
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
                c.create_text(cx, y1 - 10, text=f"{it['text']} (0->100%)", fill="#e2e8f0", font=("Segoe UI", 8, "bold"))
            elif t == "slider" and it["orientation"] == "both":
                rad = min(x1 - x0, y1 - y0) * 0.45
                c.create_oval(cx - rad, cy - rad, cx + rad, cy + rad, fill="#0b1822", outline="#0e7490", width=2)
                c.create_oval(cx - rad * 0.34, cy - rad * 0.34, cx + rad * 0.34, cy + rad * 0.34, fill="#06b6d4", outline="")
            elif t == "toggle":
                c.create_rectangle(x0 + 2, y0 + 2, x1 - 2, y1 - 2, fill="#0b1822", outline="#0e7490", width=2)
                c.create_text(cx, y0 + 14, text=it["text"], fill="#e2e8f0", font=("Segoe UI", 9, "bold"))
                pw = min((x1 - x0) * 0.65, 56)
                ph = min((y1 - y0) * 0.42, 24)
                c.create_rectangle(cx - pw / 2, cy + 6 - ph / 2, cx + pw / 2, cy + 6 + ph / 2, fill="#06b6d4", outline="")
                c.create_oval(cx + pw / 2 - ph + 2, cy + 6 - ph / 2 + 2, cx + pw / 2 - 2, cy + 6 + ph / 2 - 2, fill="#05111a", outline="")
            else:
                c.create_rectangle(x0 + 2, y0 + 2, x1 - 2, y1 - 2, fill="#0b1822", outline="#0e7490", width=2)
                lbl = f"{it['text']}*" if (t == "button" and it.get("reset")) else it["text"]
                c.create_text(cx, cy, text=lbl, fill="#e2e8f0", font=("Segoe UI", 10, "bold"))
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

        tk.Label(dlg, text="Label:", bg=PANEL, fg=FG).grid(row=0, column=0, padx=10, pady=6, sticky="w")
        tk.Entry(dlg, textvariable=v_txt, bg=BG, fg=FG, insertbackground=FG).grid(row=0, column=1, padx=10, pady=6)
        tk.Label(dlg, text="Width (%):", bg=PANEL, fg=FG).grid(row=1, column=0, padx=10, pady=6, sticky="w")
        tk.Spinbox(dlg, from_=5, to=50, textvariable=v_w, bg=BG, fg=FG, width=6).grid(row=1, column=1, padx=10, pady=6, sticky="w")
        tk.Label(dlg, text="Height (%):", bg=PANEL, fg=FG).grid(row=2, column=0, padx=10, pady=6, sticky="w")
        tk.Spinbox(dlg, from_=6, to=90, textvariable=v_h, bg=BG, fg=FG, width=6).grid(row=2, column=1, padx=10, pady=6, sticky="w")
        if it["type"] == "slider":
            tk.Checkbutton(dlg, text="Pedal mode (0->100%, springs back to 0 on release)", variable=v_pedal, bg=PANEL, fg=FG, selectcolor=BG, activebackground=PANEL).grid(row=3, column=0, columnspan=2, padx=10, pady=4, sticky="w")
        if it["type"] == "button":
            tk.Checkbutton(dlg, text="Reset / Re-center gyro button", variable=v_rst, bg=PANEL, fg=FG, selectcolor=BG, activebackground=PANEL).grid(row=3, column=0, columnspan=2, padx=10, pady=4, sticky="w")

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
            self._draw_layout_canvas()
            dlg.destroy()

        def delete() -> None:
            self.lm_items.remove(it)
            self._draw_layout_canvas()
            dlg.destroy()

        btns = tk.Frame(dlg, bg=PANEL)
        btns.grid(row=4, column=0, columnspan=2, pady=10)
        tk.Button(btns, text="Apply", bg=GREEN, fg=FG, relief="flat", padx=12, command=apply).pack(side="left", padx=4)
        tk.Button(btns, text="Delete", bg=RED, fg=FG, relief="flat", padx=12, command=delete).pack(side="left", padx=4)
        tk.Button(btns, text="Cancel", bg=BORDER, fg=FG, relief="flat", padx=12, command=dlg.destroy).pack(side="left", padx=4)

    def _lm_clear(self) -> None:
        self.lm_items.clear()
        self._draw_layout_canvas()

    def _lm_save_json(self) -> None:
        path = filedialog.asksaveasfilename(defaultextension=".json", filetypes=[("JSON Layout", "*.json")], initialfile="fastroller_racing.json")
        if not path:
            return
        horiz = bool(self.lm_landscape.get())
        payload = {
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
                    "reset": bool(it.get("reset", False)),
                }
                for it in self.lm_items
            ],
        }
        with open(path, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2)
        messagebox.showinfo("Saved", f"Saved JSON layout to:\n{path}")

    def _lm_load_json(self) -> None:
        path = filedialog.askopenfilename(filetypes=[("JSON Layout", "*.json")])
        if not path:
            return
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
                "reset": bool(o.get("reset", False)),
            })
        self._draw_layout_canvas()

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
        self._closing = True
        self.stop_event.set()
        self.destroy()


if __name__ == "__main__":
    app = FastrollerGUI()
    app.mainloop()
