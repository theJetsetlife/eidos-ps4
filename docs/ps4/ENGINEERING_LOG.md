# PS4 engineering log

## 2026-11-29 — Save the natural battle investigation checkpoint

The supplied `/home/majorxghost/Downloads/EMULATORPLAY.mp4` is the same
reference recording already cataloged below (SHA-256
`589a40b197bc5830b783aaa68653b5988bace1c915b874e44a4e581ccc0b3489`). It is
campaign and screen reference only, not Eidos runtime evidence.

Prepared an isolated host profile from the preserved Black gameplay checkpoint
and identified matching extracted Black data under `/tmp`; the console save,
ROM and extracted data remain untouched. Configuring the current tree with all
overlays produced 180 overlays and 979 matched translation units. The host
build first exposed a missing weak declaration for the canonical game import
`u32 POKE_TOOL_IsBoxShiny(struct BoxPokemon *)`; added its weak declaration to
the UI menu consumer. Rebuilding compiled the full overlay set, then the
executable link stopped on two unresolved UI-kit calls:
`ui_mon_front_form_draw_at` and `ui_mon_front_form_size`. They are declared in
`kit.h` and used by Hall of Fame rendering, but no implementation exists in
the current asset layer. No substitute was added: form-aware front sprites
need the shared asset implementation. No Eidos run from the checkpoint was
made, so natural field-to-battle progression remains unverified.

The declaration correction and this investigation note are checkpointed in
the release branch. The four existing untracked user artifacts were left
untouched.

## 2026-11-29 — Relink the full PS4 overlay target after the menu checkpoint

The first full Orbis build stopped while compiling the maintained
`stubs/ov/patch_ov180_hall_of_fame_scene.c`: its native `HofWork` mirror used
`u16` for the original 16-bit species and effect fields without defining the
alias. Added `typedef unsigned short u16`, matching the other overlay patch
sources and preserving those two field widths. No generated output or
Aletheia source was edited.

The resumed Release build completed the full `eidos_boot` target with
`EIDOS_BOOT=ON`, `EIDOS_OVERLAYS=ALL` (180 overlays, 972 matched translation
units), official Orbis SDK 12.508.041, and clean pinned Aletheia
`995615a30f1b1d47109d435a7cb355983ec32e18`. `eidos_boot.elf` is 25,208,788
bytes, SHA-256
`97bd4c22f6b56692bc12429efe78990f310ccda268889f97aa0f7bf6322ae174`.
Embedded provenance identifies Eidos `6d18dfac0e4592a10c8c246d3d8851ea4c5566df`
with a dirty tree; the only tracked source difference during this link was
the `u16` alias above. This is full executable link evidence for the current
source worktree, not a clean-commit artifact. No tests, host runtime, hardware
execution, gameplay or visual acceptance, sustained-performance run, or
package generation was performed. The menu and Hall of Fame work remains an
implementation checkpoint, not a demonstrated gameplay fix.

## 2026-11-29 — Audit the native script VM boundaries

The pinned Aletheia source contains four bytecode runtimes in the supported
game closure: the ARM9 VM used by field/game scripts (`ov010`), the battle
move-effect VM (`ov094`), trainer AI (`ov096`), and Pokéstar Studios acting
scripts (`ov132`, reusing the ARM9 VM). These are reconstructed C
interpreters; the PS4 target does not emulate the DS CPU. Existing port work
already resolves fixed-width DS command-table entries for the field and
battle VMs, decodes the battle/AI VM parameter tables from DS words, corrects
trainer-AI signed relative jumps, and adapts the Pokéstar pointer-array
consumers in `tools/dsaddr.py`.

The shared VM has a native return-address stack: pinned
`src/game/arm9/script_vm_types.h` declares `uptr *stack`, and `VM_Create`
allocates `stackCap * sizeof(uptr)` bytes on LP64. The port-owned view in
`stubs/reimpl_vm_control.c` declared this member as `u32 *`, which disagreed
with the interpreter ABI. Corrected that view to `uintptr_t *` and added
LP64 assertions for the stack pointer offset and element width. This file's
dispatch does not itself dereference the stack, so the change corrects the
boundary contract; it does not by itself prove nested script calls or returns
safe. Object compilation is still pending.

This inventory is not a full VM acceptance audit. Per-opcode argument bounds,
script-resource ownership, callback signatures/lifetimes, nested calls,
VM teardown under cancellation, and natural field/battle transitions still
need representative source-derived and runtime evidence. The existing LP64
scanner also marks unrelated Pokéstar and gameplay pointer candidates; do not
promote them to defects without checking their typed source declarations,
generated output, and compiler layouts. Graphics and audio are separate game
engines and retain the incomplete status recorded in the blockers section.

## 2026-11-29 — Make native GNMX the PS4 renderer default

In response to the product direction that compatibility rendering is a
transition path, changed PS4 renderer selection so native GNMX 3D/2D is the
default. Added `--ps4-compat-renderer` as an explicit compatibility diagnostic
override; `--ps4-native-3d` explicitly selects native mode. The existing
`/data/eidos/native-3d.enable` marker accepts `0` or `1` when no command-line
selection is given, and its current first byte wins. Startup reports the
selected mode and source.

This selection change does not broaden native feature support or prove image
parity. Active mapped backdrops and unsupported snapshot features continue
through the CPU renderer; display capture and failed native record/composite
paths reconstruct CPU output before compatibility presentation. CPU output is
retained temporarily for these exceptions and validation while native coverage
expands, with the long-term direction to remove the compatibility presenter
once equivalent native output and resource/synchronization behavior are
established. The changed boot unit compiled, then the full all-overlay Orbis
`eidos_boot.elf` linked using EIDOS_BOOT, clean pinned Aletheia
`995615a30f1b1d47109d435a7cb355983ec32e18`, and SDK 12.508.041. It is
25,207,628 bytes; SHA-256
`6db48dc7121641b01d71eb8081a25875e6a96f2f66067654f45ce1e2909a518c`.
This establishes compilation and executable linking only. It has not been
run on hardware; no package was generated, and further package generation
remains deferred.

The supplied d8 hardware log predates this selection change and explicitly
selected `GNMX-DS-composite source=default`. Its renderer-disabled summaries
are therefore not a test of the new native default.

The full official Orbis build used `EIDOS_OVERLAYS=ALL`, 970 matched overlay
sources across 180 overlays, EIDOS_BOOT enabled, clean pinned Aletheia
`995615a30f1b1d47109d435a7cb355983ec32e18`, and SDK 12.508.041. The resulting
`eidos_boot.elf` is 25,207,628 bytes, SHA-256
`6db48dc7121641b01d71eb8081a25875e6a96f2f66067654f45ce1e2909a518c`.
This establishes object compilation and full executable link only. Existing
typedef-redefinition and other warnings remain; no tests or runtime were run,
and no hardware behavior is established.

The full build exposed inconsistent recovered K&R signatures in
`src/game/ov010/symbol_map.c`: `SYMBOL_MAP_GetNeighborCellId` called the
two-argument `SYMBOL_MAP_FindGridIndex` with four arguments, while its own
four-argument definition had only a three-argument call site. The unused
parameter and excess arguments were corrected in the generated LP64 consumer
through `tools/dsaddr.py`, not by editing disposable generated output or the
clean Aletheia/32-bit sources. Regenerated code compiled, and the full target
relinked. This correction does not audit unrelated compiler warnings.

The renderer source audit confirmed why translucent mapped backdrops must
remain on the reference path. `bmap_data.c` marks material alpha below 31 and
partial-alpha textures as translucent, and `finish()` groups opaque draws
before translucent draws. The desktop SDL GPU renderer then builds a separate
far-to-near per-piece triangle index order and uses a blended pass; the PS4
backdrop recorder currently rejects any `BmapDraw.translucent` and has
blending disabled for ordinary map draws. Removing that rejection alone would
overwrite scene color and lose depth/order semantics. The next renderer step
needs shared/source-derived ordering and equivalent blend/depth behavior,
including sprite/front occlusion, before those scenes can be eligible.

The linked ELF's embedded provenance was inspected directly. It reports Eidos
revision `46d19ad5ffe4ed40f21d53434bbc36ef7f61f80c`, Eidos tree `dirty`, clean
Aletheia pin `995615a30f1b1d47109d435a7cb355983ec32e18`, Sony SDK
12.508.041, 24 shaders, and shader-manifest SHA-256
`28196244d0cb6fc17e49d61d351b4424c3381c44a5f10fbe3e42b553915306d9`. This
was built immediately before commit `c0ab099` from its then-dirty worktree;
the recorded identity is not a clean commit build. No package was made.

The user supplied `/home/majorxghost/Downloads/FULLYTPLAY.mp4` as an emulator
playthrough reference for campaign flow and original screens. It is
2,876,990,144 bytes, 47,730.381 seconds, 640x360 H.264 at 30 fps, SHA-256
`589a40b197bc5830b783aaa68653b5988bace1c915b874e44a4e581ccc0b3489`. Sparse
samples include the intro, early/late battles, party screens, and overworld
scenes. There are no chapter markers, and the sampled last frame is an
overworld interior, so the samples do not independently establish credits or
completion. It is a game reference, not Eidos execution evidence. The video
was not copied into the repository.

The local emulator recording described above is the available campaign-flow
and visual reference. It is not evidence that Eidos completed any portion of
the campaign.

## 2026-11-29 — Supplied d8 PS4 installer and runtime log

Read the user-supplied mounted log at
`/run/user/1000/gvfs/ftp:host=10.0.0.9,port=2121/data/eidos/EIDOS_LOG.txt`
without opening a new network connection. It is 65,650 bytes, timestamped
2026-11-29 03:24:30 -0800, SHA-256
`c6026d2932db2f613e285610857e568c65c5f1e90dea378ac02ecf8cb45edc9f`.
Seven concatenated launches report clean Eidos `d8b8680c7af113e90376c9d775bba76ebcfbf4c5`,
clean Aletheia `995615a30f1b1d47109d435a7cb355983ec32e18`, and Orbis SDK
12.508.041. This is valid hardware evidence for that build and dependency,
not for later source changes.

The controller installer browsed `/data/eidos/rom`, fully verified and
extracted Black to `/data/eidos/game-data/extract`, and White to
`/data/eidos/game-data/extract-IRAO`; both reached installer `success` and
`game-startup`. On a subsequent White launch Eidos logged that it copied the
legacy slot-1 save to `pokewhite.sav` while keeping `pokeblack.sav`. This
confirms those install flows and the filename-routing/copy decision on the
console. It does not verify save contents, raw 512 KiB format, save writes,
reload, durability, or round-trip compatibility. `cartridge IRAO` was laid
out with the English Black code and White map (1,573 rows), as expected for
the shared game code and version-specific resources.

SaveData mount returned `0x809f000f` in each launch and the application used
`/data/eidos/saves` file storage. The installer was exercised successfully
through that fallback; the SaveData mount issue and durable-save acceptance
remain open. A first installer-only launch explicitly exited status 0 with a
VideoOut shutdown warning `0x80290009`.

Every runtime summary reports `PS4 native renderer: disabled`; at 600-frame
intervals `submitted=0` and `disabled` equals the frame count. GNM accepted
display-only submissions, which are not game renderer submissions. Measured
wall intervals vary by scene/run: the White log reports 19.96, 16.66, and
16.66 ms/frame over successive 600-frame intervals in one run, and 19.97,
20.28, and 21.41 ms/frame in another; Black intervals include 16.65, 22.03,
and 16.74 ms/frame. These short intervals do not establish sustained 60 FPS.
Reported ~0.34 ms GPU execution is for the submitted display-only workload,
not native game rendering. The White run was backgrounded after frame 2,400;
other gameplay logs end without an explicit orderly exit. No battle, complete
gameplay, visual-parity, native-renderer, or sustained-performance acceptance
is demonstrated. Do not infer a crash from the truncated run tails.

Renderer selection in the d8 binary is explicit in all seven launch headers:
`requested=GNMX-DS-composite source=default`. The provenance list includes
`--ps4-native-3d` and `/data/eidos/native-3d.enable` as available options; it
does not mean either was selected. Source confirms both are opt-ins, and the
marker must contain `1` as its first byte. Therefore this log does not show a
failed native submission or current renderer regression: native mode was not
requested. Keep this experimental mode opt-in until feature coverage and
fallback are validated. The existing frame path defers CPU raster only for
supported snapshots without mapped backdrops; capture and native recording or
composition failures reconstruct CPU output before compatibility presentation.

## 2026-11-29 — Black/White install, save, and vertical presentation milestone

The user asked for simultaneous Black and White installs, a native PS4 import
flow, the supplied package icon, and a default vertical DS display. The
controller installer now presents installed versions, offers Install Another
Game, scans bounded USB/internal roots, shows preliminary header and storage
information, and confirms before extraction. It retains rescan, cancel,
recovery, and explicit exit paths. Storage diagnostics distinguish visible
root failures while explaining that a sandbox-hidden USB mount cannot be
distinguished from an unplugged device. Extraction recovery preserves a
recognized previous output after an interrupted publish and validates staged
core files before replacing an install.

Game identity for supported dumps is derived from the known SHA recorded in
the extraction manifest and checked against `header.bin`. Slot 1 now uses
`pokeblack.sav` for Black and `pokewhite.sav` for White through the ARM7
backup chip, save slots, per-save mod state, profile import/tidying, handoff,
restart, and launcher reads. White can copy the legacy Black-named slot to
its new name only when the destination is absent; the old file is retained.
Black tidying does not treat a White-only filename as Black slot 1.

Both-screen PS4 presentation defaults to a centered 720x540 top screen above
a centered 720x540 bottom screen in 1920x1080 scanout. Each screen remains
4:3; touchpad cycling to top-only and bottom-only modes remains available.
The composite shader and native game target use the same layout helper, and
the bottom-screen touch cursor follows the bottom image. `assets/icon.png`
is now the game-package default and both FPKG and official packaging convert
it to `sce_sys/icon0.png` at 512x512.

Validation on the working tree based on Eidos `56294ee`:

- Eight focused host CTests pass: `test_extract` (synthetic ROM),
  `test_picker_ps4_scan` (injected temporary roots), `test_ps4_presentation`,
  `test_save_games`, `test_save_tidy`, `test_dataroot`, `test_profiles`, and
  `test_mod_savedata`.
- Host `eidos_boot` links with the full 976-source overlay graph.
- Official SDK 12.508.041 compiles the updated PSSL composite shader and links
  `eidos_boot.elf` with the configured seven-overlay audit set. The latest
  ELF SHA-256 is
  `1dd1854f17d946c98752546974d43579d8e60a4ad91b99589f1b9aae9eece10c`.
  Aletheia is clean at required pin
  `995615a30f1b1d47109d435a7cb355983ec32e18`.
- The Rust launcher unit test is unrun because Cargo is absent. No private
  White ROM was supplied to `test_extract_rom`; no installer, save, or visual
  behavior was run on hardware. The Orbis link and host geometry test do not
  prove physical presentation or save durability.
- The user authorized one FPKG after the complete source/regression audit,
  destined for `/home/majorxghost/Documents/eidos-release/`, then deferred
  further package builds. No package has been built in this checkpoint.

## 2026-11-29 — Route White save files by extracted ROM identity

The supplied PS4 log associates the IRAO/White game with writes to
`pokeblack.sav.tmp`. The shared slot-1 path had been hard-coded to that name,
so White was writing to the Black-named file. Added the known White ROM SHA-1
to the existing accepted-dump table and a SHA-to-game lookup. The extraction
manifest already stores the full accepted or padded SHA; `bw_setup_game_of`
now derives the version from that record and requires the saved cartridge
header code to agree before returning it. Legacy or unverified manifests
continue to resolve from their header code.

The selected game now names slot 1 consistently through the ARM7 backup
chip, save slots, per-save mod state, handoff/restart save operations, profile
import, launcher reads and save tidying. White startup can copy the historical
`pokeblack.sav` into `pokewhite.sav` using a temporary file and no-replace
move; the old file is retained and an existing White file is never replaced.
When saved setup state identifies Black as the previously played game, the
automatic copy is suppressed to avoid assigning the Black save to White.

Five focused host tests (`test_save_games`, `test_save_tidy`, `test_profiles`,
`test_extract`, `test_dataroot`) passed before the final no-save-directory
no-op guard. After that guard and the PS4 compile-guard fix, both the host
`eidos_boot` and official Orbis `eidos_boot.elf` targets compiled and linked.
The Orbis build used SDK 12.508.041 and clean Aletheia
`995615a30f1b1d47109d435a7cb355983ec32e18`; its ELF SHA-256 is
`53bc0d41f92a967053b6f1ce37b16f22c7ab1b9372126903c5a211d56a6fa86a`.
The Eidos tree is uncommitted at base `56294ee`; no package, console run, or
save/reload hardware test was made. The historical storage sync and SaveData
mount failures remain open, as does durable White/Black reload acceptance.

The user also supplied `/home/majorxghost/Desktop/PKG-FIX.txt`, which
supersedes the previous installer rework deferral. Next work begins with its
bounded source audit; its package prohibition remains in force.

## 2026-11-28 — Native LP64 battle UI layout audit in progress

At Eidos base `43ade280805fb1e0cf7b03bf7d07aa2c6d88c0e7`, source inspection
found that `engine/ui/recipe_battle.c` decoded typed native pointers as 32-bit
DS addresses (`rd32` plus `bw_ds_try_ptr`) and used DS offsets for multiple
pointer-bearing battle records. Reworked its accessor to read host pointers at
`sizeof(void *)`, use the overlay's battle/effect getters, and use LP64 layouts
for battle core/input/SCU state, gauges, Pokémon parameters, bag and party
work, cursor state, and bitmap metadata. Replaced the manual side-slot walk
with the battle's native accessors.

Derived offsets using Clang record-layout dumps against the current
`/home/majorxghost/aletheia` checkout (`f15bb66`, dirty). Compared the layout
declarations used for this change against the intended clean pin
`995615a30f1b1d47109d435a7cb355983ec32e18`; only a non-layout comment in
`btl_pokeparam_types.h` differs among the inspected declarations. Eidos edits
are currently uncommitted. A follow-up native syntax compile exposed and fixed
one remaining DS-address argument in `eidos_ui_plist_outside`; that path now
passes the actual task-system and host pointers. The full LP64 source audit is
not complete.

The same inventory identified four gameplay pointer-stride mismatches in the
native-adapted overlay source: the musical-shot scene's `objects[4]`, the
acting script system's `scripts[10]` in delete/update, acting records reached
through `ActingInput.players[]`, and manual-list `win[8]`. Added LP64-only
rewrites to `tools/dsaddr.py` that use those declared members; the DS-width
path remains unchanged. Generated each affected source to `/tmp` with
`--pointer-width 8` and inspected the rewritten expressions. Configured a
separate optimized Orbis build at `/tmp/eidos-lp64-audit-build` against the
clean pinned Aletheia revision. Compiled the four affected overlay objects
with the official Orbis compiler; all succeeded. A separate Orbis
`-fsyntax-only` compile of `engine/ui/recipe_battle.c` also succeeded. The
manual-list object emitted existing duplicate-typedef warnings from
`app_taskmenu.h`. No tests, full link, package, push, console operation, or
gameplay replay was performed. The wider pointer-stride inventory still has
unrelated and deferred candidates, so the audit remains incomplete.

## 2026-11-28 — Canonical battle-backdrop camera transform

The OpenGL and SDL GPU renderers contained identical local implementations of
the battle backdrop's camera/projection matrix. Moved the shared calculation
to `bmap_battle_view_matrix` in `engine/world/bmap.h`; both backends continue
to obtain the game view scale through `g3d_mtx_view_scale` and convert fx32 to
float before calling it. The helper preserves the existing look-at basis,
projection coefficients, and clip-row convention. It does not implement the
PS4 battle backdrop or fix battle initialization.

Added `test_bmap_matrix`, independent of ROM/game data, checking all 16 matrix
coefficients for a known camera, projection, and nonuniform view scale. The
test compiled under strict C99 with the project's POSIX feature macro and
under GNU C99, and passed 16/16 checks. Both desktop GPU translation units
passed syntax-only compilation using their configured optimized build flags.
`git diff --check` passed. CMake's incremental build was interrupted during
its automatic full overlay-plan regeneration, before target compilation; the
focused test was therefore run directly. No full host/Orbis link, hardware
run, gameplay replay, or package was performed.

Next: trace the reported battle initialization failure independently, then
extend the renderer to consume real battle backdrop semantics. Retain the PS4
preflight rejection until map/sky/fog/front/leaf/translucency behavior and
resource ownership are actually implemented and validated.

## 2026-11-28 — Context-driven rendering and battle handoff checkpoint

Saved the authoritative state for continuation by another developer. Eidos
`release` is clean at `fb1ebe342e60dfbd560e4857e61bc5277e666649`, matching
`origin/release`. The separate primary checkout is dirty and remains
untouched. Aletheia is intended to be pinned to clean
`995615a30f1b1d47109d435a7cb355983ec32e18`; verify its actual state and the
SDK/build cache before any future build. No code changes, package, console
upload, install, or gameplay replay occurred for this documentation checkpoint.

The handoff in `AGENT_HANDOFF.md` was rewritten as the current agent handoff
and consolidates the active goal, user constraints, checkout/dependency
provenance, physical evidence, renderer state, validation distinctions,
immediate source leads, and the evidence-driven development method. Older
entries in this log remain historical and must be interpreted using their
recorded revisions; they are not all evidence for current HEAD.

At current HEAD, commit `5851981` adds CPU reconstruction from supported 3D
snapshots for fallback and permits deferring eager CPU rasterization on
eligible experimental PS4 frames. Commit `970afbf` allows eligible native
frames to skip main-screen CPU composition while preserving the sub-screen
CPU output. Commit `fb1ebe3` scopes that skip to one output frame. Native
submission failure/capture/unsupported features use reference output. This
path remains opt-in and is not hardware-validated. It does not establish GPU
activation, output correctness, GPU time, lower physical frame time, or
production rendering. In particular, `backdrop.valid` battle scenes are
rejected by native snapshot preflight and continue to require the CPU path.

Latest supplied hardware evidence belongs to Eidos `af885df` with dirty
Aletheia `f15bb66`, so it cannot be treated as a validation of clean pinned
dependency `995615a`. The report describes battle not initializing in an
earlier observed scenario and severe 3D lag in intro/character selection;
neither is fixed or established by this checkpoint. The same supplied profile
reports a 239.72 ms software-raster peak, 17.94 ms slow-interval average,
10.60 ms main 2D average, roughly 30 engine frames/s during the slow interval,
zero native recording counters, zero reported VRAM, and SaveData mount
failure. These values motivate dependency provenance, truthful renderer
selection/fallback/resource/submission/GPU-time instrumentation, and native
map/2D work; they are not presented as current-build measurements or displayed
FPS. No package may be built until the full source/regression audit is complete.

The resumed investigation inspected shared battle backdrop matrix code in
`plat_gl3d.c` and `plat_sdlgpu3d.c`, and the PS4 `BmapScene`/snapshot path. A
shared camera-matrix helper was identified as a possible bounded convergence
step; it has not been implemented. Do not mistake that possible refactor for a
battle fix. Handoff points to the exact files and describes a dependency-led
next sequence. No game replay is required to resume source-level analysis.

## 2026-11-24 — Sound command pointer-width and runtime progress

- Reproduced the frame-1006 hang in BGM teardown. PXI callbacks were delivered,
  but the ARM7 transport could not find command records after the host command
  pool widened from DS pointers to native pointers.
- Bound the runtime sound command pool explicitly with its host base, count,
  and stride. The ARM9 command record now uses pointer-width arguments on
  64-bit hosts, while `uptr` remains 32-bit for the original DS build. Updated
  the ARM7 record to match and fixed its shared-work mirror to the exact 640-byte
  DS layout.
- Committed the minimal Aletheia source adjustment on
  `port/ps4-orbis-sdk1250` at `f15bb66a81bd0d234dece1e9111eefd6ba4c5954` and
  updated Eidos's authoritative Aletheia pin.
