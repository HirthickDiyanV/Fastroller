"""Opt-in WebRTC transport and authenticated, allowlisted Windows power actions."""
import ctypes
import hmac
import json
import os
from pathlib import Path
import re
import secrets
import socket
import subprocess
import sys
import tempfile
import threading
import time
import tkinter as tk
from tkinter import messagebox

import community_client as cc
import fastroller_qr as qr

PORTS = (3141, 3145, 3147)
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


class Remote:
    def __init__(self, app):
        self.app = app
        self.listeners = []
        self.path = Path(os.environ["LOCALAPPDATA"]) / "Fastroller" / "remote-device.bin"
        self.key = ""
        self.trusted = False
        try:
            self.key = cc._dpapi_decrypt(self.path.read_bytes()).decode("ascii")
            self.trusted = bool(re.fullmatch("[a-f0-9]{32}", self.key))
        except (OSError, ValueError):
            pass
        self.enabled = self.online = self.connected = False
        self.approving = False
        self.permissions = set()
        self.ports, self.links, self.seen = {}, {}, {}
        self.timer = self.bridge = self.dialog = None
        self.generation = 0
        self.status = tk.StringVar(value="Off")
        self.power_status = tk.StringVar(value="")
        self.label = tk.StringVar(value="Remote Connect")
        self.lock = threading.RLock()

    def show(self):
        if self.dialog and self.dialog.winfo_exists():
            self.dialog.lift()
            return
        BG, FG, PANEL, MUTED, ACCENT = self.app._remote_colors()
        w = self.dialog = tk.Toplevel(self.app, bg=BG)
        w.title("Remote Connect (Beta) & PC power")
        w.resizable(False, False)
        def label(**kw):
            tk.Label(w, bg=BG, justify="left", wraplength=420, **kw).pack(anchor="w", padx=18, pady=4)
        def button(text, fn):
            tk.Button(w, text=text, command=fn, bg=PANEL, fg=FG, relief="flat",
                      padx=12, pady=6).pack(fill="x", padx=18, pady=3)
        label(text="Remote Connect", fg=FG, font=("Segoe UI", 15, "bold"))
        label(textvariable=self.status, fg=ACCENT)
        label(text="Beta uses Edge, IoT Bhai public MQTT and Google STUN. "
                   "Services see IP addresses and timing. Pairing messages are encrypted. "
                   "No built-in relay. Some networks may block connections.", fg=MUTED)
        options = {}
        for identifier, title in [(3141,"Controller / mouse / slides"), (3145,"Microphone"),
                                  (3147,"Camera & Photo"), ("power","PC power controls")]:
            var = options[identifier] = tk.BooleanVar(value=identifier in self.permissions if self.enabled else identifier == 3141)
            tk.Checkbutton(w,text=title,variable=var,bg=BG,fg=FG,selectcolor=PANEL,
                           activebackground=BG,activeforeground=FG).pack(anchor="w",padx=16)
        def start(online):
            allowed = {k for k,v in options.items() if v.get()}
            if not online:
                allowed = {"power"}
            if not allowed:
                return
            self.disable()
            self.enabled, self.online, self.permissions = True, online, allowed
            self.slot = self.app.active_slot_id
            self.label.set("Remote settings • On" if online else "Local power • On")
            self.status.set("Starting…" if online else "Local power enabled")
            if not self.trusted:
                self.key = secrets.token_hex(16)
                self.expiry = time.monotonic()+120
                self.app.after(120000, self.expire, self.generation)
            self.draw()
            if online:
                threading.Thread(target=self.run, args=(self.generation,), daemon=True).start()
            if "power" in allowed:
                # Match the requested phone only, never configure arbitrary ADB devices.
                slot = self.app.players[self.slot]
                serial = slot.active_serial or slot.serial
                if slot.conn_mode == "usb" and self.app.adb_path:
                    args = [self.app.adb_path]
                    if serial and serial != "auto":
                        args += ["-s", serial]
                    try:
                        subprocess.Popen(args+["reverse","tcp:3146","tcp:3146"],
                                         creationflags=subprocess.CREATE_NO_WINDOW)
                    except OSError:
                        pass
        button("Enable Remote Connect / Apply", lambda:start(True))
        button("Local power only (USB / Wi-Fi)", lambda:start(False))
        self.canvas = tk.Canvas(w, height=1, width=410, bg=BG, highlightthickness=0)
        self.canvas.pack(padx=16)
        self.info = tk.StringVar()
        label(textvariable=self.info,fg=FG)
        label(textvariable=self.power_status,fg=ACCENT)
        button("Cancel power timer", self.cancel)
        button("Turn off", self.disable)
        button("Forget phone", self.forget)
        self.draw()

    def draw(self):
        if not self.dialog or not self.dialog.winfo_exists():
            return
        c = self.canvas
        c.delete("all")
        c.configure(height=1)
        ip = qr.get_local_lan_ip()
        if not self.enabled or self.trusted:
            self.info.set(("Trusted phone saved • " if self.trusted else "")+"PC address  "+ip)
            return
        matrix = qr.encode_qr("fastroller://remote?host="+ip+"#"+self.key)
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
        if not self.enabled or "power" not in self.permissions or action not in ACTIONS:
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
                if self.timer is not timer or not self.enabled or "power" not in self.permissions:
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
        if self.connected:
            self.send("result:"+msg)

    def local_power(self, line):
        # A fresh authenticated request, independent of the unauthenticated QR endpoint.
        if not self.enabled or "power" not in self.permissions:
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

    def disconnect(self):
        self.connected=False
        if self.ports:
            self.app.after(0,self.app._remote_closed,dict(self.ports))
        for s in list(self.links.values()):
            try:
                s.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            s.close()
        self.links.clear()
        self.ports.clear()
        for stop in getattr(self,"listeners",[]):
            stop.close()
        self.listeners=[]

    def disable(self):
        self.generation+=1
        self.enabled=self.online=False
        self.cancel()
        self.disconnect()
        ws,self.bridge=self.bridge,None
        if ws:
            threading.Thread(target=ws.close,daemon=True).start()
        self.status.set("Off")
        self.label.set("Remote Connect")
        self.draw()

    def send(self, data):
        if self.bridge:
            try:
                self.bridge.send(data)
            except Exception:
                pass

    def listen(self, port, ws):
        srv=socket.socket()
        srv.bind(("127.0.0.1",0))
        srv.listen(1)
        srv.settimeout(1)
        self.listeners.append(srv)
        self.ports[port]=srv.getsockname()[1]
        def pump():
            while self.connected and self.bridge is ws:
                try:
                    conn,_=srv.accept()
                except socket.timeout:
                    continue
                except OSError:
                    return
                with conn:
                    if self.bridge is not ws or not self.connected:
                        return
                    conn.setsockopt(socket.IPPROTO_TCP,socket.TCP_NODELAY,1)
                    self.links[port]=conn
                    try:
                        ws.send("open:"+str(port))
                        while data:=conn.recv(16384):
                            ws.send(bytes([port-3140])+data)
                    except Exception:
                        pass
                    finally:
                        if self.links.get(port) is conn:
                            self.links.pop(port,None)
                            self.send("close:"+str(port))
        threading.Thread(target=pump,daemon=True).start()

    def handle(self,ws,gen):
        if self.bridge or gen!=self.generation:
            return
        self.bridge=ws
        relay = None
        url = os.getenv("FASTROLLER_TURN_URL", "")
        if url.startswith(("turn:", "turns:")) and os.getenv("FASTROLLER_TURN_PASSWORD"):
            relay = dict(urls=url, username=os.getenv("FASTROLLER_TURN_USERNAME", ""),
                         credential=os.environ["FASTROLLER_TURN_PASSWORD"])
        ws.send(json.dumps({"key": self.key, "relay": relay}))
        try:
            for msg in ws:
                if gen!=self.generation:
                    break
                if isinstance(msg,bytes):
                    if self.connected and len(msg)>1:
                        s=self.links.get(3140+msg[0])
                        if s:
                            try:
                                s.sendall(msg[1:])
                            except OSError:
                                s.close()
                elif msg=="closed":
                    self.disconnect()
                elif msg.startswith("status:"):
                    self.status.set(msg[7:100])
                elif re.fullmatch("paired:[0-9a-f]{6}",msg) and not self.connected:
                    if not self.approve(gen,msg[-6:]):
                        break
                    self.connected=True
                    ws.send("approved")
                    for port in PORTS:
                        if port in self.permissions:
                            self.listen(port,ws)
                    self.status.set("Connected • Player "+str(self.slot))
                    self.app.after(0,self.app._remote_ready,gen)
                elif self.connected and msg.startswith("power:"):
                    self.app.after(0,self.request,gen,msg[6:])
                elif self.connected and msg.startswith("close:") and msg[6:].isdigit():
                    s=self.links.get(int(msg[6:]))
                    if s:
                        try:
                            s.shutdown(socket.SHUT_RDWR)
                        except OSError:
                            pass
                        s.close()
        finally:
            if self.bridge is ws:
                self.bridge=None
                self.disconnect()

    def request(self, gen, action):
        if gen==self.generation and self.connected:
            self.send("result:"+self.power(action))

    def run(self,gen):
        from websockets.sync.server import serve
        import http
        try:
            root=Path(getattr(sys,"_MEIPASS",Path(__file__).parent.parent/"fastroller-android"/"assets"))
            script=(root/"remote.js").read_text(encoding="utf8")
            path="/"+secrets.token_hex(24)+"/"
            def page(ws,req):
                if req.headers.get("Host")==host:
                    if req.path==path+"bridge" and req.headers.get("Origin")=="http://"+host:
                        return None
                    if req.path==path:
                        r=ws.respond(http.HTTPStatus.OK,"<!doctype html><meta charset=utf-8><script>"+script+"</script>")
                        del r.headers["Content-Type"]
                        r.headers["Content-Type"]="text/html; charset=utf-8"
                        r.headers["Cache-Control"]="no-store"
                        return r
                return ws.respond(http.HTTPStatus.NOT_FOUND,"")
            with serve(lambda ws:self.handle(ws,gen),"127.0.0.1",0,process_request=page,
                       max_size=17000,compression=None,close_timeout=1) as srv:
                host="127.0.0.1:"+str(srv.socket.getsockname()[1])
                threading.Thread(target=srv.serve_forever,daemon=True).start()
                edge=Path(os.environ["ProgramFiles(x86)"])/"Microsoft/Edge/Application/msedge.exe"
                with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
                    proc=subprocess.Popen([str(edge),"--headless","--no-first-run","--disable-extensions",
                                          "--disable-background-networking","--user-data-dir="+tmp,
                                          "http://"+host+path],creationflags=subprocess.CREATE_NO_WINDOW)
                    try:
                        deadline=time.monotonic()+18
                        while gen==self.generation and proc.poll() is None:
                            if self.bridge:
                                deadline=time.monotonic()+2
                            elif time.monotonic()>deadline:
                                break
                            time.sleep(.25)
                    finally:
                        if proc.poll() is None:
                            proc.terminate()
                            proc.wait(timeout=5)
                        srv.shutdown()
        except Exception as exc:
            print("Remote connection error",type(exc).__name__)
        finally:
            if gen==self.generation:
                self.app.after(0,self.failed,gen)

    def failed(self,gen):
        if gen==self.generation:
            self.disable()
            self.status.set("Session ended. Check Microsoft Edge and retry.")
