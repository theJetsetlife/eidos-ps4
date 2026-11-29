# PS4 port architecture

## Current renderer status (2026-11-29)

The paragraphs below describe the compatibility architecture and design intent;
they are not a claim that production rendering is complete. At release
`e5497b592d7583f563d63f0a64f8b50e9fde0bc9`, an experimental path can
record supported game 3D snapshots and compose them through the upstream GPU
2D layer shader. Eligible frames can defer CPU 3D rasterization and main-screen
2D composition, retaining CPU reconstruction during migration for unsupported
frames, capture, failed commands, and parity validation;
valid scene-less battle backdrops also defer and render their sky-color clear
on the native path, with matching CPU reconstruction;
the secondary screen still uses CPU composition. The per-frame CPU-skip state
is cleared after output. Unsupported features, capture, missing resources,
recording/composition errors, and unsupported mapped battle passes remain on
fallback. A bounded subset records sky and opaque mapped backdrop draws with
textures/mips, UV animation, camera/billboard/bob transforms, fog, sprite
depth/fog, stencil-constrained front occlusion, and shared-planner leaf depth
ordering. Leaf depth is compile-only and unverified on hardware.

The current PS4 source selects this path by default and offers
`--ps4-compat-renderer` as an explicit diagnostic override. This source change
compiled in the boot unit and linked with the full all-overlay graph using the
clean pin and official SDK 12.508.041. ELF SHA-256 is
`6db48dc7121641b01d71eb8081a25875e6a96f2f66067654f45ce1e2909a518c`. It has
not been run on hardware. The
d8 log described below predates it. This is not evidence of physical GPU
activation or correctness.
The latest user-supplied hardware log for clean Eidos `d8b8680` and clean
pinned Aletheia `995615a` selects `GNMX-DS-composite source=default` in all
seven launches, and GNM submissions were display-only. It does not validate
the current source selection.
Keep CPU reconstruction for unsupported content, capture, command failures,
and parity validation during the migration. The long-term target is native
rendering; remove compatibility presentation only after native pixel coverage,
resource ownership, synchronization, and failure handling match. Measure
requested and selected paths, categorized fallbacks, resource allocation and
residency, accepted submissions, GPU execution, synchronization, and actual
presentation separately. CPU raster/composition time reduction alone does not
prove a displayed-FPS improvement.

Mapped scene rendering is experimental and incomplete: front-only maps and
translucent draws still fall back. Sprite-key matching, sprite depth remapping,
and optional sprite fog are represented in native game draw uniforms. A
stencil-constrained map front-cover pass with depth clearing and shared-planner
leaf depth ordering are implemented, with compile evidence only. Full map
ordering and GPU pixel parity remain unverified. The
user-reported battle initialization failure is a separate
unresolved behavior until traced to an actual violated invariant; do not
assume it is itself a 3D rendering defect.

The shared battle camera/projection matrix now lives in
`engine/world/bmap.h::bmap_battle_view_matrix`; the OpenGL and SDL GPU desktop
backends use it. `test_bmap_matrix` checks the full transform without game
data. This prevents desktop backend drift and provides a reusable matrix
primitive; it does not constitute PS4 backdrop rendering or battle support.

The correct next method is shared-subsystem and evidence driven: verify exact
Eidos/Aletheia revisions and build provenance; trace an observed failure to its
shared contract; check upstream behavior; establish the defect with source,
compiler, real-resource, or focused runtime evidence; fix one coherent defect
class; validate affected consumers and fallback; then record the evidence.
LP64 object representation, ownership and allocation correctness must be
considered together with native 2D/3D state and GPU resources. Do not make a
package or replay gameplay to check a source correction before the whole audit
is complete. See [agent handoff](AGENT_HANDOFF.md) for constraints and state.

The PS4 target keeps Eidos's existing three functional layers:

1. Aletheia game C compiled directly to native Orbis x86-64.
2. Eidos's NitroSDK/DS-hardware compatibility layer and static overlay closure.
3. A dedicated PS4 platform/presentation backend using official SDK services.

The current compatibility presentation is connected to the Eidos frame hook.
It composes both DS engines into their 256×192 RGBA images, uploads them into
alternating 512×192 Garlic textures, and uses a point-sampled PSSL shader to
place both screens at 3× scale in a 1920×1080 GNM target. This exercises game
frame upload and GPU presentation, while source detail remains at DS resolution.
It is an explicit compatibility diagnostic and does not meet native-detail
1080p rendering acceptance. The production renderer must draw game layers and
enhanced assets at output resolution.

This intermediate screen upload does not meet the release rendering criteria.
The enhanced edition must render game geometry, enhanced sprites, textures,
and composition into genuine 1920×1080 targets through GNM/GNMX and PSSL.
See [enhanced-edition acceptance criteria](ACCEPTANCE_CRITERIA.md).

