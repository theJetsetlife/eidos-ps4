# PS4 enhanced-edition acceptance criteria

This port preserves the original game's content, behavior, difficulty,
progression, and artistic direction. Presentation improvements must preserve
the original visual and audio identity.

## First playable build

Use the compatibility presenter to verify installation and execution on an
authorized original PS4, ROM import, a complete New Game introduction,
controllable overworld play, a Pokémon battle, menu navigation, working audio,
and a save that reloads after relaunch. Capture reproducible inputs and logs.
Retain the compatibility presenter as a reference and fallback as the
production renderer develops.

## Gameplay integrity

Preserve original battle mechanics and damage, trainer parties and AI,
encounters and catch rates, stats and move interactions, experience and
evolution, item economics, story gates, NPC behavior, collision, event
sequencing, random-number behavior, save serialization, and simulation timing.
Treat reconstructed behavior that diverges from the original game as a
compatibility defect. Use targeted regression tests and deterministic
comparisons for changes affecting shared engine behavior.

## Platform and core functionality

- Build native x86-64 reconstructed game code with official Sony SDK 12.50
  (installed revision 12.508.041); use OrbisOS and official platform services.
- Produce SDK-generated executable and application package and verify them in
  an authorized firmware 13.52 environment. Record hardware model and results.
- Use GNM/GNMX and compiled PSSL shaders. Verify DualShock 4 input, disconnection,
  reconnection, and access to every menu and former touchscreen interaction.
- Import user-supplied ROM data, preserve original calculations, random-number
  behavior, scripts, saves, and simulation timing; verify save/load and lifecycle
  recovery on hardware. No original or enhanced copyrighted assets enter public
  build artifacts without authorization.

## Final rendering and visual fidelity

- Render genuine 1920×1080 game content with one unified 16:9 presentation.
  A scaled 256×192 framebuffer, a 1080p window, or a 1080p scanout alone does
  not satisfy this gate. Inspect render-target dimensions, draw submissions,
  texture sampling, and captures from field, battle, menus, and cinematics.
- Target 60 FPS presentation with frame-time evidence on original PS4 hardware;
  compare simulation event counts and deterministic traces independently of
  presentation rate. Do not accelerate gameplay to achieve presentation speed.
- Keep both internal DS graphics engines where needed, with faithful priorities,
  windows, palettes, compositing, effects, and timing. Every interaction must
  remain accessible through the unified layout.
- Treat LP64 correctness and the native 2D/3D rework as one integration gate.
  Trace native sprite and model state through DS-format OAM, palette and VRAM
  data, then through the 2D export and 3D snapshot that GNMX consumes. Verify
  both screens, screen swaps, display capture, and fallback with focused
  subsystem tests and direct loading of original resources. Use compiler
  layouts and ownership checks for ABI fixes without requiring game replays.
- Establish correct native output and fallback on hardware before removing
  duplicate CPU work. Preserve CPU results wherever capture, an unsupported
  frame, or a failed GPU submission requires them. Measure game command
  recording, GPU execution, presentation cadence, and fallback separately.
- Enhance textures and sprites one-to-one using original assets as the artistic
  reference. Preserve colors, silhouettes, proportions, geometry, animation,
  atmosphere, camera choices, and cinematic staging. Retain animated Generation
  V Pokémon sprites. Do not replace them with 3D models.
- Preserve Generation V's interface identity. Do not substitute a generic modern
  interface, redesign the art, or introduce unnecessary camera changes.
- Provide nondestructive override lookup with original-asset fallback. Record
  source asset identity, replacement mapping, dimensions, palette/alpha handling,
  licensing, and animation frame correspondence. Compare originals and enhanced
  assets side by side at equivalent scenes and animation times.

## Audio

- Target 48,000 Hz stereo output with measured submission format and clocking.
- Retain original sequencing, arrangements, tempo, loop points, instrument
  characteristics, Pokémon cries, sound effects, and audiovisual synchronization.
- Improve interpolation, resampling, mixing, and dynamic range without changing
  composition or introducing clipping, loop seams, or timing drift.
- Support optional higher-fidelity instrument samples and faithful cry/effect
  replacements through reversible overrides. Validate pitch, envelopes, sample
  loops, voice behavior, and replacement licensing.
- Include a classic audio comparison mode. Compare the same sequence and event
  timestamps across modes; document any intended fidelity difference.
- Verify long-duration playback, pause/resume, underrun recovery, and clean
  shutdown on hardware. A sample-rate setting alone is insufficient evidence.
- Run `test_ps4_resampler` on the host to verify continuous output across
  varying game-frame chunks and one-frame calls; keep this DSP test separate
  from the required AudioOut and hardware timing evidence.

## Implementation order and evidence

Current execution constraint (2026-11-28): no GoldHEN FPKG is to be built
until the complete source and regression audit has ended. This is an active
user instruction and applies even though packaging requirements below remain
the eventual delivery gate. Do not replay gameplay solely to check each fix.
Use source-derived harnesses, compiler/layout evidence, focused subsystem
tests, original-resource tests, and already supplied captures/logs. Physical
testing is reserved for claims that require hardware evidence.

The user has reported battle initialization failure and severe 3D lag in the
intro and boy/girl selection. Neither is established as fixed. Investigate
battle initialization from the earliest transition/state divergence and keep
that analysis separate from the native battle-backdrop renderer. Its current
experimental PS4 preflight accepts a bounded opaque subset and falls back for
unsupported passes. Check exact Aletheia/Eidos provenance before comparing
hardware runs. Consult [the agent handoff](AGENT_HANDOFF.md) for the current
opt-in renderer/fallback boundary and evidence-driven workflow.

Prioritize native executable compilation, game initialization, graphics, input,
audio, and saves before extensive asset enhancement. The software-frame upload
and color-bar diagnostics remain valid intermediate milestones. They are not
release rendering acceptance evidence.

The compatibility path composes both DS engines on the CPU and presents
their framebuffers through GNM. The experimental PS4 path can record game
geometry and composite the main engine's 2D layers against native 3D in the
same frame. It retains CPU reference output for capture and fallback, and
the other engine still uses CPU-composed output. The official SDK links
this path. Physical GPU activation, rendering fidelity, and presentation
timing remain acceptance checks. Generate the GoldHEN FPKG after the entire
source and regression audit is complete.

The standalone minimal diagnostic has a separate GNMX fullscreen-quad path
that writes eight color bars through a PSSL pixel shader into a 1920×1080 GNM
render target. The official SDK compiled its PSSL shader and linked its
diagnostic ELF. Display output and hardware behavior remain unverified.

Current import staging: the app mounts a per-user 1 GiB SaveData area, stages
the existing extractor under it, and looks for `roms/pokemon.nds`; `--rom`
overrides the path in a development launcher. Known-ROM validation,
transactional extraction, progress reporting, and Circle cancellation are
connected in source. A file browser, capacity validation on hardware, and a
complete import usability test remain outstanding.

Track implementation, compilation, linking, packaging, host verification,
hardware verification, and gameplay verification separately. Final release requires
evidence across new game, battles, field movement, transitions, menus, saving,
loading, cinematics, suspension/resumption, and extended gameplay for supported
versions and languages. Current progress and unresolved failures remain in
[ENGINEERING_LOG.md](ENGINEERING_LOG.md) and [PORTING_BLOCKERS.md](PORTING_BLOCKERS.md).
