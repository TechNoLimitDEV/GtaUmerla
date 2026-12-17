// Standalone Windows DirectShow source. One graph per capture thread.
#define NOMINMAX
#include <windows.h>
#include <dshow.h>
#include <dvdmedia.h>
#include <cstdlib>
#include <wrl/client.h>
#include <vector>
#include <string>
#include <mutex>
#include <atomic>
#include <cmath>
#include <cstring>
#include <new>
using Microsoft::WRL::ComPtr;

// qedit.h is absent from current Windows SDKs. Declare the two COM interfaces.
struct __declspec(uuid("0579154A-2B53-4994-B0D0-E773148EFF85")) GrabCallback : IUnknown {
    virtual HRESULT STDMETHODCALLTYPE SampleCB(double, IMediaSample*) = 0;
    virtual HRESULT STDMETHODCALLTYPE BufferCB(double, BYTE*, long) = 0;
};
struct __declspec(uuid("6B652FFF-11FE-4FCE-92AD-0266B5D7C78F")) Grabber : IUnknown {
    virtual HRESULT STDMETHODCALLTYPE SetOneShot(BOOL) = 0;
    virtual HRESULT STDMETHODCALLTYPE SetMediaType(const AM_MEDIA_TYPE*) = 0;
    virtual HRESULT STDMETHODCALLTYPE GetConnectedMediaType(AM_MEDIA_TYPE*) = 0;
    virtual HRESULT STDMETHODCALLTYPE SetBufferSamples(BOOL) = 0;
    virtual HRESULT STDMETHODCALLTYPE GetCurrentBuffer(long*,long*) = 0;
    virtual HRESULT STDMETHODCALLTYPE GetCurrentSample(IMediaSample**) = 0;
    virtual HRESULT STDMETHODCALLTYPE SetCallback(GrabCallback*,long) = 0;
};
static const GUID grabID={0xc1f400a0,0x3f08,0x11d3,{0x9f,0x0b,0,0x60,8,3,0x9e,0x37}};
static const GUID nullID={0xc1f400a4,0x3f08,0x11d3,{0x9f,0x0b,0,0x60,8,3,0x9e,0x37}};

static void clearType(AM_MEDIA_TYPE& m) {
    CoTaskMemFree(m.pbFormat);
    if(m.pUnk) m.pUnk->Release();
}
static BITMAPINFOHEADER* bitmap(AM_MEDIA_TYPE& m, REFERENCE_TIME** interval=nullptr) {
    if(!m.pbFormat) return nullptr;
    if(m.formattype==FORMAT_VideoInfo && m.cbFormat>=sizeof(VIDEOINFOHEADER)){
        auto v=reinterpret_cast<VIDEOINFOHEADER*>(m.pbFormat);
        if(interval) *interval=&v->AvgTimePerFrame;
        return &v->bmiHeader;
    }
    if(m.formattype==FORMAT_VideoInfo2 && m.cbFormat>=sizeof(VIDEOINFOHEADER2)){
        auto v=reinterpret_cast<VIDEOINFOHEADER2*>(m.pbFormat);
        if(interval) *interval=&v->AvgTimePerFrame;
        return &v->bmiHeader;
    }
    return nullptr;
}
class Latest final : public GrabCallback {
    std::atomic<ULONG> refs{1};
    std::mutex lock;
    std::vector<BYTE> pixels;
    const size_t rowBytes, rows;
public:
    HANDLE ready=CreateEventW(nullptr,FALSE,FALSE,nullptr);
    Latest(size_t stride,size_t h):pixels(stride*h),rowBytes(stride),rows(h){}
    ~Latest(){if(ready) CloseHandle(ready);}
    HRESULT STDMETHODCALLTYPE QueryInterface(REFIID riid,void** out) override {
        if(!out) return E_POINTER;
        *out=nullptr;
        if(riid!=IID_IUnknown && riid!=__uuidof(GrabCallback)) return E_NOINTERFACE;
        *out=static_cast<GrabCallback*>(this); AddRef(); return S_OK;
    }
    ULONG STDMETHODCALLTYPE AddRef() override {return ++refs;}
    ULONG STDMETHODCALLTYPE Release() override {ULONG n=--refs; if(!n) delete this; return n;}
    HRESULT STDMETHODCALLTYPE SampleCB(double,IMediaSample*) override {return E_NOTIMPL;}
    HRESULT STDMETHODCALLTYPE BufferCB(double,BYTE* data,long length) override {
        if(!data || length<0 || size_t(length)<pixels.size()) return S_OK;
        // A decoder may align each RGB scan line beyond the visible width.
        // Copy visible pixels only and keep the Python buffer tightly packed.
        const size_t pitch=size_t(length)%rows==0 ? size_t(length)/rows : rowBytes;
        std::lock_guard<std::mutex> guard(lock);
        if(pitch==rowBytes) std::memcpy(pixels.data(),data,pixels.size());
        else for(size_t y=0;y<rows;++y)
            std::memcpy(pixels.data()+y*rowBytes,data+y*pitch,rowBytes);
        SetEvent(ready);
        return S_OK;
    }
    int read(BYTE* dest,int length,int stride,bool bottomUp){
        if(!dest || length<=0 || size_t(length)!=pixels.size()) return -1;
        if(WaitForSingleObject(ready,120)!=WAIT_OBJECT_0) return 0;
        std::lock_guard<std::mutex> guard(lock);
        ResetEvent(ready);
        if(!bottomUp) std::memcpy(dest,pixels.data(),length);
        else for(int i=0;i<length;i+=stride)
            std::memcpy(dest+i,pixels.data()+length-stride-i,stride);
        return 1;
    }
};

