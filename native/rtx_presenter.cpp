// Windows x64 video presenter. Only this child process loads the optional module.
// stdin: reset byte, RGBA8, optional half-size RG16F motion. stdout: one line per frame.
#define NOMINMAX
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <filesystem>
#include <stdexcept>
#include <string>
#include <vector>
#include <sl_security.h>
#include <d3d12.h>
#include <dxgi1_6.h>
#include <wrl/client.h>
#include <sl.h>
#include <sl_dlss_g.h>
#include <sl_reflex.h>

using Microsoft::WRL::ComPtr;
namespace fs = std::filesystem;
constexpr auto colorFormat = DXGI_FORMAT_R8G8B8A8_UNORM;
constexpr auto motionFormat = DXGI_FORMAT_R16G16_FLOAT;
constexpr auto depthFormat = DXGI_FORMAT_R32_FLOAT;
constexpr auto readState = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;
const sl::ViewportHandle viewport(0);

static void check(HRESULT result) {
    if (FAILED(result)) throw std::runtime_error("DirectX " + std::to_string(result));
}
static void check(sl::Result result, const char* what) {
    if (result != sl::Result::eOk)
        throw std::runtime_error(std::string(what) + " " + std::to_string(int(result)));
}
template<class F> static F* symbol(HMODULE module, const char* name) {
    auto address = GetProcAddress(module, name);
    if (!address) throw std::runtime_error(name);
    return reinterpret_cast<F*>(address);
}

#include "effects.hpp"

// Resolve graphics creation through the signed interposer, before creating any device.
struct Streamline {
    HMODULE module;
    SL_FUN_DECL(slShutdown);
    SL_FUN_DECL(slIsFeatureSupported);
    SL_FUN_DECL(slSetD3DDevice);
    SL_FUN_DECL(slGetNewFrameToken);
    SL_FUN_DECL(slSetConstants);
    SL_FUN_DECL(slSetTagForFrame);
    SL_FUN_DECL(slGetFeatureFunction);
    SL_FUN_DECL(slDLSSGGetState);
    SL_FUN_DECL(slDLSSGSetOptions);
    SL_FUN_DECL(slReflexGetState);
    SL_FUN_DECL(slReflexSetOptions);
    SL_FUN_DECL(slReflexSleep);
    SL_FUN_DECL(slPCLSetMarker);
    bool started = false;

    void init(bool unlock) {
        const auto dir = fs::current_path();
        const auto path = dir / L"sl.interposer.dll";
        if (!sl::security::verifyEmbeddedSignature(path.c_str()))
            throw std::runtime_error("Streamline signature");
        if (unlock && !LoadLibraryW((dir / L"MFGUnlocker.dll").c_str()))
            throw std::runtime_error("MFG-Unlocker");
        module = LoadLibraryW(path.c_str());
        if (!module) throw std::runtime_error("sl.interposer.dll");
#define CORE(name) name = symbol<PFun_##name>(module, #name)
        CORE(slShutdown);
        CORE(slIsFeatureSupported);
        CORE(slSetD3DDevice);
        CORE(slGetNewFrameToken);
        CORE(slSetConstants);
        CORE(slSetTagForFrame);
        CORE(slGetFeatureFunction);
#undef CORE
        const sl::Feature features[] = {sl::kFeatureDLSS_G, sl::kFeatureReflex, sl::kFeaturePCL};
        sl::Preferences prefs{};
        prefs.flags = sl::PreferenceFlags::eDisableCLStateTracking |
                      sl::PreferenceFlags::eUseFrameBasedResourceTagging;
        prefs.featuresToLoad = features;
        prefs.numFeaturesToLoad = 3;
        prefs.engineVersion = "1.0";
        prefs.projectId = "9a1a80f2-6b41-4c9f-91a0-c9287bf70c73";
        prefs.renderAPI = sl::RenderAPI::eD3D12;
        check(symbol<PFun_slInit>(module, "slInit")(prefs, sl::kSDKVersion), "slInit");
        started = true;
    }
    template<class F> void feature(sl::Feature id, const char* name, F*& fn) {
        void* address = nullptr;
        check(slGetFeatureFunction(id, name, address), name);
        if (!address) throw std::runtime_error(name);
        fn = reinterpret_cast<F*>(address);
    }
    void attach(ID3D12Device* device) {
        check(slSetD3DDevice(device), "slSetD3DDevice");
        feature(sl::kFeatureDLSS_G, "slDLSSGGetState", slDLSSGGetState);
        feature(sl::kFeatureDLSS_G, "slDLSSGSetOptions", slDLSSGSetOptions);
        feature(sl::kFeatureReflex, "slReflexGetState", slReflexGetState);
        feature(sl::kFeatureReflex, "slReflexSetOptions", slReflexSetOptions);
        feature(sl::kFeatureReflex, "slReflexSleep", slReflexSleep);
        feature(sl::kFeaturePCL, "slPCLSetMarker", slPCLSetMarker);
        sl::ReflexState state{};
        check(slReflexGetState(state), "Reflex");
        if (!state.lowLatencyAvailable) throw std::runtime_error("Reflex unavailable");
        sl::ReflexOptions options{};
        options.mode = sl::ReflexMode::eLowLatency;
        check(slReflexSetOptions(options), "Reflex enable");
    }
    ~Streamline() {
        if (started) slShutdown();
    }
};

