"""Bounded FIFO for continuous reading; classic mode still replaces waiting work."""
from collections import deque
from threading import Condition

class VoiceQueue:
    def __init__(self,capacity=24):
        self.capacity=capacity;self.items=deque();self.generation=0;self.closed=False;self.cv=Condition()
    def put(self,item,ordered=False):
        with self.cv:
            if self.closed:return False
            if not ordered:
                self.generation+=1;self.items.clear()
            if len(self.items)>=self.capacity:return False
            self.items.append((self.generation,item));self.cv.notify()
            return True
    def get(self):
        with self.cv:
            self.cv.wait_for(lambda:self.items or self.closed)
            return self.items.popleft() if self.items else None
    def valid(self,generation):
        with self.cv:return self.generation==generation and not self.closed
    def cancel(self):
        with self.cv:self.generation+=1;self.items.clear()
    def close(self):
        with self.cv:self.closed=True;self.items.clear();self.cv.notify_all()
