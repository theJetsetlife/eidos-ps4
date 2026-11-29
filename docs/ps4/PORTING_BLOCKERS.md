# PS4 porting blockers

Updated 2026-11-29 against `origin/release` base
`56294eececa870a93ed71e7af6473a9281137f4d`. The save-name, installer and
presentation changes are currently uncommitted. This list reflects known
product blockers; historical build
facts are in `ENGINEERING_LOG.md`. Order follows dependencies and observed
impact.

1. **Battle initialization and lifecycle.** Existing host battle trace
   `eidos-codex-battle-only-probe6.log` reaches overlays 93–96 and faults in
   `PARTICLE_EMITTER_SetEmitPos` during `BTLV_EFFVM_ParticleStartCallback`.
   Source inspection confirmed that native LP64 `SPL_StartNativeEmitter`
   passed a widened `SPLEmitter *` where callback code dereferences an
   `Obj3D` with its own widened LP64 fields. The LP64 generator now supplies
   a persistent compatible view, behavior block, and update bridge; Sony
   compiler object builds passed for the transformed particle units. Runtime
   battle initialization remains unverified, and the remaining battle
   progression/return lifecycle is still open. Do not replay to validate each
   source edit; use existing traces, source-derived layout checks, and focused
   compiler evidence. A hardware run is only needed if physical behavior
   remains the unresolved proof gate.
2. **Native 3D/2D production renderer.** Current HEAD has an opt-in
   experimental game snapshot path and GPU layer composition, with eligible
   CPU rasterization/main-screen composition deferral and fallback. It is not
   hardware-validated. An experimental mapped battle backdrop subset records
   sky and opaque scene draws, textures/mips, UV animation, camera/billboard/bob
   transforms, fog, sprite depth, sprite fog, stencil-constrained front
   occlusion, and shared-planner leaf depth ordering. Front-only and
   translucent paths remain on CPU fallback. Leaf ordering has compile/link
   and source-comparison evidence only; no mapped backdrop GPU pixels or
   visual parity are validated.
   Scene-less sky-color backdrops use the native path with a CPU fallback.
   A source-level fallback sequencing defect has been corrected so an
   intermediate compatibility pass cannot mark an incomplete composite ready;
   the official Orbis build links, but runtime regression evidence is absent.
   Complete semantic rendering for world and battle geometry,
   textures, state, depth/transparency, sky/fog, front layers, leaves, both
   screens, and unified composition. Validate native output against CPU
   reference and original assets before removing fallback.
3. **Renderer activation and observability.** User-supplied hardware evidence
   for `af885df` with dirty Aletheia `f15bb66` reported zero `ps4rec3d`/
   `ps4rec2d`, zero VRAM, software raster peak 239.72 ms, slow-interval
   average 17.94 ms, main 2D average up to 10.60 ms, and roughly 30 engine
   frames/s in the slow interval. These do not characterize current pinned
   HEAD. Confirm actual requested/selected backend, fallback category, GNM
   allocation/residency, command acceptance, GPU execution duration,
   synchronization and presentation. Recording counters are not GPU timing;
   engine frames are not displayed FPS.
4. **Provenance/dependency isolation.** PS4 configuration rejects dirty,
   off-pin or unverifiable Aletheia by default; an explicit development
   override exists. The intended pin is clean
   `995615a30f1b1d47109d435a7cb355983ec32e18`. Verify it on each session/build,
   along with current Eidos revision, generated sources, CMake cache, SDK
   identity and artifact provenance. Hardware result from dirty `f15bb66`
   must not be attributed to the clean dependency.
5. **LP64 and native object/resource correctness.** Previous compiler-proven
   fixes exist in the generators and runtime. Continue bounded audits of
   structure layout, pointer width, array stride, global extents, callbacks,
   init/lifetime/ownership, and graphics resources. Scanner output is only a
   candidate. Preserve DS serialized data and matched source. Consider native
   object representation and 2D/3D state together.
6. **Shared sprite/palette/texture/multicell path.** Existing starter work
   found and corrected an affine direct-color bitmap OBJ omission and tested
   original Black/White starter resources. Do not treat that as closure of
   black rectangles, silhouettes, or incomplete secondary graphics. Ensure
   tests exercise production resource decoders and actual game assets, and
   trace archive through allocation, palette/texture registration, animation,
   visibility, submission, composition and destruction. Keep game-data tests
   explicitly skipped when the private extraction is unavailable.
7. **Character-selection and intro performance.** The user reports severe 3D
   lag during intro and boy/girl selection. The available profile shows
   software rendering as a significant bottleneck, but there is no current
   pinned-build physical timing. Instrument representative stages and eliminate
   redundant CPU work only after the GPU result and fallback are validated.
8. **Native storage.** SaveData mount failure `0x809f000f` persists in supplied
   reports; earlier log reports temporary-file sync `errno 9`. Validate mount
   contract, descriptor ownership, atomic replacement and durability without
   destructive experiments on primary saves. Historical runs used the
   generic `pokeblack.sav` name for IRAO White; the current working tree
   selects a version-specific slot-1 name from the known SHA in the
   extraction manifest and copies the legacy file without removing it. Host
   coverage and executable links pass; versioned save/reload and durability
   still need isolated hardware evidence.
9. **ROM import and USB access.** A native controller installer now offers
   Black/White selection, bounded discovery across USB and internal roots,
   rescan/cancel, capacity checks, progress, recovery, and per-version
   transactional extraction. The production scanner passes its host root
   injection tests and the Orbis boot executable links. Physical USB mount
   visibility, controller flow, and installation from a real user ROM remain
   unverified; the previous hardware report could not access USB mounts.
10. **Whole-game acceptance.** Core progression, menus, complete battle formats,
   battle return, save/reload, audio, lifecycle, and campaign coverage are not
   fully validated on PS4. The first-playable acceptance criteria remain unmet.
11. **Performance and delivery.** No current physical evidence proves sustained
    60 FPS or native-detail 1080p. One dev FPKG from clean source commit
    `d8b8680` has been built, passed 29 `pkg_validate` checks and
    `verify_fpkg`, and was copied to the requested Documents folder. It has not
    been installed or uploaded, and gameplay remains unvalidated. Further
    package generation is deferred until later user notice.

## Development discipline

Use upstream Eidos source/behavior when uncertain. Recover exact checkout and
dependency state first; identify the shared violated invariant; establish
root cause; apply a coherent bounded correction; validate representative real
consumers and regression/fallback behavior; record the evidence and commit a
checkpoint to the existing `release` branch. Do not make scene-specific
visual substitutes, speculative blanket initialization, branches, pull
requests, console replay for each fix, or packages before audit completion.
Keep all skipped/disabled results distinct from passes. Never connect to port
9090. Preserve dirty sibling worktrees and private game data.
