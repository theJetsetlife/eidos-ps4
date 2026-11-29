# Eidos PS4 — agent handoff

Checkpoint: 2026-11-29. Product goal remains open; this is not a playable alpha.

## Current state

- Repository: `https://github.com/theJetsetlife/eidos-ps4`.
- Authoritative remote: `origin/release` at `ca6298980370005451decaefe653d1873febcf6a`.
- Active checkout: `/home/majorxghost/eidos-ps4`, local branch
  `port/ps4-orbis-sdk1250`, same commit as `origin/release`. A sibling
  worktree holds the local `release` branch. Keep working here; push only with
  `git push origin HEAD:release`. No PRs or new branches.
- Tracked files are clean. Preserve these untracked user artifacts exactly:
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
- `eidos_boot.elf` linked at Eidos `50365ca` with 24 offline shaders;
  SHA-256 `e471b3b3b3128969d6ccfb2663acde18b0c1dc42b582ef67e74e922a61f57c20`.
  Its embedded provenance marks Eidos dirty because user artifacts were
  present. Since then, tracked changes were host-only event tracing and docs;
  the PS4 renderer source is unchanged. This proves compilation/linking only.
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

## Product and safety constraints

Goal: native LP64 x86-64 Eidos for Black and White, original game behavior,
GNM/GNMX rendering with offline PSSL shaders, complete input/audio/save
lifecycle, applicable enhanced presentation, native-detail 1920×1080, and a
measured 60 FPS target on base PS4. The full campaign and first-playable alpha
are not proven complete.

- Do not build another FPKG until the complete source/regression audit ends.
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
   Avoid repeated gameplay replays. Package only after the full source and
   regression audit is complete and authorized.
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
