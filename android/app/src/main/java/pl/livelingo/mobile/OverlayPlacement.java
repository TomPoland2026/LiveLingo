package pl.livelingo.mobile;

/** Constrain a draggable subtitle window to the visible display. */
final class OverlayPlacement {
    private OverlayPlacement(){}
    static int width(int screenWidth,int margin,int cap){return Math.max(1,Math.min(Math.max(1,cap),Math.max(1,screenWidth-2*Math.max(0,margin))));}
    static int clamp(int coordinate,int display,int size){return Math.max(0,Math.min(coordinate,Math.max(0,display-Math.max(0,size))));}
    static int initialY(int height,int windowHeight){return clamp(Math.round(height*.60f),height,windowHeight);}
}
