package pl.livelingo.mobile;

import java.io.*;

/** Portable WAV decoding and real PCM gain; the final soft limiter prevents integer clipping. */
final class VoiceWave {
    final int rate,channels;
    final short[] samples;
    final double voicedRms;
    private VoiceWave(int rate,int channels,short[] samples){
        this.rate=rate;this.channels=channels;this.samples=samples;
        double power=0;int audible=0;
        for(short sample:samples){double x=sample/32768.0;if(Math.abs(x)>=0.015){power+=x*x;audible++;}}
        voicedRms=audible==0?0:Math.sqrt(power/audible);
    }
    static VoiceWave read(File file)throws IOException{
        long bytes=file.length();
        if(bytes<44||bytes>32L*1024*1024)throw new IOException("Nieprawidłowy rozmiar WAV");
        byte[] all=new byte[(int)bytes];
        try(DataInputStream in=new DataInputStream(new BufferedInputStream(new FileInputStream(file)))){in.readFully(all);}
        return decode(all);
    }
    private static boolean tag(byte[] b,int at,String t){
        if(at<0||at+t.length()>b.length)return false;
        for(int i=0;i<t.length();i++)if(b[at+i]!=(byte)t.charAt(i))return false;return true;
    }
    private static int u16(byte[] b,int at){return (b[at]&255)|((b[at+1]&255)<<8);}
    private static long u32(byte[] b,int at){return (long)u16(b,at)|((long)u16(b,at+2)<<16);}
    static VoiceWave decode(byte[] b)throws IOException{
        if(b.length<44||!tag(b,0,"RIFF")||!tag(b,8,"WAVE"))throw new IOException("Silnik TTS nie zwrócił pliku WAV");
        int format=0,channels=0,rate=0,bits=0,align=0,data=-1,count=0;
        for(int pos=12;pos<=b.length-8;){
            long length=u32(b,pos+4);int start=pos+8;
            if(length>b.length-start)throw new IOException("Uszkodzony plik WAV");
            if(tag(b,pos,"fmt ")){
                if(length<16)throw new IOException("Brak formatu WAV");
                format=u16(b,start);channels=u16(b,start+2);rate=(int)u32(b,start+4);align=u16(b,start+12);bits=u16(b,start+14);
                if(format==0xfffe&&length>=40)format=u16(b,start+24);
            }else if(tag(b,pos,"data")&&data<0){data=start;count=(int)length;}
            long next=start+length+(length&1);if(next>b.length)break;pos=(int)next;
        }
        int width=bits/8;
        if(data<0||count<=0||channels<1||channels>2||rate<8000||rate>96000||align!=channels*width||align<=0||
            !((format==1&&(bits==8||bits==16||bits==24||bits==32))||(format==3&&bits==32)))throw new IOException("Nieobsługiwany format głosu WAV");
        int frames=count/align;short[] pcm=new short[frames*channels];
        int p=data;
        for(int i=0;i<pcm.length;i++,p+=width){
            if(format==3){float v=Float.intBitsToFloat((int)u32(b,p));pcm[i]=Float.isFinite(v)?(short)Math.round(Math.max(-1f,Math.min(32767f/32768f,v))*32768f):0;}
            else if(bits==8)pcm[i]=(short)(((b[p]&255)-128)<<8);
            else if(bits==16)pcm[i]=(short)u16(b,p);
            else if(bits==24)pcm[i]=(short)(((b[p+1]&255)|(b[p+2]<<8)));
            else pcm[i]=(short)(u32(b,p)>>>16);
        }
        if(pcm.length==0)throw new IOException("Pusty głos WAV");
        return new VoiceWave(rate,channels,pcm);
    }
    static float clampVolume(float volume){return Float.isFinite(volume)?Math.max(0f,Math.min(3f,volume)):1.5f;}
    /** Quiet recordings receive extra leveling in boost mode, capped at 2x beyond the chosen factor. */
    static double gain(float volume,double voicedRms){
        double v=clampVolume(volume);
        if(v<=1||voicedRms<=0)return v;
        double assist=Math.max(1,Math.min(2,0.12/voicedRms));
        return v*(1+(assist-1)*(v-1)/2);
    }
    static short amplify(short sample,double factor){
        if(factor<=0)return 0;
        if(factor==1)return sample;
        double x=sample/32768.0*factor;
        if(factor>1){double mag=Math.abs(x);if(mag>0.75)mag=0.75+0.245*(1-Math.exp(-(mag-0.75)/0.245));x=Math.copySign(mag,x);}
        return (short)Math.round(Math.max(-32768,Math.min(32767,x*32768)));
    }
    void amplify(int offset,short[] dst,int count,float level){
        double factor=gain(level,voicedRms);
        for(int i=0;i<count;i++)dst[i]=amplify(samples[offset+i],factor);
    }
}
