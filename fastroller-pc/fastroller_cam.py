#!/usr/bin/env python3
"""
Fastroller Webcam Receiver (zero extra pip dependencies — pure Win32 ctypes + GDI+ + Unity Capture IPC).

Connects to the phone's dedicated MJPEG camera stream on TCP port 3147 (completely separate from
controller port 3141 and mic port 3145 — runs smoothly alongside the Mic!), decodes JPEG frames
with Windows built-in gdiplus.dll, serves a local MJPEG preview at http://127.0.0.1:3148/cam
(OBS Browser Source ready), and pushes RGBA8 frames into Unity Capture ("Fastroller Webcam")
so Zoom, Google Meet, Discord, Microsoft Teams, and OBS see your phone as a real webcam.
"""

from __future__ import annotations

import ctypes
from ctypes import wintypes
import datetime
import http.server
import os
import socket
import struct
import subprocess
import sys
import threading
import time
from typing import Callable, Optional, Tuple
import winreg

import fastroller_pc as fp

CAM_REMOTE_PORT = 3147
CAM_HTTP_PORT = 3148
SNAP_DROP_PORT = 3149
SNAP_REMOTE_PORT = 3151
WEBCAM_NAME = "Fastroller Webcam"
UNITY_CAPTURE_URL = "https://github.com/schellingb/UnityCapture"

# Unity Capture IPC constants (from schellingb/UnityCapture Source/shared.inl, MIT license)
_UC_MAX_SHARED_BYTES = 3840 * 2160 * 4 * 2  # 4K RGBA16 max buffer
_UC_HDR_SIZE = 32  # DWORD maxSize + 7 int32 fields
_UC_FORMAT_UINT8 = 0
_UC_RESIZE_LINEAR = 1
_UC_MIRROR_DISABLED = 0
_UC_MIRROR_HORIZONTAL = 1

_SYNCHRONIZE = 0x00100000
_EVENT_MODIFY_STATE = 0x0002
_FILE_MAP_WRITE = 0x0002
_GMEM_MOVEABLE = 0x0002
_GMEM_ZEROINIT = 0x0040
_CF_DIB = 8
_WAIT_OBJECT_0 = 0

# GDI+ constants
_PIXEL_FMT_32BPP_ARGB = 0x0026200A
_IMAGE_LOCK_MODE_READ = 1
_UNIT_PIXEL = 2
_ROTATE_NONE_FLIP_X = 4
_ROTATE_NONE_FLIP_Y = 6
_ROTATE_NONE_FLIP_XY = 2  # Rotate180FlipNone == flip both X and Y
_COLOR_ADJUST_DEFAULT = 0


class _GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", wintypes.DWORD),
        ("Data2", wintypes.WORD),
        ("Data3", wintypes.WORD),
        ("Data4", ctypes.c_ubyte * 8),
    ]


# PNG encoder CLSID {557CF406-1A04-11D3-9A73-0000F81EF32E}
_CLSID_PNG = _GUID(
    0x557CF406, 0x1A04, 0x11D3,
    (ctypes.c_ubyte * 8)(0x9A, 0x73, 0x00, 0x00, 0xF8, 0x1E, 0xF3, 0x2E),
)
# BMP encoder CLSID {557CF400-1A04-11D3-9A73-0000F81EF32E}
_CLSID_BMP = _GUID(
    0x557CF400, 0x1A04, 0x11D3,
    (ctypes.c_ubyte * 8)(0x9A, 0x73, 0x00, 0x00, 0xF8, 0x1E, 0xF3, 0x2E),
)
# JPEG encoder CLSID {557CF401-1A04-11D3-9A73-0000F81EF32E}
_CLSID_JPEG = _GUID(
    0x557CF401, 0x1A04, 0x11D3,
    (ctypes.c_ubyte * 8)(0x9A, 0x73, 0x00, 0x00, 0xF8, 0x1E, 0xF3, 0x2E),
)


def default_photo_dir() -> str:
    """Resolve Windows' REAL Pictures folder (honors OneDrive/custom redirection) + \\Fastroller."""
    if sys.platform == "win32":
        try:
            buf = ctypes.create_unicode_buffer(260)
            # CSIDL_MYPICTURES = 0x0027
            rc = ctypes.windll.shell32.SHGetFolderPathW(None, 0x0027, None, 0, buf)
            if rc == 0 and buf.value:
                return os.path.join(buf.value, "Fastroller")
        except Exception:
            pass
    return os.path.join(os.path.expanduser("~"), "Pictures", "Fastroller")


def copy_dib_to_clipboard(dib_bytes: bytes) -> bool:
    """Copy raw BITMAPINFOHEADER+pixels DIB bytes straight into the Windows clipboard (CF_DIB)."""
    if sys.platform != "win32" or not dib_bytes:
        return False
    u32 = ctypes.WinDLL("user32")
    k32 = ctypes.WinDLL("kernel32")
    k32.GlobalAlloc.argtypes = (wintypes.UINT, ctypes.c_size_t)
    k32.GlobalAlloc.restype = wintypes.HGLOBAL
    k32.GlobalLock.argtypes = (wintypes.HGLOBAL,)
    k32.GlobalLock.restype = ctypes.c_void_p
    k32.GlobalUnlock.argtypes = (wintypes.HGLOBAL,)
    k32.GlobalFree.argtypes = (wintypes.HGLOBAL,)
    u32.OpenClipboard.argtypes = (wintypes.HWND,)
    u32.SetClipboardData.argtypes = (wintypes.UINT, wintypes.HANDLE)
    u32.SetClipboardData.restype = wintypes.HANDLE
    hmem = k32.GlobalAlloc(_GMEM_MOVEABLE | _GMEM_ZEROINIT, len(dib_bytes))
    if not hmem:
        return False
    ptr = k32.GlobalLock(hmem)
    if not ptr:
        k32.GlobalFree(hmem)
        return False
    ctypes.memmove(ptr, dib_bytes, len(dib_bytes))
    k32.GlobalUnlock(hmem)
    opened = False
    for _ in range(5):
        if u32.OpenClipboard(None):
            opened = True
            break
        time.sleep(0.03)
    if not opened:
        k32.GlobalFree(hmem)
        return False
    try:
        u32.EmptyClipboard()
        if not u32.SetClipboardData(_CF_DIB, hmem):
            k32.GlobalFree(hmem)
            return False
        # Ownership transferred to Windows clipboard on success!
        return True
    finally:
        u32.CloseClipboard()


