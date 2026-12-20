package pl.livelingo.mobile;

import com.google.mlkit.vision.text.TextRecognition;
import com.google.mlkit.vision.text.TextRecognizer;
import com.google.mlkit.vision.text.latin.TextRecognizerOptions;
import com.google.mlkit.vision.text.chinese.ChineseTextRecognizerOptions;
import com.google.mlkit.vision.text.japanese.JapaneseTextRecognizerOptions;
import com.google.mlkit.vision.text.korean.KoreanTextRecognizerOptions;
import com.google.mlkit.vision.text.devanagari.DevanagariTextRecognizerOptions;

/** All OCR recognizers are bundled in the APK; original Latin mode is default. */
final class OcrScripts {
    static final String[] LABELS={"Łaciński – PL, EN, ES, DE…","Chiński","Japoński","Koreański","Dewanagari"};
    static TextRecognizer create(int script) {
        switch(script){
            case 1:return TextRecognition.getClient(new ChineseTextRecognizerOptions.Builder().build());
            case 2:return TextRecognition.getClient(new JapaneseTextRecognizerOptions.Builder().build());
            case 3:return TextRecognition.getClient(new KoreanTextRecognizerOptions.Builder().build());
            case 4:return TextRecognition.getClient(new DevanagariTextRecognizerOptions.Builder().build());
            default:return TextRecognition.getClient(TextRecognizerOptions.DEFAULT_OPTIONS);
        }
    }
}
