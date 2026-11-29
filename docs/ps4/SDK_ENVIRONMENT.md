# PS4 SDK environment

Status date: 2026-11-28.

## Audited installation

- SDK release: 12.508.041 (`SCE_ORBIS_SDK_VERSION` `0x12508041`).
- Expected environment variable: `SCE_ORBIS_SDK_DIR`.
- Current interactive shell: the variable may be unset; set it for each
  configure or build command that can trigger CMake regeneration.
- Host: x86-64 Linux.
- Installed SDK host tools: Windows x86-64 PE executables.
- The installed SDK host tools are Windows PE executables. In the current
  workspace, `/tmp/eidos-build-tools/bin` and the SDK host wrappers provide a
  Proton-based route to invoke the official compiler tools from Linux. The
  official `orbis-wave-psslc.exe` has successfully compiled PSSL shaders here.
  This is a build-host arrangement; it does not add a compatibility runtime
  to the Orbis application.
- Target tree: present (headers, common graphics headers, libraries, modules,
  SDK implementation sources, and a limited installed sample set).
- The user-provided SDK distribution archive also contains the official
  SDK 12.508 samples archive and a Publishing Tools 4.12 installer. The sample
  archive includes GNM/GNMX examples such as `api_gnm/basic-sample` and
  `tutorial_graphics_programming/basic_quad`, plus AudioOut streaming and
  user-service samples. They were inspected as references; sample source and
  assets have not been copied into this repository.
- Publishing Tools are not installed or found on `PATH` in this Linux
  environment. The SDK distribution contains their Windows MSI installer.

The official tools are not native Linux executables. Their successful use on
this host depends on the existing Proton wrappers and should not be confused
with a supported Sony Linux toolchain. The target application remains native
Orbis x86-64; no host compatibility layer becomes a runtime dependency.

Run the non-confidential audit with:

```text
python tools/ps4/check_sdk.py --sdk <official-sdk-root>
```

The checker reports component presence and executable format. It does not
copy, hash, or print proprietary SDK contents.

## Required environment for an SDK build

1. Set `SCE_ORBIS_SDK_DIR` to the SDK root (the directory containing
   `host_tools` and `target`) whenever configuring or building. A cached
   `ORBIS_SDK_ROOT` does not replace this toolchain environment check during
   CMake regeneration.
2. Set `ALETHEIA_ROOT` explicitly to the clean pinned dependency when
   regenerating the existing build.
3. Use CMake and Ninja from `/tmp/eidos-build-tools/bin` in this workspace;
   the wrappers provide the installed CMake/Ninja and Proton-based SDK host
   tool invocation.
4. Install the official Publishing Tools before packaging.
5. Keep ROMs, extracted assets, SDK material, and credentials outside Git.

## PSSL source compatibility notes

The official Orbis PSSL compiler accepts the shared HLSL only after selecting
PSSL-specific declarations and semantics. Use `ConstantBuffer Name :
register(b0)` for PSSL constant buffers; Vulkan's `cbuffer` with `spaceN` is
not valid PSSL syntax. PSSL's explicit texture LOD method is `SampleLOD`, not
`SampleLevel`. Map system semantics such as position, vertex ID, color
outputs, and depth output to their PSSL spellings before declaring the
structures that use them; a late macro can compile while leaving a D3D
semantic in the shader and produces warnings or missing outputs. Current
shared shader wrappers keep these target-specific differences behind
`EIDOS_PSSL`.

When a shader target compiles but warns that no position is written, treat it
as a shader defect: a zero-filled position is not a usable fullscreen pass.
Warnings about unused fragment parameters in a depth-only draw can be
intentional, but check the emitted target/depth outputs and pipeline state.

The current branch has successful official PSSL shader compiles and a prior
Orbis application link recorded in `ENGINEERING_LOG.md`. This does not prove
package conversion, package installation, or hardware rendering.