- The complete host `eidos_boot` build links. A clean headless run against the
  private White data completed 3,600 simulated frames and 3,600 VBlank
  interrupts; the frame-1006 wait no longer reproduces.
- The runtime trace also reproduced an earlier pointer truncation in sound
  commands and motivated widening `PushCommand_impl`; that fix is included in
  the successful 3,600-frame run.
- Extending the same run further passes 4,500 frames, then exposes a separate
  heap failure between frames 4,500 and 4,600. GDB stops in `bw_block_alloc`
  while `G3D_SYSTEM_Init` initializes overlay 88's title capture; glibc reports
  `malloc(): invalid size (unsorted)`. This is the next host-runtime blocker,
  independent of the resolved sound-command wait. No longer run is counted as
  passed.

State: host-only initialization and a bounded cinematic run are compiled,
linked, and exercised. This does not establish 1080p rendering, audio output,
full gameplay, official Orbis compilation, package generation, or PS4 hardware
behavior. Those gates remain open.

## 2026-11-24 — Enhanced-edition direction incorporated

Updated architecture and added `ACCEPTANCE_CRITERIA.md` for the superseding
faithful enhanced-edition direction. Genuine 1080p rendering and unified 16:9
composition are release gates; frame-upload diagnostics remain intermediate.
Added one-to-one reversible asset enhancement, Generation V visual identity,
48 kHz stereo, faithful sequencing and sample replacement, and classic audio
comparison criteria. Core native integration retains priority. No functional
code or platform integration was removed and no enhancement is claimed complete.

The pending PM callback fix subsequently compiled and linked in the full host
build. GDB confirms sound initialization passes callback registration and reaches
`NNS_SndHeapCreate -> NNS_FndCreateFrmHeap -> NNSi_FndInitFrmHeap`, then faults
in `NNSi_FndInitHeapHead`. This is the next heap-initialization issue to trace;
no complete frame, audio playback, or target execution has been verified.

## 2026-11-24 — Repeated host title capture

Rebuilt the current `build-host-boot/eidos_boot` target (Ninja reported it was
up to date) and ran it against the private English Black/White extraction for
6,600 frames. The run delivered 6,600 VBlank interrupts and retained overlays
10, 11, and 88. The frame-6,500 screenshot was inspected and shows the White
title logo with the Zekrom title scene. This confirms the latest host snapshot
can reach and capture that title scene again. It is software-rendered host
output: it does not verify the native Orbis render path, GNM/GNMX, 1080p
rendering, input progression, or gameplay.

The installed SDK has headers and target libraries but only a minimal
`target/samples` tree; graphics sample source and Publishing Tools are not
available in this installation. SDK 12.508 GNMX source does confirm the
declared `GfxContext::submitAndFlip` and `Gnmx::renderFullScreenQuad` APIs, but
does not establish a complete application GPU initialization path. No unverified
rendering calls were added on that basis.

## 2026-11-24 — Official SDK sample archive inspected

The user-provided SDK distribution archive contains the official 12.508
sample archive, correcting the earlier conclusion based only on the partial
installed `target/samples` tree. Inspected its graphics, audio, and system
sample index and the `api_gnm/basic-sample`,
`tutorial_graphics_programming/basic_quad`, AudioOut stream, and user-service
sample sources. The GNM quad sample documents the full graphics-context,
render-target, shader binding, draw, and submit/flip flow needed to guide the
native presentation backend. Proprietary SDK sample source and assets remain
outside this repository. The distribution archive also contains the official
Publishing Tools 4.12 Windows MSI; they remain uninstalled and unavailable on
this Linux host. The SDK compiler, PSSL compiler, executable converter, and
packager are Windows tools here, so this inspection does not change the
unbuilt/unpackaged/unverified status of the PS4 application.

Follow-up implementation: the PS4 AudioOut shutdown now drains pending output
with `sceAudioOutOutput(port, NULL)` after the healthy worker joins and before
closing the port. If the drain fails, the adapter retains its port and object
for teardown retry; after a prior worker/output failure it skips drain and
closes the port as recovery. This follows the official SDK AudioOut stream
sample's documented final-output wait. Host Clang C99 syntax checking against
SDK 12.508 headers passes, the regular host `eidos_boot` target remains up to
date, and `git diff --check` passes. These checks do not compile or execute the
Orbis AudioOut backend.

## 2026-11-24 — Embed compiled PSSL binaries in the native target

Added `tools/ps4/embed_shader.py` to convert nonempty official `.sb` build
outputs into aligned C++ byte arrays without parsing or rewriting Sony's
binary format. `shader_blobs_ps4.cpp/.h` expose the embedded fullscreen vertex
and pixel binaries through a small accessor API for the forthcoming GNM shader
loader. The PS4 CMake graph now generates both headers after the PSSL outputs
and makes `eidos_platform_ps4` depend on and compile the blob accessors.

Validation: synthetic binary fixtures pass the embedder's empty-input failure
case, compile as strict C11 and C++14 with warnings as errors, and link through
both blob accessors with byte-for-byte size/content checks. Host CMake generated
the PS4 graph with `EIDOS_SDL=OFF`; Ninja confirms both `.sb` to header edges
feed the PS4 platform library. This is build-graph and generator evidence only:
the official Windows PSSL compiler and Orbis compiler did not run, and no GPU
shader has been loaded or submitted on hardware.

A temporary build-graph smoke test supplied a synthetic PSSL executable which
wrote fixture bytes, then successfully ran both `.sb` generation and embedding
commands. Native GCC subsequently failed while compiling against the Sony
target headers (`uintptr_t` target ABI and Orbis-only GNM header conditions).
That host failure is not treated as an Orbis compile result; it confirms this
target source must be compiled by the SDK's own compiler on its supported host.

## 2026-11-24 — Per-user PS4 SaveData mount

Added `engine/platform/ps4/save_ps4.c/.h`, which calls the SDK-declared
`sceSaveDataInitialize3(NULL)`, mounts the private `eidos_ps4_saves`
directory for the launch user with `CREATE2 | RDWR`, requests 256 blocks
(8 MiB), returns the SDK mount point, then unmounts and terminates SaveData
during boot teardown. `demo/eidos_boot.c` installs the returned path through
`bw_set_save_dir`, so Eidos's existing original-save serialization and atomic
temporary-file/sync/replace flow is reused. SDK documentation confirms the
returned mount point is a null-terminated `/savedataN` path. Mount cleanup is
attempted even after partial startup failure.

Validation: the SaveData adapter passes host Clang C99 syntax checking against
SDK 12.508 headers; the PS4-conditioned `demo/eidos_boot.c` also passes
syntax-only checking against those headers (with existing warnings for
SDL-only boot helpers). The ordinary host `eidos_boot` rebuilds and links.
This does not validate Sony target ABI, package SaveData permissions/title
identity, console save/load, or persistence through interruption. ROM import
and PS4 game rendering remain unimplemented.

## 2026-11-24 — PS4 controller disconnect recovery

- Changed the isolated PS4 controller adapter to retain the launch user ID and
  recover from pad read errors or `connected == false` without disabling input
  for the rest of the application session.
- A disconnect clears buttons, sticks, and touch state immediately, closes the
  stale pad handle, and retries `scePadOpen` once per 60 calls to the poller
  (about once per second at the DS presentation rate). The caller continues
  receiving an empty input state while disconnected.
- `scePadInit`, `scePadOpen`, `scePadReadState`, and `scePadClose` signatures
  and the controller connection field were checked against the installed
  SDK 12.508.041 `pad.h`. No SDK teardown call was added because the inspected
  public header does not declare one.
- This is source-level integration only. The SDK tools cannot execute on the
  Linux host, so target compilation and physical disconnect/reconnect behavior
  remain unverified. Existing SDL platform selection and host targets are
  untouched.

## 2026-11-24 — PS4 analog input mapping

- The DualShock 4 adapter now synthesizes DS directional bits from the left
  stick, keeps both raw sticks available to a cursor/menu bridge, and captures
  analog L2/R2. L3 maps to DS Select so the mapping does not depend on reserved
  Share/Create or PS buttons. Analog triggers activate DS L/R at the configured
  threshold; L1/R1 remain supported.
- Added a configurable stick/trigger threshold with a default of 48 from the
  SDK axis center of 128 and a supported range of 1–127.
- Verified the constants, structures, and fields used by this change against
  SDK 12.508.041 `pad.h`. Host Clang cannot compile these SDK headers as an
  Orbis build: they expect Sony's configured compiler/ABI, and Linux-target or
  Windows-target Clang report conflicting system type/export declarations.
  No target compile or physical input behavior is claimed. The adapter is
  still not connected to the game frame loop.

## 2026-11-24 — Reusable PS4 scanout ownership

- Extracted VideoOut/GNM scanout resources from the minimal diagnostic into
  `engine/platform/ps4/video_ps4.cpp` behind a small C ABI. The module owns
  render-target layout, direct-memory allocation/mapping, VideoOut buffer
  registration, flip-event waiting, vsync submission, and reverse-order
  teardown. `begin_frame` returns a CPU-writable back buffer and pitch only
  after its earlier flip has completed; `present` flushes CPU writes and
  submits the selected buffer.
- The module queries `sceVideoOutGetResolutionStatus` and refuses to register
  a requested buffer larger than the active output mode; it does not change
  the system display mode.
- The API rejects non-16:9 dimensions because this version registers the
  official VideoOut 16:9 aspect attribute. The diagnostic now uses the module
  and remains explicitly a color-bar scanout test, not Eidos presentation or
  a DS framebuffer upscale.
- Verified source consistency with `git diff --check`. The host build does
  not compile this PS4-only target. The host build completed after CMake
  regenerated the 180-overlay closure and Ninja reported no host objects
  needed rebuilding. Official target compilation and console output remain
  unverified on this Linux host with Windows SDK tools.

## 2026-11-24 — PS4 backend as a CMake library

- Moved `input_ps4.c` and `video_ps4.cpp` into the PS4-only static target
  `eidos_platform_ps4`, with SDK headers, baseline compiler flags, and Sony
  service libraries propagated through its target interface.
- The minimal video/input diagnostic now links the backend through
  `eidos_ps4_link_platform`; it no longer compiles private copies of those
  sources. The desktop build path does not create this target.
- The SDK CMake preset remains unbuildable on this Linux host because Sony's
  official compiler driver is a Windows PE executable. The host `eidos_boot`
  target does not include PS4 sources, so it cannot verify this target's ABI or
  linker dependencies.
- Ran a configure-only graph check with host compilers (not an Orbis build).
  It caught CMake 4.4 rejecting `$<TARGET_FILE_DIR:...>` in the FSELF command's
  `BYPRODUCTS`; the helper now writes to the target directory using
  `CMAKE_CURRENT_BINARY_DIR`. The graph then generated both the
  `eidos_platform_ps4` archive sources and the diagnostic/FSELF targets.
  Compiler command inspection confirms C99/C++14 and SDK usage requirements
  propagate, but those commands were not executed. After the CMake changes,
  the regular Linux `eidos_boot` build regenerated its configuration and
  overlay plan, then Ninja exited 0 with `no work to do`; the desktop target
  did not acquire PS4 sources.

## 2026-11-24 — PS4 scanout failure-safe teardown

- Changed video creation so the returned state remains owned by the caller
  after a partial initialization failure; the caller must destroy it even if
  `create` returns an error.
- Teardown now checks flip-pending and event-wait results before unregistering
  or releasing direct memory. If safety cannot be established, it reports the
  SDK error and retains the state/memory for a retry rather than freeing a
  possibly scanned-out buffer. It removes the flip event, unregisters buffers,
  closes VideoOut, deletes the queue, unmaps, and releases direct memory while
  checking each result.
- The diagnostic preserves the video object when cleanup reports failure and
  reports that cleanup error. The new failure paths were source-reviewed and
  `git diff --check` passed; Orbis compilation and fault injection remain
  unverified on the current host.

## 2026-11-24 — Official PSSL build target

- Added `tools/ps4/compile_shaders.py` and `cmake/ps4-shaders.cmake`. The
  wrapper requires the SDK's `orbis-wave-psslc.exe`, rejects unknown profiles,
  propagates compiler failures, and requires a nonempty `.sb` output. CMake
  tracks the source, shared shader inputs, wrapper, and compiler; generated
  output and the compiler cache stay in the build directory.
- Added an initial full-screen vertex/pixel shader pair. This entry previously
  described its `*_orbis` profiles as verified; review of SDK 12.508.041's
  installed `SceShader.xml` shows the exposed PSSL profiles are
  `sce_vs_vs_lvp` and `sce_ps_lvp`, so the wrapper and build rules now use
  those authoritative schema values. The command form and cache options are
  also checked against installed `SceShader.props`. The wrapper CLI was
  invoked, and a host-compiler CMake graph configure generated both `.sb`
  rules with the intended official compiler path.
- The proprietary compiler is a Windows PE executable on this Linux host, so
  neither shader source has been compiled. These `.sb` files are not yet
  loaded by the game renderer; no visual rendering or shader correctness is
  claimed.

## 2026-11-24 — Frame-clocked Orbis AudioOut path

Inspected SDK 12.508 `audioout.h`: the documented AudioOut open interface
supports 48 kHz, S16 stereo, and 256-to-2048-frame grains. Added
`engine/platform/ps4/audio_ps4.c` and `.h`, using a 512-frame S16 stereo port
for the launch user. The game thread continues to call `bw_snd_render()` for
the exact DS frame's 32768 Hz sample count; a stateful cubic interpolator
converts it to 48 kHz and a bounded eight-block queue feeds a dedicated
POSIX-thread worker. A full queue drops audio instead of blocking simulation.
An empty queue emits counted silence blocks, and device errors stop the worker
and are surfaced to the frame loop. Teardown joins the worker before closing
AudioOut. Wired initialization, per-frame submission, and shutdown into the
PS4 boot path; audio failure remains nonfatal and falls back to the existing
silent renderer.

Validation: API names, port-format values, sample-rate restriction, and grain
bounds were read from the installed SDK declarations. The latest host boot
build still passes, but it excludes PS4 sources. Sony target compilation,
48 kHz output, underrun behavior, timing, and shutdown on hardware are
unverified.

## 2026-11-24 — Correct PSSL profiles from SDK build metadata

An audit of the earlier profile claim found that the shader wrapper and CMake
rules used `sce_vs_vs_orbis` and `sce_ps_orbis`, but these names are not listed
by this SDK's PSSL MSBuild schema. The installed SDK `SceShader.xml` enumerates
`sce_vs_vs_lvp` and `sce_ps_lvp`; `SceShader.props` supplies the compiler
invocation including `-profile`, `-o`, `-cache`, `-cachedir`, and `-I`. The
wrapper now accepts only those profile names, and the CMake rules use them.

Validation: Python syntax and CLI help pass; the wrapper rejects the old
unverified profile with exit code 2. `git diff --check`, preset JSON parsing,
and an incremental host boot build pass. A clean standalone `project(NONE)`
CMake configure against the installed SDK path generated both shader rules;
`ninja -t commands` confirmed that the vertex and pixel invocations carry the
respective SDK-schema profiles and expected include/cache options. The Sony
PSSL compiler could not run on this Linux host, so no shader binary or target
graphics result exists.

## 2026-11-24 — Title animation archive and DS-layout records

- Reconfigured the host diagnostic build as Debug to retain DWARF symbols, then
  rebuilt and linked the full 1,963-step target successfully.
- GDB confirmed archive 160 was parsed as a 252-member NARC, but the matched
  member-range reader used the fixed DS `FSFile[0x48]` prefix against the
  widened host `FSFile` and consequently read metadata from the wrong offsets.
  Added an LP64-only native `ArcHandle` view to the matched reader; the
  32-bit/DS serialized view remains unchanged.
- Fixed two additional DS-layout assumptions exposed during title scene setup:
  the light-set table stores a 32-bit DS address, and `gClactTables` keeps its
  default-surface array at DS offset `0x18` despite its callback slots in the
  reconstructed C view widening on LP64. Host lookup now resolves the light
  address and accesses the default surfaces at their known DS address.
- The rebuilt host executable now passes title animation loading, light-slot
  setup, and default renderer setup, then faults during the first OBJ texture
  upload. GDB shows `GXS_LoadOBJ` receives an invalid source pointer through
  `NNSi_G2dLoadVramResourceMain` while `CLACT_RegisterCharacter` loads title
  sprites. At `NNSi_G2dFixupCharacterData`, the serialized field at `+0x14`
  contains the 32-bit relative offset `0x18`; the LP64 code reads eight bytes
  there, concatenating the next four payload bytes and producing
  `0x0770077009877890` before adding the block address. The DS-relative
  pointer fixup is therefore the current blocker. A correct host representation
  must keep the 24-byte serialized header and payload intact while exposing a
  native pointer to consumers.

State: compiled and linked on the Linux host; runtime advances to title sprite
upload at frame 4512. No full simulated frame, title-screen presentation,
gameplay, Orbis compile/link, package, or PS4 hardware test is verified.

Follow-up: replaced the character and palette resource fixups with native
descriptor views in the sprite upload path. This keeps serialized NNS headers
and their image payloads unchanged; the PSSL/Orbis path is unaffected. The
host build links and now passes character and palette uploads, then stops while
unpacking the title NCER cell bank. GDB shows `CellDataBank`'s serialized
`pCells` offset is at DS byte `+0x04`, while the LP64 C struct places its native
pointer at `+0x08`; the same issue affects its cell OAM and optional-bank
offsets. A native view for cell and animation banks, with correct ownership
through `CLACT_ReleaseCellAnim`, is the next integration task. Direct consumers
of NNS resource results elsewhere also still need native views before the
full-game LP64 path is complete.

## 2026-11-23 — Phase A audit and initial target

- Cloned Eidos, Aletheia, and Kenon from Project Holon.
- Created branch `port/ps4-orbis-sdk1250`.
- Confirmed Eidos's Aletheia pin matches the checkout exactly.
- Located SDK 12.508.041 and audited its compiler, linker, archiver, converter,
  PSSL tool, headers, libraries, target sources, and official sample bundles.
- Confirmed active Linux host cannot directly execute the installed Windows PE
  SDK tools.
- Confirmed official Publishing Tools are not installed on `PATH`.
- Added a non-confidential SDK validator.
- Added Orbis CMake toolchain, platform module, presets, SDK link helpers, and
  explicit packaging gate.
- Added a native 1920×1080 VideoOut/GNM color-bar diagnostic with double
  buffering, flip pacing, checked failures, and reverse-order cleanup.

State: SDK audit and source implementation complete for this slice. Host-side
checker executed. Target compile/link/conversion/package/hardware test not yet
performed.

## 2026-11-23 — ROM import and native source integration

- Imported the user-supplied known-good White cartridge with Eidos's documented
  `--any` path. The extracted 725-file private data tree remains outside Git.
- Configured the reconstructed boot with all 180 overlays: 4,534 closure seeds,
  433 selected game translation units, 427 compiled boot units, 949 overlay
  translation units, 2,746 trampolines, and 3,368 ARM9 names.
- Adapted the generated native copy of `msl_printf.c` for the SysV x86-64
  array-form `va_list`; the pinned Aletheia checkout remains clean.
- Extended Eidos's existing native pointer-width transform so expanded-heap
  `MemRegion` arguments use native-width elements consistently.
- Compiled every selected game and overlay translation unit on the host.
- Linked the complete host executable with Eidos's upstream SDL3 desktop
  platform implementation. SDL remains disabled in all PS4 presets.
- Ran the linked LP64 executable against the private White data. It initialized
  cartridge layout and resident overlays, then faulted at frame 0 because the
  current Eidos boot permits unreplaced 32-bit DS address words in an LP64
  process. This is now an explicit PS4 architecture blocker: Orbis is x86-64,
  so an ILP32-only runtime is not an acceptable solution.
- Confirmed the SDL-off build compiles the same full game closure but does not
  yet link: upstream settings, menu, and avatar implementations currently live
  in the SDL-owned platform target. The Orbis backend must provide or refactor
  those contracts rather than adding successful no-op stubs.

State: host compiled and linked; host runtime reached initialization but is not
gameplay-capable on LP64. Orbis target remains uncompiled, unlinked, unpackaged,
and untested because the installed official tools are Windows host executables.

Host regression pass after the integration commits: 85 of 87 enabled tests
passed (nine data/interactive tests disabled and two skipped). `test_overlay`
failed because this checkout's real-data assertions describe the pinned English
Black layout while the private cartridge is White. `test_armdata_real` failed
three native-address assertions after reporting 750 refused relocations on
LP64; this independently reproduces the x86-64 blocker seen by `eidos_boot`.
The generator-focused `test_dsaddr` and `test_armdata_gen` tests passed.

## 2026-11-23 — First LP64 runtime fault isolated

GDB stopped at `GFL_NET_SetupHeaps+58`, at the indirect call of
`GFLNetModeOps.initLibrary`. The table returned by
`GFL_NET_DEVWIFI_GetDeviceTable` remains serialized cartridge data:
its first two 32-bit words are `0x02155161` and `0x02155169`.
The native caller reads them as the single 64-bit callback
`0x0215516902155161`. This establishes a specific callback-table layout
failure rather than only a general LP64 suspicion. The table binding in
`ov009_link.c` is `_wifiDeviceTable`, classified `BW_DATA_BIND_DS` at
the reference address `0x021A1B80`. Native reconstruction must resolve each
callback separately and account for native-width reserved slots in
`GFLNetModeOps`; widening the table's storage alone cannot fix it.

Reproduction: run GDB against `build-host-boot/eidos_boot`, set a breakpoint
at `*GFL_NET_SetupHeaps+58`, and run with `--data-root` pointing to the private
extracted data plus `--frames 1 --no-window`. Inspect the indirect call's
target register and the table returned by `NET_DEVICE_TABLE_Select`.
The offset is specific to this unoptimized GCC host build.

Fixed the PS4 diagnostic's direct-memory cleanup ownership: a failed allocation
no longer attempts to release an unowned offset. A negative flip-pending query
also no longer enters the pending-flip drain loop. These source changes remain
uncompiled with the official target compiler due to the recorded host mismatch.

## 2026-11-23 — Native Wi-Fi callback table compiled and exercised

- `ovlink.py` reconstructs all 51 Wi-Fi operations slots from the pinned
  metadata and native callback symbols, failing generation on missing metadata
  or unresolved callbacks. `_wifiDeviceTable` binds to native storage.
- `dsaddr.py` widens reserved callback slots in the generated `net_types.h`,
  preserving their counts. Aletheia remains clean at its pin.
- `tests/ps4/net_ops_layout.c` verifies table size and slots 0, 1, 10, 14, 39,
  and 50. It compiled against both isolated and full-build generated headers.
- Full host configuration, compilation, and linking succeeded with all 180
  overlays. Three synthetic overlay tests passed.
- GDB confirms startup passes the original indirect-call fault and enters
  DWC initialization. The next failure is an invalid free through
  `bw_block_free <- NNS_FndFreeToExpHeap <- ov009_DWC_RAPCOMMON_Free <- DWC_Free`.
  No complete simulation frame or gameplay has yet been verified.

Orbis compilation and hardware testing remain unavailable on this host.

## 2026-11-23 — DWC allocation prefix width corrected

The next invalid free is explained by `_tagDWCiAllocHeader`: its two
`unsigned long` fields grow the prefix from 32 to 40 bytes on LP64.
`DWCi_SetAllocateHeader` returns `header + 1`, while
`DWCi_GetAllocateHeader` subtracts the fixed 32 bytes, recovering an address
eight bytes past the original allocation. The generated native source now
uses `u32` for the magic and size fields. Aletheia remains unchanged.

An isolated x86-64 executable compiled the actual generated DWC source and
verified prefix size 32, payload offset 32, exact recovery of the allocation
address, and size recovery. This test passed. Full boot rebuild and runtime
verification of this change are still pending.

