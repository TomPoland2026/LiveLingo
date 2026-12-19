package pl.livelingo.mobile;

import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;

/** Local acoustic comparison, not language detection on already transcribed text. */
final class AutoLanguage {
    static final String DEFAULT = "en,pl";
    static final int MAX = 3;
    static List<String> candidates(String value) {
        LinkedHashSet<String> unique = new LinkedHashSet<>();
        if(value!=null)for(String code:value.split(",")){
            if(Languages.speechIndex(code)>=0)unique.add(code);
            if(unique.size()==MAX)break;
        }
        if(unique.size()<2){unique.add("en");unique.add("pl");}
        return new ArrayList<>(unique);
    }
    static String description(List<String> codes) {
        List<String> names=new ArrayList<>();
        for(String c:codes)names.add(Languages.label(c));
        return String.join(", ",names);
    }
    static final class Evidence {
        final String code;final String text;final int words;final double confidence,coverage;
        Evidence(String code,String text,int words,double confidence,double coverage){
            this.code=code;this.text=text;this.words=words;this.confidence=confidence;this.coverage=coverage;
        }
        double score(){
            if(text.isEmpty()||words==0)return 0;
            // Word confidences from different recognizers are not calibrated.
            // Combine confidence, duration coverage and modest amount of evidence.
            return .68*confidence+.22*Math.min(1,coverage)+.10*Math.min(1,words/4.0);
        }
    }
    static final class Choice {
        final Evidence winner;final boolean uncertain;
        Choice(Evidence w,boolean u){winner=w;uncertain=u;}
    }
    static Choice choose(List<Evidence> evidence,String previous){
        Evidence best=null,second=null,prior=null;
        for(Evidence e:evidence){
            if(e.code.equals(previous))prior=e;
            if(e.score()==0)continue;
            if(best==null||e.score()>best.score()){second=best;best=e;}
            else if(second==null||e.score()>second.score())second=e;
        }
        if(best==null||best.confidence<.40||best.score()<.40)return new Choice(null,true);
        boolean uncertain=best.words<2||best.confidence<.62||(second!=null&&best.score()-second.score()<.065);
        // Hysteresis only in close contests, never override a clearly stronger language.
        if(uncertain&&prior!=null&&prior.score()>=.40&&best.score()-prior.score()<.045)best=prior;
        return new Choice(best,uncertain);
    }
}
