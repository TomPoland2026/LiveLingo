"""Latest-frame OCR producer and independent translation consumer for window mode."""
from __future__ import annotations
import hashlib
import threading
import time
from fast_capture import WgcStream,PillowStream,target_exists,target_active,bounds_candidates,match_bounds,LatestFrame
from fast_translate import LiveTranslations
from native_ocr import NativeEngine
from steady_overlay import SteadyRows
from incremental_ocr import IncrementalOCR
from visual_core import Translator,normalize_lines,render

def run_window(cancel,target,source,destination,ocr,style,publish,status,translator=None,period=.10):
    # Capture and OCR only hold the newest frame. No stale frame FIFO.
    recognized=LatestFrame()
    producer_stop=threading.Event()
    class ProducerCancel:
        def is_set(self):return cancel.is_set() or producer_stop.is_set()
        def wait(self,seconds):return producer_stop.wait(seconds) or cancel.is_set()
    capture_cancel=ProducerCancel()
    def produce():
        stream=None
        def fallback(reason):
            nonlocal stream
            if stream:stream.close()
            stream=PillowStream(target);stream.start()
            status("Szybkie OCR • przechwytywanie okna (zgodność): "+str(reason))
        try:
            try:
                stream=WgcStream(target,min_interval=max(.075,period-.025));stream.start()
                status(f"Szybkie OCR • WGC • cel {period:.1f} s • Ctrl+Alt+F9: zatrzymaj")
            except Exception as e:fallback(e)
            last_digest=None;active_since=None;last_seq=-1;recheck=False;next_read=0.0
            incremental=IncrementalOCR(enabled=True)
            with NativeEngine(ocr,capture_cancel) as engine:
                while not capture_cancel.is_set():
                    if not target_exists(target):raise RuntimeError("Wybrane okno zostało zamknięte.")
                    if not target_active(target):
                        active_since=None;capture_cancel.wait(.08);continue
                    now=time.monotonic()
                    if active_since is None:active_since=now
                    if now<next_read:capture_cancel.wait(min(.03,max(.005,next_read-now)));continue
                    next_read=now+period
                    try:seq,image=stream.get()
                    except Exception as e:
                        if not isinstance(stream,WgcStream):raise
                        fallback(e);last_seq=-1;last_digest=None;continue
                    if image is None:
                        if now-active_since>3 and isinstance(stream,WgcStream):
                            fallback("WGC nie zwróciło klatki.");last_seq=-1;last_digest=None
                        capture_cancel.wait(.04);continue
                    if seq==last_seq and not recheck:
                        next_read=now+min(.025,period);capture_cancel.wait(min(.025,period));continue
                    digest=hashlib.blake2b(image.tobytes(),digest_size=12).digest()
                    if digest==last_digest and not recheck:
                        last_seq=seq;continue
                    # A second read of a static changed frame tolerates an isolated OCR miss.
                    try:match_bounds(bounds_candidates(target),image.size)
                    except RuntimeError:
                        capture_cancel.wait(.15);continue
                    last_seq=seq;followup=recheck and digest==last_digest;recheck=digest!=last_digest;last_digest=digest
                    lines=incremental.recognize(engine,image,force=followup)
                    if capture_cancel.is_set():break
                    recognized.publish((image,lines[:80],max(0,len(lines)-80)))
                    # next_read was set before capture; do not add another delay after OCR.
        except Exception as e:
            if not capture_cancel.is_set():recognized.finish(str(e))
        finally:
            if stream:stream.close()
            # Preserve a specific failure already reported to the consumer.
            if not recognized.snapshot()[2]:recognized.finish()
    worker=threading.Thread(target=produce,daemon=True);worker.start()
    scheduler=LiveTranslations(translator or Translator(source,destination),capture_cancel)
    steady=SteadyRows();tiles={};revision=-1;fingerprint=None;current=None;size=None
    try:
        while not cancel.is_set():
            seq,snapshot,closed,error=recognized.snapshot()
            if closed:
                if error:raise RuntimeError(error)
                break
            if not target_active(target):
                cancel.wait(.06);continue
            updated=snapshot is not None and seq!=revision
            if updated:
                revision=seq;current=snapshot
                image,lines,skipped=current
                if image.size!=size:
                    size=image.size;steady=SteadyRows();tiles.clear();fingerprint=None
                scheduler.set_lines(lines)
            if current is None:cancel.wait(.035);continue
            rows,pending=scheduler.poll()
            key=(tuple((row.line.text,row.line.box,row.translation,row.error) for row in rows),pending)
            if updated or key!=fingerprint:
                fingerprint=key
                # Commit partial successes, so a newer OCR snapshot cannot erase them.
                if pending:
                    visible=steady.partial(rows);steady.committed=visible
                else:visible=steady.complete(rows)
                image,lines,skipped=current
                result=render(image,visible,style,skipped,tile_cache=tiles)
                result.rows=rows
                publish(image,result,pending)
            cancel.wait(.035)
    finally:
        producer_stop.set()
        scheduler.close()
        # If capture failed or window closed, producer is already finishing.
        worker.join(timeout=2)
