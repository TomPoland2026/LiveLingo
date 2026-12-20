package pl.livelingo.mobile;

/** Shared microphone/AUTO segment targets. Short settings no longer mean 4 seconds in AUTO. */
final class FastTiming {
    static final int[] SEGMENTS={1500,2000,4000,6000,8000};
    static int fromSelection(int index){return SEGMENTS[Math.max(0,Math.min(index,SEGMENTS.length-1))];}
    static int clamp(int value){return Math.max(1500,Math.min(8000,value));}
    static boolean turbo(int millis){return millis<=2000;}
    static long silence(int millis){return turbo(millis)?350L:650L;}
    static long partial(int millis){return turbo(millis)?150L:300L;}
    static boolean endAuto(boolean started,long now,long start,long lastSpeech,int millis){
        return started&&(now-lastSpeech>=silence(millis)||now-start>=clamp(millis));
    }
}
