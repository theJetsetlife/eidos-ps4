# Eidos PS4 agent handoff

Checkpoint: 2026-11-29 (America/Los_Angeles)
Project state: experimental native port; product goal remains active and
substantially incomplete.

This is the current continuity record for the next developer/agent. Read it
before changing code. It replaces the stale ownership, revision, build, and
renderer descriptions that were previously at the top of this file. The full
product requirements are in `docs/ps4/ACCEPTANCE_CRITERIA.md` and the PS4
architecture and blockers are in `ARCHITECTURE.md` and `PORTING_BLOCKERS.md`.

## Goal and operating rules

Deliver a directly executed native LP64 x86-64 PS4 implementation of Eidos
for Pokémon Black and White: original game semantics, applicable upstream
remastered presentation, native DualShock 4 input, functional graphics/audio/
saves, native GPU rendering, 1920×1080 output targeting a measured 60 FPS,
official SDK integration, and reproducible installable GoldHEN FPKG delivery.
This is not complete. Compilation, package validity, startup, a successful
intro, or a passing host suite is not a playable-product claim.

Development is now context-driven and subsystem-oriented:

1. Recover exact checkout, branch, dependency pin, build configuration, dirty
   state, generated-source origin, and current evidence before acting.
2. Begin from observed hardware or compiler/test evidence and trace the full
   shared path to the violated invariant. Use verified upstream Eidos behavior
   and source as a reference when unsure; do not guess.
3. Separate dependency/build provenance defects from engine defects. A dirty
   or off-pin Aletheia build cannot prove an Eidos engine regression.
4. Use scanners to find candidates, then establish each defect from source,
   compiler layouts, runtime data, or a focused reproduction. Fix coherent
   shared defect classes, not symptoms and not speculative global inventories.
5. Preserve matched ARM sources, serialized DS formats, game semantics, and
   correct prior work. Native mutable objects, pointers, handles, extents,
   alignment, lifetimes, and GPU resources must use native representations.
   LP64 correctness and the 2D/3D rewrite are one integration concern.
6. Validate the changed invariant at the smallest useful level, then cover
   representative real consumers and fallback paths. Use actual original game
   resources where the defect concerns assets. Do not replay gameplay simply
   to see whether a fix worked; use source-derived checks, host harnesses,
   real-resource tests, compiler evidence, and captures/logs already supplied.
   Request a user hardware run only when physical behavior is the remaining
   evidence gate.
7. Record implementation separately from compile, link, package, hardware,
   gameplay, and performance validation. Counters for command recording are
   not GPU execution; engine frame counts are not displayed FPS.
8. Commit coherent completed checkpoints on the existing `release` branch and
   push that branch when authorized. Do not create branches or pull requests.

Do not produce another package until the complete source/regression audit has
ended. Do not replay the game or manufacture a hardware test merely to check a
fix. The user's current intent is systematic engine work, centered on 2D/3D
and LP64, and battle initialization. No console upload/install or port-9090
connection is authorized. Do not connect to console port 9090 under any
circumstances. Never destroy, overwrite, or experiment destructively on the
user's ROM, extraction, or saves. Keep proprietary assets and SDK material out
of Git and distributable artifacts.

The master implementation goal has since been resumed. Continue its current
priorities; this handoff is not a stop instruction.

## Authoritative state at checkpoint

- Repository: `https://github.com/theJetsetlife/eidos-ps4`
- Active checkout: `/home/majorxghost/eidos-ps4`, local branch
  `port/ps4-orbis-sdk1250`, HEAD `555855d507dcda902a5176d90a81fc93f109e24f`.
  `origin/release` points to that same revision. The user requires pushes only
  to `release`; push explicitly as `git push origin HEAD:release`, without PRs.
  The local `release` branch belongs to the separate worktree below and is
  stale; do not check it out or modify that worktree.
- Preserve the existing untracked `.claude/`, save archive, and bundle files in
  the active checkout. Do not clean, reset, or overwrite them.
- `/home/majorxghost/eidos-ps4/.claude/worktrees/game-pkg-and-dev` is a
  separate `release` worktree at `98fa019`, behind the remote. Do not edit it.
- Other worktrees include `/home/majorxghost/eidos-release-build` at detached
  `af885df`, `/tmp/eidos-itemmenu-review` at detached `189edef`, and
  `/tmp/eidos-upstream-integration` at detached `b8f9fed`. They are not the
  authoritative release worktree; inspect before use and preserve their state.