Full host rebuild subsequently succeeded and GDB confirmed startup passes
the DWC invalid free. The next fault is `GFL_NET_AllocAligned`, called from
`WIH_DWC_CreateFilterBuffer`. Its `~0x1fu` mask zeroes high pointer bits on
LP64, and its saved-pointer slot uses four bytes. The native generator now
widens the mask and uses `sizeof(void *)` for both storage and recovery.
This subsequent correction still needs full rebuild/runtime verification.

## 2026-11-24 — Network allocator correction exercised

The complete host boot rebuilt and linked successfully after `f703b42`.
GDB confirms execution passes `GFL_NET_AllocAligned` and reaches
`SAVE_CONTROL_Create` / overlay 228 `SAVE_OUTSIDE_Load`.
The first observed `FLASH_ACCESS_Read` requests 884 bytes at flash offset
`0x7F800` into a native heap buffer. The read reports failure and invokes
the game's power/error callback. That path then faults in `bw_rd16` via
`MIi_CpuCopy16 <- APP_POWER_LoadShutdownScreen <- APP_POWER_ShowShutdownScreen
<- APP_POWER_HaltWithMessage <- APP_POWER_ClearCallback`.
The read-failure cause and shutdown-image source pointer remain unverified;
neither is assumed to be a missing save file. No complete simulation frame
has been verified. Orbis build and hardware status are unchanged.

## 2026-11-24 — ARM7 backup address resolution corrected

Added opt-in `EIDOS_BACKUP_TRACE` logging for request/result and command fields.
The trace showed `RES_INVALID_PARAM` for reads whose destination was the
registered cache address `0x02150740`. `bw_arm7_resolve` recognized only low-word
host pointers on LP64. It now resolves backed DS addresses and checks the
requested interval's endpoints before using the legacy fixture convention.
Full host rebuild/link succeeded. The runtime trace now reports successful
backup reads through the outside-save regions and proceeds to a game assertion
at `0x02034734`, with overlays 10 and 11 resident. No complete frame is claimed.

The assertion was subsequently isolated with GDB: `SAVEDATA_GetBlockOffset`
receives block ID 27 via `SYSTEM_DATA_GetConfig -> SAVE_CONTROL_GetBlock ->
BACKUP_SYSTEM_GetRecordWork`. At the supplied table object, the first words
are `0x0209DA28, 69, 0, 16, 16, 0x31053527`, followed by a native pointer.
The native `SaveDataTable` accessor expects `table_max` at offset 8 and sees
zero, while the bytes show 69 at offset 4. This establishes disagreement
between the supplied object's layout and the native accessor. The constructor
and ownership of this particular object still need tracing before a fix;
changing the accessor alone would not establish consistent native pointers.

Constructor tracing narrows this further: `SAVEDATA_CreateTable` is called by
`BACKUP_SYSTEM_CreateCore` with definition pointer `0x450209DA28` and count zero.
`SaveDataParam` is read directly from `_MainSaveDesc`, a 24-byte DS descriptor:
its first two words are definition address `0x0209DA28` and record count 69.
The native `const void *table_def` consumes both words, shifting every later
field. Thus the previous accessor assertion is downstream of invalid constructor
arguments, not proof that the allocated table itself was constructed in DS
layout. Required correction: decode/reconstruct the descriptor and its record
callback definitions consistently before constructing the native save table.

The native generator now preserves `SaveDataParam.table_def` as a 32-bit DS
address and translates it with `bw_ds_ptr` at the constructor call. This keeps
all six descriptor words at their serialized offsets and prevents the record
count from being consumed by an LP64 pointer load. Generation against the
pinned backup source and Python syntax checks passed. Full compilation/runtime
verification remains pending, as does decoding the pointed-to record callback
definitions; the descriptor correction alone is not complete save integration.

The generated `savedata.c` now keeps each `SaveBlockDef` as three 32-bit words.
On LP64, size and initializer callbacks resolve through the installed ARM9
function table at their call boundary, retaining hook lookup and reporting an
unresolved callback through the panic path. ILP32 retains already-relocated
callback values. The generated pinned source passed a C99 syntax check.
Full build/runtime verification of descriptor and callback decoding is pending.

Full host rebuild/link subsequently passed. GDB shows execution now enters
`SAVEDATA_BuildLayout -> SAVEDATA_QueryBlockSize -> bw_save_callback` instead
of the prior zero-count assertion. The checked resolver reports unresolved
address `0x0216E475` and stops through `bw_panic`. Its cartridge-version mapping
and overlay ownership still need validation before expanding resolution beyond
the ARM9 table. This is an explicit unresolved callback, not successful save
initialization; no complete frame is claimed.

Metadata identifies `0x0216E475` as overlay 10's
`FLDMMDL_GetMovedPosSaveSize` (`function_addrs.tsv` and the White match shard).
Save callbacks now fall back to `bw_ovl_code_entry`, which selects resident
overlay entries and preserves hook lookup and unresolved-address failure.
Generated C99 syntax and full host build/link passed. GDB confirms save layout
construction proceeds to `SAVEDATA_InitBuffer -> BOX_SAVEDATA_Init ->
BOX_SAVEDATA_InitHeader -> MSGDATA_CreateFromArchive`, where an archive-member
assertion in `ARC_TOOL_GetHandleMemberOffset` now stops execution. Save
initialization, a complete frame, and PS4 execution remain unverified.

The archive assertion requests member 9. The linked accessor comes from
`src/matched/arm9/func_02049578.c`, whose `ArcFile` embeds `u8 file[0x48]`.
The game-side creator's shared `ArcHandle` embeds native `FSFile`, whose
pointer fields widen. The accessor therefore reads count and offsets from
the wrong positions. Its generated native copy now includes the same
`g3d_util_shared_types.h` declaration and uses `ArcHandle`. Generated-source
C99 syntax checks passed; full build/runtime verification is pending.

Full rebuild/link then passed and execution advanced past the archive-member
assertion. GDB next stopped inside the host allocator during
`MSGDATA_LoadFileHeader`. Both `ARC_TOOL_CreateHandle` constructors still
allocated the DS literal 80 bytes despite embedding native FSFile. Their
generated allocations now use `sizeof(struct ArcHandle)` for disk and memory
archives. This corrects a definite undersized allocation; whether it fully
explains the allocator fault awaits rebuild/runtime verification. Generation
against the pinned source and Python syntax checks passed.

Full host rebuild/link after the archive allocation correction succeeded.
The GDB run passes the earlier archive/member and allocator stops and reaches
`GFL_USE_InitSound -> NNS_SndInit -> PM_AppendPostSleepCallback`, then faults
in `PMi_InsertList`. That call uses the DS global at `0x02153004` as a native
list-head pointer; its initialization, adjacent global layout, and callback
node storage require investigation. This supersedes the archive allocator
fault as the observed next startup stop. No complete frame or target run is
claimed.

GDB stopped at both initial sound callback insertions. The second receives
the old DS list-head address `0x02153004`, whose native-width value is 1.
The first uses `0x0215301C`. These fixed aliases disagree with the widened
`PmBss` members used elsewhere in pm.c. Generated insertion/deletion calls
now refer to the named pre/post list fields, including the extended pre-list
insertion alias. Pinned-source generation and Python syntax checks pass;
full rebuild/runtime verification remains pending.

Sound frame-heap tracing confirms constructor masks `~3u` truncate the native
buffer address before `NNSi_FndInitHeapHead`. The generated frame-heap copy
now preserves pointer-width masks, aligns construction to native pointer size,
checks the combined native header size, and uses `sizeof(NNSiFndHeapHead)`
instead of the DS `+0x24` allocation offset. Head/tail allocation masks were
widened as well. Generated C99 syntax checks pass; full rebuild/runtime and
audio playback verification remain pending.

Full host rebuild/link after the sound-frame alignment correction still faulted
at `NNSi_FndInitHeapHead`. Runtime registers showed `NNS_SndHeapCreate` had
again truncated the host pointer through `~3u`; its generated native copy now
uses a pointer-width mask. The next run completed frame-heap construction and
initial sound-group loading, then exposed a second fixed-width pointer field:
`NNSSndArcFatEntry.loadedData` is part of the 16-byte DS FAT record and cannot
hold a native pointer. The generated native copy of `nns_snd_arc.c` now keeps
that cartridge record unchanged and stores loaded host pointers in a per-arc
side table. Source generation, C99 syntax, full host build/link, and runtime
progress past `SND_AssignWaveArc` are verified. The latest run faults in
`GFL_USE_InitSndStack` while dereferencing a sound heap pointer recovered from
the sound-stack global; investigation of the native global layout is ongoing.
No complete frame, audible output, PS4 compile, package, or hardware test is
claimed.

GDB watchpoint caught the stack corruption during `GFL_USE_InitSndStack`: the
native pointer write at `_SndStack.heapPtr` spans bytes belonging to the next DS
global, `_SndSlots` (whose DS address is exactly `_SndStack + 0x0C`). The
generated `gfl_use.c` copy now stores that host-only pointer in a native static
and routes its uses there, leaving the cartridge data block at DS width. C99
syntax and full host build/link pass. Startup now reaches
`GFL_USE_SetStereoOutput -> NNS_SndSetMasterPan -> AllocCommand`; the current
fault is a corrupt command free-list pointer in the recovered `sFreeList` /
`sCommandArray` data layout. A hardware watchpoint confirmed the stack field
stays full-width through initialization. No complete frame or audio output is
claimed.

The native boot runner now completes 60 simulated frames for the extracted
English Black data set. Startup exercised overlay 88's title/logo path,
including archive-backed character and palette uploads. The host-only
translation keeps DS `NNSG2dPaletteData` and `UnpackedGfxBlock` offsets at
32-bit width, resolves their payloads relative to the resource block, and
dispatches palette loaders through the native ARM9 code map. It also retains
the archive allocation pointer separately for correct cleanup. A full
`eidos_boot` build/link and `--frames 60 --no-window --watchdog 10` run passed
with 60 VBlank interrupts. This validates reconstructed game startup on the
host diagnostic runner only; it does not verify graphics presentation,
OrbisOS compilation, SDK packaging, audio output, a PS4 device, or gameplay.

Follow-up runtime tracing caught two more native-width translation defects.
Palette data offsets are now read directly from the fixed DS field at TTLP
body offset `0x0c`, avoiding LP64 struct padding. The title path then ran into
overlay 179; its script-step and command tables now resolve four-byte DS code
addresses through the loaded overlay map, and the script cursor remains a DS
address translated through `bw_ds_ptr` when read. Sound heap setup now reserves
native `NNSSndHeap` and `NNSiSndHeapLevel` sizes and sets the level-list link
offset to the widened `NNSFndList` size. The host build/link passes and a 600
frame request advances to frame 354, overlay 179. It then faults in
`OS_WakeupThread`/`remove_link` during the first cinematic fanfare load, with a
malformed mutex waiter link (`0x200007fff`). Thread/mutex list layout is the
next investigation. No rendered title screen, audio output, Orbis build,
package, PS4 test, or gameplay verification is claimed.

## 2026-11-24 — Native title animation and SBC dispatch follow-up

Reproduced the animation failure under GDB. `stubs/reimpl_0204D340.c` and its
duplicate for `0204D360` read the DS `AnimCtl.anim_bank` offset (`+0x08`) on an
LP64 build, where the widened field is at `+0x10`. Added an LP64 layout for
these boot reimplementations; the 32-bit DS paths are unchanged. The first
regenerated link exposed two build-system issues: generated old-style
prototypes conflicted with host libc and NNS allocator declarations, and
game-spelled port reimplementations were not counted as definitions before
open-stub generation. `tools/bootlink.py` now skips the `memcpy` implicit
prototype and accounts for port definitions through the gamespell mapping;
the NNS allocator source includes its declaring header.

The host Debug `eidos_boot` then compiled and linked. Runtime passed cell
animation sequence setup and entered the title demo's G3D draw. LP64 dispatch
now uses native handlers for the DS SBC command table, joint scaling/matrix
tables, texture matrix modes, material/shape default handlers, and the 4x4
texture matrix builder table. Each dispatch index follows the corresponding
DS table order; the 32-bit path still uses the original tables. The latest
GDB stop is in `NNS_G2dRndCoreDrawCellVramTransfer`: surface callback fields
contain adjacent 32-bit DS function addresses when interpreted as LP64
callbacks. Surface construction and its split between core and renderer
surface layouts are the next investigation.

Verified: host build/link; runtime reached the title 3D demo and first 2D
cell-draw setup. Not verified: stable title screen, complete presented frame,
audio output, native Orbis compilation, SDK package creation, PS4 hardware
behavior, or gameplay. The SDK 12.508.041 tool binaries remain Windows PE
files on this Linux host, preventing official target validation.

## 2026-11-24 — Native render-surface layout and title-loop runtime

Added a 64-bit `CLACT` surface layout with the complete 0x78-byte native
`NNSG2dRenderSurface` prefix and Clact-only fields after it. Its OAM, affine,
and visibility callbacks are resolved from the known title selectors to
native functions; the original 32-bit overlay layout and table path remain
unchanged. GDB confirmed the surface view rectangle and type values occupy
the expected native offsets. The renderer-core unit had also forced
`GAME_TYPES_S32_LONG`; that now applies only to 32-bit builds so DS `s32` and
fixed-point values remain 32-bit on LP64.

Title animation exposed dispatch through the DS-width animation function
tables. LP64 now dispatches speed and reset operations directly by animation
kind, while the 32-bit path still uses its original tables. The native
renderer also treats a null cell payload as an empty draw and returns before
renderer callbacks; this guard is LP64-only and is a diagnostic/runtime
robustness behavior, not proof that all title animation data has been
resolved.

Verified: host `eidos_boot` rebuilt and linked; the English Black test data
ran through 6,000 simulation frames and 6,000 VBlank interrupts without a
crash. This is host diagnostic execution only. There is still no presented
frame or verified title-screen output, no Orbis target build, no SDK package,
and no PS4 hardware or gameplay verification.

## 2026-11-24 — SDK compiler gate and DualShock 4 diagnostic input

Re-ran the SDK checker against the installed 12.508.041 SDK root. Headers,
target libraries/modules, official Orbis compiler tools, and SDK version are
present; Publishing Tools are absent. Running the `ps4-debug` CMake preset
reached compiler detection and failed exactly when Linux tried to execute the
SDK's Windows PE `orbis-clang.exe` (`Permission denied`). No target object was
produced. A host `-fsyntax-only` attempt with Sony target headers is not valid
on this Linux ABI because the target libc headers conflict with glibc types;
it is not treated as a PS4 build result.

Using declarations in the installed `pad.h` and user-service headers, added
an isolated launch-user controller adapter under `engine/platform/ps4/` and
wired the minimal video diagnostic to initialize UserService, obtain the
launch user, open that user's standard pad, map Cross/Circle/Triangle/Square,
D-pad, L1/R1, and Options to the Eidos keypad word, and end the diagnostic on
Cross. It also queries the official controller-information API and samples
raw stick and touchpad state plus touch resolution for later layout mapping.
Controller startup remains nonessential to the color-bar diagnostic and
reports errors instead of claiming success. Target compilation and hardware
input behavior remain unverified. The production Eidos backend still needs
reconnect handling, game-layout cursor/touch mapping, audio, storage, saves,
and lifecycle.

The separate SDL window diagnostic also fails on this Linux host: its DBus
thread's libc `socket()` call is interposed by the boot runner's reconstructed
game overlay symbol and reaches the overlay trampoline with no resident game
overlay. The headless 6,000-frame diagnostic passed at that point; this desktop
symbol collision is not evidence about the native Orbis path.

## 2026-11-24 — Extended host title capture

The current `build-host-boot/eidos_boot` binary completed a new headless
6,500-frame run against the private English White extraction: all 6,500 VBlank
interrupts were delivered, and overlays 10, 11, and 88 remained resident. A
frame-6500 capture was written outside the repository. It contains the White
title logo and the animated Zekrom title scene. The dump reports 3,508 polygons,
5,902 vertices, 15 decoded textures, and zero unsupported geometry flags for
that frame. Follow-up capture at frame 7600 also completed. A 60-frame scripted
A press during the title run did not advance to a different scene; menu input
progression therefore remains unverified. These are software-rendered host
captures, not proof of visual parity or PS4 presentation. The prior 4,500-frame
heap failure and 6,000-frame ceiling entries above describe earlier snapshots
and are superseded by these runs.

## 2026-11-24 — Connect DualShock input to the game frame

The PS4 game boot now starts UserService against the launch user and feeds the
PS4 Pad adapter into `bw_input_set_host()` immediately before each original
game input frame. DS-compatible face buttons, directions, shoulders, and the
system-visible Options mapping reach the game keypad. Touchpad samples are
scaled using the controller-reported resolution into the DS bottom-screen's
256x192 coordinate space; release or disconnect produces an unpressed sample.
When the touchpad is idle, the right stick moves a bounded 256x192 virtual
stylus and R3 holds the touch contact. The adapter's initialized state permits
bounded pad-open retry when launch begins without an available controller.
Compile-time defaults now precede PS4-specific includes.

Validation: reviewed the adapter against SDK 12.508 target `pad.h` and
`user_service.h`; `tools/ps4/check_sdk.py --sdk ... --json
--allow-incompatible-host` reports target headers and libraries present. The
host `eidos_boot` target rebuilt and linked successfully, but its host
configuration excludes the PS4 conditional branch. The `ps4-debug` configure
was also attempted with the installed SDK path: CMake found
`host_tools/bin/orbis-clang.exe`, then failed to execute that Windows PE
compiler on Linux (shell exit 126, permission denied). The PSSL compiler is
also Windows PE and Publishing Tools are absent from PATH. JSON and
`git diff --check` validation pass. No Orbis build or hardware test is claimed.

## 2026-11-24 — Isolate desktop environment-variable use

The SDK's installed target `stdlib.h` does not declare `getenv` or `setenv`,
while the existing boot runner used them for host diagnostics, launch options,
and `BW_DATA_ROOT`. Replaced boot-runner reads with `boot_getenv()`: non-PS4
builds preserve the existing libc behavior, while PS4 currently returns no
environment value. Launcher `boot_setenv()` calls now report once that PS4
settings storage is not connected instead of requiring an undeclared API.
This is an explicit temporary platform boundary; the PS4 configuration and
user-ROM storage provider remains required before game data can be selected.

Validation: the PS4-conditioned `demo/eidos_boot.c` passes host compiler
syntax-only checking with SDK 12.508 headers and a temporary compatibility
header for two BSD aliases absent under the host's strict-C99 header mode.
`audio_ps4.c` and `input_ps4.c` separately pass host syntax-only checking
against those SDK headers. No target objects were emitted; the Sony compiler
and runtime remain unverified.

Follow-up audit found that platform-independent sources also call `getenv`,
while the installed Orbis `stdlib.h` has no such declaration. Added
`sdk/plat_env_ps4.h/.c` as a PS4-only compile boundary that maps those optional
environment reads to an explicit no-environment result. The `eidos` target
propagates the boundary to consumers, and `eidos_boot_game` receives the
compile option as well. Syntax-only checks of the PS4-conditioned environment,
save, and VFS sources pass against SDK headers. ROM selection and settings
storage remain separate, unimplemented providers; other platform builds do
not use this boundary.

Configured the full PS4 CMake graph with SDK 12.508 paths and Linux Clang only
for generation inspection. It generated the full 427-unit boot and 949-unit
overlay graph, included the environment-header option on `eidos` and
`eidos_boot_game`, included `save_ps4.c` in `eidos_platform_ps4`, and carried
`-lSceSaveData_stub_weak` into the final link command. The generated link
command also contains the SDK's Windows `orbis-bin.exe` post-build step. No
commands in that graph were executed; this is not an Orbis compile or link.
The regular host `eidos_boot` remains buildable and is up to date after the
PS4-only changes.

## 2026-11-24 — Check VideoOut/GNM submission result

Inspected SDK 12.508 `gnm/platform.h`: `flushGarlic()` is the SDK's CPU-write
flush for Garlic memory, and `submitDone()` returns an SDK status while
establishing the per-frame GNM submission boundary. `video_ps4.cpp` already
flushed before its direct VideoOut flip but ignored the `submitDone()` result.
It now returns that status after recording the successfully accepted flip and
releasing the back-buffer ownership state. Thus a boundary error is surfaced
without pretending the VideoOut flip was rolled back. This is a source-level
correction only; the video file still cannot be compiled by the installed
Windows-only Sony compiler on this Linux host, and hardware behavior is
unverified.

Also hardened the SaveData mount-path copy against `snprintf` failure and
large caller buffer sizes. The SaveData/platform-environment syntax checks
against SDK 12.508 headers, `git diff --check`, and incremental host boot build
pass; these checks do not compile target objects.

## 2026-11-24 — Correct streaming audio resampler history

Aligned the 32.768 kHz-to-48 kHz Catmull-Rom resampler to a continuous sample
timeline. The three retained input frames now precede each submitted input
block, output timestamps are rebased to that retained history, and the
interpolation phase remains in range across block boundaries. History updates
are staged before copying so blocks shorter than three frames cannot overwrite
samples still needed to build the next history window. This remains a
sample-rate conversion path; it does not add replacement instrument samples or
a classic/enhanced audio mode.

Validation: an isolated streaming model processed 1,000 consecutive 546-frame
blocks (799,802 output frames) and 80 one-frame blocks, checking cubic lookahead
bounds and phase validity after every boundary. `git diff --check` passes. The
model is not a target audio test: Sony's compiler cannot execute on this Linux
host, and AudioOut behavior has not been tested on PS4 hardware.

The edited `audio_ps4.c` also passes host Clang `-fsyntax-only` with SDK 12.508
headers. An incremental host rebuild was attempted, but this current shell has
no `cmake` executable (`command not found`), so that build could not run in
this turn. This does not change prior recorded host build results.

Correction: CMake is not on this shell's `PATH`, but the active build-tools
environment contains it at `/tmp/eidos-build-tools/lib/python3.14/site-packages/cmake/data/bin/cmake` with Ninja at `/tmp/eidos-build-tools/bin/ninja`.
Using those explicit paths, `build-host-boot` reports the `eidos_boot` target
up to date. Host Clang syntax-only checks also pass for all four isolated PS4
backend translation units (`audio_ps4.c`, `input_ps4.c`, `save_ps4.c`, and
`video_ps4.cpp`) against the installed SDK headers; C++ emits five deprecation
warnings from SDK `type_traits.h`. These checks do not produce Orbis objects.

## 2026-11-24 — Connect the PS4 boot frame to VideoOut

The PS4 boot path now initializes VideoOut after UserService, allocates the
frame-hook's two DS-sized RGBA buffers, and installs a PS4-specific render
callback. Each callback uses Eidos's existing CPU DS compositor, writes both
screens at integer 3× nearest-neighbour scale into a centered side-by-side
layout in the 1920×1080 direct-memory scanout buffer, then submits the flip.
The existing simulation still advances once per original game frame, and the
VideoOut double-buffer wait provides presentation pacing. Partial video
initialization is cleaned up when possible and remains tracked for shutdown if
cleanup itself fails.

This is explicitly a transitional diagnostic path: it does not upload a GPU
texture, render game layers at 1080p, implement the final unified screen, or
pass the native-renderer acceptance gate. It makes the actual Eidos-composed
game frame available to target display testing once an authorized PS4
environment and the Sony toolchain are available.

Validation: the PS4-conditioned `demo/eidos_boot.c` passes host Clang
syntax-only checking using SDK 12.508 headers plus a temporary header for
BSD aliases absent in the host's strict C99 environment. The VideoOut C++ source
also passes host Clang syntax-only checking against SDK headers (five
deprecation warnings originate in SDK `type_traits.h`). The regular host
`eidos_boot` rebuilt and linked successfully with the PS4 branch disabled;
`git diff --check` passes. None of these checks emits an Orbis object or
verifies display output, scanout channel order, timing, or hardware behavior.

