// Windows 11 process-loopback PCM relay. Output: LLPCM1 newline, then 44.1 kHz stereo s16le.
// Uses the documented AUDIOCLIENT_ACTIVATION_TYPE_PROCESS_LOOPBACK API.
// No network or audio file recording.
#define NOMINMAX
#include <windows.h>
#include <mmdeviceapi.h>
#include <audioclient.h>
#include <audioclientactivationparams.h>
#include <wrl.h>
#include <wrl/implements.h>
#include <cstdio>
#include <cstdlib>
#include <cwchar>
#include <vector>
#include <cstring>
#include <cstdint>
using Microsoft::WRL::ComPtr;
using Microsoft::WRL::RuntimeClass;
using Microsoft::WRL::RuntimeClassFlags;
using Microsoft::WRL::ClassicCom;
using Microsoft::WRL::FtmBase;

struct Event {
    HANDLE value;
    explicit Event(BOOL manual=FALSE):value(CreateEventW(nullptr,manual,FALSE,nullptr)){}
    ~Event(){if(value)CloseHandle(value);}
    Event(const Event&)=delete; Event& operator=(const Event&)=delete;
};
class Completion final: public RuntimeClass<RuntimeClassFlags<ClassicCom>, FtmBase, IActivateAudioInterfaceCompletionHandler> {
public:
    Event finished{TRUE};
    HRESULT result=E_FAIL;
    ComPtr<IAudioClient> client;
    STDMETHODIMP ActivateCompleted(IActivateAudioInterfaceAsyncOperation* operation) override {
        HRESULT activated=E_FAIL;
        ComPtr<IUnknown> obj;
        result=operation->GetActivateResult(&activated,obj.GetAddressOf());
        if(SUCCEEDED(result))result=activated;
        if(SUCCEEDED(result))result=obj.As(&client);
        SetEvent(finished.value);
        return S_OK;
    }
};
static bool write_all(HANDLE pipe,const void* bytes,DWORD length){
    auto p=static_cast<const unsigned char*>(bytes);
    while(length){DWORD n=0;if(!WriteFile(pipe,p,length,&n,nullptr)||!n)return false;p+=n;length-=n;}
    return true;
}
static int fail(const char* stage,HRESULT hr){
    std::fprintf(stderr,"%s: 0x%08lX\n",stage,static_cast<unsigned long>(hr));
    return 2;
}
static int capture(DWORD pid){
    auto completion=Microsoft::WRL::Make<Completion>();
    if(!completion||!completion->finished.value)return fail("Create completion",E_OUTOFMEMORY);
    AUDIOCLIENT_ACTIVATION_PARAMS settings{};
    settings.ActivationType=AUDIOCLIENT_ACTIVATION_TYPE_PROCESS_LOOPBACK;
    settings.ProcessLoopbackParams.TargetProcessId=pid;
    settings.ProcessLoopbackParams.ProcessLoopbackMode=PROCESS_LOOPBACK_MODE_EXCLUDE_TARGET_PROCESS_TREE;
    PROPVARIANT activation{};
    activation.vt=VT_BLOB;
    activation.blob.cbSize=sizeof(settings);
    activation.blob.pBlobData=reinterpret_cast<BYTE*>(&settings);
    ComPtr<IActivateAudioInterfaceAsyncOperation> operation;
    HRESULT hr=ActivateAudioInterfaceAsync(VIRTUAL_AUDIO_DEVICE_PROCESS_LOOPBACK,__uuidof(IAudioClient),&activation,completion.Get(),operation.GetAddressOf());
    if(FAILED(hr))return fail("Activate process loopback (Windows 11 required)",hr);
    if(WaitForSingleObject(completion->finished.value,10000)!=WAIT_OBJECT_0)return fail("Audio activation timeout",HRESULT_FROM_WIN32(ERROR_TIMEOUT));
    if(FAILED(completion->result))return fail("Process loopback activation",completion->result);
    auto client=completion->client;
    WAVEFORMATEX format{};
    format.wFormatTag=WAVE_FORMAT_PCM;format.nChannels=2;format.nSamplesPerSec=44100;format.wBitsPerSample=16;
    format.nBlockAlign=4;format.nAvgBytesPerSec=176400;
    hr=client->Initialize(AUDCLNT_SHAREMODE_SHARED,AUDCLNT_STREAMFLAGS_LOOPBACK|AUDCLNT_STREAMFLAGS_EVENTCALLBACK|AUDCLNT_STREAMFLAGS_AUTOCONVERTPCM,0,0,&format,nullptr);
    if(FAILED(hr))return fail("Initialize audio",hr);
    ComPtr<IAudioCaptureClient> input;
    hr=client->GetService(IID_PPV_ARGS(input.GetAddressOf()));
    if(FAILED(hr))return fail("Get capture client",hr);
    Event ready;
    if(!ready.value)return fail("Create audio event",HRESULT_FROM_WIN32(GetLastError()));
    hr=client->SetEventHandle(ready.value);
    if(FAILED(hr))return fail("Set audio event",hr);
    hr=client->Start();
    if(FAILED(hr))return fail("Start audio",hr);
    HANDLE out=GetStdHandle(STD_OUTPUT_HANDLE);
    if(!out||out==INVALID_HANDLE_VALUE){client->Stop();return fail("Invalid stdout",E_HANDLE);}
    const char header[]="LLPCM1\n";
    if(!write_all(out,header,sizeof(header)-1)){client->Stop();return 0;}
    std::vector<BYTE> silence;
    bool alive=true;
    while(alive){
        DWORD wait=WaitForSingleObject(ready.value,100);
        if(wait!=WAIT_OBJECT_0&&wait!=WAIT_TIMEOUT){hr=HRESULT_FROM_WIN32(GetLastError());break;}
        UINT32 frames=0;
        hr=input->GetNextPacketSize(&frames);
        if(FAILED(hr))break;
        // A timeout with no packet can happen with no active source. Advance
        // segmentation through silence so the last spoken phrase can finish.
        if(wait==WAIT_TIMEOUT&&frames==0){
            silence.assign(4410*format.nBlockAlign,0);
            alive=write_all(out,silence.data(),static_cast<DWORD>(silence.size()));
        }
        while(alive&&frames){
            BYTE* audio=nullptr;DWORD flags=0;UINT32 received=0;
            hr=input->GetBuffer(&audio,&received,&flags,nullptr,nullptr);
            if(FAILED(hr))break;
            const DWORD size=received*format.nBlockAlign;
            const void* data=audio;
            if((flags&AUDCLNT_BUFFERFLAGS_SILENT)||!audio){silence.assign(size,0);data=silence.data();}
            // Copy before releasing the driver packet: never hold it during a pipe write.
            std::vector<BYTE> copy(size);
            if(size)std::memcpy(copy.data(),data,size);
            HRESULT released=input->ReleaseBuffer(received);
            if(FAILED(released)){hr=released;break;}
            if(size)alive=write_all(out,copy.data(),size);
            hr=input->GetNextPacketSize(&frames);
            if(FAILED(hr))break;
        }
        if(FAILED(hr))break;
    }
    client->Stop();
    return FAILED(hr)?fail("Capture audio",hr):0;
}
int wmain(int argc,wchar_t** argv){
    if(argc==2&&std::wcscmp(argv[1],L"--version")==0){std::puts("LiveLingoAudio 1.0 PCM44100-stereo-s16le");return 0;}
    if(argc!=3||std::wcscmp(argv[1],L"capture")!=0){std::fputs("Usage: LiveLingoAudio capture <excluded-pid>\n",stderr);return 1;}
    wchar_t* end=nullptr;unsigned long pid=std::wcstoul(argv[2],&end,10);
    if(!pid||!end||*end){std::fputs("Invalid PID\n",stderr);return 1;}
    HRESULT hr=CoInitializeEx(nullptr,COINIT_MULTITHREADED);
    if(FAILED(hr))return fail("COM initialization",hr);
    int status=capture(pid);
    CoUninitialize();return status;
}
