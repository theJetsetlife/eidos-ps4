// engine/platform/shaders/canvas.hlsl -- the interface canvas (plat_gl.c's
// k_fsu): straight RGBA, sampled nearest, blended over what is there by the
// pipeline (source alpha).  The vertex shader is present.hlsl's.

#ifdef EIDOS_PSSL
#define SV_Position S_POSITION
#define SV_Target0 S_TARGET_OUTPUT0
#endif

struct VSOut
{
    float4 pos : SV_Position;
    float2 uv : TEXCOORD0;
};

#ifdef EIDOS_PSSL
Texture2D<float4> ctex : register(t0);
SamplerState smp : register(s0);
#else
[[vk::combinedImageSampler]] Texture2D<float4> ctex : register(t0, space2);
[[vk::combinedImageSampler]] SamplerState smp : register(s0, space2);
#endif

float4 fs_main(VSOut i) : SV_Target0
{
    return ctex.Sample(smp, i.uv);
}