Follow-up: SDK `video_out.h` defines `A8R8G8B8_SRGB` as MSB-first with blue
at the least-significant byte, and provides `B8_G8_R8_A8_SRGB` as its
GNM-friendly alias. The diagnostic packer therefore writes the source RGBA
bytes into the documented B,G,R,A scanout order. Composition, back-buffer,
and flip failures now emit one warning and disable only diagnostic
presentation; the video object remains available for orderly shutdown. The
PS4-conditioned boot syntax check, regular host rebuild/link, and
`git diff --check` pass after this handling change.

## 2026-11-24 — Keep Orbis import cleanup within known directories

Reviewed the SDK-backed installer filesystem cleanup before treating the new
ROM-import path as safe for SaveData. The official SDK headers expose
`sceKernelGetdirentries` and `struct dirent`, but no `lstat`/`readlink` API.
Because `stat()` follows symbolic links, the previous recursive remover could
not safely classify an entry through metadata alone. It now recurses only
when the SDK directory record identifies `DT_DIR`; all other entries are
removed as leaves. An unknown entry that is actually a directory therefore
causes cleanup to fail safely rather than traversing an uncertain path. The
installer's existing extraction and rollback logic reports that failure.

Validation: host Clang `-fsyntax-only` passes for the Orbis branch of
`install/fsutil.c` against SDK 12.508.041 headers. Host `test_extract` and
`test_dataroot` both pass, and `git diff --check` passes. Sony target compilation
and SaveData behavior remain unverified because the installed Sony tools are
Windows executables on this Linux host.

## 2026-11-24 — Make the 48 kHz stream resampler chunk-invariant

Extracted the PS4 audio resampler into a small platform-independent unit and
added `test_ps4_resampler` to the host CMake test graph. The first run caught
that accumulating the 32768/48000 source phase in `double` changed PCM with
different game-frame chunk boundaries. Replaced that state with integer phase
ticks: the ratio reduces exactly to 256/375, so chunk partitioning now yields
bit-identical output. The test compares one large block with varying
546/547/548-frame chunks over 218,800 source frames, then compares one large
block with 400 one-frame calls. It also checks the output duration ratio.

Validation: the actual resampler unit and test compile with host Clang using
`-Wall -Wextra -Werror`, and the test passes. `audio_ps4.c` passes syntax-only
checking against SDK 12.508.041 headers. The existing host CMake graph then
regenerated, built `test_ps4_resampler`, and CTest passed it (1/1). This remains
DSP unit evidence only: AudioOut submission, sustained timing, and the classic
comparison mode are not verified on hardware.

Follow-up: bounded the public resampler input so hostile or corrupted frame
counts are rejected before the exact phase arithmetic can overflow. The host
test now checks oversized-count and insufficient-output-capacity rejection
leave the stream state unchanged. The direct strict-Clang test and the CMake
target/CTest both pass after this change.

## 2026-11-24 — Read stat fixtures through the cartridge language map

The host `test_stats` failed six nature-adjusted outputs even though the
matched stat formula and personal-data bytes were correct. GDB showed that the
runtime had loaded the White cartridge's nature table through
`bw_lang_relayout_arm9`, while `tools/fixtures.py` read the English Black
address directly from White's unrelocated `arm9_dec.bin`. Aletheia's
`layout/langmap/white.tsv` maps canonical `0x0209E324` to White's source
address `0x0209E33C`; the fixture generator now reads the target address from
the selected cartridge's official map, selected by `header.bin` game code.
Unsupported/English Black data keeps the direct-address behavior.

Validation: regenerated fixtures from the local White extraction; the
expected stats now match the runtime table, and CMake rebuilt `test_stats`
with CTest passing (1/1). This is host test-fixture correction only; it does
not verify PS4 gameplay or change the matched game calculation.

Follow-up: reran all 109 registered host tests. 101 passed, six failed, and
five were skipped or disabled. In addition to the previously recorded sound,
overlay, LP64 relocation, and LP64 boot failures, `test_fs` now reports a
real-data mismatch between path-open and direct-window reads of archive
`a/0/0/2`; that comparison needs investigation. The five skipped/disabled
checks are `test_picker`, `test_extract_rom`, `test_ovlink_real`,
`test_ovlink_real_stub`, and `test_firstrun_rom`. The suite completed in
86.76 seconds. `test_stats`, `test_text`, `test_vfs_members`, and
`test_ps4_resampler` pass in this run.

The `test_fs` mismatch was then traced with GDB to its test-only `File`
storage still being 0x48 bytes on LP64. `FS_InitFile` correctly clears the
native 0x80-byte `BW_FSFILE_SIZE`, which overwrote adjacent local read buffers
in the undersized test object. The fixture now sizes its storage from
`BW_FSFILE_SIZE`; the rebuilt `test_fs` and its real-data comparison pass
(1/1). No serialized DS structure was widened. The remaining full-suite
failures still require a fresh suite run after this targeted fix.

The sound suite's broad LP64 failures were also test ABI drift: its test-side
`SharedWork` used `unsigned long` for fields shared with the ARM7 sound
driver. The driver's copy correctly uses fixed `u32` fields, so the test was
observing the wrong offsets on 64-bit hosts. `tests/test_snd.c` now declares
the fixed-width wire layout and asserts its 640-byte size. Both
`test_snd` and `test_snd_data` pass after rebuilding. This aligns the host
test with the DS wire format; it does not establish Orbis AudioOut behavior.

The real overlay-table test likewise compared White's raw y9 values directly
with the English Black build metadata. It now initializes the runtime
language map and checks overlay identity, translated RAM addresses, file ids,
FAT extents, and translated ov230 initializer pointers. Exact size,
compression, and initializer-range comparisons remain for English Black,
where those fields are expected to match byte-for-byte; White legitimately
differs in those cartridge-specific values. The rebuilt `test_overlay` now
passes (1/1). This validates host metadata translation, not complete overlay
code coverage or PS4 gameplay.

`test_boot_run` had an obsolete LP64 expectation that the diagnostic boot must
refuse. The current boot deliberately opts into unrelocated LP64 diagnostics
and reaches its title-scene frame milestone; the test now requires the
explicit movable-host relocation warning, all requested frames, and the
expected resident overlays before passing. It also states that this does not
verify pointer relocation. The targeted boot run passes (1/1), reaching 6,000
frames with overlays 10/11/88. The separate `test_armdata_real`
test still had pointer-truncation failures at this point; those are traced in
the follow-up below. The general LP64 relocation gate remains incomplete.

Follow-up on `test_armdata_real`: GDB localized its final LP64 failures to
`OVERLAY_LAUNCH_Driver` narrowing a procedure data descriptor and an object
argument to `u32` before `PROCSYS_PushGlobal`. The generated LP64 matched
source now converts named `d_XXXXXXXX` data descriptors and the scheduler's
third (DS-address) argument through `bw_ds_wire_addr`; other pointer
arguments are deliberately left alone unless their type/semantics are proven,
since executable function pointers need a separate address mapping. The test
shim models scheduler lookup by translating valid DS words back through
`bw_ds_ptr`. New dsaddr unit coverage passes, and rebuilt `test_armdata_real`
passes (1/1, 269 checks). The broader relocation refusal remains unchanged.

Validation after all of these corrections: the complete `build-host-boot`
target rebuilt successfully, then all 107 enabled CTest tests passed. Three
tests were skipped (`test_picker`, `test_extract_rom`, `test_firstrun_rom`)
and two real-overlay-link tests were disabled (`test_ovlink_real`,
`test_ovlink_real_stub`). The suite took 91.84 seconds. This is host evidence;
the official Sony compiler remains unusable on this Linux host, so no Orbis
objects, eboot, package, firmware, or hardware behavior were validated.

# 2026-11-24 — Add GNMX GPU color-bar diagnostic

The standalone PS4 diagnostic now records a fullscreen GNMX draw into each
native 1920×1080 GNM render target. It embeds a new `sce_ps_lvp` PSSL shader
that emits eight color bars, uses separate Onion command-buffer and Garlic
shader/CUE arenas, then submits the command buffer together with the VideoOut
flip. The normal game path remains CPU composed and is not routed through this
diagnostic draw.

Validation performed on this Linux host:

- Host Clang syntax-checked `video_ps4.cpp` and the diagnostic `main.cpp`
  against SDK 12.508.041 headers with `__ORBIS__` defined and `-Werror`.
- Configured the PS4 CMake target graph with host CMake and inspected Ninja's
  graph and command generation. The color-bar `.sb` and embedded header are
  dependencies of `eidos_platform_ps4`; the generated command uses the SDK's
  documented `sce_ps_lvp` profile.
- `git diff --check` passed. GPU arena sizing now checks the alignment reserve
  before computing its total size.

These checks do not execute Sony's PSSL or target compiler. No Orbis object,
linked executable, `eboot.bin`, package, VideoOut output, or hardware behavior
has been verified. The GPU diagnostic is not the game's native renderer.

# 2026-11-24 — Pause simulation and audio in background execution

Added a PS4 boot-hook lifecycle poll using the SDK-declared
`sceSystemServiceGetStatus`, `sceSystemServiceReceiveEvent`, and
`SCE_SYSTEM_SERVICE_EVENT_ON_RESUME`. The hook checks status before the next DS
frame; while background execution is reported it does not advance simulation
and yields between status checks. On background entry, the AudioOut worker
discards queued presentation samples and acknowledges that it has stopped
outputting. Resume preserves the resampler's sample history, allows the worker
to prime again, and refreshes the GNM submission boundary. This does not yet
revalidate user/controller handles or prove Sony's suspend/resume behavior.

Validation:

- A host mock-SDK test exercises initial pause, stopped output, active-stream
  quiescence, two resume cycles, and clean audio shutdown. It passes as
  `test_ps4_audio_lifecycle`, including 25 consecutive CTest repetitions.
- Host Clang syntax checks pass for the modified AudioOut and video backends
  against SDK 12.508.041 headers. The PS4 boot branch also passes a host syntax
  check; because the Linux and Sony sysroots overlap on BSD system-header
  names, this check used two temporary typedefs outside the repository.
- Sony compiler, system-service execution, suspend/resume, AudioOut recovery,
  and hardware behavior remain unverified.

# 2026-11-24 — Upload game DS frames into per-buffer GNM textures

Connected the PS4 game's CPU DS compositor outputs to the GNMX presentation
path. Each back buffer now owns a separate 512×192 Garlic texture. The frame
hook packs the top and bottom 256×192 RGBA images side by side, binds that
texture with a point sampler, and draws it into the 1920×1080 GNM target using
a new PSSL compatibility shader. The shader places the two screens at the
existing centered 3× scale and preserves the previous black margins. Separate
textures prevent the CPU from overwriting upload data that a previous GPU
submission may still be reading.

This is an upload and GPU-composition milestone; the game content remains
256×192 per screen and this path is not accepted as native-detail 1080p.

Validation on this host:

- The video backend passes `-Werror` Clang syntax checking against SDK
  12.508.041 GNM/GNMX headers. The PS4 game-hook branch passes host syntax
  checking with the temporary BSD type aliases needed by the mixed sysroots.
- Generated-shader accessor C++ syntax checks pass with synthetic fixture
  binaries. The configured CMake/Ninja graph now includes the DS compatibility
  PSSL shader and its embedded header as dependencies of `eidos_platform_ps4`.
- The installed SDK reference defines `S_POSITION` as the pixel shader's
  screen-space position; the official basic-quad PSSL sample confirms the
  texture and sampler register syntax used here.
- The PSSL compiler, Sony target compiler, linker, package tools, and PS4
  hardware were not available for this validation.

# 2026-11-24 — Recheck the LP64 title-input milestone

Reran `test_boot_run` from `build-host-boot`. It passes at its configured
6,000-frame milestone and confirms resident overlays `10 11 88`; the CTest
log explicitly identifies this as the LP64 diagnostic path. That assertion
does not prove the title menu is displayed or that a scripted press reached
the game.

Ran the host boot through 8,000 frames with `START@4800` and `A@5000`, saving
the two-screen images at frames 5,000 and 7,999. The later capture still shows
the title scene. GDB then showed `bw_input_frame` holding `START` (`0x8`),
`KEYINPUT` at `0x3f7`, and `KEY_GetTrgSys` returning `0x8` to
`STARTMENU_TitleDemoCheckInput`. The title proc changes to state 4. At frame
7,999 that proc is still in state 4, whose source waits for the fanfare voice
slot to become inactive. The immediate blocker is therefore past DS input
delivery; voice completion and a subsequent new-game scene still need
verification. Captures were written under `/tmp` and are not project assets.

Validation: the existing boot CTest passed; the manual run reported 8,000
frames/VBlank interrupts and resident overlays `10 11 88`. This is host-side
LP64 evidence only. Sony compilation, target input, and PS4 hardware behavior
remain unverified.

# 2026-11-27 — First on-console run through the opening

Status: the game package installs on a PS4 Slim (firmware 13.52, jailbroken),
imports the player's ROM, boots the game, and the player reached the player's
bedroom after the opening. Sound, the heap faults and the storage faults below
were fixed from that run. Gameplay beyond the bedroom, battles on hardware,
saves across an update, and the display path's quality are not yet verified.

## What the console run found, each checked against the SDK 12.508 reference

- **SaveData directory names** may use only `a-z A-Z 0-9 - . @`
  (`SceSaveDataDirName`). An underscore made `sceSaveDataMount2` return
  `SCE_SAVE_DATA_ERROR_PARAMETER` (`0x809f0000`). Names are now
  `eidos-ps4-saves` and `eidos-ps4-game-data`. When SaveData is unavailable
  the platform layer falls back to plain folders under `/data/eidos`.
- **AudioOut:** the MAIN port is opened for `SCE_USER_SERVICE_USER_ID_SYSTEM`;
  a player's user id returns `SCE_DEVICE_SERVICE_ERROR_INVALID_USER`
  (`0x809b0001`).
- **Exit status:** the system reports a non-zero exit status of the main
  function as an application crash. All exits end with status 0; the real
  status goes to the run log. `sceSystemServiceLoadExec` takes only programs
  under `/app0/` and is not a way to quit.
- **Splash screen:** `sce_sys/pic1.png` stays over the application, system
  dialogs included, until `sceSystemServiceHideSplashScreen()` is called.
- **Message dialogs** run in another process: the status is `NONE` until it
  starts, then `INITIALIZED`, `RUNNING`, `FINISHED`. Waits end on `FINISHED`.
  The ROM prompt is a single OK button: confirm installs, back skips.
- **File size:** `fstat` is refused in the application sandbox for `/data`;
  the size is taken by seeking to the end. The SDK libc has no `fseeko`,
  `ftello`, `dup2`, `signal.h`, `sigaction` or `sceKernelDebugOutText`.
- **libc heap:** the default cap made the ROM import fail with out of memory.
  `sceLibcHeapSize` is unlimited and `sceLibcHeapExtendedAlloc` is 1.
- **USB:** `/mnt/usbN` is not visible from the application sandbox even when
  a file transfer client shows the drive mounted. The ROM search also covers
  `/data/eidos/rom`, which the application creates.
- **Run log:** stdout and stderr go to `EIDOS_LOG.txt` (a USB drive if one is
  accepted, else `/data/eidos`). A log without the closing `exit` line means
  the program crashed or hung.

## Faults found running the game at 8-byte pointers (host, AddressSanitizer)

All in `tools/dsaddr.py`, each with a unit test that fails without the fix:

- Ability, field, position and side handler registries are rows of 32-bit
  words on the DS; they are read as words, not native structs
  (`sdk/battle_registry.h`).
- Trainer AI script jumps are signed 32-bit offsets; added as unsigned to a
  64-bit cursor a backward jump landed 4 GiB ahead.
- The battle core's layout in `patch_ov093_btlv_core.c` differed from the
  game's header (two fields were ints, not pointers); LP64 offset asserts
  were added.
- The print stream's task work (`struct TextPrinter`) and the music switch
  set (`struct IssSwitchSet`) were allocated at their DS sizes. The print
  stream deleted its task and then cleared a field inside the freed block.
  These caused the libc heap error on the console and streaks in text boxes.
- Instrument banks: at 8-byte pointers the game keeps wave-archive links in a
  native side table, so the bank file's DS-width slot (`+0x18 + 8 * i`) that
  the sound driver reads stayed empty and no instrument note sounded. The
  slot is now written and cleared with the links.

## Tests added

`test_ps4_rules` (source rules from the items above), the `dsaddr` LP64 path
rules, `test_battle_registry`, `test_wav_level`, an AudioOut mock that rejects
a non-system user, and scripted boot scenarios (`test_boot_battle_trainer`,
`test_boot_new_game_intro`, `test_boot_intro_audio`) that skip without game
data. The host suite passes in full (127 tests; five skipped or disabled).

## Open

- A read a few bytes past a tile buffer when the title logo's characters are
  uploaded (AddressSanitizer, `GX_LoadBG1Char`).
- The sound driver's driver-info command is refused at 8-byte pointers (the
  game's reader expects its own native layout of the sequencer state, 0x1320
  bytes against the 0x11E0 the game hard-codes); the game does not depend on
  the answer yet.
- `gBtlEventFactorList` and `gBtlEventVarStack` are file-local in
  `btl_event.c` after the rewrite while `patch_ov093_btl_event.c` still uses
  the DS-bound externs; handler execution is unverified.
- Display: the DS frame still goes through the transitional 1080p path.
- Hardware: saves across a package update, battles, and performance.

# 2026-11-27 — Optimized build validation and visible touch position

Recovered state from the clean upstream integration branch rather than the
older dirty SDK checkout. Upstream HEAD was verified as `6d8a7a95`; the
Aletheia checkout matches the committed `995615a30f` pin. Existing native
SDK services, static overlay linkage, original serialized-data decoding and
offline shader compilation are useful foundations. The transitional renderer
still rasterizes game 3D on the CPU and uploads DS-resolution screens; a 1080p
scanout does not establish native-detail rendering or measured 60 FPS.

The optimized host trainer replay exposed a native output-pointer defect:
`BTLV_MCSS_PlayCry` supplied a four-byte local word to
`BTL_MAIN_GetVoiceOfSlot`, which writes a native pointer. GDB stopped at the
stack-canary failure in the cry caller. The LP64 adaptation now supplies a
`PerapVoice *` slot and converts its value into a separate `void *` slot for
`PM_VOICE_Play`, preserving pointer types and the no-recording path. The
32-bit source remains unchanged. The new regression fails against the old
generator. All 15 LP64 path-rule tests pass, and the corrected optimized
trainer scenario completes 8,000 frames. That scenario checks survival and
overlay residency, not complete battle mechanics or return to the field.

The initial optimized host suite had three failures: the trainer defect and
two sandbox-dependent tests (localhost sockets and application cache access).
Both sandbox-dependent tests pass outside the sandbox. Optimized new-game
intro and intro-audio scenarios also pass. Three tests skip for unavailable
external inputs and two remain disabled; these are not validated behavior.

The game release configure preset now explicitly selects `-O2 -DNDEBUG` for
C and C++, with a `ps4-game-fpkg` build preset. A packaging target's name did
not previously guarantee optimized compiler flags. The existing optimized
SDK build uses explicit `-O2` cache flags; its configuration is recorded
separately from the preset for provenance.

The user reports touchpad-to-letter cursor misalignment, missing keyboard
highlight graphics, and missing settings selection graphics. The presenter
previously hid its stylus marker during touchpad contact. Gameplay input and
the marker now share one bounded coordinate conversion; contact displays the
marker at the exact submitted DS touch position. Host tests cover the center,
edges, out-of-range samples, zero resolution, release and disconnect. This
provides aiming feedback but does not establish a fix for the game's missing
selection graphics. Investigate keyboard/settings highlights and missing
starter sprites as potentially shared rendering defects; do not substitute
the port marker for game UI fidelity.

Critical path: validate the optimized SDK package and compare console phase
timings; reproduce missing selection/sprite rendering; validate normal battles,
save/reload and updates on hardware; implement the production graphics backend.
Console installation, performance and visual verification of these new changes
are pending. Do not label this checkpoint a verified playable alpha.

# 2026-11-27 — Encounter heap-query closure

The user-reported battle flicker crash has concrete console evidence: the run
stops at frame 5302 with a panic in sub_02060E6C, overlays 10 11 18 20 21 24 30
73 resident. The old LP64 boot exclusion removes the canonical typed free-list
query even though Aletheia now supplies it. Retain both arena queries in the
boot closure and forward the historical largest-block name to its canonical
implementation. This restores real queries over the native arena; it does not
claim that malloc-backed allocations have DS arena fragmentation semantics.

A source-derived compiled regression uses the actual adapted ExpHeap and
MBlock declarations, the actual query bodies, and the historical-name
forwarders. Empty lists, multiple blocks, changed lists, and signed alignment
requests from 4 through 256 bytes pass. The test also exposed the LP64
largest-block adaptation's remaining 16-byte DS payload offset and its separate
HeapBlock view. It now reads MBlock and uses sizeof(*blk). Against the pre-fix
generator the executable fails its aligned-capacity check (exit 5).

The heap query may be reached from allocation-failure diagnostics. Print the
original requested heap, size, site pointer and tag before the diagnostic walk,
so a secondary failure cannot mask that request. Console verification is still
required; the stub panic alone does not prove the original allocation failed.

A read-only copy of the console save completed a 14000-frame host replay, but
without entering the encounter. A debug-injected normal encounter instead
faults in the legacy debug_party_count helper through its fixed GameSystem
field view. This is a distinct diagnostic LP64 boundary, not a reproduction of
the console crash, and must not be reported as such. The console save was not
modified. The battle-only replay remains useful but skips the transition.

SDK compilation/package validation succeeded for b42be6c before this heap batch;
the heap batch is rebuilding. Update target evidence only after that build and
physical retest. The prior package has not been replaced on the console.

The generated boot cut list exposed the deeper closure issue: address-named
forwarders themselves mark the canonical functions as replacements by their
shared DS addresses. Removing only explicit exclusion rows is insufficient.
The game-boot source selection must also omit those query stubs. Non-game and
small configurations retain their explicit fallback diagnostics. The new test
checks the actual generated boot cut list and library source list, in addition
to runtime query values, and rejects the previous generated configuration.

For the normal-encounter reproduction, replace 25 UI reads of GameSystem's
fixed DS game-data/field-map offsets with GAMESYSTEM_GetGameData and
GAMESYSTEM_GetFieldMap. Shared typed accessor helpers now serve the diagnostic
party, encounter, warp and related consumers. The actual optimized host compile
command passes a syntax check with implicit declarations treated as errors.
Runtime validation follows the rebuilt game; this does not by itself establish
normal encounter completion.

Both host and official SDK links verified that the canonical query bodies now
survive, and caught two remaining library references to their historical
sub_02060E6C/sub_02060E94 names. These are link aliases, not replacements.
Compile sdk/heap_query_aliases.c directly into the boot after closure planning,
so address-based shim selection does not suppress its callees. The compiled
GCC/Clang regression links the actual production aliases to source-derived
canonical query bodies. Both links are being rerun with that source included.

The broader host build caught a shared-library regression in that initial
source-selection approach: eidos_view does not link the boot's canonical game
objects, so removing the library's fallback aliases leaves it with unresolved
names. The final boundary retains the weak forwarding aliases in libeidos and
excludes only those alias files from the boot planner's shim inventory. The
canonical query bodies are then linked by the game closure, and the same
library still supports smaller tools. The temporary boot-only alias source is
removed. The compiled fixture tests the production weak forwarders; the build
regression checks shim_sources_gen.txt rather than incorrectly forbidding
aliases in the shared library. Rebuild the complete host target set as well as
the game executable to validate this boundary.

# 2026-11-27 — Native control-flow defaults: BG dimensions and naming grid

Bounded question: determine whether compiler-reported uninitialized reads in
the shared background dimension helper and naming grid mode converter are
valid native paths, and stop after classifying those two routines. The prior
official build reported the affected callers; source inspection supplied the
missing control-flow evidence.

`BG_SYS_GetScreenSizeInTiles` writes both outputs for size codes 0 through 5
and previously wrote neither for any other code. Native generated code now
returns an empty 0 by 0 extent for an invalid code, which makes all tile-map
callers clip safely. A compiled regression checks all six valid mappings and
invalid codes 6 and 255. The official Orbis object no longer reports the
width/height warning family.

