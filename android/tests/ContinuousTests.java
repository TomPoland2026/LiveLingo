package pl.livelingo.mobile;

public class ContinuousTests {
    static void check(boolean ok,String name){if(!ok)throw new AssertionError(name);}
    public static void main(String[] args)throws Exception{
        ContinuousBuffer b=new ContinuousBuffer(2);
        b.offer(new short[]{1});b.offer(new short[]{2});b.offer(new short[]{3});
        check(b.dropped()==1,"bounded independent audio capture");
        check(b.poll(1)[0]==2&&b.poll(1)[0]==3&&b.poll(1)==null,"FIFO audio");
        for(boolean playback:new boolean[]{false,true})for(boolean headphones:new boolean[]{false,true}){
            check(!ContinuousBuffer.guard(true,playback,headphones,true),"continuous never pauses due to voice");
            check(ContinuousBuffer.voiceAllowed(playback,headphones)==(playback||headphones),"echo policy");
        }
        check(ContinuousBuffer.guard(false,false,false,true),"classic guard preserved");
        check(ContinuousBuffer.translationCapacity(true)>ContinuousBuffer.translationCapacity(false),"larger queue");
        SpeechSequence.Queue q=new SpeechSequence.Queue();
        SpeechSequence a=SpeechSequence.both("First","en","Pierwszy","pl",true);
        SpeechSequence c=new SpeechSequence("Drugi","pl",true),d=new SpeechSequence("Third","en",true);
        check(q.offer(a,true)&&q.offer(c,true)&&q.offer(d,true),"ordered offers");
        check(q.poll()==a&&q.poll()==a.next&&q.poll()==c&&q.poll()==d&&!q.hasNext(),"bilingual sequence remains intact");
        for(int i=0;i<24;i++)check(q.offer(c,true),"queue capacity");
        check(!q.offer(d,true),"overload explicit");
        q.removeAutomatic();check(!q.hasNext(),"automatic off clears queue");
        q.offer(a);q.offer(d);check(q.poll()==d,"classic replacement");
        q.clear();check(!q.hasNext(),"stop");
        System.out.println("Continuous buffer and voice FIFO tests passed");
    }
}
