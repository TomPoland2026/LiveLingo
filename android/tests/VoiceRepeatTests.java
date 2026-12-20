package pl.livelingo.mobile;

public class VoiceRepeatTests {
    private static void check(boolean ok,String name){if(!ok)throw new AssertionError(name);}
    private static VoiceRepeatFilter.Decision add(VoiceRepeatFilter f,String orig,String text,String src,String dst,long t,boolean echo){
        VoiceRepeatFilter.Decision d=f.check(orig,text,src,dst,t,echo);
        if(!d.text.isEmpty())f.accepted(d);return d;
    }
    private static VoiceRepeatFilter.Decision add(VoiceRepeatFilter f,String text,long t){return add(f,text,text,"en","pl",t,false);}
    public static void main(String[] args){
        VoiceRepeatFilter f=new VoiceRepeatFilter();
        check(!add(f,"Dziękuję za oglądanie!",0).text.isEmpty(),"first accepted");
        for(int i=1;i<=100;i++)check(add(f,"DZIĘKUJĘ ZA OGLĄDANIE.",i*2000L).reason.equals("repeat"),"unending loop "+i);
        check(f.skipped()==100,"count");
        check(!add(f,"Dziękuję za oglądanie!",241000).text.isEmpty(),"after pause");
        f.clear();check(!add(f,"Tak",0).text.isEmpty(),"common short");
        check(add(f,"TAK!",2000).text.isEmpty(),"short adjacent");
        check(!add(f,"Nie",4000).text.isEmpty(),"changed short");
        check(!add(f,"Tak",6000).text.isEmpty(),"short after another phrase");
        f.clear();
        check(!add(f,"Mam 20 złotych",1).text.isEmpty(),"number 20");
        check(!add(f,"Mam 21 złotych",2).text.isEmpty(),"number changed");
        check(!add(f,"Nie mam 21 złotych",3).text.isEmpty(),"negation changed");
        check(!add(f,"Mam 21 zlotych",4).text.isEmpty(),"accents preserved");
        f.clear();add(f,"The door is open","Drzwi są otwarte","en","pl",0,false);
        check(add(f,"Drzwi są otwarte","The door is open","pl","en",2000,true).reason.equals("echo"),"reverse loop");
        check(!add(f,"Drzwi są otwarte","The door is open","pl","en",3000,false).text.isEmpty(),"intentional reverse unblocked");
        f.clear();add(f,"One whole sentence",0);add(f,"Another long sentence",1000);
        for(int i=2;i<40;i++){check(add(f,i%2==0?"One whole sentence":"Another long sentence",i*1000L).text.isEmpty(),"alternating repeat");}
        check(VoiceRepeatFilter.collapseBlocks("Dziękuję za oglądanie. Dziękuję za oglądanie. Nowa informacja.").equals("Dziękuję za oglądanie. Nowa informacja."),"trim repeats and keep new words");
        check(VoiceRepeatFilter.collapseBlocks("Thank you. Thank you. Thank you.").equals("Thank you."),"short repeated block");
        check(VoiceRepeatFilter.collapseBlocks("Tak, tak.").equals("Tak, tak."),"natural emphasis");
        check(VoiceRepeatFilter.collapseBlocks("Mam 20 zł. Mam 21 zł.").equals("Mam 20 zł. Mam 21 zł."),"different numbers inside caption");
        f.clear();
        VoiceRepeatFilter.Decision d=f.check("Hi there","Witaj tutaj","en","pl",0,false);
        check(!d.text.isEmpty(),"not yet queued");
        check(!f.check("Hi there","Witaj tutaj","en","pl",1000,false).text.isEmpty(),"rejected queue does not count");
        f.accepted(d);check(f.check("Hi there","Witaj tutaj","en","pl",2000,false).text.isEmpty(),"queued duplicate");
        f.clear();
        for(int i=0;i<100;i++)add(f,"Informacja numer "+i,i);
        check(f.size()<=VoiceRepeatFilter.CAPACITY,"bounded storage");
        f.clear();check(!add(f,"Informacja numer 99",2).text.isEmpty(),"new session resets memory");
        SpeechSequence.Queue q=new SpeechSequence.Queue();
        f.clear();String original="Hello to you";String untranslated="Witajcie moi drodzy. Witajcie moi drodzy.";
        VoiceRepeatFilter.Decision a=f.check(original,untranslated,"en","pl",0,false);
        SpeechSequence group=SpeechSequence.conversation(original,"en",a.text,"pl",true,false);
        check(q.offer(group,true),"group queued");f.accepted(a);
        check(q.poll().text.equals(original)&&q.poll().text.equals("Witajcie moi drodzy."),"original then filtered translation");
        check(untranslated.equals("Witajcie moi drodzy. Witajcie moi drodzy."),"input unchanged");
        check(f.check(original,untranslated,"en","pl",1000,false).text.isEmpty(),"no second group");
        System.out.println("Voice repeat filter: 100-repeat loop, alternating loop, echo, new info, FIFO and reset OK");
    }
}