static void transition(ID3D12GraphicsCommandList* list, ID3D12Resource* resource,
                       D3D12_RESOURCE_STATES from, D3D12_RESOURCE_STATES to) {
    D3D12_RESOURCE_BARRIER barrier{};
    barrier.Type = D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
    barrier.Transition = {resource, D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES, from, to};
    list->ResourceBarrier(1, &barrier);
}

struct Texture {
    ComPtr<ID3D12Resource> gpu, upload;
    D3D12_PLACED_SUBRESOURCE_FOOTPRINT layout{};
    void create(ID3D12Device* device, UINT w, UINT h, DXGI_FORMAT format) {
        D3D12_RESOURCE_DESC desc{};
        desc.Dimension = D3D12_RESOURCE_DIMENSION_TEXTURE2D;
        desc.Width = w;
        desc.Height = h;
        desc.DepthOrArraySize = desc.MipLevels = desc.SampleDesc.Count = 1;
        desc.Format = format;
        D3D12_HEAP_PROPERTIES heap{};
        heap.Type = D3D12_HEAP_TYPE_DEFAULT;
        check(device->CreateCommittedResource(&heap, D3D12_HEAP_FLAG_NONE, &desc, readState,
                                             nullptr, IID_PPV_ARGS(&gpu)));
        UINT64 size;
        device->GetCopyableFootprints(&desc, 0, 1, 0, &layout, nullptr, nullptr, &size);
        desc.Dimension = D3D12_RESOURCE_DIMENSION_BUFFER;
        desc.Format = DXGI_FORMAT_UNKNOWN;
        desc.Width = size;
        desc.Height = 1;
        desc.Layout = D3D12_TEXTURE_LAYOUT_ROW_MAJOR;
        heap.Type = D3D12_HEAP_TYPE_UPLOAD;
        check(device->CreateCommittedResource(&heap, D3D12_HEAP_FLAG_NONE, &desc,
                                             D3D12_RESOURCE_STATE_GENERIC_READ, nullptr, IID_PPV_ARGS(&upload)));
    }
    void write(ID3D12GraphicsCommandList* list, const void* pixels) {
        const auto& fp = layout.Footprint;
        const UINT stride = fp.Width * 4;
        void* dst;
        const D3D12_RANGE empty{};
        check(upload->Map(0, &empty, &dst));
        for (UINT y = 0; y < fp.Height; ++y)
            memcpy(static_cast<BYTE*>(dst) + y * fp.RowPitch, static_cast<const BYTE*>(pixels) + y * stride, stride);
        upload->Unmap(0, nullptr);
        D3D12_TEXTURE_COPY_LOCATION src{}, dest{};
        src.pResource = upload.Get();
        src.Type = D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT;
        src.PlacedFootprint = layout;
        dest.pResource = gpu.Get();
        dest.Type = D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX;
        transition(list, gpu.Get(), readState, D3D12_RESOURCE_STATE_COPY_DEST);
        list->CopyTextureRegion(&dest, 0, 0, 0, &src, nullptr);
        transition(list, gpu.Get(), D3D12_RESOURCE_STATE_COPY_DEST, readState);
    }
};

