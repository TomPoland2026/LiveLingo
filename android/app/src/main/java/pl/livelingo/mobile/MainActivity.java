package pl.livelingo.mobile;

import android.Manifest;
import android.app.*;
import android.content.*;
import android.content.pm.PackageManager;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.media.projection.MediaProjectionManager;
import android.media.AudioManager;
import android.net.Uri;
import android.os.*;
import android.provider.Settings;
import android.view.*;
import android.widget.*;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.*;
import java.util.Locale;

public class MainActivity extends Activity {
    private static final int BG=0xff0d111a,PANEL=0xff181f2b,FIELD=0xff232c3a,FG=0xffedf5f8,MUTED=0xffa4b5c8,ACCENT=0xff62e8c1;
    private static final int RECORD=11,PROJECTION=12,EXPORT_SRT=13,EXPORT_TXT=14;
    private TextView overlayPermission,overlayDetail,pipHeading,pipCaption,pipSource;private LinearLayout pipPanel;private Button permissionButton,showWindowButton,pipButton;private OverlayWindow testWindow;private boolean waitingOverlaySettings,pipAfterStart,resumed,pipLiveSession;private long lastPermissionRefresh;
    private final Handler handler=new Handler(Looper.getMainLooper());
    private Switch strictOffline,headphones,fastVoice,continuousMode;private Button offlinePrepare,offlineTest;private Switch autoMode,conversationMode,translationOnlySwitch;private Button autoSelect,conversationSelect,conversationPrepare;private TextView autoDetails,conversationDetails;private Spinner source,target,capture,chunk;private Switch showOverlay,showOriginal,bilingual,voiceSwitch;private SeekBar size,opacity,voiceRate,voiceVolume,mediaVolume;private AudioManager audioManager;private TextView mediaLabel;private boolean mediaDragging;private TextView sizeLabel,opacityLabel,status,preview,original,history,counter,badge;private ProgressBar meter;
    private Button prepare,prepareBoth,start,stop,demo,applyLanguages,swap;private Button[] presets;private TextView voiceInfo,activePair,rateLabel,volumeLabel;private SpeechOutput output;private boolean syncingVoice=false;private String lastActivePair="";private ScrollView scroll;private LinearLayout root;private int lastRevision=-1;private boolean demoActive=false;private String exportData;private int lastVoice=-1,lastTarget=-1;private boolean lastAutoVisual;private int priorCapture=0;private boolean priorOverlay=true;
    @Override public void onCreate(Bundle b){super.onCreate(b);Session.load(this);output=SpeechOutput.get(this);audioManager=(AudioManager)getSystemService(AUDIO_SERVICE);setVolumeControlStream(AudioManager.STREAM_MUSIC);getWindow().setStatusBarColor(BG);getWindow().setNavigationBarColor(BG);build();if(isInPictureInPictureMode()){pipLiveSession=Session.active;scroll.setVisibility(View.GONE);pipPanel.setVisibility(View.VISIBLE);updatePipText();}handler.post(refresh);}
    private int dp(float x){return Math.round(x*getResources().getDisplayMetrics().density);}
    private GradientDrawable shape(int color,int radius){GradientDrawable bg=new GradientDrawable();bg.setColor(color);bg.setCornerRadius(dp(radius));return bg;}
    private TextView text(String value,int sp,int color,boolean bold){TextView t=new TextView(this);t.setText(value);t.setTextSize(sp);t.setTextColor(color);if(bold)t.setTypeface(null,Typeface.BOLD);return t;}
    private void gap(LinearLayout layout,int height){View v=new View(this);layout.addView(v,new LinearLayout.LayoutParams(1,dp(height)));}
    private LinearLayout card(LinearLayout parent){LinearLayout c=new LinearLayout(this);c.setOrientation(LinearLayout.VERTICAL);c.setPadding(dp(16),dp(15),dp(16),dp(15));c.setBackground(shape(PANEL,18));parent.addView(c,new LinearLayout.LayoutParams(-1,-2));return c;}
    private void label(LinearLayout c,String s){TextView t=text(s,13,MUTED,true);c.addView(t);gap(c,5);}
    private Spinner spinner(LinearLayout c,Object[] options,int index){Spinner s=new Spinner(this,Spinner.MODE_DROPDOWN);ArrayAdapter<Object> adapter=new ArrayAdapter<Object>(this,android.R.layout.simple_spinner_item,options){@Override public View getView(int p,View v,android.view.ViewGroup g){TextView t=(TextView)super.getView(p,v,g);t.setTextColor(FG);t.setTextSize(15);t.setPadding(dp(12),dp(9),dp(8),dp(9));return t;}@Override public View getDropDownView(int p,View v,android.view.ViewGroup g){TextView t=(TextView)super.getDropDownView(p,v,g);t.setTextColor(FG);t.setTextSize(16);t.setBackgroundColor(FIELD);t.setPadding(dp(14),dp(12),dp(14),dp(12));return t;}};adapter.setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item);s.setAdapter(adapter);s.setSelection(index);s.setBackground(shape(FIELD,10));c.addView(s,new LinearLayout.LayoutParams(-1,dp(49)));return s;}
    private Button button(String name,boolean primary,Runnable action){Button b=new Button(this);b.setText(name);b.setAllCaps(false);b.setTextSize(15);b.setTypeface(null,Typeface.BOLD);b.setTextColor(primary?0xff122c27:FG);b.setBackground(shape(primary?ACCENT:FIELD,12));b.setMinHeight(dp(48));b.setPadding(dp(12),dp(8),dp(12),dp(8));b.setOnClickListener(v->action.run());return b;}
    private LinearLayout row(LinearLayout parent){LinearLayout r=new LinearLayout(this);r.setOrientation(LinearLayout.HORIZONTAL);r.setGravity(Gravity.CENTER_VERTICAL);parent.addView(r,new LinearLayout.LayoutParams(-1,-2));return r;}
    private void pair(LinearLayout p,View a,View b){LinearLayout r=row(p);LinearLayout.LayoutParams lp=new LinearLayout.LayoutParams(0,dp(48),1);lp.setMargins(0,0,dp(7),0);r.addView(a,lp);r.addView(b,new LinearLayout.LayoutParams(0,dp(48),1));}
    private Switch toggle(LinearLayout c,String label,boolean enabled){Switch s=new Switch(this);s.setText(label);s.setTextColor(FG);s.setTextSize(14);s.setChecked(enabled);c.addView(s,new LinearLayout.LayoutParams(-1,dp(44)));return s;}
    private SeekBar slider(LinearLayout c,int max,int value){SeekBar s=new SeekBar(this);s.setMax(max);s.setProgress(value);c.addView(s,new LinearLayout.LayoutParams(-1,dp(37)));return s;}
    private void build(){
        root=new LinearLayout(this);root.setOrientation(LinearLayout.VERTICAL);root.setBackgroundColor(BG);setContentView(root);
        root.setOnApplyWindowInsetsListener((v,insets)->{if(isInPictureInPictureMode()){v.setPadding(0,0,0,0);return insets;}if(Build.VERSION.SDK_INT>=30){android.graphics.Insets a=insets.getInsets(WindowInsets.Type.systemBars()|WindowInsets.Type.displayCutout());v.setPadding(a.left,a.top,a.right,a.bottom);}else v.setPadding(0,insets.getSystemWindowInsetTop(),0,insets.getSystemWindowInsetBottom());return insets;});root.requestApplyInsets();
        scroll=new ScrollView(this);scroll.setFillViewport(true);root.addView(scroll,new LinearLayout.LayoutParams(-1,-1));LinearLayout body=new LinearLayout(this);body.setOrientation(LinearLayout.VERTICAL);body.setPadding(dp(18),dp(18),dp(18),dp(24));scroll.addView(body);
        LinearLayout header=row(body);LinearLayout brand=new LinearLayout(this);brand.setOrientation(LinearLayout.VERTICAL);header.addView(brand,new LinearLayout.LayoutParams(0,-2,1));brand.addView(text("LiveLingo",32,FG,true));brand.addView(text("MOBILE 1.6  /  ROZMOWA",11,ACCENT,true));badge=text("● GOTOWY",11,ACCENT,true);header.addView(badge);gap(body,18);Button subtitleTools=button("Tłumaczenie ekranu i plików napisów",false,()->startActivity(new Intent(this,SubtitleToolsActivity.class)));body.addView(subtitleTools,new LinearLayout.LayoutParams(-1,dp(48)));gap(body,7);body.addView(button("Torstein OCR – obrazy, PDF i aparat",false,()->startActivity(new Intent(this,TorsteinOcrActivity.class))),new LinearLayout.LayoutParams(-1,dp(48)));gap(body,10);
        LinearLayout monitor=card(body);LinearLayout info=row(monitor);info.addView(text("NA ŻYWO",11,ACCENT,true),new LinearLayout.LayoutParams(0,-2,1));counter=text("0 napisów",12,MUTED,true);info.addView(counter);gap(monitor,14);preview=text("Rozpocznij nasłuchiwanie",23,FG,true);preview.setGravity(Gravity.CENTER);monitor.addView(preview,new LinearLayout.LayoutParams(-1,-2));original=text("Tłumaczenie pojawi się tutaj.",14,MUTED,false);original.setGravity(Gravity.CENTER);monitor.addView(original);gap(monitor,14);meter=new ProgressBar(this,null,android.R.attr.progressBarStyleHorizontal);meter.setMax(100);monitor.addView(meter,new LinearLayout.LayoutParams(-1,dp(8)));gap(monitor,9);status=text(Session.status,13,MUTED,false);monitor.addView(status);gap(monitor,8);activePair=text("EN → PL",13,ACCENT,true);monitor.addView(activePair);gap(monitor,9);pair(monitor,button("Odczytaj ostatni",false,this::readLast),button("Zatrzymaj głos",false,()->output.stop()));gap(monitor,8);start=button("▶ Rozpocznij",true,this::startRequest);stop=button("■ Zatrzymaj",false,this::stopCapture);pair(monitor,start,stop);gap(body,12);
        LinearLayout talk=card(body);talk.addView(text("Rozmowa dwukierunkowa",20,FG,true));gap(talk,6);
        conversationMode=toggle(talk,"Automatyczny tłumacz rozmowy ↔",getSharedPreferences("settings",MODE_PRIVATE).getBoolean("conversationMode",false));
        conversationDetails=text("",13,ACCENT,true);talk.addView(conversationDetails);gap(talk,8);
        translationOnlySwitch=toggle(talk,"Czytaj tylko tłumaczenie",output.translationOnly);
        translationOnlySwitch.setOnCheckedChangeListener((b,checked)->{output.configureConversationReading(checked);updateAutoDetails();});
        gap(talk,5);
        conversationSelect=button("Wybierz dwa języki rozmowy",false,this::selectConversationLanguages);talk.addView(conversationSelect,new LinearLayout.LayoutParams(-1,dp(48)));gap(talk,7);
        conversationPrepare=button("Pobierz modele rozmowy",false,this::prepareModels);talk.addView(conversationPrepare,new LinearLayout.LayoutParams(-1,dp(48)));gap(talk,7);
        talk.addView(text("Mów w jednym z dwóch języków. Aplikacja sama zmieni kierunek. Domyślnie odczytuje tylko tłumaczenie, bez powtarzania oryginału. Wyłącz przełącznik, aby czytać obie wersje. Zmiana działa od kolejnego odczytu.",12,MUTED,false));gap(body,12);
        LinearLayout windows=card(body);windows.addView(text("Okienko tłumaczenia",20,FG,true));gap(windows,8);overlayPermission=text("",14,ACCENT,true);windows.addView(overlayPermission);overlayDetail=text(Session.overlayStatus,12,MUTED,false);windows.addView(overlayDetail);gap(windows,10);
        permissionButton=button("Nadaj uprawnienie",true,this::openOverlaySettings);showWindowButton=button("Test okienka",false,this::showWindow);pair(windows,permissionButton,showWindowButton);gap(windows,8);
        Button appInfo=button(Build.VERSION.SDK_INT>=36?"Odblokuj ustawienia • Android 16":"Informacje o aplikacji",false,this::openAppInfo);windows.addView(appInfo,new LinearLayout.LayoutParams(-1,dp(48)));gap(windows,8);
        pipButton=button("▣  Napisy w małym oknie (PiP)",false,this::requestPip);windows.addView(pipButton,new LinearLayout.LayoutParams(-1,dp(48)));gap(windows,6);windows.addView(text("PiP to systemowe małe okno, które nie wymaga uprawnienia nakładki. Może wymagać osobnej zgody w ustawieniach obrazu w obrazie.",12,MUTED,false));gap(body,12);
        LinearLayout quick=card(body);quick.addView(text("Szybkie języki",20,FG,true));gap(quick,9);presets=new Button[]{button("EN → PL",true,()->choosePair("en","pl",true)),button("PL → EN",false,()->choosePair("pl","en",true)),button("DE → PL",false,()->choosePair("de","pl",true)),button("UK → PL",false,()->choosePair("uk","pl",true))};pair(quick,presets[0],presets[1]);gap(quick,7);pair(quick,presets[2],presets[3]);gap(quick,8);autoMode=toggle(quick,"Automatycznie wykrywaj język",getSharedPreferences("settings",MODE_PRIVATE).getBoolean("autoMode",true));autoDetails=text("",12,MUTED,false);quick.addView(autoDetails);gap(quick,7);autoSelect=button("Wybierz języki AUTO (2–3)",false,this::selectAutoLanguages);quick.addView(autoSelect,new LinearLayout.LayoutParams(-1,dp(48)));gap(quick,10);autoMode.setOnCheckedChangeListener((b,checked)->{getSharedPreferences("settings",MODE_PRIVATE).edit().putBoolean("autoMode",checked).apply();updateAutoDetails();});label(quick,"Język mówiony (tryb ręczny)");source=spinner(quick,Languages.SPEECH,Math.max(0,Languages.speechIndex(getSharedPreferences("settings",MODE_PRIVATE).getString("source","en"))));gap(quick,10);label(quick,"Tłumacz na");target=spinner(quick,Languages.TARGET_LABELS,Math.max(0,Languages.targetIndex(getSharedPreferences("settings",MODE_PRIVATE).getString("target","pl"))));gap(quick,10);swap=button("↔ Zamień języki",false,this::swapSelected);applyLanguages=button("Zastosuj języki",false,this::applyPair);pair(quick,swap,applyLanguages);gap(quick,7);quick.addView(text("Tryb AUTO wykrywa język z dźwięku spośród wybranych modeli. Krótkie wypowiedzi mogą być niepewne. Zatrzymaj sesję, aby zmienić tryb AUTO.",12,MUTED,false));gap(quick,10);prepare=button("Pobierz / sprawdź modele",false,this::prepareModels);quick.addView(prepare,new LinearLayout.LayoutParams(-1,dp(48)));gap(quick,7);prepareBoth=button("Pobierz modele obu kierunków ↔",false,()->prepareModels(true));quick.addView(prepareBoth,new LinearLayout.LayoutParams(-1,dp(48)));gap(quick,10);gap(body,12);
        LinearLayout sound=card(body);sound.addView(text("Odczyt głosowy",20,FG,true));gap(sound,5);voiceSwitch=toggle(sound,"Czytaj tłumaczenia automatycznie",output.automatic);voiceInfo=text(output.status,12,MUTED,false);sound.addView(voiceInfo);gap(sound,8);rateLabel=text("Tempo: "+String.format(Locale.ROOT,"%.2f",output.rate)+"×",13,MUTED,false);sound.addView(rateLabel);voiceRate=slider(sound,100,Math.round(output.rate*100)-60);fastVoice=toggle(sound,"Szybki lektor (bez wzmocnienia ponad 100%)",output.fastVoice);fastVoice.setOnCheckedChangeListener((b,on)->output.configureFastVoice(on));volumeLabel=text(voiceVolumeTitle(Math.round(output.volume*100)),13,ACCENT,true);sound.addView(volumeLabel);voiceVolume=slider(sound,300,Math.round(output.volume*100));voiceVolume.setContentDescription("Głośność lektora od 0 do 300 procent");sound.addView(text("100% = poziom normalny. Powyżej 100% działa programowe wzmocnienie głosu.",12,MUTED,false));gap(sound,10);
        mediaLabel=text("Głośność multimediów telefonu",13,MUTED,true);sound.addView(mediaLabel);int min=audioManager.getStreamMinVolume(AudioManager.STREAM_MUSIC),max=audioManager.getStreamMaxVolume(AudioManager.STREAM_MUSIC);mediaVolume=slider(sound,Math.max(1,max-min),Math.max(0,audioManager.getStreamVolume(AudioManager.STREAM_MUSIC)-min));mediaVolume.setEnabled(!audioManager.isVolumeFixed());mediaVolume.setContentDescription("Głośność multimediów telefonu");sound.addView(text("Ten suwak wpływa także na dźwięk filmu i innych multimediów.",12,MUTED,false));syncMediaVolume();gap(sound,6);pair(sound,button("Test głosu",false,()->output.test(targetCode())),button("Ustawienia głosu",false,this::openVoiceSettings));gap(sound,6);sound.addView(text("Lokalne głosy Androida. Zacznij od 150% i dostosuj poziom. Głośność lektora działa na żywo; limiter ogranicza przesterowanie. Przy mikrofonie nasłuchiwanie domyślnie wstrzymuje się podczas odczytu; tryb słuchawek pozwala pracować równolegle.",12,MUTED,false));gap(body,12);
        LinearLayout offlineCard=card(body);offlineCard.addView(text("Modele offline",20,FG,true));
        strictOffline=toggle(offlineCard,"Tylko offline – bez pobierania w trakcie pracy",Models.offlineOnly(this));
        strictOffline.setOnCheckedChangeListener((b,on)->{if(!Session.active&&!Session.preparing&&!ScreenOcrService.active&&!TorsteinOcrActivity.busy)Models.setOfflineOnly(this,on);});
        offlineCard.addView(text("Vosk + lokalne modele ML Kit. Pobierz pakiety raz; potem działają bez wysyłania tekstu lub dźwięku do tłumacza internetowego.",12,MUTED,false));gap(offlineCard,7);
        offlinePrepare=button("Przygotuj offline EN ↔ PL",true,this::prepareOfflinePair);offlineCard.addView(offlinePrepare);gap(offlineCard,7);
        offlineTest=button("Sprawdź lokalne tłumaczenie EN ↔ PL",false,this::testOfflinePair);offlineCard.addView(offlineTest);gap(body,12);
        LinearLayout controls=card(body);controls.addView(text("Ustawienia",20,FG,true));gap(controls,11);label(controls,"Źródło dźwięku");capture=spinner(controls,new String[]{"Dźwięk telefonu / innych aplikacji","Mikrofon"},conversationSelected()?1:0);gap(controls,10);label(controls,"Długość fragmentu");chunk=spinner(controls,new String[]{"1,5 s – TURBO","2 s – szybko","4 s – standard","6 s – więcej kontekstu","8 s – dłuższe zdania"},Math.max(0,Math.min(4,getSharedPreferences("settings",MODE_PRIVATE).getInt("speedIndex",0))));
        chunk.setOnItemSelectedListener(new AdapterView.OnItemSelectedListener(){public void onItemSelected(AdapterView<?> p,View v,int x,long id){getSharedPreferences("settings",MODE_PRIVATE).edit().putInt("speedIndex",x).apply();}public void onNothingSelected(AdapterView<?> p){}});
        continuousMode=toggle(controls,"Tryb ciągły – bez przerw w nasłuchu",getSharedPreferences("settings",MODE_PRIVATE).getBoolean("continuous",false));
        continuousMode.setOnCheckedChangeListener((b,on)->getSharedPreferences("settings",MODE_PRIVATE).edit().putBoolean("continuous",on).apply());
        controls.addView(text("Tryb ciągły: bufor dźwięku i odczyt kolejnych tłumaczeń w kolejności. Mikrofon bez słuchawek: tylko napisy. Dźwięk aplikacji: głos lektora jest wyłączony z przechwytywania.",12,MUTED,false));
        headphones=toggle(controls,"Słuchawki – ciągły nasłuch mikrofonu",getSharedPreferences("settings",MODE_PRIVATE).getBoolean("headphones",false));
        headphones.setOnCheckedChangeListener((b,on)->{getSharedPreferences("settings",MODE_PRIVATE).edit().putBoolean("headphones",on).apply();if(on)new AlertDialog.Builder(this).setMessage("Włączaj tylko w słuchawkach, inaczej mikrofon może usłyszeć lektora i tłumaczyć własny głos.").setPositiveButton("Rozumiem",null).show();});gap(controls,11);TextView infoText=text("Rozpoznawanie Vosk i tłumaczenie ML Kit działają lokalnie po pobraniu modeli. W trybie AUTO porównywane są lokalne modele mowy. Wybierz 2 lub 3 języki, pobierz modele i rozpocznij.",12,MUTED,false);controls.addView(infoText);gap(controls,11);gap(body,12);
        LinearLayout appearance=card(body);appearance.addView(text("Nakładka",20,FG,true));gap(appearance,6);showOverlay=toggle(appearance,"Pływające napisy nad ekranem",!conversationSelected());showOriginal=toggle(appearance,"Pokaż tekst oryginalny",true);sizeLabel=text("Rozmiar napisów: 22 sp",13,MUTED,false);appearance.addView(sizeLabel);size=slider(appearance,18,8);opacityLabel=text("Krycie: 94%",13,MUTED,false);appearance.addView(opacityLabel);opacity=slider(appearance,45,39);
        size.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener(){public void onProgressChanged(SeekBar s,int v,boolean u){sizeLabel.setText("Rozmiar napisów: "+(14+v)+" sp");}public void onStartTrackingTouch(SeekBar s){}public void onStopTrackingTouch(SeekBar s){}});
        opacity.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener(){public void onProgressChanged(SeekBar s,int v,boolean u){opacityLabel.setText("Krycie: "+(55+v)+"%");}public void onStartTrackingTouch(SeekBar s){}public void onStopTrackingTouch(SeekBar s){}});demo=button("Test przykładowego napisu",false,this::demo);appearance.addView(demo,new LinearLayout.LayoutParams(-1,dp(48)));gap(body,12);
        LinearLayout log=card(body);log.addView(text("Historia",20,FG,true));gap(log,7);history=text("Brak napisów w sesji.",13,MUTED,false);history.setTextIsSelectable(true);log.addView(history);gap(log,9);bilingual=toggle(log,"SRT dwujęzyczny",false);Button srt=button("Zapisz SRT",false,()->export(true));Button txt=button("Zapisz TXT",false,()->export(false));pair(log,srt,txt);gap(body,12);body.addView(text("Dźwięk chroniony lub zablokowany przez inne aplikacje może nie być dostępny. Rozmowy telefoniczne nie są przechwytywane. Aplikacja nie nagrywa obrazu.",12,MUTED,false));
        pipPanel=new LinearLayout(this);pipPanel.setOrientation(LinearLayout.VERTICAL);pipPanel.setGravity(Gravity.CENTER);pipPanel.setPadding(dp(9),dp(5),dp(9),dp(5));pipPanel.setBackgroundColor(BG);
        pipHeading=text("LiveLingo • napisy",11,ACCENT,true);pipHeading.setGravity(Gravity.CENTER);pipPanel.addView(pipHeading,new LinearLayout.LayoutParams(-1,-2));
        pipCaption=text("Nasłuchiwanie…",20,FG,true);pipCaption.setGravity(Gravity.CENTER);pipCaption.setMaxLines(5);pipCaption.setAutoSizeTextTypeUniformWithConfiguration(10,24,1,android.util.TypedValue.COMPLEX_UNIT_SP);pipPanel.addView(pipCaption,new LinearLayout.LayoutParams(-1,0,1));
        pipSource=text("",12,MUTED,false);pipSource.setGravity(Gravity.CENTER);pipSource.setMaxLines(2);pipSource.setAutoSizeTextTypeUniformWithConfiguration(9,14,1,android.util.TypedValue.COMPLEX_UNIT_SP);pipPanel.addView(pipSource,new LinearLayout.LayoutParams(-1,dp(34)));pipPanel.setVisibility(View.GONE);root.addView(pipPanel,new LinearLayout.LayoutParams(-1,-1));refreshWindowInfo();
        voiceSwitch.setOnCheckedChangeListener((b,checked)->{if(!syncingVoice)updateVoice();});
        SeekBar.OnSeekBarChangeListener listener=new SeekBar.OnSeekBarChangeListener(){public void onProgressChanged(SeekBar s,int v,boolean u){rateLabel.setText("Tempo: "+String.format(Locale.ROOT,"%.2f",(60+voiceRate.getProgress())/100f)+"×");volumeLabel.setText(voiceVolumeTitle(voiceVolume.getProgress()));if(u)updateVoice();}public void onStartTrackingTouch(SeekBar s){}public void onStopTrackingTouch(SeekBar s){}};voiceRate.setOnSeekBarChangeListener(listener);voiceVolume.setOnSeekBarChangeListener(listener);
        mediaVolume.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener(){
            public void onProgressChanged(SeekBar s,int v,boolean user){if(user){try{audioManager.setStreamVolume(AudioManager.STREAM_MUSIC,audioManager.getStreamMinVolume(AudioManager.STREAM_MUSIC)+v,0);}catch(Exception e){Toast.makeText(MainActivity.this,"Dostosuj multimedia przyciskiem głośności telefonu.",Toast.LENGTH_SHORT).show();}syncMediaVolumeLabel();}}
            public void onStartTrackingTouch(SeekBar s){mediaDragging=true;}
            public void onStopTrackingTouch(SeekBar s){mediaDragging=false;syncMediaVolume();}
        });
        AdapterView.OnItemSelectedListener pairListener=new AdapterView.OnItemSelectedListener(){public void onItemSelected(AdapterView<?> p,View v,int x,long id){savePair();}public void onNothingSelected(AdapterView<?> p){}};source.setOnItemSelectedListener(pairListener);target.setOnItemSelectedListener(pairListener);
        conversationMode.setOnCheckedChangeListener((b,checked)->{
            getSharedPreferences("settings",MODE_PRIVATE).edit().putBoolean("conversationMode",checked).apply();
            if(checked){priorCapture=capture.getSelectedItemPosition();priorOverlay=showOverlay.isChecked();capture.setSelection(1);showOverlay.setChecked(false);voiceSwitch.setChecked(true);if(!output.automatic)updateVoice();}else{capture.setSelection(priorCapture);showOverlay.setChecked(priorOverlay);}
            updateAutoDetails();
        });updateAutoDetails();
    }
    private boolean conversationSelected(){return conversationMode!=null&&conversationMode.isChecked();}
    private ConversationPair conversationPair(){return ConversationPair.from(getSharedPreferences("settings",MODE_PRIVATE).getString("conversationPair","en,pl"));}
    private boolean autoSelected(){return conversationSelected()||(autoMode!=null&&autoMode.isChecked());}
    private void selectConversationLanguages(){
        if(Session.active||Session.preparing)return;
        String[] labels=new String[Languages.SPEECH.length];boolean[] selected=new boolean[labels.length];
        java.util.List<String> existing=conversationPair().codes();
        for(int i=0;i<labels.length;i++){labels[i]=Languages.SPEECH[i].label;selected[i]=existing.contains(Languages.SPEECH[i].code);}
        AlertDialog dialog=new AlertDialog.Builder(this).setTitle("Wybierz dokładnie 2 języki rozmowy").setMultiChoiceItems(labels,selected,(d,i,checked)->{
            selected[i]=checked;int count=0;for(boolean b:selected)if(b)count++;
            if(count>2){selected[i]=false;((AlertDialog)d).getListView().setItemChecked(i,false);Toast.makeText(this,"Odznacz jeden z dotychczasowych języków.",Toast.LENGTH_SHORT).show();}
        }).setNegativeButton("Anuluj",null).setPositiveButton("Zapisz",null).create();
        dialog.setOnShowListener(d->dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(v->{
            java.util.List<String> values=new java.util.ArrayList<>();for(int i=0;i<selected.length;i++)if(selected[i])values.add(Languages.SPEECH[i].code);
            if(values.size()!=2){Toast.makeText(this,"Wybierz dokładnie 2 języki.",Toast.LENGTH_SHORT).show();return;}
            getSharedPreferences("settings",MODE_PRIVATE).edit().putString("conversationPair",String.join(",",values)).apply();updateAutoDetails();dialog.dismiss();
        }));dialog.show();
    }
    private java.util.List<String> autoCandidates(){return AutoLanguage.candidates(getSharedPreferences("settings",MODE_PRIVATE).getString("autoCandidates",AutoLanguage.DEFAULT));}
    private void updateAutoDetails(){
        boolean talk=conversationSelected();
        if(conversationDetails!=null)conversationDetails.setText(conversationPair().label()+(talk?(output.translationOnly?" • tylko tłumaczenie":" • obie wersje"):""));
        if(translationOnlySwitch!=null)translationOnlySwitch.setVisibility(talk?View.VISIBLE:View.GONE);
        if(conversationSelect!=null)conversationSelect.setVisibility(talk?View.VISIBLE:View.GONE);
        if(conversationPrepare!=null)conversationPrepare.setVisibility(talk?View.VISIBLE:View.GONE);
        if(voiceSwitch!=null)voiceSwitch.setText(talk&&!output.translationOnly?"Czytaj oryginał i tłumaczenie":"Czytaj tłumaczenia automatycznie");
        if(autoDetails==null)return;autoDetails.setText("Wykrywane: "+AutoLanguage.description(autoCandidates())+" • po pobraniu działa offline");autoDetails.setVisibility(autoSelected()&&!talk?View.VISIBLE:View.GONE);autoSelect.setVisibility(autoSelected()&&!talk?View.VISIBLE:View.GONE);
    }
    private void selectAutoLanguages(){
        if(Session.active||Session.preparing)return;
        String[] labels=new String[Languages.SPEECH.length];boolean[] selected=new boolean[labels.length];
        java.util.List<String> existing=autoCandidates();
        for(int i=0;i<labels.length;i++){labels[i]=Languages.SPEECH[i].label;selected[i]=existing.contains(Languages.SPEECH[i].code);}
        AlertDialog dialog=new AlertDialog.Builder(this).setTitle("Wybierz 2–3 języki do wykrywania").setMultiChoiceItems(labels,selected,(d,i,checked)->{
            selected[i]=checked;int count=0;for(boolean b:selected)if(b)count++;
            if(count>AutoLanguage.MAX){selected[i]=false;((AlertDialog)d).getListView().setItemChecked(i,false);Toast.makeText(this,"Maksymalnie 3 języki — dla płynności.",Toast.LENGTH_SHORT).show();}
        }).setNegativeButton("Anuluj",null).setPositiveButton("Zapisz",null).create();
        dialog.setOnShowListener(d->dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(v->{
            java.util.List<String> values=new java.util.ArrayList<>();
            for(int i=0;i<selected.length;i++)if(selected[i])values.add(Languages.SPEECH[i].code);
            if(values.size()<2){Toast.makeText(this,"Wybierz co najmniej 2 języki.",Toast.LENGTH_SHORT).show();return;}
            getSharedPreferences("settings",MODE_PRIVATE).edit().putString("autoCandidates",String.join(",",values)).apply();updateAutoDetails();dialog.dismiss();
        }));dialog.show();
    }
    private boolean selectionReady(){if(conversationSelected()){ConversationPair pair=conversationPair();for(String c:pair.codes())if(!Models.pairReady(this,c,pair.destination(c)))return false;return true;}if(!autoSelected())return modelsReady(voice(),targetCode());for(String c:autoCandidates())if(!Models.pairReady(this,c,targetCode()))return false;return true;}
    private String selectedSource(){return autoSelected()?"auto":voice().code;}
    private Languages.Speech voice(){return (Languages.Speech)source.getSelectedItem();}
    private String targetCode(){return Languages.TARGET_CODES[target.getSelectedItemPosition()];}
    private String key(Languages.Speech v,String t){return v.code+"-"+t;}
    private void savePair(){if(source==null||target==null||source.getSelectedItem()==null||target.getSelectedItemPosition()<0)return;getSharedPreferences("settings",MODE_PRIVATE).edit().putString("source",voice().code).putString("target",targetCode()).apply();}
    private void choosePair(String s,String t,boolean apply){if(Session.preparing||Session.switching||Session.active&&"auto".equals(Session.activeSource))return;if(apply&&conversationSelected())conversationMode.setChecked(false);if(apply&&autoSelected())autoMode.setChecked(false);int a=Languages.speechIndex(s),b=Languages.targetIndex(t);if(a<0||b<0){Toast.makeText(this,"Brak modelu rozpoznawania dla tego języka",Toast.LENGTH_SHORT).show();return;}source.setSelection(a);target.setSelection(b);savePair();if(apply&&Session.active)applyPair();}
    private void swapSelected(){if(autoSelected())return;String src=Session.active&&Session.captureReady?Session.activeSource:voice().code;String dst=Session.active&&Session.captureReady?Session.activeTarget:targetCode();if(!Languages.canSwap(src,dst)){Toast.makeText(this,"Nie ma modelu rozpoznawania mowy dla języka "+Languages.label(dst),Toast.LENGTH_LONG).show();return;}choosePair(dst,src,true);}
    private void applyPair(){if(autoSelected())return;if(!Session.active){Toast.makeText(this,"Wybrano "+voice().label+" → "+Languages.label(targetCode()),Toast.LENGTH_SHORT).show();return;}if(!Session.captureReady||Session.switching)return;String s=voice().code,t=targetCode();if(s.equals(Session.activeSource)&&t.equals(Session.activeTarget)){Toast.makeText(this,"Ta para jest już aktywna",Toast.LENGTH_SHORT).show();return;}if(!modelsReady(voice(),t)){new AlertDialog.Builder(this).setTitle("Brakuje modeli językowych").setMessage("Zatrzymaj sesję, kliknij Pobierz modele obu kierunków (lub Pobierz / sprawdź modele) i rozpocznij ponownie. Po pobraniu można przełączać parę w działającej sesji.").setPositiveButton("OK",null).show();return;}try{startService(new Intent(this,CaptureService.class).setAction(CaptureService.CHANGE).putExtra("source",s).putExtra("target",t));}catch(Exception e){Session.status="Nie udało się przełączyć: "+e.getMessage();}}
    private String voiceVolumeTitle(int percent){return "Głośność lektora: "+percent+"%"+(percent>100?" • Wzmocnienie":"");}
    private void syncMediaVolumeLabel(){if(mediaLabel==null)return;int v=audioManager.getStreamVolume(AudioManager.STREAM_MUSIC),max=audioManager.getStreamMaxVolume(AudioManager.STREAM_MUSIC);mediaLabel.setText("Multimedia telefonu: "+v+" / "+max+(audioManager.isVolumeFixed()?" (stała głośność)":""));}
    private void syncMediaVolume(){if(mediaVolume==null)return;if(!mediaDragging){int min=audioManager.getStreamMinVolume(AudioManager.STREAM_MUSIC),max=audioManager.getStreamMaxVolume(AudioManager.STREAM_MUSIC);mediaVolume.setMax(Math.max(1,max-min));int level=audioManager.getStreamVolume(AudioManager.STREAM_MUSIC)-min;if(mediaVolume.getProgress()!=level)mediaVolume.setProgress(level);mediaVolume.setEnabled(!audioManager.isVolumeFixed());}syncMediaVolumeLabel();}
    private void updateVoice(){output.configure(voiceSwitch.isChecked(),(60+voiceRate.getProgress())/100f,voiceVolume.getProgress()/100f);}
    private void readLast(){Session.Caption last=Session.displayedCaption();if(conversationSelected()&&last!=null&&!last.translation.isEmpty()){output.readConversationNow(last.source,last.sourceLanguage,last.translation,last.targetLanguage);return;}String text=Session.current;String language=Session.currentLanguage;if(language==null||language.isEmpty())language=targetCode();output.readNow(text,language);}
    private void openVoiceSettings(){try{startActivity(new Intent("com.android.settings.TTS_SETTINGS"));}catch(Exception e){try{startActivity(new Intent(android.speech.tts.TextToSpeech.Engine.ACTION_INSTALL_TTS_DATA));}catch(Exception ignored){startActivity(new Intent(Settings.ACTION_SETTINGS));}}}
    private boolean modelsReady(Languages.Speech v,String t){return Models.pairReady(this,v.code,t);}
    private boolean offlineBusy(){return Session.active||Session.preparing||ScreenOcrService.active||ScreenOcrService.launching||TorsteinOcrActivity.busy;}
    private void prepareOfflinePair(){
        if(offlineBusy())return;
        new AlertDialog.Builder(this).setTitle("Przygotuj tryb offline").setMessage("Pobierz modele mowy Vosk EN i PL oraz lokalny model tłumaczenia ML Kit. Potrzebny jest Internet tylko do przygotowania. Głosy lektora instalujesz w ustawieniach Androida. Kończymy testem obu kierunków.").setNegativeButton("Anuluj",null).setPositiveButton("Pobierz",(d,w)->{
            Session.preparing=true;Session.status="Pobieram modele offline EN ↔ PL…";
            new Thread(()->{try{
                for(String code:new String[]{"en","pl"}){
                    String dst="en".equals(code)?"pl":"en";Languages.Speech speech=Languages.byCode(code);
                    Models.prepare(getApplicationContext(),speech,dst,m->Session.status=m);
                    getSharedPreferences("models",MODE_PRIVATE).edit().putBoolean(code+"-"+dst,true).apply();
                }
                String result=probeOffline();Models.setOfflineOnly(this,true);
                Session.status="Offline gotowy: "+result;
                runOnUiThread(()->strictOffline.setChecked(true));
            }catch(Exception e){Session.status="Przygotowanie: "+e.getMessage();}finally{Session.preparing=false;}},"LiveLingo-OfflineSetup").start();
        }).show();
    }
    private String probeOffline()throws Exception{
        try(TextTranslator en=new TextTranslator("en","pl",true);TextTranslator pl=new TextTranslator("pl","en",true)){
            String a=en.translate("Good morning."),b=pl.translate("Dzień dobry.");
            if(a.isEmpty()||b.isEmpty()||a.equals("Good morning.")||b.equals("Dzień dobry."))throw new IOException("Test modelu nie zwrócił tłumaczenia.");
            return a+" / "+b;
        }
    }
    private void testOfflinePair(){
        if(offlineBusy())return;
        Session.preparing=true;Session.status="Testuję lokalne modele bez pobierania…";
        new Thread(()->{try{Session.status="Wynik testu: "+probeOffline();}catch(Exception e){Session.status="Offline: "+e.getMessage();}finally{Session.preparing=false;}},"LiveLingo-OfflineTest").start();
    }
    private void prepareModels(){prepareModels(false);}
    private void prepareModels(boolean both){if(Session.active||Session.preparing)return;if(autoSelected()){prepareAutoModels();return;}Languages.Speech v=voice();String t=targetCode();if(both&&!Languages.canSwap(v.code,t)){Toast.makeText(this,"Brak modelu mowy dla kierunku odwrotnego",Toast.LENGTH_LONG).show();return;}Session.preparing=true;Session.status="Przygotowywanie modeli…";new Thread(()->{try{Models.prepare(getApplicationContext(),v,t,message->Session.status=message);getSharedPreferences("models",MODE_PRIVATE).edit().putBoolean(key(v,t),true).apply();if(both&&!v.code.equals(t)){Languages.Speech reverse=Languages.byCode(t);Models.prepare(getApplicationContext(),reverse,v.code,message->Session.status="Kierunek odwrotny: "+message);getSharedPreferences("models",MODE_PRIVATE).edit().putBoolean(key(reverse,v.code),true).apply();}Session.status=both?"Oba kierunki gotowe. Kliknij Rozpocznij.":"Modele gotowe. Kliknij Rozpocznij.";}catch(Exception e){Session.status="Błąd pobierania: "+(e.getMessage()==null?e.getClass().getSimpleName():e.getMessage());}finally{Session.preparing=false;}},"LiveLingo-Models").start();}
    private void prepareAutoModels(){
        final boolean talk=conversationSelected();final ConversationPair pair=conversationPair();final java.util.List<String> codes=talk?pair.codes():autoCandidates();final String fixedTarget=targetCode();
        Session.preparing=true;Session.status=talk?"Rozmowa: przygotowywanie obu kierunków…":"AUTO: przygotowywanie modeli…";
        new Thread(()->{try{
            for(int i=0;i<codes.size();i++){Languages.Speech v=Languages.byCode(codes.get(i));String dst=talk?pair.destination(v.code):fixedTarget;final String prefix=(talk?"Rozmowa ":"AUTO ")+(i+1)+"/"+codes.size()+" "+v.label+" → "+Languages.label(dst)+": ";
                Models.prepare(getApplicationContext(),v,dst,m->Session.status=prefix+m);
                getSharedPreferences("models",MODE_PRIVATE).edit().putBoolean(key(v,dst),true).apply();
            }
            Session.status=talk?"Modele rozmowy gotowe. Kliknij Rozpocznij.":"Modele AUTO gotowe. Kliknij Rozpocznij.";
        }catch(Exception e){Session.status="Błąd pobierania AUTO: "+e.getMessage();}finally{Session.preparing=false;}},"LiveLingo-AutoModels").start();
    }
    private void startRequest(){if(TorsteinOcrActivity.busy){Toast.makeText(this,"Zakończ operację Torstein OCR.",Toast.LENGTH_LONG).show();return;}if(ScreenOcrService.active||ScreenOcrService.launching){Toast.makeText(this,"Najpierw zatrzymaj OCR w narzędziach napisów.",Toast.LENGTH_LONG).show();return;}if(Session.active||Session.preparing)return;demoActive=false;if(!selectionReady()){if(Models.offlineOnly(this)){new AlertDialog.Builder(this).setTitle("Brak przygotowanych modeli").setMessage("Tryb offline nie pobiera modeli automatycznie. Kliknij Przygotuj offline EN ↔ PL lub Pobierz / sprawdź modele dla wybranych języków.").setPositiveButton("OK",null).show();}else prepareModels();return;}
        if(checkSelfPermission(Manifest.permission.RECORD_AUDIO)!=PackageManager.PERMISSION_GRANTED){if(Build.VERSION.SDK_INT>=33&&checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS)!=PackageManager.PERMISSION_GRANTED)requestPermissions(new String[]{Manifest.permission.RECORD_AUDIO,Manifest.permission.POST_NOTIFICATIONS},RECORD);else requestPermissions(new String[]{Manifest.permission.RECORD_AUDIO},RECORD);return;}
        if(showOverlay.isChecked()&&!pipAfterStart&&!Settings.canDrawOverlays(this)){
            AlertDialog.Builder chooser=new AlertDialog.Builder(this).setTitle("Brak uprawnienia nakładki").setMessage("W ustawieniach znajdź LiveLingo Mobile na liście aplikacji i włącz wyświetlanie nad innymi aplikacjami. Jeśli telefon blokuje to uprawnienie, użyj małego okna PiP (jeżeli urządzenie je obsługuje).").setPositiveButton("Ustaw nakładkę",(d,w)->openOverlaySettings()).setNegativeButton("Tylko w aplikacji",(d,w)->{showOverlay.setChecked(false);pipAfterStart=false;startRequest();});
            if(pipSupported())chooser.setNeutralButton("Użyj PiP",(d,w)->{pipAfterStart=true;startRequest();});chooser.show();return;}

        if(Session.count()>0){new AlertDialog.Builder(this).setTitle("Nowa sesja").setMessage("Nowa sesja zastąpi poprzednie napisy. Jeśli chcesz je zachować, najpierw zapisz SRT lub TXT.").setPositiveButton("Rozpocznij nową",(d,w)->requestProjection()).setNegativeButton("Anuluj",(d,w)->pipAfterStart=false).setOnCancelListener(d->pipAfterStart=false).show();}else requestProjection();}
    private void requestProjection(){if(capture.getSelectedItemPosition()==0){MediaProjectionManager manager=(MediaProjectionManager)getSystemService(MEDIA_PROJECTION_SERVICE);try{startActivityForResult(manager.createScreenCaptureIntent(),PROJECTION);}catch(Exception e){pipAfterStart=false;Session.status="Nie można uzyskać zgody na przechwytywanie: "+e.getMessage();}}else launchService(null,0);}
    private void launchService(Intent token,int result){if(TorsteinOcrActivity.busy){pipAfterStart=false;Session.status="Zakończ operację Torstein OCR.";return;}if(ScreenOcrService.active||ScreenOcrService.launching){pipAfterStart=false;Session.status="Najpierw zatrzymaj OCR.";return;}boolean usePip=pipAfterStart;pipAfterStart=false;closeTest();savePair();output.stop();Session.reset(this);Session.status="Uruchamianie…";Session.conversation=conversationSelected();Session.conversationPair=conversationPair();Session.activeSource=selectedSource();Session.activeTarget=targetCode();Session.continuous=continuousMode.isChecked();Session.continuousVoiceAllowed=ContinuousBuffer.voiceAllowed(capture.getSelectedItemPosition()==0,headphones.isChecked());Session.active=true;Intent intent=new Intent(this,CaptureService.class).setAction(CaptureService.START).putExtra("source",selectedSource()).putExtra("autoCandidates",String.join(",",autoCandidates())).putExtra("conversation",conversationSelected()).putExtra("conversationPair",conversationPair().serialized()).putExtra("target",targetCode()).putExtra("playback",capture.getSelectedItemPosition()==0).putExtra("chunkMillis",FastTiming.fromSelection(chunk.getSelectedItemPosition())).putExtra("headphones",headphones.isChecked()).putExtra("continuous",continuousMode.isChecked()).putExtra("overlay",showOverlay.isChecked()&&!usePip).putExtra("original",showOriginal.isChecked()).putExtra("size",14+size.getProgress()).putExtra("opacity",55+opacity.getProgress());if(token!=null)intent.putExtra("projection",token).putExtra("result",result);try{startForegroundService(intent);if(usePip)handler.postDelayed(()->{if(resumed&&Session.active)enterSubtitlePip();},850);}catch(Exception e){Session.active=false;Session.status="Nie udało się uruchomić: "+e.getMessage();}}
    private boolean pipSupported(){return getPackageManager().hasSystemFeature(PackageManager.FEATURE_PICTURE_IN_PICTURE);}
    private void refreshWindowInfo(){
        if(overlayPermission==null)return;boolean allowed=Settings.canDrawOverlays(this);
        overlayPermission.setText(allowed?"● Nakładka: uprawnienie przyznane":"○ Nakładka: brak uprawnienia");overlayPermission.setTextColor(allowed?ACCENT:0xffffb86b);
        String detail=Session.overlayStatus;if(!allowed&&!Session.overlayVisible)detail=Build.VERSION.SDK_INT>=36?"Jeśli przełącznik jest wyszarzony: Odblokuj ustawienia → menu ⋮ → Zezwól na ustawienia z ograniczeniami. Następnie Nadaj uprawnienie. Alternatywa: PiP.":"Włącz „Wyświetlanie nad innymi aplikacjami”. Jeśli przełącznik jest zablokowany, spróbuj PiP.";
        if(allowed&&!Session.overlayVisible&&!Session.active&&getSystemService(ActivityManager.class)!=null&&getSystemService(ActivityManager.class).isLowRamDevice())detail+=" • Urządzenie o niskiej pamięci.";
        overlayDetail.setText(detail);permissionButton.setText(allowed?"Ustawienia nakładki":"Nadaj uprawnienie");showWindowButton.setText(Session.active?"Pokaż okienko":"Test okienka");pipButton.setText(pipSupported()?"▣  Napisy w małym oknie (PiP)":"PiP niedostępne na urządzeniu");
    }
    private void closeTest(){if(testWindow!=null){testWindow.hide();testWindow=null;}}
    private void openAppInfo(){
        closeTest();if(Session.active&&Session.overlayVisible)sendWindowAction(CaptureService.HIDE_OVERLAY);
        waitingOverlaySettings=true;
        try{startActivity(new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS,Uri.parse("package:"+getPackageName())));Toast.makeText(this,"Jeśli dostępne: menu ⋮ → Zezwól na ustawienia z ograniczeniami. Tylko dla zaufanej aplikacji.",Toast.LENGTH_LONG).show();}
        catch(Exception e){try{startActivity(new Intent(Settings.ACTION_SETTINGS));}catch(Exception ignored){waitingOverlaySettings=false;}}
    }
    private void openOverlaySettings(){
        closeTest();
        if(Session.active&&Session.overlayVisible)sendWindowAction(CaptureService.HIDE_OVERLAY);
        waitingOverlaySettings=true;
        try{
            Intent i=new Intent(Settings.ACTION_MANAGE_OVERLAY_PERMISSION);if(Build.VERSION.SDK_INT<30)i.setData(Uri.parse("package:"+getPackageName()));
            startActivity(i);
            Toast.makeText(this,"Wybierz LiveLingo Mobile i zezwól na wyświetlanie nad aplikacjami.",Toast.LENGTH_LONG).show();
        }catch(Exception e){try{startActivity(new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS,Uri.parse("package:"+getPackageName())));}catch(Exception e2){try{startActivity(new Intent(Settings.ACTION_SETTINGS));}catch(Exception ignored){waitingOverlaySettings=false;Session.overlayStatus="Nie można otworzyć ustawień nakładki.";}}}
    }
    private void sendWindowAction(String action){try{startService(new Intent(this,CaptureService.class).setAction(action));}catch(Exception e){Session.overlayStatus="Nie udało się zmienić okienka: "+e.getClass().getSimpleName();}}
    private void showWindow(){
        closeTest();if(!Settings.canDrawOverlays(this)){
            new AlertDialog.Builder(this).setTitle("Nakładka nie ma uprawnienia").setMessage("Zezwól na wyświetlanie nad innymi aplikacjami albo użyj systemowego trybu PiP. Na części urządzeń uprawnienie nakładki może być niedostępne.").setPositiveButton("Otwórz ustawienia",(d,w)->openOverlaySettings()).setNeutralButton("Tryb PiP",(d,w)->requestPip()).setNegativeButton("Anuluj",null).show();return;}
        if(Session.active){sendWindowAction(CaptureService.SHOW_OVERLAY);handler.postDelayed(this::refreshWindowInfo,300);return;}
        testWindow=new OverlayWindow(this,true,22,96,()->{},true);boolean ok=testWindow.show();refreshWindowInfo();
        if(ok)Toast.makeText(this,"Test okienka: widoczne przez 10 sekund.",Toast.LENGTH_SHORT).show();
        else new AlertDialog.Builder(this).setTitle("Nie można wyświetlić okienka").setMessage(Session.overlayStatus+"\nMożesz użyć trybu PiP.").setPositiveButton("OK",null).show();
    }
    private void requestPip(){
        closeTest();if(!pipSupported()){new AlertDialog.Builder(this).setTitle("Brak obsługi PiP").setMessage("System tego urządzenia nie udostępnia trybu obrazu w obrazie. Nadal możesz czytać napisy w aplikacji lub użyć nakładki, jeśli uzyskasz uprawnienie.").setPositiveButton("OK",null).show();return;}
        if(Session.active){enterSubtitlePip();return;}
        new AlertDialog.Builder(this).setTitle("Napisy w trybie obrazu w obrazie").setMessage("Rozpocznij tłumaczenie. LiveLingo przejdzie do małego systemowego okna bez uprawnienia nakładki.").setPositiveButton("Rozpocznij",(d,w)->{pipAfterStart=true;startRequest();}).setNeutralButton("Test PiP",(d,w)->enterSubtitlePip()).setNegativeButton("Anuluj",null).show();
    }
    private void openPipSettings(){try{startActivity(new Intent("android.settings.PICTURE_IN_PICTURE_SETTINGS",Uri.parse("package:"+getPackageName())));}catch(Exception e){try{startActivity(new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS,Uri.parse("package:"+getPackageName())));}catch(Exception ignored){}}}
    private void enterSubtitlePip(){
        if(isInPictureInPictureMode())return;
        if(!pipSupported())return;
        pipLiveSession=Session.active;try{
            PictureInPictureParams.Builder builder=new PictureInPictureParams.Builder().setAspectRatio(new android.util.Rational(16,9));
            if(Build.VERSION.SDK_INT>=31)builder.setSeamlessResizeEnabled(false);
            if(Session.active){PendingIntent stopPiP=PendingIntent.getService(this,32,new Intent(this,CaptureService.class).setAction(CaptureService.STOP),PendingIntent.FLAG_IMMUTABLE|PendingIntent.FLAG_UPDATE_CURRENT);RemoteAction stopAction=new RemoteAction(android.graphics.drawable.Icon.createWithResource(this,android.R.drawable.ic_media_pause),"Zatrzymaj","Zatrzymaj tłumaczenie",stopPiP);builder.setActions(java.util.Collections.singletonList(stopAction));}
            updatePipText();if(!enterPictureInPictureMode(builder.build()))throw new IllegalStateException("System nie zezwolił na PiP");
        }catch(Exception e){new AlertDialog.Builder(this).setTitle("PiP jest zablokowane").setMessage("W ustawieniach włącz obraz w obrazie dla LiveLingo Mobile. Jeśli telefon nie pozwala, napisy będą dostępne na głównym ekranie.").setPositiveButton("Ustawienia PiP",(d,w)->openPipSettings()).setNegativeButton("OK",null).show();}
    }
    private void updatePipText(){
        if(pipCaption==null)return;pipHeading.setText("LiveLingo • "+Session.directionDisplay());
        String t=Session.current,o=Session.original;if(!Session.active){t=pipLiveSession?"Sesja zakończona":"Test okna PiP — tu pojawią się napisy";o="";}else if(t.isEmpty()){t=Session.partial.isEmpty()?"Nasłuchiwanie…":Session.partial;}
        pipCaption.setText(t);boolean both=showOriginal.isChecked()&&!o.isEmpty()&&!o.equals(t);pipSource.setText(both?o:"");pipSource.setVisibility(both?View.VISIBLE:View.GONE);
    }
    @Override public void onPictureInPictureModeChanged(boolean inPip,android.content.res.Configuration config){super.onPictureInPictureModeChanged(inPip,config);if(scroll==null||pipPanel==null)return;scroll.setVisibility(inPip?View.GONE:View.VISIBLE);pipPanel.setVisibility(inPip?View.VISIBLE:View.GONE);root.requestApplyInsets();if(inPip){closeTest();if(Session.active&&Session.overlayVisible)sendWindowAction(CaptureService.HIDE_OVERLAY);updatePipText();}else refreshWindowInfo();}
    @Override protected void onResume(){super.onResume();resumed=true;if(waitingOverlaySettings){waitingOverlaySettings=false;if(Settings.canDrawOverlays(this)){Session.overlayStatus="Uprawnienie przyznane. "+(Session.active?"Wyświetlam ponownie okienko.":"Kliknij Test okienka lub Rozpocznij.");if(Session.active)sendWindowAction(CaptureService.SHOW_OVERLAY);Toast.makeText(this,"Uprawnienie nakładki przyznane.",Toast.LENGTH_SHORT).show();}else {Session.overlayStatus="Sprawdź teraz listę uprawnień nakładki.";if(Build.VERSION.SDK_INT>=36)Toast.makeText(this,"Po zezwoleniu na ustawienia z ograniczeniami kliknij Nadaj uprawnienie.",Toast.LENGTH_LONG).show();}}refreshWindowInfo();}
    @Override protected void onPause(){resumed=false;super.onPause();}
    private void stopCapture(){if(Session.active){try{startService(new Intent(this,CaptureService.class).setAction(CaptureService.STOP));}catch(Exception e){Session.status="Nie udało się zatrzymać: "+e.getMessage();}}}
    @Override public void onRequestPermissionsResult(int code,String[] permissions,int[] results){super.onRequestPermissionsResult(code,permissions,results);if(code==RECORD){if(checkSelfPermission(Manifest.permission.RECORD_AUDIO)==PackageManager.PERMISSION_GRANTED)startRequest();else{pipAfterStart=false;Session.status="Brak zgody na dostęp do dźwięku.";}}}
    @Override protected void onActivityResult(int request,int result,Intent data){super.onActivityResult(request,result,data);if(request==PROJECTION){if(result==RESULT_OK&&data!=null)launchService(data,result);else{pipAfterStart=false;Session.status="Anulowano zgodę na przechwytywanie dźwięku.";}}else if((request==EXPORT_SRT||request==EXPORT_TXT)&&result==RESULT_OK&&data!=null&&data.getData()!=null&&exportData!=null){try(OutputStream out=getContentResolver().openOutputStream(data.getData())){if(out==null)throw new IOException("Nie udało się otworzyć pliku.");out.write(exportData.getBytes(StandardCharsets.UTF_8));Session.status="Zapisano napisy.";}catch(Exception e){Session.status="Nie udało się zapisać: "+e.getMessage();}finally{exportData=null;}}}
    private void export(boolean srt){if(Session.count()==0){Toast.makeText(this,"Brak napisów do zapisania.",Toast.LENGTH_SHORT).show();return;}exportData=srt?Session.srt(bilingual.isChecked()):Session.txt();Intent i=new Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType(srt?"application/x-subrip":"text/plain").putExtra(Intent.EXTRA_TITLE,"LiveLingo_"+System.currentTimeMillis()+(srt?".srt":".txt"));startActivityForResult(i,srt?EXPORT_SRT:EXPORT_TXT);}
    private void demo(){if(Session.active||Session.preparing)return;demoActive=true;preview.setText("Witaj! Możesz oglądać film i czytać polskie napisy.");original.setText("Welcome! You can watch a movie and read Polish subtitles.");status.setText("Przykładowy napis — bez przechwytywania dźwięku.");handler.postDelayed(()->{demoActive=false;},7000);}
    private Runnable refresh=new Runnable(){public void run(){boolean active=Session.active,preparing=Session.preparing,busy=active||preparing;if(isInPictureInPictureMode()){updatePipText();handler.postDelayed(this,250);return;}if(SystemClock.elapsedRealtime()-lastPermissionRefresh>1000){lastPermissionRefresh=SystemClock.elapsedRealtime();refreshWindowInfo();}badge.setText(active?(Session.switching?"● ZMIANA":"● AKTYWNY"):preparing?"● MODELE":"● GOTOWY");counter.setText(Session.count()+" napisów");meter.setProgress(Session.level);start.setEnabled(!busy);strictOffline.setEnabled(!offlineBusy());offlinePrepare.setEnabled(!offlineBusy());offlineTest.setEnabled(!offlineBusy());prepare.setEnabled(!busy);prepareBoth.setEnabled(!busy&&!autoSelected());conversationPrepare.setEnabled(!busy);conversationMode.setEnabled(!busy);conversationSelect.setEnabled(!busy);stop.setEnabled(active);demo.setEnabled(!busy);for(View v:new View[]{capture,chunk,showOverlay,showOriginal,size,opacity})v.setEnabled(!busy);
        boolean activeAuto=active&&"auto".equals(Session.activeSource);boolean pairControls=!preparing&&(!active||Session.captureReady&&!Session.switching&&!activeAuto);chunk.setEnabled(!busy);headphones.setEnabled(!busy);continuousMode.setEnabled(!busy);autoMode.setEnabled(!busy&&!conversationSelected());autoSelect.setEnabled(!busy&&!conversationSelected());source.setEnabled(pairControls&&!autoSelected());target.setEnabled(pairControls&&!conversationSelected());swap.setEnabled(pairControls&&!autoSelected());applyLanguages.setEnabled(pairControls&&!autoSelected());for(Button b:presets)b.setEnabled(pairControls);start.setAlpha(busy?.55f:1f);stop.setAlpha(active?1f:.55f);prepare.setAlpha(busy?.55f:1f);prepareBoth.setAlpha(busy?.55f:1f);
        String pair=Session.activeSource+"-"+Session.activeTarget;if(active&&!Session.switching&&!pair.equals(lastActivePair)){lastActivePair=pair;if(!activeAuto)choosePair(Session.activeSource,Session.activeTarget,false);}if(!active)lastActivePair="";
        if(lastVoice!=source.getSelectedItemPosition()||lastTarget!=target.getSelectedItemPosition()||lastAutoVisual!=autoSelected()){lastAutoVisual=autoSelected();lastVoice=source.getSelectedItemPosition();lastTarget=target.getSelectedItemPosition();String key=autoSelected()?"auto":voice().code+"-"+targetCode();String[] keys={"en-pl","pl-en","de-pl","uk-pl"};for(int i=0;i<presets.length;i++){boolean selected=keys[i].equals(key);presets[i].setBackground(shape(selected?ACCENT:FIELD,12));presets[i].setTextColor(selected?0xff122c27:FG);}}
        activePair.setText((active?"Aktywnie: "+(Session.conversation?Session.directionDisplay():(activeAuto?Session.sourceDisplay():Languages.label(Session.activeSource))+" → "+Languages.label(Session.activeTarget)):"Wybrano: "+(conversationSelected()?conversationPair().label():(autoSelected()?"AUTO":voice().label)+" → "+Languages.label(targetCode())))+(Session.switching?"  •  przełączanie…":""));
        if(voiceSwitch.isChecked()!=output.automatic){syncingVoice=true;voiceSwitch.setChecked(output.automatic);syncingVoice=false;}voiceInfo.setText(output.status);syncMediaVolume();
        if(!demoActive){status.setText(active&&Session.continuous?Session.status+" • "+(Session.continuousVoiceAllowed?"ciągły nasłuch":"ciągłe napisy (bez lektora)"):active&&Session.conversation&&output.readingNow()?Session.status+" • "+output.status+" (poczekaj)":Session.status);String p=Session.current;String o=Session.original;if(p.isEmpty())p=!Session.partial.isEmpty()?Session.partial:(!o.isEmpty()?"Oczekiwanie na tłumaczenie…":active?"Nasłuchiwanie…":"Rozpocznij nasłuchiwanie");preview.setText(p);original.setText(o.isEmpty()?"Tłumaczenie pojawi się tutaj.":o);}if(lastRevision!=Session.revision){lastRevision=Session.revision;String h=Session.history();history.setText(h.isEmpty()?"Brak napisów w sesji.":h);}handler.postDelayed(this,250);}};
    @Override protected void onDestroy(){handler.removeCallbacksAndMessages(null);closeTest();super.onDestroy();}
}
