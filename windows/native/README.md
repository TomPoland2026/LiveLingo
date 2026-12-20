# LiveLingoAudio
A native helper that captures Windows process loopback while excluding the Python parent/selected PID and its descendants. No network, no permanent audio recording. The relay emits a short protocol header followed by stereo PCM at 44.1 kHz.
Compile on a Windows machine with VS 2022 and a Windows SDK containing audioclientactivationparams.h (build 20348 or newer):
```
cl /nologo /EHsc /std:c++17 /O2 /MT /D_WIN32_WINNT=0x0A00 /Fe:LiveLingoAudio.exe LiveLingoAudio.cpp mmdevapi.lib ole32.lib
```
Generated binary is included in the release ZIP, not checked into Git. The implementation uses standard Windows API documented at:
https://learn.microsoft.com/en-us/windows/win32/api/audioclientactivationparams/ne-audioclientactivationparams-process_loopback_mode