The release presents one unified 16:9 screen. Preserve the two virtual DS
graphics engines wherever game semantics depend on them; composition and
controller navigation adapt their outputs into the single-screen experience.
Preserve original camera direction, cinematics, palettes, geometry, animation,
and Generation V's animated Pokémon sprites. Asset overrides remain optional,
reversible layers above user-imported originals, never destructive rewrites.

Audio uses the original sequencer and simulation clock with a target 48 kHz
stereo output path. Enhanced interpolation, resampling, mixing, and optional
instrument replacements must preserve arrangement, tempo, synchronization,
instrument character, and loop boundaries. A classic mode provides comparison
with original synthesis. Neither mode may advance game simulation at the
presentation rate.

The initial Orbis backend reuses the game's existing per-DS-frame 32768 Hz
PCM rendering on the simulation thread, resamples to 48 kHz with retained
cubic-interpolation history, and delivers 512-frame S16 stereo blocks through
a bounded queue to a dedicated AudioOut worker. Queue pressure drops audio
blocks instead of blocking the game thread; simulation continues at its
original cadence. An empty queue is filled with silence and counted as an
underrun. This implementation still needs a Sony-toolchain build, hardware
timing checks, dynamic volume control, and the requested classic/enhanced
comparison mode.

The PS4 boot halt hook polls the SDK SystemService execution status before
advancing the DS frame. Background execution holds the game simulation,
quiesces the AudioOut worker and discards queued presentation samples; resume
retains the resampler's last-sample history and refreshes the GNM submission
boundary. This lifecycle source has only host syntax evidence against SDK
headers; system-service timing, suspend/resume, controller revalidation and
audio recovery remain target checks.

The PS4 SaveData adapter mounts two application-owned per-user directories.
The save mount requests 256 SDK blocks (8 MiB) and remains the destination for
original game saves. A separate game-data mount requests the SDK's documented
maximum of 32,768 blocks (1 GiB); it holds the user's import and extracted
assets. The PS4 boot now routes ROM data through Eidos's existing known-ROM
verifier and atomic extractor, with progress and Circle-button cancellation.
By default it looks for `roms/pokemon.nds` under the data mount. A
development launcher may pass `--rom` for a path the application can access.
Missing data and import failures use the SDK message dialog. Game save bytes
and DS checksums remain
owned by the original serialization, including the existing temporary-file,
sync, and replace sequence. A general file browser, suspend/recovery policy,
package identity and permissions, console persistence, and power-loss
behavior still require target verification.

PS4 code is selected by `PS4`/`EIDOS_PLATFORM_PS4` and lives under dedicated
platform, renderer, shader, build, and packaging paths. Desktop, Switch, and
Vita behavior must remain unchanged when the PS4 toolchain is not selected.

`engine/platform/ps4/video_ps4.cpp` owns a reusable 16:9 VideoOut scanout
surface: it allocates and registers double buffers, waits before returning a
CPU-writable back buffer, submits paced flips, and releases resources in
reverse order. The standalone `tests/ps4/minimal` target links an official
GNMX vertex/pixel shader path that draws a flat-color triangle using the PS4
snapshot vertex format into the 1920×1080 scanout target. The official SDK
build compiles and links this diagnostic plus all seven offline PSSL programs;
it has not been run on hardware. This diagnostic draw does not implement the
game's polygon state, depth, textures, or composition. The game's PS4-only boot
path now allocates DS screen
buffers, installs a render hook, composes each frame through Eidos's existing
software DS compositor, and sends both screens to the scanout buffers. Its
CPU-side nearest-neighbour copy is explicitly a diagnostic view, not the
production renderer. The default both-screen presentation stacks the top
screen over the bottom, centered in 1920x1080; each 720x540 screen keeps the
DS's 4:3 aspect ratio. The touchpad click cycles top-only, bottom-only, and
both. SDK-header syntax checks pass on the current Linux host;
the Sony compiler cannot execute here, and hardware output remains unverified.

The SDK-dependent input and video sources are grouped in the PS4-only
`eidos_platform_ps4` static target. The minimal diagnostic links this target
through the same platform-link helper intended for the game executable; it no
longer compiles duplicate copies of those backend sources into its own target.

The isolated DualShock 4 adapter maps Cross/Circle/Triangle/Square to DS
A/B/X/Y, L1/R1 and analog L2/R2 to DS L/R, Options to Start, and L3 to Select
(avoiding system-reserved buttons). Its left stick also synthesizes DS
directions with an adjustable threshold around the SDK's 128 center; raw left
stick directions drive the original keypad, touchpad coordinates map to the
DS bottom screen, and right-stick movement while R3 is held supplies a virtual
stylus fallback. The game loop samples this input immediately before the
original DS input frame. SDK compilation and physical-controller behavior
remain unverified.
