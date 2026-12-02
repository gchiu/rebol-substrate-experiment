# Glon build configuration catalogue (GPK-2)

These files describe what a Glon build can contain. `scripts/glon-config.sh`
validates a selection against them, and `make CONFIG=…` builds it. The
terminal menu (later) reads the same files. The catalogue changes no build by
itself: `make glon MODULES=… MEM_PROFILE=…` works exactly as before.

**Grammar.** The same as `profiles/*.profile`:
- one `KEY=VALUE` per line;
- `#` starts a comment line;
- lists are space-separated;
- nothing is evaluated, except a dependency's `CHECK=` / `VERSION=` shell probe, which comes only from this repository.

| Directory or file | Kind | Keys |
|---|---|---|
| `../profiles/*.profile` | memory profiles (unchanged; owned by `scripts/glon-profile.sh`) | `CODE_CAP`, `TASKS`, `MEM_CELLS`, … |
| `options/*.option` | host capabilities (`MODULES=` words) | `NAME KIND ORDER TITLE MODULE LIBRARIES REQUIRES CONFLICTS PROFILE_REQUIRES TARGETS PLATFORMS HOST_DEPS STATUS HELP` |
| `libraries/*.library` | Glon libraries and their measured code cost | `NAME PATH COST_CODE REQUIRES_LIBS TITLE` |
| `targets/*.target` | what is built: the CLI or a WASM module | `NAME KIND TITLE MAKE_GOAL OUTPUTS PROFILES DEFAULT_PROFILE CAPABILITIES HOST_DEPS EMSDK_VERSION STATUS HELP` |
| `deps/*.dep` | host build dependencies | `NAME TITLE CHECK VERSION DEBIAN_PKG MSYS2_PKG BREW_PKG VARS HELP` |
| `runtime.conf` | code-space constants (runtime size per map, reserve, warning level) | |
| `validated.list` | the combinations offered as SUPPORTED, each with its evidence | |
| `samples/*.config` | example selections | |

**A selection** (`glon.config`, any name) is a KEY=VALUE file:

```
TARGET=native-cli                 # default native-cli
PROFILE=server-https              # default: the target's DEFAULT_PROFILE
CAPABILITIES=file http task loop  # options/*.option names
LIBRARIES=json web                # extra libraries the application loads (budget only)
CFLAGS=-std=c17 -fwrapv -O2 -g    # optional; default: the Makefile's
DEPS=$HOME/glon-deps/...          # optional pinned dependency tree (MANIFEST)
PLATFORM=linux                    # optional; default: this host
```

**Rules.** Memory profiles and capabilities are independent: an option
never names a profile, and their relation is expressed only as predicates
(`PROFILE_REQUIRES=TASKS>=1`) and the code budget.

**Commands.**

| Command | What it does |
|---|---|
| `make menuconfig` | the interactive menu (C6): edits `glon.config` (or `MENUCONFIG_FILE=`); see below |
| `sh scripts/glon-config.sh check --config FILE` | validates a selection (no compiler needed) |
| `make CONFIG=FILE config-build` | builds the target's goal (`glon` or a WASM module) from the selection (C3) |
| `make CONFIG=FILE config-check` | builds `tests/config/budget_probe.c` with the selection's memory profile, loads its library chain and writes `build/config/<hash>/budget.txt`: free code cells, loader, globals, symbols and sites. A library cost or runtime size that differs from the catalogue is an error; tight code and capacities over 90% used are warnings (C4). |
| `make config-test` | validator and catalogue tests |
| `make config-costs-test` | re-measures the runtime size and every library's `COST_CODE` in constrained, desktop-4m, large and server-https |
| `make config-parity-test` | configuration-file builds are byte-identical to direct builds (slow) |

During development these run on one Ubuntu runner
(`.github/workflows/gpk-2-linux.yml`, `scripts/ci/gpk2-linux.sh`). The
five-platform matrix is for integration only.

**The menu (`make menuconfig`, `scripts/glon-menuconfig.sh`).** It
follows `docs/design/GPK-2-C6-USABILITY.md`.

Main menu: a back title (file, target, profile, status, free code), a
sentence saying what is being built, a code-space bar with its meaning, and
the problems with their fixes. It has these items:
- *Start from a ready-made configuration*: presets.
- *What to build*.
- *Memory size and limits*: each profile's size, code space and task
  slots, and whether the current selection fits in it.
- *Built-in host features* and *Extra Glon libraries*: checklists with
  one-line help per item, plus fuller help (`?` in the plain menu, the
  item-help line and Help button in dialog, the Help screen everywhere).
- *Code space in detail*.
- *Review configuration*: what the binary will contain, and its known
  limitations.
- *Advanced*: compiler flags, dependencies, pinned tree, platform, and the
  validator's raw output.
- *Help*, *Save* and *Quit*.

Presets are `presets/*.config`: validated, buildable selections in the
format above, grouped Minimal, Standard, Services, Worlds and WASM. Intent
and Games are listed as *needs integration* and are explanation only
(`help/preset-*.txt`). All explanatory text is in `help/` (see
`help/README.txt`). The HTTPS warning (`help/warning-https.txt`) is shown
on every preset with `http` and on Review.

The menu holds no rules: every verdict and figure comes from
`glon-config.sh check --format=kv`. It never changes a selection by itself,
and memory stays a separate choice after a preset. Verdict-only results
are cached sequentially in `build/menuconfig/cache/`, keyed by the
selection, the mode, the OS, the catalogue, the profiles and the validator.
Host-probing checks, and any selection with DEPS, are kept for the session
only.

It uses whiptail, or dialog, on a terminal, and otherwise a plain numbered
menu (`MENUCONFIG_UI=plain`, also for SSH and scripts). It writes only the
selection file, keeping DEPS and PLATFORM; comments in a loaded file are not
kept. A Glon View (Intent) front end, and Intent as a host feature, are
deferred to C7.

**Reproducibility and the CivetWeb build date.** The vendored
`third_party/civetweb/civetweb.c` (unmodified) puts `__DATE__` in its
system-info "build" string unless `BUILD_DATE` is defined, so a glon with the
`http` capability used to have different bytes on each UTC day. The Makefile
now passes `-DBUILD_DATE` = the source commit's committer date in UTC, in
`__DATE__`'s own `Mmm dd yyyy` form, to every CivetWeb compile (direct
`make glon MODULES=...http...` and `make CONFIG=...` alike). The intended
binary change is limited to that stamp: a build without `http` (the default
`make glon`) is byte-unchanged, and an `http` build is identical to the old
one compiled on the commit's UTC date. No Glon word reads the stamp.
`make config-date-test` checks it (see `tests/config/date_test.sh`).

**Manifest limitations (C5).** In quick-suite CI runs, the WASM manifests
record the budget as "not measured" and the WASM validation as "not run".
The application libraries (`json`, `web`) count in the budget but are not
hashed outputs, because `glon` does not stage them. `.glon-config` does not
carry the configuration hash. Reproducibility is qualified only on Ubuntu
24.04 (gcc 13.3, emcc 6.0.9).