`NAMEIN_GRAPHIC_ConvertCellMode` has one caller. That caller returns for an
unchanged mode and invokes conversion only when either the old or new mode is
the symbol grid, so exactly one conversion direction is valid. Native
generated code now rejects any other pair as a no-op before reading callback
and extent locals. A compiled regression checks symbol-to-grid,
grid-to-symbol, and an invalid pair against the transformed production
function. Official Orbis and optimized host compilation no longer report its
four uninitialized locals.

The separate non-Japanese `NAMEIN_GRAPHIC_KanaGetBox` `xy[0]` warning is
classified as proven compatible for this configuration: the branch reading
`xy` is reached only when `NAMEIN_GRAPHIC_ComputeGridValue` returns 1, and
that return path writes both coordinates. It remains unchanged.

Validation on the uncommitted integration tree: focused compiled regressions,
Python compilation, `git diff --check`, official SDK ELF link, optimized host
link, `test_dsaddr`, `test_boot_run`, and `test_boot_new_game_intro` pass. Two
fixed-epoch GoldHEN packages compare byte-for-byte and both pass
`verify_fpkg`; ELF SHA-256 is
`971691acc6417a6771a942c82cd4f3e79ea1292cb722c2be2a573ab74354a346`
and FPKG SHA-256 is
`efd0d5925e37dc5f440f80686b7f679067006497e2d4329122a7b245990546b2`.
This validates the bounded native control-flow corrections, not complete
keyboard interaction, graphics compatibility, or physical-console behavior.

# 2026-11-28 — Overworld movement attribute fallback

Bounded question: determine whether the two `field_player.c` attribute
accessors can return an indeterminate local, and choose a subsystem-defined
fallback rather than blanket-zeroing the warning. The White reference ROM was
extracted with the repository's `ndsrom.py` and `delink.py` tooling. The
`FIELDMAP_GetMoveKind` literal points at White address `0x021D35C0`, whose four
bytes are exactly `00 01 02 00`: fixed controller types select grid, nogrid,
hybrid, and grid. Normal hybrid creation and switching writes mode 0 or 1.

The remaining invalid path is malformed persisted hybrid state. The recovered
save accessor returns an unchecked byte, and hybrid creation passes any
nonzero value through `FIELDMAP_CTRL_HYBRID_SetMode`, which stores that value
as the active mode. `FIELD_PLAYER_GetNowAttribute` and
`FIELD_PLAYER_GetFrontAttribute` previously assigned their local only for
movement kinds 0 and 1. Native generated copies now initialize both locals to
`0xFFFFFFFF`, the map-attribute subsystem's established absent-tile sentinel.
`MAP_ATTR_IsPresent` rejects it and `MAP_ATTR_IsBlocked` treats it as blocked,
so malformed state fails closed while all valid grid and rail paths are
unchanged. Aletheia's byte-matching source remains untouched.

A source-derived compiled regression executes both transformed production
functions and checks grid, rail, and invalid movement kinds. Python
compilation and `git diff --check` pass. The official compiler rebuilt only
`field_player.c`; both `-Wsometimes-uninitialized` diagnostics disappeared,
the full Orbis ELF linked, and an immediate repeat reported no work. The full
optimized host suite passed all 130 executed tests (three skipped, two
disabled), including boot, new-game intro, intro audio, and trainer battle.

Two independently staged GoldHEN packages built with
`SOURCE_DATE_EPOCH=1764201600` compare byte-for-byte. Both pass all 28
`pkg_validate` checks and `verify_fpkg`. ELF SHA-256 is
`c011e5d303f700db22c78cfb0f3a0b5ee5164a9b7b862d2b600df6579db0eb5f`;
FPKG SHA-256 is
`dc6fbb80848c07b785b10c8f6d7e493335615027006fa08ad6f903a827104dbd`.
The packages are under `/tmp/eidos-fieldattr-fpkg-{a,b}`. No console upload,
installation, remote push, commit, or physical performance claim is part of
this checkpoint.

# 2026-11-28 — Field-model lookup not-found contract

Bounded question: determine whether the `FLDMMDL_AddMmdlHeaderById` result can
remain indeterminate after an exhaustive NPC-header search, and whether a
subsystem-defined failure value exists. The function has two callers,
`SP_POKE_GIMMICK_SwapNpcEventMain` and
`SCRCMD_FLDMMDL_AddPartyFollowerMmdl`. Both invoke it only when the zone's
NPC count is nonzero and check the returned model against null before
pausing it. This establishes null as the intended native not-found result and
keeps the recovered `do` loop's positive-count precondition unchanged.

The generated native copy of `src/game/ov010/fldmmdl.c` now initializes the
result to null. Aletheia's byte-matching source remains untouched. A
source-derived compiled regression executes the transformed production
function and covers an eligible match, an object-ID miss, an event-ID-none
record, and an event-flag-suppressed record. The source transformation is
fail-closed if the recovered function changes.

Python compilation, the focused tests, and `git diff --check` pass. The
official compiler rebuilt `fldmmdl.c` without its former
`-Wsometimes-uninitialized` diagnostic, and the optimized Orbis ELF linked;
an immediate repeat reported no work. The full optimized host suite passed all
130 executed tests (three skipped, two disabled). The ELF remains byte-for-byte
identical to the preceding release build because
`-ftrivial-auto-var-init=zero` already imposed the same machine behavior; its
SHA-256 is
`c011e5d303f700db22c78cfb0f3a0b5ee5164a9b7b862d2b600df6579db0eb5f`.

Two independently staged GoldHEN packages built with
`SOURCE_DATE_EPOCH=1764201600` compare byte-for-byte. Both pass all 28
`pkg_validate` checks and `verify_fpkg`; their SHA-256 is
`dc6fbb80848c07b785b10c8f6d7e493335615027006fa08ad6f903a827104dbd`.
The packages are under `/tmp/eidos-fieldmodel-fpkg-{a,b}`. No console upload,
installation, new branch, pull request, or physical performance claim is part
of this checkpoint.

# 2026-11-28 — Script movement talk target

The field script model lookup reserves object ID `0xF1` for the current talk
target. Its recovered branch discarded `SCRCMD_WORK_GetScriptWork` and returned
an indeterminate model pointer. Other commands in the same module obtain the
talk target with `SCRIPT_WORK_GetTargetObj`, and the movement command already
skips a null model. The generated native copy now uses that accessor for
`0xF1`; the move-code `0x30` and ordinary object-ID paths are unchanged.

A compiled test extracts the transformed production function and exercises
all three IDs plus an absent talk target. Python compilation and
`git diff --check` pass. The official Orbis compiler rebuilt
`scrcmd_fldmmdl.c` without the `mmdl` uninitialized warning and linked the
optimized ELF (SHA-256
`fd302cb535576a4e80087f527fc9b697071b50ca0b23c255917e48ea3a10e5a3`).
The optimized host build linked, and `test_dsaddr`, `test_boot_run`, and
`test_boot_new_game_intro` passed against this checkpoint. The neighboring
`found` warning remains unresolved and requires separate control-flow review.
Physical-console behavior is not established by these host tests.

# 2026-11-28 — No-event direction search

Bounded investigation: decide the behavior of
`SCRCMD_FLDMMDL_TurnPlayerToFrontEvent` when all four direction searches fail.
`EVENTDATA_SYSTEM_SearchPosEvent` explicitly returns null when no eligible
position event exists, including absent event tables. The turn command then
read `found` without assigning it. The supported decision is to return 0
without creating or waiting for an animation after the search is exhausted.
The generated native copy now checks `i == 4` before consuming `found`.

An optimized compiled regression extracts the transformed production function
and checks a complete miss, the turn list and wait result for each of four
matching directions, and no animation when already facing each direction.
The regression passes with warnings treated as errors; `git diff --check`
passes. This closes the function's uninitialized direction path at source
level.

Validation of `b8f9fed`: the official optimized Orbis build and optimized host
build regenerated the corpus, compiled `scrcmd_fldmmdl.c` without a diagnostic
for that source, and linked successfully. Both former uninitialized-local
warnings in this module are absent. Aletheia remained clean at
`995615a30f1b1d47109d435a7cb355983ec32e18`. The selected host tests
`test_dsaddr`, `test_boot_run`, and `test_boot_new_game_intro` all passed
(three executed, none skipped or disabled). This run does not establish the
complete host suite or console interaction coverage. The Orbis ELF SHA-256 is
`e12d1975034aa2a359b6859e14befe2738a0fe43b97fa090c42c117ab2809e63`.
Two independent package staging runs from this ELF, using
`SOURCE_DATE_EPOCH=1764201600`, produced byte-identical 22,085,632-byte FPKGs.
Both passed all 28 `pkg_validate` checks and `verify_fpkg`. The FPKG SHA-256 is
`10ac53c4c45d4772d7310b27640a550b6c28052eb6f31535fe9fcbc3b8ad9cea`.
The artifacts are
`/tmp/eidos-event-direction-fpkg-a/IV0000-EIDP90002_00-EIDOSGAME0000001.pkg`
and the equivalent filename under `/tmp/eidos-event-direction-fpkg-b`.
These are integration artifacts built with the established minimal package
inputs; this check does not establish production renderer/resource coverage
or physical-console behavior. Physical-console validation remains pending.

# 2026-11-28 — Item-menu uninitialized paths

Bounded investigation: close the remaining `-Wsometimes-uninitialized`
diagnostics in `ov070/itemmenu.c` without initializing arbitrary values.
Compiler evidence identified four control-flow groups: a touch loop counter,
side-button animation selection, pocket-tab direction selection, and the two
gender-specific bag resource maps. The recovered menu callers pass button
IDs 0, 1, 3, or 4 and tab direction 0 or 1. New-game configuration writes
player sex as 0 or 1. The generated native copy now initializes the touch
counter to zero, rejects unsupported button/tab values before their side
effects, and uses an exhaustive two-case resource selection. Valid animation
and resource mappings are unchanged. Aletheia remains untouched.

Compiled regressions exercise all four button animations, both pocket-tab
directions, rejected values with no side effects, and male/female bag and tab
resource IDs. All 19 `NativeTypes` tests pass. The complete `test_dsaddr`
corpus run passed all 82 tests across 33,572 matched files. An isolated
official Orbis compile of the generated `itemmenu.c` passed with
`-ftrivial-auto-var-init=uninitialized` and
`-Werror=sometimes-uninitialized`; no such diagnostic remained. It emitted
eight existing typedef-redefinition warnings. The official optimized Orbis
build then regenerated and linked the complete target from the updated
generator. The build tree's configured source checkout was at `b8f9fed`; its
game code matched release `5f5f693`, and the updated `tools/dsaddr.py` from
this checkpoint was used for generation. The ELF SHA-256 is
`b77516a0946c28d1ed4922fb172885de051a68e0fa81c93dfa71984e600884a9`.

Two isolated GoldHEN game package builds from that ELF used
`SOURCE_DATE_EPOCH=1764201600`, version `01.00`, and the `libc.prx` and
`libSceFios2.prx` runtime modules. They are byte-identical 23,920,640-byte
FPKGs with SHA-256
`1a4bda971a3537465c703ab5a7ca7f78a0a6b2e2799dabd5b63b105180220341`.
Both passed all 29 `pkg_validate` checks and `verify_fpkg`. The artifacts are
under `/tmp/eidos-itemmenu-pkg-a` and `/tmp/eidos-itemmenu-pkg-b`.
Physical-console item-menu interaction and performance remain unverified.

# 2026-11-28 — Native snapshot renderer boundary

Bounded investigation: identify the smallest route from the existing 3D frame
snapshot to the PS4 GPU without changing the current rendering authority. The
`G3dSnapshot` contract already exposes transformed clip-space vertices,
indices, polygons, copied decoded textures, and DS register state. The GL and
SDL GPU renderers consume that contract and publish their feature support
through `g3d_hw_gpu_features`; frames outside the supported feature set retain
the CPU rasterizer. The PS4 boot path is separate: `boot_render_ps4` invokes
`g2d_hw_render_dsmem` and sends the resulting DS-resolution images through the
GNMX compatibility presenter. It does not create `EidosPlatform` or connect
the existing GPU3D dispatch. Official SDK sample sources provide GNMX vertex
buffer, vertex shader, depth target, indexed draw, and submission examples.

Decision: prototype a dedicated PS4 GNMX adapter over `G3dSnapshot`, preserve
CPU output as the authority, and do not claim GPU feature support or skip CPU
rasterization until capability detection and fallback are complete. The first
bounded slice is opaque untextured triangle conversion and an offscreen draw.
The next evidence is an official SDK compile/link, source-derived conversion
tests, and a physical-console capture. Current source review does not prove
that any snapshot geometry has been drawn by the PS4 GPU. The scoped question,
evidence, effort limit, and stopping condition are recorded in
`progress/ps4.json`.

# 2026-11-28 — Snapshot vertex conversion prototype

Added `engine/platform/ps4/snapshot_vertices_ps4.c`, a bounded conversion from
snapshot triangle/quad fans to an interleaved float clip-position/RGB stream.
It validates all polygon ranges, index references, and destination capacity
before writing, so malformed snapshots do not leave partial output. The helper
intentionally carries no texture, material, alpha, or depth semantics. It is
part of the PS4 platform target but is not yet consumed by a GNMX draw.

`test_ps4_snapshot_vertices` checks triangle and quad order, fixed-point and
color conversion, malformed references, insufficient capacity, and the empty
snapshot case. The full host CMake graph regenerated: its 427-unit boot and
976-source overlay plan completed, and the new CTest passed (1/1). Official
Orbis clang compiled the helper with `-Wall -Wextra -Werror`. No GPU draw or
hardware capture is claimed. The next slice is the offline PSSL vertex/pixel
pair, fetch-shader creation, vertex-buffer binding, and isolated offscreen
draw; the CPU path remains authoritative.

# 2026-11-28 — Offline snapshot shader prototype

Added `snapshot_flat_vs.pssl` and `snapshot_flat_ps.pssl` for the checked
snapshot vertex format. The vertex stage maps DS clip z from [-w, w] into the
GNM viewport's [0, w] depth range and passes normalized vertex RGB to a flat
pixel stage. The official SDK 12.508 PSSL compiler produced a 404-byte vertex
binary and a 312-byte pixel binary. A seven-program manifest was generated;
all source hashes, binary hashes, and byte sizes matched. The two binaries
were embedded with the existing generator, and
`shader_blobs_ps4.cpp` compiled with the official Orbis C++ compiler.

At this point in the investigation, the snapshot shader stages were registered
but not yet bound. The next entry records the follow-up GNMX integration.


# 2026-11-28 — GNMX snapshot-format triangle diagnostic

Extended the isolated PS4 video diagnostic to exercise the new snapshot vertex
format through GNMX. `video_ps4.cpp` loads the prototype VS/PS programs, builds
a fetch shader and input-offset caches, copies a bounded flat-color triangle
into command-buffer memory, binds interleaved POSITION/COLOR vertex descriptors,
and submits a triangle-list draw to the center 4:3 viewport. The minimal
diagnostic clears its scanout buffer and uses this draw instead of the earlier
color-bar pass. This verifies compile/link integration for the vertex-fetch
and draw command path in the platform library; runtime behavior is unverified.
It is not the game's renderer. Depth, textures, materials, blending, 2D
composition, and game snapshot wiring remain absent.

Official SDK 12.508 CMake configured the isolated minimal target, compiled and
embedded all seven PSSL programs, built `eidos_platform_ps4`, and linked
`eidos_ps4_minimal.elf`. The ELF is 618,324 bytes with SHA-256
`ab2199325c28b3d77532d9daf25ab9218aa6b440d2b7e39a33bba80aad4a45d7`. The seven
manifest source hashes, binary hashes, and sizes match. The generated build used
the isolated source tree at `b8f9fed`; selected PS4 renderer files came from
this release checkpoint. The temporary source tree was restored clean after
the build. Host `test_ps4_snapshot_vertices` passes 1/1, and `test_dsaddr.py`
passes 82 tests (13 skipped). No hardware draw or physical image capture is
claimed.

# 2026-11-28 — Musical camera missing-actor control flow

Bounded investigation: remove the Orbis `-Wsometimes-uninitialized` read of
`target` in `STA_ACTING_UpdateCamera` without assigning a made-up camera
position. The recovered function only computes `target` when the selected
actor has a position, but previously clamped and consumed it after the actor
lookup failed. The established missing-actor guard supports leaving automatic
tracking unchanged for that update; manual left/right scroll handling remains
active.

The generated native copy now tracks whether either valid actor-position path
computed the target and clamps/consumes it only in that case. Aletheia remains
unchanged. The focused transformation test and complete `test_dsaddr.py`
corpus passed (84 tests, one skipped; 33,572 matched sources). The complete
optimized official Orbis target regenerated and linked. A strict compile of
the generated `sta_acting.c` object passed with
`-Werror=sometimes-uninitialized` and
`-ftrivial-auto-var-init=uninitialized`.

Two isolated GoldHEN FPKGs from the resulting ELF, using
`SOURCE_DATE_EPOCH=1764201600`, are byte-identical (23,920,640 bytes; SHA-256
`e35fd6d1463b1c73ae53a235b3514d1bd7c11365120094f56f8e63ce5b512d96`). Both
passed all 29 `pkg_validate` checks and `verify_fpkg`. The ELF SHA-256 is
`403473cfc77ddfc179ad27551eeba2ef267c7f2b2b97c18b837afdfb8c10c9ff`.
Packaging and compilation do not establish musical interaction or console
runtime correctness; physical validation remains open.

Next bounded investigation: review `PMSIV_WORDWIN_GetThumbRow` in `ov110`,
establish the valid thumb-coordinate and row-count domains from its callers,
then preserve its documented row mapping while eliminating any undefined
fallback. Do not initialize the result until those domains establish the
appropriate behavior.

# 2026-11-28 — Word-window thumb row fallback

Bounded investigation: determine whether the uninitialized `result` in
`PMSIV_WORDWIN_GetThumbRow` is reachable through the word-window scrollbar.
The thumb is created at y=18; both row positioning and touch positioning clamp
it to [18,149]. Its row count comes from `PmsWordListCursor.maxTopRow`, a
16-bit field computed from the 16-bit item count, so `n` is at most 32,761.
For row counts through the pixel span, the integer intervals partition the
bar; for larger counts, the collapsed intervals still cover every integer y.

The native generated copy now clamps the read coordinate at the consumer and
returns the bottom row only if no interval matches. That fallback is
unreachable under the traced state and count invariants; all valid row
mappings remain unchanged. The focused transformation test and full
`test_dsaddr.py` corpus passed (85 tests, one skipped; 33,572 matched
sources). The complete optimized official Orbis target regenerated and
linked, and `pmsiv_wordwin.c` passed a strict Orbis compile with
`-Werror=sometimes-uninitialized` and
`-ftrivial-auto-var-init=uninitialized`.

Two isolated GoldHEN FPKGs from the resulting ELF, using
`SOURCE_DATE_EPOCH=1764201600`, compare byte-for-byte (23,920,640 bytes;
SHA-256 `3d7cbe7d7820cd97ecbe41fbeb6a8b973338caecc89e7a8d7f855cc656a8e27f`).
Both passed all 29 `pkg_validate` checks and `verify_fpkg`. The ELF SHA-256 is
`d54d7abd683f6dcea7fb6e406afb294870402ed3fa1173f4a128033775a31ecb`.
Touch interaction and physical-console behavior remain unverified.

Next bounded investigation: review the compiler-reported uninitialized `mode`
in `ov175/wifibattlematch_net.c`; trace the wireless-mode producer and
`GFL_NET_*` call contract before selecting a defined fallback or preserving a
valid-domain guard.

# 2026-11-28 — Invalid wireless report mode

The `ov175` report builder maps peer record kinds 0–4 to report modes. Its two
default arms call the game's panic function and then continue to consume an
unset local if that function returns. The caller treats every nonzero return
as a failed report and shuts it down. The native generated copy now returns
`-1` after either panic, preventing malformed peer data from being submitted;
valid mappings are unchanged.

The full optimized official Orbis target regenerated and linked. The
generated `wifibattlematch_net.c` passed a strict Orbis compile with
`-Werror=sometimes-uninitialized` and
`-ftrivial-auto-var-init=uninitialized` (three unrelated typedef warnings).
The full `test_dsaddr.py` corpus passed 86 tests (one skipped; 33,572 matched
sources). Two fixed-epoch GoldHEN packages compare byte-for-byte (23,920,640
bytes; SHA-256
`dcc8f1e193ef6c2f6b172f275c1fbcee01ad6d2d06cda927552aaebfb4400c1a`); both
pass 29 `pkg_validate` checks and `verify_fpkg`. This does not validate live
wireless behavior.

# 2026-11-28 — Physical run log review

Inspected `~/Documents/EIDOS_LOG.txt` (10,317 bytes, SHA-256
`f307d97eee0b1c3d234db8c6849c6af0acda3552c9bdf95d493523cb8c99ec67`). Its
successful import run resolves cartridge `IRAO` to the English layout with
the White map (1,573 rows). It records SaveData mount error `0x809f000f` and
repeated `fsync` failures (`errno 9`) for `pokeblack.sav.tmp`. The filename
alone does not establish cross-game save corruption; the actual save identity
and file-descriptor lifecycle still need tracing.

The six 600-frame intervals report wall averages of 19.90, 20.79, 16.65,
16.65, 19.37, and 18.32 ms. Software raster averages reach 10.10 ms and its
maximum reaches 17.83 ms; main 2D averages are 5.87–7.22 ms. G3D, GL draw,
GL upload, and render timing fields are zero. Source inspection confirms the
PS4 game callback still runs the CPU DS compositor and GNMX DS compatibility
pass; the standalone flat triangle does not consume game geometry. The log
does not identify its source revision, SDK, shader manifest, or package hash,
so it cannot be attributed to the current candidate. Its final line records
background execution pausing simulation, not a crash. The named MP4 and
reference screenshots were not present in the searched home/attachment paths.

Next P0 batch: add runtime build provenance, then connect a bounded live
`G3dSnapshot` diagnostic to the existing GNMX path while keeping software
rasterization as the comparison reference. Require a physical capture before
claiming hardware GPU game-geometry coverage.

# 2026-11-28 — Runtime build provenance

The PS4 startup log now includes generated provenance for the exact Eidos
revision/tree state, Aletheia revision/tree state, build type, release mode,
Orbis SDK version, renderer path, and shader-manifest SHA-256 and count. The
provenance source is generated only after the offline shader manifest and is
linked into `eidos_boot.elf`. The renderer is recorded as GNMX DS composition
with CPU G3D rasterization; no production GPU game-geometry claim is made.
Game data and launch options are identified as user/runtime selected.

An optimized official Orbis build linked with the generated provenance
source. The manifest contains seven compiled shaders. This build was
configured while the source tree was dirty, so its embedded state correctly
says dirty and its revision names the parent checkpoint. The SDK identity is
`12.508.041 (0x12508041)`. ELF SHA-256:
`af7bc1b5e30b499776f9be9d3003066c9fc4b3d91106ed8fdf2cd0ce03804617`.
This first build was validation of the generated logging path; it was built
before the provenance change was committed and is superseded as a package
candidate by the clean build recorded below.

# 2026-11-28 — Clean provenance package delivery

Reconfigured the official optimized Orbis build from clean Eidos `422b313`
and clean Aletheia `995615a30f`. The embedded runtime record reports SDK
12.508.041, seven shaders, manifest SHA-256
`265ba4b8bd1c26233c955489f4d673fd2d995aa9dab2ee9b6054000e9f99e31d`, and the
current `GNMX-DS-composite;G3D=CPU-raster` path. ELF SHA-256:
`fbe2c238b36c2167a71f1972277a04e8aba9755953d5707442667499c660292c`.

