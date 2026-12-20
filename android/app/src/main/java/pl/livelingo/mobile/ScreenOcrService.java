package pl.livelingo.mobile;

import android.app.*;
import android.content.*;
import android.content.res.Configuration;
import android.graphics.*;
import android.graphics.drawable.GradientDrawable;
import android.hardware.display.*;
import android.media.*;
import android.media.projection.*;
import android.os.*;
import android.provider.Settings;
import android.view.*;
import android.widget.*;
import com.google.android.gms.tasks.Tasks;
import com.google.mlkit.vision.common.InputImage;
import com.google.mlkit.vision.text.*;
import com.google.mlkit.vision.text.latin.TextRecognizerOptions;
import java.nio.ByteBuffer;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicBoolean;

/** Screen capture with explicit consent. Separate state, notification and overlay from speech. */
public final class ScreenOcrService extends Service {
    static final String STOP="pl.livelingo.OCR_STOP";static volatile boolean active=false,launching=false;
    static volatile String status="Gotowy",original="",translated="";
    static final OcrHistory history=new OcrHistory();
    private static final int NOTICE=9751;
    private final Handler ui=new Handler(Looper.getMainLooper());
    private HandlerThread captureThread;private Handler captureHandler;private MediaProjection projection;private VirtualDisplay display;private ImageReader reader;
    private ExecutorService work;private TextRecognizer recognizer;private TextTranslator translator;
    private final AtomicBoolean processing=new AtomicBoolean();private volatile boolean stopping;
    private long lastFrame,startTime;private int interval=850,left=0,right=100,top=68,bottom=100;private int blank;private String last="";
    private final LinkedHashMap<String,String> cache=new LinkedHashMap<>();private boolean read,overlayRequested;private String target;
    private WindowManager wm;private LinearLayout overlay;private TextView overlayText;private SpeechOutput speaker;
    @Override public IBinder onBind(Intent i){return null;}
    @Override public int onStartCommand(Intent i,int flags,int id){
        if(i==null||STOP.equals(i.getAction())){finish("OCR zatrzymany.");return START_NOT_STICKY;}
        if(active)return START_NOT_STICKY;
        launching=false;
        active=true;stopping=false;original="";translated="";status="Uruchamianie OCR…";startTime=SystemClock.elapsedRealtime();history.reset();
        try{
            NotificationManager nm=getSystemService(NotificationManager.class);nm.createNotificationChannel(new NotificationChannel("live_ocr","Tłumaczenie ekranu",NotificationManager.IMPORTANCE_LOW));
            PendingIntent open=PendingIntent.getActivity(this,9751,new Intent(this,SubtitleToolsActivity.class),PendingIntent.FLAG_IMMUTABLE|PendingIntent.FLAG_UPDATE_CURRENT);
            PendingIntent stop=PendingIntent.getService(this,9752,new Intent(this,ScreenOcrService.class).setAction(STOP),PendingIntent.FLAG_IMMUTABLE|PendingIntent.FLAG_UPDATE_CURRENT);
            Notification n=new Notification.Builder(this,"live_ocr").setSmallIcon(android.R.drawable.ic_menu_view).setContentTitle("LiveLingo • tłumaczenie ekranu").setContentText("OCR aktywne – dotknij, aby otworzyć").setContentIntent(open).setOngoing(true).addAction(0,"Zatrzymaj",stop).build();
            startForeground(NOTICE,n,android.content.pm.ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PROJECTION);
            if(Session.active||TorsteinOcrActivity.busy)throw new IllegalStateException("Najpierw zatrzymaj tłumaczenie mowy lub Torstein OCR.");
            interval=i.getIntExtra("interval",850);left=i.getIntExtra("left",0);right=i.getIntExtra("right",100);top=i.getIntExtra("top",68);bottom=i.getIntExtra("bottom",100);
            read=i.getBooleanExtra("read",false);overlayRequested=i.getBooleanExtra("overlay",true);target=i.getStringExtra("target");String source=i.getStringExtra("source");
            recognizer=OcrScripts.create(i.getIntExtra("ocrScript",0));translator=new TextTranslator(source,target,Models.offlineOnly(this));work=Executors.newSingleThreadExecutor();
            if(read)speaker=SpeechOutput.get(this);
            captureThread=new HandlerThread("LiveLingo-screen");captureThread.start();captureHandler=new Handler(captureThread.getLooper());
            MediaProjectionManager manager=getSystemService(MediaProjectionManager.class);Intent token=i.getParcelableExtra("projection");projection=manager.getMediaProjection(i.getIntExtra("result",Activity.RESULT_CANCELED),token);
            if(projection==null)throw new IllegalStateException("Brak zgody na ekran.");
            projection.registerCallback(new MediaProjection.Callback(){
                @Override public void onStop(){finish("Przechwytywanie zakończone przez system.");}
                @Override public void onCapturedContentResize(int w,int h){if(!stopping&&w>0&&h>0)resize(w,h);}
            },ui);
            android.util.DisplayMetrics metrics=new android.util.DisplayMetrics();getSystemService(WindowManager.class).getDefaultDisplay().getRealMetrics(metrics);
            reader=createReader(metrics.widthPixels,metrics.heightPixels);
            display=projection.createVirtualDisplay("LiveLingo OCR",metrics.widthPixels,metrics.heightPixels,metrics.densityDpi,DisplayManager.VIRTUAL_DISPLAY_FLAG_AUTO_MIRROR,reader.getSurface(),null,captureHandler);
            if(overlayRequested){if(Settings.canDrawOverlays(this))showOverlay();else status="Brak nakładki. Użyj PiP lub podglądu w aplikacji.";}
            status=Models.offlineOnly(this)?"OCR offline. Używa wyłącznie pobranych modeli.":"OCR aktywne. Otwórz film lub grę. Pierwsze tłumaczenie może pobrać model.";
        }catch(Exception e){finish("OCR: "+e.getMessage());}return START_NOT_STICKY;
    }
    private ImageReader createReader(int w,int h){
        ImageReader r=ImageReader.newInstance(w,h,PixelFormat.RGBA_8888,2);r.setOnImageAvailableListener(this::frame,captureHandler);return r;
    }
    private void resize(int w,int h){
        if(display==null||reader==null||reader.getWidth()==w&&reader.getHeight()==h)return;
        try{ImageReader old=reader;reader=createReader(w,h);display.resize(w,h,getResources().getDisplayMetrics().densityDpi);display.setSurface(reader.getSurface());old.close();}catch(Exception e){finish("Błąd zmiany rozmiaru ekranu: "+e.getMessage());}
    }
    @Override public void onConfigurationChanged(Configuration c){super.onConfigurationChanged(c);if(Build.VERSION.SDK_INT<34&&active){android.util.DisplayMetrics m=new android.util.DisplayMetrics();getSystemService(WindowManager.class).getDefaultDisplay().getRealMetrics(m);resize(m.widthPixels,m.heightPixels);}}
    private void frame(ImageReader r){
        Image image=null;Bitmap bitmap=null,crop=null;boolean submitted=false,claimed=false;
        try{
            image=r.acquireLatestImage();if(image==null||stopping)return;
            long now=SystemClock.elapsedRealtime();if(now-lastFrame<interval||!processing.compareAndSet(false,true))return;claimed=true;lastFrame=now;
            Image.Plane plane=image.getPlanes()[0];int w=image.getWidth(),h=image.getHeight();
            int x=Math.max(0,Math.min(w-1,w*left/100)),y=Math.max(0,Math.min(h-1,h*top/100)),cw=Math.max(1,Math.min(w-x,w*right/100-x)),ch=Math.max(1,Math.min(h-y,h*bottom/100-y));
            ByteBuffer source=plane.getBuffer().duplicate();ByteBuffer packed=ByteBuffer.allocateDirect(cw*ch*4);
            for(int row=0;row<ch;row++){int offset=(y+row)*plane.getRowStride()+x*plane.getPixelStride();source.clear();source.position(offset);source.limit(offset+cw*4);packed.put(source);}
            packed.flip();crop=Bitmap.createBitmap(cw,ch,Bitmap.Config.ARGB_8888);crop.copyPixelsFromBuffer(packed);
            Bitmap frame=crop;long at=Math.max(0,now-startTime);work.execute(()->recognize(frame,at));submitted=true;crop=null;
        }catch(Exception e){if(!stopping)status="OCR: "+e.getMessage();}
        finally{if(image!=null)image.close();if(bitmap!=null)bitmap.recycle();if(crop!=null)crop.recycle();if(claimed&&!submitted)processing.set(false);}
    }
    private void recognize(Bitmap bitmap,long at){
        try{
            if(stopping)return;
            String text=Tasks.await(recognizer.process(InputImage.fromBitmap(bitmap,0)),25,TimeUnit.SECONDS).getText().trim().replaceAll("\\s+"," ");
            if(stopping)return;
            if(text.isEmpty()){
                if(++blank>=3){last="";original="";translated="";history.update(at,"","");ui.post(this::updateOverlay);}return;
            }
            blank=0;if(last.equals(text))return;
            original=text;status="Tłumaczenie ekranu…";
            String result=cache.get(text);if(result==null){result=translator.translate(text);if(cache.size()>180)cache.clear();cache.put(text,result);}
            if(stopping)return;last=text;translated=result;history.update(at,text,result);status="OCR aktywne";final String spoken=result;
            ui.post(()->{if(stopping)return;updateOverlay();if(read&&speaker!=null)speaker.readNow(spoken,target);});
        }catch(Exception e){if(!stopping)status="OCR: "+(e.getMessage()==null?"sprawdź model tłumaczeń":e.getMessage());}
        finally{bitmap.recycle();processing.set(false);}
    }
    private int dp(int n){return Math.round(n*getResources().getDisplayMetrics().density);}
    private void showOverlay(){
        try{
            wm=getSystemService(WindowManager.class);overlay=new LinearLayout(this);overlay.setOrientation(LinearLayout.VERTICAL);overlay.setPadding(dp(13),dp(8),dp(13),dp(8));GradientDrawable bg=new GradientDrawable();bg.setColor(0xe9101820);bg.setCornerRadius(dp(14));overlay.setBackground(bg);
            TextView title=new TextView(this);title.setText("LiveLingo OCR · przesuń / dotknij ×, by zamknąć");title.setTextColor(0xff83e8ba);title.setTextSize(12);overlay.addView(title);
            overlayText=new TextView(this);overlayText.setTextColor(Color.WHITE);overlayText.setTextSize(21);overlayText.setGravity(Gravity.CENTER);overlayText.setMaxLines(6);overlay.addView(overlayText);
            Button close=new Button(this);close.setText("× Zatrzymaj OCR");close.setAllCaps(false);close.setOnClickListener(v->finish("OCR zatrzymany."));overlay.addView(close);
            int width=Math.min(getResources().getDisplayMetrics().widthPixels-dp(20),dp(550));WindowManager.LayoutParams p=new WindowManager.LayoutParams(width,-2,WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY,WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE|WindowManager.LayoutParams.FLAG_NOT_TOUCH_MODAL|WindowManager.LayoutParams.FLAG_SECURE,PixelFormat.TRANSLUCENT);
            p.gravity=Gravity.TOP|Gravity.START;p.x=dp(10);p.y=dp(48);title.setOnTouchListener(new View.OnTouchListener(){float x,y;int sx,sy;public boolean onTouch(View v,MotionEvent e){if(e.getAction()==MotionEvent.ACTION_DOWN){x=e.getRawX();y=e.getRawY();sx=p.x;sy=p.y;return true;}if(e.getAction()==MotionEvent.ACTION_MOVE){p.x=Math.max(0,sx+(int)(e.getRawX()-x));p.y=Math.max(0,sy+(int)(e.getRawY()-y));try{wm.updateViewLayout(overlay,p);}catch(Exception ignored){}return true;}return e.getAction()==MotionEvent.ACTION_UP;}});
            wm.addView(overlay,p);updateOverlay();
        }catch(Exception e){status="Nakładka niedostępna. Użyj podglądu/PiP.";overlay=null;}
    }
    private void updateOverlay(){if(overlayText!=null)overlayText.setText(translated.isEmpty()?"Oczekiwanie na tekst…":translated);}
    private void finish(String message){if(stopping)return;stopping=true;status=message;stopSelf();}
    @Override public void onDestroy(){
        stopping=true;history.finish(Math.max(0,SystemClock.elapsedRealtime()-startTime));active=false;launching=false;
        if(overlay!=null){try{wm.removeView(overlay);}catch(Exception ignored){}overlay=null;}if(read&&speaker!=null)speaker.stop();
        if(display!=null){display.release();display=null;}if(reader!=null){reader.close();reader=null;}
        if(projection!=null){projection.stop();projection=null;}if(captureThread!=null)captureThread.quitSafely();
        if(work!=null){work.shutdownNow();final ExecutorService old=work;final TextTranslator t=translator;final TextRecognizer rec=recognizer;new Thread(()->{try{old.awaitTermination(15,TimeUnit.SECONDS);}catch(InterruptedException ignored){}if(t!=null)t.close();if(rec!=null)rec.close();},"OCR-cleanup").start();}else{if(translator!=null)translator.close();if(recognizer!=null)recognizer.close();}
        stopForeground(STOP_FOREGROUND_REMOVE);super.onDestroy();
    }
}
