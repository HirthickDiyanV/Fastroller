"""One-session Android keyboard and focus-scoped Windows key tester."""
import ipaddress
import json
import secrets
import socket
import time
import tkinter as tk
from tkinter import messagebox

from fastroller_pc import WinMouseKeyboard
from fastroller_qr import get_local_lan_ip

PORT = 3153
SPECIAL = dict(Backspace=8, Tab=9, Enter=13, Esc=27, Space=32, End=35, Home=36,
               Left=37, Up=38, Right=39, Down=40, Delete=46)
SPECIAL.update({f"F{i}":111+i for i in range(1,13)})
ROWS = [
    "Esc F1 F2 F3 F4 F5 F6 F7 F8 F9 F10 F11 F12 Delete",
    "\u0060 1 2 3 4 5 6 7 8 9 0 - = Backspace",
    "Tab Q W E R T Y U I O P [ ] \\",
    "Caps A S D F G H J K L ; ' Enter",
    "Shift Z X C V B N M , . / Up",
    "Ctrl Alt Space Home End Left Down Right",
]
WIDTH = dict(Space=5, Backspace=2, Enter=2, Shift=2, Caps=1.6, Tab=1.4, Delete=1.6)
NAMES = {v:k for k,v in SPECIAL.items()}
NAMES.update({16:"Shift",17:"Ctrl",18:"Alt",20:"Caps"})
NAMES.update(dict(zip([192,189,187,219,221,220,186,222,188,190,191],"\u0060-=[]\\;',./")))
SHIFTED = '~!@#$%^&*()_+{}|:"<>?'
BASE = "\u00601234567890-=[]\\;',./"


