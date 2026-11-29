# PS4 porting blockers

Ordered by the dependency chain, not by perceived difficulty.

1. **Native diagnostic built.** The official SDK 12.508.041 C/C++ and PSSL
   compilers and linker ran through Proton on the Linux build host. The
   diagnostic ELF builds with neither Aletheia nor a ROM data tree present.
2. **Test PKG built; hardware run pending.** `tools/ps4/make_fpkg.sh` turns the
   SDK ELF into a fake-signed `eboot.bin`, verifies it against the ELF, and
   builds a PKG that passes PkgTool validation (`docs/ps4/PACKAGING.md`). The
   PKG installs only on a console that accepts fake-signed packages. A
   Sony-signed build through Publishing Tools still needs an authorized
   publishing project. Installation, launch, storage mounts and hardware
   behavior are unverified.
3. **LP64 game-data and renderer behavior remain incomplete.** The reconstructed
   game builds and links as x86-64 on the host and the latest headless run
   completes 6,500 simulation frames/VBlank interrupts with title overlays
   10/11/88 resident. A captured host image contains the Pokémon White title
   logo and animated Zekrom title scene. A 256×384 two-screen host capture and
   the G3D dump confirm the title image reaches the software capture path; they
   do not establish visual parity or PS4 presentation. `test_boot_run` reaches
   6,000 frames and checks title-related overlay residency, but its LP64 path
   is a diagnostic milestone rather than a rendered menu check. A manual LP64
   capture through frame 7,999 still shows the title scene. Debugger evidence
   confirms scripted START reaches `KEY_GetTrgSys` and moves the title proc to
   state 4. A subsequent scripted A press at frame 7,000 reaches the menu's
   `STARTMENU_StateSelectRow` handler, so the fanfare wait and menu
   initialization have progressed. Subsequent LP64 adaptations fixed the
   observed VRAM transfer queue overwrite of the sound archive INFO block. A
   later trace exposed a title-menu ABI mismatch: the row builder wrote fixed
   DS offsets while the LP64 selector read widened fields, causing Continue
   to be selected with an invalid `0xffff` save location. The row builder,
   selector, and menu exit now use consistent native fields on LP64 while the
   original 32-bit layout remains intact. The host run reaches the New Game
   intro (overlays 67/88/204). Native particle allocator callbacks and
   heap-list pointers were also corrected. The scripted host run now passes
   particle texture upload, time-icon bitmap construction, the shadow palette
   upload, and intro scenario dispatch. Native multi-cell animation bank views
   and native-sized work areas now let the Linux diagnostic complete 12,500
   frames through intro initialization. Additional scripted input now passes
   the animation change after the SRT reset was bounded to its native layout.
   The first intro particle effect now starts and emits parent and child
   particles on the host. Native particle drawing and callback accessors
   remain incomplete. The next intro graphics handler now resolves its
   packed DS function pointer through the overlay resolver.
   LP64 title
   character, palette, cell-bank, animation-bank, G3D dispatch, and
   render-surface adaptations still need broader behavioral validation; an
   LP64-only empty-cell guard also needs tracing against original behavior.
   Native pointer-to-`u32` arguments in reconstructed call paths such as
   `PROCSYS_PushGlobal` need an explicit DS-address/handle bridge. Its
   `d_XXXXXXXX` data descriptors and third-argument objects now cross through
   `bw_ds_wire_addr` in LP64 generated copies, and the real-data test validates
   that boundary. General ARM9 relocation still refuses LP64; passing this
   focused test does not prove the remaining pointer-bearing data or code
   pointers are native-safe.
   The matched six-stat calculation test passes after its fixture generator
   was corrected to read the nature table through Aletheia's per-cartridge
   ARM9 address map (the runtime already relays White/non-English data to the
   English Black layout).
4. **Full Orbis ELF linked.** The game debug preset configured and linked
   with the Sony compiler and the local Aletheia worktree, with the ROM data
   directory absent. Executable conversion, installation and target runtime
   remain to be verified.