- Aletheia dependency: `/tmp/aletheia-upstream-integration`, intended clean pin
  `995615a30f1b1d47109d435a7cb355983ec32e18`. Verify clean status and exact
  revision before every integration/build claim. A PS4 configure guard rejects
  dirty/off-pin dependencies unless the explicit development override is used.
- Upstream reference: `https://github.com/Project-Holon/eidos`; confirm and
  record exact revision for comparisons. Do not infer upstream behavior from
  memory.
- SDK: Sony Orbis 12.508.041 at `/tmp/eidos-orbis-sdk-zvjgnvre`; tools under
  `/tmp/eidos-build-tools/bin`. `/tmp/eidos-lp64-audit-build` is configured
  with the official Orbis C/C++ compilers, `PS4=ON`, and the clean pinned
  Aletheia tree above. Its incremental `eidos_boot.elf` build linked revision
  `555855d`; build provenance labels the Eidos tree dirty because preserved
  untracked user artifacts exist. Confirm provenance on future builds.
- No FPKG was made in this checkpoint. Package creation is intentionally
  deferred until the full audit ends.

## What is implemented and what it proves

The game executes as native LP64 x86-64. It is not a DS emulator. Original DS
serialized records remain DS-width; native runtime data and pointers require
explicit adaptation. The generators `tools/dsaddr.py` and `tools/ovlink.py`
provide those adaptations while preserving matched sources. Earlier fixes
addressed compiler-proven variadic ABI boundaries, native allocation extents,
uninitialized locals, renderer state ownership, singleton pointer storage,
and other verified LP64 defects. Consult the chronological
`ENGINEERING_LOG.md`; do not reapply those changes blindly.

PS4 has native GNM/GNMX scanout, PSSL shader build/loading infrastructure,
GNMX game-frame targets and experimental game geometry/2D submission. The
diagnostic flat triangle is not production rendering. At this checkpoint:

- Experimental native 3D snapshots can be recorded and composed with the
  upstream 2D layer shader for eligible frames. This route is opt-in via
  `--ps4-native-3d` or `/data/eidos/native-3d.enable` containing byte `1`.
- Supported-frame CPU 3D rasterization can be deferred and reconstructed from
  snapshot data as fallback. Unsupported snapshot features, mapped battle
  backdrop features outside the experimental subset, capture, and failure
  cases retain/use CPU output. Valid
  scene-less battle backdrops use a sky-color clear and have matching CPU
  reconstruction if native submission falls back.
- The main-screen CPU 2D composition can be deferred for eligible native
  frames; the other screen retains CPU composition. Skip state is scoped to
  one output frame. Failed native composition restores CPU work.
- These are experimental integrations, not proof of GPU pixels, complete
  renderer fidelity, reliable activation on hardware, or lower displayed frame
  time. No physical validation of these specific changes is recorded here.
- A new experimental path records sky plus opaque mapped `BmapScene` draws,
  including tiled texture mip chains, UV animation, camera/billboard/bob
  transforms, fog, and the shared backdrop camera transform. Game polygons
  matched by upstream texture/palette keys now receive the mapped sprite depth
  and optional weather fog. An opaque map front pass now clears depth in sprite
  bounds and redraws map pixels in front of matching game pixels using the
  shared stencil target. The shared `bmap_leaf_plan` now drives depth-only
  passes that move under/over leaves around matching sprite polygons and
  restore under leaves before later non-sprite polygons. Native preflight
  still rejects front-only maps and translucent draws. Leaf ordering,
  occlusion, GPU pixels, visual parity, and performance have compile/source-
  comparison evidence only and have not been runtime-validated. Scene-less
  sky-color backdrops remain supported. There is no complete native battle-map
  renderer.
- The composition lifecycle now initializes the shared game shaders on
  2D-only frames and allocates composition uniforms after context reset. A
  fallback-readiness defect was just corrected: the compatibility helper no
  longer marks an intermediate draw complete; public standalone draws and the
  fully composed frame own that transition. This latest correction compiled
  and linked but has no regression or hardware validation yet.
- Production shader coverage, secondary-screen path, resource correctness,
  and true native-detail 1080p rendering remain incomplete.

