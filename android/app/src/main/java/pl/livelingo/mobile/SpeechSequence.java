package pl.livelingo.mobile;

/** One or two phrases in a single indivisible reading request. */
final class SpeechSequence {
    final String text,language;
    final boolean automatic,conversation;
    final SpeechSequence next;
    SpeechSequence(String t,String l,boolean a){this(t,l,a,false,null);}
    private SpeechSequence(String t,String l,boolean a,boolean conv,SpeechSequence next){
        text=t;language=l;automatic=a;conversation=conv;this.next=next;
    }
    static SpeechSequence both(String original,String source,String translation,String target,boolean automatic){
        return conversation(original,source,translation,target,automatic,false);
    }
    /** In translation-only mode never insert the spoken source into the TTS queue. */
    static SpeechSequence conversation(String original,String source,String translation,String target,boolean automatic,boolean translationOnly){
        if(!valid(translation,target))return null;
        SpeechSequence translated=new SpeechSequence(translation,target,automatic,true,null);
        if(translationOnly||!valid(original,source)||source.equals(target)&&original.equals(translation))return translated;
        return new SpeechSequence(original,source,automatic,true,translated);
    }
    static boolean valid(String text,String language){return text!=null&&!text.trim().isEmpty()&&language!=null&&!language.isEmpty();}
    SpeechSequence withText(String value){return new SpeechSequence(value,language,automatic,conversation,next);}
    /** Preserve the second half of a reading group even when a newer group arrives. */
    static final class Queue {
        private SpeechSequence waiting,continuation;
        void offer(SpeechSequence item){waiting=item;}
        SpeechSequence poll(){SpeechSequence p=continuation!=null?continuation:waiting;if(continuation==null)waiting=null;continuation=p==null?null:p.next;return p;}
        boolean hasNext(){return waiting!=null||continuation!=null;}
        void clear(){waiting=continuation=null;}
        void removeAutomatic(){if(waiting!=null&&waiting.automatic)waiting=null;if(continuation!=null&&continuation.automatic)continuation=null;}
    }
}
