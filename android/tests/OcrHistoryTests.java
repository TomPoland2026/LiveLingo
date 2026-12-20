package pl.livelingo.mobile;
public class OcrHistoryTests{
    private static void check(boolean b,String m){if(!b)throw new AssertionError(m);}
    public static void main(String[] args){
        OcrHistory h=new OcrHistory();h.reset();h.update(100,"Hello","Cześć");h.update(300,"Hello","Cześć");h.update(900,"Next","Następny");h.update(1600,"","");h.finish(2000);
        check(h.count()==2,"distinct cues, not duplicates");
        check(h.srt().contains("00:00:00,100 --> 00:00:00,900\nCześć"),"first cue timing");
        check(h.srt().contains("00:00:00,900 --> 00:00:01,600\nNastępny"),"second cue timing");
        h.update(2500,"Ignored","Ignored");check(h.count()==2,"ignore after stop");
        h.reset();h.update(0,"A,\"B\"","");h.finish(500);
        check(h.csv().contains("\"A,\"\"B\"\"\""),"CSV escaping");check(h.srt().contains("A,\"B\""),"original fallback");
        System.out.println("Torstein OCR history tests OK");
    }
}
