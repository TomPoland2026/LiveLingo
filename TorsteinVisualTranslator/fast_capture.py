"""Direct capture of an explicitly selected Windows application, independent of overlay."""
from __future__ import annotations
from dataclasses import dataclass
import ctypes
from ctypes import wintypes
import os
import sys
import threading
import time
from PIL import Image,ImageGrab

@dataclass(frozen=True)
class WindowTarget:
    hwnd:int
    pid:int
    title:str

def _user():
    if sys.platform!="win32":raise RuntimeError("Bezpośrednie przechwytywanie wymaga Windows.")
    u=ctypes.windll.user32
    u.IsWindow.argtypes=[wintypes.HWND];u.IsWindow.restype=wintypes.BOOL
    u.IsWindowVisible.argtypes=[wintypes.HWND];u.IsIconic.argtypes=[wintypes.HWND]
    u.GetWindowThreadProcessId.argtypes=[wintypes.HWND,ctypes.POINTER(wintypes.DWORD)]
    u.GetWindowTextLengthW.argtypes=[wintypes.HWND]
    u.GetWindowTextW.argtypes=[wintypes.HWND,wintypes.LPWSTR,ctypes.c_int]
    u.GetWindowRect.argtypes=[wintypes.HWND,ctypes.POINTER(wintypes.RECT)]
    u.GetClientRect.argtypes=[wintypes.HWND,ctypes.POINTER(wintypes.RECT)]
    u.ClientToScreen.argtypes=[wintypes.HWND,ctypes.POINTER(wintypes.POINT)]
    u.GetForegroundWindow.restype=wintypes.HWND
    u.SetForegroundWindow.argtypes=[wintypes.HWND]
    return u

def get_pid(u,hwnd):
    pid=wintypes.DWORD()
    u.GetWindowThreadProcessId(hwnd,ctypes.byref(pid))
    return pid.value

def list_windows():
    u=_user();out=[]
    enum_type=ctypes.WINFUNCTYPE(wintypes.BOOL,wintypes.HWND,wintypes.LPARAM)
    @enum_type
    def visit(hwnd,_):
        if not u.IsWindowVisible(hwnd) or u.IsIconic(hwnd):return True
        pid=get_pid(u,hwnd)
        if not pid or pid==os.getpid():return True
        size=u.GetWindowTextLengthW(hwnd)
        if size<=0:return True
        title=ctypes.create_unicode_buffer(size+1);u.GetWindowTextW(hwnd,title,len(title))
        if title.value.strip():out.append(WindowTarget(int(hwnd),pid,title.value.strip()))
        return True
    u.EnumWindows.argtypes=[enum_type,wintypes.LPARAM];u.EnumWindows.restype=wintypes.BOOL
    u.EnumWindows(visit,0)
    return sorted(out,key=lambda item:item.title.casefold())

def target_exists(target):
    u=_user()
    return bool(u.IsWindow(target.hwnd) and get_pid(u,target.hwnd)==target.pid)

def target_active(target):
    u=_user()
    return target_exists(target) and not u.IsIconic(target.hwnd) and u.IsWindowVisible(target.hwnd) and int(u.GetForegroundWindow() or 0)==target.hwnd

def activate(target):
    if target_exists(target):_user().SetForegroundWindow(target.hwnd)

def bounds_candidates(target):
    u=_user();r=wintypes.RECT();bounds=[]
    try:
        # DWM extended frame bounds excludes invisible resize margins.
        d=ctypes.windll.dwmapi
        d.DwmGetWindowAttribute.argtypes=[wintypes.HWND,wintypes.DWORD,ctypes.c_void_p,wintypes.DWORD]
        d.DwmGetWindowAttribute.restype=ctypes.c_long
        if d.DwmGetWindowAttribute(target.hwnd,9,ctypes.byref(r),ctypes.sizeof(r))==0:
            bounds.append((r.left,r.top,r.right,r.bottom))
    except (OSError,AttributeError):pass
    if u.GetWindowRect(target.hwnd,ctypes.byref(r)):
        bounds.append((r.left,r.top,r.right,r.bottom))
    # Pillow's HWND capture can be the client area rather than the decorated frame.
    if u.GetClientRect(target.hwnd,ctypes.byref(r)):
        origin=wintypes.POINT(r.left,r.top)
        end=wintypes.POINT(r.right,r.bottom)
        if u.ClientToScreen(target.hwnd,ctypes.byref(origin)) and u.ClientToScreen(target.hwnd,ctypes.byref(end)):
            bounds.append((origin.x,origin.y,end.x,end.y))
    bounds=[b for b in bounds if b[2]-b[0]>0 and b[3]-b[1]>0]
    if not bounds:raise RuntimeError("Nie można odczytać wymiarów okna.")
    return bounds

