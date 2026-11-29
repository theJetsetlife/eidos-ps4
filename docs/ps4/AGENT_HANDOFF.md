# Eidos PS4 — agent handoff

Checkpoint: 2026-11-29, natural battle investigation notes and a missing
optional game import declaration are saved on `origin/release`; the UI-kit
form-aware Hall of Fame sprite helpers remain a host link blocker.
The product goal remains open and this is not a playable alpha. Verify the
release head before future release operations.

## Current state

- Repository: `https://github.com/theJetsetlife/eidos-ps4`.
- The source checkout and Aletheia pin are recorded below. The latest
  milestones pushed directly to the existing `release` branch are the LP64
  event-state ownership correction (`ab37543`), its host integration
  regression (`fc3889b`), and the camera ownership layout assertion
  (`bf04053`), after the static overlay audit (`3c2a63c`), handoff refresh
  (`b6925ca`), and optional camera failure-path trace (`057d9a0`).
  Earlier milestones include New Game slot selection (`83ad4cc`), the native
  UI/script ABI checkpoint (`6d18dfa`), and its Hall of Fame overlay compile
  fix (`6a055a1`). No branch or PR was created.
- Active checkout: `/home/majorxghost/eidos-ps4`, local branch
  `port/ps4-orbis-sdk1250`; the tracked tree is clean. The working tree
  contains the committed save, installer, icon integration, and
  vertical-presentation milestone. A
  sibling worktree holds the local `release` branch. Keep working here; push
  only with `git push origin HEAD:release` when authorized. No PRs or new
  branches.
- Preserve these untracked user artifacts exactly:
  `.claude/`, `eidos-gameplay-test-save.zip`,
  `eidos-lp64-battle-bbc42ff.bundle`,
  `eidos-lp64-battle-status-icon.bundle`. Never clean/reset them.
- Other worktrees are not authoritative: `.claude/worktrees/game-pkg-and-dev`
  at `98fa019` (owns local `release`), `/home/majorxghost/eidos-release-build`
  at detached `af885df`, `/tmp/eidos-itemmenu-review` at detached `189edef`,
  `/tmp/eidos-upstream-integration` at detached `b8f9fed`. Inspect before use;
  do not modify or delete them.

## Build and dependency evidence

- Sony Orbis SDK 12.508.041 (`0x12508041`):
  `/tmp/eidos-orbis-sdk-zvjgnvre`; wrappers/tools:
  `/tmp/eidos-build-tools/bin`.
- Current full Orbis build: `/tmp/eidos-native-default-full`, configured
  Release with `PS4=ON`, EIDOS_BOOT on, `EIDOS_OVERLAYS=ALL`, official Orbis
  C/C++ compilers, and `ALETHEIA_ROOT=/tmp/aletheia-upstream-integration`.
- Its complete `eidos_boot.elf` linked on the native-default source; size
  25,207,628 bytes, SHA-256
  `6db48dc7121641b01d71eb8081a25875e6a96f2f66067654f45ce1e2909a518c`.
  This is object compile/full executable link evidence only. It was not run on
  hardware and no package was generated from it.
- Embedded provenance identifies pre-commit Eidos `46d19ad` with a dirty
  tree, clean Aletheia pin, SDK 12.508.041, and 24 shaders. The worktree's
  tracked implementation became `c0ab099`; treat the ELF as pre-commit
  compile/link evidence, not a clean commit build.
- The latest resumed full-target build completed after adding the missing
  16-bit `u16` alias to the maintained Hall of Fame patch source. It linked
  `eidos_boot.elf` at 25,208,788 bytes, SHA-256
  `97bd4c22f6b56692bc12429efe78990f310ccda268889f97aa0f7bf6322ae174`, with
  `EIDOS_BOOT=ON`, `EIDOS_OVERLAYS=ALL` (180 overlays, 972 matched
  translation units), Release, Orbis SDK 12.508.041, and clean pinned
  Aletheia `995615a30f1b1d47109d435a7cb355983ec32e18`. Embedded provenance
  records Eidos `6d18dfac0e4592a10c8c246d3d8851ea4c5566df` with a dirty tree;
  the only tracked source difference at link time was the `u16` alias, now
  committed as `6a055a1`. Treat this as full executable-link evidence for
  that source worktree, not as a clean-commit provenance artifact. No tests,
  host runtime, hardware, gameplay, visual-parity, sustained-performance, or
  package evidence came from this build.
- The F1 correction rebuilt both ov093 translation units with Orbis SDK
  12.508.041 and relinked `/tmp/eidos-native-default-full/eidos_boot.elf`
  (SHA-256 `d10723da449e6c098a79be90fd4eeefed3ab3d738f34143dd9d88db551e915fa`).
  `nm -S` shows one native factor list (0x438) and variable stack (0x728);
  the patch object references those shared objects. The host integration
  regression in `fc3889b` executes factor dispatch and `MultiplyVar`, and the
  old private-storage mutant fails to link. This does not validate a natural
  battle or PS4 runtime behavior.
