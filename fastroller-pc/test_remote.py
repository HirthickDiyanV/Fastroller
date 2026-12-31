"""Run with python -m unittest test_remote in fastroller-pc. Never calls Windows power APIs."""
import hmac
import secrets
import threading
import time
import unittest
from unittest.mock import Mock, patch

from fastroller_remote import Remote


class PowerTests(unittest.TestCase):
    def setUp(self):
        r = self.remote = Remote.__new__(Remote)
        r.app = Mock()
        r.app.after.side_effect = lambda _, fn, *args: fn(*args)
        r.key = secrets.token_hex(16)
        r.generation = 1
        r.lock = threading.RLock()
        r.trusted = r.enabled = True
        r.seen = {}
        r.timer = None
        r.permissions = {"power"}
        r.power_status = Mock()
        r.connected = False
        self.timer = patch("fastroller_remote.threading.Timer").start()
        self.execute = patch("fastroller_remote.execute", return_value=True).start()
        self.addCleanup(patch.stopall)

    def signed(self, action, offset=0):
        message = f"{int(time.time())+offset}:{secrets.token_hex(16)}:{action}"
        signature = hmac.digest(self.remote.key.encode(), ("power-v1:"+message).encode(), "sha256")
        return message+":"+signature.hex()

    def test_reject_invalid(self):
        r = self.remote
        for data in [self.signed("lock",-60), self.signed("sleep",90),
                     self.signed("restart").replace("restart","shutdown"),
                     self.signed("invalid"), "bad"]:
            r.local_power(data)
        r.permissions.clear()
        r.local_power(self.signed("shutdown"))
        self.timer.assert_not_called()
        self.execute.assert_not_called()

    def test_pair_and_cancel(self):
        r = self.remote
        self.assertTrue(r.local_power(self.signed("pair")).startswith("Local power ready:"))
        self.timer.assert_not_called()
        line = self.signed("timer30")
        r.local_power(line)
        self.assertEqual(self.timer.call_args.args[0],1800)
        self.assertEqual(r.local_power(line),"Expired")
        r.local_power(self.signed("cancel"))
        self.timer.return_value.cancel.assert_called_once()
        self.timer.call_args.args[1]()
        self.execute.assert_not_called()

    def test_countdown(self):
        r = self.remote
        r.local_power(self.signed("restart"))
        self.assertEqual(self.timer.call_args.args[0],10)
        self.execute.assert_not_called()
        self.timer.call_args.args[1]()
        self.execute.assert_called_once_with("restart")


if __name__ == "__main__":
    unittest.main()
