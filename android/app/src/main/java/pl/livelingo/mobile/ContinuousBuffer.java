package pl.livelingo.mobile;

import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

/** A single producer/consumer buffer for PCM frames; capture never waits for ASR. */
final class ContinuousBuffer {
    private final ArrayBlockingQueue<short[]> frames;
    private final AtomicInteger dropped=new AtomicInteger();
    ContinuousBuffer(int capacity){frames=new ArrayBlockingQueue<>(capacity);}
    void offer(short[] frame){
        if(frames.offer(frame))return;
        if(frames.poll()!=null)dropped.incrementAndGet();
        if(!frames.offer(frame))dropped.incrementAndGet();
    }
    short[] poll(long millis)throws InterruptedException{return frames.poll(millis,TimeUnit.MILLISECONDS);}
    int dropped(){return dropped.get();}
    static boolean voiceAllowed(boolean playback,boolean headphones){return playback||headphones;}
    static boolean guard(boolean continuous,boolean playback,boolean headphones,boolean reading){return !continuous&&!playback&&!headphones&&reading;}
    static int translationCapacity(boolean continuous){return continuous?48:8;}
}
