package pl.livelingo.mobile;

import java.util.*;
import java.util.regex.*;

/** Keeps all subtitle metadata, timestamp lines, line breaks, and formatting tags. */
final class SubtitleDocument {
    interface Translate { String apply(String text) throws Exception; }
    interface Progress { void update(int done,int total); }
    interface Cancel { boolean cancelled(); }
    private static final Pattern TIME=Pattern.compile("^\\s*(?:\\d{1,3}:)?\\d{2}:\\d{2}[,.]\\d{3}\\s+-->\\s+(?:\\d{1,3}:)?\\d{2}:\\d{2}[,.]\\d{3}(?:\\s.*)?$");
    private static final Pattern TAG=Pattern.compile("<[^>\\r\\n]+>|\\{[^}\\r\\n]+\\}|\\\\[Nnh]|&(?:#\\d+|#x[0-9a-fA-F]+|[a-zA-Z]+);");
    private static final Pattern LINES=Pattern.compile("([^\\r\\n]*)(\\r\\n|\\r|\\n|$)");
    private static final Pattern DRAW=Pattern.compile("\\{[^}]*\\\\p[1-9]");
    private static final class Line {String text,end;Line(String t,String e){text=t;end=e;}}
    private static final class Job {int index;String prefix,value;Job(int i,String p,String v){index=i;prefix=p;value=v;}}
    static boolean supported(String ext){return Arrays.asList("srt","vtt","ass","ssa","txt").contains(ext);}
    static String translate(String input,String ext,Translate fn,Cancel cancel,Progress progress)throws Exception{
        ext=ext.toLowerCase(Locale.ROOT).replaceFirst("^\\.","");if(!supported(ext))throw new IllegalArgumentException("Nieobsługiwany format.");
        String bom=input.startsWith("\ufeff")?"\ufeff":"";input=input.substring(bom.length());
        List<Line> lines=new ArrayList<>();Matcher m=LINES.matcher(input);while(m.find()){if(m.start()==m.end())break;lines.add(new Line(m.group(1),m.group(2)));}
        List<Job> jobs=new ArrayList<>();boolean cue=false,events=false,skipBlock=false;String[] fields=null;
        for(int i=0;i<lines.size();i++){String s=lines.get(i).text,lower=s.toLowerCase(Locale.ROOT);
            if(ext.equals("srt")||ext.equals("vtt")){
                if(s.trim().isEmpty()){cue=false;skipBlock=false;}else if(ext.equals("vtt")&&!cue&&(s.equals("NOTE")||s.startsWith("NOTE ")||s.equals("STYLE")||s.equals("REGION")))skipBlock=true;else if(skipBlock)continue;else if(TIME.matcher(s).matches())cue=true;else if(cue)jobs.add(new Job(i,"",s));
            }else if(ext.equals("ass")||ext.equals("ssa")){
                if(s.trim().startsWith("[")){events=lower.trim().equals("[events]");fields=null;}
                if(!events)continue;
                if(lower.startsWith("format:"))fields=lower.substring(s.indexOf(':')+1).trim().split("\\s*,\\s*");
                else if(lower.startsWith("dialogue:")){
                    if(fields==null||!fields[fields.length-1].trim().equals("text"))throw new IllegalArgumentException("ASS/SSA wymaga pola Text na końcu Events/Format.");
                    String[] parts=s.substring(s.indexOf(':')+1).split(",",fields.length);
                    if(parts.length!=fields.length)throw new IllegalArgumentException("Niekompletny wiersz Dialogue.");
                    String value=parts[parts.length-1];if(DRAW.matcher(value).find())continue;jobs.add(new Job(i,s.substring(0,s.length()-value.length()),value));
                }
            }else if(!s.trim().isEmpty())jobs.add(new Job(i,"",s));
        }
        if(jobs.isEmpty())throw new IllegalArgumentException("Brak tekstu napisów.");
        Map<String,String> cache=new HashMap<>();
        int done=0;for(Job j:jobs){if(cancel.cancelled())throw new InterruptedException("Anulowano");Matcher tags=TAG.matcher(j.value);StringBuilder out=new StringBuilder();int last=0;
            while(tags.find()){append(out,j.value.substring(last,tags.start()),fn,cancel,cache);out.append(tags.group());last=tags.end();}append(out,j.value.substring(last),fn,cancel,cache);lines.get(j.index).text=j.prefix+out;progress.update(++done,jobs.size());}
        StringBuilder result=new StringBuilder(bom);for(Line l:lines)result.append(l.text).append(l.end);return result.toString();
    }
    private static void append(StringBuilder out,String s,Translate fn,Cancel cancel,Map<String,String> cache)throws Exception{
        int a=0,b=s.length();while(a<b&&Character.isWhitespace(s.charAt(a)))a++;while(b>a&&Character.isWhitespace(s.charAt(b-1)))b--;if(a==b){out.append(s);return;}String value=s.substring(a,b);
        if(cancel.cancelled())throw new InterruptedException("Anulowano");String translated=cache.get(value);if(translated==null){translated=fn.apply(value);if(translated==null||translated.trim().isEmpty())throw new IllegalStateException("Puste tłumaczenie.");translated=translated.replaceAll("[\\r\\n]+"," ").trim();cache.put(value,translated);}out.append(s,0,a).append(translated).append(s,b,s.length());
    }
}
