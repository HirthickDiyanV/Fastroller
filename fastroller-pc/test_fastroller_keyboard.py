import time, tkinter as tk, unittest
import struct, threading
import fastroller_pc as fp
from unittest.mock import patch, Mock
import fastroller_keyboard as kb

class TestKeyboard(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.root.geometry("840x480")
        self.app = Mock(active_slot_id=1)
        self.app.players = {1:Mock()}
        self.panel = kb.KeyboardPanel(self.root,self.app)
        self.root.update()
        self.addCleanup(self.root.destroy)
        self.addCleanup(self.panel.stop)

    def pump(self,delay=.22):
        until=time.monotonic()+delay
        while time.monotonic()<until:
            self.root.update()
            time.sleep(.005)

    def test_controller_route(self):
        panel = self.panel
        panel.toggle_typing()
        self.app._start_connection.assert_called_once_with(1)
        self.assertEqual(panel.enabled_slot,1)
        panel.stop()
        self.assertIsNone(panel.enabled_slot)

    def test_stream(self):
        events = [b'',b'{"key":"F5"}','{"text":"Hello 🌍"}'.encode(),b'{"key":"Enter"}']
        raw = b''.join(struct.pack(">H",len(e))+e for e in events)
        handoff = threading.Event()
        sock = Mock()
        sock.recv.side_effect = [raw[:1],raw[1:5],raw[5:]]
        def ack(value):
            if sock.sendall.call_count==4:
                handoff.set()
        sock.sendall.side_effect = ack
        with patch.object(fp,"WinMouseKeyboard") as io:
            fp.keyboard_session(sock,fp.BufferedSocketReader(sock),
                Mock(side_effect=[True,True,True,False]),None,handoff,None)
            io.return_value.send_keys.assert_called_once_with([(116,True),(116,False)])
            io.return_value.type_text.assert_called_once_with("Hello 🌍")
        self.assertEqual([c.args[0] for c in sock.sendall.call_args_list],[b'q',b'q',b'q',b'p'])

    def test_oversized_frame(self):
        sock = Mock()
        sock.recv.return_value = struct.pack(">H",8193)
        with self.assertRaises(ValueError):
            fp.keyboard_session(sock,fp.BufferedSocketReader(sock),None,None,None,None)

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
