#!/usr/bin/env python3
"""
Fastroller Controller Mic Receiver (zero external dependencies — pure Win32 winmm waveOut).

Connects to the phone's dedicated mic stream on TCP port 3145 (completely separate from
controller port 3141 so steering/input latency is never affected) and routes 16-bit mono
PCM into VB-CABLE ("Fastroller Controller Mic (VB-CABLE)") or any Windows output device.
"""

from __future__ import annotations

import array
import ctypes
from ctypes import wintypes
import math
import socket
import struct
import sys
import threading
import time
from typing import Callable, List, Optional, Tuple

import fastroller_pc as fp

MIC_REMOTE_PORT = 3145
VBCABLE_DISPLAY_NAME = "VB-CABLE (mic bridge → pick CABLE Output)"
VBCABLE_URL = "https://vb-audio.com/Cable/"

# ---------------------------------------------------------------------------
# Win32 winmm waveOut bindings (64-bit safe)
# ---------------------------------------------------------------------------
WAVE_FORMAT_PCM = 1
CALLBACK_NULL = 0x00000000
WHDR_DONE = 0x00000001
DWORD_PTR = ctypes.c_uint64 if ctypes.sizeof(ctypes.c_void_p) == 8 else ctypes.c_uint32


class WAVEFORMATEX(ctypes.Structure):
    _fields_ = [
        ("wFormatTag", wintypes.WORD),
        ("nChannels", wintypes.WORD),
        ("nSamplesPerSec", wintypes.DWORD),
        ("nAvgBytesPerSec", wintypes.DWORD),
        ("nBlockAlign", wintypes.WORD),
        ("wBitsPerSample", wintypes.WORD),
        ("cbSize", wintypes.WORD),
    ]


class WAVEHDR(ctypes.Structure):
    _fields_ = [
        ("lpData", ctypes.c_void_p),
        ("dwBufferLength", wintypes.DWORD),
        ("dwBytesRecorded", wintypes.DWORD),
        ("dwUser", DWORD_PTR),
        ("dwFlags", wintypes.DWORD),
        ("dwLoops", wintypes.DWORD),
        ("lpNext", ctypes.c_void_p),
        ("reserved", DWORD_PTR),
    ]


class WAVEOUTCAPSW(ctypes.Structure):
    _fields_ = [
        ("wMid", wintypes.WORD),
        ("wPid", wintypes.WORD),
        ("vDriverVersion", wintypes.UINT),
        ("szPname", wintypes.WCHAR * 32),
        ("dwFormats", wintypes.DWORD),
        ("wChannels", wintypes.WORD),
        ("wReserved1", wintypes.WORD),
        ("dwSupport", wintypes.DWORD),
    ]


_winmm = ctypes.WinDLL("winmm") if sys.platform == "win32" else None


def list_output_devices() -> Tuple[List[Tuple[int, str, bool]], Optional[int]]:
    """
    Return (devices, vbcable_dev_id).
    Each entry is (device_id, display_label, is_vbcable).
    VB-CABLE ("CABLE Input") is labeled clearly as VB-CABLE.
    """
    devices: List[Tuple[int, str, bool]] = []
    vbcable_id: Optional[int] = None
    if _winmm is None:
        return devices, None
    try:
        count = int(_winmm.waveOutGetNumDevs())
    except Exception:
        return devices, None
    caps = WAVEOUTCAPSW()
    for dev_id in range(count):
        if _winmm.waveOutGetDevCapsW(dev_id, ctypes.byref(caps), ctypes.sizeof(caps)) != 0:
            continue
        raw_name = str(caps.szPname or "").strip()
        low = raw_name.lower()
        if "cable in 16ch" in low:
            continue
        is_vb = ("cable input" in low) or ("vb-audio" in low and "input" in low)
        if is_vb:
            label = VBCABLE_DISPLAY_NAME
            if vbcable_id is None:
                vbcable_id = dev_id
        else:
            label = raw_name or f"Output Device {dev_id}"
        devices.append((dev_id, label, is_vb))
    return devices, vbcable_id


