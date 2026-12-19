package pl.livelingo.mobile;

public class TranslationOnlyTests {
    static int checks;
    static void test(boolean ok,String name){if(!ok)throw new AssertionError(name);checks++;}
    public static void main(String[] args){
        ConversationPair p=ConversationPair.from("pl,es");
        SpeechSequence pl=SpeechSequence.conversation("Dzień dobry","pl","Buenos días",p.destination("pl"),true,true);
        test(pl.text.equals("Buenos días"),"Polish original excluded from TTS");
        test(pl.language.equals("es"),"Spanish voice");
        test(pl.next==null,"exactly one phrase");
        SpeechSequence es=SpeechSequence.conversation("¿Cómo estás?","es","Jak się masz?",p.destination("es"),true,true);
        test(es.text.equals("Jak się masz?"),"Spanish original excluded");
        test(es.language.equals("pl"),"Polish voice");
        test(es.next==null,"no second reading");
        test(pl.conversation&&es.conversation&&pl.automatic&&es.automatic,"conversation playback bypasses fixed target");
        SpeechSequence.Queue q=new SpeechSequence.Queue();
        q.offer(pl);test(q.poll()==pl&&!q.hasNext(),"only translation queued");
        q.offer(es);test(q.poll()==es&&!q.hasNext(),"automatic reversal queues only Polish");
        SpeechSequence manual=SpeechSequence.conversation("Hola","es","Cześć","pl",false,true);
        test(!manual.automatic&&manual.language.equals("pl")&&manual.next==null,"repeat last without reading source");
        SpeechSequence both=SpeechSequence.conversation("Hola","es","Cześć","pl",true,false);
        test(both.language.equals("es")&&both.next.language.equals("pl")&&both.next.next==null,"optional old bilingual reading preserved");
        test(SpeechSequence.conversation("Hola","es"," ","pl",true,true)==null,"never read untranslated original on failed translation");
        test(SpeechSequence.conversation("Hola","es","Cześć",null,true,true)==null,"unknown target rejected");
        ConversationPair other=ConversationPair.from("en,uk");
        SpeechSequence uk=SpeechSequence.conversation("Hello","en","Привіт",other.destination("en"),true,true);
        test(uk.language.equals("uk")&&uk.next==null,"another language pair");
        System.out.println("OK: "+checks+" translation-only checks");
    }
}
