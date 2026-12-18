// Exercise exactly the API invoked by the Veyra source extension, without the player or GPU.
#define NOMINMAX
#include <d3d12.h>
#include <dxgi1_6.h>
#include <wrl/client.h>
#include <cstdio>
#include "veyra/gfx/VeyraFX.h"
namespace fxapi = veyra::fx;
using Microsoft::WRL::ComPtr;
static void check(HRESULT hr) {
    if (FAILED(hr)) { std::fprintf(stderr, "HRESULT 0x%08lx\n", hr); std::exit(1); }
}
int main() {
    HWND window = CreateWindowW(L"STATIC", L"Veyra FX test", WS_OVERLAPPEDWINDOW,
        0, 0, 320, 240, nullptr, nullptr, GetModuleHandleW(nullptr), nullptr);
    if (!window) return 2;
    ShowWindow(window, SW_SHOW);
    ComPtr<IDXGIFactory4> factory;
    ComPtr<IDXGIAdapter> warp;
    ComPtr<ID3D12Device> device;
    ComPtr<ID3D12CommandQueue> queue;
    ComPtr<IDXGISwapChain1> chain;
    ComPtr<IDXGISwapChain3> swap;
    ComPtr<ID3D12Fence> fence;
    check(CreateDXGIFactory1(IID_PPV_ARGS(&factory)));
    check(factory->EnumWarpAdapter(IID_PPV_ARGS(&warp)));
    check(D3D12CreateDevice(warp.Get(), D3D_FEATURE_LEVEL_11_0, IID_PPV_ARGS(&device)));
    D3D12_COMMAND_QUEUE_DESC q{};
    check(device->CreateCommandQueue(&q, IID_PPV_ARGS(&queue)));
    check(device->CreateFence(0, D3D12_FENCE_FLAG_NONE, IID_PPV_ARGS(&fence)));
    DXGI_SWAP_CHAIN_DESC1 sc{};
    sc.Width = 320; sc.Height = 240; sc.Format = DXGI_FORMAT_R8G8B8A8_UNORM;
    sc.SampleDesc.Count = 1; sc.BufferCount = 3;
    sc.BufferUsage = DXGI_USAGE_RENDER_TARGET_OUTPUT; sc.SwapEffect = DXGI_SWAP_EFFECT_FLIP_DISCARD;
    check(factory->CreateSwapChainForHwnd(queue.Get(), window, &sc, nullptr, nullptr, &chain));
    check(chain.As(&swap));
    UINT64 serial = 0;
    auto idle = [&] {
        check(queue->Signal(fence.Get(), ++serial));
        check(fence->SetEventOnCompletion(serial, nullptr));
        return true;
    };
    fxapi::Runtime fx;
    auto render = [&](bool supported) {
        fx.render(device.Get(), queue.Get(), swap.Get(), supported, idle);
    };
    if (fxapi::selectPreset(-1) || fxapi::selectPreset(17)) return 3;
    fxapi::selectPreset(11);
    render(false);
    if (fxapi::state != fxapi::Unsupported) return 4;
    ComPtr<ID3D12CommandAllocator> allocator;
    ComPtr<ID3D12GraphicsCommandList> list;
    ComPtr<ID3D12DescriptorHeap> heap;
    D3D12_DESCRIPTOR_HEAP_DESC hd{};
    hd.Type = D3D12_DESCRIPTOR_HEAP_TYPE_RTV; hd.NumDescriptors = 1;
    check(device->CreateDescriptorHeap(&hd, IID_PPV_ARGS(&heap)));
    check(device->CreateCommandAllocator(D3D12_COMMAND_LIST_TYPE_DIRECT, IID_PPV_ARGS(&allocator)));
    check(device->CreateCommandList(0, D3D12_COMMAND_LIST_TYPE_DIRECT, allocator.Get(), nullptr, IID_PPV_ARGS(&list)));
    check(list->Close());
    ComPtr<ID3D12Resource> read;
    D3D12_RESOURCE_DESC rd{};
    rd.Dimension = D3D12_RESOURCE_DIMENSION_BUFFER; rd.Width = 256;
    rd.Height = rd.DepthOrArraySize = rd.MipLevels = rd.SampleDesc.Count = 1;
    rd.Layout = D3D12_TEXTURE_LAYOUT_ROW_MAJOR;
    D3D12_HEAP_PROPERTIES props{}; props.Type = D3D12_HEAP_TYPE_READBACK;
    check(device->CreateCommittedResource(&props, D3D12_HEAP_FLAG_NONE, &rd,
        D3D12_RESOURCE_STATE_COPY_DEST, nullptr, IID_PPV_ARGS(&read)));
    bool verified = false;
    for (int i = 0; i < 450; ++i) {
        ComPtr<ID3D12Resource> back;
        check(swap->GetBuffer(swap->GetCurrentBackBufferIndex(), IID_PPV_ARGS(&back)));
        auto barrier = [&](D3D12_RESOURCE_STATES a, D3D12_RESOURCE_STATES b) {
            D3D12_RESOURCE_BARRIER t{};
            t.Transition = {back.Get(), 0, a, b};
            list->ResourceBarrier(1, &t);
        };
        auto submit = [&] {
            check(list->Close());
            ID3D12CommandList* commands[] = {list.Get()};
            queue->ExecuteCommandLists(1, commands);
            idle();
        };
        check(allocator->Reset());
        check(list->Reset(allocator.Get(), nullptr));
        barrier(D3D12_RESOURCE_STATE_PRESENT, D3D12_RESOURCE_STATE_RENDER_TARGET);
        auto handle = heap->GetCPUDescriptorHandleForHeapStart();
        device->CreateRenderTargetView(back.Get(), nullptr, handle);
        const float color[] = {.88f,.23f,.42f,1.f};
        list->ClearRenderTargetView(handle, color, 0, nullptr);
        barrier(D3D12_RESOURCE_STATE_RENDER_TARGET, D3D12_RESOURCE_STATE_PRESENT);
        submit();
        render(true);
        if (fxapi::state != fxapi::Running) { std::fprintf(stderr, "Runtime creation failed, state=%d\n", fxapi::state.load()); return 5; }
        check(allocator->Reset());
        check(list->Reset(allocator.Get(), nullptr));
        barrier(D3D12_RESOURCE_STATE_PRESENT, D3D12_RESOURCE_STATE_COPY_SOURCE);
        D3D12_TEXTURE_COPY_LOCATION src{}, dst{};
        src.pResource = back.Get(); src.Type = D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX;
        dst.pResource = read.Get(); dst.Type = D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT;
        dst.PlacedFootprint.Footprint = {sc.Format, 1, 1, 1, 256};
        D3D12_BOX area{160,120,0,161,121,1};
        list->CopyTextureRegion(&dst, 0, 0, 0, &src, &area);
        barrier(D3D12_RESOURCE_STATE_COPY_SOURCE, D3D12_RESOURCE_STATE_PRESENT);
        submit();
        void* data = nullptr;
        check(read->Map(0, nullptr, &data));
        auto px = static_cast<unsigned char*>(data);
        verified = px[0] > 4 && px[0] < 250 && px[0] == px[1] && px[1] == px[2];
        read->Unmap(0, nullptr);
        check(swap->Present(0, 0));
        if (verified) break;
        Sleep(20);
    }
    if (!verified) return 6;
    fxapi::selectPreset(0);
    render(true);
    if (fxapi::state != fxapi::Off) return 7;
    idle();
    fx.reset();
    check(swap->ResizeBuffers(3, 300, 200, sc.Format, 0));
    puts("Verified D3D12 ReShade Noir pixel, disable and resize");
}