#define CHECK(expr) do {HRESULT hr_=(expr); if(FAILED(hr_)) return hr_;} while(0)
struct Apartment {
    HRESULT hr=CoInitializeEx(nullptr,COINIT_MULTITHREADED);
    ~Apartment(){if(SUCCEEDED(hr)) CoUninitialize();}
    bool ok() const {return SUCCEEDED(hr) || hr==RPC_E_CHANGED_MODE;}
};
static std::wstring property(IPropertyBag* bag,const wchar_t* field){
    VARIANT v; VariantInit(&v);
    std::wstring value;
    if(SUCCEEDED(bag->Read(field,&v,nullptr)) && v.vt==VT_BSTR && v.bstrVal)
        value=v.bstrVal;
    VariantClear(&v);
    return value;
}
using DeviceCallback=void (__cdecl *)(const wchar_t*,const wchar_t*);
using ModeCallback=void (__cdecl *)(int,int,DWORD,LONGLONG,LONGLONG,LONGLONG);

// Listing reads only the moniker. Device activation is reserved for an explicit
// properties request or capture. Use the same identifiers in both operations.
static HRESULT bindVideo(const wchar_t* name,int occurrence,IBaseFilter** result,
                         DeviceCallback report=nullptr) {
    ComPtr<ICreateDevEnum> devices;
    ComPtr<IEnumMoniker> list;
    CHECK(CoCreateInstance(CLSID_SystemDeviceEnum,nullptr,CLSCTX_INPROC_SERVER,IID_PPV_ARGS(&devices)));
    HRESULT hr=devices->CreateClassEnumerator(CLSID_VideoInputDeviceCategory,&list,0);
    if(FAILED(hr)) return hr;
    if(hr!=S_OK) return report?S_OK:VFW_E_NOT_FOUND;
    ComPtr<IMoniker> item;
    while(list->Next(1,item.ReleaseAndGetAddressOf(),nullptr)==S_OK){
        ComPtr<IPropertyBag> bag;
        if(FAILED(item->BindToStorage(nullptr,nullptr,IID_PPV_ARGS(&bag)))) continue;
        auto friendly=property(bag.Get(),L"FriendlyName");
        if(friendly.empty()) friendly=property(bag.Get(),L"Description");
        auto path=property(bag.Get(),L"DevicePath");
        if(friendly.empty() && path.empty()) continue;
        if(report){
            report(friendly.empty()?L"Video input":friendly.c_str(),path.c_str());
            continue;
        }
        bool match=occurrence<0 ? (!path.empty() && _wcsicmp(name,path.c_str())==0)
                                : (_wcsicmp(name,friendly.c_str())==0 && occurrence--==0);
        if(match)
            return item->BindToObject(nullptr,nullptr,IID_IBaseFilter,reinterpret_cast<void**>(result));
    }
    return report ? S_OK : VFW_E_NOT_FOUND;
}
extern "C" __declspec(dllexport) long video_list(DeviceCallback report){
    if(!report) return E_INVALIDARG;
    Apartment com;
    if(!com.ok()) return com.hr;
    try{return bindVideo(nullptr,0,nullptr,report);}catch(...){return E_FAIL;}
}
static bool supported(int w,int h){
    // RGB24 is copied without padding. Require a DWORD-aligned scan line.
    return w>=160 && h>=120 && w<=3840 && h<=2160 && (w%4)==0;
}
extern "C" __declspec(dllexport) long video_modes(const wchar_t* name,int ordinal,ModeCallback report){
    if(!name || !report) return E_INVALIDARG;
    Apartment com;
    if(!com.ok()) return com.hr;
    try {
        ComPtr<IBaseFilter> input;
        ComPtr<IGraphBuilder> graph;
        ComPtr<ICaptureGraphBuilder2> builder;
        ComPtr<IAMStreamConfig> config;
        CHECK(bindVideo(name,ordinal,&input));
        CHECK(CoCreateInstance(CLSID_FilterGraph,nullptr,CLSCTX_INPROC_SERVER,IID_PPV_ARGS(&graph)));
        CHECK(CoCreateInstance(CLSID_CaptureGraphBuilder2,nullptr,CLSCTX_INPROC_SERVER,IID_PPV_ARGS(&builder)));
        CHECK(builder->SetFiltergraph(graph.Get()));
        CHECK(graph->AddFilter(input.Get(),L"Video properties"));
        CHECK(builder->FindInterface(&PIN_CATEGORY_CAPTURE,&MEDIATYPE_Video,input.Get(),
                                     IID_IAMStreamConfig,reinterpret_cast<void**>(config.GetAddressOf())));
        int count=0,bytes=0;
        CHECK(config->GetNumberOfCapabilities(&count,&bytes));
        if(bytes<int(sizeof(VIDEO_STREAM_CONFIG_CAPS)) || bytes>65536) return E_FAIL;
        std::vector<BYTE> caps(bytes);
        for(int i=0;i<count;i++){
            AM_MEDIA_TYPE* mt=nullptr;
            if(config->GetStreamCaps(i,&mt,caps.data())!=S_OK || !mt) continue;
            auto range=reinterpret_cast<const VIDEO_STREAM_CONFIG_CAPS*>(caps.data());
            REFERENCE_TIME* interval=nullptr;
            auto info=bitmap(*mt,&interval);
            if(info && supported(info->biWidth,abs(info->biHeight)))
                report(info->biWidth,abs(info->biHeight),mt->subtype.Data1,*interval,
                       range->MinFrameInterval,range->MaxFrameInterval);
            clearType(*mt);
            CoTaskMemFree(mt);
        }
        return S_OK;
    } catch(...){return E_FAIL;}
}
static HRESULT setProfile(IAMStreamConfig* config,int width,int height,int fps,int fourcc) {
    int n=0,bytes=0;
    CHECK(config->GetNumberOfCapabilities(&n,&bytes));
    if(bytes<int(sizeof(VIDEO_STREAM_CONFIG_CAPS)) || bytes>65536) return E_FAIL;
    std::vector<BYTE> caps(bytes);
    // A negative value specifies an exact 100 ns frame interval, e.g. 59.94 Hz.
    const LONGLONG desired=fps<0 ? -LONGLONG(fps) : llround(10000000.0/fps);
    for(int i=0;i<n;i++){
        AM_MEDIA_TYPE* mt=nullptr;
        if(config->GetStreamCaps(i,&mt,caps.data())!=S_OK || !mt) continue;
        auto range=reinterpret_cast<VIDEO_STREAM_CONFIG_CAPS*>(caps.data());
        REFERENCE_TIME* interval=nullptr;
        auto info=bitmap(*mt,&interval);
        bool accepted=false;
        if(info && info->biWidth==width && abs(info->biHeight)==height &&
           (!fourcc || mt->subtype.Data1==DWORD(fourcc))){
            LONGLONG actual=desired;
            if(range->MinFrameInterval>0 && actual<range->MinFrameInterval) actual=range->MinFrameInterval;
            if(range->MaxFrameInterval>0 && actual>range->MaxFrameInterval) actual=range->MaxFrameInterval;
            if(llabs(actual-desired)<=desired/100){
                *interval=actual;
                accepted=SUCCEEDED(config->SetFormat(mt));
            }
        }
        clearType(*mt); CoTaskMemFree(mt);
        if(accepted) return S_OK;
    }
    return VFW_E_TYPE_NOT_ACCEPTED;
}
struct Source {
    ComPtr<Latest> latest;
    ComPtr<IGraphBuilder> graph;
    ComPtr<ICaptureGraphBuilder2> builder;
    ComPtr<IBaseFilter> input,grab,sink;
    ComPtr<Grabber> filter;
    ComPtr<IMediaControl> control;
    int stride=0;
    bool bottomUp=false;
    ~Source(){
        if(control) control->Stop();
        if(filter) filter->SetCallback(nullptr,1);
    }
    HRESULT open(const wchar_t* name,int ordinal,int w,int h,int fps,int fourcc){
        if(!name || !supported(w,h) || fps==0) return E_INVALIDARG;
        CHECK(bindVideo(name,ordinal,&input));
        CHECK(CoCreateInstance(CLSID_FilterGraph,nullptr,CLSCTX_INPROC_SERVER,IID_PPV_ARGS(&graph)));
        CHECK(CoCreateInstance(CLSID_CaptureGraphBuilder2,nullptr,CLSCTX_INPROC_SERVER,IID_PPV_ARGS(&builder)));
        CHECK(builder->SetFiltergraph(graph.Get()));
        CHECK(graph->AddFilter(input.Get(),L"USB video"));
        ComPtr<IAMStreamConfig> config;
        CHECK(builder->FindInterface(&PIN_CATEGORY_CAPTURE,&MEDIATYPE_Video,input.Get(),
                                     IID_IAMStreamConfig,reinterpret_cast<void**>(config.GetAddressOf())));
        CHECK(setProfile(config.Get(),w,h,fps,fourcc));
        config.Reset();
        CHECK(CoCreateInstance(grabID,nullptr,CLSCTX_INPROC_SERVER,IID_PPV_ARGS(&grab)));
        CHECK(grab.As(&filter));
        CHECK(graph->AddFilter(grab.Get(),L"Frame callback"));
        AM_MEDIA_TYPE rgb={};
        rgb.majortype=MEDIATYPE_Video; rgb.subtype=MEDIASUBTYPE_RGB24; rgb.formattype=FORMAT_VideoInfo;
        CHECK(filter->SetMediaType(&rgb));
        CHECK(CoCreateInstance(nullID,nullptr,CLSCTX_INPROC_SERVER,IID_PPV_ARGS(&sink)));
        CHECK(graph->AddFilter(sink.Get(),L"Null renderer"));
        CHECK(builder->RenderStream(&PIN_CATEGORY_CAPTURE,&MEDIATYPE_Video,input.Get(),grab.Get(),sink.Get()));
        AM_MEDIA_TYPE output={};
        CHECK(filter->GetConnectedMediaType(&output));
        auto bi=bitmap(output);
        bool valid=bi && bi->biWidth==w && abs(bi->biHeight)==h && bi->biBitCount==24;
        bottomUp=valid && bi->biHeight>0;
        clearType(output);
        if(!valid) return VFW_E_INVALIDMEDIATYPE;
        stride=w*3;
        latest.Attach(new Latest(stride,h));
        if(!latest->ready) return E_FAIL;
        CHECK(filter->SetCallback(latest.Get(),1));
        CHECK(graph.As(&control));
        return control->Run();
    }
};
extern "C" __declspec(dllexport) long video_open(const wchar_t* name,int ordinal,int w,int h,int fps,int format,Source** out){
    CHECK(CoInitializeEx(nullptr,COINIT_MULTITHREADED));
    Source* s=nullptr;
    HRESULT result=E_FAIL;
    try{ s=new Source(); result=s->open(name,ordinal,w,h,fps,format); }catch(...){result=E_FAIL;}
    if(FAILED(result)){delete s; CoUninitialize(); return result;}
    *out=s;
    return S_OK;
}
extern "C" __declspec(dllexport) int video_read(Source* s,BYTE* buffer,int bytes){
    return s->latest->read(buffer,bytes,s->stride,s->bottomUp);
}
extern "C" __declspec(dllexport) void video_close(Source* s){
    delete s;
    CoUninitialize();
}