Previous source/host validation includes focused `test_g3dhw`, `test_hwcompose`,
`test_gpu2d` against Vulkan, and original-resource starter tests. Treat each
result according to its recorded revision and fixture. Synthetic fixtures do
not prove original resource paths. Never count skipped/disabled tests as
passing. Read exact commands and results in `ENGINEERING_LOG.md`.

## Current physical evidence and unresolved product behavior

The latest supplied hardware validation identifies Eidos revision
`af885dfbf584f0da100c1798e1e5b3ef9973bacf`; provenance showed Aletheia
`f15bb66` with a dirty worktree, unlike the previously validated clean pin
`995615a`. Its observations must not be attributed to the pinned integration
without equivalent evidence. User-reported behavior includes progression
through the gift box, starter choice/confirmation, and pre-battle dialogue;
starter silhouettes/black rectangles; incomplete secondary screen; very slow
3D in intro and boy/girl selection; and battle not initializing in a prior
reported scenario. Neither battle initialization nor intro/selection 3D lag is
fixed or proven fixed at this checkpoint.

Hardware profile from that run: software raster peak 239.72 ms, slow-interval
average 17.94 ms, main 2D average up to 10.60 ms, roughly 30 engine frames/s
in a slow interval; `ps4rec3d`, `ps4rec2d`, and reported VRAM are zero. These
are the user's recorded values; engine throughput is not a confirmed display
FPS, and counters may not be additive. The evidence strongly motivates
renderer activation/provenance and native work measurement before any CPU
render removal. SaveData mount failure persists (`0x809f000f` in supplied
reports); file sync reported `errno 9` in earlier logs. Save durability is
unverified.

Earlier PS4 hardware reached the opening/bedroom with music. This does not
establish current code behavior. Starter resource investigations found that
the game intentionally uses selected full-color and unselected dark palette
pairs; original Black/White archives and decoded assets were tested. A shared
affine direct-color bitmap OBJ omission caused a real starter-selection
rendering defect and was corrected in the compositor. Additional opaque
rectangles/secondary-screen concerns remain; do not assume one defect explains
all symptoms. Resource tracing must cover archive lookup through allocation,
palette, registration, animation, visibility, draw submission, composition,
and destruction.

## Current technical lead

The release branch is at `371dcaee986b2c2022ae3c07b6badd8483a2f2c6`,
also confirmed at `origin/release`. A focused host battle-only run on the
current worktree and clean pinned Aletheia `995615a30f1b1d47109d435a7cb355983ec32e18`
reached overlay 93 sequence 2 with non-null `BtlMain.server`, `viewCore`, and
`tick`. This shows that the debug path's battle setup task completes and the
main battle loop starts. It does not exercise the story event's
`GAME_EVENT_CallProc` handoff or prove the battle's visible graphics, actual
gameplay, or PS4 behavior.

The trace initially read `BtlMain.task` at DS offset `0x450`. The native LP64
layout moves it to `0x6b0` (`sizeof(BtlMain) == 0x6f0`; `tick` at `0x6d8`). The
existing `tools/dsaddr.py` transform already changes the allocation and clear
in `btl_main.c` to `sizeof(*main)`, so this audit found no allocation defect.
The corrected opt-in trace is in `engine/ui/ui.c`. Future host battle runs must
set `BW_SAVE_DIR` to an isolated directory; a previous run created only an
empty default-profile lock, which was removed.

The story event source calls `GAME_EVENT_CallProc` for overlay 93 at battle
task state 3. `GAME_EVENT_CallProcSeq` calls `GAMESYSTEM_CallProc` and waits
for the proc to finish. This source inspection does not establish which state
the reported story run reached. The next battle task is to trace that real
handoff with existing evidence or an isolated host path. Separately, continue
native battle map rendering; every mapped-scene feature outside the current
experimental opaque subset must retain CPU fallback.

The host `EIDOS_EVENT_LOG` now includes each event node's identity, sequence
state, and work pointer along with callback offsets. It exposes state changes
that the previous function-only logger missed. This logger is part of the host
SDL interface target and is not compiled into the native PS4 boot target.

