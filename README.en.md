# LiveLingo — live speech translation and captions

A speech translator for Android and Windows, with phrase-by-phrase subtitles, automatic language detection and text-to-speech.

## UI refresh 1.7 / 1.1
- Android: [1.7 release](https://github.com/TomPoland2026/LiveLingo/releases/tag/v1.7-android) and [source](downloads/LiveLingo_Mobile_1.7_Android_Studio.zip). Separate application ID and test signing, installed alongside 1.6: download models and grant permissions again.
- Windows: [1.1 ZIP](downloads/LiveLingo_Windows_1.1.zip) with clearer tabs.

## Features
- Bidirectional conversation translation between selected languages.
- Automatic language detection and manual language selection.
- Translation-only speech output or both language versions, adjustable volume and speech rate.
- Floating subtitle window, subtitle history and SRT/TXT export.
- Android: local Vosk ASR and ML Kit translation models, microphone or permitted app playback capture, overlay/PiP. Windows: local Faster-Whisper ASR, microphone or WASAPI loopback, online text translation.

## Installation
- Android 10+ (API 29): download the [original signed APK](https://github.com/TomPoland2026/LiveLingo/releases/download/v1.6-android/LiveLingo_Mobile_1.6.apk) from Releases or the [Android Studio ZIP](downloads/LiveLingo_Mobile_1.6_Android_Studio.zip). To build from source, open [android/](android/) in Android Studio using JDK 17 and SDK 35, then build with the Gradle wrapper. Download speech/translation models, choose a pair and grant the necessary permissions. Self-signed builds might not update a previous installation.
- Windows 10/11 x64: download [LiveLingo_Windows_1.1.zip](downloads/LiveLingo_Windows_1.1.zip), extract everything and start `START.bat`. Python 3.12/dependencies and local ASR models may be downloaded on first run. Internet is required for translation on Windows.
- Polish guides: [Android](android/README_PL.md) and [Windows](windows/PRZECZYTAJ_PL.txt).

## Privacy and known limitations
Recognition is local on both platforms. Android translation runs locally after model installation. On Windows only transcribed text is sent to public translation services; audio is not sent by the app. Speech translation is phrase-based; latency and accuracy depend on audio quality, models and hardware. Not all protected app audio can be captured. TTS can pause capture to prevent feedback. Use PiP if permitted overlay is unavailable on Android. Android 1.6 is a debug-signed test build; Windows 1.0 is a source-based launcher, not a standalone EXE. Automated logic tests passed in the original environment; full physical device validation remains pending.

Source available to review; no license for the original code has been selected yet. Dependencies and language models retain their own terms. Report issues [here](https://github.com/TomPoland2026/LiveLingo/issues).
