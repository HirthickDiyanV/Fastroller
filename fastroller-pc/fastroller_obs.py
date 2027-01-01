"""Optional OBS Virtual Camera producer. Use the locally installed OBS converter."""
import ctypes as ct
import mmap
import os
from pathlib import Path
import struct
import time


class ObsBridge:
    width, height = 1280, 720
    name = 'OBSVirtualCamVideo'

    def __init__(self):
        self.enabled = False
        self.status = 'Off'
        self.queue = self.ctx = self.converter = None
        self.retry = 0

    def open(self):
        home = Path(os.environ['ProgramFiles'])/'obs-studio'/'bin'/'64bit'
        dll = next(home.glob('swscale-*.dll'), None)
        if not dll:
            raise RuntimeError('Install OBS Studio in Program Files first')
        self.converter = lib = ct.CDLL(str(dll))
        ptr = ct.c_void_p
        integer = ct.c_int
        lib.sws_getContext.argtypes = [integer]*7 + [ptr]*3
        lib.sws_getContext.restype = ptr
        lib.sws_freeContext.argtypes = [ptr]
        lib.sws_scale.argtypes = [ptr,ptr,ptr,integer,integer,ptr,ptr]
        # Never take over an active OBS producer.
        size = self.width*self.height*3//2
        self.offsets = [96+i*(32+size) for i in range(3)]
        kernel = ct.WinDLL('kernel32',use_last_error=True)
        create = kernel.CreateFileMappingW
        create.argtypes = [ptr,ptr,ct.c_ulong,ct.c_ulong,ct.c_ulong,ct.c_wchar_p]
        create.restype = ptr
        length = self.offsets[-1]+32+size
        handle = create(-1,None,4,0,length,self.name)
        error = ct.get_last_error()
        if not handle:
            raise ct.WinError(error)
        try:
            if error==183:
                raise RuntimeError('Stop OBS virtual camera before enabling this output')
            self.queue = mmap.mmap(-1,length,tagname=self.name)
        finally:
            kernel.CloseHandle(ptr(handle))
        struct.pack_into('<9I4xQ',self.queue,0,0,0,1,*self.offsets,0,self.width,self.height,333333)
        self.seq = 0
        self.status = 'Waiting for frames'

    def send(self,w,h,rgba):
        if not self.enabled:
            self.close()
            return
        if time.monotonic()<self.retry:
            return
        try:
            if self.queue is None:
                self.open()
            if not self.ctx or self.source!=(w,h):
                if self.ctx:
                    self.converter.sws_freeContext(self.ctx)
                # FFmpeg AV_PIX_FMT_RGBA -> AV_PIX_FMT_NV12
                self.ctx = self.converter.sws_getContext(w,h,26,self.width,self.height,23,2,None,None,None)
                if not self.ctx:
                    raise RuntimeError('Cannot convert the camera frame')
                self.source=(w,h)
            if len(rgba)!=w*h*4:
                raise RuntimeError('Unexpected video stride')
            self.seq = (self.seq+1)&0xffffffff
            offset = self.offsets[self.seq%3]
            struct.pack_into('<I',self.queue,0,self.seq)
            addr = ct.cast(ct.c_char_p(rgba),ct.c_void_p).value
            dest = ct.addressof(ct.c_char.from_buffer(self.queue,offset+32))
            planes, strides = ct.c_void_p*4, ct.c_int*4
            rows = self.converter.sws_scale(self.ctx,planes(addr+4*w*(h-1)),strides(-4*w),0,h,
                    planes(dest,dest+self.width*self.height),strides(self.width,self.width))
            if rows!=self.height:
                raise RuntimeError('Incomplete frame')
            struct.pack_into('<Q',self.queue,offset,time.perf_counter_ns())
            struct.pack_into('<II',self.queue,4,self.seq,2)
            self.status='Sending 720p to OBS Virtual Camera'
        except Exception as exc:
            self.close()
            self.status=str(exc)
            self.retry=time.monotonic()+2

    def close(self):
        if self.queue is not None:
            struct.pack_into('<I',self.queue,8,3)
            self.queue.close()
            self.queue=None
        if self.ctx:
            self.converter.sws_freeContext(self.ctx)
            self.ctx=None
        self.status='Off'
