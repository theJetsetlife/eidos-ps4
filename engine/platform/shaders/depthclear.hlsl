// engine/platform/shaders/depthclear.hlsl -- the depth set to the clear
// plane's over a rectangle (the backdrop's front pass clears it over the
// Pokemon's boxes: plat_gl3d.c front_depth_clear, a scissored glClear
// there).  The pipeline writes the depth and the depth target only.  The
// vertex shader is present.hlsl's.

#ifdef EIDOS_PSSL
#define SV_Position S_POSITION
#define SV_Target0 S_TARGET_OUTPUT0
#define SV_Target1 S_TARGET_OUTPUT1
#define SV_Target2 S_TARGET_OUTPUT2
#define SV_Depth S_DEPTH_OUTPUT
#endif

struct VSOut
{
    float4 pos : SV_Position;
    float2 uv : TEXCOORD0;
};

#ifdef EIDOS_PSSL
ConstantBuffer FragmentUniforms : register(b0)
#else
cbuffer FragmentUniforms : register(b0, space3)
#endif
{
    float4 p;           // the clear depth
};

#ifdef EIDOS_PSSL
struct FSOut
{
    float4 color : S_TARGET_OUTPUT0;
    float id : S_TARGET_OUTPUT1;
    float depth : S_TARGET_OUTPUT2;
    float z : S_DEPTH_OUTPUT;
};
#else
struct FSOut
{
    float4 color : SV_Target0;
    float id : SV_Target1;
    float depth : SV_Target2;
    float z : SV_Depth;
};
#endif

FSOut fs_main(VSOut i)
{
    FSOut o;
    o.color = float4(0.0, 0.0, 0.0, 0.0);
    o.id = 0.0;
    o.depth = p.x;
    o.z = p.x;
    return o;
}