Built the GoldHEN FPKG with fixed `SOURCE_DATE_EPOCH=1764201600`. It is
23,920,640 bytes, SHA-256
`c5bc2fb9e2a7c8a2b33c00993c9496862adc44f4a46abe3f07a36345f29b42e2`;
all 29 `pkg_validate` checks and `verify_fpkg` passed. Uploaded it to
`ftp://10.0.0.9:2121/data/eidos/Eidos-PS4-01.00-422b313.pkg`, downloaded it
back, and confirmed byte-for-byte equality and the same SHA-256. This is a
hardware-test candidate only; it has not been installed or exercised on a
console. The FTP server did not contain `/data/eidos/EIDOS_LOG.txt` when
checked, so there is no newer console log to correlate yet.

# 2026-11-28 — Live G3D flat snapshot overlay diagnostic

Added the opt-in PS4 launch option `--g3d-snapshot-flat`. It enables the
existing `G3dSnapshot` capture, converts up to 32,768 snapshot vertices
(1 MiB), and appends a flat-color GNMX triangle draw after the DS compatibility
composition in the same graphics context. CPU G3D rasterization remains
enabled as the reference image. If the snapshot is malformed, exceeds the
conversion bound, or the GNMX overlay draw fails, the code logs the reason
and falls back to the DS compatibility frame.

This overlay intentionally has no depth buffer, material/texture sampling,
transparency, fog, or correct 2D/3D layer ordering. It is a diagnostic for
whether live game triangles reach GNMX, not a production renderer or a
performance optimization. The provenance generator now refreshes Git
revision and dirty state on each build, avoiding configure-time stale revision
metadata. Official optimized Orbis compilation and linking succeeded; no
physical run or screenshot has confirmed the overlay yet.

Built a clean `229a6a7` optimized ELF and GoldHEN FPKG after committing the
diagnostic. The generated provenance says the Eidos and Aletheia trees are
clean, and records Orbis 12.508.041 and the seven-shader manifest. ELF SHA-256:
`7258a9defd9e48fad8862ab761cda5557616d07543836f186e27aaf4d63bc7d4`.
The FPKG is 23,920,640 bytes, SHA-256
`5bcd23180013bd92a54275e39244c6cd833f7e67604e0b8a9726a4564220ef2b`; all 29
package checks and `verify_fpkg` passed. FTP upload initially failed while
the endpoint was down; the later retry and read-back are recorded below.

# 2026-11-28 — Snapshot candidate upload and latest console log

After the FTP endpoint returned, uploaded the `229a6a7` diagnostic FPKG as
`/data/eidos/Eidos-PS4-01.00-229a6a7-snapshot-diagnostic.pkg`, downloaded it
back, and verified byte equality. Its SHA-256 is
`5bcd23180013bd92a54275e39244c6cd833f7e67604e0b8a9726a4564220ef2b`.

Fetched the latest FTP log (12,938 bytes, SHA-256
`9e31e7cde3a53daa66d018a3fdd8b2762185178d881d9e4c0441bee11393c3e1`). It
records another successful ROM import and 18 profiling intervals through
engine frame 10,800. Wall averages span 16.65–27.96 ms; software raster
averages reach 16.58 ms with a recorded maximum of 23.38 ms. G3D, snapshot,
GL draw, upload, and render counters remain zero. SaveData mount again fails
with `0x809f000f`; save sync calls report `errno 9`. The log has no build
provenance or `--g3d-snapshot-flat` line, so it cannot be attributed to
`229a6a7`; these measurements are from an unidentified earlier build, not
evidence about the new overlay. It ends at frame 10,800 with no clean-exit
marker; the ending alone cannot distinguish a still-running app from a hang
or crash.

The FTP log later grew to 21,070 bytes (SHA-256
`f376806bff7f073561b69c708c181a8127636f4b29bff1796eecb838b91fe4ac`) and
contains two runs. The newer run reaches frame 10,200. It still has no build
provenance or snapshot-option message, so it does not identify `229a6a7`.
At frame 6000 its interval reports 62.25 ms/frame wall average and a game
counter maximum of 19,976.81 ms. This is a strong lead for a rare, very long
stall or a timing-counter fault; it is not a displayed-FPS result. That run
also retains SaveData `0x809f000f`, repeated save `fsync` `errno 9`, and zero
G3D/GPU draw/snapshot counters. The latest file still ends without a clean
exit marker.

## 2026-11-28 — Orbis save descriptor accessor and newer FTP log

Fetched `/data/eidos/EIDOS_LOG.txt` over the now-live FTP endpoint. The file
was 26,894 bytes (SHA-256
`9044e97dde8bfb6c4594473ca023f49d1e54d1669c8fb3565151bd04f369d4c1`) and
contains two run sections. Both use the `/data/eidos` fallback after
`sceSaveDataMount2` returns `0x809f000f`. SDK 12.508's
`save_data_error.h` defines this exact value as
`SCE_SAVE_DATA_ERROR_BROKEN` (“Save data is corrupted”). The current
evidence therefore points to invalid existing SaveData contents/metadata;
it does not prove which files are corrupt or authorize deleting them. In the
newer section, saves-tidy
temporary files and `pokeblack.sav.tmp` all report `fsync` `errno 9`; thus the
failure is at the shared POSIX save adapter, not specific to one save writer.
The log still has no build provenance, so it cannot be tied to a source
revision or the snapshot diagnostic package.

The PS4 SDK's `stdio.h` provides `sceLibcGetFD(FILE *)` for Orbis streams.
Changed the Orbis save adapter to use this Sony accessor after `fflush`,
keeping `fileno` for other POSIX hosts. The optimized official SDK build of
`eidos_boot.elf` succeeds, and the compiled object references
`sceLibcGetFD` plus `fsync`. This is a source/build-validated correction; the
console log predates it, so hardware behavior and durable save/reload remain
unverified. No FPKG was built.

The live Klogger capture (`/tmp/eidos-klogger-nc-20261128.txt`) separately
records an Eidos launch and a SaveData API result `0x809f8709` for a request
using directory `eidos-ps4-saves`, launch user `0x14702968`, mode `0x26`, and
256 blocks. This full Klogger value does not match the app's public
`0x809f000f` result and has not been mapped; it is not treated as a confirmed
cause. The app's `0x809f000f` mapping comes directly from the installed Sony
SDK header.


## 2026-11-28 — Shared upstream polygon shaders for Orbis

Compared the desktop polygon shader with upstream Eidos
`119c27e63d226259f94cd6c193d9364664bbac97`; the baseline source matches.
Added PSSL entry points that include this same shader, adapting system
semantics and uniform/texture declarations. Both stages compile directly
with SDK 12.508's official PSSL compiler. This carries upstream texture
wrapping, integer color/alpha arithmetic, toon/highlight, culling, alpha
passes, polygon ID, and Z/W-depth outputs into the Orbis shader build.
Desktop vertex and fragment SPIR-V are byte-identical to the baseline after
stripping debug names (glslang; its preexisting combinedImageSampler warning
is unchanged). This is compilation evidence, not pixel or hardware evidence.

Added a separate production snapshot vertex format/converter matching those
inputs: raw clip coordinates, raw s16.4 texture coordinates, and 0..255 RGB.
The flat diagnostic converter rescales position and color, so it cannot feed
this shader: scaling W would alter upstream's W-buffer depth calculation.
Optimized host checks with NDEBUG cover input scale, negative coordinates,
fan ordering, empty input, and invalid/capacity failures without writes.
The shader manifest now hashes quoted local include dependencies as well
as entry files; include-content changes and cycles were exercised using
temporary fixtures.

These programs are available for GNMX integration. Runtime texture uploads,
per-polygon constants, three render targets, depth/blend state, and downstream
2D composition still need binding before they draw actual game content.
No hardware performance gain or visual correction is established by this
batch. No FPKG was produced.

The CMake `eidos_ps4_shaders` and official SDK `eidos_platform_ps4`
static-library targets pass, including embedding the new shader programs
and compiling the production converter. Generated manifest entries contain
the verified shared-source hash (VS binary 464 bytes; PS 2,356 bytes).
The extended snapshot CTest passes; direct optimized NDEBUG and
AddressSanitizer/UndefinedBehaviorSanitizer runs also pass. The 18 existing
PS4 source rules pass. No full game ELF link or hardware execution was
performed in this shader batch.


## 2026-11-28 — Native polygon state preparation

Added snapshot-to-draw-state translation following SDL GPU `draw_run` and
its polygon loop: default attributes, modulate/decal/toon, texture enable
and wrap flags, alpha threshold, polygon ID/fog bits, face selection,
Z-equal, translucent depth-write, and the two-pass partial-alpha policy.
Transparent and shadow polygons are explicitly skipped as upstream does;
invalid texture bindings fail without changing the output. Backdrop-specific
depth/fog overrides remain the composition caller's responsibility.

The 624-byte fragment uniform type is now shared by SDL and PS4 rather than
duplicated. Tests check its row offsets and representative literal register
states, including partial-alpha textures, translucent depth-write, and
skip/error behavior. Optimized NDEBUG, ASan/UBSan, and snapshot CTest pass.
The affected desktop SDL GPU object compiles and the official Orbis PS4
platform library rebuilds successfully. These helpers prepare draw commands;
GNMX draw submission, texture resources, render targets, and composition are
still outstanding. No full-game link, hardware validation, or package build
was performed in this batch.


## 2026-11-28 — Persistent snapshot texture ownership

Added per-back-buffer snapshot texture caches to the GNMX video owner.
Preparation is restricted to an acquired buffer before draw recording; the
existing begin-frame wait is the safe point for replacing that buffer's
storage. Each buffer retains an independent garlic arena and descriptors.
Storage grows only when required; unchanged content keys avoid reupload,
with a byte hash fallback when upstream supplies no content key. A changed
packed layout invalidates every slot, preventing reuse after a neighboring
larger texture has overwritten old texels. Video destruction releases the
arenas after pending flips complete.

Descriptors use linear RGBA8 UNORM, not sRGB: upstream's shader performs
integer color arithmetic on decoded texels. SDK TextureSpec bounds
[1,16384], padded row extents, alignments, and aggregate sizes are validated
before writes. Source rows copy into SDK pitch. Preparation reports actual
uploaded bytes, reused/uploaded texture counts, and this buffer's resident
allocation. Snapshot pointers are borrowed only during preparation.

The official Orbis platform-library target compiles this implementation,
and the 18 existing platform source checks pass. This cache is not yet
called by gameplay; no runtime texture correctness, cache visibility, or
performance is proven. Production draw recording must bind these resources
and establish GPU texture-cache visibility before sampling; CPU garlic
writes are flushed by the existing present path. No full ELF link, console
execution, or FPKG build was performed in this batch.


## 2026-11-28 — Production shader loading and offscreen targets

Added lazy official shader parsing, GPU-code relocation, fetch-shader
creation, and VS/PS input-offset caches for the shared polygon programs.
Game-frame preparation owns per-back-buffer native-resolution RGBA8 color,
R8 polygon-ID, R32 depth-copy, and D32/S8 depth/stencil targets. Formats
follow upstream SDL GPU output; all sizes/alignments come from SDK target
descriptors. Compression flags are explicitly disabled because this path
does not allocate CMASK/FMASK/DCC/HTILE metadata. Shader resources persist;
targets resize only for the acquired buffer after its safe reuse point.
Partial failures remain owned by the video object for retry/cleanup.

The official platform-library target and 18 existing source checks pass.
Preparation records no clears or draws and is not called by gameplay yet.
The next implementation dependency is command recording: target clears,
three vertex streams, polygon constants/textures, depth/stencil/blend state,
and resource barriers before downstream composition. No full game link,
physical-console evidence, or package was produced in this batch.


## 2026-11-28 — Offscreen polygon command recorder

Added an experimental GNMX recorder consuming real G3dSnapshot geometry,
production vertex streams, snapshot textures, and shared polygon uniforms.
It records a fullscreen clear of color/ID/depth-copy/depth/stencil, then
polygon draws with upstream premultiplied blending, depth compares/writes,
two-pass partial-alpha filtering, ID/depth target masks, and translucent
same-polygon-ID rejection via stencil. Cache barriers surround recording.
The native clear pixel shader is included in the offline shader pipeline.
Command-space preflight bounds embedded vertices/constants and draw overhead.
Unsupported snapshot effects and enhanced backdrops are rejected so the
caller can use its reference fallback.

The recorder leaves its output offscreen. It is not connected to gameplay;
a subsequent compositor must consume those targets in the same context.
Present rejects a recorded offscreen-only frame. Compatibility drawing
explicitly resets/discards offscreen recording, keeping its fallback behavior.
The official compiler accepts the recorder's SDK APIs and the clear shader;
no pixel comparison or physical-console behavior has been established.
No FPKG was produced.

The regenerated official SDK platform-library build passes, including clear
shader compilation/embedding and the new recorder. The complete optimized
`eidos_boot.elf` incremental link also passes (8 build steps). Existing
snapshot CTest and 18 PS4 source checks pass; they do not validate GPU pixels
or runtime command behavior. Gameplay still uses its compatibility renderer.

## 2026-11-28 — Experimental native 3D through upstream 2D composition

Connected the recorded GNMX 3D snapshot to the upstream GPU 2D layer shader.
The baseline shader and uniform packing were checked against upstream Eidos
`119c27e63d226259f94cd6c193d9364664bbac97`. The PSSL stage includes the
shared shader; the desktop stage produces identical SPIR-V to the baseline
after stripping debug metadata. The former SDL-only uniform packer now lives
in shared code and matched its original output for 1,000 generated frames.

Per-back-buffer linear GPU textures hold main BG VRAM, palettes, OBJ data,
and raster layers; source rows are copied with the SDK's actual pitch and
checked against the allocation extent. Changed VRAM generations trigger
uploads, while unchanged generations reuse storage. The main 3D target is
sampled by the upstream 2D layer stack at the displayed resolution. The
other screen still uses the CPU reference. A verified same-layout UNORM view
of the scanout buffer avoids applying an extra sRGB transfer to the 2D
shader's already-encoded output. The bottom-screen touch marker remains on
that screen. The 2D pass supports single-screen and vertically stacked
top/bottom layouts, with each screen scaled at 4:3.

Fixed two earlier GNMX issues while tracing the path: both vertex shaders
already map clip Z to 0..W, so their viewport now uses scale 1, offset 0;
and vertex arrays use the SDK command-buffer end allocator, avoiding the
64 KiB limit on inline command packets. The old flat diagnostic viewport's
right edge is corrected from 1440 to 1680. The command recorder still needs
physical GPU correctness and command-capacity validation.

The path is experimental and opt-in via launch argument `--ps4-native-3d`
or a local `/data/eidos/native-3d.enable` file whose first byte is `1`.
It retains CPU 3D rasterization and both CPU 2D screens for fallback and
capture. Capture frames, unsupported 3D features/backdrops, hidden main
screens, unavailable resources, and recording failures use CPU presentation.
CPU command preparation is recorded separately as `ps4rec3d` and
`ps4rec2d`; these are not GPU execution or displayed-FPS measurements.

Host validation: optimized and ASan/UBSan upload checks cover padded pitches,
row tails, palette channels, raster slots, VRAM reuse, and pre-write failure;
four deliberate upload mutations were rejected. The engine export regression
checks unchanged CPU pixels and capture, VRAM generation, and screen swaps;
`test_hwcompose` passed 168 checks with the locally supplied game data. An
SDL Vulkan comparison of the shared 2D shader against the CPU compositor
matched all 49,152 pixels in each of four scenes: 3D/text priority, alpha,
OBJ/window/blend/brightness, and screen swap. It uses a CPU 3D layer at DS
resolution and does not execute the PS4 PSSL shader. The host OpenGL 3D test
passed 80 checks; two composition cases were skipped because the drawable
remained 256x192. The official SDK compiled the PSSL stage and linked the
optimized game ELF. No package, console test, GPU pixel comparison, or
physical performance measurement was performed in this batch.

A reset audit found that `g3d_hw_reset()` left the last snapshot marked
valid, so a restarted game could expose geometry from its previous run
before the next swap. The new reset regression failed against the original
code and passes after clearing snapshot validity while retaining allocated
storage for reuse. The 121-check `test_g3dhw` passes; the same reset behavior
was present in the inspected upstream revision.

## 2026-11-28 — Regression-check audit

The scripted boot harness previously accepted a frame-count line even when
the process then exited with an error, and its LP64 diagnostic accepted an
early refusal. Both now fail. Boot checks isolate settings, mods and user
directories as well as saves. CTest skip rules no longer classify an error
as skipped merely because a child printed `SKIPPED:`; synthetic failures,
including a sanitizer report, exercise those verdicts. Three deliberately
reintroduced harness faults were rejected by the tests. A legacy
expected-panic path also now rejects a zero exit or a timeout.

The OpenGL 3D test previously returned success without a usable GPU, and its
asynchronous window resize left the presenter at 256x192 while two composite
cases were omitted. It now reports missing GPU or drawable coverage as a
skip, rejects a broken Eidos backend, and synchronizes and swaps after resize.
On the current host, all three intended sizes and both composite cases run:
86 checks pass. Synthetic compositor tests and optional game-asset tests are
separate; an unavailable asset extract is a skip, not a passed asset check.

The 64-bit windowed boot test had been disabled. A real windowed host run
reproduced an immediate panic: a system D-Bus library called `socket` but
resolved the game's same-named overlay trampoline. The overlay generator
now gives colliding socket-family trampolines distinct native names, and the
boot and stored-code-pointer generators preserve the DS references to them.
A synthetic overlay test reproduced the panic before the change and now
checks direct host calls, a separate host shared library, and calls through
two resident game overlays. This is host evidence; PS4 runtime behavior
still needs physical validation.

The boot scenarios assert frame completion, absence of reported faults and
selected overlay residency. They do not prove keyboard interaction, menu
contents, starter sprites, battle completion, or saving. The shared 2D GPU
test compares host shader output using a CPU 3D layer; it does not execute
PS4 PSSL, the native high-resolution 3D sampling mode, or GPU synchronization.

With Aletheia `995615a30f1b1d47109d435a7cb355983ec32e18`, the optimized
host boot, newly enabled windowed boot, trainer script and intro script all
pass. A separate hidden Vulkan startup completed 300 frames; its 240-frame
report recorded 473 CPU/GPU screen comparisons with no RGB differences and
seven skipped screens. The actual 3D GPU content and PS4 output were not
established by that run. The optimized Orbis ELF links with the new game
symbol names, and the shader manifest matches its shared source. The 16-test
focused host run executed 15 and skipped the optional asset test in the
no-game-data configuration; the latter separately passed 12 checks when
given the local extract. An existing host warning in `ov114/dwci_nd.c`
reports a potentially uninitialized `result`; it was not changed here.

## 2026-11-28 — Regression verdict follow-up

Reproduced additional misleading successes: the ARM9 and map tests returned
success without their data, a malformed UI font archive and a failed UI
contact-sheet write both passed, an invalid SDL driver still passed the input
test, and a Python package-generation failure was reported as a skip. Missing
data now returns CTest's skip code; partial or corrupt data and the observed
failures are rejected. UI synthetic and real-asset checks are separate. The
new verdict tests exercise missing and corrupt inputs, relative ARM9 paths,
SDL initialization, CTest skip registration, and a failing generator. A
separate real-asset test checks that a failed contact-sheet write is rejected.

The previous audio checker accepted a recording with one loud sample per
ten-second span. It now requires sustained 100 ms RMS activity and the boot
scenario requires at least 80 seconds of recording. It rejects isolated
samples and short pulses, and the existing 90.3-second host recording passes.
The check detects output activity; it cannot identify music or verify notes.

An optimized host run passed all 11 selected CTest cases, including the
scripted audio scenario; after the relative-path correction the two affected
cases passed again. Against the supplied White extraction the standalone UI
asset test ran 137 checks, ARM9 data ran 269, and the map test ran 22. This
configuration registers 143 tests, of which 10 are disabled; the remaining
full suite was not run in this batch. Some other tests, including `test_fs`,
`test_overlay`, `test_vfs_members`, `test_vfs_msg`, and `test_vfs_sdat`, still
combine synthetic checks with optional real-data checks and can pass when
the latter are skipped. Their pass status alone is not real-data coverage.

The naming-UI test uses stand-in structs and callbacks, boot tests check frame
survival and overlay residency, and the PS4 source rules and mocked platform
tests do not exercise a console. The host GPU tests do not execute PS4 PSSL.
Naming, menu contents, starter selection, battle completion, save durability,
and PS4 rendering remain unverified. No package or hardware test was made.

## 2026-11-28 — Native sprite renderer and naming regression

In the original White naming screen, the host game updated its two cursor
actors but the transformed cell draw read the live cell pointer at a DS
offset, so the renderer submitted no cell. Once that was corrected, the
next draw corrupted an OAM callback: the culling result was also written at
a DS offset. Compiler-checked ARM layouts and native types identified related
overlays in the renderer, OAM callback, CLACT settings and cell bounds. The
generated LP64 sources now use the native members, and the original ARM input
is unchanged. The before-OAM culling callback is installed on the real native
surface and receives the native renderer core through a typed adapter.

The contract tests execute the affected upstream functions against native
objects, with undefined-behavior checks; separate mutants restore old callback
and cell-bound paths and must fail. The new English White host scenario drives the real
naming screen, verifies both cursor positions and checks the rendered B and L
glyphs after scripted input. It rejects the earlier screenshots without the
cursors. Its own harness checks that absent or different game data skips,
while an unsuccessful or incomplete boot cannot become a skip.

The optimized host build, 86 focused source tests, seven harness tests, and
the existing boot, intro and trainer-battle smoke scenarios passed. The
official Orbis ELF also linked. These checks establish a host naming example,
not complete keyboard behavior, battle completion, PS4 output, or performance.
The multicell renderer still has separate native-layout candidates that need
review. No package or physical-console test was made in this batch.

## 2026-11-28 — Bitmap sprite and dual-screen regression audit

Six pixel and feature assertions from Project-Holon/eidos `6b30aee` failed
on the previous release renderer. Its test had required bitmap sprites to
disappear. Integrated upstream's direct-colour sprite decoding and CPU
composition. A host check lays out the twelve sprites from
`DOUBLE3DDISP_InitOam`, compares all 49,152 pixels with an independently
filled capture, checks the isolated sprite layer, swaps screens, and checks
GPU export resumes on the next eligible frame. Affine and partially
transparent bitmap sprites still have rendering limitations.

The SDL GPU differential previously read only the main engine. An injected
one-pixel error on the sub engine passed all four scenes. With both engines
checked against their assigned physical screens, the same error failed all
four. The unmodified host Vulkan run matched across eight screen comparisons.
The compositor passed 176 synthetic and 17 White asset checks. A damaged
title or sprite archive in an existing extraction now fails the asset check.
The Orbis ELF linked. Console output and the reported menu and starter
symptoms still require separate evidence.

## 2026-11-28 — Native renderer activation and fallback telemetry

The objective describes a latest hardware run with zero `ps4rec3d` and
`ps4rec2d` counters and no activation message. The local file inspected at
`/home/majorxghost/Documents/EIDOS_LOG.txt` is an older run ending at frame
3600, without those counters or current provenance. It cannot establish
activation in the latest run; the earlier user-facing claim that the latest
run never enabled native rendering was too strong.

The PS4 frame driver now records one categorized renderer outcome after each
successful flip. It distinguishes disabled operation, unavailable snapshots,
display capture, unsupported snapshot features, enhanced backdrops, missing
GPU 2D exports, hidden physical screens, 3D recording failures, 2D composite
failures and successful native submissions. Successful CPU fallbacks have a
separate total, incremented for every requested-native fallback reason;
disabled compatibility operation is excluded. State changes are limited to
sixteen messages per run and aggregate counts are emitted every 600 successful
presentation submissions. A native frame is counted as
submitted only after `eidos_ps4_video_present` succeeds, rather than when
commands are merely recorded.

The inherited Black/White and boot-verdict batch remains uncommitted. Its
eight synthetic boot-harness tests pass with the exact CTest skip expression.
The optimized official Orbis build links against the clean explicit Aletheia
checkout at `995615a30f1b1d47109d435a7cb355983ec32e18`; the resulting ELF
SHA-256 is `aadc872734f20e884f98915544a9e2248c3bb84f727af97407500e1d4d06f684`.
No package or console execution was performed for this telemetry batch.

