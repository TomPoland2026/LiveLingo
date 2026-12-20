package pl.livelingo.mobile;

import android.app.*;
import android.content.*;
import android.content.pm.ServiceInfo;
import android.media.*;
import android.media.projection.*;
import android.os.*;
import org.vosk.Model;
import org.vosk.Recognizer;
import org.json.JSONObject;
import com.google.android.gms.tasks.Tasks;
import com.google.mlkit.common.model.DownloadConditions;
import com.google.mlkit.nl.translate.Translator;
import java.io.IOException;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicReference;

public class CaptureService extends Service {
    static final String STOP="pl.livelingo.mobile.STOP", START="pl.livelingo.mobile.START", CHANGE="pl.livelingo.mobile.CHANGE", SHOW_OVERLAY="pl.livelingo.mobile.SHOW_OVERLAY", HIDE_OVERLAY="pl.livelingo.mobile.HIDE_OVERLAY";
    private final Handler main=new Handler(Looper.getMainLooper());
    private final AtomicBoolean stopping=new AtomicBoolean(false);
    private final AtomicReference<PairConfig> requestedPair=new AtomicReference<>();
    private static final class PairConfig {final String source,target;PairConfig(String s,String t){source=s;target=t;}}
    private volatile AudioRecord recorder;private MediaProjection projection;private OverlayWindow overlay;private Thread worker;private SpeechOutput output;
    private boolean started=false;private boolean overlayOriginal=true;private int overlaySize=22,overlayOpacity=94;private String source,target;private boolean playback;private int chunkMillis;private boolean headphones;private List<String> autoCandidates;private boolean conversation;private ConversationPair conversationPair;
    private static final String CHANNEL="livelingo_capture";private static final int NOTICE=23;
    private boolean strictOffline,continuous;
    private AudioPump pump;private int lastAudioDrops;
    @Override public IBinder onBind(Intent intent){return null;}
    @Override public void onCreate(){super.onCreate();output=SpeechOutput.get(this);NotificationManager nm=getSystemService(NotificationManager.class);nm.createNotificationChannel(new NotificationChannel(CHANNEL,"LiveLingo – aktywne napisy",NotificationManager.IMPORTANCE_LOW));}
    @Override public int onStartCommand(Intent intent,int flags,int id){
        if(intent==null){stopSelf();return START_NOT_STICKY;}
        if(STOP.equals(intent.getAction())){requestStop();if(!started)stopSelf();return START_NOT_STICKY;}
        if(CHANGE.equals(intent.getAction())){if(started)requestLanguage(intent.getStringExtra("source"),intent.getStringExtra("target"));else stopSelf();return START_NOT_STICKY;}
        if(SHOW_OVERLAY.equals(intent.getAction())){if(started&&!stopping.get())showOverlayNow();else stopSelf();return START_NOT_STICKY;}
        if(HIDE_OVERLAY.equals(intent.getAction())){if(started){if(overlay!=null)overlay.hide();Session.overlayStatus="Nakładka ukryta — można ją przywrócić.";}else stopSelf();return START_NOT_STICKY;}
        if(started||!START.equals(intent.getAction())){if(!started)stopSelf();return START_NOT_STICKY;}
        strictOffline=Models.offlineOnly(this);started=true;stopping.set(false);requestedPair.set(null);playback=intent.getBooleanExtra("playback",true);source=intent.getStringExtra("source");conversation=intent.getBooleanExtra("conversation",false);conversationPair=ConversationPair.from(intent.getStringExtra("conversationPair"));autoCandidates=conversation?conversationPair.codes():AutoLanguage.candidates(intent.getStringExtra("autoCandidates"));if(conversation)source="auto";target=intent.getStringExtra("target");chunkMillis=FastTiming.clamp(intent.getIntExtra("chunkMillis",intent.getIntExtra("chunk",4)*1000));headphones=intent.getBooleanExtra("headphones",false);continuous=intent.getBooleanExtra("continuous",false);Session.continuous=continuous;Session.continuousVoiceAllowed=ContinuousBuffer.voiceAllowed(playback,headphones);
        Session.active=true;Session.preparing=false;Session.captureReady=false;Session.switching=false;Session.conversation=conversation;Session.conversationPair=conversationPair;Session.switchDisplay(source,target);Session.status="Uruchamianie przechwytywania…";Session.overlayVisible=false;Session.overlayStatus="Nakładka wyłączona";overlayOriginal=intent.getBooleanExtra("original",true);overlaySize=intent.getIntExtra("size",22);overlayOpacity=intent.getIntExtra("opacity",94);
        try{
            int type=playback?ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PROJECTION:ServiceInfo.FOREGROUND_SERVICE_TYPE_MICROPHONE;
            startForeground(NOTICE,notice("Przygotowywanie nasłuchiwania"),type);
            if(playback){Intent token=intent.getParcelableExtra("projection");if(token==null)throw new IOException("Brak zgody na przechwytywanie dźwięku.");MediaProjectionManager manager=(MediaProjectionManager)getSystemService(MEDIA_PROJECTION_SERVICE);projection=manager.getMediaProjection(intent.getIntExtra("result",Activity.RESULT_CANCELED),token);if(projection==null)throw new IOException("System nie przyznał MediaProjection.");projection.registerCallback(new MediaProjection.Callback(){@Override public void onStop(){requestStop();}},main);}
            if(intent.getBooleanExtra("overlay",true))showOverlayNow();
            worker=new Thread("auto".equals(source)?this::runAutoCapture:this::runCapture,"LiveLingo-Audio");worker.start();
        }catch(Exception e){Session.status="Błąd uruchamiania: "+e.getMessage();finishOnMain();}
        return START_NOT_STICKY;
    }
    private void showOverlayNow(){if(overlay==null)overlay=new OverlayWindow(this,overlayOriginal,overlaySize,overlayOpacity,this::swapLanguages);overlay.show();}
    private void swapLanguages(){if("auto".equals(Session.activeSource)){android.widget.Toast.makeText(this,"Zatrzymaj sesję, aby zmienić tryb AUTO.",android.widget.Toast.LENGTH_SHORT).show();return;}if(!Languages.canSwap(Session.activeSource,Session.activeTarget)){android.widget.Toast.makeText(this,"Brak modelu rozpoznawania mowy dla języka "+Languages.label(Session.activeTarget),android.widget.Toast.LENGTH_LONG).show();return;}requestLanguage(Session.activeTarget,Session.activeSource);}
    private void requestLanguage(String src,String dst){if("auto".equals(source))return;if(stopping.get()||!Session.captureReady||Session.switching)return;if(src==null||dst==null||!Languages.validPair(src,dst))return;if(src.equals(Session.activeSource)&&dst.equals(Session.activeTarget))return;
        if(!Models.pairReady(this,src,dst)){Session.status="Najpierw pobierz modele "+Languages.label(src)+" → "+Languages.label(dst)+" po zatrzymaniu sesji.";android.widget.Toast.makeText(this,Session.status,android.widget.Toast.LENGTH_LONG).show();return;}
        Session.switching=true;Session.status="Przełączanie języków…";output.stop();requestedPair.set(new PairConfig(src,dst));
    }
    private Notification notice(String text){Intent open=new Intent(this,MainActivity.class);PendingIntent p=PendingIntent.getActivity(this,0,open,PendingIntent.FLAG_IMMUTABLE|PendingIntent.FLAG_UPDATE_CURRENT);Intent stop=new Intent(this,CaptureService.class).setAction(STOP);PendingIntent s=PendingIntent.getService(this,1,stop,PendingIntent.FLAG_IMMUTABLE|PendingIntent.FLAG_UPDATE_CURRENT);PendingIntent show=PendingIntent.getService(this,2,new Intent(this,CaptureService.class).setAction(SHOW_OVERLAY),PendingIntent.FLAG_IMMUTABLE|PendingIntent.FLAG_UPDATE_CURRENT);return new Notification.Builder(this,CHANNEL).setSmallIcon(android.R.drawable.ic_btn_speak_now).setContentTitle("LiveLingo Mobile").setContentText(text).setContentIntent(p).setOngoing(true).addAction(new Notification.Action.Builder(null,"Pokaż okno",show).build()).addAction(new Notification.Action.Builder(null,"Zatrzymaj",s).build()).build();}
    private void requestStop(){if(stopping.compareAndSet(false,true)){Session.captureReady=false;Session.switching=false;requestedPair.set(null);Session.status="Kończenie napisów…";output.stop();AudioRecord r=recorder;if(r!=null)try{r.stop();}catch(Exception ignored){}}}
    private static final class AudioSetup {final AudioRecord record;final int rate,channels;AudioSetup(AudioRecord r,int sr,int ch){record=r;rate=sr;channels=ch;}}
    private final class AudioPump implements Runnable {
        final AudioRecord record;final int frameSize;final ContinuousBuffer buffer=new ContinuousBuffer(240);
        volatile boolean closed;volatile int error;Thread thread;
        AudioPump(AudioRecord r,int size){record=r;frameSize=size;thread=new Thread(this,"LiveLingo-ContinuousPCM");thread.start();}
        public void run(){try{
            short[] scratch=new short[frameSize];
            while(!closed&&!stopping.get()){
                int n=record.read(scratch,0,scratch.length,AudioRecord.READ_BLOCKING);
                if(n<0){if(!closed&&!stopping.get())error=n;break;}
                if(n>0)buffer.offer(Arrays.copyOf(scratch,n));
            }
        }catch(Exception e){if(!closed&&!stopping.get())error=-1;}}
        int read(short[] dst)throws InterruptedException{
            short[] frame=buffer.poll(100);
            if(frame==null)return error!=0?error:0;
            System.arraycopy(frame,0,dst,0,frame.length);return frame.length;
        }
        void close(){closed=true;try{record.stop();}catch(Exception ignored){}try{thread.join(1500);}catch(InterruptedException e){Thread.currentThread().interrupt();}}
    }
    private void startPump(int frameSize){if(continuous){lastAudioDrops=0;pump=new AudioPump(recorder,frameSize);}}
    private void closePump(){AudioPump p=pump;pump=null;if(p!=null)p.close();}
    private int readAudio(short[] input)throws InterruptedException{
        AudioPump p=pump;
        if(p==null)return recorder.read(input,0,input.length,AudioRecord.READ_BLOCKING);
        int n=p.read(input);int dropped=p.buffer.dropped();
        if(dropped!=lastAudioDrops){lastAudioDrops=dropped;Session.status="Przeciążenie rozpoznawania: pominięto "+dropped+" ramek audio";}
        return n;
    }
    private AudioSetup buildAudio()throws IOException{
        int[][] configs={{16000,1},{48000,1},{48000,2}};
        for(int[] c:configs){int rate=c[0],channels=c[1];AudioRecord r=null;try{int mask=channels==1?AudioFormat.CHANNEL_IN_MONO:AudioFormat.CHANNEL_IN_STEREO;int min=AudioRecord.getMinBufferSize(rate,mask,AudioFormat.ENCODING_PCM_16BIT);if(min<=0)continue;AudioRecord.Builder builder=new AudioRecord.Builder().setAudioFormat(new AudioFormat.Builder().setSampleRate(rate).setEncoding(AudioFormat.ENCODING_PCM_16BIT).setChannelMask(mask).build()).setBufferSizeInBytes(Math.max(min,rate*channels/2));if(playback){AudioPlaybackCaptureConfiguration.Builder cfgBuilder=new AudioPlaybackCaptureConfiguration.Builder(projection).addMatchingUsage(AudioAttributes.USAGE_MEDIA).addMatchingUsage(AudioAttributes.USAGE_GAME).addMatchingUsage(AudioAttributes.USAGE_UNKNOWN).excludeUid(android.os.Process.myUid());
                    for(android.content.pm.ResolveInfo engine:getPackageManager().queryIntentServices(new Intent(android.speech.tts.TextToSpeech.Engine.INTENT_ACTION_TTS_SERVICE),0))if(engine.serviceInfo!=null&&engine.serviceInfo.applicationInfo!=null)cfgBuilder.excludeUid(engine.serviceInfo.applicationInfo.uid);
                    builder.setAudioPlaybackCaptureConfig(cfgBuilder.build());}else{builder.setAudioSource(MediaRecorder.AudioSource.VOICE_RECOGNITION);}r=builder.build();if(r.getState()==AudioRecord.STATE_INITIALIZED)return new AudioSetup(r,rate,channels);}catch(Exception ignored){}if(r!=null)r.release();}
        throw new IOException("Nie udało się otworzyć źródła dźwięku. Sprawdź uprawnienia i wybierz inne źródło.");
    }
    private Translator getTranslator(Map<String,Translator> cache,String s,String t,long timeout)throws Exception{if(s.equals(t))return null;String key=s+"-"+t;Translator existing=cache.get(key);if(existing!=null)return existing;Translator created=Models.openTranslator(s,t,strictOffline,timeout);cache.put(key,created);return created;}
    private String pairName(String src,String dst){return src.toUpperCase(Locale.ROOT)+" → "+dst.toUpperCase(Locale.ROOT);}
    private void runCapture(){Model model=null;Recognizer recognizer=null;Translator translator=null;ThreadPoolExecutor translations=null;String failure=null;Map<String,Translator> cache=new HashMap<>();
        try{
            Languages.Speech speech=Languages.byCode(source);
            if(!Models.ready(this,speech))throw new IOException("Najpierw pobierz model mowy w aplikacji.");
            Session.status="Ładowanie lokalnego rozpoznawania mowy…";model=new Model(Models.modelDir(this,speech).getAbsolutePath());recognizer=new Recognizer(model,16000f);
            if(!source.equals(target)){Session.status="Sprawdzanie lokalnego modelu tłumaczenia…";translator=getTranslator(cache,source,target,90);}
            if(stopping.get())return;translations=new ThreadPoolExecutor(1,1,0L,TimeUnit.MILLISECONDS,new ArrayBlockingQueue<>(ContinuousBuffer.translationCapacity(continuous)));
            AudioSetup setup=buildAudio();recorder=setup.record;if(stopping.get())return;recorder.startRecording();if(recorder.getRecordingState()!=AudioRecord.RECORDSTATE_RECORDING)throw new IOException("AudioRecord nie rozpoczął nagrywania.");
            Session.captureReady=true;Session.status="Nasłuchiwanie… "+pairName(source,target);getSystemService(NotificationManager.class).notify(NOTICE,notice("Nasłuchiwanie • "+pairName(source,target)));
            final int rate=setup.rate,channels=setup.channels,factor=rate/16000;short[] input=new short[rate*channels/10];short[] pcm=new short[16000/10+8];long samples=0,segmentStart=0;int accum=0,accumFrames=0;long lastPartialUpdate=0;boolean hadSpeech=false,guarded=false;startPump(input.length);
            while(!stopping.get()){
                PairConfig change=requestedPair.getAndSet(null);
                if(change!=null){long changeStart=SystemClock.elapsedRealtime();long ms=samples*1000/16000;String finalText=new JSONObject(recognizer.getFinalResult()).optString("text","").trim();if(!finalText.isEmpty())submit(translator,translations,segmentStart,ms,finalText,source,target);recognizer.reset();hadSpeech=false;Session.partial="";output.stop();
                    boolean paused=false;Model candidateModel=null;Recognizer candidateRecognizer=null;
                    try{if(pump!=null)closePump();else recorder.stop();paused=true;Session.status="Ładowanie "+pairName(change.source,change.target)+"…";Translator nextTranslator=getTranslator(cache,change.source,change.target,15);
                        if(!change.source.equals(source)){candidateModel=new Model(Models.modelDir(this,Languages.byCode(change.source)).getAbsolutePath());candidateRecognizer=new Recognizer(candidateModel,16000f);}
                        if(stopping.get())break;
                        if(candidateRecognizer!=null){recognizer.close();model.close();recognizer=candidateRecognizer;model=candidateModel;candidateRecognizer=null;candidateModel=null;}
                        source=change.source;target=change.target;translator=nextTranslator;Session.switchDisplay(source,target);getSharedPreferences("settings",MODE_PRIVATE).edit().putString("source",source).putString("target",target).apply();Session.status="Nasłuchiwanie… "+pairName(source,target);getSystemService(NotificationManager.class).notify(NOTICE,notice("Nasłuchiwanie • "+pairName(source,target)));
                    }catch(Exception e){Session.status="Nie udało się zmienić języka: "+e.getMessage()+". Pozostawiono poprzednią parę.";}
                    finally{if(candidateRecognizer!=null)candidateRecognizer.close();if(candidateModel!=null)candidateModel.close();Session.switching=false;}
                    if(stopping.get())break;if(paused){recorder.startRecording();if(recorder.getRecordingState()!=AudioRecord.RECORDSTATE_RECORDING)throw new IOException("Nie udało się wznowić przechwytywania.");startPump(input.length);}samples+=Math.max(0,SystemClock.elapsedRealtime()-changeStart)*16;segmentStart=samples*1000/16000;accum=accumFrames=0;lastPartialUpdate=segmentStart;continue;
                }
                int n=readAudio(input);if(n<0){if(stopping.get())break;throw new IOException("AudioRecord błąd "+n);}if(n==0)continue;
                int out=0;long squares=0;for(int i=0;i+channels<=n;i+=channels){int mono=0;for(int c=0;c<channels;c++)mono+=input[i+c];mono/=channels;accum+=mono;accumFrames++;if(accumFrames>=factor){short v=(short)(accum/factor);pcm[out++]=v;squares+=(long)v*v;accum=0;accumFrames=0;}}
                if(out==0)continue;long before=samples;samples+=out;long ms=samples*1000/16000;
                if(ContinuousBuffer.guard(continuous,playback,headphones,output.microphoneGuard())){if(!guarded){recognizer.reset();hadSpeech=false;Session.partial="";guarded=true;}segmentStart=ms;Session.level=0;continue;}guarded=false;
                Session.level=(int)Math.min(100,Math.sqrt((double)squares/out)*100/3500);boolean finalized=recognizer.acceptWaveForm(pcm,out);
                if(!finalized&&(ms-lastPartialUpdate>=FastTiming.partial(chunkMillis))){lastPartialUpdate=ms;String partial=new JSONObject(recognizer.getPartialResult()).optString("partial","").trim();Session.partial=partial;if(!partial.isEmpty()&&!hadSpeech){hadSpeech=true;segmentStart=Math.max(segmentStart,before*1000/16000-500);}}
                boolean forced=!finalized&&hadSpeech&&ms-segmentStart>=chunkMillis;
                if(finalized||forced){String text=new JSONObject(finalized?recognizer.getResult():recognizer.getFinalResult()).optString("text","").trim();if(!text.isEmpty())submit(translator,translations,segmentStart,ms,text,source,target);if(forced)recognizer.reset();segmentStart=ms;hadSpeech=false;Session.partial="";}
                else if(!hadSpeech&&Session.level<2&&ms-segmentStart>1500)segmentStart=Math.max(0,ms-400);
            }
            String last=new JSONObject(recognizer.getFinalResult()).optString("text","").trim();if(!last.isEmpty())submit(translator,translations,segmentStart,samples*1000/16000,last,source,target);
        }catch(Exception e){if(!stopping.get())failure=e.getClass().getSimpleName()+": "+e.getMessage();}
        finally{
            Session.captureReady=false;Session.switching=false;closePump();AudioRecord r=recorder;recorder=null;if(r!=null){try{r.stop();}catch(Exception ignored){}r.release();}
            if(translations!=null){translations.shutdown();try{if(!translations.awaitTermination(25,TimeUnit.SECONDS))translations.shutdownNow();}catch(InterruptedException e){translations.shutdownNow();Thread.currentThread().interrupt();}}
            if(recognizer!=null)recognizer.close();if(model!=null)model.close();for(Translator t:cache.values())t.close();output.stop();
            Session.level=0;Session.partial="";Session.status=failure!=null?"Błąd: "+failure:"Zakończono. Możesz zapisać napisy.";main.post(this::finishOnMain);
        }
    }
    private void runAutoCapture(){
        AutoSpeech speech=null;ThreadPoolExecutor translations=null;String failure=null;
        Map<String,Translator> cache=new HashMap<>(),byLanguage=new HashMap<>();
        try{
            for(String code:autoCandidates){
                if(stopping.get())return;
                String dst=conversation?conversationPair.destination(code):target;
                if(!Models.pairReady(this,code,dst))throw new IOException("Najpierw pobierz modele AUTO: "+Languages.label(code));
                Session.status="AUTO: sprawdzanie tłumaczenia dla "+Languages.label(code)+"…";
                byLanguage.put(code,getTranslator(cache,code,dst,90));
            }
            if(stopping.get())return;
            speech=new AutoSpeech(this,autoCandidates,FastTiming.turbo(chunkMillis));
            if(stopping.get())return;
            translations=new ThreadPoolExecutor(1,1,0L,TimeUnit.MILLISECONDS,new ArrayBlockingQueue<>(ContinuousBuffer.translationCapacity(continuous)));
            AudioSetup setup=buildAudio();recorder=setup.record;if(stopping.get())return;
            recorder.startRecording();if(recorder.getRecordingState()!=AudioRecord.RECORDSTATE_RECORDING)throw new IOException("Nie uruchomiono nagrywania.");
            Session.captureReady=true;Session.status="AUTO: nasłuchiwanie — "+AutoLanguage.description(autoCandidates);
            getSystemService(NotificationManager.class).notify(NOTICE,notice(conversation?"Rozmowa: "+conversationPair.display():"AUTO: wykrywanie języka → "+target.toUpperCase(Locale.ROOT)));
            final int rate=setup.rate,channels=setup.channels,factor=rate/16000;
            short[] input=new short[rate*channels/10],pcm=new short[1600+8];
            long samples=0,segmentStart=0,lastSpeech=0,lastCheck=0,voiced=0;int accum=0,accumFrames=0;
            boolean startedPhrase=false,guarded=false;String previous="";startPump(input.length);
            // Independent segmentation: volume and ASR partials, with shared audio boundaries.
            while(!stopping.get()){
                int n=readAudio(input);
                if(n<0){if(stopping.get())break;throw new IOException("AudioRecord błąd "+n);}
                if(n==0)continue;
                int out=0;long squares=0;
                for(int i=0;i+channels<=n;i+=channels){int mono=0;for(int c=0;c<channels;c++)mono+=input[i+c];mono/=channels;accum+=mono;accumFrames++;if(accumFrames>=factor){short v=(short)(accum/factor);pcm[out++]=v;squares+=(long)v*v;accum=accumFrames=0;}}
                if(out==0)continue;
                samples+=out;long ms=samples*1000/16000;
                if(ContinuousBuffer.guard(continuous,playback,headphones,output.microphoneGuard())){if(!guarded){speech.reset();startedPhrase=false;voiced=0;Session.partial="";guarded=true;}segmentStart=ms;lastSpeech=ms;Session.level=0;continue;}
                guarded=false;
                double rms=Math.sqrt((double)squares/out);Session.level=(int)Math.min(100,rms*100/3500);
                if(rms>110){if(!startedPhrase){startedPhrase=true;segmentStart=Math.max(segmentStart,ms-400);}lastSpeech=ms;voiced+=out;}
                speech.accept(pcm,out);
                if(ms-lastCheck>=FastTiming.partial(chunkMillis)){lastCheck=ms;if(!startedPhrase&&speech.hasSpeech()){startedPhrase=true;segmentStart=Math.max(segmentStart,ms-700);lastSpeech=ms;}}
                // A short moment of silence or the configured maximum length ends a segment.
                if(FastTiming.endAuto(startedPhrase,ms,segmentStart,lastSpeech,chunkMillis)){
                    AutoLanguage.Choice result=speech.finish(voiced/16000.0,conversation?"":previous);
                    previous=publishDetected(result,byLanguage,translations,segmentStart,ms,previous);
                    segmentStart=ms;startedPhrase=false;voiced=0;
                }else if(!startedPhrase&&ms-segmentStart>1500){speech.reset();segmentStart=ms;voiced=0;}
            }
            if(startedPhrase)publishDetected(speech.finish(voiced/16000.0,conversation?"":previous),byLanguage,translations,segmentStart,samples*1000/16000,previous);
        }catch(Exception e){if(!stopping.get())failure=e.getClass().getSimpleName()+": "+e.getMessage();}
        finally{
            Session.captureReady=false;Session.switching=false;closePump();AudioRecord r=recorder;recorder=null;if(r!=null){try{r.stop();}catch(Exception ignored){}r.release();}
            if(translations!=null){translations.shutdown();try{if(!translations.awaitTermination(25,TimeUnit.SECONDS))translations.shutdownNow();}catch(InterruptedException e){translations.shutdownNow();Thread.currentThread().interrupt();}}
            if(speech!=null)speech.close();for(Translator t:cache.values())t.close();output.stop();
            Session.level=0;Session.partial="";Session.status=failure!=null?"Błąd AUTO: "+failure:"Zakończono. Możesz zapisać napisy.";main.post(this::finishOnMain);
        }
    }
    private String publishDetected(AutoLanguage.Choice choice,Map<String,Translator> translators,ThreadPoolExecutor queue,long start,long end,String previous){
        if(choice.winner==null){Session.status="AUTO: brak dostatecznie wyraźnej mowy — nasłuchiwanie…";return previous;}
        AutoLanguage.Evidence e=choice.winner;
        Session.detectedSource=e.code;Session.detectionUncertain=choice.uncertain;
        String dst=conversation?conversationPair.destination(e.code):target;
        if(dst==null)return previous;
        Session.status=(conversation?"Rozmowa: ":"AUTO: ")+Languages.label(e.code)+(choice.uncertain?" (niepewne)":"")+" → "+Languages.label(dst);
        submit(translators.get(e.code),queue,start,end,e.text,e.code,dst);
        return e.code;
    }
    private void publish(Session.Caption caption,String result,String dst){
        Session.translated(this,caption,result);
        if(stopping.get()||Session.switching||continuous&&!Session.continuousVoiceAllowed)return;
        if(conversation&&Session.conversation&&dst.equals(conversationPair.destination(caption.sourceLanguage))){
            output.autoSpeakConversation(caption.source,caption.sourceLanguage,result,dst,caption.end,playback);
        }else if(!conversation&&("auto".equals(Session.activeSource)||Session.activeSource.equals(caption.sourceLanguage))&&Session.activeTarget.equals(dst)){
            output.autoSpeak(caption.source,caption.sourceLanguage,result,dst,caption.end,playback);
        }
    }
    private void submit(Translator translator,ThreadPoolExecutor queue,long start,long end,String text,String src,String dst){Session.Caption caption=Session.append(this,start,end,text,src,dst);if(translator==null){publish(caption,text,dst);return;}try{queue.execute(()->{try{String result=Tasks.await(translator.translate(text),15,TimeUnit.SECONDS);publish(caption,result,dst);}catch(Exception e){if(!Session.switching)Session.status="Błąd tłumaczenia fragmentu. Zachowano oryginał.";}});}catch(RejectedExecutionException e){Session.status="Tłumaczenie nie nadąża. Zachowano tekst oryginalny.";}}
    private void finishOnMain(){stopping.set(true);Session.captureReady=false;Session.switching=false;output.stop();if(overlay!=null){overlay.hide();overlay=null;}Session.overlayStatus="Sesja zakończona";if(projection!=null){MediaProjection p=projection;projection=null;try{p.stop();}catch(Exception ignored){}}Session.active=false;Session.continuous=false;Session.continuousVoiceAllowed=false;Session.preparing=false;started=false;stopForeground(STOP_FOREGROUND_REMOVE);stopSelf();}
    @Override public void onDestroy(){stopping.set(true);Session.captureReady=false;Session.switching=false;if(output!=null)output.stop();AudioRecord r=recorder;if(r!=null)try{r.stop();}catch(Exception ignored){}if(overlay!=null)overlay.hide();if(projection!=null){try{projection.stop();}catch(Exception ignored){}}Session.active=false;super.onDestroy();}
}
