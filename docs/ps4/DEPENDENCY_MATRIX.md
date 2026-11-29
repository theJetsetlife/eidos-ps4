# PS4 dependency matrix

| Component | Current dependency | PS4 disposition |
|---|---|---|
| Reconstructed game | Aletheia `src/game`, generated closure | Retain; compile native x86-64 |
| DS SDK replacement | Eidos `sdk/` | Retain and extend behind PS4 guards |
| Overlay linkage | Generated static overlay tables/trampolines | Retain; no ARM execution |
| DS address space | Eidos virtual memory and address translation | Retain; never map arbitrary physical addresses |
| 2D engine | Portable C compositor plus experimental PS4 GNMX layer composition | CPU remains reference/fallback; eligible main-screen CPU compose can be deferred only on the opt-in native path; secondary screen remains CPU-composed; physical output is unverified |
| 3D engine | Portable C software pipeline plus experimental PS4 snapshot-to-GNMX path | CPU raster fallback/reconstruction remains; backdrop snapshots are rejected; production world/battle renderer and hardware correctness remain open |
| Audio synthesis | Portable C SDAT sequencer/mixer and frame-clocked ARM7 sound backend | Retain; the PS4 path now sends its 32768 Hz PCM through a 48 kHz resampler and bounded AudioOut worker; target validation pending |
| Frame timing | Portable frame layer plus host pacer | Retain simulation clock; replace presentation pacer |
| SDL3 | Desktop/Switch/Vita platform layer | Disable on PS4 |
| OpenGL / GLES | Existing hardware presenter | Disable on PS4 |
| SDL GPU | Existing optional presenter | Disable on PS4 |
| GNM/GNMX | None upstream | Dedicated PS4 backend required |
| PSSL | HLSL/GLSL-oriented existing shaders | PS4-native build-time variants required |
| POSIX/pthreads | Host VM, threads, filesystem/network code | Audit per call; retain only SDK-supported runtime surface |
| Dynamic loading | Native mod loader | Disable initially; no unverified PRX loader substitute |
| WAMR | Optional WASM mod runtime | Disable initially |
| Mbed TLS/network | Optional relay | Disable initially; reassess with official network APIs |
| ROM import | Portable verifier/extractor plus platform picker | PS4 now mounts a 1 GiB per-user data area, accepts a staged `roms/pokemon.nds` or `--rom`, and uses the existing verified transactional extractor with progress and Circle cancellation; general file browsing and target validation remain |
| Saves/settings | Portable serialization plus host paths | Save serialization is retained on a separate 8 MiB per-user SaveData mount; settings and user-facing storage UI still need Orbis providers |
| Python generators | Host Python | Retain as host-only build tools |

At the 2026-11-28 `release` checkpoint, the experimental native rendering
path is opt-in and has not been validated on hardware. GPU recording counters
do not establish GPU execution or displayed performance. The user-reported
hardware run used dirty/off-pin Aletheia and is not evidence for the clean
dependency pin; see `CLAUDE_HANDOFF.md` and `ENGINEERING_LOG.md`. Keep LP64
native object correctness, resource ownership, and the 2D/3D renderer in the
same integration analysis.

## Native boundaries already present

Eidos already separates the portable DS shims and rendering/audio engines from
`engine/platform`, has LP64-specific native scheduler and heap paths, and
generates statically linked overlay closures. PS4 work should plug into these
boundaries. It must not add an ARM interpreter, JIT, VM, libretro layer, or
emulator wrapper.
