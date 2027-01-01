"""Opt-in local iPhone web client."""
import http
import json
import os
from pathlib import Path
import queue
import secrets
import socket
import ssl
import struct
import sys
import threading
import time
from tkinter import messagebox

import fastroller_pc as fp
import fastroller_mic as mic
import community_client as community

ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).parent))
KEYS = {"next": 0x22, "prev": 0x21, "start": 0x74, "end": 0x1B, "black": 0x42}
ACTIONS = {"shutdown", "restart", "sleep", "hibernate", "lock", "cancel", "timer15", "timer30", "timer60"}


class WebApp:
    def __init__(self, app, layouts):
        self.app = app
        self.layouts = Path(layouts)
        self.sessions = {}
        self.tokens = {}
        self.codes = {}
        self.failures = {}
        self.server = None
        self.pending = set()
        self.lock = threading.RLock()
        self.camera = self.microphone = None

    def link(self, ip, slot):
        if self.server and self.ip != ip:
            self.stop()
        if not self.server:
            from websockets.sync.server import serve
            self.ip = ip
            tls = None
            cert = os.getenv("FASTROLLER_WEB_CERT")
            if cert:
                tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
                tls.load_cert_chain(cert, os.environ["FASTROLLER_WEB_KEY"])
            self.origin = ("https" if tls else "http") + f"://{ip}:3152"
            self.server = serve(self.accept, ip, 3152, ssl=tls, process_request=self.page,
                                origins=[self.origin], compression=None, max_size=2097152,
                                ping_interval=5, ping_timeout=5, close_timeout=1)
            threading.Thread(target=self.server.serve_forever, daemon=True).start()
        if slot not in self.codes:
            self.codes[slot] = f"{slot}{secrets.randbelow(10_000_000):07d}"
        token = self.tokens.setdefault(slot, secrets.token_urlsafe(24))
        return f"{self.origin}/#{slot}.{token}"

    def page(self, ws, req):
        if req.headers.get("Host") != self.origin.split("//")[1]:
            return ws.respond(http.HTTPStatus.FORBIDDEN, "")
        if req.path == "/ws":
            return None
        paths = {"/": ("iphone.html", "text/html; charset=utf-8"),
                 "/icon.png": ("fastroller.png", "image/png"),
                 "/manifest.json": ("iphone.json", "application/manifest+json")}
        if req.path not in paths:
            return ws.respond(http.HTTPStatus.NOT_FOUND, "")
        file, mime = paths[req.path]
        data = (ROOT / file).read_bytes()
        response = ws.respond(http.HTTPStatus.OK, "")
        for key in ("Content-Type", "Content-Length"):
            del response.headers[key]
        response.body = data
        response.headers["Content-Type"] = mime
        response.headers["Content-Length"] = str(len(data))
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        return response

    def disconnect(self, sid):
        user = self.sessions.get(sid)
        if user:
            user.done.set()
            threading.Thread(target=user.ws.close, daemon=True).start()
            return True
        return False

    def stop(self):
        self.tokens.clear()
        self.codes.clear()
        self.failures.clear()
        for sid in list(self.sessions):
            self.disconnect(sid)
        if self.server:
            self.server.shutdown()
            self.server = None

    def accept(self, ws):
        try:
            sid, token = ws.recv(timeout=10).split(".", 1)
            sid = int(sid)
        except (ValueError, TypeError, TimeoutError, AttributeError):
            return
        with self.lock:
            ip = ws.remote_address[0]
            now = time.monotonic()
            failures = [t for t in self.failures.get(ip, []) if now-t < 60]
            if len(failures) >= 5:
                ws.send('{"error":"Please wait one minute before trying again."}')
                return
            if sid not in self.tokens or not token.isascii() or not (
                    secrets.compare_digest(token, self.tokens[sid]) or
                    secrets.compare_digest(token, self.codes[sid])):
                self.failures[ip] = failures + [now]
                ws.send('{"error":"Scan the current phone web QR on the PC."}')
                return
            if sid in self.pending or sid in self.sessions or self.app.players[sid].is_running():
                ws.send('{"error":"Player busy. Disconnect it on the PC first."}')
                return
            token = self.tokens[sid]
            self.pending.add(sid)
        try:
            code = str(secrets.randbelow(900000)+100000)
            ws.send(json.dumps({"code":code}))
            ok = messagebox.askyesno("Fastroller · Phone web", f"Player {sid} • {ws.remote_address[0]}\n\nDoes your phone show {code}?\nAllow controller, pointer, slides, layouts and media for this session?",
                                     default="no", parent=self.app)
            if not ok or token != self.tokens.get(sid) or self.app.players[sid].is_running():
                return
            session = Session(self, sid, ws)
            self.sessions[sid] = session
            try:
                session.run()
            finally:
                session.cleanup()
                self.sessions.pop(sid, None)
        finally:
            self.pending.discard(sid)


