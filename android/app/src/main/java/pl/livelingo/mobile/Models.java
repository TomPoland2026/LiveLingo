package pl.livelingo.mobile;

import android.content.Context;
import com.google.android.gms.tasks.Tasks;
import com.google.mlkit.common.model.DownloadConditions;
import com.google.mlkit.common.model.RemoteModelManager;
import com.google.mlkit.nl.translate.TranslateRemoteModel;
import java.util.*;
import com.google.mlkit.nl.translate.Translation;
import com.google.mlkit.nl.translate.Translator;
import com.google.mlkit.nl.translate.TranslatorOptions;
import java.io.*;
import java.net.*;
import java.util.concurrent.TimeUnit;
import java.util.zip.*;

final class Models {
    interface Progress { void update(String text); }
    static File modelDir(Context context, Languages.Speech speech){return new File(new File(context.getFilesDir(),"vosk"),speech.model);}
    static boolean ready(Context ctx, Languages.Speech speech){File d=modelDir(ctx,speech);return new File(d,"am/final.mdl").isFile() && new File(d,"conf/model.conf").isFile() && new File(d,".ready").isFile();}
    static boolean pairReady(Context ctx,String src,String dst){if(!Languages.validPair(src,dst)||!ready(ctx,Languages.byCode(src)))return false;if(src.equals(dst))return true;android.content.SharedPreferences prefs=ctx.getSharedPreferences("models",Context.MODE_PRIVATE);return prefs.getBoolean(src+"-"+dst,false)||prefs.getBoolean(dst+"-"+src,false);}
    static boolean offlineOnly(Context context){return context.getSharedPreferences("settings",Context.MODE_PRIVATE).getBoolean("strictOffline",false);}
    static void setOfflineOnly(Context context,boolean value){context.getSharedPreferences("settings",Context.MODE_PRIVATE).edit().putBoolean("strictOffline",value).apply();}
    static void requireDownloaded(String source,String target)throws Exception{
        Set<String> installed=new HashSet<>();
        for(TranslateRemoteModel model:Tasks.await(RemoteModelManager.getInstance().getDownloadedModels(TranslateRemoteModel.class),15,TimeUnit.SECONDS))installed.add(model.getLanguage());
        Set<String> missing=OfflinePolicy.missing(source,target,installed);
        if(!missing.isEmpty())throw new IOException("Brak lokalnych modeli: "+String.join(", ",missing)+". Użyj Pobierz modele; tryb offline niczego nie pobiera.");
    }
    static Translator openTranslator(String source,String target,boolean strict,long timeoutSeconds)throws Exception{
        if(strict)requireDownloaded(source,target);
        Translator tr=translator(source,target);
        try{
            if(OfflinePolicy.mayDownload(strict,false))Tasks.await(tr.downloadModelIfNeeded(new DownloadConditions.Builder().build()),timeoutSeconds,TimeUnit.SECONDS);
            return tr;
        }catch(Exception e){tr.close();throw e;}
    }
    static void prepareText(String source,String target)throws Exception{
        if(source.equals(target))return;
        if("auto".equals(source)){
            // Prepare both requested common automatic input languages and target.
            prepareText("en",target);
            prepareText("pl",target);
            return;
        }
        Translator tr=translator(source,target);
        try{Tasks.await(tr.downloadModelIfNeeded(new DownloadConditions.Builder().build()),15,TimeUnit.MINUTES);}
        finally{tr.close();}
    }
    static Translator translator(String source,String target){return Translation.getClient(new TranslatorOptions.Builder().setSourceLanguage(source).setTargetLanguage(target).build());}
    static void prepare(Context ctx, Languages.Speech speech, String target, Progress progress) throws Exception {
        if(!ready(ctx,speech)) download(ctx,speech,progress);
        if(!speech.code.equals(target)) {
            progress.update("Pobieranie / sprawdzanie lokalnego modelu tłumaczenia…");
            prepareText(speech.code,target);
        }
        progress.update("Modele gotowe. Możesz rozpocząć nasłuchiwanie.");
    }
    private static void download(Context context, Languages.Speech speech, Progress progress) throws Exception {
        File destination=modelDir(context,speech);File base=destination.getParentFile();if(!base.mkdirs()&&!base.isDirectory())throw new IOException("Brak miejsca na modele.");
        File zip=new File(base,speech.model+".download");File temp=new File(base,speech.model+".extract");delete(temp);delete(zip);
        HttpURLConnection conn=null;
        try{
            progress.update("Pobieranie modelu mowy: "+speech.label+" (Wi-Fi zalecane)…");
            conn=(HttpURLConnection)new URL("https://alphacephei.com/vosk/models/"+speech.model+".zip").openConnection();
            conn.setConnectTimeout(20000);conn.setReadTimeout(30000);
            int status=conn.getResponseCode();if(status!=200)throw new IOException("Serwer modeli: HTTP "+status);
            long total=conn.getContentLengthLong(),loaded=0;int last=-1;byte[] buf=new byte[65536];
            try(InputStream in=new BufferedInputStream(conn.getInputStream());OutputStream out=new BufferedOutputStream(new FileOutputStream(zip))){int n;while((n=in.read(buf))!=-1){if(Thread.currentThread().isInterrupted())throw new InterruptedIOException("Anulowano.");loaded+=n;if(loaded>500L*1024*1024)throw new IOException("Model przekracza limit rozmiaru.");out.write(buf,0,n);if(total>0){int pct=(int)(loaded*100/total);if(pct/5>last){last=pct/5;progress.update("Pobieranie modelu mowy: "+pct+"%");}}}}
            if(total>0&&loaded!=total)throw new IOException("Pobieranie modelu niekompletne.");
            progress.update("Rozpakowywanie modelu mowy…");if(!temp.mkdirs())throw new IOException("Nie udało się utworzyć folderu.");
            long expanded=0;String root=temp.getCanonicalPath()+File.separator;
            try(ZipInputStream in=new ZipInputStream(new BufferedInputStream(new FileInputStream(zip)))){ZipEntry entry;while((entry=in.getNextEntry())!=null){File out=new File(temp,entry.getName());if(!out.getCanonicalPath().startsWith(root))throw new IOException("Niebezpieczna ścieżka w archiwum.");if(entry.isDirectory()){out.mkdirs();}else{out.getParentFile().mkdirs();try(OutputStream os=new BufferedOutputStream(new FileOutputStream(out))){int n;while((n=in.read(buf))!=-1){expanded+=n;if(expanded>1200L*1024*1024)throw new IOException("Rozpakowany model jest za duży.");os.write(buf,0,n);}}}in.closeEntry();}}
            File extracted=new File(temp,speech.model);if(!new File(extracted,"am/final.mdl").isFile()||!new File(extracted,"conf/model.conf").isFile())throw new IOException("Archiwum nie zawiera prawidłowego modelu.");
            new File(extracted,".ready").createNewFile();delete(destination);if(!extracted.renameTo(destination))throw new IOException("Nie udało się przenieść modelu.");
        } finally {if(conn!=null)conn.disconnect();delete(zip);delete(temp);}
    }
    private static void delete(File f){if(f.isDirectory()){File[] children=f.listFiles();if(children!=null)for(File c:children)delete(c);}if(f.exists())f.delete();}
}