struct Output {
    ComPtr<IDXGIFactory4> factory;
    ComPtr<ID3D12Device> device;
    ComPtr<ID3D12CommandQueue> queue;
    ComPtr<ID3D12CommandAllocator> allocator;
    ComPtr<ID3D12GraphicsCommandList> list;
    ComPtr<ID3D12Fence> fence;
    Texture color, motion, depth;
    Streamline api;
    ComPtr<IDXGISwapChain3> swap;
    Effects fx;
    UINT64 serial = 0;
    sl::DLSSGOptions options{};
    sl::Extent full{}, half{};

    void init(HWND window, UINT w, UINT h, UINT factor, bool unlock) {
        api.init(unlock);
        auto makeFactory = symbol<decltype(CreateDXGIFactory1)>(api.module, "CreateDXGIFactory1");
        auto makeDevice = symbol<decltype(D3D12CreateDevice)>(api.module, "D3D12CreateDevice");
        check(makeFactory(IID_PPV_ARGS(&factory)));
        for (UINT i = 0; ; ++i) {
            ComPtr<IDXGIAdapter1> adapter;
            auto result = factory->EnumAdapters1(i, &adapter);
            if (result == DXGI_ERROR_NOT_FOUND) break;
            check(result);
            DXGI_ADAPTER_DESC1 desc{};
            check(adapter->GetDesc1(&desc));
            if (desc.VendorId != 0x10de) continue;
            sl::AdapterInfo info{};
            info.deviceLUID = reinterpret_cast<uint8_t*>(&desc.AdapterLuid);
            info.deviceLUIDSizeInBytes = sizeof(desc.AdapterLuid);
            if (api.slIsFeatureSupported(sl::kFeatureDLSS_G, info) != sl::Result::eOk ||
                api.slIsFeatureSupported(sl::kFeatureReflex, info) != sl::Result::eOk) continue;
            if (SUCCEEDED(makeDevice(adapter.Get(), D3D_FEATURE_LEVEL_12_0, IID_PPV_ARGS(&device)))) break;
        }
        if (!device) throw std::runtime_error("DLSS FG / Reflex / HAGS");
        api.attach(device.Get());
        full = {0, 0, w, h};
        half = {0, 0, w/2, h/2};
        options.mode = sl::DLSSGMode::eOn;
        options.numBackBuffers = 3;
        options.colorWidth = w;
        options.colorHeight = h;
        options.mvecDepthWidth = w/2;
        options.mvecDepthHeight = h/2;
        options.colorBufferFormat = options.hudLessBufferFormat = colorFormat;
        options.mvecBufferFormat = motionFormat;
        options.depthBufferFormat = depthFormat;
        sl::DLSSGState state{};
        check(api.slDLSSGGetState(viewport, state, &options), "DLSS FG limits");
        if (std::min(w,h) < state.minWidthOrHeight) throw std::runtime_error("Resolution too low");
        if (factor > state.numFramesToGenerateMax + 1)
            throw std::runtime_error("MAX " + std::to_string(state.numFramesToGenerateMax + 1));
        options.numFramesToGenerate = factor - 1;
        check(api.slDLSSGSetOptions(viewport, options), "DLSS FG enable");

        D3D12_COMMAND_QUEUE_DESC q{};
        check(device->CreateCommandQueue(&q, IID_PPV_ARGS(&queue)));
        check(device->CreateCommandAllocator(q.Type, IID_PPV_ARGS(&allocator)));
        check(device->CreateCommandList(0, q.Type, allocator.Get(), nullptr, IID_PPV_ARGS(&list)));
        check(list->Close());
        check(device->CreateFence(0, D3D12_FENCE_FLAG_NONE, IID_PPV_ARGS(&fence)));
        color.create(device.Get(), w, h, colorFormat);
        motion.create(device.Get(), w/2, h/2, motionFormat);
        depth.create(device.Get(), w/2, h/2, depthFormat);
        DXGI_SWAP_CHAIN_DESC1 desc{};
        desc.Width = w;
        desc.Height = h;
        desc.Format = colorFormat;
        desc.SampleDesc.Count = 1;
        desc.BufferUsage = DXGI_USAGE_RENDER_TARGET_OUTPUT;
        desc.BufferCount = options.numBackBuffers;
        desc.SwapEffect = DXGI_SWAP_EFFECT_FLIP_DISCARD;
        ComPtr<IDXGISwapChain1> base;
        check(factory->CreateSwapChainForHwnd(queue.Get(), window, &desc, nullptr, nullptr, &base));
        check(base.As(&swap));
        factory->MakeWindowAssociation(window, DXGI_MWA_NO_ALT_ENTER);
    }

