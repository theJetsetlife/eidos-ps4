# PS4 SDK environment

Status date: 2026-11-24.

## Audited installation

- SDK release: 12.508.041 (`SCE_ORBIS_SDK_VERSION` `0x12508041`).
- Expected environment variable: `SCE_ORBIS_SDK_DIR`.
- Current shell: the variable is not set.
- Host: x86-64 Linux.
- Installed SDK host tools: Windows x86-64 PE executables.
- The installed Proton Wine binary can run the Windows SDK tools through build-host wrappers.
- Target tree: present (headers, common graphics headers, libraries, modules,
  SDK implementation sources, and a limited installed sample set).
- The user-provided SDK distribution archive also contains the official
  SDK 12.508 samples archive and a Publishing Tools 4.12 installer. The sample
  archive includes GNM/GNMX examples such as `api_gnm/basic-sample` and
  `tutorial_graphics_programming/basic_quad`, plus AudioOut streaming and
  user-service samples. They were inspected as references; sample source and
  assets have not been copied into this repository.
- The official Publishing Tools 4.12 command was extracted from the
  supplied Windows MSI and its command list was verified through Proton.

The SDK build also supports its standard Windows host. Both build routes
produce native Orbis x86-64 output.

## Linux build quirks observed with SDK 12.508.041

- The host tools are Windows PE executables. On this Linux build host, the
  installed Proton Wine runtime runs them through the repository's build-host
  wrappers. Proton is only a host-side build dependency; the resulting ELF is
  native Orbis x86-64.
- Set `SCE_ORBIS_SDK_DIR` in the environment when configuring CMake. Having
  only `ORBIS_SDK_ROOT` in an existing CMake cache is not sufficient for the
  SDK integration and shader build setup.
- PSSL compilation rejects some otherwise accepted HLSL spellings. Use
  `ConstantBuffer Name : register(b0)` for constant buffers and `SampleLOD`
  for explicit-level texture sampling in shared shader sources.
- Put PSSL semantic compatibility macro aliases before shader declarations;
  aliases introduced later do not fix earlier declarations for the compiler.
- A clean CMake regeneration may relink all generated overlays before it
  reaches the platform target. Preserve the configured build directory for
  incremental shader and platform builds when possible.

The official `orbis-wave-psslc.exe` compiled the remaining shared PS4 shaders
with these source adjustments, and the `eidos_platform_ps4` target compiled
and linked. This confirms the shader/toolchain path; it does not establish a
package build or a hardware run.

Run the non-confidential audit with:

```text
python tools/ps4/check_sdk.py --sdk <official-sdk-root>
```

The checker reports component presence and executable format. It does not
copy, hash, or print proprietary SDK contents.

## Required environment for an SDK build

1. Use a supported Windows SDK host with the same 12.508.041 installation and
   install the SDK samples and Publishing Tools from the official distribution
   as needed.
2. Set `SCE_ORBIS_SDK_DIR` to the SDK root (the directory containing
   `host_tools` and `target`).
3. Install CMake 3.21+, Ninja, and Python 3.11+ on the host.
4. Install the official Publishing Tools before packaging.
5. Keep ROMs, extracted assets, SDK material, and credentials outside Git.

The SDK compiled and linked the ROM-independent diagnostic ELF. Package
generation and PS4 hardware execution remain unverified.

To build the standalone diagnostic with no Aletheia or game assets:

```text
cmake --preset ps4-diagnostics
cmake --build --preset ps4-diagnostics
```

The output is `build/ps4-ps4-diagnostics/eidos_ps4_minimal.elf` with the preset's
default binary directory. The diagnostic plays a one-second synthetic tone
through the 32,768 Hz stereo input and 48 kHz AudioOut path by default, so a
home-screen launch exercises audio. Pass `--no-audio` to skip it.

To build the test PKG from the same build directory:

```text
cmake --build <build-dir> --target eidos_ps4_minimal_pkg
```

This runs `tools/ps4/make_fpkg.sh` (see `docs/ps4/PACKAGING.md`).

The local full game build uses the sibling checkout as an external dependency.
Aletheia's MIT grant covers its original tools and documentation and excludes
its reverse-engineered `src/`. A publishable binary linking that code needs
a separate rights basis. The standalone diagnostic avoids that dependency.
