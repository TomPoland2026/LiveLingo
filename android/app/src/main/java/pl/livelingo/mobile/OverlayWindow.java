package pl.livelingo.mobile;

import android.content.Context;
import android.graphics.Color;
import android.graphics.PixelFormat;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.hardware.display.DisplayManager;
import android.os.Build;
import android.os.Handler;
import android.os.Looper;
import android.provider.Settings;
import android.util.DisplayMetrics;
import android.view.*;
import android.widget.*;

/** Accessible overlay with explicit permission/error diagnostics and finite test mode. */
final class OverlayWindow {
    private final Context app;private Context ctx;private WindowManager wm;private final Handler handler=new Handler(Looper.getMainLooper());
    private LinearLayout panel;private TextView translation,source,heading,voiceToggle;private final Runnable swap;private final SpeechOutput output;private WindowManager.LayoutParams params;
    private final boolean showOriginal,testMode;private final float fontSize;private final int opacity;private boolean visible;private int displayWidth,displayHeight;
    OverlayWindow(Context context,boolean original,float size,int alpha,Runnable swap){this(context,original,size,alpha,swap,false);}
    OverlayWindow(Context context,boolean original,float size,int alpha,Runnable swap,boolean test){app=context.getApplicationContext();this.swap=swap;output=SpeechOutput.get(context);showOriginal=original;fontSize=size;opacity=alpha;testMode=test;}
    boolean isVisible(){return visible;}
    int dp(float v){return Math.round(v*(ctx==null?app:ctx).getResources().getDisplayMetrics().density);}
    private void displaySize(){
        try{if(Build.VERSION.SDK_INT>=30){android.graphics.Rect b=wm.getMaximumWindowMetrics().getBounds();displayWidth=b.width();displayHeight=b.height();}else{DisplayMetrics m=new DisplayMetrics();wm.getDefaultDisplay().getRealMetrics(m);displayWidth=m.widthPixels;displayHeight=m.heightPixels;}}catch(Exception ignored){DisplayMetrics m=ctx.getResources().getDisplayMetrics();displayWidth=m.widthPixels;displayHeight=m.heightPixels;}
        displayWidth=Math.max(dp(180),displayWidth);displayHeight=Math.max(dp(180),displayHeight);
    }
    private void report(String text){Session.overlayStatus=text;Session.overlayVisible=!testMode&&visible;}
    boolean show(){
        if(visible)return true;
        if(!Settings.canDrawOverlays(app)){report("Brak uprawnienia „Wyświetlanie nad innymi aplikacjami”");return false;}
        try{
            ctx=app;
            if(Build.VERSION.SDK_INT>=30){DisplayManager dm=(DisplayManager)app.getSystemService(Context.DISPLAY_SERVICE);Display display=dm==null?null:dm.getDisplay(Display.DEFAULT_DISPLAY);if(display!=null)ctx=app.createDisplayContext(display).createWindowContext(WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY,null);}
            wm=(WindowManager)ctx.getSystemService(Context.WINDOW_SERVICE);if(wm==null)throw new IllegalStateException("Brak usługi okien");
            displaySize();
            panel=new LinearLayout(ctx);panel.setOrientation(LinearLayout.VERTICAL);panel.setPadding(dp(13),dp(8),dp(13),dp(12));GradientDrawable bg=new GradientDrawable();bg.setColor(Color.argb((int)(255*opacity/100f),10,15,24));bg.setCornerRadius(dp(18));bg.setStroke(dp(1),Color.rgb(52,80,87));panel.setBackground(bg);
            LinearLayout row=new LinearLayout(ctx);row.setGravity(Gravity.CENTER_VERTICAL);TextView title=new TextView(ctx);heading=title;title.setText(testMode?"LiveLingo • TEST":"●  LiveLingo");title.setTextSize(12);title.setTextColor(Color.rgb(98,232,193));title.setTypeface(null,Typeface.BOLD);row.addView(title,new LinearLayout.LayoutParams(0,dp(34),1));
            if(!testMode){
                TextView reverse=new TextView(ctx);reverse.setText("↔");reverse.setGravity(Gravity.CENTER);reverse.setTextColor(Color.WHITE);reverse.setTextSize(20);reverse.setContentDescription("Zamień kierunek tłumaczenia");row.addView(reverse,new LinearLayout.LayoutParams(dp(42),dp(34)));reverse.setOnClickListener(v->swap.run());
                voiceToggle=new TextView(ctx);voiceToggle.setGravity(Gravity.CENTER);voiceToggle.setTextSize(17);voiceToggle.setContentDescription("Włącz lub wyłącz odczyt głosowy");row.addView(voiceToggle,new LinearLayout.LayoutParams(dp(42),dp(34)));voiceToggle.setOnClickListener(v->output.configure(!output.automatic,output.rate,output.volume));
            }
            TextView close=new TextView(ctx);close.setText("×");close.setGravity(Gravity.CENTER);close.setTextColor(Color.WHITE);close.setTextSize(25);close.setContentDescription("Ukryj okienko");row.addView(close,new LinearLayout.LayoutParams(dp(42),dp(34)));close.setOnClickListener(v->{hide();report(testMode?"Test nakładki zakończony.":"Nakładka ukryta — można ją przywrócić.");});panel.addView(row);
            translation=new TextView(ctx);translation.setTextColor(Color.WHITE);translation.setTextSize(fontSize);translation.setGravity(Gravity.CENTER);translation.setTypeface(null,Typeface.BOLD);translation.setMaxLines(5);translation.setText(testMode?"Witaj! To jest test okienka tłumaczenia.":"Nasłuchiwanie…");panel.addView(translation,new LinearLayout.LayoutParams(-1,-2));
            source=new TextView(ctx);source.setTextColor(Color.rgb(171,190,204));source.setTextSize(Math.max(12,fontSize-5));source.setGravity(Gravity.CENTER);source.setPadding(0,dp(5),0,0);source.setMaxLines(4);source.setText(testMode?"Hello! This is a subtitle window test.":"");source.setVisibility(testMode?View.VISIBLE:View.GONE);panel.addView(source,new LinearLayout.LayoutParams(-1,-2));
            int width=OverlayPlacement.width(displayWidth,dp(9),dp(540));params=new WindowManager.LayoutParams(width,-2,WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY,WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE|WindowManager.LayoutParams.FLAG_NOT_TOUCH_MODAL,PixelFormat.TRANSLUCENT);params.gravity=Gravity.TOP|Gravity.START;params.x=(displayWidth-width)/2;params.y=OverlayPlacement.initialY(displayHeight,dp(180));params.setTitle("LiveLingo napisy");
            View.OnTouchListener drag=new View.OnTouchListener(){float startX,startY;int x,y;public boolean onTouch(View v,android.view.MotionEvent e){if(e.getAction()==MotionEvent.ACTION_DOWN){startX=e.getRawX();startY=e.getRawY();x=params.x;y=params.y;return true;}if(e.getAction()==MotionEvent.ACTION_MOVE){params.x=OverlayPlacement.clamp(x+(int)(e.getRawX()-startX),displayWidth,Math.max(params.width,panel.getWidth()));params.y=OverlayPlacement.clamp(y+(int)(e.getRawY()-startY),displayHeight,Math.max(dp(60),panel.getHeight())+dp(24));update();return true;}return e.getAction()==MotionEvent.ACTION_UP;}};
            title.setOnTouchListener(drag);translation.setOnTouchListener(drag);source.setOnTouchListener(drag);
            wm.addView(panel,params);visible=true;report(testMode?"Test nakładki widoczny (10 s).":"Nakładka aktywna");handler.post(refresh);
            if(testMode)handler.postDelayed(()->{if(visible){hide();report("Test nakładki zakończony.");}},10000);
            return true;
        }catch(Exception e){hide();report("Błąd okienka: "+e.getClass().getSimpleName()+" • "+(e.getMessage()==null?"sprawdź ustawienia":e.getMessage()));return false;}
    }
    private void update(){try{if(visible&&panel!=null)wm.updateViewLayout(panel,params);}catch(Exception e){hide();report("Okienko zostało odłączone: "+e.getClass().getSimpleName());}}
    private final Runnable refresh=new Runnable(){public void run(){
        if(!visible)return;
        if(!Settings.canDrawOverlays(app)){hide();report("Uprawnienie nakładki zostało cofnięte");return;}
        int oldWidth=displayWidth,oldHeight=displayHeight;displaySize();
        if(oldWidth!=displayWidth||oldHeight!=displayHeight){params.width=OverlayPlacement.width(displayWidth,dp(9),dp(540));params.x=(displayWidth-params.width)/2;params.y=OverlayPlacement.initialY(displayHeight,Math.max(dp(180),panel.getHeight()));update();if(!visible)return;}
        if(!testMode){
            heading.setText("LiveLingo · "+Session.directionDisplay());voiceToggle.setText(output.automatic?"🔊":"🔇");voiceToggle.setTextColor(output.automatic?Color.rgb(98,232,193):Color.LTGRAY);
            String text=Session.current,orig=Session.original;if(text.isEmpty())text=Session.partial.isEmpty()?(orig.isEmpty()?"Nasłuchiwanie…":"Tłumaczenie…"):Session.partial;
            translation.setText(text);source.setText(showOriginal&&!orig.equals(text)?orig:"");source.setVisibility(showOriginal&&!orig.isEmpty()&&!orig.equals(text)?View.VISIBLE:View.GONE);
            int y=OverlayPlacement.clamp(params.y,displayHeight,Math.max(dp(60),panel.getHeight())+dp(24));if(y!=params.y){params.y=y;update();}
        }
        handler.postDelayed(this,250);
    }};
    void hide(){visible=false;handler.removeCallbacksAndMessages(null);if(panel!=null){try{if(wm!=null)wm.removeViewImmediate(panel);}catch(Exception ignored){}panel=null;}if(!testMode)Session.overlayVisible=false;}
}
