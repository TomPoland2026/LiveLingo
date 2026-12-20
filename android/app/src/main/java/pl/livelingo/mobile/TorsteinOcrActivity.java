package pl.livelingo.mobile;

import android.app.*;
import android.content.*;
import android.graphics.*;
import android.graphics.pdf.PdfRenderer;
import android.net.Uri;
import android.os.*;
import android.provider.MediaStore;
import android.provider.OpenableColumns;
import android.database.Cursor;
import android.view.*;
import android.widget.*;
import androidx.core.content.FileProvider;
import com.google.android.gms.tasks.Tasks;
import com.google.mlkit.vision.common.InputImage;
import com.google.mlkit.vision.text.TextRecognizer;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.*;

/** Torstein OCR tools adapted to Android, independent of LiveLingo's speech session. */
public final class TorsteinOcrActivity extends Activity {
    private static final int IMAGE=740,PDF=741,CAMERA=742,SAVE=743;
    private static final int BG=0xff0d111a,PANEL=0xff181f2b,FG=0xffedf5f8,ACCENT=0xff62e8c1;
    private static final int MAX_SIDE=2400;
    private final Handler ui=new Handler(Looper.getMainLooper());
    private final ExecutorService worker=Executors.newSingleThreadExecutor();
    private Spinner script,src,dst;private EditText original,translated,first,count;
    private TextView status;private Button image,pdf,camera,translate,screen,clear,stop;
    private volatile boolean running,cancelled,disposed;private volatile Thread taskThread;
    private File cameraFile;private Uri cameraUri;private boolean cameraPending,openedVoice;
    private String documentName="",pendingText="";
    static volatile boolean busy;
    private int dp(int n){return Math.round(n*getResources().getDisplayMetrics().density);}
    private LinearLayout col(){LinearLayout l=new LinearLayout(this);l.setOrientation(LinearLayout.VERTICAL);return l;}
    private TextView text(String s,int size,int color){TextView v=new TextView(this);v.setText(s);v.setTextSize(size);v.setTextColor(color);return v;}
    private void label(LinearLayout l,String s){l.addView(text(s,14,FG));}
    private Button btn(LinearLayout l,String s,Runnable action){Button b=new Button(this);b.setAllCaps(false);b.setText(s);b.setMinHeight(dp(48));b.setOnClickListener(v->action.run());l.addView(b,new LinearLayout.LayoutParams(-1,-2));return b;}
    private LinearLayout card(LinearLayout parent){LinearLayout c=col();c.setPadding(dp(13),dp(10),dp(13),dp(10));c.setBackgroundColor(PANEL);LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(-1,-2);p.setMargins(0,0,0,dp(9));parent.addView(c,p);return c;}
    private Spinner spinner(LinearLayout l,String[] labels,int index){Spinner s=new Spinner(this);ArrayAdapter<String> a=new ArrayAdapter<>(this,android.R.layout.simple_spinner_item,labels);a.setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item);s.setAdapter(a);s.setSelection(index);l.addView(s,new LinearLayout.LayoutParams(-1,dp(48)));return s;}
    private EditText number(LinearLayout row,String value){EditText e=new EditText(this);e.setInputType(android.text.InputType.TYPE_CLASS_NUMBER);e.setSingleLine(true);e.setText(value);e.setTextColor(FG);row.addView(e,new LinearLayout.LayoutParams(0,-2,1));return e;}
    private EditText editor(LinearLayout l,String hint){EditText e=new EditText(this);e.setTextColor(FG);e.setHint(hint);e.setTextSize(16);e.setGravity(Gravity.TOP|Gravity.START);e.setMinLines(4);e.setMaxLines(10);e.setInputType(android.text.InputType.TYPE_CLASS_TEXT|android.text.InputType.TYPE_TEXT_FLAG_MULTI_LINE);l.addView(e);return e;}

    @Override public void onCreate(Bundle state){
        super.onCreate(state);getWindow().setStatusBarColor(BG);getWindow().setNavigationBarColor(BG);getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE);
        ScrollView root=new ScrollView(this);root.setBackgroundColor(BG);setContentView(root);
        root.setOnApplyWindowInsetsListener((v,insets)->{if(Build.VERSION.SDK_INT>=30){Insets a=insets.getInsets(WindowInsets.Type.systemBars()|WindowInsets.Type.displayCutout());v.setPadding(a.left,a.top,a.right,a.bottom);}else v.setPadding(0,insets.getSystemWindowInsetTop(),0,insets.getSystemWindowInsetBottom());return insets;});root.requestApplyInsets();
        LinearLayout body=col();body.setPadding(dp(14),dp(12),dp(14),dp(20));root.addView(body);
        body.addView(text("Torstein OCR",30,ACCENT));label(body,"LiveLingo • dokumenty i obrazy • lokalne OCR");
        LinearLayout settings=card(body);label(settings,"Alfabet rozpoznawania");script=spinner(settings,OcrScripts.LABELS,0);
        label(settings,"Język tekstu / tłumaczenia");String[] names=new String[Languages.TARGET_LABELS.length+1];names[0]="Wykryj automatycznie";System.arraycopy(Languages.TARGET_LABELS,0,names,1,Languages.TARGET_LABELS.length);src=spinner(settings,names,0);label(settings,"Tłumacz na");dst=spinner(settings,Languages.TARGET_LABELS,0);
        label(settings,"Modele OCR są w APK. Pierwsze tłumaczenie może wymagać pobrania modelu. OCR cyrylicy i arabskiego nie jest obsługiwane.");
        LinearLayout sources=card(body);image=btn(sources,"Otwórz zdjęcie / zrzut ekranu",()->pick("image/*",IMAGE));camera=btn(sources,"Zrób zdjęcie aparatem",this::takePhoto);
        label(sources,"PDF: od strony / liczba stron (maks. 20)");LinearLayout nums=new LinearLayout(this);sources.addView(nums);first=number(nums,"1");count=number(nums,"5");pdf=btn(sources,"Otwórz dokument PDF",()->pick("application/pdf",PDF));
        screen=btn(sources,"OCR na żywo • ekran, PiP, nakładka, SRT",()->startActivity(new Intent(this,SubtitleToolsActivity.class).putExtra("ocrScript",script.getSelectedItemPosition())));
        stop=btn(sources,"Anuluj bieżącą operację",()->{cancelled=true;Thread t=taskThread;if(t!=null)t.interrupt();status.setText("Anulowanie…");});
        LinearLayout editors=card(body);label(editors,"Rozpoznany tekst (możesz także wkleić)");original=editor(editors,"Tekst OCR");translate=btn(editors,"Przetłumacz tekst",this::translateText);btn(editors,"Pobierz modele tekstu",this::prepareTextModels);
        label(editors,"Tłumaczenie");translated=editor(editors,"Wynik tłumaczenia");btn(editors,"Czytaj wynik",this::read);btn(editors,"Wycisz lektora",()->{if(openedVoice)SpeechOutput.get(this).stop();});btn(editors,"Kopiuj wynik",()->{String s=display();if(!s.isEmpty()){getSystemService(ClipboardManager.class).setPrimaryClip(ClipData.newPlainText("Torstein OCR",s));status.setText("Skopiowano.");}});
        btn(editors,"Zapisz TXT",()->save("txt"));btn(editors,"Zapisz CSV (oryginał + tłumaczenie)",()->save("csv"));clear=btn(editors,"Wyczyść",()->{original.setText("");translated.setText("");documentName="";});
        status=text("Gotowy",14,ACCENT);body.addView(status);btn(body,"Wróć do LiveLingo",this::finish);
        if(state!=null){
            original.setText(state.getString("raw",""));translated.setText(state.getString("tr",""));documentName=state.getString("name","");
            script.setSelection(state.getInt("script",0));src.setSelection(state.getInt("src",0));dst.setSelection(state.getInt("dst",0));
            pendingText=state.getString("pending","");cameraPending=state.getBoolean("cameraPending");String f=state.getString("cameraFile","");
            if(!f.isEmpty()){cameraFile=new File(f);cameraUri=FileProvider.getUriForFile(this,getPackageName()+".torstein.files",cameraFile);}
        }
        controls();
    }
    @Override protected void onSaveInstanceState(Bundle state){
        // Keep only small editable text during recreation, avoiding oversized saved-state transactions.
        state.putString("raw",limit(original.getText().toString()));state.putString("tr",limit(translated.getText().toString()));state.putString("name",documentName);
        state.putInt("script",script.getSelectedItemPosition());state.putInt("src",src.getSelectedItemPosition());state.putInt("dst",dst.getSelectedItemPosition());
        state.putString("pending",limit(pendingText));state.putBoolean("cameraPending",cameraPending);if(cameraFile!=null)state.putString("cameraFile",cameraFile.getAbsolutePath());super.onSaveInstanceState(state);
    }
    private static String limit(String s){return s.length()>80000?s.substring(0,80000):s;}
    private String source(){int p=src.getSelectedItemPosition();return p==0?"auto":Languages.TARGET_CODES[p-1];}
    private String target(){return Languages.TARGET_CODES[dst.getSelectedItemPosition()];}
    private String display(){String t=translated.getText().toString().trim();return t.isEmpty()?original.getText().toString():t;}
    private boolean idle(){
        if(running)return false;
        if(Session.active||Session.preparing||ScreenOcrService.active||ScreenOcrService.launching){status.setText("Zatrzymaj wcześniej tłumaczenie mowy lub ekranu.");return false;}
        return true;
    }
    private void controls(){for(View v:new View[]{image,pdf,camera,translate,screen,clear,script,src,dst,first,count})v.setEnabled(!running);original.setEnabled(!running);translated.setEnabled(!running);stop.setEnabled(running);}
    private void pick(String mime,int request){if(!idle())return;try{startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType(mime),request);}catch(Exception e){status.setText("Nie można otworzyć wyboru pliku.");}}
    private void takePhoto(){
        if(!idle())return;
        try{
            File dir=new File(getCacheDir(),"torstein-camera");if(!dir.exists()&&!dir.mkdirs())throw new IOException("Nie można utworzyć folderu.");
            cameraFile=File.createTempFile("capture-",".jpg",dir);cameraUri=FileProvider.getUriForFile(this,getPackageName()+".torstein.files",cameraFile);
            Intent i=new Intent(MediaStore.ACTION_IMAGE_CAPTURE).putExtra(MediaStore.EXTRA_OUTPUT,cameraUri).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION|Intent.FLAG_GRANT_WRITE_URI_PERMISSION);
            i.setClipData(ClipData.newRawUri("Torstein camera",cameraUri));cameraPending=true;startActivityForResult(i,CAMERA);
        }catch(Exception e){cleanupCamera();status.setText("Aparat niedostępny. Zrób zdjęcie w aparacie i otwórz je tutaj.");}
    }
    private void cleanupCamera(){cameraPending=false;if(cameraUri!=null)try{revokeUriPermission(cameraUri,Intent.FLAG_GRANT_READ_URI_PERMISSION|Intent.FLAG_GRANT_WRITE_URI_PERMISSION);}catch(Exception ignored){}if(cameraFile!=null)cameraFile.delete();cameraFile=null;cameraUri=null;}
    private String fileName(Uri u){try(Cursor c=getContentResolver().query(u,new String[]{OpenableColumns.DISPLAY_NAME},null,null,null)){if(c!=null&&c.moveToFirst())return c.getString(0);}catch(Exception ignored){}return "Dokument";}
    private void progress(String s){ui.post(()->{if(!disposed&&!cancelled)status.setText(s);});}
    private void check()throws InterruptedException{if(cancelled||disposed||Thread.currentThread().isInterrupted())throw new InterruptedException("Anulowano");}
    private void begin(){cancelled=false;running=true;busy=true;controls();}
    private void done(String message,String raw,String result,boolean replaceRaw){
        ui.post(()->{running=false;busy=false;if(disposed)return;controls();if(cancelled){status.setText("Anulowano.");return;}
            if(raw!=null&&replaceRaw)original.setText(raw);if(result!=null)translated.setText(result);status.setText(message);});
    }
    private static String recognize(TextRecognizer rec,Bitmap bmp)throws Exception{
        return Tasks.await(rec.process(InputImage.fromBitmap(bmp,0)),45,TimeUnit.SECONDS).getText().trim();
    }
    private Bitmap decode(Uri uri)throws IOException{
        return ImageDecoder.decodeBitmap(ImageDecoder.createSource(getContentResolver(),uri),(decoder,info,source)->{
            int w=info.getSize().getWidth(),h=info.getSize().getHeight();double scale=Math.min(1.0,MAX_SIDE/(double)Math.max(w,h));
            decoder.setTargetSize(Math.max(1,(int)Math.round(w*scale)),Math.max(1,(int)Math.round(h*scale)));decoder.setAllocator(ImageDecoder.ALLOCATOR_SOFTWARE);
        });
    }
    private String scanPdf(Uri uri,TextRecognizer rec,int from,int amount)throws Exception{
        File tmp=File.createTempFile("torstein-pdf-",".pdf",getCacheDir());
        try{
            try(InputStream in=getContentResolver().openInputStream(uri);OutputStream out=new FileOutputStream(tmp)){
                if(in==null)throw new IOException("Nie można otworzyć PDF.");byte[] bytes=new byte[32768];int n;long size=0;
                while((n=in.read(bytes))!=-1){check();size+=n;if(size>80L*1024*1024)throw new IOException("PDF przekracza 80 MB.");out.write(bytes,0,n);}
            }
            ParcelFileDescriptor fd=ParcelFileDescriptor.open(tmp,ParcelFileDescriptor.MODE_READ_ONLY);PdfRenderer renderer;
            try{renderer=new PdfRenderer(fd);}catch(Exception e){fd.close();throw e;}
            try(PdfRenderer doc=renderer){
                int total=doc.getPageCount();if(from>total)throw new IOException("PDF ma tylko "+total+" stron.");
                int last=Math.min(total,from+amount-1);StringBuilder raw=new StringBuilder();
                for(int p=from;p<=last;p++){
                    check();progress("OCR PDF: strona "+p+" z "+total);
                    try(PdfRenderer.Page page=doc.openPage(p-1)){
                        double scale=MAX_SIDE/(double)Math.max(page.getWidth(),page.getHeight());
                        Bitmap bmp=Bitmap.createBitmap(Math.max(1,(int)(page.getWidth()*scale)),Math.max(1,(int)(page.getHeight()*scale)),Bitmap.Config.ARGB_8888);
                        try{bmp.eraseColor(Color.WHITE);page.render(bmp,null,null,PdfRenderer.Page.RENDER_MODE_FOR_DISPLAY);raw.append("— Strona ").append(p).append(" —\n").append(recognize(rec,bmp)).append("\n\n");}finally{bmp.recycle();}
                    }
                }
                return raw.toString().trim();
            }
        }finally{tmp.delete();}
    }
    private void scan(Uri uri,boolean isPdf,boolean photo){
        if(uri==null||!idle()){if(photo)cleanupCamera();return;}
        int f=1,n=1;
        if(isPdf)try{f=Integer.parseInt(first.getText().toString());n=Integer.parseInt(count.getText().toString());if(f<1||f>100000||n<1||n>20)throw new IllegalArgumentException();}catch(Exception e){status.setText("Wpisz poprawny zakres: od strony 1, maksymalnie 20 stron.");return;}
        final int from=f,amount=n,index=script.getSelectedItemPosition();final File captured=photo?cameraFile:null;final Uri capturedUri=photo?cameraUri:null;
        documentName=photo?"Aparat":fileName(uri);begin();status.setText("Rozpoznawanie tekstu…");
        worker.submit(()->{taskThread=Thread.currentThread();TextRecognizer rec=null;try{
            check();rec=OcrScripts.create(index);String raw;
            if(isPdf)raw=scanPdf(uri,rec,from,amount);else{Bitmap b=decode(uri);try{check();raw=recognize(rec,b);}finally{b.recycle();}}
            check();done(raw.isEmpty()?"Nie wykryto tekstu. Zmień alfabet lub jakość zdjęcia.":"Rozpoznano "+raw.length()+" znaków.",raw,"",true);
        }catch(Exception e){done(cancelled?"Anulowano.":"OCR: "+message(e),null,null,false);}
        finally{if(rec!=null)try{rec.close();}catch(Exception ignored){}if(captured!=null)captured.delete();if(capturedUri!=null)try{revokeUriPermission(capturedUri,Intent.FLAG_GRANT_READ_URI_PERMISSION|Intent.FLAG_GRANT_WRITE_URI_PERMISSION);}catch(Exception ignored){}taskThread=null;busy=false;}});
        if(photo){cameraFile=null;cameraUri=null;cameraPending=false;}
    }
    private static String message(Exception e){return e.getMessage()==null?e.getClass().getSimpleName():e.getMessage();}
    private void prepareTextModels(){
        if(!idle())return;final String s=source(),t=target();
        new AlertDialog.Builder(this).setTitle("Modele tekstu").setMessage("Pobrać modele wybranych języków do pracy offline?").setNegativeButton("Anuluj",null).setPositiveButton("Pobierz",(d,w)->{
            begin();status.setText("Pobieram modele…");
            worker.submit(()->{taskThread=Thread.currentThread();try{Models.prepareText(s,t);check();done("Modele tekstu gotowe.",null,null,false);}catch(Exception e){done("Modele: "+message(e),null,null,false);}finally{taskThread=null;busy=false;}});
        }).show();
    }
    private void translateText(){
        if(!idle())return;final String raw=original.getText().toString().trim(),source=source(),target=target();if(raw.isEmpty()){status.setText("Najpierw wpisz lub odczytaj tekst.");return;}
        begin();status.setText("Tłumaczę / przygotowuję modele…");
        worker.submit(()->{taskThread=Thread.currentThread();try(TextTranslator t=new TextTranslator(source,target,Models.offlineOnly(this))){check();String result=t.translate(raw);check();done("Tłumaczenie gotowe.",null,result,false);}catch(Exception e){done("Tłumaczenie: "+message(e),null,null,false);}finally{taskThread=null;busy=false;}});
    }
    private void read(){if(!idle())return;boolean has=!translated.getText().toString().trim().isEmpty();String lang=has?target():source();if("auto".equals(lang)){status.setText("Wybierz język oryginału, aby go odczytać.");return;}String s=display();if(!s.isEmpty()){openedVoice=true;SpeechOutput.get(this).readNow(s,lang);}}
    private void save(String ext){
        String raw=original.getText().toString(),tr=translated.getText().toString();if(raw.isEmpty()&&tr.isEmpty()){status.setText("Nie ma tekstu do zapisania.");return;}
        pendingText="csv".equals(ext)?"source,original,translation\r\n"+OcrHistory.cell(documentName)+","+OcrHistory.cell(raw)+","+OcrHistory.cell(tr)+"\r\n":display();
        startActivityForResult(new Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("csv".equals(ext)?"text/csv":"text/plain").putExtra(Intent.EXTRA_TITLE,"Torstein-OCR."+ext),SAVE);
    }
    @Override protected void onActivityResult(int request,int result,Intent data){
        super.onActivityResult(request,result,data);
        if(request==CAMERA){cameraPending=false;if(result==RESULT_OK&&cameraUri!=null)scan(cameraUri,false,true);else cleanupCamera();return;}
        if(result!=RESULT_OK||data==null||data.getData()==null){if(request==SAVE)pendingText="";return;}
        Uri uri=data.getData();
        if(request==IMAGE||request==PDF)scan(uri,request==PDF,false);
        else if(request==SAVE){cancelled=false;final String text=pendingText;pendingText="";worker.submit(()->{try(OutputStream out=getContentResolver().openOutputStream(uri,"wt")){if(out==null)throw new IOException("Brak dostępu do pliku.");out.write(text.getBytes(StandardCharsets.UTF_8));progress("Zapisano.");}catch(Exception e){progress("Zapis: "+message(e));}});}
    }
    @Override protected void onDestroy(){disposed=true;cancelled=true;Thread t=taskThread;if(t!=null)t.interrupt();worker.shutdownNow();ui.removeCallbacksAndMessages(null);if(!cameraPending||isFinishing())cleanupCamera();if(openedVoice)SpeechOutput.get(this).stop();super.onDestroy();}
}