class _GdiplusStartupInput(ctypes.Structure):
    _fields_ = [
        ("GdiplusVersion", wintypes.UINT),
        ("DebugEventCallback", ctypes.c_void_p),
        ("SuppressBackgroundThread", wintypes.BOOL),
        ("SuppressExternalCodecs", wintypes.BOOL),
    ]


class _BitmapData(ctypes.Structure):
    _fields_ = [
        ("Width", wintypes.UINT),
        ("Height", wintypes.UINT),
        ("Stride", ctypes.c_int),
        ("PixelFormat", ctypes.c_int),
        ("Scan0", ctypes.c_void_p),
        ("Reserved", ctypes.c_size_t),
    ]


class _Rect(ctypes.Structure):
    _fields_ = [
        ("X", ctypes.c_int),
        ("Y", ctypes.c_int),
        ("Width", ctypes.c_int),
        ("Height", ctypes.c_int),
    ]


class _ColorMatrix(ctypes.Structure):
    _fields_ = [("m", (ctypes.c_float * 5) * 5)]


def _make_rb_swap_matrix() -> _ColorMatrix:
    cm = _ColorMatrix()
    cm.m[0][2] = 1.0  # B -> R
    cm.m[1][1] = 1.0  # G -> G
    cm.m[2][0] = 1.0  # R -> B
    cm.m[3][3] = 1.0  # A -> A
    cm.m[4][4] = 1.0  # W -> W
    return cm


def _find_unity_capture_dir() -> Optional[str]:
    candidates = []
    if getattr(sys, "frozen", False):
        exe_dir = os.path.dirname(os.path.abspath(sys.executable))
        candidates.append(os.path.join(exe_dir, "unitycapture"))
    here = os.path.dirname(os.path.abspath(__file__))
    candidates.append(os.path.join(here, "unitycapture"))
    candidates.append(r"C:\Users\hirth\AppData\Local\Programs\Fastroller\unitycapture")
    for c in candidates:
        if os.path.isfile(os.path.join(c, "UnityCaptureFilter64.dll")):
            return c
    return None


def is_unity_capture_installed() -> Tuple[bool, str]:
    """Return (installed, registered_name) by checking Windows DirectShow Video Input registry keys."""
    if sys.platform != "win32":
        return False, ""
    clsid_roots = (
        r"SOFTWARE\Classes\CLSID\{860BB310-5D01-11D0-BD3B-00A0C911CE86}\Instance",
        r"SOFTWARE\WOW6432Node\Classes\CLSID\{860BB310-5D01-11D0-BD3B-00A0C911CE86}\Instance",
    )
    for root_path in clsid_roots:
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, root_path) as key:
                idx = 0
                while True:
                    try:
                        sub = winreg.EnumKey(key, idx)
                        idx += 1
                    except OSError:
                        break
                    try:
                        with winreg.OpenKey(key, sub) as sk:
                            name = str(winreg.QueryValueEx(sk, "FriendlyName")[0] or "")
                            low = name.lower()
                            if "fastroller webcam" in low or "unity video capture" in low or "unitycapture" in low:
                                return True, name
                    except OSError:
                        continue
        except OSError:
            continue
    return False, ""


def install_unity_capture(device_name: str = WEBCAM_NAME) -> Tuple[bool, str]:
    """Register bundled MIT-licensed UnityCaptureFilter DLLs as 'Fastroller Webcam' (prompts UAC once)."""
    if sys.platform != "win32":
        return False, "Windows only"
    uc_dir = _find_unity_capture_dir()
    if not uc_dir:
        return False, "Bundled UnityCaptureFilter DLLs not found"
    dll64 = os.path.join(uc_dir, "UnityCaptureFilter64.dll")
    dll32 = os.path.join(uc_dir, "UnityCaptureFilter32.dll")
    cmds = []
    if os.path.isfile(dll64):
        cmds.append(f'regsvr32 /s "{dll64}" "/i:UnityCaptureName={device_name}"')
    if os.path.isfile(dll32):
        cmds.append(f'regsvr32 /s "{dll32}" "/i:UnityCaptureName={device_name}"')
    if not cmds:
        return False, "UnityCaptureFilter DLLs missing"
    cmd_args = "/c " + " & ".join(cmds)
    try:
        rc = ctypes.windll.shell32.ShellExecuteW(None, "runas", "cmd.exe", cmd_args, uc_dir, 0)
        if rc <= 32:
            return False, "Admin prompt was cancelled"
        return True, f"Installing '{device_name}' — approve the Windows prompt, then click Refresh."
    except Exception as exc:
        return False, str(exc)


