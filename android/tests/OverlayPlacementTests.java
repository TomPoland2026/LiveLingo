package pl.livelingo.mobile;
public class OverlayPlacementTests {
    public static void main(String[] args){
        check(OverlayPlacement.width(1080,18,1600)==1044,"phone width");
        check(OverlayPlacement.width(1600,20,600)==600,"tablet cap");
        check(OverlayPlacement.clamp(-500,1080,500)==0,"left bounds");
        check(OverlayPlacement.clamp(1200,1080,500)==580,"right bounds");
        check(OverlayPlacement.clamp(1800,1920,300)==1620,"bottom bounds");
        check(OverlayPlacement.clamp(50,108,500)==0,"oversize");
        check(OverlayPlacement.initialY(1920,180)<=1740,"initial location");
        check(OverlayPlacement.initialY(400,350)==50,"small screen initial location");
        System.out.println("OK: 8 overlay placement checks");
    }
    static void check(boolean b,String m){if(!b)throw new AssertionError(m);}
}
