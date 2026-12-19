package pl.livelingo.mobile;

import java.util.*;

/** Bidirectional routing: each detected speech language is translated to its partner. */
final class ConversationPair {
    final String first,second;
    private ConversationPair(String first,String second){this.first=first;this.second=second;}
    static ConversationPair from(String value){
        List<String> codes=new ArrayList<>();
        if(value!=null)for(String c:value.split(",")){
            if(Languages.speechIndex(c)>=0&&Languages.targetIndex(c)>=0&&!codes.contains(c))codes.add(c);
            if(codes.size()==2)break;
        }
        return codes.size()==2?new ConversationPair(codes.get(0),codes.get(1)):new ConversationPair("en","pl");
    }
    List<String> codes(){return Arrays.asList(first,second);}
    String destination(String detected){if(first.equals(detected))return second;if(second.equals(detected))return first;return null;}
    String serialized(){return first+","+second;}
    String label(){return Languages.label(first)+" ↔ "+Languages.label(second);}
    String display(){return first.toUpperCase(Locale.ROOT)+" ↔ "+second.toUpperCase(Locale.ROOT);}
    String direction(String detected){String dst=destination(detected);return dst==null?display():detected.toUpperCase(Locale.ROOT)+" → "+dst.toUpperCase(Locale.ROOT);}
}
