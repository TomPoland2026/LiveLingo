"""Two explicit Windows global shortcuts, active only during a pinned overlay session."""
from __future__ import annotations
import ctypes
from ctypes import wintypes
import sys
import threading

class OverlayHotkeys:
    KEYS={41:(0x77,"refresh"),42:(0x78,"stop")}  # F8 / F9
    def __init__(self,callback):
        self.callback=callback;self.done=threading.Event();self.started=threading.Event()
        self.registered=set();self.thread=None
    def start(self):
        if sys.platform!="win32":self.started.set();return
        self.thread=threading.Thread(target=self._run,daemon=True);self.thread.start()
        self.started.wait(.5)
    def _run(self):
        user=ctypes.windll.user32
        user.RegisterHotKey.argtypes=[wintypes.HWND,ctypes.c_int,wintypes.UINT,wintypes.UINT]
        user.RegisterHotKey.restype=wintypes.BOOL
        user.UnregisterHotKey.argtypes=[wintypes.HWND,ctypes.c_int]
        user.UnregisterHotKey.restype=wintypes.BOOL
        user.PeekMessageW.argtypes=[ctypes.POINTER(wintypes.MSG),wintypes.HWND,wintypes.UINT,wintypes.UINT,wintypes.UINT]
        user.PeekMessageW.restype=wintypes.BOOL
        msg=wintypes.MSG()
        ids=[]
        try:
            for ident,(vk,action) in self.KEYS.items():
                if user.RegisterHotKey(None,ident,0x4000|0x0001|0x0002,vk):
                    ids.append(ident);self.registered.add(action)
            self.started.set()
            while not self.done.wait(.055):
                while user.PeekMessageW(ctypes.byref(msg),None,0x0312,0x0312,1):
                    action=self.KEYS.get(int(msg.wParam))
                    if action and not self.done.is_set():self.callback(action[1])
        finally:
            self.started.set()
            for ident in ids:user.UnregisterHotKey(None,ident)
    def close(self):
        self.done.set()
        if self.thread:self.thread.join(.35)
