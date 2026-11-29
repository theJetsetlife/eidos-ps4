# Eidos PS4 — agent handoff

Checkpoint: 2026-11-29. `origin/release` is
`56294eececa870a93ed71e7af6473a9281137f4d`; the product goal remains open
and this is not a playable alpha.

## Current state

- Repository: `https://github.com/theJetsetlife/eidos-ps4`.
- Authoritative remote: `origin/release` at
  `56294eececa870a93ed71e7af6473a9281137f4d` (verified with `git ls-remote`).
- Active checkout: `/home/majorxghost/eidos-ps4`, local branch
  `port/ps4-orbis-sdk1250`, based on the same commit as `origin/release`.
  The working tree contains the current save, installer, icon integration,
  and vertical-presentation milestone. A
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
- Incremental Orbis build: `/tmp/eidos-lp64-audit-build`, configured with
  official Orbis C/C++ compilers, `PS4=ON`, pin guard enabled, and
  `ALETHEIA_ROOT=/tmp/aletheia-upstream-integration`.
- Aletheia is clean at `995615a30f1b1d47109d435a7cb355983ec32e18`.
- Current working-tree source based on Eidos `56294ee` links host `eidos_boot`
  with the full 976-source overlay graph and Orbis `eidos_boot.elf` with the
  configured seven-overlay audit set (`93,94,112,132,197,198,225`). The latest
  Orbis artifact SHA-256 is
  `1dd1854f17d946c98752546974d43579d8e60a4ad91b99589f1b9aae9eece10c`.
  SDK identity is 12.508.041 and Aletheia is clean at the required pin.
  These are build/link results only; no package or hardware run was made.
- Eight focused host CTests pass: `test_extract`, `test_picker_ps4_scan`,
  `test_ps4_presentation`, `test_save_games`, `test_save_tidy`,
  `test_dataroot`, `test_profiles`, and `test_mod_savedata`. They cover
  synthetic extraction and save identities, not a user ROM or hardware
  durability. The launcher Rust unit test was not run because `cargo` is not
  installed in this environment.
- `eidos_boot.elf` linked at Eidos `50365ca` with 24 offline shaders;
  SHA-256 `e471b3b3b3128969d6ccfb2663acde18b0c1dc42b582ef67e74e922a61f57c20`.
  Its embedded provenance marks Eidos dirty because user artifacts were
  present. Since then, tracked changes include host event tracing, docs and
  version-aware save routing; the PS4 renderer itself is unchanged. This older
  artifact proves compilation/linking only for its recorded source.
- Host `eidos_platform` rebuilt after event-trace changes. It links with three
  pre-existing `-Wformat-truncation` warnings in `ui_script_step`; no warning
  is from the trace code. The PS4 boot target does not compile `engine/ui/ui.c`.
- No current-revision hardware run, package, installation, or gameplay run.
  Do not claim GPU activation, pixel correctness, save durability, frame rate,
  or hardware readiness from these builds.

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
- The user authorized one FPKG at
  `/home/majorxghost/Documents/eidos-release/` after the source/regression
  audit, then deferred further package generation. No package has been built
  yet. Use a clean detached source worktree and the `ps4-game-release` full
  overlay configuration; verify the output before copying it to that external
  destination. Do not install, upload, or connect to the console.

## Product and safety constraints

Goal: native LP64 x86-64 Eidos for Black and White, original game behavior,
GNM/GNMX rendering with offline PSSL shaders, complete input/audio/save
lifecycle, applicable enhanced presentation, native-detail 1920×1080, and a
measured 60 FPS target on base PS4. The full campaign and first-playable alpha
are not proven complete.

- Build only the one requested FPKG after the current source/regression audit
  is complete; defer later package generation until the user reauthorizes it.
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
- **Hardware evidence:** supplied results are from Eidos `af885df` with dirty,
  off-pin Aletheia `f15bb66`. They report starter graphics/secondary-screen
  defects, slow intro/selection, zero native recording/VRAM counters, and a
  prior battle-init failure. Do not attribute those results to current pinned
  source. No current hardware evidence establishes readiness.
- **Storage:** supplied logs show SaveData `0x809f000f` (`BROKEN` per SDK
  header) and older `fsync` `errno 9`. Existing file-storage fallback and
  `sceLibcGetFD` fix are in source. Do not delete/recreate user SaveData; exact
  mount cause and durable reload remain unverified.

## Next work

1. Commit the reviewed save, installer, icon, and vertical-layout milestone;
   push only to existing `origin/release` after rechecking its head.
2. Build and verify the single authorized package from the clean committed
   source with all overlays and SDK 12.508.041, then place it at the requested
   Documents destination. No console run or upload is authorized.
3. Continue source-first battle investigation. Review `EVENT_BATTLE_ProcBattleTask`
   state 3 through `GAME_EVENT_CallProcSeq` and process status; use the new host
   trace only for an integrated, isolated run when it answers a real question.
   Do not treat debug battle-only as natural progression.
4. Continue native renderer semantics and its fallback path. Compare each pass
   with desktop `plat_gl3d.c` / `plat_sdlgpu3d.c`; do not remove preflight
   rejection until an equivalent path is implemented and validated.
5. Continue bounded LP64/runtime audits at shared boundaries: callbacks,
   pointer-bearing records, extents, global storage, ownership and lifetime.
   Inspect existing generators and compiler layouts before editing.
6. Keep build, tests, package, gameplay, and hardware evidence distinct.
   Avoid repeated gameplay replays. Defer additional packages until later
   user notice.
7. Update this file and `ENGINEERING_LOG.md` at each meaningful checkpoint;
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