- Aletheia is clean at `995615a30f1b1d47109d435a7cb355983ec32e18`.
- The committed Eidos milestone `d8b8680` links host `eidos_boot` against the
  full overlay graph. Its official Orbis package build used the clean detached
  source checkout at that commit, `EIDOS_OVERLAYS=ALL` (970 matched sources),
  Release `-O2 -DNDEBUG`, `EIDOS_RELEASE=OFF`, clean Aletheia
  `995615a30f1b1d47109d435a7cb355983ec32e18`, and official Sony SDK 12.508.041.
  The full target linked `eidos_boot.elf` (SHA-256
  `6a2c371a3287b3bcaa6b2a582d7ba59a22d68892baa99b1b04e6db86a1a38d17`).
- Exactly one dev FPKG was generated and copied to
  `/home/majorxghost/Documents/eidos-release/EIDOS-PS4-dev-d8b8680.pkg`.
  It is 24,707,072 bytes with SHA-256
  `3b4cbe02551a96a386839881962f452152c684c8c68c5bd9e178e44cbc4a3c54`.
  `pkg_validate` passed 29 checks and `verify_fpkg` passed. The package
  contains `ICON0_PNG`; its staged `sce_sys/icon0.png` is 512x512 RGB. The
  package source/configuration and limits are recorded in `ENGINEERING_LOG.md`.
  No package was installed or uploaded, and no hardware behavior is established.
- Eight focused host CTests pass: `test_extract`, `test_picker_ps4_scan`,
  `test_ps4_presentation`, `test_save_games`, `test_save_tidy`,
  `test_dataroot`, `test_profiles`, and `test_mod_savedata`. They cover
  synthetic extraction and save identities, not a user ROM or hardware
  durability. The launcher Rust unit test was not run because `cargo` is not
  installed in this environment.
- Host `eidos_platform` rebuilt after event-trace changes. It links with three
  pre-existing `-Wformat-truncation` warnings in `ui_script_step`; no warning
  is from the trace code. The PS4 boot target does not compile `engine/ui/ui.c`.
- The user supplied a mounted hardware log dated 2026-11-29 for clean Eidos
  `d8b8680c7af113e90376c9d775bba76ebcfbf4c5`, clean pinned Aletheia
  `995615a30f1b1d47109d435a7cb355983ec32e18`, and SDK 12.508.041. It confirms
  on-console Black and White ROM verification/extraction and White legacy save
  filename migration to `pokewhite.sav` while retaining `pokeblack.sav`.
- The overlay hook audit at the end of `ENGINEERING_LOG.md` found 180 overlays,
  972 translation units, 2,746 cross-overlay trampolines, and all 246 declared
  module slots present. The 72 ARM9 needs names are not a list of missing menu
  hooks. Forty-three generated panic stubs remain for AES/JPEG, TWL camera/DSP,
  wireless services and three special symbols. This is static link evidence,
  not runtime coverage; do not convert unresolved calls into success stubs.
  SaveData still failed with `0x809f000f`, using `/data/eidos/saves`. Every
  launch in that old binary explicitly selected
  `requested=GNMX-DS-composite source=default`; release `c0ab099` selects
  native by default, so those runs do not test the current selection.
  GNM work was display-only. Short frame intervals ranged roughly
  16.65–22.03 ms and do not establish sustained 60 FPS. The log does not
  establish save contents, writes/reload/durability, battle, visual parity,
  gameplay acceptance, native rendering, or sustained performance. Its run
  tails are incomplete/backgrounded and do not prove a crash. Full identity,
  hash, and run details are in `ENGINEERING_LOG.md`.

## Recent implementation

- `211c8d6`: shared battle camera transform, sprite depth mapping and optional
  weather fog for matched battle polygons.
- `a68c079`: opaque map front-occlusion pass using depth clear and stencil.
- `50365ca`: shared `bmap_leaf_plan` wired into depth-only passes around
  matching sprites; preflight validates leaf ranges. Front-only maps and
  translucent draws still fall back. Leaf/front pixels have only
  compile/source-comparison evidence.
- `9f29594`, `371dcae`: host event/proc traces now include event node, sequence,
  work pointer, current process overlay/sequence, and
  `GAMESYSTEM_GetProcStatus`. These diagnostics are host SDL only.
- `ca62989`: refreshed this handoff. See `docs/ps4/ENGINEERING_LOG.md` for
  revision-specific detail. Earlier renderer lifecycle fixes are recorded
  there; do not reapply them without checking current source.
