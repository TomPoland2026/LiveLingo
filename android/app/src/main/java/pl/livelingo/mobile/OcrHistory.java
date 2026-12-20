package pl.livelingo.mobile;

import java.util.*;
/** Screen OCR timings, isolated from the speech history. No synthetic image/PDF timings. */
final class OcrHistory {
    private static final int LIMIT=5000;
    private static final class Cue {
        final long start,end; final String original,translation;
        Cue(long s,long e,String o,String t){start=s;end=e;original=o;translation=t;}
    }
    private final ArrayList<Cue> cues=new ArrayList<>();
    private long start;private String original="",translation="";
    private boolean running;
    synchronized void reset(){cues.clear();start=0;original=translation="";running=true;}
    synchronized void update(long at,String raw,String tr){
        if(!running)return;
        at=Math.max(start,at);
        raw=raw==null?"":raw.trim();tr=tr==null?"":tr.trim();
        if(raw.equals(original)&&tr.equals(translation))return;
        close(at);
        original=raw;translation=tr;start=at;
    }
    synchronized void finish(long at){if(!running)return;close(at);running=false;original=translation="";}
    private void close(long at){
        if(!original.isEmpty()||!translation.isEmpty()){
            // Discard zero-duration cues rather than invent overlapping time ranges.
            if(at>start){if(cues.size()>=LIMIT)cues.remove(0);cues.add(new Cue(start,at,original,translation));}
        }
    }
    synchronized int count(){return cues.size();}
    static String stamp(long ms){ms=Math.max(0,ms);return String.format(Locale.ROOT,"%02d:%02d:%02d,%03d",ms/3600000,ms/60000%60,ms/1000%60,ms%1000);}
    synchronized String srt(){
        StringBuilder b=new StringBuilder();int i=1;
        for(Cue c:cues)b.append(i++).append('\n').append(stamp(c.start)).append(" --> ").append(stamp(c.end)).append('\n').append(c.translation.isEmpty()?c.original:c.translation).append("\n\n");
        return b.toString();
    }
    synchronized String txt(){StringBuilder b=new StringBuilder();for(Cue c:cues)b.append('[').append(stamp(c.start)).append("] ").append(c.original).append('\n').append(c.translation).append("\n\n");return b.toString();}
    static String cell(String s){return "\""+(s==null?"":s).replace("\"","\"\"")+"\"";}
    synchronized String csv(){StringBuilder b=new StringBuilder("start_ms,end_ms,original,translation\r\n");for(Cue c:cues)b.append(c.start).append(',').append(c.end).append(',').append(cell(c.original)).append(',').append(cell(c.translation)).append("\r\n");return b.toString();}
}
