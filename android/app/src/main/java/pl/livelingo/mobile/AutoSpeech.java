package pl.livelingo.mobile;

import android.content.Context;
import org.vosk.Model;
import org.vosk.Recognizer;
import org.json.*;
import java.util.*;
import java.util.concurrent.*;

/** Streams the same 16 kHz PCM into each selected offline recognizer. */
final class AutoSpeech implements AutoCloseable {
    private final List<Track> tracks=new ArrayList<>();
    private ExecutorService parallel;
    private static final class Track {
        final String code;final Model model;final Recognizer recognizer;
        final StringBuilder text=new StringBuilder();int words;double confidence,duration;
        Track(Context context,String code) throws Exception {
            this.code=code;
            model=new Model(Models.modelDir(context,Languages.byCode(code)).getAbsolutePath());
            Recognizer r=null;
            try{r=new Recognizer(model,16000f);r.setWords(true);}
            catch(Exception e){if(r!=null)r.close();model.close();throw e;}
            recognizer=r;
        }
        void add(String json)throws JSONException{
            JSONObject result=new JSONObject(json);String phrase=result.optString("text","").trim();
            if(!phrase.isEmpty()){if(text.length()>0)text.append(' ');text.append(phrase);}
            JSONArray terms=result.optJSONArray("result");if(terms==null)return;
            for(int i=0;i<terms.length();i++){
                JSONObject term=terms.optJSONObject(i);if(term==null)continue;
                double conf=term.optDouble("conf",0);
                if(!Double.isFinite(conf))conf=0;
                words++;confidence+=Math.max(0,Math.min(1,conf));
                duration+=Math.max(0,term.optDouble("end",0)-term.optDouble("start",0));
            }
        }
        void reset(){recognizer.reset();text.setLength(0);words=0;confidence=duration=0;}
        void close(){try{recognizer.close();}finally{model.close();}}
    }
    AutoSpeech(Context context,List<String> codes,boolean turbo)throws Exception {
        try{for(String code:codes){
            Session.status="AUTO: ładowanie modelu "+Languages.label(code)+"…";
            tracks.add(new Track(context,code));
        }if(turbo&&tracks.size()>1&&Runtime.getRuntime().availableProcessors()>=4)parallel=Executors.newFixedThreadPool(tracks.size());}catch(Exception e){close();throw e;}
    }
    void accept(short[] pcm,int n)throws Exception{
        if(parallel==null){
            for(Track t:tracks)if(t.recognizer.acceptWaveForm(pcm,n))t.add(t.recognizer.getResult());
            return;
        }
        // Each recognizer consumes the same immutable audio buffer. Wait for every
        // track before reusing it or finalizing/resetting the recognizers.
        List<Callable<Void>> jobs=new ArrayList<>();
        for(Track t:tracks)jobs.add(()->{if(t.recognizer.acceptWaveForm(pcm,n))t.add(t.recognizer.getResult());return null;});
        for(Future<Void> result:parallel.invokeAll(jobs))result.get();
    }
    boolean hasSpeech()throws JSONException{
        for(Track t:tracks)if(t.words>0||!new JSONObject(t.recognizer.getPartialResult()).optString("partial","").trim().isEmpty())return true;
        return false;
    }
    AutoLanguage.Choice finish(double voicedSeconds,String previous)throws JSONException{
        List<AutoLanguage.Evidence> evidence=new ArrayList<>();
        for(Track t:tracks){
            t.add(t.recognizer.getFinalResult());
            evidence.add(new AutoLanguage.Evidence(t.code,t.text.toString(),t.words,t.words==0?0:t.confidence/t.words,t.duration/Math.max(.5,voicedSeconds)));
            t.reset();
        }
        return AutoLanguage.choose(evidence,previous);
    }
    void reset(){for(Track t:tracks)t.reset();}
    @Override public void close(){if(parallel!=null){parallel.shutdown();try{parallel.awaitTermination(5,TimeUnit.SECONDS);}catch(InterruptedException e){Thread.currentThread().interrupt();}parallel=null;}for(Track t:tracks)t.close();tracks.clear();}
}