- `83ad4cc`, `6d18dfa`, `6a055a1`: fixed New Game when the selected save slot
  is free; added the native one-screen menu/Hall of Fame work and corrected
  the VM return-stack pointer type; then fixed the Hall of Fame patch's
  missing `u16` alias. The full Orbis target now compiles and links. These
  commits do not establish that the broader menu crash reports are fixed,
  because no menu runtime or gameplay regression checks were run.
- Hook audit on the current full-boot generated report found 13 stale
  `reimpl_* replaces nothing` notes: six correspond to pointer/callback fixes
  already present in active `src/game` units; seven are title settings and
  multiplayer-settings hooks intentionally disabled by `no_platform_ui`.
  Field-script/menu symbols such as `SCRIPT_SYS_CallEvent` and
  `SCRCMD_WORK_AddMenuItem` have cross-overlay trampolines. The 72 entries in
  `ovl_arm9_needs.txt` are not 72 missing menu hooks. The 43 generated panic
  stubs cover TWL camera/DSP, AES/JPEG and wireless NWM services; their call
  sites are in optional hardware overlays, but PS4 gate behavior and user
  flows remain runtime-unverified. See the 2026-11-29 hook-audit entry in
  `ENGINEERING_LOG.md`. No code change or runtime check was made for that
  audit.
- Follow-up source inspection at the clean Aletheia pin traced the camera/DSP
  concern to overlay 172's C-Gear video-chat camera view. The PS4 reset image
  leaves SCFG clear, so `OS_IsRunOnTwl()` is false; if the local-camera branch
  is entered, `CTVT_CAMERA_Create` calls `OS_Terminate`. The no-signal branch
  is selected using network-idle state, while later camera operations and
  teardown use that state rather than camera-pointer ownership. The current
  `patch_ov172_ctvt_camera_ps4.c` selects the original no-signal images on PS4,
  records camera ownership in the existing alignment bytes, and guards camera
  calls and child-heap cleanup consistently. It compiled and linked in the
  full Orbis target with clean pinned Aletheia and SDK 12.508.041; runtime
  reachability and teardown remain unverified. Natural battle lifecycle
  remains the highest-priority gameplay investigation.
- Natural wild encounter source tracing now follows the field's grid-event
  creator through encounter selection, battle task creation, field close,
  battle/result proc calls, and field reopen. The generic event/proc work uses
  native `sizeof` allocations and typed pointers, and the source wait-state
  conditions agree with the proc-system return values. This found no static
  mismatch to patch; the host battle trace remains synthetic and no actual
  field creator or natural encounter has been observed. See the latest entry
  in `ENGINEERING_LOG.md`; next trace should capture first divergence across
  event sequence and proc status with both game versions.
- Current save fix: game identity is resolved from the known ROM
  SHA recorded in the extraction manifest and checked against `header.bin`;
  slot 1 selects `pokeblack.sav` or `pokewhite.sav`. A White run may copy the
  legacy Black-named save to the White name without removing or replacing the
  original. Save-slot, per-save state, profile/tidy paths and launcher reads
  use the selected game name. White save/reload remains hardware-unverified.
- The user supplied `/home/majorxghost/Desktop/PKG-FIX.txt` and its
  instruction to start the native PS4 installer/storage rework supersedes the
  earlier deferral. The bounded installer now supports simultaneous Black
  and White installs, native controller selection/import, bounded storage
  scanning, transactional extraction recovery, and visible failure states.
- Both-screen presentation now defaults to a centered vertical top-over-
  bottom stack: 720x540 per screen, preserving each screen's 4:3 aspect in
  1920x1080 output. Touchpad cycling to single-screen modes remains available.
- Release `c0ab099` makes native GNMX rendering the default PS4
  selection and adds `--ps4-compat-renderer` for explicit compatibility
  diagnostics. The previous d8 hardware log predates this change and selected
  the old default compatibility path. The changed boot unit compiled with the
  official Orbis compiler. The full all-overlay `eidos_boot.elf` then linked
  with clean pinned Aletheia and SDK 12.508.041; SHA-256
  `6db48dc7121641b01d71eb8081a25875e6a96f2f66067654f45ce1e2909a518c`.
  This is compile/link evidence only; it has not been run on hardware. Native
  coverage, secondary-screen composition, visual
  parity, and performance remain unverified; compatibility output remains a
  temporary safety path for capture, unsupported frames, failures, and parity
  validation, with eventual removal contingent on equivalent native behavior.
- A source comparison confirms mapped translucent scenery is still rejected:
  desktop performs far-to-near triangle-piece sorting and a blended pass, while
  the PS4 recorder rejects `BmapDraw.translucent` and disables blending on
  ordinary backdrop draws. Do not remove that gate without the matching order,
  blending, depth, sprite, and front-occlusion semantics. Details are in the
  current `ENGINEERING_LOG.md` entry.
