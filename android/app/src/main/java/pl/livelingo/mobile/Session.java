package pl.livelingo.mobile;

import android.content.Context;
import android.util.AtomicFile;
import org.json.*;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.util.*;

final class Session {
    static volatile boolean active=false, preparing=false, captureReady=false, switching=false;
    static volatile String detectedSource="";
    static volatile boolean conversation=false;
    static volatile boolean continuous=false,continuousVoiceAllowed=false;
    static volatile ConversationPair conversationPair=ConversationPair.from("en,pl");
    static String directionDisplay(){if(conversation)return (detectionUncertain?"~ ":"")+conversationPair.direction(detectedSource);return sourceDisplay()+" → "+activeTarget.toUpperCase(Locale.ROOT);}
    static synchronized Caption displayedCaption(){return displayedIndex>=0&&displayedIndex<captions.size()?captions.get(displayedIndex):null;}
    static volatile boolean detectionUncertain=false;
    static String sourceDisplay(){return "auto".equals(activeSource)?(detectedSource.isEmpty()?"AUTO":(detectionUncertain?"AUTO ~":"AUTO ")+detectedSource.toUpperCase(Locale.ROOT)):activeSource.toUpperCase(Locale.ROOT);}
    static volatile String activeSource="en", activeTarget="pl", currentLanguage="pl";
    static volatile String status="Wybierz języki i przygotuj modele.", current="", partial="", original="";
    static volatile int level=0, revision=0;
    static volatile boolean overlayVisible=false;
    static volatile String overlayStatus="Nakładka nieaktywna";
    private static final ArrayList<Caption> captions=new ArrayList<>();
    private static boolean loaded=false;
    private static int displayedIndex=-1;
    static class Caption {
        final long start,end;final String source;final String sourceLanguage,targetLanguage;
        volatile String translation="";
        Caption(long start,long end,String source,String sourceLanguage,String targetLanguage){this.start=start;this.end=end;this.source=source;this.sourceLanguage=sourceLanguage;this.targetLanguage=targetLanguage;}
    }
    static synchronized void load(Context ctx){if(loaded)return;loaded=true;try{AtomicFile file=new AtomicFile(new File(ctx.getFilesDir(),"session.json"));String text=new String(file.readFully(),StandardCharsets.UTF_8);JSONArray arr=new JSONArray(text);for(int i=0;i<arr.length();i++){JSONObject j=arr.getJSONObject(i);Caption c=new Caption(j.getLong("start"),j.getLong("end"),j.getString("source"),j.optString("sourceLanguage",""),j.optString("targetLanguage",""));c.translation=j.optString("translation","");captions.add(c);}if(!captions.isEmpty()){Caption c=captions.get(captions.size()-1);current=c.translation;original=c.source;currentLanguage=c.targetLanguage;displayedIndex=captions.size()-1;status="Przywrócono ostatnią sesję.";revision++;}}catch(Exception ignored){}}
    static synchronized void reset(Context ctx){captions.clear();displayedIndex=-1;current=partial=original="";level=0;revision++;save(ctx);}
    static synchronized Caption append(Context ctx,long start,long end,String source,String sourceLanguage,String targetLanguage){Caption c=new Caption(Math.max(0,start),Math.max(start+100,end),source,sourceLanguage,targetLanguage);captions.add(c);if(current.isEmpty())original=source;partial="";revision++;save(ctx);return c;}
    static synchronized void translated(Context ctx,Caption c,String text){if(!captions.contains(c))return;c.translation=text;int i=captions.indexOf(c);if(i>=displayedIndex&&!text.isEmpty()){displayedIndex=i;current=text;original=c.source;currentLanguage=c.targetLanguage;}revision++;save(ctx);}
    static synchronized void switchDisplay(String source,String target){activeSource=source;activeTarget=target;detectedSource="";detectionUncertain=false;current=partial=original="";currentLanguage=target;displayedIndex=captions.size();revision++;}
    static synchronized int count(){return captions.size();}
    static synchronized String history(){StringBuilder b=new StringBuilder();for(int i=Math.max(0,captions.size()-80);i<captions.size();i++){Caption c=captions.get(i);b.append(time(c.start).substring(0,8)).append("  •  ").append(c.sourceLanguage.isEmpty()?"":c.sourceLanguage.toUpperCase(Locale.ROOT)+(c.targetLanguage.isEmpty()?"":" → "+c.targetLanguage.toUpperCase(Locale.ROOT))+" • ").append(c.translation.isEmpty()?"[Oczekuje / brak tłumaczenia]":c.translation).append('\n').append(c.source).append("\n\n");}return b.toString();}
    static String time(long ms){ms=Math.max(0,ms);return String.format(Locale.ROOT,"%02d:%02d:%02d,%03d",ms/3600000,ms/60000%60,ms/1000%60,ms%1000);}
    static synchronized String srt(boolean bilingual){StringBuilder b=new StringBuilder();int i=1;for(Caption c:captions){b.append(i++).append('\n').append(time(c.start)).append(" --> ").append(time(c.end)).append('\n').append(c.translation.isEmpty()?"[Brak tłumaczenia]":c.translation).append('\n');if(bilingual&&!c.source.equals(c.translation))b.append(c.source).append('\n');b.append('\n');}return b.toString();}
    static synchronized String txt(){return historyAll();}
    private static synchronized String historyAll(){StringBuilder b=new StringBuilder();for(Caption c:captions)b.append('[').append(time(c.start)).append("] ").append(c.source).append('\n').append(c.translation.isEmpty()?"[Brak tłumaczenia]":c.translation).append("\n\n");return b.toString();}
    private static void save(Context ctx){AtomicFile file=new AtomicFile(new File(ctx.getFilesDir(),"session.json"));FileOutputStream stream=null;try{JSONArray a=new JSONArray();for(Caption c:captions){JSONObject j=new JSONObject();j.put("start",c.start);j.put("end",c.end);j.put("source",c.source);j.put("translation",c.translation);j.put("sourceLanguage",c.sourceLanguage);j.put("targetLanguage",c.targetLanguage);a.put(j);}stream=file.startWrite();stream.write(a.toString().getBytes(StandardCharsets.UTF_8));file.finishWrite(stream);}catch(Exception ex){if(stream!=null)file.failWrite(stream);}}
}
