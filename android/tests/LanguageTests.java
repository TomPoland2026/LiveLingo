package pl.livelingo.mobile;
/** Standalone JVM checks of pair mapping, persisted caption language metadata and switching state. */
public class LanguageTests {
    static int checks;
    static void test(boolean result,String name){if(!result)throw new AssertionError(name);checks++;}
    public static void main(String[] args){
        test(Languages.SPEECH.length==15,"15 input languages");
        test(Languages.TARGET_CODES.length==37&&Languages.TARGET_LABELS.length==37,"37 target language labels");
        test(Languages.speechIndex("en")==0&&Languages.targetIndex("pl")==0,"default English to Polish");
        test(Languages.canSwap("en","pl")&&Languages.canSwap("pl","en"),"swap Polish and English");
        test(Languages.canSwap("de","pl")&&Languages.canSwap("uk","pl"),"swap presets");
        test(!Languages.canSwap("en","ko")&&Languages.validPair("en","ko"),"target-only language cannot be swapped");
        test(!Languages.validPair("xxx","pl")&&!Languages.validPair("en","xxx"),"reject invalid language codes");
        test("Polski".equals(Languages.label("pl")),"localized label");
        Session.Caption c=new Session.Caption(100,400,"hello","en","pl");test(c.sourceLanguage.equals("en")&&c.targetLanguage.equals("pl"),"caption language metadata");
        Session.current="poprzedni napis";Session.partial="partial";Session.switchDisplay("pl","en");test(Session.activeSource.equals("pl")&&Session.activeTarget.equals("en")&&Session.currentLanguage.equals("en"),"change active direction");
        test(Session.current.isEmpty()&&Session.partial.isEmpty(),"clear stale language from display");
        test(Session.time(3723004).equals("01:02:03,004"),"SRT timestamps intact");
        System.out.println("OK: "+checks+" checks");
    }
}