class _GdiPlusDecoder:
    """Fast native JPEG -> RGBA8 (for Unity Capture) & scaled PNG (for Tkinter preview) using gdiplus.dll."""

    def __init__(self) -> None:
        self._ok = False
        if sys.platform != "win32":
            return
        try:
            self._gdi = ctypes.WinDLL("gdiplus")
            self._ole = ctypes.WinDLL("ole32")
            self._k32 = ctypes.WinDLL("kernel32")
            self._token = ctypes.c_size_t(0)
            si = _GdiplusStartupInput(1, None, 0, 0)
            if self._gdi.GdiplusStartup(ctypes.byref(self._token), ctypes.byref(si), None) != 0:
                return
            self._k32.GlobalAlloc.argtypes = (wintypes.UINT, ctypes.c_size_t)
            self._k32.GlobalAlloc.restype = wintypes.HGLOBAL
            self._k32.GlobalLock.argtypes = (wintypes.HGLOBAL,)
            self._k32.GlobalLock.restype = ctypes.c_void_p
            self._k32.GlobalUnlock.argtypes = (wintypes.HGLOBAL,)
            self._k32.GlobalSize.argtypes = (wintypes.HGLOBAL,)
            self._k32.GlobalSize.restype = ctypes.c_size_t
            self._ole.CreateStreamOnHGlobal.argtypes = (wintypes.HGLOBAL, wintypes.BOOL, ctypes.POINTER(ctypes.c_void_p))
            self._ole.GetHGlobalFromStream.argtypes = (ctypes.c_void_p, ctypes.POINTER(wintypes.HGLOBAL))
            self._rb_mat = _make_rb_swap_matrix()
            self._ok = True
        except Exception:
            self._ok = False

    def _release_stream(self, stream_ptr: ctypes.c_void_p) -> None:
        if not stream_ptr or not stream_ptr.value:
            return
        try:
            vtbl = ctypes.cast(stream_ptr, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
            release_fn = ctypes.WINFUNCTYPE(wintypes.ULONG, ctypes.c_void_p)(vtbl[2])
            release_fn(stream_ptr)
        except Exception:
            pass

    def _bytes_to_stream(self, data: bytes) -> Optional[ctypes.c_void_p]:
        hmem = self._k32.GlobalAlloc(_GMEM_MOVEABLE, len(data))
        if not hmem:
            return None
        ptr = self._k32.GlobalLock(hmem)
        if not ptr:
            return None
        ctypes.memmove(ptr, data, len(data))
        self._k32.GlobalUnlock(hmem)
        stream = ctypes.c_void_p()
        if self._ole.CreateStreamOnHGlobal(hmem, True, ctypes.byref(stream)) != 0:
            return None
        return stream

    def decode_rgba_and_preview(
        self,
        jpeg_bytes: bytes,
        want_rgba: bool,
        want_preview: bool,
        preview_w: int = 560,
        preview_h: int = 380,
        mirror: bool = False,
        rotate_deg: int = 0,
    ) -> Tuple[int, int, Optional[bytes], Optional[bytes]]:
        """Return (w, h, rgba_bottom_up_bytes, preview_png_bytes)."""
        if not self._ok or not jpeg_bytes:
            return 0, 0, None, None
        in_stream = self._bytes_to_stream(jpeg_bytes)
        if not in_stream:
            return 0, 0, None, None
        src_bmp = ctypes.c_void_p()
        rgba_out: Optional[bytes] = None
        png_out: Optional[bytes] = None
        w = h = 0
        try:
            if self._gdi.GdipCreateBitmapFromStream(in_stream, ctypes.byref(src_bmp)) != 0:
                return 0, 0, None, None
            rot_code = {90: 1, 180: 2, 270: 3}.get(int(rotate_deg) % 360, 0)
            if rot_code:
                self._gdi.GdipImageRotateFlip(src_bmp, rot_code)
            uw = wintypes.UINT(0)
            uh = wintypes.UINT(0)
            self._gdi.GdipGetImageWidth(src_bmp, ctypes.byref(uw))
            self._gdi.GdipGetImageHeight(src_bmp, ctypes.byref(uh))
            w, h = int(uw.value), int(uh.value)
            if w <= 0 or h <= 0:
                return 0, 0, None, None

            if want_rgba:
                dst_bmp = ctypes.c_void_p()
                gfx = ctypes.c_void_p()
                ia = ctypes.c_void_p()
                try:
                    if self._gdi.GdipCreateBitmapFromScan0(w, h, 0, _PIXEL_FMT_32BPP_ARGB, None, ctypes.byref(dst_bmp)) == 0:
                        if self._gdi.GdipGetImageGraphicsContext(dst_bmp, ctypes.byref(gfx)) == 0:
                            self._gdi.GdipCreateImageAttributes(ctypes.byref(ia))
                            self._gdi.GdipSetImageAttributesColorMatrix(ia, _COLOR_ADJUST_DEFAULT, True, ctypes.byref(self._rb_mat), None, 0)
                            self._gdi.GdipDrawImageRectRectI(gfx, src_bmp, 0, 0, w, h, 0, 0, w, h, _UNIT_PIXEL, ia, None, None)
                            self._gdi.GdipDeleteGraphics(gfx)
                            gfx = ctypes.c_void_p()
                            # DirectShow / Unity Capture expects bottom-up RGBA8; bake mirror right here too
                            flip_code = _ROTATE_NONE_FLIP_XY if mirror else _ROTATE_NONE_FLIP_Y
                            self._gdi.GdipImageRotateFlip(dst_bmp, flip_code)
                            rc = _Rect(0, 0, w, h)
                            bd = _BitmapData()
                            if self._gdi.GdipBitmapLockBits(dst_bmp, ctypes.byref(rc), _IMAGE_LOCK_MODE_READ, _PIXEL_FMT_32BPP_ARGB, ctypes.byref(bd)) == 0:
                                try:
                                    rgba_out = ctypes.string_at(bd.Scan0, abs(bd.Stride) * h)
                                finally:
                                    self._gdi.GdipBitmapUnlockBits(dst_bmp, ctypes.byref(bd))
                finally:
                    if ia.value:
                        self._gdi.GdipDisposeImageAttributes(ia)
                    if gfx.value:
                        self._gdi.GdipDeleteGraphics(gfx)
                    if dst_bmp.value:
                        self._gdi.GdipDisposeImage(dst_bmp)

            if want_preview:
                pv_bmp = ctypes.c_void_p()
                pv_gfx = ctypes.c_void_p()
                out_stream = ctypes.c_void_p()
                try:
                    scale = min(preview_w / w, preview_h / h)
                    dw = max(16, int(round(w * scale)))
                    dh = max(16, int(round(h * scale)))
                    if self._gdi.GdipCreateBitmapFromScan0(dw, dh, 0, _PIXEL_FMT_32BPP_ARGB, None, ctypes.byref(pv_bmp)) == 0:
                        if self._gdi.GdipGetImageGraphicsContext(pv_bmp, ctypes.byref(pv_gfx)) == 0:
                            self._gdi.GdipDrawImageRectI(pv_gfx, src_bmp, 0, 0, dw, dh)
                            self._gdi.GdipDeleteGraphics(pv_gfx)
                            pv_gfx = ctypes.c_void_p()
                            if mirror:
                                self._gdi.GdipImageRotateFlip(pv_bmp, _ROTATE_NONE_FLIP_X)
                            if self._ole.CreateStreamOnHGlobal(None, True, ctypes.byref(out_stream)) == 0:
                                if self._gdi.GdipSaveImageToStream(pv_bmp, out_stream, ctypes.byref(_CLSID_PNG), None) == 0:
                                    hm = wintypes.HGLOBAL()
                                    if self._ole.GetHGlobalFromStream(out_stream, ctypes.byref(hm)) == 0 and hm.value:
                                        sz = int(self._k32.GlobalSize(hm))
                                        p = self._k32.GlobalLock(hm)
                                        if p and sz > 0:
                                            png_out = ctypes.string_at(p, sz)
                                        if p:
                                            self._k32.GlobalUnlock(hm)
                finally:
                    self._release_stream(out_stream)
                    if pv_gfx.value:
                        self._gdi.GdipDeleteGraphics(pv_gfx)
                    if pv_bmp.value:
                        self._gdi.GdipDisposeImage(pv_bmp)
        finally:
            if src_bmp.value:
                self._gdi.GdipDisposeImage(src_bmp)
            self._release_stream(in_stream)
        return w, h, rgba_out, png_out

    def photo_to_jpeg_and_dib(
        self,
        jpeg_bytes: bytes,
        rotate_deg: int = 0,
        want_jpeg: bool = True,
        want_dib: bool = True,
    ) -> Tuple[Optional[bytes], Optional[bytes]]:
        """Decode photo JPEG, optionally rotate, and export (jpeg_bytes, cf_dib_bytes) with zero pip deps."""
        if not self._ok or not jpeg_bytes:
            return (jpeg_bytes if want_jpeg else None), None
        rot_code = {90: 1, 180: 2, 270: 3}.get(int(rotate_deg) % 360, 0)
        if not want_dib and rot_code == 0:
            return jpeg_bytes, None
        in_stream = self._bytes_to_stream(jpeg_bytes)
        if not in_stream:
            return (jpeg_bytes if want_jpeg else None), None
        src_bmp = ctypes.c_void_p()
        jpg_out: Optional[bytes] = jpeg_bytes if (want_jpeg and rot_code == 0) else None
        dib_out: Optional[bytes] = None
        try:
            if self._gdi.GdipCreateBitmapFromStream(in_stream, ctypes.byref(src_bmp)) != 0:
                return jpg_out, None
            if rot_code:
                self._gdi.GdipImageRotateFlip(src_bmp, rot_code)
            if want_jpeg and rot_code != 0:
                js = ctypes.c_void_p()
                try:
                    if self._ole.CreateStreamOnHGlobal(None, True, ctypes.byref(js)) == 0:
                        if self._gdi.GdipSaveImageToStream(src_bmp, js, ctypes.byref(_CLSID_JPEG), None) == 0:
                            hm = wintypes.HGLOBAL()
                            if self._ole.GetHGlobalFromStream(js, ctypes.byref(hm)) == 0 and hm.value:
                                sz = int(self._k32.GlobalSize(hm))
                                p = self._k32.GlobalLock(hm)
                                if p and sz > 0:
                                    jpg_out = ctypes.string_at(p, sz)
                                if p:
                                    self._k32.GlobalUnlock(hm)
                finally:
                    self._release_stream(js)
            if want_dib:
                bs = ctypes.c_void_p()
                try:
                    if self._ole.CreateStreamOnHGlobal(None, True, ctypes.byref(bs)) == 0:
                        if self._gdi.GdipSaveImageToStream(src_bmp, bs, ctypes.byref(_CLSID_BMP), None) == 0:
                            hm = wintypes.HGLOBAL()
                            if self._ole.GetHGlobalFromStream(bs, ctypes.byref(hm)) == 0 and hm.value:
                                sz = int(self._k32.GlobalSize(hm))
                                p = self._k32.GlobalLock(hm)
                                if p and sz > 14:
                                    # Strip 14-byte BITMAPFILEHEADER -> pure CF_DIB payload
                                    raw_bmp = ctypes.string_at(p, sz)
                                    dib_out = raw_bmp[14:]
                                if p:
                                    self._k32.GlobalUnlock(hm)
                finally:
                    self._release_stream(bs)
        finally:
            if src_bmp.value:
                self._gdi.GdipDisposeImage(src_bmp)
            self._release_stream(in_stream)
        return jpg_out, dib_out

    def close(self) -> None:
        if self._ok:
            try:
                self._gdi.GdiplusShutdown(self._token)
            except Exception:
                pass
            self._ok = False


from fastroller_obs import ObsBridge


class _UnityCaptureSender:
    """Direct pure-ctypes client for schellingb/UnityCapture shared-memory webcam device #0."""

    def __init__(self, cap_num: int = 0) -> None:
        self._cap_num = cap_num
        self._k32 = ctypes.WinDLL("kernel32") if sys.platform == "win32" else None
        self._h_mutex = None
        self._h_want = None
        self._h_sent = None
        self._h_map = None
        self._ptr = None
        if self._k32 is not None:
            self._k32.OpenMutexA.argtypes = (wintypes.DWORD, wintypes.BOOL, ctypes.c_char_p)
            self._k32.OpenMutexA.restype = wintypes.HANDLE
            self._k32.CreateEventA.argtypes = (ctypes.c_void_p, wintypes.BOOL, wintypes.BOOL, ctypes.c_char_p)
            self._k32.CreateEventA.restype = wintypes.HANDLE
            self._k32.OpenEventA.argtypes = (wintypes.DWORD, wintypes.BOOL, ctypes.c_char_p)
            self._k32.OpenEventA.restype = wintypes.HANDLE
            self._k32.OpenFileMappingA.argtypes = (wintypes.DWORD, wintypes.BOOL, ctypes.c_char_p)
            self._k32.OpenFileMappingA.restype = wintypes.HANDLE
            self._k32.MapViewOfFile.argtypes = (wintypes.HANDLE, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, ctypes.c_size_t)
            self._k32.MapViewOfFile.restype = ctypes.c_void_p
            self._k32.UnmapViewOfFile.argtypes = (ctypes.c_void_p,)
            self._k32.CloseHandle.argtypes = (wintypes.HANDLE,)
            self._k32.SetEvent.argtypes = (wintypes.HANDLE,)
            self._k32.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)
            self._k32.ReleaseMutex.argtypes = (wintypes.HANDLE,)

    def _open(self) -> bool:
        if self._ptr:
            return True
        if self._k32 is None:
            return False
        # UnityCapture omits the suffix for the first device.
        ch = bytes([48+self._cap_num]) if self._cap_num else b""
        if not self._h_mutex:
            self._h_mutex = self._k32.OpenMutexA(_SYNCHRONIZE | 1, False, b"UnityCapture_Mutx" + ch)
            if not self._h_mutex:
                return False
        if self._k32.WaitForSingleObject(self._h_mutex, 500) not in (0,128):
            return False
        try:
            if not self._h_want:
                self._h_want = self._k32.CreateEventA(None, False, False, b"UnityCapture_Want" + ch)
                if not self._h_want:
                    return False
            if not self._h_sent:
                self._h_sent = self._k32.OpenEventA(_EVENT_MODIFY_STATE, False, b"UnityCapture_Sent" + ch)
                if not self._h_sent:
                    return False
            if not self._h_map:
                self._h_map = self._k32.OpenFileMappingA(_FILE_MAP_WRITE, False, b"UnityCapture_Data" + ch)
                if not self._h_map:
                    return False
            self._ptr = self._k32.MapViewOfFile(self._h_map, _FILE_MAP_WRITE, 0, 0, 0)
            if not self._ptr:
                return False
            return True
        finally:
            self._k32.ReleaseMutex(self._h_mutex)

    def send_rgba(self, w: int, h: int, rgba: bytes, mirror: bool = False) -> bool:
        if not self._open():
            return False
        data_sz = len(rgba)
        max_sz = struct.unpack_from("<I", ctypes.string_at(self._ptr, 4), 0)[0]
        if max_sz < data_sz or data_sz == 0:
            return False
        hdr = struct.pack(
            "<Iiiiiiii",
            max_sz,
            w,
            h,
            w,  # stride in pixels (RGBAInStride)
            _UC_FORMAT_UINT8,
            _UC_RESIZE_LINEAR,
            _UC_MIRROR_HORIZONTAL if mirror else _UC_MIRROR_DISABLED,
            2000,
        )
        if self._k32.WaitForSingleObject(self._h_mutex, 200) not in (0,128):
            return False
        try:
            ctypes.memmove(self._ptr, hdr, _UC_HDR_SIZE)
            ctypes.memmove(self._ptr + _UC_HDR_SIZE, rgba, data_sz)
        finally:
            self._k32.ReleaseMutex(self._h_mutex)
        self._k32.SetEvent(self._h_sent)
        return True

    def is_consumer_active(self) -> bool:
        return bool(self._ptr) or self._open()

    def photo_to_jpeg_and_dib(
        self,
        jpeg_bytes: bytes,
        rotate_deg: int = 0,
        want_jpeg: bool = True,
        want_dib: bool = True,
    ) -> Tuple[Optional[bytes], Optional[bytes]]:
        """Decode photo JPEG, optionally rotate, and export (jpeg_bytes, cf_dib_bytes) with zero pip deps."""
        if not self._ok or not jpeg_bytes:
            return (jpeg_bytes if want_jpeg else None), None
        rot_code = {90: 1, 180: 2, 270: 3}.get(int(rotate_deg) % 360, 0)
        if not want_dib and rot_code == 0:
            return jpeg_bytes, None
        in_stream = self._bytes_to_stream(jpeg_bytes)
        if not in_stream:
            return (jpeg_bytes if want_jpeg else None), None
        src_bmp = ctypes.c_void_p()
        jpg_out: Optional[bytes] = jpeg_bytes if (want_jpeg and rot_code == 0) else None
        dib_out: Optional[bytes] = None
        try:
            if self._gdi.GdipCreateBitmapFromStream(in_stream, ctypes.byref(src_bmp)) != 0:
                return jpg_out, None
            if rot_code:
                self._gdi.GdipImageRotateFlip(src_bmp, rot_code)
            if want_jpeg and rot_code != 0:
                js = ctypes.c_void_p()
                try:
                    if self._ole.CreateStreamOnHGlobal(None, True, ctypes.byref(js)) == 0:
                        if self._gdi.GdipSaveImageToStream(src_bmp, js, ctypes.byref(_CLSID_JPEG), None) == 0:
                            hm = wintypes.HGLOBAL()
                            if self._ole.GetHGlobalFromStream(js, ctypes.byref(hm)) == 0 and hm.value:
                                sz = int(self._k32.GlobalSize(hm))
                                p = self._k32.GlobalLock(hm)
                                if p and sz > 0:
                                    jpg_out = ctypes.string_at(p, sz)
                                if p:
                                    self._k32.GlobalUnlock(hm)
                finally:
                    self._release_stream(js)
            if want_dib:
                bs = ctypes.c_void_p()
                try:
                    if self._ole.CreateStreamOnHGlobal(None, True, ctypes.byref(bs)) == 0:
                        if self._gdi.GdipSaveImageToStream(src_bmp, bs, ctypes.byref(_CLSID_BMP), None) == 0:
                            hm = wintypes.HGLOBAL()
                            if self._ole.GetHGlobalFromStream(bs, ctypes.byref(hm)) == 0 and hm.value:
                                sz = int(self._k32.GlobalSize(hm))
                                p = self._k32.GlobalLock(hm)
                                if p and sz > 14:
                                    # Strip 14-byte BITMAPFILEHEADER -> pure CF_DIB payload
                                    raw_bmp = ctypes.string_at(p, sz)
                                    dib_out = raw_bmp[14:]
                                if p:
                                    self._k32.GlobalUnlock(hm)
                finally:
                    self._release_stream(bs)
        finally:
            if src_bmp.value:
                self._gdi.GdipDisposeImage(src_bmp)
            self._release_stream(in_stream)
        return jpg_out, dib_out

    def close(self) -> None:
        if self._k32 is None:
            return
        if self._ptr:
            self._k32.UnmapViewOfFile(self._ptr)
            self._ptr = None
        for attr in ("_h_map", "_h_sent", "_h_want", "_h_mutex"):
            h = getattr(self, attr)
            if h:
                self._k32.CloseHandle(h)
                setattr(self, attr, None)


