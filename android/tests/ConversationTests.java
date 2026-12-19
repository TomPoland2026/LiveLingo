package pl.livelingo.mobile;
import java.util.*;
public class ConversationTests {
    static int checks;
    static void test(boolean ok,String name){if(!ok)throw new AssertionError(name);checks++;}
    public static void main(String[] args){
        ConversationPair p=ConversationPair.from("en,pl");
        test(p.destination("en").equals("pl"),"English to Polish");
        test(p.destination("pl").equals("en"),"Polish to English");
        test(p.destination("de")==null,"reject unconfigured language");
        test(p.direction("en").equals("EN → PL")&&p.direction("pl").equals("PL → EN"),"both headings");
        test(p.direction("").equals("EN ↔ PL"),"initial heading");
        test(ConversationPair.from("de,fr").destination("fr").equals("de"),"other pair");
        test(ConversationPair.from("pl,pl,bad").serialized().equals("en,pl"),"invalid duplicate fallback");
        test(ConversationPair.from("xx,uk,en,es").serialized().equals("uk,en"),"bounded pair");
        SpeechSequence en=SpeechSequence.both("Hello","en","Cześć","pl",true);
        SpeechSequence pl=SpeechSequence.both("Jak się masz?","pl","How are you?","en",true);
        test(en.language.equals("en")&&en.next.language.equals("pl"),"original EN followed by translation PL");
        test(pl.language.equals("pl")&&pl.next.language.equals("en"),"original PL followed by translation EN");
        SpeechSequence.Queue q=new SpeechSequence.Queue();
        q.offer(en);test(q.poll()==en,"first original");
        q.offer(pl);test(q.poll()==en.next,"new request cannot overwrite current translation");
        test(q.poll()==pl&&q.poll()==pl.next&&!q.hasNext(),"next pair both phases");
        q.offer(en);q.poll();q.offer(pl);q.removeAutomatic();test(!q.hasNext(),"turn off removes pending automatic reading");
        SpeechSequence manual=SpeechSequence.both("Tak","pl","Yes","en",false);
        q.offer(manual);q.poll();q.removeAutomatic();test(q.poll()==manual.next,"manual pair survives automatic off");
        q.offer(en);q.poll();q.clear();test(!q.hasNext(),"stop removes continuation");
        test(SpeechSequence.both("","en","Cześć","pl",true).language.equals("pl"),"missing original still reads translation");
        test(SpeechSequence.both("Hi","en","","pl",true)==null,"no translation not read as translated");
        test(SpeechSequence.both("Hello","en","Hello","en",true).next==null,"skip duplicate same-language reading");
        Session.conversation=true;Session.conversationPair=p;Session.detectedSource="pl";
        test(Session.directionDisplay().equals("PL → EN"),"live direction display");
        Session.detectedSource="en";test(Session.directionDisplay().equals("EN → PL"),"direction reverses");
        Session.detectionUncertain=true;test(Session.directionDisplay().startsWith("~ "), "uncertain direction");
        System.out.println("OK: "+checks+" conversation checks");
    }
}
