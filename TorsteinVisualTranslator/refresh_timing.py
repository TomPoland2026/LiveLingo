"""Shared scan timing: target interval, never build a backlog of old frames."""
from __future__ import annotations
import time

REFRESH_OPTIONS=("0,1 s","0,4 s","0,8 s","1,5 s","2,5 s","4 s")
DEFAULT_REFRESH=REFRESH_OPTIONS[0]

def refresh_period(value):
    if value not in REFRESH_OPTIONS:raise ValueError("Nieobsługiwany interwał odświeżania.")
    return float(value.split()[0].replace(",","."))

def next_delay(started,period,now=None):
    """Wait only for the remaining part of the interval; slow frames are not queued."""
    if now is None:now=time.monotonic()
    return max(.005,started+period-now)
