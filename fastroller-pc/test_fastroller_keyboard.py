import socket, time, tkinter as tk, unittest
from unittest.mock import patch, Mock
import fastroller_keyboard as kb

class TestKeyboard(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.root.geometry("840x480")
        self.panel = kb.KeyboardPanel(self.root)
        self.panel.io = Mock()
        self.root.update()
        self.addCleanup(self.root.destroy)
        self.addCleanup(self.panel.stop)

    def pump(self,delay=.22):
        until=time.monotonic()+delay
        while time.monotonic()<until:
            self.root.update()
            time.sleep(.005)

    def connect(self):
        with patch.object(kb,"PORT",0):
            self.panel.start("127.0.0.1")
        sock=socket.create_connection(self.panel.listener.getsockname(),timeout=1)
        self.addCleanup(sock.close)
        return sock

    def test_pairing(self):
        p=self.panel
        sock=self.connect()
        sock.sendall(b'wrong\n{"key":"Enter"}\n')
        self.pump()
        self.assertFalse(p.authorized)
        self.assertFalse(p.io.send_keys.called)
        sock=self.connect()
        sock.sendall((p.pin+"\n").encode())
        with patch.object(kb.messagebox,"askyesno",return_value=False):
            self.pump()
        self.assertFalse(p.authorized)
        sock=self.connect()
        sock.sendall((p.pin+"\n").encode())
        with patch.object(kb.messagebox,"askyesno",return_value=True):
            self.pump()
        self.assertEqual(sock.recv(3),b'OK\n')
        sock.sendall(b'{"key":"F5"}\n{"text":"')
        self.pump(.05)
        sock.sendall('Hello 🌍"}\n'.encode())
        self.pump()
        p.io.send_keys.assert_called_once_with([(116,True),(116,False)])
        p.io.type_text.assert_called_once_with('Hello 🌍')
        sock.close()
        self.pump()
        self.assertFalse(p.authorized)

    def test_focus(self):
        p=self.panel
        p.board.focus_force()
        self.pump(.05)
        for sym,name in (("a","A"),("Left","Left"),("F4","F4"),("space","Space"),("Tab","Tab")):
            p.board.event_generate("<KeyPress>",keysym=sym)
            self.root.update()
            self.assertIn(name,p.highlights)
            p.board.event_generate("<KeyRelease>",keysym=sym)
        self.pump(.3)
        self.assertFalse(p.highlights)
        p.board.event_generate("<KeyPress>",keysym="Up")
        self.root.focus_set()
        self.root.update()
        self.assertFalse(p.highlights)

if __name__=="__main__":
    unittest.main()
