package pl.livelingo.mobile;

final class Languages {
    static final class Speech {
        final String label, code, model;
        Speech(String label,String code,String model){this.label=label;this.code=code;this.model=model;}
        public String toString(){return label;}
    }
    static final Speech[] SPEECH = {
        new Speech("Angielski", "en", "vosk-model-small-en-us-0.15"),
        new Speech("Polski", "pl", "vosk-model-small-pl-0.22"),
        new Speech("Niemiecki", "de", "vosk-model-small-de-0.15"),
        new Speech("Hiszpański", "es", "vosk-model-small-es-0.42"),
        new Speech("Francuski", "fr", "vosk-model-small-fr-0.22"),
        new Speech("Włoski", "it", "vosk-model-small-it-0.22"),
        new Speech("Ukraiński", "uk", "vosk-model-small-uk-v3-nano"),
        new Speech("Rosyjski", "ru", "vosk-model-small-ru-0.22"),
        new Speech("Portugalski", "pt", "vosk-model-small-pt-0.3"),
        new Speech("Czeski", "cs", "vosk-model-small-cs-0.4-rhasspy"),
        new Speech("Japoński", "ja", "vosk-model-small-ja-0.22"),
        new Speech("Chiński", "zh", "vosk-model-small-cn-0.22"),
        new Speech("Hindi", "hi", "vosk-model-small-hi-0.22"),
        new Speech("Holenderski", "nl", "vosk-model-small-nl-0.22"),
        new Speech("Turecki", "tr", "vosk-model-small-tr-0.3")
    };
    static final String[] TARGET_LABELS = {"Polski","Angielski","Niemiecki","Hiszpański","Francuski","Włoski","Ukraiński","Rosyjski","Portugalski","Czeski","Słowacki","Holenderski","Szwedzki","Norweski","Duński","Fiński","Rumuński","Węgierski","Turecki","Grecki","Japoński","Koreański","Chiński","Arabski","Hindi","Indonezyjski","Wietnamski","Tajski","Hebrajski","Bułgarski","Chorwacki","Litewski","Łotewski","Estoński","Perski","Kataloński","Filipiński"};
    static final String[] TARGET_CODES = {"pl","en","de","es","fr","it","uk","ru","pt","cs","sk","nl","sv","no","da","fi","ro","hu","tr","el","ja","ko","zh","ar","hi","id","vi","th","he","bg","hr","lt","lv","et","fa","ca","tl"};
    static int speechIndex(String code){for(int i=0;i<SPEECH.length;i++)if(SPEECH[i].code.equals(code))return i;return -1;}
    static int targetIndex(String code){for(int i=0;i<TARGET_CODES.length;i++)if(TARGET_CODES[i].equals(code))return i;return -1;}
    static String label(String code){int i=targetIndex(code);return i>=0?TARGET_LABELS[i]:code;}
    static boolean validPair(String source,String target){return speechIndex(source)>=0&&targetIndex(target)>=0;}
    static boolean canSwap(String source,String target){return speechIndex(target)>=0&&targetIndex(source)>=0;}
    static Speech byCode(String code){for(Speech s:SPEECH) if(s.code.equals(code))return s;return SPEECH[0];}
}
