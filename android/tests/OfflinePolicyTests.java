package pl.livelingo.mobile;
import java.util.*;
public class OfflinePolicyTests {
    public static void main(String[] args){
        if(!OfflinePolicy.missing("en","pl",Set.of()).equals(Set.of("pl")))throw new AssertionError("missing PL");
        if(!OfflinePolicy.missing("pl","en",Set.of("pl")).isEmpty())throw new AssertionError("reverse");
        if(!OfflinePolicy.missing("pl","de",Set.of("pl")).equals(Set.of("de")))throw new AssertionError("two packs");
        if(!OfflinePolicy.missing("pl","pl",Set.of()).isEmpty())throw new AssertionError("identity");
        if(OfflinePolicy.mayDownload(true,false)||!OfflinePolicy.mayDownload(true,true)||!OfflinePolicy.mayDownload(false,false))throw new AssertionError("strict download policy");
        System.out.println("Offline policy tests passed");
    }
}
