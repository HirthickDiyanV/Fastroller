"""Windows shared-mode WASAPI loopback and local stereo speaker clients."""
import ctypes as c
from ctypes import wintypes as w
import http.server
import queue
import secrets
import socket
import subprocess
import threading
import tkinter as tk
import uuid

import fastroller_qr as qr

PORT = 3150
PTR = c.c_void_p


def guid(value):
    return c.create_string_buffer(uuid.UUID(value).bytes_le)


def call(obj, index, signature=(), *args):
    table = c.cast(obj, c.POINTER(c.POINTER(PTR))).contents
    fn = c.WINFUNCTYPE(c.c_long, PTR, *signature)(table[index])
    result = fn(obj, *args)
    if result < 0:
        raise OSError(f"WASAPI error 0x{result & 0xffffffff:08X}")


def capture(stop, publish, ready):
    ole = c.OleDLL("ole32")
    ole.CoInitializeEx(None, 0)
    devices, endpoint, client, reader = PTR(), PTR(), PTR(), PTR()
    started = False
    try:
        ole.CoCreateInstance(guid("bcde0395-e52f-467c-8e3d-c4579291692e"), None, 23,
                             guid("a95664d2-9614-4f35-a746-de8db63617e6"), c.byref(devices))
        call(devices, 4, (c.c_int, c.c_int, PTR), 0, 0, c.byref(endpoint))
        call(endpoint, 3, (PTR, w.DWORD, PTR, PTR),
             guid("1cb9ad4c-dbfa-4c32-b178-c2f568a703b2"), 23, None, c.byref(client))
        # Shared loopback, PCM auto-conversion and sample rate conversion.
        import struct
        fmt = c.create_string_buffer(struct.pack("<HHIIHHH", 1, 2, 48000, 192000, 4, 16, 0))
        call(client, 3, (c.c_int, w.DWORD, c.c_int64, c.c_int64, PTR, PTR),
             0, 0x88020000, 1000000, 0, fmt, None)
        call(client, 14, (PTR, PTR), guid("c8adbd64-e71e-48a0-a4de-185c395cd317"), c.byref(reader))
        call(client, 10)
        started = True
        ready()
        frames, flags, data = w.DWORD(), w.DWORD(), PTR()
        while not stop.wait(.005):
            call(reader, 5, (PTR,), c.byref(frames))
            if not frames.value:
                continue
            call(reader, 3, (PTR,)*5, c.byref(data), c.byref(frames), c.byref(flags), None, None)
            try:
                size = frames.value * 4
                block = bytes(size) if flags.value & 2 else c.string_at(data, size)
            finally:
                call(reader, 4, (w.DWORD,), frames)
            if block:
                publish(block)
    finally:
        if started:
            try:
                call(client, 11)
            except OSError:
                pass
        for obj in (reader, client, endpoint, devices):
            if obj:
                call(obj, 2)
        ole.CoUninitialize()


PAGE = """<!doctype html><html lang=en><meta charset=utf-8>
<meta name=viewport content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>Fastroller Speaker</title>
<style>
body{margin:0;background:#10151e;color:white;font:17px system-ui;display:grid;place-items:center;min-height:95vh}
main{text-align:center;width:min(85%,380px)}strong{color:#67e6c1;letter-spacing:3px;font-size:13px}
h1{margin:16px 0 8px}p{color:#b7c3d3}button{font:600 18px system-ui;border:0;border-radius:16px;background:#67e6c1;color:#10221f;padding:18px;width:100%;margin:20px 0}
small{color:#a4b2c4}</style>
<main><strong>FASTROLLER</strong><h1>PC Speaker</h1><p id=info>Ready to listen</p>
<button id=play>Play PC audio</button><small>Keep this page open while listening.</small></main>
<script>
const button=document.querySelector('#play'),info=document.querySelector('#info');
let session;
function stop(text){
 if(session){session.abort.abort();session.audio.close();session=null}
 button.textContent='Play PC audio';info.textContent=text;
}
button.onclick=async()=>{
 if(session)return stop('Stopped');
 const audio=new (window.AudioContext||window.webkitAudioContext)();
 const current=session={audio,abort:new AbortController()};
 button.textContent='Stop';info.textContent='Connecting…';
 try{
  await audio.resume();
  const response=await fetch('pcm',{signal:current.abort.signal,cache:'no-store'});
  if(!response.ok)throw Error();
  const reader=response.body.getReader();let tail=new Uint8Array(), next=0;
  if(current!==session)return;
  info.textContent='Connected · Waiting for audio';
  while(session===current){
   const {done,value}=await reader.read();
   if(done)break;
   const b=new Uint8Array(tail.length+value.length);
   b.set(tail);b.set(value,tail.length);
   const frames=Math.floor(b.length/4);tail=b.slice(frames*4);
   if(!frames||next>audio.currentTime+.35)continue;
   const samples=new Int16Array(b.buffer,0,frames*2);
   const buffer=audio.createBuffer(2,frames,48000);
   for(let ch=0;ch<2;ch++){
    const out=buffer.getChannelData(ch);
    for(let i=0;i<frames;i++)out[i]=samples[2*i+ch]/32768;
   }
   const src=audio.createBufferSource();src.buffer=buffer;src.connect(audio.destination);
   if(next<audio.currentTime)next=audio.currentTime+.085;
   src.start(next);next+=buffer.duration;
   if(info.textContent!=='Playing · Stereo')info.textContent='Playing · Stereo';
  }
 }catch(e){}
 if(session===current)stop('Stream ended · Check the PC');
};
window.addEventListener('pagehide',()=>stop('Stopped'));
</script></html>""".encode()


