package pl.livelingo.mobile;

import java.io.*;
import java.util.Arrays;

public class VoiceWaveTests {
    static int checks;
    static void check(boolean yes,String message){if(!yes)throw new AssertionError(message);checks++;}
    static void tag(ByteArrayOutputStream o,String s)throws Exception{o.write(s.getBytes("US-ASCII"));}
    static void le(ByteArrayOutputStream o,long n,int bytes){for(int i=0;i<bytes;i++)o.write((int)(n>>(8*i))&255);}
    static byte[] wav(int format,int bits,int rate,int channels,byte[] data,boolean junk)throws Exception{
        ByteArrayOutputStream o=new ByteArrayOutputStream();
        tag(o,"RIFF");le(o,36+data.length+(data.length%2)+(junk?12:0),4);tag(o,"WAVE");
        if(junk){tag(o,"JUNK");le(o,3,4);o.write(new byte[]{1,2,3,0});}
        tag(o,"fmt ");le(o,16,4);le(o,format,2);le(o,channels,2);le(o,rate,4);le(o,rate*channels*bits/8,4);le(o,channels*bits/8,2);le(o,bits,2);
        tag(o,"data");le(o,data.length,4);o.write(data);if(data.length%2==1)o.write(0);return o.toByteArray();
    }
    static double rms(short[] a){double sum=0;for(short v:a)sum+=((double)v)*v;return Math.sqrt(sum/a.length);}
    public static void main(String[] args)throws Exception{
        ByteArrayOutputStream o=new ByteArrayOutputStream();short[] original=new short[16000];
        for(int i=0;i<original.length;i++){original[i]=(short)(2500*Math.sin(i*2*Math.PI*440/16000));le(o,original[i],2);}
        byte[] source=wav(1,16,16000,1,o.toByteArray(),true);
        VoiceWave w=VoiceWave.decode(source);
        check(w.rate==16000&&w.channels==1,"WAV sample rate and channels");
        check(Arrays.equals(w.samples,original),"16-bit PCM unchanged including odd padding chunk");
        short[] atten=new short[w.samples.length],normal=new short[w.samples.length],boost=new short[w.samples.length],mute=new short[w.samples.length],med=new short[w.samples.length];
        w.amplify(0,atten,atten.length,.5f);w.amplify(0,normal,normal.length,1);w.amplify(0,boost,boost.length,3);w.amplify(0,mute,mute.length,0);w.amplify(0,med,med.length,1.5f);
        check(Arrays.equals(normal,original),"100% unity");check(rms(mute)==0,"mute");check(Math.abs(rms(atten)/rms(normal)-.5)<.001,"50% gain");
        check(rms(med)>1.5*rms(normal)&&rms(boost)>2.9*rms(normal),"real gain on quiet waveform");
        check(rms(boost)>rms(med),"increase above 150%");
        check(Math.abs(VoiceWave.amplify((short)32767,6))<32767&&VoiceWave.amplify((short)-32768,6)>-32768,"soft limiter prevents clipping");
        check(VoiceWave.amplify((short)0,6)==0,"silence preserved");
        check(VoiceWave.clampVolume(9)==3&&VoiceWave.clampVolume(-1)==0,"gain bounds");
        VoiceWave u8=VoiceWave.decode(wav(1,8,22050,1,new byte[]{0,(byte)128,(byte)255},false));
        check(u8.samples[0]==-32768&&u8.samples[1]==0&&u8.samples[2]==32512,"8-bit decode");
        o.reset();le(o,Float.floatToIntBits(.5f),4);le(o,Float.floatToIntBits(-.25f),4);
        VoiceWave f32=VoiceWave.decode(wav(3,32,24000,2,o.toByteArray(),false));
        check(f32.channels==2&&f32.samples[0]==16384&&f32.samples[1]==-8192,"float stereo decode");
        try{VoiceWave.decode(Arrays.copyOf(source,source.length-10));throw new AssertionError("truncation accepted");}catch(IOException expected){checks++;}
        System.out.printf("OK: %d checks; quiet RMS %.1f -> 150%% %.1f -> 300%% %.1f%n",checks,rms(normal),rms(med),rms(boost));
    }
}
