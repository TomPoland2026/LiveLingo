package pl.livelingo.mobile;

import com.google.android.gms.tasks.Tasks;
import com.google.mlkit.common.model.DownloadConditions;
import com.google.mlkit.nl.translate.*;
import com.google.mlkit.nl.languageid.*;
import java.util.*;
import java.util.concurrent.TimeUnit;

/** Independent text translation using the existing local ML Kit models, without Vosk. */
final class TextTranslator implements AutoCloseable {
    private final String source,target;private LanguageIdentifier identifier;
    private final LinkedHashMap<String,Translator> translators=new LinkedHashMap<>();
    TextTranslator(String source,String target){this.source=source;this.target=target;}
    String translate(String text)throws Exception{
        String src=source;
        if("auto".equals(src)){
            if(identifier==null)identifier=LanguageIdentification.getClient();
            String detected=Tasks.await(identifier.identifyLanguage(text),20,TimeUnit.SECONDS);
            src=TranslateLanguage.fromLanguageTag(detected);if(src==null)src="en";
        }
        if(src.equals(target))return text;
        Translator t=translators.get(src);
        if(t==null){
            if(translators.size()>=4){String oldest=translators.keySet().iterator().next();translators.remove(oldest).close();}
            t=Models.translator(src,target);
            try{Tasks.await(t.downloadModelIfNeeded(new DownloadConditions.Builder().build()),15,TimeUnit.MINUTES);translators.put(src,t);}catch(Exception e){t.close();throw e;}
        }
        // Split overly large TXT lines, but keep the caller's subtitle structure.
        StringBuilder result=new StringBuilder();int start=0;
        while(start<text.length()){
            int end=Math.min(text.length(),start+1000);
            if(end<text.length()){int space=text.lastIndexOf(' ',end);if(space>start+200)end=space+1;if(Character.isHighSurrogate(text.charAt(end-1)))end--;}
            if(result.length()>0)result.append(' ');result.append(Tasks.await(t.translate(text.substring(start,end)),45,TimeUnit.SECONDS));start=end;
        }
        return result.toString();
    }
    public void close(){for(Translator t:translators.values())t.close();translators.clear();if(identifier!=null)identifier.close();}
}
