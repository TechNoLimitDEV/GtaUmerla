#pragma once
#include <d3d11.h>

static fs::path effect_config_path() {
    const DWORD needed = GetEnvironmentVariableW(L"GTAPROECTOR_EFFECT_CONFIG", nullptr, 0);
    if (!needed) throw std::runtime_error("Missing ReShade session config");
    std::wstring name(needed, L'\0');
    const DWORD count = GetEnvironmentVariableW(L"GTAPROECTOR_EFFECT_CONFIG", name.data(), needed);
    if (!count || count >= needed) throw std::runtime_error("Invalid ReShade session config");
    name.resize(count);
    const fs::path path(name);
    if (!path.is_absolute() || !fs::is_regular_file(path))
        throw std::runtime_error("Invalid ReShade session config");
    return path;
}

// Only the application's own swap chain is submitted. The ReShade module lives
// in this short-lived renderer process. No graphics, input or network hooks.
class Effects {
    using Create = bool(unsigned, void*, void*, void*, const char*, void**);
    using Action = void(void*);
    Action *present = nullptr, *destroy = nullptr;
    void *runtime = nullptr;
public:
    void open(unsigned api, void* device, void* queue, void* swap) {
        SetEnvironmentVariableW(L"RESHADE_DISABLE_GRAPHICS_HOOK", L"1");
        SetEnvironmentVariableW(L"RESHADE_DISABLE_INPUT_HOOK", L"1");
        SetEnvironmentVariableW(L"RESHADE_DISABLE_NETWORK_HOOK", L"1");
        const auto dir = fs::current_path();
        auto dll = LoadLibraryW((dir / "ReShade64.dll").c_str());
        if (!dll) throw std::runtime_error("ReShade64.dll " + std::to_string(GetLastError()));
        auto create = symbol<Create>(dll, "ReShadeCreateEffectRuntime");
        present = symbol<Action>(dll, "ReShadeUpdateAndPresentEffectRuntime");
        destroy = symbol<Action>(dll, "ReShadeDestroyEffectRuntime");
        if (!create(api, device, queue, swap, effect_config_path().u8string().c_str(), &runtime))
            throw std::runtime_error("ReShade init");
    }
    void render() { if (runtime) present(runtime); }
    ~Effects() { if (runtime) destroy(runtime); }
};

struct SimpleOutput {
    ComPtr<ID3D11Device> device;
    ComPtr<ID3D11DeviceContext> context;
    ComPtr<IDXGISwapChain> swap;
    ComPtr<ID3D11Texture2D> back, staging;
    Effects fx;
    UINT width = 0, height = 0;
    bool changed = false;

    void init(HWND window, UINT w, UINT h, bool enabled, bool probe) {
        DXGI_SWAP_CHAIN_DESC desc{};
        desc.BufferDesc.Width = width = w;
        desc.BufferDesc.Height = height = h;
        desc.BufferDesc.Format = colorFormat;
        desc.SampleDesc.Count = 1;
        desc.BufferUsage = DXGI_USAGE_RENDER_TARGET_OUTPUT;
        desc.BufferCount = 2;
        desc.SwapEffect = DXGI_SWAP_EFFECT_FLIP_DISCARD;
        desc.OutputWindow = window;
        desc.Windowed = TRUE;
        auto create = [&](D3D_DRIVER_TYPE type) {
            return D3D11CreateDeviceAndSwapChain(nullptr, type, nullptr, 0, nullptr, 0,
                D3D11_SDK_VERSION, &desc, swap.ReleaseAndGetAddressOf(),
                device.ReleaseAndGetAddressOf(), nullptr, context.ReleaseAndGetAddressOf());
        };
        if (probe || FAILED(create(D3D_DRIVER_TYPE_HARDWARE))) check(create(D3D_DRIVER_TYPE_WARP));
        check(swap->GetBuffer(0, IID_PPV_ARGS(&back)));
        if (enabled) fx.open(0xb000, device.Get(), context.Get(), swap.Get());
        if (probe) {
            D3D11_TEXTURE2D_DESC readback{};
            back->GetDesc(&readback);
            readback.Usage = D3D11_USAGE_STAGING;
            readback.BindFlags = readback.MiscFlags = 0;
            readback.CPUAccessFlags = D3D11_CPU_ACCESS_READ;
            check(device->CreateTexture2D(&readback, nullptr, &staging));
        }
    }

    UINT present(const BYTE* packet) {
        context->UpdateSubresource(back.Get(), 0, nullptr, packet+1, 4*width, 0);
        fx.render();
        if (staging && !changed) {
            // CI reads the actual rendered pixel, not the shader's return code.
            context->CopyResource(staging.Get(), back.Get());
            D3D11_MAPPED_SUBRESOURCE mapped{};
            check(context->Map(staging.Get(), 0, D3D11_MAP_READ, 0, &mapped));
            const BYTE* pixel = static_cast<BYTE*>(mapped.pData) + height/2*mapped.RowPitch + width/2*4;
            const BYTE* input = packet + 1 + (height/2*width + width/2)*4;
            changed = memcmp(pixel, input, 3) != 0;
            // In the Noir test a true colour sample must become grayscale.
            if (getenv("GTAPROECTOR_VERIFY_NOIR") && changed)
                changed = pixel[0] == pixel[1] && pixel[1] == pixel[2] && pixel[0] > 4 && pixel[0] < 250;
            context->Unmap(staging.Get(), 0);
        }
        check(swap->Present(0, 0));
        return 1;
    }
};