Current native preflight in `engine/platform/ps4/video_ps4.cpp` accepts a
bounded subset of mapped scenes and rejects unsupported features. The native
backdrop draws opaque scene geometry before the game's polygons, maps matching
sprite polygons to backdrop depth, and records stencil-constrained map
front-occlusion and shared-planner leaf-depth passes. These passes have
compile/source-comparison evidence only. Front-only scenes and translucent
draws remain unsupported. Native
snapshot conversion in `engine/platform/ps4/snapshot_vertices_ps4.c` does not
implement the full `BmapScene` contract. Desktop reference paths are around `bd_draw` in
`engine/platform/plat_sdlgpu3d.c` and `backdrop_matrix`/draw code in
`engine/platform/plat_gl3d.c`. Shared battle types are in
`engine/world/bmap.h`; the desktop backdrop shader is
`engine/platform/shaders/backdrop.hlsl`. A complete PS4 implementation must
preserve scene/map geometry, textures, sky/clouds, fog, sprite depth/cover,
translucency, front passes, leaves, ordering, and resource lifetime; do not
remove the rejection guard until those semantics are implemented or a
correctly validated alternative exists.

## Next work sequence

1. Continue from the current release-derived active checkout. Preserve sibling worktrees
   and untracked user artifacts. Recheck `origin/release`, Aletheia, and build
   provenance before each build/push.
2. Add focused regression evidence for intermediate-frame readiness and
   backdrop depth/front/leaf passes, then continue the battle initialization path:
   field encounter transition, battle overlay/link closure, startup ordering,
   allocations and native ABI. Use source and existing logs/harnesses, not a
   new package or a gameplay replay. Determine whether the failure is a battle
   init defect, renderer/backdrop fallback, dependency mismatch, or more than
   one issue. Compare equivalent upstream source/state where useful.
3. Continue 3D/2D work by establishing renderer-selection invariants and
   instrumentation: requested vs selected backend, fallback reason, GPU
   allocations and residency, command submission acceptance, GPU duration,
   and presentation. Use existing PS4 diagnostics and source tests; make values
   truthful and bounded. Keep CPU reference/fallback until correct native
   output is proven on hardware.
4. Complete shared native rendering in semantic slices: battle map/backdrop,
   supported world geometry, actual original-resource sprite/palette paths,
   both virtual screens and final composition. Differentially validate against
   existing CPU output and real user-provided game resources. Do not hardcode
   a missing image or bypass unsupported features.
5. Continue reviewed LP64 batches in conjunction with graphics: compiler
   layout, pointer widths, allocation extents, array strides, global storage,
   initialization, ownership/lifetime, and cross-unit prototypes. Candidates
   are not defects until verified. Preserve DS serialization and matched ARM
   inputs.
6. Add/maintain focused regression checks that run actual production code and
   use original resources for graphics questions. Validate representative
   related consumers and fallback/capture paths. Do not require replaying the
   game for each correction.
7. Keep docs/log/provenance current in the same checkpoint. Only after the
   full source/regression audit ends may a package be built. Physical testing
   then must report exact revisions, artifact hash, backend activation,
   measured GPU/CPU/presentation timings, and the specific scenario tested.

## Evidence references and privacy

- Current state: `ENGINEERING_LOG.md`, `ARCHITECTURE.md`,
  `PORTING_BLOCKERS.md`, `DEPENDENCY_MATRIX.md`, and
  `ACCEPTANCE_CRITERIA.md`.
- LP64/generator evidence: `docs/lp64.md`, `docs/pointer-width.md`,
  `tools/dsaddr.py`, `tools/ovlink.py`, and `tools/lp64/`.
- GPU 2D/3D and shader design: `docs/gpu-2d.md`, `docs/engine-2d.md`,
  `docs/engine-3d.md`, `cmake/ps4-shaders.cmake`, and
  `engine/platform/ps4/`.
- User-provided log, video, screenshots, ROM and extracted resources are
  external/private evidence. Locate current artifacts before claiming direct
  inspection. Never copy copyrighted ROM-derived content into public docs or
  Git. User ROM: `/home/majorxghost/Downloads/Pokemon - Black Version (USA, Europe) (NDSi Enhanced).nds`;
  use only locally for requested source/resource tests and never commit it.
- FTP and kernel-log services are for explicitly requested transfer/log
  inspection. Do not upload a package under the no-package-until-audit rule.
  Never connect to port 9090.

The overall goal remains open. Current work is experimental and does not meet
first-playable acceptance, renderer acceptance, battle coverage, persistence,
or physical performance acceptance.