class Stream:
    def __init__(self, usb):
        self.host = "127.0.0.1" if usb else qr.get_local_lan_ip()
        self.path = "/" + secrets.token_urlsafe(16) + "/"
        self.url = f"http://{self.host}:{PORT}{self.path}"
        self.stop = threading.Event()
        self.clients = set()
        self.lock = threading.Lock()
        self.status = "Starting…"

    def publish(self, block):
        with self.lock:
            for q in self.clients:
                try:
                    q.put_nowait(block)
                except queue.Full:
                    pass

    def run(self):
        stream = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def setup(self):
                super().setup()
                self.connection.settimeout(4)
                self.connection.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)

            def do_GET(self):
                if self.path not in (stream.path, stream.path+"pcm"):
                    self.send_error(404)
                    return
                page = self.path == stream.path
                self.send_response(200)
                self.send_header("Cache-Control", "no-store")
                self.send_header("Referrer-Policy", "no-referrer")
                self.send_header("Content-Type", "text/html; charset=utf-8" if page else "application/octet-stream")
                self.end_headers()
                if page:
                    self.wfile.write(PAGE)
                    return
                q = queue.Queue(12)
                with stream.lock:
                    stream.clients.add(q)
                try:
                    while not stream.stop.is_set():
                        try:
                            block = q.get(timeout=.25)
                        except queue.Empty:
                            block = bytes(1920)
                        if not stream.stop.is_set():
                            self.wfile.write(block)
                except OSError:
                    pass
                finally:
                    with stream.lock:
                        stream.clients.discard(q)

        try:
            with http.server.ThreadingHTTPServer((self.host, PORT), Handler) as server:
                def ready():
                    self.status = "Sharing"
                    threading.Thread(target=server.serve_forever, args=(.1,), daemon=True).start()
                try:
                    capture(self.stop, self.publish, ready)
                finally:
                    if self.status == "Sharing":
                        server.shutdown()
        except Exception as exc:
            self.status = str(exc)
        finally:
            self.stop.set()


class Speaker:
    def __init__(self, app):
        self.app = app
        self.stream = self.dialog = None
        self.label = tk.StringVar(value="PC Speaker")

    def stop(self):
        if self.stream:
            self.stream.stop.set()
            self.stream = None
        self.label.set("PC Speaker")

    def show(self, parent=None):
        if self.dialog and self.dialog.winfo_exists():
            self.app._select_page(self.app._tab_speaker)
            return
        bg, fg, panel, muted, accent = self.app._power_colors()
        if parent is None:
            self.app._select_page(self.app._tab_speaker)
            return
        win = self.dialog = tk.Frame(parent,bg=bg)
        win.pack(fill="both",expand=True)
        def label(text, color=fg):
            item = tk.Label(win, text=text, bg=bg, fg=color, wraplength=385, justify="center")
            item.pack(padx=18,pady=6)
            return item
        label("PC Speaker",accent).configure(font=("Segoe UI",17,"bold"))
        label("Share all Windows playback with Android or iPhone. Anyone with the link can listen. Use trusted Wi-Fi only. Audio travels unencrypted.", muted)
        status = label("Off")
        canvas = tk.Canvas(win,width=210,height=1,bg=bg,highlightthickness=0)
        canvas.pack()
        address = tk.Entry(win,width=49,justify="center",readonlybackground=panel,fg=fg)
        url = tk.StringVar()
        address.configure(textvariable=url,state="readonly")
        address.pack(padx=18,pady=6)
        def start(usb):
            if self.stream and not self.stream.stop.is_set():
                return
            if usb:
                slot = self.app._active_slot()
                serial = slot.active_serial or slot.serial
                args = [self.app.adb_path]
                if serial and serial != "auto":
                    args += ["-s",serial]
                try:
                    subprocess.run(args+["reverse","tcp:3150","tcp:3150"],timeout=3,check=True,
                                   creationflags=subprocess.CREATE_NO_WINDOW)
                except (OSError,subprocess.SubprocessError):
                    status.configure(text="Connect and authorize your Android USB device.")
                    return
            stream = Stream(usb)
            if not usb and stream.host.startswith("127."):
                status.configure(text="Connect your PC to a local network.")
                return
            self.stream = stream
            threading.Thread(target=stream.run,daemon=True).start()
            self.label.set("PC Speaker • Sharing")
        def button(title,cmd):
            b=tk.Button(win,text=title,command=cmd,bg=panel,fg=fg,relief="flat",pady=7)
            b.pack(fill="x",padx=18,pady=3)
            return b
        wifi=button("Start Wi-Fi sharing",lambda:start(False))
        usb=button("Start Android USB sharing",lambda:start(True))
        end=button("Stop sharing",self.stop)
        label("Scan the QR with your phone camera or copy the link into Fastroller on Android. Keep Windows playback active.",muted)
        def refresh():
            stream=self.stream
            active=stream and not stream.stop.is_set()
            for b in (wifi,usb):
                b.configure(state="disabled" if active else "normal")
            end.configure(state="normal" if active else "disabled")
            if stream:
                status.configure(text=f"{stream.status} · {len(stream.clients)} listening" if active else stream.status)
                if not active:
                    self.label.set("PC Speaker")
            if active and url.get()!=stream.url:
                url.set(stream.url)
                matrix=qr.encode_qr(stream.url)
                canvas.configure(height=210)
                canvas.create_rectangle(0,0,210,210,fill="white",outline="")
                offset=105-2*len(matrix)
                for y,row in enumerate(matrix):
                    for x,on in enumerate(row):
                        if on:
                            i,j=offset+4*x,offset+4*y
                            canvas.create_rectangle(i,j,i+4,j+4,fill="black",outline="")
            elif not active and url.get():
                url.set("")
                canvas.delete("all")
                canvas.configure(height=1)
                if not stream:
                    status.configure(text="Off")
            win.after(350,refresh)
        refresh()
