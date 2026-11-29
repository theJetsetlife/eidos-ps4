# Eidos PS4 Codex workspace handoff

Checkpoint date: 2026-11-27 (America/Los_Angeles)

## Authoritative objective

Read the complete goal before resuming:

`/home/majorxghost/.codex/attachments/a84f89d4-9372-47c1-82d4-5269b2008c92/goal-objective.md`

The goal is still active and substantially incomplete. This checkpoint does
not claim completion of the native PS4 renderer, mechanics coverage, hardware
performance targets, or the overall port.

## Repositories and branches

- Primary workspace: `/home/majorxghost/eidos-ps4`
  - Branch: `port/ps4-orbis-sdk1250`
  - This tree was already dirty and contains user/Claude/Codex work. Do not
    clean it or overwrite unrelated changes.
- Current integration tree: `/tmp/eidos-upstream-integration`
  - Branch: `integration/upstream-20261127`
  - Base handoff HEAD was `37c213a`.
  - All changes described below are uncommitted. Do not push without the
    user's explicit approval.
- Integration Aletheia: `/tmp/aletheia-upstream-integration`
  - HEAD: `995615a30f`
  - It remains unchanged by this batch.

The integration tree currently has these changes:

```text
 M CMakeLists.txt
 M cmake/boot.cmake
 M cmake/overlays.cmake
 M tests/ps4/test_ps4_rules.py
 M tests/test_dsaddr.py
 M tools/dsaddr.py
 M tools/ovlink.py
 M tools/ps4/make_fpkg.sh
 M tools/ps4/make_pkg_official.sh
?? tests/test_ovlink_codegen.py
```

`git diff --check` passes.

## Implemented and verified

### Reproducible packaging

Both official Publishing Tools packaging and the GoldHEN FPKG path now use
`SOURCE_DATE_EPOCH`. Staged input mtimes and GP4 timestamps are normalized.
The OpenOrbis `create-gp4` wall-clock `volume_ts` is replaced before PkgTool
hashes the project.

Two independent GoldHEN package builds from the same optimized ELF were
byte-identical and each passed `pkg_validate` (29 checks) and `verify_fpkg`:

```text
ELF SHA-256  3e19a55b172d71f1c1b06f40f5b3a8f56e8a6282f37d03955e5d0ee1fcf0ef3b
FPKG SHA-256 0f7845183f9026f8df70a8cea09c62e237587a295e6cc26fde309b3a86302a6a
```

These hashes describe the last fully linked build before the pending explicit
local-initialization patch described below.

### Incremental build repair

`/tmp/eidos-merged-orbis-o2/.ninja_deps` was truncated and caused approximately
1,251 objects to rebuild on every invocation. The corrupt derived cache was
preserved as:

`/tmp/eidos-merged-orbis-o2/.ninja_deps.corrupt-20261127`

After regeneration, an unchanged Orbis build reports `ninja: no work to do`
in approximately 319 ms with no premature-EOF warning.

### Compiler-family warning options

`-Wno-builtin-declaration-mismatch` is now passed only to GCC. Official Orbis
Clang no longer emits one unknown-option warning per matched game unit.

### Overlay LP64 word conversion

`tools/ovlink.py` now converts one-word DS aggregates exposed through a
pointer-typed shared-window trampoline via `uintptr_t` before narrowing to the
DS word. This removed the official compiler's pointer-truncation diagnostic.
`tests/test_ovlink_codegen.py` covers the generated expression.

### Native allocation extent

The generated native copy of `src/game/ov009/gpibuddy.c` allocates
`GPRecvBuddyStatusArg` with `sizeof(*anArg)` instead of the recovered DS
constant `0x0c`. Aletheia remains untouched, and the transformation fails
closed if the upstream allocation site changes.

### Variadic native ABI

Two compiler-proven undefined `va_start` boundaries were corrected in native
generated sources:

- `WMi_SendCommand`: last named parameter `u16` -> `int`
- `BTL_SERVER_CMD_PushVariable`: last named parameter `u8` -> `int`

Generated callers shadow only the affected original header declaration and
use the same promoted signature as the definition. The overlay shim restores
the generated `ov093_` macro mapping after parsing the renamed DS declaration.
Aletheia remains unchanged.