### Dependency selection follow-up

PS4 configuration now rejects an off-pin, dirty, or unverifiable Aletheia
checkout by default. `EIDOS_PS4_ALLOW_UNVERIFIED_ALETHEIA=ON` is an explicit
development override and emits a warning. Host configuration retains its
existing warning behavior. Export stamps alone do not satisfy PS4 verification.
Script-mode checks accepted the clean `995615a` checkout and rejected the
dirty `f15bb66` checkout. The latter remains untouched.

The pin includes character/palette payload accessors used by battle gauges
and command buttons (commit `995615a`), plus native sound argument and voice
handle corrections (`778cd9e`, `49ad8db`). These establish material dependency
differences, but do not prove the cause of the reported starter silhouettes.

The actual Orbis regeneration accepted the clean dependency guard after
restoring `SCE_ORBIS_SDK_DIR=/tmp/eidos-orbis-sdk-zvjgnvre`. Build session
16133 is still running at this checkpoint; output is redirected to
`/tmp/eidos-current-orbis.log`. Poll that session before restarting any build.
The older `/tmp/eidos-audio-run/starter2/sheet.png` only depicts the bedroom,
so those captures do not test starter selection. Source tracing reaches
`PSEL_CreateUnits` -> `POKEGRA_RegisterPalette` ->
`CLACT_RegisterPaletteEx` -> `CLACT_TransferPaletteData`; inspect the transfer
and native palette proxy next. The scene's fade source accessor already
resolves the serialized palette offset on LP64.

Follow-up inspection confirms `CLACT_TransferPaletteData` copies the three
serialized scalar words into a native `PaletteData`, resolves the raw offset,
and passes that native descriptor to `NNSi_G2dLoadVramResourceBySel`. The
consumer's three u32 fields followed by `uptr` match that native layout.
No missing pointer widening was established at this boundary. The existing
White asset compositor check passes 17 checks (title and a 16-OAM-entry pose);
it does not exercise PSEL registration or starter selection. Continue with
runtime palette contents and OAM palette selection in the actual PSEL scene.

### Starter-selection reproduction and affine bitmap OBJ correction

A fresh host run reached the real starter-selection overlay by opening the
gift box.  The selected Tepig rendered as an opaque brown/grey square while
the side choices appeared as silhouettes, reproducing the reported symptom
without the PS4 backend.  Source tracing showed that PSEL intentionally swaps
the selected creature from its normal actor to an affine, direct-colour
bitmap OBJ while it moves and scales.  The shared hardware compositor
explicitly skipped that OBJ class and marked it unsupported.

The compositor now inverse-samples affine bitmap OBJs through their OAM
matrix, including the DS double-size canvas and both bitmap OBJ mapping
modes.  A synthetic test covers identity placement and 2x scaling; the full
focused compositor test passes 183 checks with zero failures.  This is a
shared renderer correction, not a scene-specific workaround.  Partially
transparent bitmap OBJ blending remains unsupported and continues to set the
fallback flag.

The completed official Orbis build produced `eidos_boot.elf` with SHA-256
`0810d0679ca59603e567ee6bb5ab9d2865898ab0431922609282969594e6dc7f` before
the affine bitmap correction.  Rebuild it before packaging this checkpoint.
The host campaign subsequently reached frame 12839 and faulted during a
later story/map transition; that separate defect remains to be diagnosed.

## 2026-11-28 — Dependency recheck and GPU execution instrumentation

Physical evidence supplied by the user for Eidos `af885df` includes starter
silhouettes and rectangles, incomplete secondary graphics, raster peaks of
239.72 ms, a slow-interval raster average of 17.94 ms, main 2D average up to
10.60 ms, zero native recording counters and SaveData mount failure. Its
Aletheia dependency was dirty `f15bb66`. These results cannot establish how
the clean `995615a` build behaves. FTP retrieval of the latest hardware log
was attempted in this batch and port 2121 was unreachable.

The PS4 provenance target now rechecks the dependency before generating its
build identity on every build. This closes the configuration-to-build gap.
An isolated Git fixture exercises clean, modified, untracked and off-pin
inputs plus the explicit development override.

Video diagnostics now report current direct-memory ownership across scanout,
shaders, command buffers, cached textures, 2D uploads and native targets,
along with arena consumption and accepted/failed GPU submission counts.
These describe GNM resources separately from the simulated DS VRAM counters.
GPU EOP timestamps bracket each submitted command stream. Samples are read
only after the corresponding flip fence completes and converted with the
SDK GPU clock frequency. Aggregate durations include compatibility draws,
clears, transitions and EOP cache flushing. Native recording counters and
categorized fallback counts remain necessary to identify game GPU work.
The final two outstanding buffers may not yet contribute samples to a log.

The native backend remains experimental. Removing CPU reference rendering,
validating original starter/menu resources end to end, native SaveData,
and physical GPU timing/output are outstanding acceptance work.

Validation for this batch passed 21 PS4 rules/dependency checks and four
focused CTests covering synthetic composition, White assets, boot harness
verdicts and the original White naming screen. Actual dependency script
execution accepted clean `995615a` and rejected the dirty local `f15bb66`.
The official Orbis ELF linked with the timestamp APIs. Startup now logs the
requested renderer and activation source, including invalid flag content.
No hardware execution or package was produced for this batch.

### LP64 renderer state ownership

The starter rectangle traced to zero affine coefficients already present in
the matrix cache. Clang reports `RendererBss.mtxStack_` and
`mtxStackFor2DHW_` at `0x190` and `0x490` on ARM EABI, and `0x194` and
`0x494` on x86-64. Reset used the DS interior symbols while subsequent
transforms and cache reads used native members. Both generated renderer
units now share a native BSS object and bind their interior aliases to its
members. The pointer-bearing multicell cache table has native storage, too.
The adjacent affine cache records contain fixed-width values and retain
their existing layout. The matched ARM source and asset formats are unchanged.

The focused regression links source-derived reset and affine-read functions
in separate translation units. It checks identity coefficients, stack-slot
isolation, and depth reset, then restores the split matrix view and verifies
that the same assertion detects it. It runs with UBSan on Linux and requires
no game boot or ROM. This covers the shared state boundary. Direct menu
asset coverage and validation of both screens remain open.

The same graphics batch found native pointer stores at the four-byte DS
slots for `g_ClactSystem` (`0x02146A74`) and `sRndCoreInstance`
(`0x02148B48`). The next addresses are the text printer and 3D global state,
respectively. Host object references identify one owning translation unit
for each pointer. Both owners now use typed static storage. A regression
models the adjacent DS word and verifies that clearing the native singleton
leaves it intact. The test also detects the old binding for both owners.

Other pointers in the same DS global range include the text printer, fade,
double-3D capture, and DMA channels. Audit their publishers and users
together, including reset behavior and direct DS-address consumers.

The original English Black overlay table and archive 205 (`a/2/0/5`)
explain the dark unselected starters. `PSEL_SetUnitVisible` targets the
full-color palette for the selected slot and the dark palette for the other
slots. Palette pairs 0/1, 2/3, and 4/5 peak at RGB555 channel sums of 93/12
when ignoring transparent index zero. The `test_starter_resources` CTest
loads the original archive and uses the engine's NCGR and NCLR decoders for
all three starter tile sets and their palette pairs. It passed 34 checks
each on English Black and English White extractions. The test explicitly
skips when extracted data is absent. No game replay is required.

The optimized host executable and the official Orbis ELF linked against
clean Aletheia `995615a30f`. Host object symbols confirm the sprite singleton
stores and matrix-cache references use the intended native storage. Hardware
behavior and the secondary-screen rendering issue remain unverified.

## 2026-11-28 — Native frame lifecycle correction

Inspection of the current experimental PS4 path confirmed all three pending
lifecycle hazards from the handoff.  A pure 2D GPU frame bypassed
`eidos_ps4_video_record_game_frame`, its only previous game-program
initializer, then bound `game_program.g2d_ps`.  The compositor also allocated
its embedded uniform block before a compatibility helper could reset that same
GNMX context.  Finally, a failed native path restored deferred CPU pixels only
after recording a compatibility frame; that frame was already marked ready,
so the replacement draw was rejected.

`eidos_ps4_video_draw_game_composite` now initializes the shared game program
for both 2D-only and 3D frames, and allocates its constants after any context
reset.  `boot_render_ps4` reconstructs deferred CPU 3D/2D output before the
single final compatibility draw.  The fallback therefore has one unambiguous
unsubmitted frame lifecycle rather than attempting a second draw into a ready
frame.  The intentional battle-backdrop preflight rejection remains unchanged.

`tests/ps4/test_ps4_rules.py` now guards these source-level ordering
invariants (25 tests, one existing skip).  The official optimized Orbis build
was reconfigured with clean pinned Aletheia `995615a` and linked
`eidos_boot.elf`; its SHA-256 is
`c2d29b42a670d8a7533436a5a92624a6a4b7e108611315d2fdee58443e6f6a51`.
This establishes source/build integration only: command ownership and pixels
still require future authorized hardware validation.

## 2026-11-28 — Native battle initialization trace

The pushed release checkpoint is `4649272608a8b9b4c5f29e4b0c91642ca86693df`.
The host build at `/tmp/eidos-release-host-native-compare` uses this worktree
and clean pinned Aletheia `995615a30f1b1d47109d435a7cb355983ec32e18`.

A compiler probe of the pinned `ov093/btl_main_types.h` on the same LP64 ABI
reported `sizeof(BtlMain) == 0x6f0`, `task == 0x6b0`, and `tick == 0x6d8`.
`tools/dsaddr.py` already rewrites the battle proc-work allocation and clear
from the DS literal `0x474` to `sizeof(*main)` for native builds. The opt-in
trace in `engine/ui/ui.c` had been reading the task at the old DS offset; it
now reads the LP64 task and reports the server, view core, and tick as well.

After rebuilding `eidos_boot`, a 240-frame isolated host run with
`EIDOS_BATTLE_ONLY=1`, `EIDOS_DEBUG_BATTLE='trainer 18'`, and
`BW_SAVE_DIR=/tmp/eidos-battle-run/saves` reported resident overlays
`10 11 93 94 95 96`, overlay 93 sequence 2, and non-null server, view core,
and tick pointers. The one-shot setup task had returned, leaving its current
callback null. This supports that the synthetic battle path reaches the main
loop; it is not evidence for the actual story event handoff, visible battle
graphics, gameplay progression, or PS4 hardware behavior. The run used an
isolated save directory and did not write user saves.

Source inspection confirms the story event's state 3 calls
`GAME_EVENT_CallProc` with overlay 93's ProcData; the child event invokes
`GAMESYSTEM_CallProc` and waits for `GAMESYSTEM_GetProcStatus`. A current
runtime trace of that story transition is still missing. Native PS4 preflight
continues to reject `backdrop.valid`, as the complete `BmapScene` map,
translucency, fog, leaves, sky, sprite-depth, and front-pass behavior is not
implemented there. No package or hardware run was made.

## 2026-11-28 — Compile the missing battle backdrop shaders

Added PS4 PSSL wrappers and build/embed rules for both stages of the existing
shared battle backdrop shader. The vertex and pixel stages both compile with
the official Sony Orbis PSSL compiler and produce embedded `.sb` headers. The
shared source now selects PSSL cbuffer/register syntax and PSSL's `SampleLOD`
method while retaining the existing Vulkan declarations. Shader accessors
are available to the native backend, but no draw pass or `BmapScene` resource
binding was added; preflight still rejects `backdrop.valid` until that runtime
path is complete. No package or hardware run was made.

## 2026-11-28 — Compile the remaining shared shader variants

Added PS4 wrappers and official PSSL build rules for the shared present,
blur, canvas, capture, 3D-composition, depth-clear, edge, fog, and world
shaders. Together with the existing game 2D/3D programs and the battle
backdrop pair, this covers the shader stages in `engine/platform/shaders/`.
Each newly added stage compiled individually with Sony's
`orbis-wave-psslc.exe`; the configured Ninja shader targets are now
regenerating and rebuilding to verify the complete manifest and generated
headers. This adds shader binaries only: no new PS4 draw passes, resource
bindings, or runtime feature claims. SDK/PSSL syntax and build environment
notes are in `SDK_ENVIRONMENT.md`. The Orbis `eidos_platform_ps4` target then
compiled `video_ps4.cpp` and `shader_blobs_ps4.cpp` and linked its static
library against the generated backdrop shader headers. No game package or
hardware run was made.

The PS4 shader registry now exposes blobs for the additional shared present,
blur, canvas, capture, 3D composition, depth-clear, edge, fog, and world
programs. Rebuilding `eidos_platform_ps4` compiles their generated headers
into the existing platform library. These accessors make the compiled
programs available to future native passes; the current renderer has not yet
created or bound those passes.

## 2026-11-28 — Preserve the battle particle callback ABI on LP64

The existing host battle trace crashes in `PARTICLE_EMITTER_SetEmitPos` from
`BTLV_EFFVM_ParticleStartCallback`. The pinned game source showed that the
native `SPL_StartNativeEmitter` passed its widened `SPLEmitter *` directly to
callbacks written against `Obj3D`; those types diverge after pointer-bearing
emitter lists widen. The LP64 source rewrite now embeds an `Obj3D`-shaped view
and its block/behavior view in each native emitter, passes that view to game
callbacks, maps callback fields to the corresponding native emitter state
(position, velocity, axis, radius, length, velocity amplifiers, base scale,
and particle lifetime), and synchronizes motion after callback setup and each
post-update. Public effect handles now point to the view; effect deletion
translates back to the native emitter. Compile-time offset checks guard the
shared `Obj3D`, `SPLResource`, `SPLEmitter`, and behavior-view fields. The
four-byte pointer path is unchanged.

The Sony Orbis compiler compiled the transformed `particle.c` and
`spl_emitter.c` translation units as x86-64 objects. This is compile evidence
only: no link, battle replay, PS4 run, or particle image validation was done.
The callback field mapping follows shared DS offsets. The Sony compile checks
cover the source layout, but battle runtime behavior, remaining callback
consumers, and rendered particle output still need validation against original
resources.

## 2026-11-28 — Native snapshot support for sky-only battle backdrops

The shared `G3dBackdrop` contract defines `valid` with `scene == NULL` as a
sky-color-only clear. Generic CPU deferral and PS4 preflight now permit that
case while retaining eager CPU rasterization and PS4 preflight rejection for
non-null map scenes. The PS4 clear pass uses the exact 8-bit sky color and
honors `front_only` transparency. CPU snapshot reconstruction restores the
same color and alpha after rebuilding the DS clear planes, so failed GPU
submission does not lose the sky.

The focused `test_g3dhw` run passed all 136 checks, including exact sky RGB
and alpha after CPU fallback, transparent `front_only` fallback, and eager
fallback for a mapped scene. The
official Orbis `eidos_platform_ps4` target compiled and linked the updated
recorder. Mapped backdrop drawing remains unimplemented and unvalidated on
hardware; no package was built.

## 2026-11-28 — Make the LP64 particle rewrite self-contained

A clean host build of the current `a1a6ed5` source exposed that the LP64
`particle.c` rewrite introduced a `NULL` use without guaranteeing its
declaration. The Orbis compiler accepted the translation unit, but host GCC
failed. `tools/dsaddr.py` now adds `<stddef.h>` only to the transformed LP64
particle translation unit. A fresh host `eidos_boot` build then compiled and
linked the complete game and overlay closure against clean pinned Aletheia
`995615a30f1b1d47109d435a7cb355983ec32e18`.

The bounded battle-only trace could not run: the handoff's documented ROM path
is absent in this environment, and the dependency extraction has no playable
game data. No user save was touched. The callback bridge therefore has current
host link evidence, but no new runtime battle evidence. PS4 runtime and
particle rendering remain unverified; no package was built.

## 2026-11-28 — Battle-only host trace on Black and White

The user supplied both original ROM paths. Read-only extraction to separate
temporary directories identified known-good Black (`IRBO`) and White (`IRAO`)
dumps. With Eidos `cdd777a`, a host `eidos_boot` built from the pinned clean
Aletheia revision `995615a30f1b1d47109d435a7cb355983ec32e18` ran one isolated
240-frame `EIDOS_BATTLE_ONLY=1`, trainer-18 scenario for each game. Each used
its own empty `BW_SAVE_DIR` under `/tmp`; the ROMs and primary saves were not
modified.

Both runs loaded overlays `10 11 93 94 95 96` and completed without the prior
`PARTICLE_EMITTER_SetEmitPos` fault. White's `EIDOS_BATTLE_PROC_TRACE` reported
overlay 93 sequence 2 through frame 240, with non-null `viewCore`, `server`,
and `tick`, task step 0, and no current or queued task. This is current host
runtime evidence that both title variants reach the battle main loop and that
the previous initialization crash did not recur in this bounded scenario. It
does not prove the story-event handoff, a complete natural battle, particle
image correctness, or PS4 runtime behavior. No package or hardware run was
made.

## 2026-11-28 — Link the current release source with Orbis

Rebuilt `eidos_boot.elf` from release revision `bf0f55345dffd27a7f0fd878e238d6a4bec20ce8`
with Sony Orbis SDK 12.508.041 and clean pinned Aletheia
`995615a30f1b1d47109d435a7cb355983ec32e18`. The complete Ninja target linked
successfully. The ELF SHA-256 is
`c55a9f922a2a53bfbdebe5262aae16d879dbd94be5529083f006cdc0b1cb5fe4`; the
embedded manifest contains 24 shaders with SHA-256
`0d343d5ec38b1c84cc49a2c1024a3f7332d519d9524a5a0eb46e509bc492c347`.

The generated provenance reports the Eidos source tree as dirty because this
checkout contains pre-existing untracked user artifacts. This link proves the
current source compiles and links with the official toolchain; it is not a
clean-tree reproducibility result or hardware evidence. The ELF was not
packaged or run on console.

## 2026-11-28 — Reject the stale host overlay build as audit evidence

The separate `release` worktree's existing `build-host-boot` cache is
configured with `ALETHEIA_ROOT=/home/majorxghost/aletheia` at revision
`f15bb66a81bd0d234dece1e9111eefd6ba4c5954`; that checkout is extensively
modified and does not match the required clean pin. Its generated overlay
source has cut the two duplicated `ov021/field_event_check.c` definitions,
while retaining their forward declarations as expected. The old wait command
could not report completion: its `pgrep -f` matched its own command line, and
its function search also matched those retained declarations. The wait shell
was stopped after confirming both false conditions. Do not use that build as
dependency-clean validation.

The reusable `/tmp/eidos-host-a1a6` build is configured against the clean
pinned Aletheia revision and the primary Eidos checkout. Its incremental
`eidos_boot` build reports no work to do. This confirms the build configuration
is reusable, but adds no new compile or runtime evidence. No source code,
ROM, or save was changed in this audit; no package or console operation was
performed.

## 2026-11-28 — Route sky-only backdrops through native recording

The PS4 boot renderer classified every valid `G3dBackdrop` as
`backdrop-fallback`, even when `scene == NULL`. The low-level game-frame
recorder already accepts this scene-less form and writes the backdrop's sky
color (or transparent clear for `front_only`) before drawing the snapshot.
The boot preflight now rejects only a valid backdrop with a non-null mapped
scene, allowing the implemented sky-only path to reach the recorder while
retaining CPU fallback for mapped battle scenes.

`eidos_boot.elf` compiled and linked with Sony Orbis SDK 12.508.041 and clean
pinned Aletheia `995615a30f1b1d47109d435a7cb355983ec32e18`. The build used the
official x86-64 Orbis compiler and the existing 24-shader manifest. This is
compile/link evidence only; sky-only pixels, the mapped-scene fallback, and
all gameplay behavior remain unverified on PS4. No tests, package, or console
operation were performed.

## 2026-11-29 — Experimental mapped battle backdrop recording

Extended the opt-in PS4 game recorder to accept a bounded `BmapScene` subset:
sky geometry and opaque map draws with tiled RGBA texture mip chains, UV
animation, camera/billboard/bob transforms, fog, and the shared battle camera
matrix. Preflight retains CPU fallback for front-only maps, leaf geometry, and
translucent draws. Scene and texture storage is cached per backbuffer and
reported in renderer resource statistics. Review caught and corrected vertex
range selection (each draw now binds its own `first` offset) and culling-state
leakage before the incremental build.

`/tmp/eidos-build-tools/bin/ninja -C /tmp/eidos-lp64-audit-build
eidos_boot.elf` compiled and linked with official Sony Orbis SDK 12.508.041,
24 offline PSSL shaders, and clean pinned Aletheia
`995615a30f1b1d47109d435a7cb355983ec32e18`. The ELF SHA-256 was
`59271a98731ea3fb5a62ae4c07e978cf5d721f3b4892479f1b0f82d65aced78e`.
Build provenance reports Eidos base `a0465726f25fe13f3d04b37a351e22af6d11337a`
with a dirty source tree, so this artifact does not prove a clean committed
revision. `git diff --check` passed. No tests, package, or console operation
were performed. There is no GPU pixel, visual parity, battle flow, or
performance evidence for the new mapped-scene path; it remains experimental and
is not ready for hardware acceptance.

## 2026-11-29 — Keep GPU frame readiness owned by final draw

Audited the three rendering-lifecycle candidates against current source. The
pure-2D composition path calls `initialize_game_program` itself, so cold-start
shader setup does not rely on a prior 3D frame. In `draw_game_composite`, the
compatibility pass that precedes 2D composition runs after any context reset
and allocates its composition constants afterward, so those command-buffer
allocations are not invalidated by that reset.

The deferred fallback candidate remained defective: the shared private
compatibility recorder set `gpu_frame_ready` as soon as its intermediate pass
succeeded. If the later game-layer composition failed, the boot fallback
reconstructed CPU output but the final compatibility redraw rejected the frame
as already ready. Removed that premature state transition. Standalone public
compatibility draws mark readiness after the entire draw succeeds, while
`draw_game_composite` keeps ownership and marks it only after the final 2D pass.
Thus failed composite recording can reset the unsubmitted context and use the
CPU fallback. This is source-path validation; no runtime regression was run.

The official Orbis incremental `eidos_boot.elf` target compiled and linked with
SDK 12.508.041, the clean pinned Aletheia revision
`995615a30f1b1d47109d435a7cb355983ec32e18`, and the 24-shader manifest.
`git diff --check` passed. No tests, package, or console operation were
performed. GPU execution, fallback pixels, and physical behavior remain
unverified.

## 2026-11-29 — Apply battle map sprite depth and weather fog

Compared PS4 polygon submission with the desktop backdrop integration. Added
the shared battle projection's sprite-depth calculation and upstream texture/
palette key match. Matched game polygons now override depth to the sprite's
map position while retaining per-cell depth, and apply `fog_sprites` through
`bmap_fog_at` using the scene's fog color. The separate map front-cover pass,
leaf-by-leaf grass ordering, and translucent backdrop draws remain incomplete
and continue to constrain validation and eligibility.

The official Orbis `eidos_boot.elf` incremental build compiled and linked with
SDK 12.508.041 and clean pinned Aletheia
`995615a30f1b1d47109d435a7cb355983ec32e18`. The Eidos checkout contains
preserved untracked user artifacts, so build provenance reports its tree as
dirty. `git diff --check` passed. No tests, package, or console operation were
performed; depth output and fog pixels have not been runtime-validated.

## 2026-11-29 — Add the opaque battle-map front-occlusion pass

Ported the desktop backdrop's normal-scene front pass into the PS4 frame
recorder. After game polygons, the recorder projects the Pokémon/trainer boxes,
clears only the corresponding depth rectangle with the existing offline
`depthclear` PSSL program, then redraws opaque map geometry using backdrop
shader `flags.front`. A stencil-equal `0x80` test restricts the pass to pixels
written by game polygons; the backdrop shader retains only map fragments in
front of the sprite boxes. The depth clear keeps stencil and color untouched.
Preflight continues to fall back for front-only scenes, leaves, leaf-marked
draws, and translucency.

