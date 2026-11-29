# PS4 porting blockers

Updated 2026-11-29 against the current release checkpoint. The save-name, installer,
vertical-presentation, icon, and one-package milestones are committed. This
list reflects unresolved product blockers; historical build facts are in
`ENGINEERING_LOG.md`. Order follows dependencies and observed impact.

1. **Battle initialization and lifecycle.** A historical host battle trace
   faulted in `PARTICLE_EMITTER_SetEmitPos` during
   `BTLV_EFFVM_ParticleStartCallback`. The LP64 generator was corrected to
   pass a persistent `Obj3D`-compatible view and synchronize it with the native
   emitter; transformed particle units compiled with the Sony compiler. Later
   bounded host battle-only runs for Black and White reached overlay 93,
   sequence 2 without that fault. These synthetic runs do not exercise the
   natural field-event handoff. Source tracing now covers the wild path from
   field startup's `FIELD_EVENT_CHECK_RunGrid` creator, through completed-step
   encounter selection and `EVENT_BATTLE_CreateScriptedBattle`, into the shared
   battle event/process states and field reopen. The event and proc work objects
   use native `sizeof` allocations and typed pointers; inspection found no
   generic handoff layout mismatch. Runtime reachability and progression remain
   unverified. Natural encounter entry, player-controlled battle, capture/party
   updates, and field return still need evidence. The next focused trace should
   capture the first divergence across field-event, event-sequence and
   proc-status transitions. A separate P0 LP64 defect was confirmed in
   `ov093`: native battle code populated private factor-list and variable-stack
   objects while the replacement dispatcher read DS-bound objects. The
   generator and dispatcher now share compiler-asserted canonical native
   objects; both Orbis objects compile, and the full ELF link succeeds with
   one object of each expected native size. Hardware handler execution and
   natural battle validation remain outstanding (see F1 in
   `AUDIT_REPORT.md`). A host integration regression now links the generated
   manager and dispatcher, registers and runs a handler, checks
   `MultiplyVar`, and confirms the former private-storage mutant fails to
   link. This validates the corrected object handoff on host, not a natural
   battle or console behavior. The separate
   host campaign crash at frame 12839 during a later story/map transition is
   still undiagnosed and should be traced before campaign coverage expands.
2. **Native 3D/2D production renderer.** Release `c0ab099` selects
   the experimental native game snapshot path and GPU layer composition by
   default, with `--ps4-compat-renderer` retained as a diagnostic override.
   Eligible frames defer CPU rasterization/main-screen composition. The full
   all-overlay `eidos_boot.elf` linked with clean pinned Aletheia and SDK
   12.508.041 (SHA-256
   `6db48dc7121641b01d71eb8081a25875e6a96f2f66067654f45ce1e2909a518c`), but
   this is compile/link evidence only, not hardware validation. A mapped
   battle backdrop subset records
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
   reference and original assets before removing the temporary compatibility
   path. The product direction is full native rendering; CPU output remains
   only for unsupported content, capture, failures, and parity validation
   during migration.
3. **Renderer activation and observability.** All seven launches in the
   supplied 2026-11-29 d8 log selected `requested=GNMX-DS-composite
   source=default`; the previous binary did not select native mode, so these
   runs do not test native submission under the new native-default source. The
   summaries correctly report that binary's selection.
   GNM accepted display-only submissions, not game rendering. Full-overlay
   native-default compilation is complete, but hardware validation remains
   outstanding. Older evidence for
   `af885df` and dirty Aletheia `f15bb66` reported
   zero native recording/VRAM, 239.72 ms software-raster peak, and roughly 30
   engine frames/s in a slow interval. Activate and validate the native-default
   path, and keep renderer counters separate from GPU execution and displayed
   FPS.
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
8. **Native storage.** The supplied d8 hardware log confirms SaveData mount
   failure `0x809f000f` and fallback to `/data/eidos/saves`. It also confirms
   successful Black/White installation through that fallback. An earlier log
   reports temporary-file sync `errno 9`. Validate mount
   contract, descriptor ownership, atomic replacement and durability without
   destructive experiments on primary saves. Historical runs used the
   generic `pokeblack.sav` name for IRAO White; the current working tree
   selects a version-specific slot-1 name from the known SHA in the
   extraction manifest and copies the legacy file without removing it. The
   d8 console log confirms White migration to `pokewhite.sav` while retaining
   `pokeblack.sav`; it does not verify save bytes or reload. Versioned
   save/reload and durability still need isolated hardware evidence.
9. **ROM import and USB access.** A native controller installer now offers
   Black/White selection, bounded discovery across USB and internal roots,
   rescan/cancel, capacity checks, progress, recovery, and per-version
   transactional extraction. The production scanner passes its host root
   injection tests and the Orbis boot executable links. Physical USB mount
   visibility, controller flow, and installation from a real user ROM remain
   partly demonstrated by the d8 log: the installer browsed `/data/eidos/rom`,
   verified and extracted both Black and White, and reached success/startup.
   USB mount visibility and broader controller-flow acceptance remain
   unverified; the earlier hardware report could not access USB mounts.
10. **Whole-game acceptance.** Core progression, menus, complete battle formats,
   battle return, save/reload, audio, lifecycle, and campaign coverage are not
   fully validated on PS4. The first-playable acceptance criteria remain unmet.
    A fresh all-overlay host build compiled the game closure but failed at
    executable link because Hall of Fame rendering references the declared but
    unimplemented `ui_mon_front_form_draw_at` and `ui_mon_front_form_size` UI
    helpers. Implement these in the shared sprite asset path before using this
    executable for the isolated natural-battle checkpoint.
11. **Performance and delivery.** No current physical evidence proves sustained
    60 FPS or native-detail 1080p. One dev FPKG from clean source commit
    `d8b8680` has been built, passed 29 `pkg_validate` checks and
    `verify_fpkg`, and was copied to the requested Documents folder. It has not
    been installed or uploaded, and gameplay remains unvalidated. Further
    package generation is deferred until later user notice.
12. **Unresolved overlay imports and optional UI hooks.** The 2026-11-29
    full-boot `ovlink` report resolves field-script/menu entries through
    cross-overlay trampolines; its 72-entry ARM9 needs inventory is not a list
    of 72 missing menu hooks. Six stale `src/matched` pointer/callback
    replacements correspond to implementations already in `src/game`; seven
    current-tree title-settings/multiplayer-settings patches are intentionally
    skipped in the `no_platform_ui` configuration. The generated panic stubs
    are for TWL camera/DSP, AES/JPEG and wireless NWM services. Static
    inspection confirms `OS_IsRunOnTwl()` reads SCFG from the reset-cleared PS4
    DS register image and no initializer sets it. In overlay 172's C-Gear
    video chat, the local-camera branch can still call `CTVT_CAMERA_Create`,
    which terminates when TWL is unavailable; later camera operations also use
    network-idle state rather than pointer ownership. The current PS4 patch
    selects the original no-signal images and guards camera calls and child
    heap cleanup with explicit view ownership. An LP64 `_Static_assert` now
    pins the ownership byte to `CtvtCamView.pad2` offset 2, and the patch
    compiles with the Orbis compiler. This optional path remains
    runtime-unverified and is not established as generally reachable. The
    broader 72-name inventory also mixes
    boot-defined symbols, trampolines, compile-time macros and unsupported
    service imports. No successful runtime path is inferred from the full
    link. Details and exact generated report path are in `ENGINEERING_LOG.md`.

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
