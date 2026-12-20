package pl.livelingo.mobile;
public class SubtitleDocumentTests {
    static int checks=0;
    static String run(String text,String ext)throws Exception{return SubtitleDocument.translate(text,ext,t->"PL("+t+")",()->false,(i,n)->{});}
    static void check(boolean b,String message){if(!b)throw new AssertionError(message);checks++;}
    public static void main(String[] args)throws Exception{
        String s="1\r\n00:00:01,000 --> 00:00:03,000\r\n<i>Hello</i> world!\r\n\r\n2\r\n00:00:03,000 --> 00:00:05,000\r\nHello\r\n";
        check(run(s,"srt").equals(s.replace("Hello","PL(Hello)").replace("world!","PL(world!)")),"SRT metadata and tags");
        String v="WEBVTT\n\nNOTE skip\n00:01.000 --> 00:02.000\nDo not change\n\ncue-id\n00:01.000 --> 00:03.000 align:start\nHello\n";
        check(run(v,"vtt").equals(v.replace("Hello","PL(Hello)")),"VTT metadata and note");
        String a="[Script Info]\nTitle: Example\n[Events]\nFormat: Layer, Start, End, Style, Text\nDialogue: 0,0:00:01.00,0:00:02.00,Default,{\\i1}Hello, friend\\NBye\nDialogue: 0,0:00:02.00,0:00:03.00,Default,{\\p1}m 1 1 l 2 2\n";
        String translated=run(a,"ass");check(translated.contains("Default,{\\i1}PL(Hello, friend)\\NPL(Bye)"),"ASS dialogue and tags");check(translated.contains("{\\p1}m 1 1 l 2 2"),"ASS drawing");
        final int[] count={0};check(SubtitleDocument.translate("a\na\n","txt",t->{count[0]++;return "b";},()->false,(i,n)->{}).equals("b\nb\n")&&count[0]==1,"Cache");
        try{SubtitleDocument.translate("a","txt",t->"b",()->true,(i,n)->{});throw new AssertionError("Cancellation");}catch(InterruptedException e){checks++;}
        try{run("not subtitles","srt");throw new AssertionError("No cues");}catch(IllegalArgumentException e){checks++;}
        try{SubtitleDocument.translate("a","txt",t->"",()->false,(i,n)->{});throw new AssertionError("Empty result");}catch(IllegalStateException e){checks++;}
        System.out.println("SubtitleDocumentTests: "+checks+" checks passed");
    }
}