The official Orbis `eidos_boot.elf` incremental target compiled and linked
against SDK 12.508.041 and clean pinned Aletheia
`995615a30f1b1d47109d435a7cb355983ec32e18`, including the offline depth-clear
shader. This is compile/link evidence only. The projected clear rectangle,
stencil values, visual occlusion, GPU lifetime, and pixels are not validated on
hardware; no tests, package, or console operation were performed.

## 2026-11-29 — Record battle-map leaf depth ordering

Connected the shared `bmap_leaf_plan` to eligible PS4 battle frames. The view
uses the same battle camera matrix, eye/target/near plane, Pokémon positions,
and covered-sprite keys as the desktop renderer. Preflight now validates leaf
indices and vertex ranges against their owning draw. At the first matching
sprite polygon, a depth-only pass clears sprite-box depth and redraws the map:
under leaves are omitted from their original depth, while over leaves are
drawn at the planner's constant depth and retained at their original depth.
At the first later non-sprite polygon, under leaves are restored at their
original depth. Translucent and front-only maps remain on CPU fallback.

The official Orbis incremental `eidos_boot.elf` target compiled and linked
with SDK 12.508.041, clean pinned Aletheia
`995615a30f1b1d47109d435a7cb355983ec32e18`, and the offline shader manifest;
`git diff --check` passed. Source semantics were compared with
`bmap_leaf_plan` and desktop `gl_leaf_draws`. No tests, package, or console
operation were performed. Leaf pixels, pass ordering on hardware, performance,
and visual parity remain unverified; the native backdrop is not ready for
hardware acceptance.

## 2026-11-29 — Trace game-event sequence changes

Continued the battle-init source audit through `EVENT_BATTLE_ProcBattleTask`
state 3, `GAME_EVENT_CallProc`, `GAME_EVENT_CallProcSeq`, and
`GAMESYSTEM_CallProc`. The event/proc work structures on this path allocate
with `sizeof` and access native pointer members through their C types; this
inspection found no DS-offset mismatch in the generic handoff. The existing
`EIDOS_EVENT_LOG` recorded only event callback addresses, so it could miss a
wait-state change while the same callback remained installed. It now includes
event identity, sequence state, and work pointer in each chain entry. The
synthetic battle-only route still bypasses this field-event path, so this is
instrumentation for a future natural-transition trace, not a diagnosis of the
reported failure.

`cmake --build /tmp/eidos-host-a1a6 --target eidos_platform -j2` compiled and
linked the host UI library with the updated logger. It emitted three existing
`-Wformat-truncation` warnings in `ui_script_step`; none refer to the logger.
The PS4 Orbis target does not compile `engine/ui/ui.c`, so the earlier Orbis
link is not evidence for this host-only instrumentation. No runtime trace,
test, package, or console operation was performed.

Extended the same host battle trace to print `GAMESYSTEM_GetProcStatus` beside
the process overlay and sequence every 60 frames. `GAME_EVENT_CallProcSeq`
waits on this status, so the paired event and proc logs now expose both sides
of that wait. The same host `eidos_platform` target was rebuilt after this
extension and linked successfully with only the three unrelated
`ui_script_step` format-truncation warnings above. This is still diagnostic
preparation; it does not establish a natural field battle result.

## 2026-11-29 — Build the single Black/White milestone FPKG

After the source and focused regression audit, built the one package the user
authorized from a clean detached clone of Eidos commit
`d8b8680c7af113e90376c9d775bba76ebcfbf4c5`. The CMake `ps4-game-release`
configuration used `EIDOS_OVERLAYS=ALL` (970 matched sources), Release
`-O2 -DNDEBUG`, `EIDOS_RELEASE=OFF` (development package), the clean Aletheia
pin `995615a30f1b1d47109d435a7cb355983ec32e18`, and official Orbis SDK
12.508.041 (`/tmp/eidos-orbis-sdk-zvjgnvre`). The full boot closure linked
`eidos_boot.elf`, SHA-256
`6a2c371a3287b3bcaa6b2a582d7ba59a22d68892baa99b1b04e6db86a1a38d17`.
Compilation emitted non-fatal warnings in upstream/generated sources; the
build and link completed successfully. The extracted game-data test inputs
were unavailable, so data-driven tests were disabled.

The resulting FPKG is 24,707,072 bytes, SHA-256
`3b4cbe02551a96a386839881962f452152c684c8c68c5bd9e178e44cbc4a3c54`, with
content ID `IV0000-EIDP90002_00-EIDOSGAME0000001`. `pkg_validate` passed 29
checks and `verify_fpkg` passed. The package includes `ICON0_PNG`; the staged
`sce_sys/icon0.png` is PNG, 512x512 RGB. The package was copied without
overwriting existing files to
`/home/majorxghost/Documents/eidos-release/EIDOS-PS4-dev-d8b8680.pkg`; the
copied file's size and SHA-256 match the build output. This is one package
build, not a reproducibility comparison. No upload, installation, console
access, or gameplay test was performed. Physical USB import, game selection,
the vertical presentation, White save/reload, and save durability remain
unverified. Further package generation is deferred until the user gives
notice.

## 2026-11-29 — Synchronize battle-map worker completion

The battle-map builder and field-map prebuild exchanged `done` through
`volatile int` fields. The worker writes these flags while the game/frame
thread polls them; `volatile` does not synchronize threads in C, so this was a
data race and did not publish worker results with a defined memory ordering.
Changed both completion fields to ordinary `int` and routed all completion
reads and writes through the recursive `bw_shared_lock`/`bw_shared_unlock`
pair. The game thread still joins before consuming or freeing worker-owned
results, so the lock only publishes completion and the join remains the
lifetime boundary.

The changed `sdk/battle_view.c` compiled with the host C compiler using the
existing C99 boot flags. The Orbis configuration does not include that unit:
it is conditionally attached only when the SDL-backed `eidos_platform` target
exists, and SDL is unavailable in the PS4 build. An initial all-overlay build
also exposed a missing canonical DS register header in the separate C-Gear
camera fallback patch; after adding `sdk_ioreg.h` there, the full Orbis target
compiled and linked. No runtime, gameplay, test-suite, package, or console
evidence was produced. This correction removes undefined completion-flag
accesses from the host battle-map renderer; it does not establish native PS4
battle-map correctness or natural battle progression.

## 2026-11-29 — Restore register definitions to the C-Gear camera fallback

The in-progress PS4 C-Gear no-camera fallback used `REG_BG3PA_ADDR` and the
WIN0/WIN1 register addresses but did not include their owning header. Added the
same `sdk_ioreg.h` include used by the original Aletheia `ctvt_camera.c`.
This preserves the original DS register constants and leaves camera/heap
ownership logic unchanged.

The patch source compiled with Sony Orbis SDK 12.508.041 in the full
`EIDOS_OVERLAYS=ALL` build against clean pinned Aletheia
`995615a30f1b1d47109d435a7cb355983ec32e18`; all 973 matched overlay sources
were included and `eidos_boot.elf` linked successfully (SHA-256
`d5ab8ab7ca8c2880619e35c83b46bc283068cf207eb91bd46bcb7348a3566b39`). This is
compile/link evidence only. The fallback remains runtime-unverified and does
not establish whether the optional C-Gear path is reachable in ordinary use.
# Native renderer default and emulator campaign reference (2026-11-29)

Changed the PS4 boot selection so native GNMX 3D/2D is the default. The old
compatibility presenter remains available only through the diagnostic
`--ps4-compat-renderer` option. CPU reconstruction remains as exception and
validation coverage while native handling is completed. This is a source
selection change, not proof that native frames render correctly on a console.

The official Orbis build was configured for all overlays, with EIDOS_BOOT on,
clean pinned Aletheia `995615a30f1b1d47109d435a7cb355983ec32e18`, and Sony SDK
12.508.041. The full `eidos_boot` target completed, including 970 matched
overlay sources across 180 overlays and the boot closure. The resulting ELF is
25,207,628 bytes, SHA-256
`6db48dc7121641b01d71eb8081a25875e6a96f2f66067654f45ce1e2909a518c`.
Compiler warnings remain, including typedef redefinitions in reconstructed
sources. This is full executable compile/link evidence only; no automated test,
runtime, hardware, visual, gameplay, or packaging claim follows from it.

The build exposed mismatched recovered K&R call signatures in
`src/game/ov010/symbol_map.c`: `SYMBOL_MAP_GetNeighborCellId` called the
two-argument `SYMBOL_MAP_FindGridIndex` with four arguments, and its own
four-argument definition had a three-argument caller. The unused parameter and
extra call arguments were normalized only in the LP64 generated consumer via
`tools/dsaddr.py`; clean Aletheia and 32-bit sources were not edited. The
regenerated consumer compiled with unrelated typedef warnings.

The supplied `/home/majorxghost/Downloads/FULLYTPLAY.mp4` is the user's
emulator-playthrough reference, not Eidos runtime evidence. It is 2,876,990,144
bytes, 47,730.381 seconds, 640x360 H.264 at 30 fps, SHA-256
`589a40b197bc5830b783aaa68653b5988bace1c915b874e44a4e581ccc0b3489`. Sparse
sampled frames show the intro, early and late battles, party screens, and
overworld scenes. There are no chapter markers; the sampled last frame shows
an overworld interior, so these samples do not independently verify credits or
completion. Use it to compare campaign flow and expected screens only. No video
was copied into the repository.

At the user's direction, sampled the entire recording at 15-minute intervals
and made a temporary contact sheet at
`/tmp/eidos-full-playthrough-reference/contact-sheet.jpg`; the source video
hash is unchanged. Those samples show the title and early overworld at the
start, ordinary and multi-Pokemon battle views, party/storage and other menus,
interior and cave sequences, late-game battle scenes, an Elite Four encounter,
a save screen near 12 hours 45 minutes, and an interior again at the final
sample (13 hours 15 minutes). The coarse interval cannot establish the exact
order or completion status of every intervening story event; no credits were
visible at the final sample. Use video timestamps and denser local crops when a
specific transition or visual behavior needs comparison. It remains emulator
reference material only, not evidence of Eidos gameplay.

# Overlay hook and unresolved import audit (2026-11-29)

Inspected the generated full-boot overlay report at
`/tmp/eidos-native-default-full/ovl/boot/ovl_report.txt`, generated from the
current `src/game` tree with `EIDOS_BOOT=ON`, `EIDOS_OVERLAYS=ALL`, and the
clean Aletheia pin `995615a30f1b1d47109d435a7cb355983ec32e18`. The report
contains 180 overlays, 972 translation units, 2,746 trampolines, and 246
declared module slots; all declared slot rows are present. This is static
link-graph evidence, not runtime reachability or gameplay acceptance.

The report emits 13 `reimpl_* replaces nothing` notes. Six are old
`src/matched` replacements whose fixes are already represented by the active
`src/game` functions: `FLDMMDL_CallDrawInitProc` and
`EVENT_BATTLE_CallAndInvert` in ov010; `FIELD_PLAYER_GetNowAttribute`,
`EFFECT_ENCOUNT_CreateEffectObj`, and
`FIELD_PLACE_NAME_RegisterClactPalette` in ov021; and
`NAMEIN_GRAPHIC_InitInputField` in ov194. In particular, the active name-entry
header uses a full `GfFont *` for host builds and retains `u16` only for
MWERKS, so its old replacement is not a currently missing LP64 hook. The
remaining seven ov088 replacement files describe optional title settings and
multiplayer settings UI. Current-tree equivalents are maintained as
`patch_ov088_*` patches; this build sets `no_platform_ui`, so `ovlink.py`
intentionally skips patches referring to `eidos_settings_*`/`eidos_sui_*` in
that configuration. This is deferred UI integration, not an active-game
replacement silently falling out of the all-overlay graph. No change was
made to these retained legacy sources during this audit.

`ovl_arm9_needs.txt` labels 72 names as absent from overlay objects. This is an
intermediate inventory, not 72 unresolved hooks: the report contains
cross-overlay trampolines for the field-script/menu path, including
`SCRIPT_SYS_CallEvent`, `SCRIPT_WORK_GetMsgBuffer`,
`SCRCMD_WORK_AddMenuItem`, and message-window accessors. `ovl_arm9_stubs.c`
contains 43 panic-stub definitions in this configuration. Boot-owned symbols
and trampolines are omitted from that generated set. Symbol-table inspection
of the linked ELF confirms `DC_FlushAll` and `PRINTSYS_AppendTag` are defined
in the boot closure; the script/menu examples are routed by overlay
trampolines. Thus the inventory's missing classification does not establish
that these imports are absent at runtime.

The 43 generated panic stubs group as AES/JPEG signing (3), camera capture
(23), DSP shutter/G.711 audio (6), wireless NWM (8), plus
`LOADER_DECRYPT_SyncCacheRange`, `PM_LANG_JA`, and
`_start_AutoloadDoneCallback`. These include hardware-specific APIs and need
feature reachability and failure-path review before alpha acceptance. There
are evidence-based exceptions to treating the stub source as a live defect:
`PM_LANG_JA` is a compile-time macro in `version.h`, not a called function;
`ov230_sealed_calls.c` replaces sealed-body dispatch and five overlay startup
initializers for the native port, so the DS cache-maintenance path is not the
active implementation. In `ov172/camera_system.c`, camera/DSP calls are
guarded by `OS_IsRunOnTwl()`; the return from that function on PS4 still needs
confirmation, so the guard is not proof that these calls cannot run. AES/JPEG
calls are confined to `ov172/jpegdec.c` and `jpegenc.c`; wireless NWM calls
are in ov009. The old autoload callback name is used by
`ov107/mb_fileinfo.c` as an address marker while patching downloaded ARM9 code,
not called as a normal C callback; that overlay's PS4 reachability remains
unresolved. The broader inventory also includes GFL network-error helpers,
Japanese-language macro references, print-tag helpers, math, and script-work
spellings; source definitions, compile-time macros, and trampolines resolve
several of these. No camera, Wi-Fi, DSP, or related optional-feature path was
run. Do not replace unresolved calls with success stubs or suppress panic
behavior without establishing PS4 equivalents and failure semantics.

No source, generated output, test, build, package, or hardware state changed
for this audit. Next, trace each external-service call through its owner and
feature gate; prioritize any reachable startup, field-event, battle, save, or
ordinary menu call before labeling the import optional.


## 2026-11-29 — Trace the remaining TWL camera stubs

At clean Aletheia `995615a30f1b1d47109d435a7cb355983ec32e18`, traced the
panic-stub owners into `ov172/camera_system.c` and `ov172/ctvt_camera.c`. The
PS4 register reset clears the DS I/O image, and no source initializer writes
SCFG; `OS_IsRunOnTwl()` therefore reports false on the inspected path. In the
C-Gear video-chat view, `CTVT_CAMVIEW_Create` chooses local-camera setup when
`COMM_TVT_SYS_IsNetIdle() == 1`, creates child heap `0x6e`, and calls
`CTVT_CAMERA_Create`. That function assigns error 7 on non-TWL systems and
calls `OS_Terminate`, so a reached local-camera branch is fatal on PS4.

The existing no-signal branch loads placeholder pictures from the parent heap.
However, update, shutter requests, capture stop, and deletion later choose
camera operations or camera-heap cleanup by querying network-idle state again,
not by checking whether a camera exists. Therefore changing camera creation to
return null alone would introduce null calls and incorrect cleanup. A proper
fallback needs one consistent camera-ownership condition across creation,
frame callbacks, shutter/update paths and teardown, while releasing the child
heap and all camera buffers exactly once. The overlay is an optional network
video-chat feature, and neither its reachability nor runtime behavior was
verified. No code, generated source, build, test, package or hardware state
changed. This finding does not explain the natural battle lifecycle blocker;
resume the field-event investigation there.


## 2026-11-29 — Trace the natural wild encounter source chain

At the clean Aletheia pin, followed the ordinary field-wild route beyond the
previous synthetic-battle boundary. `FIELDMAP_SeqStart` installs
`FIELD_EVENT_CHECK_RunGrid` as the `GameSystem` event creator. Each grid check
handles a completed field step, then `FIELD_EVENT_CHECK_CheckWildEncount`
forwards into `FIELD_ENCOUNT_CheckWildEncount`. That routine evaluates the
version/map encounter data and encounter roll, builds the selected one- or
two-mon `BattleSetupParam`, resets step-work state, and returns
`EVENT_BATTLE_CreateScriptedBattle`.

The battle task allocates its `BattleTask` through `GAME_EVENT_Create` using
`sizeof(BattleTask)`. Its states run encounter audio/effect, field-close event,
then call the ov093 battle process with `work->btlSetup`; after completion they
run the ov092 result process, restore seasonal display and player-support
state, complete battle bookkeeping, open the field, and free the setup. The
nested `GameEvent` work and process records likewise allocate by native
`sizeof`; proc-data and parameter members are typed pointers. `PROCSYS_Main`
returns 1 while a proc is running, 2 on a completed proc with a parent, and 0
when the process stack is empty; the field close/open and `GAME_EVENT_CallProc`
wait conditions agree with those results in source.

This inspection found no source-level generic allocation/layout or event/proc
wait mismatch to fix. The field path's actual runtime reachability, encounter
setup contents, control through battle, capture/party updates, and return are
still not demonstrated: the prior battle trace was synthetic and bypassed
these creators. No ROM input or natural-event runtime trace was available in
this worktree, so no runtime test, build, package, or console operation was
performed. The next useful evidence is a single authorized trace recording the
field creator callback, returned event identity/sequence, selected setup
fields, process pushes/status, and return to `FIELD_EVENT_CHECK_RunGrid` for
both title variants.

## 2026-11-29 — Check host natural-battle trace prerequisites

Prepared an isolated profile using a copy of the supplied 512 KiB
`pokeblack.sav` and launched the existing traced host binary with
`EIDOS_EVENT_LOG`, `EIDOS_BATTLE_PROC_TRACE`, and `EIDOS_DEBUG_WHERE`. The
binary refused to start before boot because the selected `--data-root`
identifies Pokémon White while `--game black` was requested. The save copy
remains isolated under `/tmp/eidos-natural-battle`; the source archive and
installed extraction were not modified. No gameplay or battle trace occurred.
The currently available host extraction cannot be used to validate the Black
save; a matching Black extraction or a White save is needed for the next
natural-transition trace.

## 2026-11-29 — Unify LP64 battle event state across translation units

The LP64 rewrite in `tools/dsaddr.py` had made `gBtlEventFactorList` and
`gBtlEventVarStack` file-local to `btl_event.c`, while the replacement
dispatcher in `patch_ov093_btl_event.c` used the generated DS-bound symbols.
That violated the invariant that factor creation and event dispatch operate on
the same list, and let `BTL_EVENT_MultiplyVar` address DS memory using native
LP64 offsets. The rewrite now defines the two objects under port-owned external
names and aliases the native source's original identifiers to them. The
dispatcher switches to those names only on LP64; the 32-bit path is unchanged.
Both translation units now include canonical `btl_event_types.h` types. Orbis
compile-time assertions pin the LP64 list/stack sizes and every accessed field
offset.

The focused `Lp64PathRules.test_battle_event_state_is_shared_across_native_translation_units`
regression passes for pointer widths 8 and 4. Both changed objects compile
with Orbis SDK 12.508.041. `nm` reports the generated native object as the
definition of both symbols and the patch object as their sole consumer. The
existing Orbis ELF link command succeeds after regenerating `btl_event.c`
with its original asm cut list; `nm -S eidos_boot.elf` reports one 0x438 list
and one 0x728 stack under the shared names. Generic DS binding records remain
in the overlay ELF but are not referenced from the dispatcher patch object.
At this link checkpoint no focused event-handler execution or natural battle
had been run. The host integration test below now exercises handler dispatch
and `MultiplyVar`; it still does not prove campaign progression or PS4 runtime
behavior.

## 2026-11-29 — Exercise the generated LP64 battle event dispatcher

Added `tests/test_btl_event_lp64.py` and its C harness. The test regenerates
`btl_event.c` with the production LP64 transform and asm cut list, compiles it
with `patch_ov093_btl_event.c` and the production overlay symbol headers, then
runs `BTL_EVENT_InitFactorList`, registers a one-row handler with
`BTL_EVENT_AddFactor`, and dispatches its event. It also uses the real
`BTL_EVENT_SetVarRanged` and patched `BTL_EVENT_MultiplyVar` path to assert the
shared native stack changes from 100 to 200. A mutant that restores the old
private static objects must fail to link against the patch.

The test passed on the host using `/tmp/eidos-host-a1a6`'s generated ov093
headers and clean pinned Aletheia. The 17 focused `Lp64PathRules` tests pass.
CTest registers this integration test for 64-bit host builds that include
overlay 93. This is the first execution evidence for the corrected dispatcher
and multiply path, but remains a host test: it does not traverse a natural
field encounter, validate battle outcomes, or establish PS4 runtime behavior.

## 2026-11-29 — Assert the C-Gear camera ownership byte layout

The PS4 no-camera fallback stores its explicit ownership bit in
`CtvtCamView.pad2[0]`, which is padding before the first native pointer. Added
an LP64 compile-time assertion that the canonical Aletheia structure places
`pad2` at offset 2. This prevents future structure edits from silently moving
the feature-state byte into a live pointer or another member. The camera patch
compiled with Orbis SDK 12.508.041 against the pinned Aletheia headers. This is
layout and compile evidence only; C-Gear camera-path reachability and teardown
remain runtime-unverified.

## 2026-11-29 — Exercise Mystery Gift native LP64 routes

The Mystery Gift menu exposed several ordinary DS-record assumptions that
were invalid for its native LP64 work records. The native generator now sizes
menu and graphic work from their compiler layouts, uses pointer-width list
slots and native descriptor strides for native callers, decodes fixed 24-byte
DS descriptors field by field, and resolves the serialized NCLR payload offset
for both the main menu and card album. Static descriptor tables retain their
original 24-byte serialized stride while copying into native entries. Layout
assertions and focused generator regression tests cover these rules. Five
focused host tests pass; Album and Info routes were also run in the isolated
host profile, reaching the four-slot album and information submenu without a
crash. These observations are host gameplay evidence, not PS4 hardware
validation.

The Receive Gift route's wireless-disabled message and error 50699 are
accepted as expected unsupported wireless behavior. Quit invokes the original
soft-reset path and reaches a fresh title boot, but that restart still crashes
in title logo BG DMA (`bw_dma_run` -> `GX_LoadBG1Char` ->
`ov088_STARTMENU_LogoScreenMain`) at approximately frame 516. The observed DMA
source was `0x7fffd015e000`; root cause is unresolved. Do not mark Quit/reset
fixed. Mystery Gift Info subentries/back navigation and Album Back remain to
be runtime-checked. No source change to reset/DMA behavior is justified yet.

## 2026-11-29 — Keep Mystery Gift soft reset from crashing the host run

Reproduced Quit's reset into overlay 88. The logo asked for a 32 KiB
character upload from an NCGR block whose declared raw payload was 0xC00
bytes; the LP64 host allocation ended at its real boundary, so the DMA read
past it and faulted. The generated `arc_util.c` copy now caps only LP64
character uploads at the block's declared payload size. DS/ILP32 behavior is
unchanged. The following title sound path exposed a second unsafe assumption:
a loaded SSEQ block had heap fill bytes instead of an SSEQ header, and its
unchecked data offset became a noncanonical host pointer. The generated sound
arc-player copy now validates SSEQ magic, file size, and data offset before
queueing that pointer; invalid blocks use the existing load-failure return.
Two focused generator tests pass.

In the isolated Black host profile, Quit reached the restarted title past the
former logo DMA fault. The scripted input is reloaded after each reset, so the
test automatically repeats the same route and reset; repeated returns ran
without the prior crash until the test process was stopped. This is host-only
evidence. It also revealed unresolved invalid SSEQ content for the title's
selection sound, which is now rejected safely and may leave that sound absent.
Trace the sound-archive load/cache across reset separately before claiming
audio is fixed. No PS4 runtime evidence was collected.