def match_bounds(candidates,size):
    """Frame-to-screen alignment; reject large coordinate discrepancies."""
    w,h=size
    def cost(b):return abs(b[2]-b[0]-w)+abs(b[3]-b[1]-h)
    best=min(candidates,key=cost)
    if abs(best[2]-best[0]-w)>max(24,w*.04) or abs(best[3]-best[1]-h)>max(24,h*.04):
        raise RuntimeError("Wymiary przechwyconego obrazu nie pasują do okna. Użyj trybu okna bez ramek.")
    x,y,_,_=best
    # Pixel dimensions from the capture are authoritative; DWM gives its position.
    return x,y,x+w,y+h

def bgra_image(frame):
    # Copy out of the native mapped buffer while the callback owns it.
    arr=frame.frame_buffer
    if tuple(arr.shape)!=(frame.height,frame.width,4):raise ValueError("Nieprawidłowy format klatki WGC.")
    return Image.frombytes("RGB",(frame.width,frame.height),arr.tobytes(),"raw","BGRX")

class LatestFrame:
    """A single-slot mailbox. Old frames are overwritten, never queued for OCR."""
    def __init__(self):
        self.lock=threading.Lock();self.seq=0;self.image=None;self.closed=False;self.error=None
    def publish(self,image):
        with self.lock:
            self.seq+=1;self.image=image
    def snapshot(self):
        with self.lock:return self.seq,self.image,self.closed,self.error
    def finish(self,error=None):
        with self.lock:self.closed=True;self.error=error

class WgcStream:
    name="Windows Graphics Capture"
    def __init__(self,target,min_interval=.10):
        self.min_interval=min_interval
        self.target=target;self.mailbox=LatestFrame();self.control=None;self.capture=None;self.last=0.0
    def start(self):
        from windows_capture import WindowsCapture
        # The HWND is exact; never select another window by title.
        self.capture=WindowsCapture(cursor_capture=False,draw_border=None,window_hwnd=self.target.hwnd)
        @self.capture.event
        def on_frame_arrived(frame,capture_control):
            now=time.monotonic()
            if now-self.last<self.min_interval:return
            self.last=now
            try:self.mailbox.publish(bgra_image(frame))
            except Exception as e:self.mailbox.finish(str(e));capture_control.stop()
        @self.capture.event
        def on_closed():self.mailbox.finish()
        self.control=self.capture.start_free_threaded()
    def get(self):
        seq,image,closed,error=self.mailbox.snapshot()
        if error:raise RuntimeError(error)
        if closed:raise RuntimeError("Przechwytywanie WGC zakończyło się.")
        return seq,image
    def close(self):
        if self.control:
            try:self.control.stop()
            except Exception:pass
            self.control=None

class PillowStream:
    """Fallback uses direct window capture, not a desktop grab."""
    name="Przechwytywanie okna (zgodność)"
    def __init__(self,target):self.target=target;self.seq=0
    def start(self):pass
    def get(self):
        image=ImageGrab.grab(window=self.target.hwnd).convert("RGB")
        if image.width<8 or image.height<8:raise RuntimeError("Okno nie udostępnia obrazu.")
        if all(lo==hi==0 for lo,hi in image.getextrema()):
            raise RuntimeError("Okno zwróciło czarny obraz. Użyj okna bez ramek lub innego trybu.")
        self.seq+=1
        return self.seq,image
    def close(self):pass
