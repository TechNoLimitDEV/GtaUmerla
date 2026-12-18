// GTAPROECTOR / Coast. ReShade FX, SDR colour only, no game depth required.
texture Source : COLOR;
sampler Video { Texture = Source; };

uniform float Exposure = 0.0;
uniform float Contrast = 1.0;
uniform float Saturation = 1.0;
uniform float Warmth = 0.0;
uniform float Tint = 0.0;
uniform float Shadows = 0.0;
uniform float Detail = 0.0;
uniform float Bloom = 0.0;
uniform float Vignette = 0.0;
uniform float Grain = 0.0;
uniform float Lines = 0.0;
uniform float Split = 0.0;

void Screen(uint id : SV_VertexID, out float4 pos : SV_Position, out float2 uv : TEXCOORD)
{
    uv = float2(id == 2 ? 2.0 : 0.0, id == 1 ? 2.0 : 0.0);
    pos = float4(uv * float2(2.0, -2.0) + float2(-1.0, 1.0), 0.0, 1.0);
}

float3 sample4(float2 uv, float radius)
{
    float2 d = radius * float2(BUFFER_RCP_WIDTH, BUFFER_RCP_HEIGHT);
    return 0.25 * (tex2D(Video, uv + float2(d.x, 0)).rgb + tex2D(Video, uv - float2(d.x, 0)).rgb
                 + tex2D(Video, uv + float2(0, d.y)).rgb + tex2D(Video, uv - float2(0, d.y)).rgb);
}

float4 Grade(float4 pos : SV_Position, float2 uv : TEXCOORD) : SV_Target
{
    float3 c = tex2D(Video, uv).rgb;
    float2 axis = uv * 2.0 - 1.0;
    if (Split > 0.0) {
        float2 offset = axis * Split * float2(BUFFER_RCP_WIDTH, BUFFER_RCP_HEIGHT);
        c.r = tex2D(Video, uv + offset).r;
        c.b = tex2D(Video, uv - offset).b;
    }
    if (Detail > 0.0) c += Detail * clamp(c - sample4(uv, 1.0), -0.07, 0.07);
    if (Bloom > 0.0) c += Bloom * max(0.0, (sample4(uv, 3.0) + sample4(uv, 7.0)) * 0.5 - 0.65);
    c *= exp2(Exposure);
    c = (c - 0.45) * Contrast + 0.45;
    float luma = dot(c, float3(0.2126, 0.7152, 0.0722));
    c = lerp(luma.xxx, c, Saturation);
    c += float3(Warmth + Tint * 0.3, -Tint, -Warmth + Tint * 0.3) * saturate(1.0 - abs(luma - 0.5));
    c += Shadows * pow(saturate(1.0 - luma), 2.0);
    c *= 1.0 - Vignette * smoothstep(0.25, 1.9, dot(axis, axis));
    c *= 1.0 - Lines * (2.0 * frac(floor(pos.y) * 0.5));
    c += Grain * (frac(52.982 * frac(dot(floor(pos.xy), float2(0.06711, 0.00584)))) - 0.5);
    return float4(saturate(c), 1.0);
}
technique Coast
{
    pass { VertexShader = Screen; PixelShader = Grade; }
}
