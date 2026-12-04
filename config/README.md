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
| `libraries/*.library` | Glon libraries and their measured costs (after their own dependencies) | `NAME PATH COST_CODE COST_LOADER COST_GLOBALS COST_SYMBOLS COST_SITES REQUIRES_LIBS TITLE`, optional `STATUS=experimental` (the validator then warns, rule `experimental`) |
| `capacity.conf` | each profile's measured loader capacity and the runtime's base use (loader, globals, symbols, sites) | `CAP_LOADER_<profile> BASE_LOADER_<profile> BASE_GLOBALS BASE_SYMBOLS BASE_SITES` |
| `targets/*.target` | what is built: the CLI or a WASM module | `NAME KIND TITLE MAKE_GOAL OUTPUTS PROFILES DEFAULT_PROFILE CAPABILITIES HOST_DEPS EMSDK_VERSION STATUS HELP` |
| `deps/*.dep` | host build dependencies | `NAME TITLE CHECK VERSION DEBIAN_PKG MSYS2_PKG BREW_PKG VARS HELP` |
| `runtime.conf` | code-space constants (runtime size per map, reserve, warning level) | |
| `validated.list` | the combinations offered as SUPPORTED, each with its evidence (`COMBO=`), and the extra library sets validated with them (`LIBS=`) | |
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

**Resource estimates.**
- `check` estimates code, loader cells, globals, symbols and function
  sites for the selected profile:
  - from the profile's base use (`capacity.conf`);
  - plus each library of the chain once, with shared dependencies counted
    once.
- Going over any capacity is an error. It names the resource and the
  profiles where everything fits. Over 90% is a warning.
- These are **estimates** of the libraries alone. Loader and symbols are
  upper bounds, because libraries share some symbols. The program adds to
  them.
- `make CONFIG=FILE config-check` measures the build and remains the
  authority.
- A selection is SUPPORTED only if its combination is validated **and**
  its extra libraries were validated with it (`LIBS=`).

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

**The menu (`make menuconfig`, `scripts/glon-menuconfig.sh`).** It follows
`docs/design/GPK-2-C6-INSTALLER.md`: **Choose a distribution → read its page
→ Build**.

The distributions (`distributions/*.dist`, page texts in
`help/dist-*.txt`):
- Minimal Glon, Glon Standard, Glon Services, Glon Worlds and Glon WASM
  (one of four modules) are ready.
- Glon Worlds is a *development runtime*, not the complete W5.7 messaging
  application.
- Glon Intent and Glon Games are not yet integrated, and explanation only.

A page shows what the distribution is, its availability, its contents,
whether this computer can build it (or the fix), and the HTTPS warning when
it serves HTTPS. Its actions are **Build** and **Back**.

Build saves `glon.config` (asking before it replaces a different one) and
runs one serial `make CONFIG=glon.config config-check config-build`. It
logs to `build/menuconfig/logs/`, and reports BUILT only when make
succeeded, the budget check gave `RESULT=ok` and the manifest exists;
otherwise it reports BUILD FAILED, with the log.

Without screens, `make menuconfig DIST=standard [BUILD=1] [OVERWRITE=1]` or
`DIST=wasm MODULE=shop|live|kaka|standalone` does the same with the same
presets. Exit statuses (through make: "Error N"): 2 usage, 4 would overwrite a different file,
5 cannot be built here, 6 build failed.

**Custom build**, the last entry, is the full configurator (C6 usability
revision, `docs/design/GPK-2-C6-USABILITY.md`), with *Save and build now*
and *Back to the distributions*:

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

**What "reproducible" means per platform (RC1, decision F4).**

| Platform | Guarantee |
|---|---|
| **Linux** | Byte-identical builds: a direct `make glon MODULES=… MEM_PROFILE=…` and the equivalent `make CONFIG=…` build give the same bytes. `make config-parity-test` and the matrix's GPK-2 step check this. |
| **macOS and Windows** | **Configuration parity only.** The direct and CONFIG builds run the same compile command, and two builds of one selection record the same manifest (configuration hash, flags, library chain, library hashes, catalogue hash). The `glon` binary's own bytes may differ between builds, because these toolchains are not byte-deterministic (for example a link timestamp, or debug-map object paths). Binary reproducibility is **not** claimed there. |

A manifest's `record: "reproducible"` means a validated selection built
from a clean tree. On macOS and Windows it records configuration
reproducibility, not identical binary bytes.
