package pl.livelingo.mobile;
import java.util.*;
public class AutoLanguageTests {
    static int checks;
    static void test(boolean ok,String name){if(!ok)throw new AssertionError(name);checks++;}
    static AutoLanguage.Evidence e(String code,String text,int words,double confidence,double coverage){return new AutoLanguage.Evidence(code,text,words,confidence,coverage);}
    public static void main(String[] args){
        test(AutoLanguage.candidates(null).equals(Arrays.asList("en","pl")),"default");
        test(AutoLanguage.candidates("en,xx,en,pl,de,es").equals(Arrays.asList("en","pl","de")),"bound and deduplicate");
        test(AutoLanguage.candidates("fr").size()>=2,"minimum languages");
        AutoLanguage.Evidence en=e("en","hello how are you",4,.94,.9),pl=e("pl","halo",1,.53,.2),de=e("de","hallo",1,.5,.3);
        test(AutoLanguage.choose(Arrays.asList(en,pl,de),"pl").winner.code.equals("en"),"clear switch to English");
        AutoLanguage.Evidence strongPl=e("pl","dzień dobry jak się masz",5,.97,.95),weakEn=e("en","day",1,.47,.3);
        test(AutoLanguage.choose(Arrays.asList(weakEn,strongPl),"en").winner.code.equals("pl"),"clear switch to Polish");
        test(!AutoLanguage.choose(Arrays.asList(weakEn,strongPl),"en").uncertain,"strong evidence");
        test(AutoLanguage.choose(Arrays.asList(e("en","yes",1,.92,.6),e("pl","jest",1,.91,.59)),"pl").winner.code.equals("pl"),"close contest hysteresis");
        test(AutoLanguage.choose(Arrays.asList(e("en","yes",1,.92,.6),e("pl","jest",1,.91,.59)),"pl").uncertain,"short phrase marked");
        test(AutoLanguage.choose(Arrays.asList(e("en","",0,0,0),e("pl","",0,0,0)),"en").winner==null,"no speech returns no result");
        test(AutoLanguage.choose(Arrays.asList(e("en","random",1,.19,.3),e("pl","",0,0,0)),"en").winner==null,"weak evidence rejected");
        System.out.println("OK: "+checks+" auto-language checks");
    }
}