5. **Full PS4 platform backend incomplete.** The existing Eidos platform
   contract still belongs to SDL. PS4 boot has a separate frame callback using
   Eidos's CPU DS compositor, per-buffer GNM textures, and a PSSL compatibility
   shader, but this is not yet a complete replacement connected to
   renderer/settings abstractions.
   Upstream's SDL-off all-overlay build also omits settings/menu/avatar
   implementations required by overlay patches.
6. **Production renderer absent.** The standalone diagnostic now contains a
   GNM/GNMX command path that draws an embedded PSSL color-bar shader into the
   per-buffer 1920×1080 render targets and submits them with VideoOut flips.
   SDK-header syntax checks and the CMake shader dependency graph pass, but the
   PSSL compiler and Sony target compiler have not run and the path has not been
   hardware tested. The PS4 game callback now uploads each CPU-composed DS
   frame into a per-back-buffer texture and draws a centered 3× side-by-side
   compatibility view through PSSL/GNMX. This remains DS-resolution content,
   not native-detail 1080p game rendering, and does not satisfy the acceptance
   gate. Production output-resolution game layers, enhanced assets, renderer
   state translation, and visual parity remain unimplemented.
7. **Input/audio/storage/lifecycle incomplete.** A launch-user DualShock 4
   adapter and button mapping now exist in the SDK diagnostic target, including
   bounded reconnect attempts and clearing stale button/touch state on loss.
   The Eidos boot loop now samples this adapter before each game input frame;
   touchpad coordinates are scaled to the DS bottom-screen's 256x192 input
   space, and release or disconnect clears touch state. The right stick moves
   an on-screen crosshair, and R3 taps that location. The touchpad takes
   precedence when touched. The Sony SDK compiled the input and video
   backends. Hardware input, layout-specific cursor behavior, and enhanced
   and classic audio modes remain to be verified. SaveData now uses separate
   per-user mounts: 8 MiB for original game saves and the SDK-declared maximum
   1 GiB for imports/extracted assets. PS4 startup uses the existing Eidos ROM
   verifier and transactional extractor, checking `roms/pokemon.nds` or a
   supplied `--rom`; extraction progress is reported and Circle cancels via
   the launch-user pad. A general file browser, storage setup UI, user changes,
   and hardware suspend/recovery validation remain. Import, location, setup,
   save, and boot sources pass host Clang syntax checks against SDK headers;
   the CMake graph includes PS4 setup targets, but Sony compilation, package
   permissions, save/load compatibility, actual import, and power-loss
   behavior are unverified. A first AudioOut worker and 32768-to-
   48000 Hz resampler are implemented but uncompiled with the Sony toolchain
   and untested on hardware. The boot hook now polls official SystemService
   background status before each DS frame, pauses simulation and the AudioOut
   worker in background, and handles resume by refreshing the GNM submission
   boundary and resuming audio. This lifecycle integration remains uncompiled
   by Sony and unverified on hardware.
   The SDK libc does not declare the desktop `getenv`/`setenv` APIs used by
   launcher diagnostics. A PS4-only `getenv` compatibility boundary now
   disables environment-based debug overrides explicitly without affecting
   other builds. Persistent settings and the app's ROM/extraction paths are
   now rooted in SaveData, but no browsable per-user storage screen exists.
8. **Package metadata and identifiers unresolved.** A valid development title
   and content identifier must come from the authorized environment and must
   not impersonate a commercial title.
9. **Firmware 13.52 runtime not verified.** SDK 12.508 compilation alone cannot
   prove firmware compatibility.
10. **Hardware and gameplay unverified.** No PS4 executable has been run; title
   screen, gameplay, saves, audio, and long-duration behavior remain untested.

The user-supplied White ROM is private test input only and must never enter a
commit, package, cache artifact intended for distribution, or CI upload.
