package pl.livelingo.mobile;

import android.app.*;
import android.content.*;
import android.content.res.Configuration;
import android.database.Cursor;
import android.graphics.Color;
import android.media.projection.MediaProjectionManager;
import android.net.Uri;
import android.os.*;
import android.provider.OpenableColumns;
import android.provider.Settings;
import android.util.Rational;
import android.view.*;
import android.widget.*;
import java.io.*;
import java.nio.charset.*;
import java.util.*;
import java.util.concurrent.*;

/** New tools are separate from the stable activity and its speech state. */
public final class SubtitleToolsActivity extends Activity {
    private static final int PICK=320, SAVE=321, PROJECTION=322, SAVE_OCR=323;
    private static final int BG=0xff0d111a,PANEL=0xff181f2b,FG=0xffedf5f8,ACCENT=0xff62e8c1;
    private LinearLayout normal,pip;private TextView monitor,pipText,status,fileName,progressText;private Spinner src,dst,region,frequency,ocrScript;private CheckBox read,overlay,autoPip;private EditText l,t,r,b;
    private Uri input;private String name="",pendingOutput="",pendingName="",pendingOcr="";private volatile boolean cancelFile,working;private Future<?> task;private volatile Thread fileThread;private final ExecutorService worker=Executors.newSingleThreadExecutor();
    private final Handler ui=new Handler(Looper.getMainLooper());
    private int dp(int v){return Math.round(v*getResources().getDisplayMetrics().density);}
    private LinearLayout vertical(){LinearLayout x=new LinearLayout(this);x.setOrientation(LinearLayout.VERTICAL);return x;}
    private TextView text(String s,int size,int color){TextView v=new TextView(this);v.setText(s);v.setTextColor(color);v.setTextSize(size);return v;}
    private void label(LinearLayout p,String s){p.addView(text(s,14,FG));}
    private Button btn(LinearLayout p,String s,Runnable action){Button b=new Button(this);b.setText(s);b.setAllCaps(false);b.setMinHeight(dp(48));b.setOnClickListener(v->action.run());p.addView(b,new LinearLayout.LayoutParams(-1,-2));return b;}
    private void gap(LinearLayout p){Space v=new Space(this);p.addView(v,new LinearLayout.LayoutParams(1,dp(9)));}
    private LinearLayout card(LinearLayout p){LinearLayout c=vertical();c.setPadding(dp(13),dp(10),dp(13),dp(10));c.setBackgroundColor(PANEL);p.addView(c,new LinearLayout.LayoutParams(-1,-2));gap(p);return c;}
    private Spinner select(LinearLayout p,String[] options,int pos){Spinner s=new Spinner(this);ArrayAdapter<String> a=new ArrayAdapter<>(this,android.R.layout.simple_spinner_item,options);a.setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item);s.setAdapter(a);s.setSelection(pos);p.addView(s,new LinearLayout.LayoutParams(-1,dp(46)));return s;}
    private CheckBox check(LinearLayout p,String label,boolean checked){CheckBox b=new CheckBox(this);b.setText(label);b.setTextColor(FG);b.setChecked(checked);p.addView(b);return b;}
    private EditText percent(LinearLayout p,String hint,int val){EditText e=new EditText(this);e.setInputType(android.text.InputType.TYPE_CLASS_NUMBER);e.setHint(hint);e.setText(""+val);e.setSingleLine(true);p.addView(e,new LinearLayout.LayoutParams(0,-2,1));return e;}
    @Override public void onCreate(Bundle state){super.onCreate(state);getWindow().setStatusBarColor(BG);getWindow().setNavigationBarColor(BG);getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE);
        LinearLayout root=vertical();root.setBackgroundColor(BG);setContentView(root);root.setOnApplyWindowInsetsListener((v,insets)->{if(isInPictureInPictureMode()){v.setPadding(0,0,0,0);return insets;}if(Build.VERSION.SDK_INT>=30){android.graphics.Insets a=insets.getInsets(WindowInsets.Type.systemBars()|WindowInsets.Type.displayCutout());v.setPadding(a.left,a.top,a.right,a.bottom);}else v.setPadding(0,insets.getSystemWindowInsetTop(),0,insets.getSystemWindowInsetBottom());return insets;});
        normal=vertical();root.addView(normal,new LinearLayout.LayoutParams(-1,-1));ScrollView scroll=new ScrollView(this);normal.addView(scroll,new LinearLayout.LayoutParams(-1,0,1));LinearLayout body=vertical();body.setPadding(dp(14),dp(8),dp(14),dp(18));scroll.addView(body);
        body.addView(text("LiveLingo • Napisy",27,ACCENT));label(body,"Nowe tryby nie zmieniają tłumacza mowy.");gap(body);
        LinearLayout langs=card(body);label(langs,"Język tekstu");String[] names=new String[Languages.TARGET_LABELS.length+1];names[0]="Wykryj automatycznie";System.arraycopy(Languages.TARGET_LABELS,0,names,1,Languages.TARGET_LABELS.length);src=select(langs,names,2);label(langs,"Tłumacz na");dst=select(langs,Languages.TARGET_LABELS,0);
        label(langs,Models.offlineOnly(this)?"Tryb tylko offline • pobierz modele przed użyciem.":"Tłumaczenie lokalne • brakujący model może zostać pobrany.");
        btn(langs,"Pobierz modele tekstu dla wybranych języków",this::prepareTextModels);
        LinearLayout ocr=card(body);ocr.addView(text("1. Napisy z ekranu (OCR)",20,ACCENT));label(ocr,"Lokalne rozpoznawanie tekstu. Wybierz alfabet Torstein OCR oraz obszar w procentach przechwytywanego obrazu.");ocrScript=select(ocr,OcrScripts.LABELS,Math.max(0,Math.min(OcrScripts.LABELS.length-1,getIntent().getIntExtra("ocrScript",0))));region=select(ocr,new String[]{"Dolna 1/3 (napisy filmu)","Środek ekranu","Cały ekran","Własny obszar (%)"},0);
        LinearLayout ranges=vertical();label(ranges,"Lewo / góra / prawo / dół (0–100%)");LinearLayout row=new LinearLayout(this);ranges.addView(row);l=percent(row,"L",0);t=percent(row,"G",68);r=percent(row,"P",100);b=percent(row,"D",100);ocr.addView(ranges);ranges.setVisibility(View.GONE);
        region.setOnItemSelectedListener(new android.widget.AdapterView.OnItemSelectedListener(){public void onItemSelected(AdapterView<?> p,View v,int x,long id){ranges.setVisibility(x==3?View.VISIBLE:View.GONE);}public void onNothingSelected(AdapterView<?> p){}});
        label(ocr,"Częstotliwość skanowania");frequency=select(ocr,new String[]{"0,6 s","0,85 s (zalecane)","1,5 s","2,5 s"},1);
        read=check(ocr,"Czytaj tłumaczenie",false);overlay=check(ocr,"Pływające napisy (nakładka)",true);autoPip=check(ocr,"Po uruchomieniu otwórz małe okno PiP",false);
        btn(ocr,"Uprawnienie nakładki",()->{try{startActivity(new Intent(Settings.ACTION_MANAGE_OVERLAY_PERMISSION,Uri.parse("package:"+getPackageName())));}catch(Exception e){status.setText("Otwórz ustawienia aplikacji.");}});
        btn(ocr,"Rozpocznij tłumaczenie ekranu",this::startProjection);
        btn(ocr,"Zatrzymaj OCR",()->{if(ScreenOcrService.active)startService(new Intent(this,ScreenOcrService.class).setAction(ScreenOcrService.STOP));});
        btn(ocr,"Małe okno PiP",this::enterPip);
        btn(ocr,"Eksport sesji OCR (SRT / TXT / CSV)",this::exportOcr);
        btn(ocr,"Torstein OCR – zdjęcia i PDF",()->startActivity(new Intent(this,TorsteinOcrActivity.class)));
        monitor=text("Oczekiwanie na tekst…",20,FG);monitor.setTextIsSelectable(true);ocr.addView(monitor);
        status=text("Gotowy",13,ACCENT);ocr.addView(status);
        LinearLayout files=card(body);files.addView(text("2. Tłumaczenie pliku napisów",20,ACCENT));label(files,"SRT, VTT, ASS, SSA, TXT. Zachowuje czasy i format. W trybie tylko offline wymagane są wcześniej pobrane modele.");
        fileName=text("Nie wybrano pliku",14,FG);files.addView(fileName);btn(files,"Wybierz plik",this::pickFile);btn(files,"Przetłumacz i zapisz kopię",this::startFile);btn(files,"Anuluj tłumaczenie pliku",()->{cancelFile=true;if(fileThread!=null)fileThread.interrupt();progressText.setText("Anulowanie…");});
        progressText=text("Gotowy",14,ACCENT);files.addView(progressText);btn(body,"Wróć do tłumacza mowy",this::finish);
        pip=vertical();pip.setGravity(Gravity.CENTER);pip.setPadding(dp(8),dp(5),dp(8),dp(5));pip.addView(text("LiveLingo • OCR",12,ACCENT));pipText=text("Oczekiwanie na tekst…",22,FG);pipText.setGravity(Gravity.CENTER);pipText.setMaxLines(5);pipText.setAutoSizeTextTypeUniformWithConfiguration(10,24,1,android.util.TypedValue.COMPLEX_UNIT_SP);pip.addView(pipText,new LinearLayout.LayoutParams(-1,0,1));pip.setVisibility(View.GONE);root.addView(pip,new LinearLayout.LayoutParams(-1,-1));ui.post(refresh);
    }
    private final Runnable refresh=new Runnable(){public void run(){String s=ScreenOcrService.translated;monitor.setText(s.isEmpty()?"Oczekiwanie na tekst…":s);pipText.setText(s.isEmpty()?"Oczekiwanie na tekst…":s);status.setText(ScreenOcrService.status+(ScreenOcrService.original.isEmpty()?"":"\nOryginał: "+ScreenOcrService.original));ui.postDelayed(this,300);}};
    private String source(){int p=src.getSelectedItemPosition();return p==0?"auto":Languages.TARGET_CODES[p-1];}
    private String target(){return Languages.TARGET_CODES[dst.getSelectedItemPosition()];}
    private void prepareTextModels(){
        if(working||ScreenOcrService.active||ScreenOcrService.launching||Session.active||Session.preparing||TorsteinOcrActivity.busy)return;
        final String s=source(),t=target();
        new AlertDialog.Builder(this).setTitle("Modele tekstu").setMessage("Pobierz lokalne modele dla wybranych języków? AUTO przygotuje EN i PL oraz język docelowy.").setNegativeButton("Anuluj",null).setPositiveButton("Pobierz",(d,w)->{
            working=true;progressText.setText("Pobieranie modeli…");
            task=worker.submit(()->{String msg;try{Models.prepareText(s,t);msg="Modele tekstu gotowe.";}catch(Exception e){msg="Modele: "+e.getMessage();}final String result=msg;ui.post(()->{working=false;progressText.setText(result);});});
        }).show();
    }
    private void startProjection(){
        if(ScreenOcrService.active||ScreenOcrService.launching)return;
        if(Session.active||Session.preparing||TorsteinOcrActivity.busy){new AlertDialog.Builder(this).setMessage("Najpierw zatrzymaj tłumaczenie mowy lub Torstein OCR.").setPositiveButton("OK",null).show();return;}
        if(working){Toast.makeText(this,"Zakończ tłumaczenie pliku.",Toast.LENGTH_SHORT).show();return;}
        if(overlay.isChecked()&&!Settings.canDrawOverlays(this)&&!autoPip.isChecked()){new AlertDialog.Builder(this).setTitle("Brak uprawnienia nakładki").setMessage("Możesz użyć małego okna PiP lub podglądu w aplikacji.").setPositiveButton("Użyj PiP",(d,w)->{autoPip.setChecked(true);overlay.setChecked(false);startProjection();}).setNegativeButton("Podgląd w aplikacji",(d,w)->{overlay.setChecked(false);startProjection();}).setNeutralButton("Anuluj",null).show();return;}
        try{bounds();MediaProjectionManager m=getSystemService(MediaProjectionManager.class);startActivityForResult(m.createScreenCaptureIntent(),PROJECTION);}catch(Exception e){status.setText("OCR: "+e.getMessage());}
    }
    private int[] bounds(){int pos=region.getSelectedItemPosition();if(pos==0)return new int[]{0,68,100,100};if(pos==1)return new int[]{15,25,85,75};if(pos==2)return new int[]{0,0,100,100};int a=Integer.parseInt(l.getText().toString()),g=Integer.parseInt(t.getText().toString()),p=Integer.parseInt(r.getText().toString()),d=Integer.parseInt(b.getText().toString());if(a<0||g<0||p>100||d>100||p-a<5||d-g<5)throw new IllegalArgumentException("Nieprawidłowy obszar. Wpisz 0–100%, minimum 5%.");return new int[]{a,g,p,d};}
    private void enterPip(){try{if(!ScreenOcrService.active&&!ScreenOcrService.launching){Toast.makeText(this,"Najpierw uruchom OCR.",Toast.LENGTH_SHORT).show();return;}enterPictureInPictureMode(new PictureInPictureParams.Builder().setAspectRatio(new Rational(16,7)).build());}catch(Exception e){Toast.makeText(this,"PiP niedostępne.",Toast.LENGTH_SHORT).show();}}
    @Override public void onPictureInPictureModeChanged(boolean inPip,Configuration c){super.onPictureInPictureModeChanged(inPip,c);if(normal!=null){normal.setVisibility(inPip?View.GONE:View.VISIBLE);pip.setVisibility(inPip?View.VISIBLE:View.GONE);normal.getParent().requestLayout();}}
    private void exportOcr(){
        if(ScreenOcrService.active||ScreenOcrService.launching){Toast.makeText(this,"Zatrzymaj sesję OCR przed eksportem.",Toast.LENGTH_SHORT).show();return;}
        if(ScreenOcrService.history.count()==0){Toast.makeText(this,"Nie ma zakończonych napisów OCR.",Toast.LENGTH_SHORT).show();return;}
        new AlertDialog.Builder(this).setTitle("Format eksportu").setItems(new String[]{"SRT (napisy)","TXT (tekst)","CSV (historia)"},(d,x)->{
            String ext=x==0?"srt":x==1?"txt":"csv";
            pendingOcr=x==0?ScreenOcrService.history.srt():x==1?ScreenOcrService.history.txt():ScreenOcrService.history.csv();
            startActivityForResult(new Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType(x==2?"text/csv":"text/plain").putExtra(Intent.EXTRA_TITLE,"LiveLingo-OCR."+ext),SAVE_OCR);
        }).show();
    }
    private void pickFile(){if(working)return;startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*"),PICK);}
    private String getName(Uri uri){try(Cursor cur=getContentResolver().query(uri,new String[]{OpenableColumns.DISPLAY_NAME},null,null,null)){if(cur!=null&&cur.moveToFirst())return cur.getString(0);}catch(Exception ignored){}return "napisy.srt";}
    private String extension(String s){int i=s.lastIndexOf('.');return i<0?"":s.substring(i+1).toLowerCase(Locale.ROOT);}
    private void startFile(){
        if(working)return;if(ScreenOcrService.active||ScreenOcrService.launching){progressText.setText("Najpierw zatrzymaj OCR.");return;}if(input==null){progressText.setText("Wybierz plik.");return;}
        final Uri uri=input;final String file=name,ext=extension(file),source=source(),target=target();if(!SubtitleDocument.supported(ext)){progressText.setText("Nieobsługiwany format.");return;}
        if(Session.active||Session.preparing){progressText.setText("Najpierw zatrzymaj tłumacza mowy.");return;}
        cancelFile=false;working=true;progressText.setText("Odczytuję plik / przygotowuję modele…");
        task=worker.submit(()->{fileThread=Thread.currentThread();try(TextTranslator tr=new TextTranslator(source,target,Models.offlineOnly(this))){
            ByteArrayOutputStream data=new ByteArrayOutputStream();try(InputStream in=getContentResolver().openInputStream(uri)){if(in==null)throw new IOException("Nie można otworzyć pliku.");byte[] buffer=new byte[32768];int n;while((n=in.read(buffer))!=-1){if(cancelFile)throw new InterruptedException("Anulowano");data.write(buffer,0,n);if(data.size()>8*1024*1024)throw new IOException("Maksymalnie 8 MB.");}}
            byte[] bytes=data.toByteArray();String raw;
            if(bytes.length>=2&&((bytes[0]&255)==255&&(bytes[1]&255)==254||(bytes[0]&255)==254&&(bytes[1]&255)==255))raw=new String(bytes,StandardCharsets.UTF_16);
            else{try{raw=StandardCharsets.UTF_8.newDecoder().onMalformedInput(CodingErrorAction.REPORT).onUnmappableCharacter(CodingErrorAction.REPORT).decode(java.nio.ByteBuffer.wrap(bytes)).toString();}catch(CharacterCodingException e){raw=new String(bytes,Charset.forName("windows-1250"));}}
            String result=SubtitleDocument.translate(raw,ext,tr::translate,()->cancelFile,(i,n)->ui.post(()->{if(!cancelFile)progressText.setText("Tłumaczenie: "+i+"/"+n);}));
            if(cancelFile)throw new InterruptedException("Anulowano");
            ui.post(()->{if(isFinishing()||isDestroyed()||cancelFile){working=false;return;}pendingOutput=result;pendingName=file.substring(0,file.length()-ext.length()-1)+"_"+target+"."+ext;progressText.setText("Gotowe – wybierz miejsce zapisu.");startActivityForResult(new Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("application/octet-stream").putExtra(Intent.EXTRA_TITLE,pendingName),SAVE);});
        }catch(Exception e){ui.post(()->{working=false;progressText.setText(cancelFile?"Anulowano.":"Błąd: "+e.getMessage());});}finally{fileThread=null;}});
    }
    @Override protected void onActivityResult(int request,int result,Intent data){
        super.onActivityResult(request,result,data);
        if(request==PICK&&result==RESULT_OK&&data!=null){input=data.getData();name=getName(input);fileName.setText(name);}
        else if(request==SAVE){
            final String output=pendingOutput;pendingOutput="";if(result==RESULT_OK&&data!=null&&!cancelFile){Uri uri=data.getData();if(uri==null||uri.equals(input)){working=false;progressText.setText("Wybierz nową kopię, nie oryginał.");return;}worker.submit(()->{String msg;try(OutputStream out=getContentResolver().openOutputStream(uri,"wt")){if(out==null)throw new IOException("Nie można zapisać.");out.write(output.getBytes(StandardCharsets.UTF_8));msg="Zapisano przetłumaczone napisy.";}catch(Exception e){msg="Błąd zapisu: "+e.getMessage();}final String complete=msg;ui.post(()->{working=false;progressText.setText(complete);});});}else{working=false;progressText.setText("Zapis anulowany.");}
        }else if(request==SAVE_OCR){
            final String output=pendingOcr;pendingOcr="";
            if(result==RESULT_OK&&data!=null&&data.getData()!=null){
                final Uri uri=data.getData();worker.submit(()->{try(OutputStream out=getContentResolver().openOutputStream(uri,"wt")){if(out==null)throw new IOException("Nie można zapisać.");out.write(output.getBytes(StandardCharsets.UTF_8));ui.post(()->Toast.makeText(this,"Zapisano sesję OCR.",Toast.LENGTH_SHORT).show());}catch(Exception e){ui.post(()->Toast.makeText(this,"Błąd zapisu: "+e.getMessage(),Toast.LENGTH_LONG).show());}});
            }
        }else if(request==PROJECTION&&result==RESULT_OK&&data!=null){
            try{int[] c=bounds();int[] speeds={600,850,1500,2500};ScreenOcrService.launching=true;startForegroundService(new Intent(this,ScreenOcrService.class).putExtra("projection",data).putExtra("result",result).putExtra("source",source()).putExtra("target",target()).putExtra("left",c[0]).putExtra("top",c[1]).putExtra("right",c[2]).putExtra("bottom",c[3]).putExtra("interval",speeds[frequency.getSelectedItemPosition()]).putExtra("ocrScript",ocrScript.getSelectedItemPosition()).putExtra("read",read.isChecked()).putExtra("overlay",overlay.isChecked()&&!autoPip.isChecked()));if(autoPip.isChecked())ui.postDelayed(this::enterPip,850);}catch(Exception e){ScreenOcrService.launching=false;status.setText("OCR: "+e.getMessage());}
        }
    }
    @Override protected void onDestroy(){cancelFile=true;if(task!=null)task.cancel(true);worker.shutdownNow();ui.removeCallbacksAndMessages(null);super.onDestroy();}
}