class _WaveOutStream:
    """Small low-latency ring of waveOut PCM buffers (~60 ms max, ~20–30 ms typical)."""

    def __init__(self, dev_id: int, sample_rate: int, channels: int = 1, num_bufs: int = 6) -> None:
        self.handle = wintypes.HANDLE()
        self.sample_rate = sample_rate
        self.channels = channels
        self.num_bufs = num_bufs
        self._buf_bytes = max(320, (sample_rate // 100) * 2 * channels)  # 10 ms
        fmt = WAVEFORMATEX(
            wFormatTag=WAVE_FORMAT_PCM,
            nChannels=channels,
            nSamplesPerSec=sample_rate,
            nAvgBytesPerSec=sample_rate * channels * 2,
            nBlockAlign=channels * 2,
            wBitsPerSample=16,
            cbSize=0,
        )
        res = _winmm.waveOutOpen(
            ctypes.byref(self.handle),
            ctypes.c_uint(dev_id),
            ctypes.byref(fmt),
            0,
            0,
            CALLBACK_NULL,
        )
        if res != 0:
            raise OSError(f"waveOutOpen failed (error {res})")

        self._raw_bufs = [ctypes.create_string_buffer(self._buf_bytes) for _ in range(num_bufs)]
        self._hdrs = [WAVEHDR() for _ in range(num_bufs)]
        self._in_use = [False] * num_bufs
        self._idx = 0
        for i in range(num_bufs):
            self._hdrs[i].lpData = ctypes.cast(self._raw_bufs[i], ctypes.c_void_p)
            self._hdrs[i].dwBufferLength = self._buf_bytes
            self._hdrs[i].dwFlags = WHDR_DONE

    def write(self, data: bytes) -> None:
        n = len(data)
        if n <= 0:
            return
        # Find next free buffer slot; drop oldest wait if completely full to keep latency bounded
        hdr = self._hdrs[self._idx]
        if self._in_use[self._idx]:
            waited = 0
            while not (hdr.dwFlags & WHDR_DONE) and waited < 25:
                time.sleep(0.002)
                waited += 1
            if not (hdr.dwFlags & WHDR_DONE):
                return  # drop frame instead of accumulating audio lag
            _winmm.waveOutUnprepareHeader(self.handle, ctypes.byref(hdr), ctypes.sizeof(hdr))
            self._in_use[self._idx] = False

        if n > len(self._raw_bufs[self._idx]):
            self._raw_bufs[self._idx] = ctypes.create_string_buffer(n)
            hdr.lpData = ctypes.cast(self._raw_bufs[self._idx], ctypes.c_void_p)
        ctypes.memmove(self._raw_bufs[self._idx], data, n)
        hdr.dwBufferLength = n
        hdr.dwFlags = 0
        if _winmm.waveOutPrepareHeader(self.handle, ctypes.byref(hdr), ctypes.sizeof(hdr)) == 0:
            if _winmm.waveOutWrite(self.handle, ctypes.byref(hdr), ctypes.sizeof(hdr)) == 0:
                self._in_use[self._idx] = True
                self._idx = (self._idx + 1) % self.num_bufs
            else:
                _winmm.waveOutUnprepareHeader(self.handle, ctypes.byref(hdr), ctypes.sizeof(hdr))

    def close(self) -> None:
        if not self.handle:
            return
        try:
            _winmm.waveOutReset(self.handle)
        except Exception:
            pass
        for i, hdr in enumerate(self._hdrs):
            if self._in_use[i]:
                try:
                    _winmm.waveOutUnprepareHeader(self.handle, ctypes.byref(hdr), ctypes.sizeof(hdr))
                except Exception:
                    pass
                self._in_use[i] = False
        try:
            _winmm.waveOutClose(self.handle)
        except Exception:
            pass
        self.handle = wintypes.HANDLE()


class MicReceiver:
    """Background TCP PCM receiver feeding VB-CABLE / selected Windows output device."""

    def __init__(self) -> None:
        self.stop_event = threading.Event()
        self.thread: Optional[threading.Thread] = None
        self.muted: bool = False
        self.gain: float = 1.0
        self.level: float = 0.0
        self.status_text: str = "OFF"
        self.status_color: str = "#a1a1aa"
        self.sample_rate: int = 0
        self.active_dev_id: Optional[int] = None
        self.active_dev_label: str = ""
        self._lock = threading.Lock()
        self._target_getter: Optional[Callable[[], Tuple[str, str, int, Optional[str]]]] = None

    def is_running(self) -> bool:
        return self.thread is not None and self.thread.is_alive()

    def set_device(self, dev_id: Optional[int], label: str) -> None:
        with self._lock:
            self.active_dev_id = dev_id
            self.active_dev_label = label

    def start(
        self,
        adb_path: Optional[str],
        target_getter: Callable[[], Tuple[str, str, int, Optional[str]]],
    ) -> None:
        """
        target_getter() returns (mode, wifi_ip, local_mic_port, adb_serial).
        """
        self.stop()
        self.stop_event = threading.Event()
        self._target_getter = target_getter
        self.status_text = "WAITING FOR PHONE..."
        self.status_color = "#f59e0b"
        self.thread = threading.Thread(target=self._run, args=(adb_path,), daemon=True, name="FastrollerMicRx")
        self.thread.start()

    def stop(self) -> None:
        self.stop_event.set()
        t = self.thread
        if t is not None and t.is_alive():
            t.join(timeout=1.2)
        self.thread = None
        self.level = 0.0
        self.sample_rate = 0
        self.status_text = "OFF"
        self.status_color = "#a1a1aa"

    def _run(self, adb_path: Optional[str]) -> None:
        while not self.stop_event.is_set():
            getter = self._target_getter
            if getter is None:
                break
            mode, wifi_ip, local_port, adb_serial = getter()
            target_host = ""
            transport = "Wi-Fi"
            if mode == "remote":
                transport, target_host = "Remote", "127.0.0.1"
            elif mode == "usb":
                serial = fp.try_setup_adb(adb_path, local_port, remote_port=MIC_REMOTE_PORT, serial=adb_serial)
                if serial:
                    target_host = "127.0.0.1"
                    transport = "USB"
                elif wifi_ip and _valid_ipv4(wifi_ip):
                    target_host = wifi_ip
                    transport = "Wi-Fi"
                else:
                    self.status_text = "WAITING FOR PHONE MIC (USB)..."
                    self.status_color = "#f59e0b"
                    self.stop_event.wait(0.8)
                    continue
            else:
                if not wifi_ip or not _valid_ipv4(wifi_ip):
                    self.status_text = "SET PHONE WI-FI IP FIRST"
                    self.status_color = "#f59e0b"
                    self.stop_event.wait(0.8)
                    continue
                target_host = wifi_ip
                transport = "Wi-Fi"

            sock: Optional[socket.socket] = None
            wout: Optional[_WaveOutStream] = None
            try:
                sock = socket.create_connection((target_host, local_port if transport in ("USB", "Remote") else MIC_REMOTE_PORT), timeout=2.0)
                sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                sock.settimeout(0.5)

                hdr = _recv_exact(sock, 12, self.stop_event)
                if not hdr or hdr[:4] != b"FMIC":
                    raise ConnectionError("Invalid mic header")
                sr, ch = struct.unpack(">II", hdr[4:12])
                if sr < 8000 or sr > 96000 or ch != 1:
                    raise ValueError(f"Unsupported mic format {sr}Hz/{ch}ch")

                with self._lock:
                    dev_id = self.active_dev_id
                    dev_lbl = self.active_dev_label
                if dev_id is None:
                    self.status_text = "NO OUTPUT DEVICE (INSTALL VB-CABLE)"
                    self.status_color = "#f59e0b"
                    self.stop_event.wait(1.0)
                    continue

                wout = _WaveOutStream(dev_id, sr, ch)
                cur_dev_id = dev_id
                self.sample_rate = sr
                self.status_text = f"LIVE · {sr // 1000} kHz ({transport}) → {dev_lbl}"
                self.status_color = "#34d399"
                chunk_bytes = max(320, (sr // 100) * 2)  # 10 ms
                carry = b""

                while not self.stop_event.is_set():
                    with self._lock:
                        want_dev = self.active_dev_id
                    if want_dev != cur_dev_id:
                        break  # reopen waveOut on newly selected device immediately
                    try:
                        data = sock.recv(chunk_bytes)
                    except socket.timeout:
                        self.level *= 0.6
                        continue
                    if not data:
                        break
                    if carry:
                        data = carry + data
                        carry = b""
                    even = len(data) & ~1
                    if even < len(data):
                        carry = data[even:]
                    if even <= 0:
                        continue
                    if self.muted:
                        self.level = 0.0
                        continue
                    pcm = array.array("h")
                    pcm.frombytes(data[:even])
                    g = float(self.gain)
                    sum_sq = 0.0
                    if abs(g - 1.0) > 0.02:
                        for i in range(len(pcm)):
                            v = int(round(pcm[i] * g))
                            if v > 32767:
                                v = 32767
                            elif v < -32768:
                                v = -32768
                            pcm[i] = v
                            d = v / 32768.0
                            sum_sq += d * d
                        out_bytes = pcm.tobytes()
                    else:
                        for v in pcm:
                            d = v / 32768.0
                            sum_sq += d * d
                        out_bytes = data[:even]
                    rms = math.sqrt(sum_sq / len(pcm)) if pcm else 0.0
                    self.level = self.level * 0.55 + min(1.0, rms * 3.0) * 0.45
                    wout.write(out_bytes)
            except Exception:
                if not self.stop_event.is_set():
                    self.level = 0.0
                    self.status_text = f"WAITING FOR PHONE MIC ({transport})..."
                    self.status_color = "#f59e0b"
                    self.stop_event.wait(0.8)
            finally:
                self.level = 0.0
                if wout is not None:
                    wout.close()
                if sock is not None:
                    try:
                        sock.close()
                    except OSError:
                        pass


def _recv_exact(sock: socket.socket, n: int, stop_event: threading.Event) -> Optional[bytes]:
    out = bytearray()
    while len(out) < n and not stop_event.is_set():
        try:
            chunk = sock.recv(n - len(out))
        except socket.timeout:
            continue
        if not chunk:
            return None
        out.extend(chunk)
    return bytes(out) if len(out) == n else None


def _valid_ipv4(cand: str) -> bool:
    parts = cand.strip().split(".")
    if len(parts) != 4:
        return False
    try:
        nums = [int(p) for p in parts]
    except ValueError:
        return False
    return all(0 <= n <= 255 for n in nums) and cand.strip() not in ("0.0.0.0", "127.0.0.1")