    void constants(sl::FrameToken& token, bool reset) {
        // A stationary virtual camera faces a flat video plane. Optical flow includes pans.
        sl::Constants c{};
        c.cameraAspectRatio = float(full.width)/full.height;
        c.cameraFOV = 1.57079633f;
        c.cameraNear = .1f;
        c.cameraFar = 100.f;
        const float z = c.cameraFar / (c.cameraFar - c.cameraNear);
        const float b = -c.cameraNear * z;
        c.cameraViewToClip = {{{1/c.cameraAspectRatio,0,0,0},{0,1,0,0},{0,0,z,1},{0,0,b,0}}};
        c.clipToCameraView = {{{c.cameraAspectRatio,0,0,0},{0,1,0,0},{0,0,0,1/b},{0,0,1,-z/b}}};
        c.clipToPrevClip = c.prevClipToClip = c.clipToLensClip =
            {{{1,0,0,0},{0,1,0,0},{0,0,1,0},{0,0,0,1}}};
        c.cameraPos = {0,0,0};
        c.cameraUp = {0,1,0};
        c.cameraRight = {1,0,0};
        c.cameraFwd = {0,0,1};
        c.jitterOffset = c.cameraPinholeOffset = {0,0};
        c.mvecScale = {1.f/half.width,1.f/half.height};
        c.cameraMotionIncluded = sl::Boolean::eTrue;
        c.motionVectors3D = c.depthInverted = sl::Boolean::eFalse;
        c.reset = reset ? sl::Boolean::eTrue : sl::Boolean::eFalse;
        check(api.slSetConstants(c, token, viewport), "Constants");
    }

