package pl.livelingo.mobile;

import java.util.*;

/** Planning rules for locally stored ML Kit language packs. English is the built-in pivot. */
final class OfflinePolicy {
    static Set<String> missing(String source,String target,Set<String> installed){
        LinkedHashSet<String> result=new LinkedHashSet<>();
        if(source.equals(target))return result;
        for(String code:Arrays.asList(source,target)){
            if(!"en".equals(code)&&!"auto".equals(code)&&!installed.contains(code))result.add(code);
        }
        return result;
    }
    static boolean mayDownload(boolean strict,boolean explicitSetup){return !strict||explicitSetup;}
}
