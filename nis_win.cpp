// NVIDIA Image Scaling SDK v1.0.3, FP32 / SDR. One context per capture thread.
#define NOMINMAX
#include <d3d11.h>
#include <wrl/client.h>
#include <memory>
#include "nis_shader.h"
#include "NIS/NIS_Config.h"
using Microsoft::WRL::ComPtr;
static void check(HRESULT hr) { if (FAILED(hr)) throw hr; }

struct Scaler {
    ComPtr<ID3D11Device> dev;
    ComPtr<ID3D11DeviceContext> ctx;
    ComPtr<ID3D11Texture2D> input, output, staging;
    ComPtr<ID3D11Buffer> constants;
    UINT w,h,W,H;

    ComPtr<ID3D11Texture2D> texture(UINT x, UINT y, UINT bind, const void* data=nullptr) {
        D3D11_TEXTURE2D_DESC d{};
        d.Width=x; d.Height=y; d.MipLevels=d.ArraySize=d.SampleDesc.Count=1;
        d.Format=data ? DXGI_FORMAT_R32G32B32A32_FLOAT : DXGI_FORMAT_R8G8B8A8_UNORM;
        d.BindFlags=bind;
        if(!bind){ d.Usage=D3D11_USAGE_STAGING; d.CPUAccessFlags=D3D11_CPU_ACCESS_READ; }
        D3D11_SUBRESOURCE_DATA init{data,16*x,0};
        ComPtr<ID3D11Texture2D> t;
        check(dev->CreateTexture2D(&d,data ? &init : nullptr,&t));
        return t;
    }

    void init(bool test) {
        D3D_FEATURE_LEVEL level=D3D_FEATURE_LEVEL_11_0;
        check(D3D11CreateDevice(nullptr,test?D3D_DRIVER_TYPE_WARP:D3D_DRIVER_TYPE_HARDWARE,
            nullptr,0,&level,1,D3D11_SDK_VERSION,&dev,nullptr,&ctx));
        ComPtr<ID3D11ComputeShader> cs;
        check(dev->CreateComputeShader(nisCode,sizeof nisCode,nullptr,&cs));
        ctx->CSSetShader(cs.Get(),nullptr,0);
        D3D11_BUFFER_DESC b{};
        b.ByteWidth=sizeof(NISConfig); b.BindFlags=D3D11_BIND_CONSTANT_BUFFER;
        check(dev->CreateBuffer(&b,nullptr,&constants));
        ctx->CSSetConstantBuffers(0,1,constants.GetAddressOf());
        D3D11_SAMPLER_DESC s{};
        s.Filter=D3D11_FILTER_MIN_MAG_MIP_LINEAR;
        s.AddressU=s.AddressV=s.AddressW=D3D11_TEXTURE_ADDRESS_CLAMP;
        s.ComparisonFunc=D3D11_COMPARISON_NEVER; s.MaxLOD=D3D11_FLOAT32_MAX;
        s.MaxAnisotropy=1;
        ComPtr<ID3D11SamplerState> sampler;
        check(dev->CreateSamplerState(&s,&sampler));
        ctx->CSSetSamplers(0,1,sampler.GetAddressOf());
        input=texture(w,h,D3D11_BIND_SHADER_RESOURCE);
        auto filter=texture(2,64,D3D11_BIND_SHADER_RESOURCE,coef_scale);
        auto usm=texture(2,64,D3D11_BIND_SHADER_RESOURCE,coef_usm);
        UINT slot=0;
        for(auto t : {input.Get(),filter.Get(),usm.Get()}) {
            ComPtr<ID3D11ShaderResourceView> view;
            check(dev->CreateShaderResourceView(t,nullptr,&view));
            ctx->CSSetShaderResources(slot++,1,view.GetAddressOf());
        }
        output=texture(W,H,D3D11_BIND_UNORDERED_ACCESS);
        staging=texture(W,H,0);
        ComPtr<ID3D11UnorderedAccessView> dest;
        check(dev->CreateUnorderedAccessView(output.Get(),nullptr,&dest));
        ctx->CSSetUnorderedAccessViews(0,1,dest.GetAddressOf(),nullptr);
    }

    bool render(const BYTE* src, BYTE* dst, float amount) {
        NISConfig cfg{};
        if(!NVScalerUpdateConfig(cfg,amount,0,0,w,h,w,h,0,0,W,H,W,H)) return false;
        ctx->UpdateSubresource(constants.Get(),0,nullptr,&cfg,0,0);
        ctx->UpdateSubresource(input.Get(),0,nullptr,src,w*4,0);
        ctx->Dispatch((W+31)/32,(H+23)/24,1);
        ctx->CopyResource(staging.Get(),output.Get());
        D3D11_MAPPED_SUBRESOURCE m{};
        if(FAILED(ctx->Map(staging.Get(),0,D3D11_MAP_READ,0,&m))) return false;
        for(UINT y=0;y<H;++y) memcpy(dst+y*W*4,static_cast<BYTE*>(m.pData)+y*m.RowPitch,W*4);
        ctx->Unmap(staging.Get(),0);
        return true;
    }
};
#define API extern "C" __declspec(dllexport)
API Scaler* nis_create(UINT w,UINT h,UINT W,UINT H,int test) {
    try {
        auto p=std::make_unique<Scaler>();
        p->w=w; p->h=h; p->W=W; p->H=H;
        p->init(test!=0);
        return p.release();
    } catch(...) {return nullptr;}
}
API int nis_frame(Scaler* p,const BYTE* src,BYTE* dst,float amount) {
    return p && p->render(src,dst,amount);
}
API void nis_free(Scaler* p) { delete p; }