    UINT present(const BYTE* packet) {
        sl::FrameToken* token = nullptr;
        check(api.slGetNewFrameToken(token, nullptr), "Frame token");
        check(api.slReflexSleep(*token), "Reflex sleep");
        auto mark = [&](sl::PCLMarker m) { check(api.slPCLSetMarker(m,*token), "PCL"); };
        mark(sl::PCLMarker::eSimulationStart);
        constants(*token, packet[0] != 0);
        mark(sl::PCLMarker::eSimulationEnd);
        mark(sl::PCLMarker::eRenderSubmitStart);
        check(allocator->Reset());
        check(list->Reset(allocator.Get(), nullptr));
        color.write(list.Get(), packet + 1);
        motion.write(list.Get(), packet + 1 + full.width*full.height*4);
        if (!serial) {
            std::vector<float> plane(half.width*half.height, .5f);
            depth.write(list.Get(), plane.data());
        }
        ComPtr<ID3D12Resource> buffer;
        check(swap->GetBuffer(swap->GetCurrentBackBufferIndex(), IID_PPV_ARGS(&buffer)));
        transition(list.Get(), buffer.Get(), D3D12_RESOURCE_STATE_PRESENT, D3D12_RESOURCE_STATE_COPY_DEST);
        transition(list.Get(), color.gpu.Get(), readState, D3D12_RESOURCE_STATE_COPY_SOURCE);
        list->CopyResource(buffer.Get(), color.gpu.Get());
        transition(list.Get(), color.gpu.Get(), D3D12_RESOURCE_STATE_COPY_SOURCE, readState);
        transition(list.Get(), buffer.Get(), D3D12_RESOURCE_STATE_COPY_DEST, D3D12_RESOURCE_STATE_PRESENT);
        sl::Resource rgb(sl::ResourceType::eTex2d, color.gpu.Get(), readState);
        sl::Resource mv(sl::ResourceType::eTex2d, motion.gpu.Get(), readState);
        sl::Resource z(sl::ResourceType::eTex2d, depth.gpu.Get(), readState);
        constexpr auto life = sl::ResourceLifecycle::eValidUntilPresent;
        sl::ResourceTag tags[] = {{&rgb, sl::kBufferTypeHUDLessColor, life, &full},
                                  {&mv, sl::kBufferTypeMotionVectors, life, &half},
                                  {&z, sl::kBufferTypeDepth, life, &half}};
        check(api.slSetTagForFrame(*token, viewport, tags, 3, list.Get()), "Frame tags");
        check(list->Close());
        ID3D12CommandList* commands[] = {list.Get()};
        queue->ExecuteCommandLists(1, commands);
        fx.render();
        mark(sl::PCLMarker::eRenderSubmitEnd);
        mark(sl::PCLMarker::ePresentStart);
        check(swap->Present(0, 0));
        mark(sl::PCLMarker::ePresentEnd);
        sl::DLSSGState state{};
        check(api.slDLSSGGetState(viewport, state, &options), "DLSS FG state");
        if (state.inputsProcessingCompletionFence)
            check(queue->Wait(static_cast<ID3D12Fence*>(state.inputsProcessingCompletionFence),
                              state.lastPresentInputsProcessingCompletionFenceValue));
        check(queue->Signal(fence.Get(), ++serial));
        check(fence->SetEventOnCompletion(serial, nullptr));
        if (serial > 5 && state.status != sl::DLSSGStatus::eOk)
            throw std::runtime_error("DLSS FG status " + std::to_string(UINT(state.status)));
        return state.numFramesActuallyPresented;
    }
    ~Output() {
        if (swap) {
            options.mode = sl::DLSSGMode::eOff;
            api.slDLSSGSetOptions(viewport, options);
        }
    }
};

static WINDOWPLACEMENT saved{sizeof(saved)};
static DWORD style = WS_OVERLAPPED | WS_CAPTION | WS_SYSMENU | WS_MINIMIZEBOX;
static HWND matte = nullptr;
static UINT sourceWidth, sourceHeight;

static void toggle(HWND window) {
    if (GetWindowLongW(window, GWL_STYLE) & WS_CAPTION) {
        GetWindowPlacement(window, &saved);
        MONITORINFO info{sizeof(info)};
        GetMonitorInfoW(MonitorFromWindow(window, MONITOR_DEFAULTTONEAREST), &info);
        const auto r = info.rcMonitor;
        int w = r.right-r.left, h = r.bottom-r.top;
        double scale = std::min(double(w)/sourceWidth, double(h)/sourceHeight);
        int x = int(sourceWidth*scale), y = int(sourceHeight*scale);
        SetWindowLongW(window, GWL_STYLE, WS_POPUP | WS_VISIBLE);
        SetWindowPos(window, HWND_TOP, r.left+(w-x)/2, r.top+(h-y)/2, x, y, SWP_FRAMECHANGED);
        SetWindowPos(matte, window, r.left, r.top, w, h, SWP_SHOWWINDOW | SWP_NOACTIVATE);
        SetForegroundWindow(window);
    } else {
        ShowWindow(matte, SW_HIDE);
        SetWindowLongW(window, GWL_STYLE, style | WS_VISIBLE);
        SetWindowPlacement(window, &saved);
        SetWindowPos(window, nullptr, 0,0,0,0, SWP_NOMOVE|SWP_NOSIZE|SWP_NOZORDER|SWP_FRAMECHANGED);
    }
}

