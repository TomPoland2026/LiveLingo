"""One-shot screen translation sessions. A new capture occurs only on request."""
from __future__ import annotations
import threading

class PinRequests:
    def __init__(self):
        self._event=threading.Event()
        self._event.set()  # initial capture
    def request(self):
        self._event.set()
    def take(self,cancel):
        while not cancel.is_set():
            if self._event.wait(.1):
                self._event.clear()
                return not cancel.is_set()
        return False

def run_pinned_loop(cancel,requests,capture,translate,publish,failed):
    """Retain the GUI's previous overlay while idle, refreshing only on user command."""
    while requests.take(cancel):
        try:
            image=None
            while not cancel.is_set() and image is None:
                image=capture()
                if image is None:cancel.wait(.15)
            if cancel.is_set():break
            result=translate(image)
            if not cancel.is_set():publish(image,result)
        except Exception as error:
            if not cancel.is_set():failed(error)