class CamReceiver:
    """Background webcam receiver: TCP port 3147 -> Unity Capture + MJPEG HTTP + Tkinter preview."""

    def __init__(self) -> None:
        self._stop_ev = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._sock_lock = threading.Lock()
        self._sock: Optional[socket.socket] = None
        self._httpd: Optional[http.server.ThreadingHTTPServer] = None
        self._http_thread: Optional[threading.Thread] = None
        self._frame_cond = threading.Condition()
        self._latest_jpg: bytes = b""
        self._latest_seq: int = 0
        self.preview_png: Optional[bytes] = None
        self.preview_seq: int = 0
        self.running: bool = False
        self.status_text: str = "Webcam off"
        self.fps: int = 0
        self.width: int = 0
        self.height: int = 0
        self.mirror: bool = True
        self.rotate_deg: int = 0
        self.auto_rotate_deg: int = 0
        self.phone_is_front: bool = True
        self.photo_save: bool = True
        self.photo_clip: bool = True
        self.photo_dir: str = default_photo_dir()
        self.last_photo_status: str = ""
        self.last_photo_path: str = ""
        self.last_photo_thumb_png: Optional[bytes] = None
        self.last_photo_seq: int = 0
        self._pending_snap_on_connect: bool = False
        self._snap_srv: Optional[socket.socket] = None
        self._snap_srv_thread: Optional[threading.Thread] = None
        self._snap_srv_stop = threading.Event()
        self.uc_active: bool = False
        self.want_preview: bool = True
        self._last_pv_ms: float = 0.0
        self._decoder = _GdiPlusDecoder()
        self._uc = _UnityCaptureSender(0)
        self.obs = ObsBridge()

    def start(self, host: str, adb_path: str = "", serial: str = "", port: int = CAM_REMOTE_PORT,
              resolution: Tuple[int, int] = (1280, 720), front: bool = True) -> None:
        self.stop()
        self._stop_ev.clear()
        self.running = True
        self.fps = 0
        self.status_text = "Connecting webcam..."
        self._start_http()
        t = threading.Thread(
            target=self._loop,
            args=(host, adb_path, serial, port, resolution, front),
            daemon=True,
            name="FastrollerCamRx",
        )
        self._thread = t
        t.start()

    def send_cmd(self, line: str) -> None:
        data = (line.strip() + "\n").encode("utf-8")
        with self._sock_lock:
            s = self._sock
        if s is not None:
            try:
                s.sendall(data)
            except OSError:
                pass

    def set_resolution(self, w: int, h: int) -> None:
        self.send_cmd(f"RES {int(w)} {int(h)}")

    def set_camera(self, front: bool) -> None:
        self.send_cmd("CAM front" if front else "CAM back")

    def set_torch(self, on: bool) -> None:
        self.send_cmd("TORCH on" if on else "TORCH off")

    def snap_photo(self) -> None:
        self.send_cmd("SNAP")

    def request_snap_on_connect(self) -> None:
        self._pending_snap_on_connect = True

    def start_snap_server(self) -> None:
        """Listen on TCP 3149 for instant unsolicited phone->PC snaps (works even when Webcam is OFF)."""
        if self._snap_srv is not None:
            return
        self._snap_srv_stop.clear()
        try:
            srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            srv.bind(("0.0.0.0", SNAP_DROP_PORT))
            srv.listen(4)
            srv.settimeout(0.8)
            self._snap_srv = srv
        except OSError:
            self._snap_srv = None
            return

        def _serve() -> None:
            while not self._snap_srv_stop.is_set() and self._snap_srv is not None:
                try:
                    conn, _addr = self._snap_srv.accept()
                except socket.timeout:
                    continue
                except OSError:
                    break
                threading.Thread(target=self._handle_incoming_snap_conn, args=(conn,), daemon=True, name="FastrollerSnapDrop").start()

        t = threading.Thread(target=_serve, daemon=True, name="FastrollerSnapSrv")
        self._snap_srv_thread = t
        t.start()

    def stop_snap_server(self) -> None:
        self._snap_srv_stop.set()
        s = self._snap_srv
        self._snap_srv = None
        if s is not None:
            try:
                s.close()
            except OSError:
                pass

    def _handle_incoming_snap_conn(self, conn: socket.socket) -> None:
        try:
            conn.settimeout(5.0)
            while True:
                hdr = self._recv_exact_sock(conn, 12)
                if hdr is None:
                    break
                sig, a, b = struct.unpack(">4sII", hdr)
                if sig == b"FROT":
                    self.auto_rotate_deg = int(a) % 360
                    self.phone_is_front = bool(b)
                    continue
                if sig == b"FSNP":
                    if b == 0 or b > 32 * 1024 * 1024:
                        break
                    pjpg = self._recv_exact_sock(conn, b)
                    if pjpg is None:
                        break
                    self._handle_photo_snap(pjpg)
                    break
                break
        except OSError:
            pass
        finally:
            try:
                conn.close()
            except OSError:
                pass

    @staticmethod
    def _recv_exact_sock(sock: socket.socket, n: int) -> Optional[bytes]:
        buf = bytearray()
        while len(buf) < n:
            chunk = sock.recv(n - len(buf))
            if not chunk:
                return None
            buf.extend(chunk)
        return bytes(buf) if len(buf) == n else None

    def snap_once(self, host: str, adb_path: str = "", serial: str = "",
                  resolution: Tuple[int, int] = (1280, 720), front: bool = True) -> None:
        """One-shot PC->phone photo snap over port 3151 WITHOUT starting webcam streaming."""
        def _worker() -> None:
            if host in ("127.0.0.1", "localhost") and adb_path:
                base = [adb_path] + (["-s", serial] if serial and serial != "auto" else [])
                flags = 0x08000000 if sys.platform == "win32" else 0
                for args in (
                    base + ["forward", f"tcp:{SNAP_REMOTE_PORT}", f"tcp:{SNAP_REMOTE_PORT}"],
                    base + ["reverse", f"tcp:{SNAP_DROP_PORT}", f"tcp:{SNAP_DROP_PORT}"],
                ):
                    try:
                        subprocess.run(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=3, creationflags=flags)
                    except Exception:
                        pass
            sock = None
            try:
                sock = socket.create_connection((host, SNAP_REMOTE_PORT), timeout=2.5)
                sock.settimeout(8.0)
                sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                cam_arg = "front" if front else "back"
                sock.sendall(f"RES {int(resolution[0])} {int(resolution[1])}\nCAM {cam_arg}\nSNAP_ONCE\n".encode("utf-8"))
                self._handle_incoming_snap_conn(sock)
                sock = None
            except OSError:
                self.last_photo_status = "Open Fastroller on phone first (port 3151 unreachable)"
                self.last_photo_path = ""
                self.last_photo_thumb_png = None
                self.last_photo_seq += 1
            finally:
                if sock is not None:
                    try:
                        sock.close()
                    except OSError:
                        pass

        threading.Thread(target=_worker, daemon=True, name="FastrollerSnapOnce").start()

    def _handle_photo_snap(self, jpg: bytes) -> None:
        want_save = bool(self.photo_save)
        want_clip = bool(self.photo_clip)
        if not want_save and not want_clip:
            self.last_photo_status = "Enable Save to Folder or Copy to Clipboard first!"
            self.last_photo_path = ""
            self.last_photo_thumb_png = None
            self.last_photo_seq += 1
            return
        eff_rot = (self.auto_rotate_deg + self.rotate_deg) % 360
        jpg_out, dib_out = self._decoder.photo_to_jpeg_and_dib(
            jpg, rotate_deg=eff_rot, want_jpeg=want_save, want_dib=want_clip,
        )
        # Generate crisp thumbnail for Snipping-Tool-style toast notification
        try:
            _w, _h, _rgba, thumb_png = self._decoder.decode_rgba_and_preview(
                jpg, want_rgba=False, want_preview=True, preview_w=120, preview_h=78,
                mirror=bool(self.phone_is_front and self.mirror), rotate_deg=eff_rot,
            )
            self.last_photo_thumb_png = thumb_png
        except Exception:
            self.last_photo_thumb_png = None
        parts = []
        saved_name = ""
        self.last_photo_path = ""
        if want_save and jpg_out:
            try:
                out_dir = (self.photo_dir or default_photo_dir()).strip()
                os.makedirs(out_dir, exist_ok=True)
                stamp = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
                base = f"Fastroller_{stamp}"
                path = os.path.join(out_dir, f"{base}.jpg")
                idx = 1
                while os.path.exists(path):
                    path = os.path.join(out_dir, f"{base}_{idx}.jpg")
                    idx += 1
                with open(path, "wb") as f:
                    f.write(jpg_out)
                self.last_photo_path = path
                saved_name = os.path.basename(path)
                parts.append("Saved")
            except OSError as exc:
                parts.append(f"Save error: {exc}")
        if want_clip and dib_out:
            if copy_dib_to_clipboard(dib_out):
                parts.append("Copied (Ctrl+V)")
            else:
                parts.append("Clipboard busy")
        tag = " + ".join(parts) if parts else "Done"
        self.last_photo_status = f"{saved_name + ' — ' if saved_name else ''}{tag} ✓"
        self.last_photo_seq += 1

    def stop(self) -> None:
        self._stop_ev.set()
        self.running = False
        with self._sock_lock:
            s = self._sock
            self._sock = None
        if s is not None:
            try:
                s.close()
            except OSError:
                pass
        t = self._thread
        self._thread = None
        if t is not None and t.is_alive() and t is not threading.current_thread():
            t.join(timeout=0.8)
        self._stop_http()
        self._uc.close()
        self.uc_active = False
        self.fps = 0
        self.status_text = "Webcam off"
        with self._frame_cond:
            self._frame_cond.notify_all()

    def _start_http(self) -> None:
        if self._httpd is not None:
            return
        rx = self

        class _Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, _fmt, *_args) -> None:
                pass

            def do_GET(self) -> None:
                if self.path.startswith("/cam"):
                    self.send_response(200)
                    self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=frame")
                    self.send_header("Cache-Control", "no-store")
                    self.end_headers()
                    last_s = 0
                    while not rx._stop_ev.is_set():
                        with rx._frame_cond:
                            while not rx._stop_ev.is_set() and (rx._latest_seq == last_s or not rx._latest_jpg):
                                rx._frame_cond.wait(timeout=0.5)
                            jpg = rx._latest_jpg
                            seq = rx._latest_seq
                        if rx._stop_ev.is_set() or not jpg:
                            break
                        last_s = seq
                        try:
                            hdr = (
                                b"--frame\r\n"
                                b"Content-Type: image/jpeg\r\n"
                                + f"Content-Length: {len(jpg)}\r\n\r\n".encode("ascii")
                            )
                            self.wfile.write(hdr + jpg + b"\r\n")
                        except OSError:
                            break
                    return
                html = b"<html><body style='margin:0;background:#000;display:flex;justify-content:center;align-items:center;height:100vh'><img src='/cam' style='max-width:100%;max-height:100%'/></body></html>"
                self.send_response(200)
                self.send_header("Content-Type", "text/html")
                self.send_header("Content-Length", str(len(html)))
                self.end_headers()
                try:
                    self.wfile.write(html)
                except OSError:
                    pass

        class _Reuse(http.server.ThreadingHTTPServer):
            allow_reuse_address = True

        try:
            self._httpd = _Reuse(("127.0.0.1", CAM_HTTP_PORT), _Handler)
            self._http_thread = threading.Thread(target=self._httpd.serve_forever, daemon=True, name="FastrollerCamHTTP")
            self._http_thread.start()
        except OSError:
            self._httpd = None
            self._http_thread = None

    def _stop_http(self) -> None:
        if self._httpd is not None:
            try:
                self._httpd.shutdown()
                self._httpd.server_close()
            except Exception:
                pass
            self._httpd = None
        self._http_thread = None

    def _recv_exact(self, sock: socket.socket, n: int) -> Optional[bytes]:
        buf = bytearray()
        while len(buf) < n and not self._stop_ev.is_set():
            chunk = sock.recv(n - len(buf))
            if not chunk:
                return None
            buf.extend(chunk)
        return bytes(buf) if len(buf) == n else None

    def _loop(self, host: str, adb_path: str, serial: str, port: int,
              resolution: Tuple[int, int], front: bool) -> None:
        while not self._stop_ev.is_set():
            if host in ("127.0.0.1", "localhost") and adb_path:
                try:
                    cmd = [adb_path]
                    if serial and serial != "auto":
                        cmd += ["-s", serial]
                    flags = 0x08000000 if sys.platform == "win32" else 0
                    subprocess.run(cmd + ["forward", f"tcp:{port}", f"tcp:{CAM_REMOTE_PORT}"],
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=3, creationflags=flags)
                    subprocess.run(cmd + ["reverse", f"tcp:{SNAP_DROP_PORT}", f"tcp:{SNAP_DROP_PORT}"],
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=3, creationflags=flags)
                except Exception:
                    pass
            sock = None
            try:
                sock = socket.create_connection((host, port), timeout=2.0)
                sock.settimeout(3.0)
                sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                try:
                    sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 256 * 1024)
                except OSError:
                    pass
                with self._sock_lock:
                    self._sock = sock
                # Push initial resolution & camera choice
                self.set_camera(front)
                self.set_resolution(resolution[0], resolution[1])
                self.status_text = "Waiting for camera frames..."
                f_count = 0
                f_t0 = time.perf_counter()
                while not self._stop_ev.is_set():
                    hdr = self._recv_exact(sock, 12)
                    if hdr is None:
                        break
                    sig, _seq, jpg_len = struct.unpack(">4sII", hdr)
                    if sig == b"FROT":
                        self.auto_rotate_deg = int(_seq) % 360
                        self.phone_is_front = bool(jpg_len)
                        self._last_pv_ms = 0.0
                        continue
                    if sig == b"FSNP":
                        if jpg_len == 0 or jpg_len > 32 * 1024 * 1024:
                            break
                        pjpg = self._recv_exact(sock, jpg_len)
                        if pjpg is None:
                            break
                        self._handle_photo_snap(pjpg)
                        continue
                    if sig != b"FCAM" or jpg_len == 0 or jpg_len > 8 * 1024 * 1024:
                        break
                    jpg = self._recv_exact(sock, jpg_len)
                    if jpg is None:
                        break
                    if self._pending_snap_on_connect:
                        self._pending_snap_on_connect = False
                        self._handle_photo_snap(jpg)
                    with self._frame_cond:
                        self._latest_jpg = jpg
                        self._latest_seq += 1
                        self._frame_cond.notify_all()
                    now = time.perf_counter()
                    want_uc = self._uc.is_consumer_active()
                    want_pv = self.want_preview and (now - self._last_pv_ms >= 0.033)
                    if not self.obs.enabled and self.obs.queue is not None:
                        self.obs.close()
                    if want_uc or want_pv or self.obs.enabled:
                        # Always mirror front camera when mirror=True so user always faces themselves!
                        eff_rot = (self.auto_rotate_deg + self.rotate_deg) % 360
                        eff_mirror = bool(self.mirror) if self.phone_is_front else False
                        w, h, rgba, pv_png = self._decoder.decode_rgba_and_preview(
                            jpg, want_uc or self.obs.enabled, want_pv,
                            mirror=eff_mirror,
                            rotate_deg=eff_rot,
                        )
                        if w > 0 and h > 0:
                            self.width, self.height = w, h
                        if self.obs.enabled and rgba is not None:
                            self.obs.send(w,h,rgba)
                        if want_uc and rgba is not None:
                            # Already horizontally mirrored inside GDI+ above; keep UC mirror flag off to avoid double-flip
                            self.uc_active = self._uc.send_rgba(w, h, rgba, mirror=False)
                        else:
                            self.uc_active = want_uc
                        if want_pv and pv_png is not None:
                            self.preview_png = pv_png
                            self.preview_seq += 1
                            self._last_pv_ms = now
                    f_count += 1
                    if now - f_t0 >= 1.0:
                        self.fps = f_count
                        f_count = 0
                        f_t0 = now
                        uc_tag = " · Virtual Cam ON" if self.uc_active else ""
                        self.status_text = f"Live {self.width}×{self.height} · {self.fps} fps{uc_tag}"
            except OSError:
                if not self._stop_ev.is_set():
                    self.status_text = "Waiting for Cam tab on phone (port 3147)..."
                    self.fps = 0
                    self.uc_active = False
                    self._stop_ev.wait(1.0)
            finally:
                self.obs.close()
                with self._sock_lock:
                    if self._sock is sock:
                        self._sock = None
                if sock is not None:
                    try:
                        sock.close()
                    except OSError:
                        pass
