"""Controller keyboard permissions and focus-scoped Windows key tester."""
import tkinter as tk
from fastroller_pc import KEYBOARD_SPECIAL as SPECIAL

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
    def __init__(self, parent, app):
        self.app = app
        self.enabled_slot = None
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
        line("Open Keyboard on Android. Use the same player and connection as your controller.",10,"#c1ccde")
        line("Use USB or trusted Wi-Fi. Typing goes to the focused app. Avoid passwords.",10,"#ffcb80")
        bar = tk.Frame(body,bg=bg)
        bar.pack(fill="x",pady=10)
        self.toggle = tk.Button(bar,text="Enable typing",command=self.toggle_typing,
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

        self.refresh()

    def toggle_typing(self):
        if self.enabled_slot is not None:
            self.stop()
            return
        sid = self.app.active_slot_id
        self.app._start_connection(sid)
        if self.app.players[sid].is_running():
            self.enabled_slot = sid
            self.toggle.config(text="Disable typing")
            self.board.focus_set()

    def stop(self):
        self.enabled_slot = None
        self.toggle.config(text="Enable typing")

    def refresh(self):
        sid = self.enabled_slot
        if sid is None:
            text = f"Off  •  P{self.app.active_slot_id}"
        else:
            player = self.app.players[sid]
            if not player.is_running():
                self.stop()
                text = "Disconnected"
            elif player.status_text=="CONNECTED" and player.last_mode=="Keyboard":
                route = player.live_cfg.active_transport
                text = f"P{sid}  •  {route}  •  Ready"
            else:
                text = f"P{sid}  •  Waiting for Android Keyboard"
        if text != self.status.cget("text"):
            self.status.config(text=text)
        self.board.after(350,self.refresh)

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