- User supplied `/home/majorxghost/Downloads/FULLYTPLAY.mp4` as an emulator
  campaign/visual reference. Sparse samples and evidence limits are recorded
  in `ENGINEERING_LOG.md`; it is not Eidos runtime evidence.
- The one authorized FPKG was built from the clean committed source and copied
  to `/home/majorxghost/Documents/eidos-release/EIDOS-PS4-dev-d8b8680.pkg`.
  Further package generation is deferred until the user gives notice. Do not
  install, upload, or connect to the console.

## Product and safety constraints

Goal: native LP64 x86-64 Eidos for Black and White, original game behavior,
GNM/GNMX rendering with offline PSSL shaders, complete input/audio/save
lifecycle, applicable enhanced presentation, native-detail 1920×1080, and a
measured 60 FPS target on base PS4. The full campaign and first-playable alpha
are not proven complete.

- The one requested FPKG has been built and verified; defer all further
  package generation until the user reauthorizes it.
- Do not install/upload a package or access the console without explicit
  authorization. Never connect to port 9090.
- Do not modify original ROMs, extracted data, or saves. Use isolated copies.
- Keep ROM-derived assets and restricted SDK material out of Git/packages.
- Preserve DS serialized layouts; widen native pointers/objects only at native
  runtime boundaries. Treat LP64 scanners as candidates, not proof.
- The user requires pushes only to `release`; no PR.

## What remains unverified / blockers

- **Native renderer:** current mapped backdrop subset supports sky, opaque map
  draws, textures/mips, UV animation, camera/billboard/bob, fog, sprite depth,
  front occlusion, and leaf ordering. Front-only and translucent maps fall
  back. Neither backdrop passes nor native game pixels have PS4 validation.
  CPU reference/fallback must remain. Secondary-screen rendering, broad
  geometry coverage, resource fidelity, and genuine 1080p output are incomplete.
- **Battle:** the focused host battle-only run reached overlay 93 sequence 2
  with non-null server/view/tick for Black and White, but bypasses the natural
  field-event `GAME_EVENT_CallProc` handoff. Source tracing found the generic
  event/proc work structs use `sizeof` and native pointer members; no DS-offset
  defect was found there. The reported natural battle stall is unresolved.
  `EIDOS_EVENT_LOG` and `EIDOS_BATTLE_PROC_TRACE` can expose host event/proc
  state; they are not compiled into the PS4 boot target.
- **Hardware evidence:** the supplied d8 log is the latest clean-pin hardware
  evidence. Its renderer remained disabled, and it does not demonstrate
  gameplay acceptance. Older results from Eidos `af885df` with dirty, off-pin
  Aletheia `f15bb66` report starter graphics/secondary-screen defects, slow
  intro/selection, zero native recording/VRAM counters, and a prior
  battle-init failure. Do not attribute those older results to the clean pin.
- **Storage:** supplied logs show SaveData `0x809f000f` (`BROKEN` per SDK
  header) and older `fsync` `errno 9`. Existing file-storage fallback and
  `sceLibcGetFD` fix are in source. Do not delete/recreate user SaveData; exact
  mount cause and durable reload remain unverified.

## Next work

1. Continue source-first battle investigation. Review `EVENT_BATTLE_ProcBattleTask`
   state 3 through `GAME_EVENT_CallProcSeq` and process status; use the new host
   trace only for an integrated, isolated run when it answers a real question.
   Do not treat debug battle-only as natural progression.
2. Continue native renderer semantics and its fallback path. Compare each pass
   with desktop `plat_gl3d.c` / `plat_sdlgpu3d.c`; do not remove preflight
   rejection until an equivalent path is implemented and validated.
3. Continue bounded LP64/runtime audits at shared boundaries: callbacks,
   pointer-bearing records, extents, global storage, ownership and lifetime.
   Inspect existing generators and compiler layouts before editing.
4. Keep build, tests, package, gameplay, and hardware evidence distinct.
   Avoid repeated gameplay replays. Defer additional packages until later
   user notice.
5. Update this file and `ENGINEERING_LOG.md` at each meaningful checkpoint;
   push only to `release`.

## Read next

- `docs/ps4/ENGINEERING_LOG.md` — chronological evidence and exact revisions.
- `docs/ps4/ARCHITECTURE.md`, `PORTING_BLOCKERS.md`,
  `ACCEPTANCE_CRITERIA.md`, `DEPENDENCY_MATRIX.md` — current renderer/product
  status and gates.
- `docs/lp64.md`, `docs/pointer-width.md`, `docs/dsaddr-residue.md` — native
  layout and generator contracts.
- `docs/battle-backdrop.md` and `docs/research/battle-real-map-2026-11.md` —
  battle-map behavior and source reference.
- `docs/test-switches.md` — host diagnostics and safe test setup.

The product remains experimental, incomplete, and **not ready for a hardware
acceptance run**.