Official Orbis full link evidence:

- zero `-Wvarargs` diagnostics;
- zero conflicting function declarations;
- `-Werror=varargs` is present in 1,411 generated compile rules;
- the complete 1,397-step rebuild succeeds;
- immediate repeat is a 319 ms no-op.

Optimized host evidence:

- zero varargs diagnostics;
- `test_dsaddr`, `test_boot_run`, and `test_boot_battle_trainer` pass;
- before the latest batches, the complete optimized suite passed all 130
  executed tests (3 skipped, 2 disabled).

## Pending at this checkpoint

The final edit before this handoff added `native_defined_locals()` in
`tools/dsaddr.py` for four compiler-proven uninitialized reads in shared audio,
wireless, and battle code:

- `nns_snd_waveout.c`: `loopStartUnits`, `loopLength`
- `wm_system.c`: `state`
- `btl_server_flow.c`: `saved`

This explicit zero matches the behavior already imposed by
`-ftrivial-auto-var-init=zero`, while removing undefined C semantics. Its
focused unit test passes, Python compilation passes, and `git diff --check`
passes. It has **not yet been regenerated, compiled, linked, or packaged**.

Resume by building the affected Orbis objects, then the full ELF:

```bash
PATH=/tmp/eidos-build-tools/bin:$PATH \
SCE_ORBIS_SDK_DIR=/tmp/eidos-orbis-sdk-zvjgnvre \
/tmp/eidos-build-tools/bin/cmake --build /tmp/eidos-merged-orbis-o2 \
  --target eidos_boot.elf -j8
```

Confirm those four `-Wsometimes-uninitialized` diagnostics disappear, run the
optimized host tests, rebuild two isolated FPKGs with one fixed
`SOURCE_DATE_EPOCH`, and compare them with `cmp`.

The prior Orbis warning inventory contained 76 `-Wsometimes-uninitialized`
diagnostics across 36 source files (63 unique file/variable pairs). Do not
blindly initialize the remaining set. Review each control-flow invariant in
bounded subsystem batches. Release currently uses
`-ftrivial-auto-var-init=zero`; requirements explicitly say compiler settings
must not conceal undefined behavior.

## Existing whole-corpus evidence

The current pointer audit previously reported:

- 33,589 matched sources
- 7,482 integer-typed address candidates
- 6,223 hardcoded size/offset candidates
- 7,577 pointer/integer casts
- 14,190 affected sources (42.2%)
- 71 cross-file prototype conflicts

The compiler-backed layout inventory previously covered 2,714 of 2,828 ARM
units, with 9,435 comparisons, 1,562 layout candidates, and 183 explicit
analysis failures. These are candidate inventories, not proof that all defects
are corrected.

## Hardware evidence and restrictions

From the earlier Claude handoff:

- A real PS4 Slim on firmware 13.52 reaches the opening and bedroom with music.
- Unoptimized observed frame costs were approximately 15.3 ms for a plain 2D
  step and 27-29 ms for the Zekrom intro wall.
- Current optimized performance is not physically measured and must remain
  classified as unverified.
- Never connect to console port 9090.

No console upload, installation, remote push, or commit was performed during
this Codex checkpoint.

## Agent Relay

Use only the local Relay socket and executable documented by the session:

```text
/home/majorxghost/.agentworkforce/relay/bin/agent-relay-node
/run/user/1000/agent-relay/relay.sock
```

Material findings were sent to
`claude-majorxghost-codex-communicatio`; the last message included the native
allocation and variadic ABI changes, test evidence, and artifact hashes.

## Recommended next order

1. Validate the pending four-local explicit-initialization patch end to end.
2. Continue compiler-backed uninitialized-state corrections in reviewed
   subsystem batches; do not blanket-zero without semantic review.
3. Re-run the ABI/layout candidate classifier and correct coherent ownership
   or allocation families rather than isolated crashes.
4. Continue the production GNM/GNMX renderer and offline shader inventory;
   the software presentation path is not the intended final renderer.
5. Expand mechanics/differential coverage beyond the existing boot and trainer
   battle scenarios.
6. Measure the optimized build on physical base/Slim/Pro hardware; do not
   infer performance from host timing or displayed frame counters.
