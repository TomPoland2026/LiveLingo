package pl.livelingo.mobile;

import java.text.Normalizer;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** Session-scoped automatic voice filter. Never changes captions or history. */
final class VoiceRepeatFilter {
    static final long SHORT_WINDOW=10000,LONG_WINDOW=30000,ECHO_WINDOW=20000;
    static final int CAPACITY=64;
    private static final Pattern WORD=Pattern.compile("[\\p{L}\\p{N}\\p{M}]+(?:[’'\\-][\\p{L}\\p{N}\\p{M}]+)*");
    private static String key(String word){return Normalizer.normalize(word,Normalizer.Form.NFC).toLowerCase(Locale.ROOT);}
    static List<String> tokens(String text){
        List<String> words=new ArrayList<>();Matcher m=WORD.matcher(text==null?"":text);
        while(m.find())words.add(key(m.group()));return words;
    }
    static String collapseBlocks(String input){
        String text=input==null?"":input;
        ArrayList<String> words=new ArrayList<>();ArrayList<Integer> starts=new ArrayList<>();
        Matcher m=WORD.matcher(text);while(m.find()){words.add(key(m.group()));starts.add(m.start());}
        int n=words.size(),i=0,pos=0;
        StringBuilder out=new StringBuilder(text.length());
        while(i<n){
            int foundWidth=0,foundRepeats=0;
            for(int width=1;width<=Math.min(48,(n-i)/2);width++){
                int repeats=1;
                while(i+(repeats+1)*width<=n&&sameBlock(words,i,i+repeats*width,width))repeats++;
                int minimum=width==1?4:width==2?3:2;
                if(repeats>=minimum){foundWidth=width;foundRepeats=repeats;break;}
            }
            if(foundWidth==0){i++;continue;}
            int start=starts.get(i+foundWidth),end=i+foundWidth*foundRepeats;
            out.append(text,pos,start);pos=end<n?starts.get(end):text.length();i=end;
        }
        return out.append(text,pos,text.length()).toString().trim();
    }
    private static boolean sameBlock(List<String> words,int a,int b,int width){
        for(int i=0;i<width;i++)if(!words.get(a+i).equals(words.get(b+i)))return false;return true;
    }
    private static final class Entry {
        final List<String> original,spoken;final String source,target;long seen;
        Entry(List<String> o,List<String> t,String s,String d,long stamp){original=o;spoken=t;source=s;target=d;seen=stamp;}
    }
    static final class Decision {
        final String text,reason;final boolean trimmed;private final Entry entry;
        Decision(String t,Entry e,String r,boolean trim){text=t;entry=e;reason=r;trimmed=trim;}
    }
    private final ArrayList<Entry> history=new ArrayList<>();
    private Entry last;private long lastTime;
    private int skipped;
    void clear(){history.clear();last=null;lastTime=0;skipped=0;}
    int skipped(){return skipped;}
    int size(){return history.size();}
    Decision check(String original,String translated,String source,String target,long stamp,boolean detectEcho){
        long now=Math.max(lastTime,stamp);lastTime=now;
        source=source==null?"":source;target=target==null?"":target;
        history.removeIf(e->now-e.seen>LONG_WINDOW);if(last!=null&&!history.contains(last))last=null;
        String cleaned=collapseBlocks(translated);
        List<String> spoke=tokens(cleaned),orig=tokens(collapseBlocks(original));
        boolean trimmed=!cleaned.equals(translated==null?"":translated.trim());
        if(spoke.isEmpty())return new Decision("",null,"empty",trimmed);
        Entry entry=new Entry(orig,spoke,source,target,now);
        for(int i=history.size()-1;i>=0;i--){
            Entry old=history.get(i);long age=now-old.seen;
            boolean same=old.source.equals(source)&&old.target.equals(target)&&old.spoken.equals(spoke);
            boolean repeated=same&&(spoke.size()>=3?age<=LONG_WINDOW:old==last&&age<=SHORT_WINDOW);
            boolean echo=detectEcho&&age<=ECHO_WINDOW&&old.source.equals(target)&&old.target.equals(source)
                    &&orig.size()>=3&&spoke.size()>=3&&old.spoken.equals(orig)&&old.original.equals(spoke);
            if(repeated||echo){old.seen=now;last=old;skipped++;return new Decision("",null,echo?"echo":"repeat",trimmed);}
        }
        return new Decision(cleaned,entry,"",trimmed);
    }
    void accepted(Decision decision){
        if(decision.entry==null)return;history.add(decision.entry);
        while(history.size()>CAPACITY)history.remove(0);last=decision.entry;
    }
}
