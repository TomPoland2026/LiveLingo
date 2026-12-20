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
from silent_reader import SilentReader,merge_readings,fresh_reading
from refresh_timing import next_delay
from smart_tools import AdaptiveScan

def run_window(cancel,target,source,destination,ocr,style,publish,status,translator=None,period=.10,silent=False,ocr_settings=None,adaptive=False,stable=False,quick=False):
    # Capture and OCR only hold the newest frame. No stale frame FIFO.
    recognized=LatestFrame()
    frames=LatestFrame() if silent else None
    direct_reads=LatestFrame() if silent else None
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
                status(f"{'Cichy odczyt + OCR' if silent else 'Szybkie OCR'} • WGC • cel {period:.1f} s • Ctrl+Alt+F9: zatrzymaj")
            except Exception as e:fallback(e)
            last_digest=None;active_since=None;last_seq=-1;recheck=0;next_read=0.0
            incremental=IncrementalOCR(enabled=True)
            scan=AdaptiveScan(period,adaptive)
            with NativeEngine(ocr,capture_cancel) as native:
                engine=ocr_settings.wrap(native) if ocr_settings else native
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
                    if silent:
                        try:rect=match_bounds(bounds_candidates(target),image.size)
                        except RuntimeError:continue
                        frames.publish((image,rect,now))
                    if seq==last_seq and not recheck:
                        retry=scan.observe(False) if adaptive else (period if silent else min(.025,period))
                        next_read=now+retry;capture_cancel.wait(retry);continue
                    digest=hashlib.blake2b(image.tobytes(),digest_size=12).digest()
                    if digest==last_digest and not recheck:
                        if adaptive:next_read=now+scan.observe(False)
                        last_seq=seq;continue
                    # A second read of a static changed frame tolerates an isolated OCR miss.
                    try:rect=match_bounds(bounds_candidates(target),image.size)
                    except RuntimeError:
                        capture_cancel.wait(.15);continue
                    if adaptive:next_read=now+scan.observe(digest!=last_digest)
                    last_seq=seq;followup=bool(recheck and digest==last_digest)
                    recheck=(2 if stable else 1) if digest!=last_digest else max(0,recheck-1);last_digest=digest
                    lines=incremental.recognize(engine,image,force=followup)
                    if capture_cancel.is_set():break
                    recognized.publish((image,lines[:80],max(0,len(lines)-80),rect,now))
                    # next_read was set before capture; do not add another delay after OCR.
        except Exception as e:
            if not capture_cancel.is_set():recognized.finish(str(e))
        finally:
            if stream:stream.close()
            # Preserve a specific failure already reported to the consumer.
            if not recognized.snapshot()[2]:recognized.finish()
    def read_direct():
        # This reader never waits for OCR or translation. It polls only the chosen
        # active window; a failed/slow accessibility provider simply leaves OCR in use.
        try:
            with SilentReader(capture_cancel) as reader:
                while not capture_cancel.is_set():
                    started=time.monotonic()
                    if not target_active(target):
                        direct_reads.publish(None)
                        capture_cancel.wait(.10);continue
                    _,frame,_,_=frames.snapshot()
                    if frame is None:
                        capture_cancel.wait(.035);continue
                    image,rect,_=frame
                    try:
                        actual=match_bounds(bounds_candidates(target),image.size)
                        if actual!=rect:
                            direct_reads.publish(None)
                            capture_cancel.wait(.035);continue
                        lines=reader.read_window(target,rect)
                        if target_active(target) and match_bounds(bounds_candidates(target),image.size)==rect:
                            direct_reads.publish((started,rect,lines))
                        else:direct_reads.publish(None)
                    except Exception:direct_reads.publish(None)
                    capture_cancel.wait(next_delay(started,period))
        except Exception:
            # The normal OCR worker remains entirely independent.
            direct_reads.publish(None)
    worker=threading.Thread(target=produce,daemon=True);worker.start()
    reader_worker=None
    if silent:
        reader_worker=threading.Thread(target=read_direct,daemon=True);reader_worker.start()

    scheduler=LiveTranslations(translator or Translator(source,destination),capture_cancel)
    steady=SteadyRows(stable=stable,quick=quick);tiles={};revision=-1;fingerprint=None;current=None;size=None;input_key=None;ocr_current=None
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
                revision=seq;ocr_current=snapshot
            if silent:
                _,frame,_,_=frames.snapshot()
                if frame is not None:
                    image,rect,_=frame
                    _,direct_snapshot,_,_=direct_reads.snapshot()
                    direct,at=fresh_reading(direct_snapshot,rect)
                    if ocr_current is not None and ocr_current[0].size==image.size:
                        ocr_image,lines,skipped,_,ocr_at=ocr_current
                    else:ocr_image=None;lines=[];skipped=0;ocr_at=0
                    if direct:
                        lines=merge_readings(lines,direct,at>ocr_at)
                        skipped+=max(0,len(lines)-80);lines=lines[:80]
                    elif ocr_image is not None:
                        image=ocr_image
                    elif current is None:
                        cancel.wait(.02);continue
                    key=(rect,tuple(lines),skipped)
                    updated=updated or key!=input_key
                    if updated:
                        input_key=key;current=(image,lines,skipped)
                elif updated:
                    current=ocr_current[:3]
            elif updated:
                current=ocr_current[:3]
            if updated and current is not None:
                image,lines,skipped=current
                if image.size!=size:
                    size=image.size;steady=SteadyRows(stable=stable,quick=quick);tiles.clear();fingerprint=None
                scheduler.set_lines(lines)
                steady.prune(scheduler.lines)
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
            cancel.wait(.02 if silent else .035)
    finally:
        producer_stop.set()
        scheduler.close()
        # If capture failed or window closed, producer is already finishing.
        worker.join(timeout=2)
        if reader_worker:reader_worker.join(timeout=1)