class KeyboardPanel:
    def __init__(self, parent):
        self.io = WinMouseKeyboard()
        self.listener = self.peer = None
        self.authorized = False
        self.highlights = {}
        self.cells = {}
        bg = "#10141c"
        body = tk.Frame(parent,bg=bg,padx=18,pady=14)
        body.pack(fill="both",expand=True)
        def line(text,size,color):
            label = tk.Label(body,text=text,bg=bg,fg=color,font=("Segoe UI",size,"bold"),anchor="w")
            label.pack(fill="x",pady=3)
            return label
        line("Keyboard",19,"#f4f7ff")
        line("Android  •  Open Keyboard on your phone and enter the PC address and PIN.",10,"#c1ccde")
        line("Use trusted Wi-Fi only. Typing is unencrypted. Avoid passwords.",10,"#ffcb80")
        bar = tk.Frame(body,bg=bg)
        bar.pack(fill="x",pady=10)
        self.toggle = tk.Button(bar,text="Start pairing",command=self.toggle_pair,
                                bg="#77e4c4",fg="#10212c",relief="flat",padx=14,pady=6)
        self.toggle.pack(side="left")
        self.status = tk.Label(bar,bg=bg,fg="#ffffff",font=("Segoe UI",11,"bold"),text="Off")
        self.status.pack(side="left",padx=12)
        self.caption = line("Click the keyboard to test phone or controller keys",11,"#e2eaff")
        self.board = tk.Canvas(body,bg=bg,highlightthickness=1,highlightbackground="#354055",
                               highlightcolor="#77e4c4",takefocus=True,width=1,height=1)
        self.board.pack(fill="both",expand=True,pady=6)
        self.board.bind("<Configure>",self.draw)
        self.board.bind("<Button-1>",lambda e:self.board.focus_set())
        self.board.bind("<FocusIn>",lambda e:self.caption.config(text="Listening here  •  Press a key"))
        self.board.bind("<FocusOut>",self.clear)
        self.board.bind("<KeyPress>",self.press)
        self.board.bind("<KeyRelease>",self.release)
        self.board.bind("<Unmap>",self.clear)

    def draw(self,event):
        b = self.board
        b.delete("all")
        self.cells.clear()
        height = min(64,event.height/len(ROWS))
        for row,labels in enumerate(ROWS):
            names = labels.split()
            unit = event.width/sum(WIDTH.get(n,1) for n in names)
            x,y = 0,row*height
            for n in names:
                w = unit*WIDTH.get(n,1)
                rect = b.create_rectangle(x+2,y+2,x+w-2,y+height-2,outline="",fill="#252f40")
                txt = b.create_text(x+w/2,y+height/2,text=n,fill="#f0f5ff",
                                    font=("Segoe UI",max(7,min(12,int(height*.28),int(w*1.15/len(n)))),"bold"))
                self.cells[n] = (rect,txt)
                if n in self.highlights:
                    self.paint(n,True)
                x += w

    def paint(self,name,on):
        if name in self.cells:
            rect,txt = self.cells[name]
            self.board.itemconfig(rect,fill="#77e4c4" if on else "#252f40")
            self.board.itemconfig(txt,fill="#10212c" if on else "#f0f5ff")

    def clear(self,event=None):
        for name,timer in self.highlights.items():
            if timer:
                self.board.after_cancel(timer)
            self.paint(name,False)
        self.highlights.clear()
        self.caption.config(text="Click the keyboard to test phone or controller keys")

    def key(self,e):
        if e.keycode in NAMES:
            return NAMES[e.keycode]
        if 48<=e.keycode<=57 or 65<=e.keycode<=90:
            return chr(e.keycode)
        char = e.char or ""
        if char==" ":
            return "Space"
        if char and char in SHIFTED:
            return BASE[SHIFTED.index(char)]
        return char.upper() if char.isprintable() and char else e.keysym

    def press(self,e):
        if not self.board.winfo_viewable():
            return
        name = self.key(e)
        if self.highlights.get(name):
            self.board.after_cancel(self.highlights[name])
        self.paint(name,True)
        self.caption.config(text="Pressed   "+name)
        self.highlights[name] = None
        if e.keycode==231:
            self.fade(name)
        return "break"

    def fade(self,name):
        def finish():
            self.highlights.pop(name,None)
            self.paint(name,False)
            if not self.highlights:
                self.caption.config(text="Listening here  •  Press a key")
        if name in self.highlights and not self.highlights[name]:
            self.highlights[name] = self.board.after(230,finish)

    def release(self,e):
        self.fade(self.key(e))
        return "break"

    def stop(self,reason="Off"):
        for sock in (self.listener,self.peer):
            if sock:
                sock.close()
        self.listener = self.peer = None
        self.authorized = False
        self.buffer = b""
        self.pin = ""
        self.toggle.config(text="Start pairing")
        self.status.config(text=reason)

    def toggle_pair(self):
        if self.listener or self.peer:
            self.stop()
            return
        try:
            ip = get_local_lan_ip()
            if not ipaddress.ip_address(ip).is_private or ip.startswith("127."):
                raise OSError("Join a private Wi-Fi network first")
            self.start(ip)
        except OSError as exc:
            self.stop(str(exc))

    def start(self,ip):
        try:
            self.listener = socket.socket()
            self.listener.bind((ip,PORT))
            self.listener.listen(1)
            self.listener.setblocking(False)
        except OSError as exc:
            self.stop(str(exc))
            return
        self.pin = f"{secrets.randbelow(100000000):08d}"
        self.toggle.config(text="Stop")
        self.status.config(text=f"{ip}     PIN  {self.pin}     •  2 minutes")
        self.deadline = time.monotonic()+120
        self.poll(self.listener)

    def poll(self,session):
        if session is not self.listener and session is not self.peer:
            return
        try:
            if time.monotonic()>self.deadline:
                self.stop("Timed out")
                return
            if self.listener:
                self.peer,_ = self.listener.accept()
                self.listener.close()
                self.listener = None
                session = self.peer
                self.peer.setblocking(False)
                self.buffer = b""
                self.deadline = time.monotonic()+8
            data = self.peer.recv(4096)
            if not data:
                self.stop("Disconnected")
                return
            self.buffer += data
            while b"\n" in self.buffer:
                raw,self.buffer = self.buffer.split(b"\n",1)
                if not self.authorized:
                    if not secrets.compare_digest(raw,self.pin.encode()):
                        self.stop("Incorrect PIN. Start again.")
                        return
                    host = self.peer.getpeername()[0]
                    allowed = messagebox.askyesno("Android keyboard",
                        f"Allow {host} to type into the focused Windows app until disconnected?",
                        parent=self.board,default="no")
                    if self.peer is not session:
                        return
                    if not allowed:
                        self.stop("Declined")
                        return
                    self.peer.sendall(b"OK\n")
                    self.authorized = True
                    self.status.config(text="Connected  •  "+host)
                    if self.board.winfo_viewable():
                        self.board.focus_set()
                else:
                    self.handle(json.loads(raw))
                self.deadline = time.monotonic()+30
            if len(self.buffer)>8192:
                self.stop("Message too long")
                return
        except BlockingIOError:
            pass
        except (OSError,ValueError,TypeError,RecursionError):
            self.stop("Disconnected")
            return
        self.board.after(12 if self.authorized else 80,self.poll,session)

    def handle(self,msg):
        if not isinstance(msg,dict):
            raise ValueError()
        key = SPECIAL.get(msg.get("key"))
        text = msg.get("text")
        if key:
            self.io.send_keys([(key,True),(key,False)])
        elif isinstance(text,str) and 0<len(text)<=1024 and all(ord(c)>=32 for c in text):
            self.io.type_text(text)
        elif msg!={"ping":1}:
            raise ValueError()
