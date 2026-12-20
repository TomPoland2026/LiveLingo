package pl.livelingo.mobile;

import android.content.Context;
import android.content.SharedPreferences;
import android.media.*;
import android.os.*;
import android.speech.tts.*;
import java.io.*;
import java.util.*;

/** Sequential reading of complete bilingual groups; PCM boost independent from media volume. */
final class SpeechOutput {
    private static SpeechOutput instance;
    static synchronized SpeechOutput get(Context context){if(instance==null)instance=new SpeechOutput(context.getApplicationContext());return instance;}
    private final Context context;private final SharedPreferences preferences;private final Handler main=new Handler(Looper.getMainLooper());
    private TextToSpeech tts;private boolean ready,initializing;private long sequence;
    private volatile String currentId;private final SpeechSequence.Queue queue=new SpeechSequence.Queue();private SpeechSequence activePhrase;private volatile boolean pendingConversationVoice;private File currentWave;private boolean directFallback;
    private volatile Playback player;private String voiceWarning="";
    private final VoiceRepeatFilter repeats=new VoiceRepeatFilter();
    volatile boolean suppressRepeats;volatile String repeatStatus="";
    volatile boolean automatic;volatile boolean fastVoice;volatile boolean translationOnly;volatile float rate,volume;volatile String status="Odczyt wyłączony";private volatile boolean speaking;private volatile long microphoneGuardUntil;
    private SpeechOutput(Context ctx){
        context=ctx;preferences=ctx.getSharedPreferences("voice",Context.MODE_PRIVATE);automatic=preferences.getBoolean("enabled",false);fastVoice=preferences.getBoolean("fastVoice",false);suppressRepeats=preferences.getBoolean("suppressRepeats",true);translationOnly=preferences.getBoolean("conversation_translation_only_v16",true);rate=preferences.getFloat("rate",1f);
        float previous=preferences.getFloat("volume",1f);
        // Keep intentional attenuation/mute. Upgrade the old maximum to a moderate boost.
        if(!preferences.getBoolean("boost_v12",false)){volume=VoiceWave.clampVolume(previous>=0.99f?1.5f:previous);preferences.edit().putFloat("volume",volume).putBoolean("boost_v12",true).apply();}
        else volume=VoiceWave.clampVolume(previous);
        status=automatic?"Odczyt automatyczny włączony":"Odczyt automatyczny wyłączony";
        File[] leftovers=context.getCacheDir().listFiles((dir,name)->name.startsWith("livelingo-voice-")&&name.endsWith(".wav"));
        if(leftovers!=null)for(File f:leftovers)f.delete();
    }
    void configure(boolean enable,float speed,float loudness){
        boolean wasAutomatic=automatic;automatic=enable;rate=Math.max(.6f,Math.min(1.6f,speed));volume=VoiceWave.clampVolume(loudness);
        preferences.edit().putBoolean("enabled",enable).putFloat("rate",rate).putFloat("volume",volume).apply();
        // Changes to rate and gain must not stop a manual test while automatic reading is off.
        main.post(()->{if(wasAutomatic&&!enable&&!automatic){queue.removeAutomatic();if(activePhrase!=null&&activePhrase.automatic)stopInternal();else if(!queue.hasNext())pendingConversationVoice=false;}
            if(enable&&automatic&&!speaking){status="Odczyt automatyczny włączony";ensureInitialized();}
            else if(!automatic&&!speaking)status="Odczyt automatyczny wyłączony";});
    }
    void configureRepeats(boolean enabled){suppressRepeats=enabled;preferences.edit().putBoolean("suppressRepeats",enabled).apply();main.post(()->{repeats.clear();repeatStatus="";});}
    void autoSpeak(String original,String source,String text,String language,long end,boolean echo){if(!automatic||text==null||text.trim().isEmpty())return;main.post(()->{if(!automatic||!Session.active||!language.equals(Session.activeTarget)||Session.switching)return;enqueueAutomatic(original,source,text,language,end,echo,false);});}
    private void enqueueAutomatic(String original,String source,String translation,String target,long end,boolean echo,boolean conversation){
        if(Session.continuous&&!Session.continuousVoiceAllowed)return;
        VoiceRepeatFilter.Decision decision=null;String voiceText=translation;String voiceOriginal=original;
        if(suppressRepeats){
            decision=repeats.check(original,translation,source,target,end,echo);
            if(decision.text.isEmpty()){
                if(!decision.reason.equals("empty"))repeatStatus="Anty-pętla: pominięto "+repeats.skipped()+" powtórzeń lektora.";
                return;
            }
            if(decision.trimmed)repeatStatus="Anty-pętla: skrócono powtarzający się fragment.";
            voiceText=decision.text;
            if(conversation&&!translationOnly)voiceOriginal=VoiceRepeatFilter.collapseBlocks(original);
        }
        SpeechSequence phrase=conversation?SpeechSequence.conversation(voiceOriginal,source,voiceText,target,true,translationOnly):new SpeechSequence(voiceText,target,true);
        if(phrase!=null&&enqueue(phrase,false)&&decision!=null)repeats.accepted(decision);
    }
    void configureFastVoice(boolean enabled){fastVoice=enabled;preferences.edit().putBoolean("fastVoice",enabled).apply();}
    void configureConversationReading(boolean onlyTranslation){
        translationOnly=onlyTranslation;
        preferences.edit().putBoolean("conversation_translation_only_v16",onlyTranslation).apply();
    }
    void autoSpeakConversation(String original,String source,String translation,String target,long end,boolean echo){
        if(!automatic)return;
        main.post(()->{
            if(!automatic||!Session.active||!Session.conversation||Session.switching||target==null||!target.equals(Session.conversationPair.destination(source)))return;
            enqueueAutomatic(original,source,translation,target,end,echo,true);
        });
    }
    void readConversationNow(String original,String source,String translation,String target){
        main.post(()->{
            SpeechSequence group=SpeechSequence.conversation(original,source,translation,target,false,translationOnly);
            if(group==null){status="Brak tłumaczenia do odczytu";return;}enqueue(group,true);
        });
    }
    void readNow(String text,String language){if(text==null||text.trim().isEmpty()){status="Brak przetłumaczonego tekstu do odczytu";return;}main.post(()->enqueue(new SpeechSequence(text,language,false),true));}
    void test(String language){Locale locale=Locale.forLanguageTag(language);String phrase;switch(locale.getLanguage()){case "pl":phrase="Witaj! To jest test odczytu polskich napisów i nowego wzmocnienia głosu. Możesz teraz zmienić głośność suwakiem.";break;case "de":phrase="Hallo! Dies ist ein Test der Sprachausgabe.";break;case "es":phrase="Hola. Esta es una prueba de voz.";break;case "fr":phrase="Bonjour. Ceci est un test de lecture.";break;case "uk":phrase="Привіт! Це перевірка читання тексту.";break;case "it":phrase="Ciao, questa è una prova della voce.";break;default:phrase=locale.getDisplayLanguage(locale);if(language.equals("en"))phrase="Hello! This is a translated subtitles volume test. Move the slider to adjust my voice.";}readNow(phrase,language);}
    void stop(){main.post(()->{stopInternal();repeats.clear();repeatStatus="";});}
    boolean readingNow(){return speaking||pendingConversationVoice;}
    boolean microphoneGuard(){return readingNow()||SystemClock.elapsedRealtime()<microphoneGuardUntil;}
    private void stopInternal(){
        queue.clear();pendingConversationVoice=false;voiceWarning="";currentId=null;activePhrase=null;directFallback=false;
        Playback p=player;player=null;if(p!=null)p.cancel();
        if(tts!=null)try{tts.stop();}catch(Exception ignored){}
        discardWave();speaking=false;microphoneGuardUntil=SystemClock.elapsedRealtime()+350;status=automatic?"Odczyt automatyczny włączony":"Odczyt automatyczny wyłączony";
    }
    private void discardWave(){File f=currentWave;currentWave=null;if(f!=null)f.delete();}
    private boolean enqueue(SpeechSequence phrase,boolean interrupt){if(Session.active&&Session.continuous&&!Session.continuousVoiceAllowed){status="Tryb ciągły: tylko napisy. Użyj słuchawek do lektora.";return false;}if(interrupt)stopInternal();if(!SpeechSequence.valid(phrase.text,phrase.language)){status="Język napisu nieznany. Wybierz język docelowy.";return false;}if(!queue.offer(phrase,Session.active&&Session.continuous&&phrase.automatic)){status="Lektor nie nadąża – tekst pozostaje w historii.";return false;}if(phrase.conversation)pendingConversationVoice=true;if(!ready){ensureInitialized();return true;}if(!speaking)playNext();return true;}
    private static AudioAttributes mediaAttributes(){return new AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_MEDIA).setContentType(AudioAttributes.CONTENT_TYPE_SPEECH).setAllowedCapturePolicy(AudioAttributes.ALLOW_CAPTURE_BY_NONE).build();}
    private void ensureInitialized(){
        if(ready||initializing)return;initializing=true;status="Uruchamianie syntezy mowy…";
        try{tts=new TextToSpeech(context,result->main.post(()->{initializing=false;if(result!=TextToSpeech.SUCCESS){ready=false;status="Brak działającego silnika syntezy mowy Androida";queue.clear();pendingConversationVoice=false;if(tts!=null){tts.shutdown();tts=null;}return;}
            ready=true;tts.setAudioAttributes(mediaAttributes());
            tts.setOnUtteranceProgressListener(new UtteranceProgressListener(){
                @Override public void onStart(String id){main.post(()->{if(id.equals(currentId)&&directFallback)status="Czytanie standardowe (bez wzmocnienia)…";});}
                @Override public void onDone(String id){main.post(()->{if(id.equals(currentId)){if(directFallback)complete(id,false);else waveReady(id);}});}
                @Override public void onError(String id){main.post(()->{if(id.equals(currentId)){if(directFallback)complete(id,true);else fallback(id);}});}
                @Override public void onStop(String id,boolean interrupted){main.post(()->{if(id.equals(currentId))complete(id,true);});}
            });
            status="Synteza mowy gotowa";playNext();}));}
        catch(Exception e){initializing=false;ready=false;queue.clear();pendingConversationVoice=false;status="Nie udało się uruchomić syntezy mowy";}
    }
    private Voice selectVoice(String language){Set<Voice> voices=tts.getVoices();if(voices==null)return null;Locale desired=Locale.forLanguageTag(language);String lang=desired.getLanguage();Voice best=null;int rank=Integer.MIN_VALUE;for(Voice v:voices){if(v==null||v.isNetworkConnectionRequired()||!v.getLocale().getLanguage().equals(lang)||v.getFeatures()!=null&&v.getFeatures().contains("notInstalled"))continue;int score=v.getQuality()-v.getLatency();if(v.getLocale().getCountry().equals(Locale.getDefault().getCountry()))score+=50;if(language.equals("en")&&v.getLocale().getCountry().equals("US"))score+=10;if(score>rank){rank=score;best=v;}}return best;}
    private void playNext(){
        if(!ready||speaking)return;
        SpeechSequence phrase=queue.poll();
        if(phrase==null){pendingConversationVoice=false;if(!voiceWarning.isEmpty()){status=voiceWarning;voiceWarning="";}return;}
        if(phrase.automatic&&(!automatic||!Session.active||Session.switching||(phrase.conversation?!Session.conversation:!phrase.language.equals(Session.activeTarget)))){playNext();return;}
        try{
            Voice voice=selectVoice(phrase.language);if(voice==null){status="Brak głosu offline: "+Languages.label(phrase.language)+". Pobierz głos w ustawieniach głosu.";voiceWarning=status;playNext();return;}
            if(tts.setVoice(voice)!=TextToSpeech.SUCCESS){status="Nie udało się ustawić głosu: "+Languages.label(phrase.language);voiceWarning=status;playNext();return;}
            tts.setSpeechRate(Session.active&&Session.continuous&&phrase.automatic?Math.min(1.6f,rate+Math.min(.25f,queue.pending()*.04f)):rate);String text=phrase.text;if(text.length()>TextToSpeech.getMaxSpeechInputLength())text=text.substring(0,TextToSpeech.getMaxSpeechInputLength());
            activePhrase=phrase.withText(text);String id="livelingo-"+(++sequence);currentId=id;speaking=true;directFallback=false;status="Przygotowywanie głosu: "+Languages.label(phrase.language)+"…";
            if(volume==0f){complete(id,false);return;}
            if(fastVoice){fallback(id);return;}
            try{
                currentWave=File.createTempFile("livelingo-voice-",".wav",context.getCacheDir());Bundle params=new Bundle();params.putFloat(TextToSpeech.Engine.KEY_PARAM_VOLUME,1f);
                if(tts.synthesizeToFile(text,params,currentWave,id)!=TextToSpeech.SUCCESS){fallback(id);return;}
                main.postDelayed(()->{if(id.equals(currentId)&&player==null&&!directFallback)fallback(id);},30000);
            }catch(Exception e){fallback(id);}
        }catch(Exception e){currentId=null;activePhrase=null;speaking=false;discardWave();microphoneGuardUntil=SystemClock.elapsedRealtime()+350;status="Głos niedostępny: "+e.getMessage();playNext();}
    }
    private void waveReady(String id){
        if(!id.equals(currentId)||currentWave==null||player!=null)return;
        Playback p=new Playback(id,currentWave);player=p;currentWave=null;status="Odczyt: "+Languages.label(activePhrase.language)+" • regulacja na żywo";new Thread(p,"LiveLingo-Voice").start();
    }
    private void fallback(String oldId){
        if(!oldId.equals(currentId)||activePhrase==null)return;
        Playback p=player;player=null;if(p!=null)p.cancel();discardWave();
        try{
            String id="livelingo-fallback-"+(++sequence);currentId=id;directFallback=true;tts.stop();Bundle params=new Bundle();params.putFloat(TextToSpeech.Engine.KEY_PARAM_VOLUME,Math.min(1f,volume));params.putInt(TextToSpeech.Engine.KEY_PARAM_STREAM,AudioManager.STREAM_MUSIC);
            status=fastVoice?"Szybki lektor • bez pliku audio":"Odczyt standardowy — silnik nie obsługuje wzmocnienia";
            if(tts.speak(activePhrase.text,TextToSpeech.QUEUE_FLUSH,params,id)!=TextToSpeech.SUCCESS){complete(id,true);return;}
            main.postDelayed(()->{if(id.equals(currentId)){tts.stop();complete(id,true);}},60000);
        }catch(Exception e){complete(currentId,true);}
    }
    private void complete(String id,boolean error){
        if(id==null||!id.equals(currentId))return;boolean fallbackUsed=directFallback;currentId=null;activePhrase=null;player=null;directFallback=false;discardWave();
        speaking=false;microphoneGuardUntil=SystemClock.elapsedRealtime()+350;status=error?"Błąd odczytywania głosu":fallbackUsed?(fastVoice?"Szybki lektor gotowy":"Odczyt standardowy — bez wzmocnienia"):"Głos gotowy";playNext();
    }

    /** Stream small PCM frames; live slider changes affect the next buffered frame. */
    private final class Playback implements Runnable{
        final String id;final File file;volatile boolean cancelled;private AudioTrack track;
        Playback(String id,File file){this.id=id;this.file=file;}
        void cancel(){cancelled=true;/* Writer is nonblocking and closes its own track within a short interval. */}
        private boolean valid(){return !cancelled&&id.equals(currentId);}
        @Override public void run(){
            boolean error=false,started=false;
            try{
                VoiceWave wave=VoiceWave.read(file);if(!valid())return;
                int mask=wave.channels==1?AudioFormat.CHANNEL_OUT_MONO:AudioFormat.CHANNEL_OUT_STEREO;
                int min=AudioTrack.getMinBufferSize(wave.rate,mask,AudioFormat.ENCODING_PCM_16BIT);if(min<=0)throw new IOException("Brak obsługi formatu audio");
                int frameSamples=Math.max(wave.channels,Math.round(wave.rate*.04f)*wave.channels);
                track=new AudioTrack.Builder().setAudioAttributes(mediaAttributes()).setAudioFormat(new AudioFormat.Builder().setSampleRate(wave.rate).setChannelMask(mask).setEncoding(AudioFormat.ENCODING_PCM_16BIT).build()).setBufferSizeInBytes(Math.max(min,frameSamples*4)).setTransferMode(AudioTrack.MODE_STREAM).build();
                if(track.getState()!=AudioTrack.STATE_INITIALIZED)throw new IOException("Nie można otworzyć wyjścia audio");
                if(!valid())return;track.setVolume(1f);track.play();started=true;
                short[] buffer=new short[frameSamples];int cursor=0;long lastWrite=SystemClock.elapsedRealtime();long deadline=lastWrite+10000L+wave.samples.length*1000L/(wave.rate*wave.channels);
                while(valid()&&cursor<wave.samples.length){
                    int len=Math.min(buffer.length,wave.samples.length-cursor);
                    wave.amplify(cursor,buffer,len,volume);
                    int n=track.write(buffer,0,len,AudioTrack.WRITE_NON_BLOCKING);
                    if(n<0)throw new IOException("Błąd odtwarzania: "+n);
                    if(n>0){cursor+=n;lastWrite=SystemClock.elapsedRealtime();}
                    else{if(SystemClock.elapsedRealtime()-lastWrite>5000)throw new IOException("Brak odpowiedzi wyjścia audio");Thread.sleep(10);}
                    if(SystemClock.elapsedRealtime()>deadline)throw new IOException("Przekroczono czas odtwarzania");
                }
                // Do not unguard the microphone before the hardware has drained its queued audio.
                int target=wave.samples.length/wave.channels;
                while(valid()&&Integer.toUnsignedLong(track.getPlaybackHeadPosition())<target){
                    if(SystemClock.elapsedRealtime()>deadline)throw new IOException("Przekroczono czas kończenia głosu");Thread.sleep(15);
                }
            }catch(Exception e){error=true;}
            finally{
                if(track!=null){try{track.pause();track.flush();}catch(Exception ignored){}try{track.release();}catch(Exception ignored){}}
                file.delete();boolean failed=error;boolean didStart=started;
                main.post(()->{if(!id.equals(currentId)||cancelled)return;player=null;if(failed&&!didStart)fallback(id);else complete(id,failed);});
            }
        }
    }
}
