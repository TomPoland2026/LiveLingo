package pl.livelingo.mobile;
public class FastTimingTests {
    public static void main(String[] args){
        if(FastTiming.fromSelection(0)!=1500)throw new AssertionError("turbo");
        if(FastTiming.endAuto(true,1499,0,1499,1500))throw new AssertionError("too early");
        if(!FastTiming.endAuto(true,1500,0,1500,1500))throw new AssertionError("AUTO turbo cap");
        if(!FastTiming.endAuto(true,1000,0,650,1500))throw new AssertionError("350ms silence");
        if(FastTiming.endAuto(true,3499,0,3499,4000))throw new AssertionError("standard remains");
        if(FastTiming.endAuto(false,5000,0,0,1500))throw new AssertionError("no speech");
        System.out.println("Turbo timing tests passed");
    }
}