class Session:
    def __init__(self, server, sid, ws):
        self.server = server
        self.app = server.app
        self.slot = self.app.players[sid]
        self.sid = sid
        self.ws = ws
        self.done = threading.Event()
        self.typing = False
        self.mouse = fp.WinMouseKeyboard()
        self.pad = self.output = self.video = None
        self.speaker = None
        self.last = time.monotonic()

    def send(self, **data):
        self.ws.send(json.dumps(data))

    def reset(self):
        self.mouse.controller_keys(())
        self.mouse.send_mouse(0,0,False,False,False,0)
        self.slot.live_cfg.laser_active = False
        if self.pad:
            self.pad.send(fp.FrameData())
            self.slot.last_btns = [False]*15
            self.slot.last_axes = [0,0,0,0,-1,-1]

    def cleanup(self):
        self.done.set()
        self.stop_media()
        try:
            self.reset()
        finally:
            if self.pad:
                self.pad.close()
            self.slot.last_mode = "Idle"
            self.slot.live_cfg.active_transport = "--"
            self.app._set_slot_status(self.sid, "DISCONNECTED", "#94a3b8")
            self.slot.worker_thread = None
            if not getattr(self.app, "_closing", False):
                self.app.after(0,self.app._web_buttons,self.sid)

    def stream_dashboard(self):
        last = None
        while not self.done.wait(.1):
            if not self.show_dashboard or not self.slot.live_cfg.telemetry_enabled:
                continue
            frame = self.app.telemetry_listener.dashboard.read()
            if frame and last is not frame:
                last = frame
                try:
                    self.send(dash=frame)
                except Exception:
                    return

    def run(self):
        self.show_dashboard = False
        threading.Thread(target=self.stream_dashboard,daemon=True).start()
        self.slot.worker_thread = threading.current_thread()
        self.app.after(0,self.app._web_buttons,self.sid)
        self.slot.last_mode = "iPhone"
        self.slot.live_cfg.active_transport = "iPhone"
        self.app._set_slot_status(self.sid, "CONNECTED", "#34d399")
        self.send(ready=self.sid)
        while not self.done.is_set():
            try:
                msg = self.ws.recv(timeout=.4)
            except TimeoutError:
                if time.monotonic()-self.last > 1.2:
                    self.reset()
                continue
            except Exception:
                break
            try:
                if isinstance(msg, bytes):
                    self.media(msg)
                else:
                    self.command(json.loads(msg))
            except Exception as exc:
                if isinstance(msg, bytes) or (isinstance(msg, str) and ('"camera"' in msg or '"mic"' in msg)):
                    self.stop_media()
                    self.send(mediaOff=True,error="Media unavailable. Check the PC audio and camera settings.")
                else:
                    self.send(error=str(exc)[:120])

    def command(self, m):
        op = m["op"]
        if op == "dashboard":
            self.show_dashboard = bool(m.get("enabled"))
            return
        if op in ("pad","move","laser","ping"):
            self.last = time.monotonic()
        if op == "reset":
            self.reset()
        elif op == "model":
            self.reset()
            if self.pad:
                self.pad.close()
                self.pad = None
            cls = fp.DS4Output if m.get("ds4") else fp.XboxOutput
            self.pad = cls(self.slot.live_cfg.swap_sticks)
            self.send(model="DS4" if m.get("ds4") else "Xbox 360")
        elif op == "pad" and self.pad:
            axes = [max(-1,min(1,float(v))) for v in m["axes"]]
            if len(axes) != 6:
                return
            frame = fp.FrameData(axes=axes[:4], pedals=axes[4:],
                                 buttons=[bool(int(m["bits"]) & (1<<i)) for i in range(15)])
            fingers = [(max(0,min(1919,int(x))), max(0,min(941,int(y))))
                       for x,y in m.get("fingers", [])[:2]]
            if fingers:
                frame.tp_f1 = fingers[0]
            if len(fingers) > 1:
                frame.tp_f2 = fingers[1]
            frame.tp_click = bool(m.get("tpClick"))
            keys = m.get("keys",[])
            if isinstance(keys,list) and len(keys)<=12:
                self.mouse.controller_keys(k for k in keys if type(k) is int)
            self.pad.send(frame)
            self.slot.last_btns = frame.buttons
            self.slot.last_axes = axes[:4]+[2*x-1 for x in axes[4:]]
        elif op == "move":
            values = [max(-3000,min(3000,int(m.get(k,0)))) for k in ("x","y","scroll","zoom")]
            x,y,scroll,zoom = values
            keys = int(m.get("buttons",0))
            if zoom:
                self.mouse.send_keys([(17,True)])
            try:
                self.mouse.send_mouse(x,y,bool(keys&1),False,bool(keys&2),0,wheel_raw=zoom or scroll)
            finally:
                if zoom:
                    self.mouse.send_keys([(17,False)])
        elif op == "keyboard":
            if m.get("on") is not True:
                self.typing = False
            elif not self.typing:
                self.typing = messagebox.askyesno("Phone keyboard",
                    f"Allow paired phone P{self.sid} to type into the focused Windows app until disconnected?",
                    parent=self.app,default="no") and not self.done.is_set()
            self.send(typing=self.typing)
        elif op == "type" and self.typing and not self.done.is_set():
            special = {"Backspace":8,"Tab":9,"Enter":13,"Esc":27,"Left":37,
                       "Up":38,"Right":39,"Down":40,"Delete":46}
            key = special.get(m.get("key"))
            text = m.get("text")
            if key:
                self.mouse.send_keys([(key,True),(key,False)])
            elif isinstance(text,str) and 0<len(text)<=1024 and all(ord(c)>=32 for c in text):
                self.mouse.type_text(text)
        elif op == "slide":
            key = KEYS[m["key"]]
            self.mouse.send_keys([(key,True),(key,False)])
        elif op == "laser":
            cfg = self.slot.live_cfg
            cfg.laser_abs_x = max(0,min(65535,int(m["x"]*65535)))
            cfg.laser_abs_y = max(0,min(65535,int(m["y"]*65535)))
            cfg.laser_active = bool(m["on"]) and cfg.laser_enabled
        elif op == "layouts":
            threading.Thread(target=self.load_layouts,args=(bool(m.get("community")),),daemon=True).start()
        elif op == "power" and m["action"] in ACTIONS:
            action = m["action"]
            power = self.app.power_controls
            if not power.enabled:
                self.send(error="Enable PC power controls on Windows first.")
            elif messagebox.askyesno("PC power", f"Allow phone P{self.sid} to request {action}?",parent=self.app,default="no"):
                if not self.done.is_set():
                    self.app.after(0, self.power, action)
            else:
                self.send(error="PC declined.")
        elif op == "speaker":
            if self.speaker:
                self.speaker.set()
                self.speaker = None
            if m["on"]:
                stream = self.app.speaker.stream
                if not stream or stream.host == "127.0.0.1" or stream.stop.is_set():
                    self.send(audioOff=True,error="Start Wi-Fi sharing in PC Speaker on Windows.")
                    return
                self.speaker = threading.Event()
                threading.Thread(target=self.listen,args=(stream,self.speaker),daemon=True).start()
        elif op == "mic":
            with self.server.lock:
                rx = self.app._mic_rx
                if self.server.microphone or rx.is_running() or rx.active_dev_id is None:
                    self.send(mediaOff=True,error="Select VB-CABLE on Windows and stop any active microphone.")
                    return
                self.output = mic._WaveOutStream(rx.active_dev_id,48000,1)
                self.server.microphone = self
            self.send(mic=True)
        elif op == "camera":
            with self.server.lock:
                camera = self.app._cam_rx
                if camera.running or self.server.camera:
                    self.send(mediaOff=True,error="Stop the active webcam first.")
                    return
                self.server.camera = self
            try:
                with socket.socket() as listener:
                    listener.bind(("127.0.0.1",0))
                    listener.listen(1)
                    listener.settimeout(4)
                    camera.start("127.0.0.1",port=listener.getsockname()[1])
                    self.video,_ = listener.accept()
                    self.video.settimeout(.5)
                self.send(camera=True)
            except Exception:
                self.stop_media()
                raise
        elif op == "stopMedia":
            self.stop_media()

    def power(self,action):
        if not self.done.is_set():
            self.send(note=self.app.power_controls.power(action))

    def load_layouts(self, online):
        try:
            if online:
                rows,_ = community.CommunityClient().fetch_feed()
                layouts = [r.get("payload") for r in rows]
            else:
                layouts = []
                for file in self.server.layouts.rglob("*.json"):
                    if len(layouts)>=60:
                        break
                    try:
                        if file.stat().st_size<=131072:
                            layouts.append(json.loads(file.read_text(encoding="utf-8-sig")))
                    except (ValueError,OSError):
                        continue
            safe = []
            for layout in layouts:
                try:
                    if not isinstance(layout, dict) or not isinstance(layout.get("items"), list):
                        continue
                    controls = [c for c in layout["items"] if isinstance(c, dict)
                                and c.get("type") in community.ALLOWED_ITEM_TYPES]
                    safe.append(community.validate_layout_payload(dict(layout, items=controls)))
                except (ValueError,TypeError,AttributeError):
                    continue
            self.send(layouts=safe)
        except Exception:
            if not self.done.is_set():
                self.send(error="Could not load layouts.")

    def listen(self,stream,stop):
        q = queue.Queue(8)
        with stream.lock:
            stream.clients.add(q)
        try:
            while not (self.done.is_set() or stop.is_set() or stream.stop.is_set()):
                try:
                    self.ws.send(q.get(timeout=.3))
                except queue.Empty:
                    continue
        finally:
            with stream.lock:
                stream.clients.discard(q)
            if not self.done.is_set() and not stop.is_set():
                self.send(audioOff=True,note="PC speaker sharing ended.")

    def media(self,data):
        if data[:1]==b"P" and data[1:3]==b"\xff\xd8" and not self.video:
            if self.app._cam_rx.running:
                self.send(error="Stop the Windows webcam before sending a photo.")
                return
            self.app._cam_rx.auto_rotate_deg = 0
            self.app._cam_rx._handle_photo_snap(data[1:])
            self.send(note=self.app._cam_rx.last_photo_status)
        elif data[:1]==b"M" and self.output and len(data)<=16385:
            if not self.app._mic_rx.muted:
                self.output.write(data[1:])
        elif data[:1] in (b"C",b"P") and self.video and data[1:3]==b"\xff\xd8":
            kind = b"FSNP" if data[:1]==b"P" else b"FCAM"
            self.video.sendall(kind+struct.pack(">II",0,len(data)-1)+data[1:])
            if kind == b"FSNP":
                self.send(note="Photo sent to PC")

    def stop_media(self):
        if self.output:
            self.output.close()
            self.output = None
        if self.video:
            self.video.close()
            self.video = None
        with self.server.lock:
            if self.server.camera is self:
                self.app._cam_rx.stop()
                self.server.camera = None
            if self.server.microphone is self:
                self.server.microphone = None
