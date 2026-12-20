"""Windows-only API check; optional real GPU/desktop capture on hosted runners."""
import inspect
import os
from pathlib import Path
import sys
import time
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from windows_capture import WindowsCapture
from PIL import ImageGrab
assert "window_hwnd" in inspect.signature(WindowsCapture).parameters
assert "window" in inspect.signature(ImageGrab.grab).parameters
print("WGC and Pillow explicit-window APIs present.")
if "--probe" in sys.argv:
    import tkinter as tk
    from app import dpi_aware
    from fast_capture import WindowTarget,WgcStream,PillowStream,bounds_candidates,match_bounds
    import ctypes
    dpi_aware()
    root=tk.Tk();root.title("Torstein direct capture probe");root.geometry("420x230+100+100");root.configure(bg="#3377bb")
    root.update();root.lift();root.update()
    user=ctypes.windll.user32;user.GetAncestor.argtypes=[ctypes.c_void_p,ctypes.c_uint];user.GetAncestor.restype=ctypes.c_void_p
    target=WindowTarget(int(user.GetAncestor(root.winfo_id(),2)),os.getpid(),root.title())
    try:
        for cls in (WgcStream,PillowStream):
            stream=cls(target)
            try:
                stream.start();deadline=time.monotonic()+5
                while time.monotonic()<deadline:
                    root.update()
                    _,image=stream.get()
                    if image is not None:
                        pixel=image.getpixel((image.width//2,image.height//2))
                        if max(abs(x-y) for x,y in zip(pixel,(51,119,187)))<12:
                            rect=match_bounds(bounds_candidates(target),image.size)
                            print("Actual direct capture passed:",stream.name,image.size,pixel,"geometry:",rect)
                            break
                    time.sleep(.06)
                else:raise RuntimeError("No matching frame from virtual desktop")
            except Exception as e:print("Direct capture not verified on runner:",cls.__name__,e)
            finally:stream.close()
    finally:root.destroy()
