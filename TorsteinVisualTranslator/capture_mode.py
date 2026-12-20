"""Windows capture helpers: exclude layered overlays and verify by showing a color target."""
from __future__ import annotations
import ctypes
import sys
import time
from PIL import ImageGrab

PROBE_BASE=(35,129,79)
PROBE_MARK=(232,71,157)

def capture_screen(region):
    # Pillow/GDI SRCCOPY without CAPTUREBLT excludes layered windows when supported.
    return ImageGrab.grab(bbox=region,include_layered_windows=False)

def compositor_sync():
    if sys.platform=="win32":
        try:ctypes.windll.dwmapi.DwmFlush()
        except (OSError,AttributeError):pass

def color_matches(image,color,tolerance=10):
    # Center samples avoid the borders of windows and compositor rounding.
    if image.width<8 or image.height<8:return False
    points=[(x,y) for x in (image.width//4,image.width//2,3*image.width//4)
                   for y in (image.height//4,image.height//2,3*image.height//4)]
    return all(max(abs(int(p)-q) for p,q in zip(image.getpixel(pt)[:3],color))<=tolerance for pt in points)

def affinity(hwnd,mode):
    if sys.platform!="win32":return False
    u=ctypes.windll.user32
    u.SetWindowDisplayAffinity.argtypes=[ctypes.c_void_p,ctypes.c_uint]
    u.SetWindowDisplayAffinity.restype=ctypes.c_int
    return bool(u.SetWindowDisplayAffinity(hwnd,mode))
