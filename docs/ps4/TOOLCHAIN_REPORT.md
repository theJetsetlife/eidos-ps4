# Orbis toolchain report

## Revisions

| Component | Revision |
|---|---|
| Eidos | `9b52ea7a99d6909ddf8a531f5b86a4a47cc749ec` |
| Aletheia pin / HEAD | `f15bb66a81bd0d234dece1e9111eefd6ba4c5954` |
| Kenon | `3324b082493002108e4648ddc7162ff03c683f20` |
| Orbis SDK | 12.508.041 (`0x12508041`) |

Eidos's authoritative Aletheia pin exactly matches the checked-out Aletheia
HEAD. At the time of this report refresh, the Aletheia worktree has 24 modified
tracked files. Builds that read this checkout therefore do not reproduce a
clean-tree build at the pinned commit; CMake warns when it detects this state.
Do not treat that warning as a pin mismatch.

## Verified tools

The SDK contains the official Orbis C/C++ compiler drivers, assembler,
archiver, ranlib, linker, object inspection tools, and
PSSL compiler. The compiler identifies the target family as
`x86_64-scei-ps4`; official projects invoke the Orbis compiler driver directly
and do not pass a desktop Clang target/sysroot substitution.

The CMake toolchain therefore:

- selects only official `orbis-*` tools;
- marks the target as `Orbis`, x86-64;
- restricts library/include/package discovery to the SDK target tree;
- makes try-compiles static-library-only so CMake never executes a target;
- uses the baseline x86-64/SSE2 ISA and explicitly avoids AVX;
- leaves optimization conservative until target correctness is demonstrated.

`CMakePresets.json` provides PS4 Debug, Release, RelWithDebInfo, Diagnostics,
Game Debug, and Game Release presets, plus Host Tools. The diagnostic presets
select `eidos_ps4_minimal`; the two game presets select `eidos_boot` with the
game source tree and all overlays. Set `SCE_ORBIS_SDK_DIR` before configuring
a PS4 preset. The configured Linux environment invokes the SDK's Windows tools
through wrappers.

## Installed sample and API evidence

- Target includes are `target/include` and `target/include_common`.
- Target libraries are under `target/lib`.
- The installed `target/samples` tree is partial, but the user-provided SDK
  distribution contains the official 12.508 sample archive. It includes GNM
  `api_gnm/basic-sample` and `tutorial_graphics_programming/basic_quad`, plus
  AudioOut stream and user-service samples. These were inspected as references;
  proprietary sample source and assets remain outside this repository.
- Installed VideoOut/GNM/GNMX headers and GNMX implementation sources expose
  the APIs used by the diagnostic and the fullscreen-quad helper. Header
  documentation specifies that `GfxContext` requires caller-provided CUE heap,
  DCB and CCB buffers, recommends at least 64 CUE ring entries, and provides
  `submitAndFlip`. The fullscreen helper sets an embedded vertex shader and
  draw state; the caller must bind the pixel shader. These declarations are
  API evidence, not a sample build or runtime result.
- CPU-written display memory requires the GNM cache-visibility operation
  before scanout.
- The installed `orbis-bin` tool rejects FSELF output for this target. Both
  PS4 build targets emit Orbis ELF files.
- Official Publishing Tools 4.12 runs on the build host. A Sony-signed
  package still needs an authorized target and publishing project.
- `tools/ps4/make_fpkg.sh` builds a fake-signed test PKG from the SDK ELF
  (`docs/ps4/PACKAGING.md`). The diagnostic PKG passes PkgTool validation.

## Current build result

The table below records an earlier toolchain investigation and is retained as
historical evidence. A later 2026-11-28 isolated build used the configured
wrappers with SDK 12.508: official CMake compiled and embedded all seven PSSL
programs, built `eidos_platform_ps4`, and linked the minimal diagnostic ELF.
The ELF was 618,324 bytes (SHA-256
`ab2199325c28b3d77532d9daf25ab9218aa6b440d2b7e39a33bba80aad4a45d7`). This
does not establish a full game ELF, FSELF/package build, or hardware runtime.

| Stage | State |
|---|---|
| SDK compiler | Produced an x86-64 Orbis object |
| PSSL | Compiled all four shaders with `sce_vs_vs_orbis` and `sce_ps_orbis` |
| ROM-independent diagnostic | Linked `eidos_ps4_minimal.elf` against the official SDK with Aletheia and data paths absent |
| Full game debug ELF | Linked against the official SDK with the external Aletheia worktree and no ROM data directory |
| Official package | Publishing Tools 4.12 diagnostic PKG, `img_verify` 0 errors; install unverified |
| Test package | Fake-signed diagnostic PKG built and validated; install unverified |
| Hardware | Pending a PS4 that accepts fake-signed packages |

Proton ran the official Windows SDK executables on the build host. The
generated binary targets Orbis x86-64 and uses native SDK services.