static LRESULT CALLBACK windowProc(HWND hwnd, UINT msg, WPARAM key, LPARAM data) {
    if ((msg == WM_KEYDOWN && key == VK_F11 && !(data & (1 << 30))) || msg == WM_LBUTTONDBLCLK) {
        toggle(hwnd);
        return 0;
    }
    if (msg == WM_CLOSE || (msg == WM_KEYDOWN && key == VK_ESCAPE)) {
        PostQuitMessage(0);
        return 0;
    }
    return DefWindowProcW(hwnd, msg, key, data);
}

int main(int argc, char** argv) {
    setvbuf(stdout, nullptr, _IONBF, 0);
    try {
        if (argc != 7) return 2;
        const UINT w = std::stoul(argv[1]), h = std::stoul(argv[2]), factor = std::stoul(argv[3]);
        if (w < 4 || h < 4 || w > 4096 || h > 4096 || factor < 1 || factor > 4) return 2;
        const bool enabled = std::string(argv[5]) == "1", probe = std::string(argv[6]) == "probe";
        SetProcessDPIAware();
        sourceWidth = w;
        sourceHeight = h;
        WNDCLASSW wc{};
        wc.style = CS_DBLCLKS;
        wc.lpfnWndProc = windowProc;
        wc.hInstance = GetModuleHandleW(nullptr);
        wc.hCursor = LoadCursorW(nullptr, IDC_ARROW);
        wc.lpszClassName = L"GTAPROECTOR";
        if (!RegisterClassW(&wc)) throw std::runtime_error("Window class");
        const auto scale = std::min({1., .84*GetSystemMetrics(SM_CXSCREEN)/w, .84*GetSystemMetrics(SM_CYSCREEN)/h});
        matte = CreateWindowExW(WS_EX_TOOLWINDOW|WS_EX_NOACTIVATE|WS_EX_TRANSPARENT,
            L"STATIC",L"", WS_POPUP|SS_BLACKRECT,0,0,0,0,nullptr,nullptr,wc.hInstance,nullptr);
        RECT r{0,0,LONG(w*scale),LONG(h*scale)};
        AdjustWindowRect(&r,style,FALSE);
        HWND window = CreateWindowW(wc.lpszClassName,L"GTAPROECTOR    /    F11  Fullscreen       Esc  Close",style,
            CW_USEDEFAULT,CW_USEDEFAULT,r.right-r.left,r.bottom-r.top,nullptr,nullptr,wc.hInstance,nullptr);
        if (!window) throw std::runtime_error("Window");
        Output output;
        SimpleOutput plain;
        if (factor == 1) plain.init(window,w,h,enabled,probe);
        else {
            output.init(window,w,h,factor, std::string(argv[4]) == "1");
            if (enabled) output.fx.open(0xc000, output.device.Get(), output.queue.Get(), output.swap.Get());
        }
        ShowWindow(window, SW_SHOW);
        std::vector<BYTE> packet(1+4*(w*h+(factor>1 ? (w/2)*(h/2) : 0)));
        HANDLE input = GetStdHandle(STD_INPUT_HANDLE);
        puts("READY");
        while (true) {
            MSG m{};
            while (PeekMessageW(&m,nullptr,0,0,PM_REMOVE)) {
                if (m.message == WM_QUIT) { puts("CLOSED"); return 0; }
                TranslateMessage(&m);
                DispatchMessageW(&m);
            }
            DWORD count = 0;
            if (!PeekNamedPipe(input,nullptr,0,nullptr,&count,nullptr)) break;
            if (!count) { Sleep(1); continue; }
            for (DWORD pos = 0; pos < packet.size(); pos += count)
                if (!ReadFile(input,packet.data()+pos,DWORD(packet.size()-pos),&count,nullptr) || !count) return 0;
            const UINT countPresented = factor == 1 ? plain.present(packet.data()) : output.present(packet.data());
            if (probe && plain.changed) puts("PIXEL_CHANGED");
            else printf("FRAME %u\n",countPresented);
        }
        return 0;
    } catch (const std::exception& error) {
        puts(error.what());
        return 1;
    }
}
