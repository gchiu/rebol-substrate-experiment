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
| `targets/*.target` | what is built: the CLI or a WASM module | `NAME KIND TITLE MAKE_GOAL OUTPUTS PROFILES DEFAULT_PROFILE CAPABILITIES HOST_DEPS STATUS HELP` |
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
