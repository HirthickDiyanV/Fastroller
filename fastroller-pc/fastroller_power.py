"""Authenticated Windows power controls over local Wi-Fi or USB."""
import ctypes
import hmac
import os
from pathlib import Path
import re
import secrets
import subprocess
import threading
import time
import tkinter as tk
from tkinter import messagebox

import community_client as cc
import fastroller_qr as qr

ACTIONS = {"pair", "lock", "sleep", "hibernate", "restart", "shutdown", "cancel",
           "timer15", "timer30", "timer60"}


def execute(action):
    if action == "lock":
        return bool(ctypes.windll.user32.LockWorkStation())
    if action in ("sleep", "hibernate"):
        return bool(ctypes.windll.powrprof.SetSuspendState(int(action == "hibernate"), 0, 0))
    if action in ("restart", "shutdown"):
        # A nonzero shutdown.exe timeout implicitly forces apps closed.
        cmd = os.path.join(os.environ["SystemRoot"], "System32", "shutdown.exe")
        return subprocess.run([cmd, "/r" if action == "restart" else "/s", "/t", "0"],
                              creationflags=subprocess.CREATE_NO_WINDOW).returncode == 0
    return False


class PowerControls:
    def __init__(self, app):
        self.app = app
        self.path = Path(os.environ["LOCALAPPDATA"]) / "Fastroller" / "remote-device.bin"
        self.key = ""
        self.trusted = False
        try:
            self.key = cc._dpapi_decrypt(self.path.read_bytes()).decode("ascii")
            self.trusted = bool(re.fullmatch("[a-f0-9]{32}", self.key))
        except (OSError, ValueError):
            pass
        self.enabled = False
        self.approving = False
        self.seen = {}
        self.timer = self.dialog = None
        self.generation = 0
        self.status = tk.StringVar(value="Off")
        self.power_status = tk.StringVar(value="")
        self.label = tk.StringVar(value="PC power controls")
        self.lock = threading.RLock()

    def show(self):
        if self.dialog and self.dialog.winfo_exists():
            self.dialog.lift()
            return
        BG, FG, PANEL, MUTED, ACCENT = self.app._power_colors()
        w = self.dialog = tk.Toplevel(self.app, bg=BG)
        w.title("PC power controls")
        w.resizable(False, False)
        def label(**kw):
            tk.Label(w, bg=BG, justify="left", wraplength=420, **kw).pack(anchor="w", padx=18, pady=4)
        def button(text, fn):
            tk.Button(w, text=text, command=fn, bg=PANEL, fg=FG, relief="flat",
                      padx=12, pady=6).pack(fill="x", padx=18, pady=3)
        label(text="PC power controls", fg=FG, font=("Segoe UI", 15, "bold"))
        label(textvariable=self.status, fg=ACCENT)
        label(text="Pair from the power menu on your phone over USB or the same Wi-Fi.", fg=MUTED)
        button("Enable PC power controls", self.enable)
        self.canvas = tk.Canvas(w, height=1, width=410, bg=BG, highlightthickness=0)
        self.canvas.pack(padx=16)
        self.info = tk.StringVar()
        label(textvariable=self.info,fg=FG)
        label(textvariable=self.power_status,fg=ACCENT)
        button("Cancel power timer", self.cancel)
        button("Turn off", self.disable)
        button("Forget phone", self.forget)
        self.draw()

    def enable(self):
        self.disable()
        self.enabled = True
        self.label.set("PC power controls (On)")
        self.status.set("Local power enabled")
        if not self.trusted:
            self.key = secrets.token_hex(16)
            self.expiry = time.monotonic() + 120
            self.app.after(120000, self.expire, self.generation)
        slot = self.app.players[self.app.active_slot_id]
        self.usb = slot.conn_mode == "usb"
        if self.usb and self.app.adb_path:
            args = [self.app.adb_path]
            serial = slot.active_serial or slot.serial
            if serial and serial != "auto":
                args += ["-s", serial]
            try:
                subprocess.Popen(args + ["reverse", "tcp:3146", "tcp:3146"],
                                 creationflags=subprocess.CREATE_NO_WINDOW)
            except OSError:
                self.status.set("Could not set up USB. Check ADB or use Wi-Fi.")
        self.draw()

    def disable(self):
        self.generation += 1
        self.enabled = False
        self.cancel()
        self.status.set("Off")
        self.label.set("PC power controls")
        self.draw()

    def draw(self):
        if not self.dialog or not self.dialog.winfo_exists():
            return
        c = self.canvas
        c.delete("all")
        c.configure(height=1)
        ip = "127.0.0.1" if self.enabled and self.usb else qr.get_local_lan_ip()
        if not self.enabled or self.trusted:
            self.info.set(("Trusted phone saved  |  " if self.trusted else "") + "PC address  " + ip)
            return
        matrix = qr.encode_qr("fastroller://power?host=" + ip + "#" + self.key)
        n = len(matrix)
        c.configure(height=4*(n+8))
        c.create_rectangle(189-2*n,0,221+2*n,4*(n+8),fill="white",outline="")
        for y,row in enumerate(matrix):
            for x,on in enumerate(row):
                if on:
                    a,b = 205-2*n+4*x,16+4*y
                    c.create_rectangle(a,b,a+4,b+4,fill="black",outline="")
        self.info.set("Scan privately within 2 minutes or enter on phone\n"+self.key+"\nPC address  "+ip)

    def expire(self, gen):
        if gen == self.generation and not self.trusted:
            self.disable()
            self.status.set("Pairing expired. Enable again for a new code.")

    def approve(self, gen, match):
        if gen != self.generation or not self.enabled:
            return False
        if self.trusted:
            return True
        if time.monotonic() >= self.expiry:
            return False
        with self.lock:
            if self.approving:
                return False
            self.approving = True
        try:
            ok = messagebox.askyesno("Trust this phone?", "Check that the phone shows "+match+
                                     ".\nRemember this phone and allow the enabled controls?",
                                     parent=self.app, default="no")
        finally:
            self.approving = False
        if gen != self.generation or not ok or time.monotonic() >= self.expiry:
            return False
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_bytes(cc._dpapi_encrypt(self.key.encode()))
        self.trusted=True
        self.draw()
        return True

    def forget(self):
        self.disable()
        self.path.unlink(missing_ok=True)
        self.trusted=False
        self.key=""
        self.draw()

    def cancel(self):
        if self.timer:
            self.timer.cancel()
            self.timer=None
        self.power_status.set("")

    def power(self, action):
        if not self.enabled or action not in ACTIONS:
            return "Power controls disabled on PC"
        if action=="pair":
            return "Local power ready"
        self.cancel()
        if action=="cancel":
            return "Timer cancelled"
        delay = int(action[5:])*60 if action.startswith("timer") else 10
        target = "shutdown" if action.startswith("timer") else action
        def fire():
            with self.lock:
                if self.timer is not timer or not self.enabled:
                    return
                self.timer=None
            try:
                result = "Power request sent" if execute(target) else "Windows declined "+target
            except OSError:
                result = "Power command failed"
            self.app.after(0,self.report,result)
        timer=self.timer=threading.Timer(delay,fire)
        timer.daemon=True
        timer.start()
        msg=target.capitalize()+" scheduled in "+str(delay)+" seconds"
        self.power_status.set(msg)
        return msg

    def report(self,msg):
        self.power_status.set(msg)

    def local_power(self, line):
        # A fresh authenticated request, independent of the unauthenticated QR endpoint.
        if not self.enabled:
            return "Off"
        gen=self.generation
        parts=line.split(":")
        if len(parts)!=4:
            return "Invalid"
        stamp,nonce,action,mac=parts
        if not re.fullmatch(r"\d{10}",stamp) or not re.fullmatch("[0-9a-f]{32}",nonce):
            return "Invalid"
        if abs(time.time()-int(stamp))>30 or action not in ACTIONS:
            return "Check clock or action"
        key=self.key.encode()
        expected=hmac.digest(key,("power-v1:"+line.rsplit(":",1)[0]).encode(),"sha256").hex()
        if not hmac.compare_digest(expected,mac):
            return "Pair again"
        with self.lock:
            self.seen={k:t for k,t in self.seen.items() if t>time.monotonic()-70}
            if nonce in self.seen:
                return "Expired"
            self.seen[nonce]=time.monotonic()
        if not self.approve(gen,nonce[-6:]) or gen!=self.generation:
            return "Declined"
        event=threading.Event()
        result=["Expired"]
        def apply():
            if gen==self.generation and abs(time.time()-int(stamp))<=30:
                result[0]=self.power(action)
            event.set()
        self.app.after(0,apply)
        event.wait(3)
        return result[0]+":"+hmac.digest(key,(nonce+":"+result[0]).encode(),"sha256").hex()
