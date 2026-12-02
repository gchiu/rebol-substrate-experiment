# GPK-2 C6 usability refinement (proposal, for review)

Status: **revision 2, approved (7a796596) and implemented** (menu, help, presets, cache; see section 0).
Nothing here is implemented; it is documentation only. It refines the C6 menu
(`make menuconfig`, `scripts/glon-menuconfig.sh`, verified in run
46817809874 on `892f0bcf`). It changes no build rule, no verdict and no file
format:
- the catalogue keeps its KEY=VALUE files;
- `glon.config` keeps its keys;
- the validator stays the only source of verdicts, fixes and code figures;
- manifests stay as C5.

No runtime, frozen-S1, Worlds or View change.

## 0. Review decisions applied (revision 2)

1. **Seven preset groups**, in this order: Minimal, Standard, Services,
   Worlds, WASM, Intent, Games (3.2).
2. **Worlds** is labelled "Worlds development base", not a complete W5.7
   server. **Services** describes only host capabilities available today
   (file, http); SQLite is not mentioned as available (3.2).
3. **Storage.** `config/presets/*.config` holds validated, buildable
   configurations only; `config/help/` holds all explanatory content.
   Intent and Games are informational until integrated (3.2, 5).
4. **Intent** is a native GUI host capability, not a memory profile. Its
   help records the platform and dependency constraints known today and
   does not make the desktop memory profiles a requirement (3.2.1).
5. **Checklists are kept** for host capabilities and Glon libraries, with
   optional contextual help; no page per selection (3.5, 3.6).
6. **The HTTPS public-exposure warning** from AGENTS.md is shown
   prominently in the presets that include `http` and on the Review screen,
   from a single help file (3.2, 3.9, 5).
7. **Profile-screen speed**: caching with correct invalidation first. The
   sweep stays sequential; no concurrent validator processes (4).
8. **Preserved:** separate memory selection, validated configurations,
   dependency diagnostics and build semantics (2).
9. **Documentation only for now**: no runtime, View, Worlds or frozen-S1
   change.

## 1. What is wrong today

1. **No explanation.** The screens name things (`constrained`, `file`,
   `strings-ext`, `CFLAGS`) but never say what they are. They do not say why
   one would choose them, or how a *capability* differs from a *library*.
2. **No starting point.** A new user must know which combinations are
   validated, and there is no way to tell an application that can be built
   now from one that still needs integration (Intent/View, Games).
3. **Raw budget.** "headroom: 1464 cells free of 20480 (reserved 512 +
   runtime 12945 + libraries 5559)" is accurate but has no interpretation.
4. **Advanced settings are mixed in.** CFLAGS, DEPS and PLATFORM sit beside
   the everyday choices.
5. **Wasted space.** The whiptail/dialog windows are mostly empty, and the
   description text is 3–4 lines.
6. **No summary of the binary.** Review prints the raw validator text, not
   what will be built.
7. **The profile screen is slow on WSL `/mnt/d`.** One `check` takes about
   0.85 s (it starts 47 `awk` processes over the 9p filesystem). The profile
   screen runs nine checks one after another (about 8 s), and every
   main-menu redisplay runs one more.

## 2. Principles kept from C6

- **The menu holds no rules.** Every verdict, fix and code figure still
  comes from `glon-config.sh check --format=kv`. Help text explains; it never
  decides.
- **Nothing changes silently.** Loading a preset replaces the selection
  only after the user chooses it, and confirms when there are unsaved edits.
  Unsupported choices stay as chosen and show their rule and fix.
- **The three interfaces stay equal.** whiptail, dialog and plain support
  the same screens. Anything one cannot do (for example, whiptail has no item
  help line) is done in a way all three support.

## 3. Proposed layout

### 3.1 Main menu (80 x 24 shown; the window grows with the terminal)

The **back title** (whiptail/dialog `--backtitle`; the first line in plain)
is a one-line status that is always visible:

```
 glon.config (modified) | native glon | server-https | VALID, SUPPORTED | code: 1,464 free
┌──────────────────────── Glon build configuration ─────────────────────────┐
│ You are building the glon command for Linux with file access, an HTTPS   │
│ server, cooperative tasks and loops, on the server-https memory profile.  │
│                                                                           │
│ Code space  [##########################........]  93% used, 1,464 free   │
│             Fits. Room remains for your program's own functions.          │
│ Problems    none                                                          │
│                                                                           │
│   start     Start from a ready-made configuration...                      │
│   target    What to build ................ native glon command            │
│   profile   Memory size and limits ....... server-https (application srv) │
│   caps      Built-in host features ....... file, http, task, loop         │
│   libs      Extra Glon libraries ......... json, web                      │
│   budget    Code space in detail...                                       │
│   review    Review configuration...                                       │
│   advanced  Advanced: compiler flags, dependencies, platform...           │
│   help      How this menu works                                           │
│   save      Save and exit                                                 │
│   quit      Exit without saving                                           │
│                       <Select>              <Back>                        │
└───────────────────────────────────────────────────────────────────────────┘
```

- The **opening sentence** is generated from the selection: the target's
  plain name, plus the capabilities' short names, plus the profile's label.
- **Problems** shows the validator's errors (`error`, then `fix:`) and
  warnings, up to the space available. A Review entry gives the full list.
- **Item labels use plain words** ("Built-in host features", "Extra Glon
  libraries", "Memory size and limits"). The catalogue term appears in each
  screen's help.

### 3.2 "Start from a ready-made configuration" (application presets)

Presets are grouped by **what you are building**. Each preset has one of
two states, and the menu never blurs them:

- **ready**: a validated, buildable configuration. Each is a file in
  `config/presets/`, and its check must be VALID, SUPPORTED (enforced by
  test). Choosing it fills in Target, Profile, Capabilities and Libraries,
  after a confirmation if there are unsaved edits. CFLAGS, DEPS and
  PLATFORM are kept unless the preset sets them.
- **informational** (shown as *needs integration*): an application that
  exists elsewhere (another branch or host) but cannot yet be built
  through this configuration system. Choosing it only shows its
  explanation from `config/help/`. It changes no selection and cannot be
  saved. It is never described as working until it has been integrated
  and verified.

**Memory stays independent.** A ready preset proposes the profile it was
validated with, and the user can change it afterwards on the Memory
screen. A preset is an application choice, never a memory size.

```
┌──────────────────── Start from a ready-made configuration ─────────────────┐
│ Choose what you want to build.  "ready" presets have been built and       │
│ tested; afterwards you can change anything, memory size included, and     │
│ the menu tells you when a change leaves the tested ground.  Presets       │
│ marked "needs integration" are explained here but cannot be built yet.    │
│                                                                           │
│   minimal    Minimal    command-line Glon, nothing extra          ready   │
│   standard   Standard   command line with files, HTTPS, tasks...  ready   │
│   services   Services   HTTPS web services...                     ready   │
│   worlds     Worlds     Worlds development base                   ready   │
│   wasm       WASM       browser modules...                        ready   │
│   intent     Intent     declarative native GUI        needs integration   │
│   games      Games      native games                  needs integration   │
│   help       About presets                                                │
└───────────────────────────────────────────────────────────────────────────┘
```

The entries marked "..." open a short sub-list:

| Group | Preset (file) | Selection (validated profile) | State | Evidence |
|---|---|---|---|---|
| Minimal | `minimal` | native-cli, constrained | ready | make test, smoke, conformance |
| Standard | `standard-files` | native-cli, constrained, file | ready | io-file tests |
| Standard | `standard` | native-cli, constrained, file http | ready | https-g3-test |
| Standard | `standard-tasks` | native-cli, server-https, task loop | ready | task-iter-cli-test |
| Standard | `standard-large` | native-cli, large (large data heap, JSON work) | ready | json tests |
| Services | `services-web` | native-cli, server, file http | ready | https-g3a-test |
| Services | `services-https-app` | native-cli, constrained-notask, file http (the G3 HTTPS application) | ready | https-g3-test |
| Worlds | `worlds-base` | native-cli, server-https, file http task loop; LIBRARIES json web; CFLAGS -O2 (the worlds-base sample) | ready | verify-base, tag glon-worlds-dev-base-1 |
| WASM | `wasm-standalone`, `wasm-shop`, `wasm-live`, `wasm-kaka` | the four WASM targets at their fixed 64K profiles | ready | wasm-validation.sh |
| Intent | (help only) | none until integrated (3.2.1) | needs integration | none on this branch |
| Games | (help only) | none until integrated | needs integration | none on this branch |

The `wasm-kaka` module (the Kaka game *as a web-page module*) is listed
under WASM only. Its presence does not make the Games group "ready".

**Preset descriptions** (the help shown in the sub-list and on loading):

> **Minimal**: the plain `glon` command with no host features, on the 64K
> reference memory map. It runs Glon programs and nothing else. This is the
> same as `make glon`.

> **Standard: files**: `glon` with file access (`file`): Glon programs can
> read and write files under a directory you allow
> (`--io-root DIR --allow-file-read/--allow-file-write`).

> **Standard: files and HTTPS**: `glon` with file access and the HTTPS
> server (`file`, `http`) on the 64K map.
> ⚠ *HTTPS: experimental; see the warning below.*

> **Standard: tasks and loops**: `glon` with cooperative tasks and
> constant-depth loops (`task`, `loop`). They need the server-https memory
> profile, the only one with enough code space for both.

> **Standard: large data**: `glon` with a large data heap (the `large`
> profile) for data-heavy work such as big JSON documents. No host features.

> **Services: web server**: `glon` with the HTTPS server and file access
> (`http`, `file`) on the `server` memory profile, as tested by the G3A
> server tests. These are the only host features available for services
> today.
> ⚠ *HTTPS: experimental; see the warning below.*

> **Services: HTTPS application (G3)**: the same features on the
> `constrained-notask` profile, whose larger program-loader area the G3
> HTTPS application needs.
> ⚠ *HTTPS: experimental; see the warning below.*

> **Worlds: Worlds development base**: the host features and libraries the
> Glon Worlds work is developed on (tag `glon-worlds-dev-base-1`): files,
> HTTPS, tasks and loops on server-https, with the JSON and web libraries,
> built with `-O2`. **It is a development base, not a complete Glon Worlds
> (W5.7) server.** Modules of the full server that are not yet integrated
> here are not included, and the menu does not offer them.
> ⚠ *HTTPS: experimental; see the warning below.*

> **WASM**: WebAssembly modules for a web page: standalone, shop,
> live-translate, and the Kaka game module. Each uses the fixed 64K memory
> map and needs Emscripten 6.0.9 to build.

**The HTTPS warning** is one text (`config/help/warning-https.txt`),
consistent with AGENTS.md. It is shown in full under every preset that
includes `http`, on the `http` help and on the Review screen:

> ⚠ **The HTTPS server is experimental. Do not expose it to the public
> internet.** Requests are handled one at a time (handlers are serialised),
> keep-alive connections can starve other clients, and authentication,
> authorisation, CSRF protection and production hardening are absent. Use
> it on your own machine or a trusted network; the tests use loopback port
> 8443 with a local self-signed certificate.

#### 3.2.1 The Intent preset (informational until C7)

**Intent is Glon's declarative native GUI, a host capability, not a
memory profile.** When it is integrated (GPK-2 C7, after the View branch
is reconciled) it becomes a host feature, like `http`: native GUI code
compiled into glon, with its own Glon libraries and host dependencies.
Memory stays a separate choice. Which profiles it fits in is decided by
the validator's measured rules (code budget, `PROFILE_REQUIRES`
predicates), not by naming a profile.

What this branch can state today (GPK-2 design inventory, 1.4–1.5):
- **Built by:** `view/Makefile` on the View branch, not by
  `make CONFIG=...`.
- **Dependencies:** SDL2, cairo, pango, libjpeg.
  - Linux: through pkg-config.
  - Windows: pinned MSYS2 packages.
  - macOS: not recorded in the inventory; to be confirmed at integration.
- **Libraries:** its own Glon libraries (`block.glon`, `list.glon`, ...).
- **Memory:** the View branch currently builds with the provisional
  desktop profiles. That is how it is built today, not a requirement of
  Intent; the integrated option will state its needs as measured rules.

Until C7:
- **Catalogue:** no `intent` option, preset file, dependency entry or
  validated combination is added; `CAPABILITIES=intent` stays an unknown
  name to the validator.
- **Menu:** the Intent entry is informational only
  (`config/help/preset-intent.txt`).
- **Code:** nothing in View, its runtime or its makefile is touched.

**Help page: Intent (needs integration).**
> **Intent** is Glon's declarative native GUI. A Glon program describes
> *what* a window should show and how it should respond, and the native
> host draws it.
>
> **Not yet buildable here.** Intent is developed on the Glon View branch,
> which builds it with its own makefile. It will appear in this menu as a
> built-in host feature once that branch has been reconciled with this one
> and its tests pass through `make CONFIG=...` (GPK-2 step C7). Until then
> this page only explains, and nothing is selected or saved.
>
> **What it will need** (as known today):
> - The SDL2, cairo, pango and libjpeg development files: on Linux through
>   pkg-config, on Windows as pinned MSYS2 packages. Support on other
>   platforms will be stated when it is verified.
> - A memory size, chosen separately like every other build. The menu will
>   check that your selection fits, the same way it does for every other
>   feature.

**Help page: Games (needs integration).**
> Glon's native games have their own host programs and branches, built on
> an earlier 64K layout. They cannot yet be built through this menu, and no
> game build is offered here until it has been integrated and verified. The
> Kaka game's **web-page module** is available now, under **WASM →
> wasm-kaka**.

**Help: about presets.**
> A preset is a starting point for a kind of application. **Ready**
> presets fill in a target, built-in features, libraries and memory size
> that were built and tested together. After loading one you can change
> anything, including the memory size; the status line tells you whether
> the result is still a tested combination. **Needs integration** entries
> describe applications that exist but cannot yet be built through this
> menu; choosing one only shows its explanation.

### 3.3 Target

```
┌─────────────────────────────── What to build ──────────────────────────────┐
│ The target is the program the build produces.                             │
│                                                                           │
│ * native-cli       the glon command for this computer (Linux, macOS,     │
│                    Windows): runs .glon programs, can have host features  │
│   wasm-standalone  a WebAssembly module for a web page (G1A host)         │
│   wasm-shop        the same module, placed for the shop demo              │
│   wasm-live        the live-translate WebAssembly module                  │
│   wasm-kaka        the Kaka game module (no tasks)                        │
│   help             What is a target?                                      │
└───────────────────────────────────────────────────────────────────────────┘
```

**Help: what is a target?**
> The target is what `make` builds. **native-cli** is the `glon` command you
> run in a terminal: it can include host features such as files and an
> HTTPS server, and can use any memory profile. The **WebAssembly** targets
> are modules that run inside a web browser. Each has a fixed memory size
> (the 64K reference map) and no host features, because the browser page
> provides everything outside Glon. A WebAssembly build needs Emscripten
> 6.0.9 (see Advanced → Dependencies).

### 3.4 Memory size and limits (profile)

Each line is computed once per screen visit (see section 4). Its columns
are: label, memory, code space, task slots, and how *your current
selection* fits.

```
┌──────────────────────────── Memory size and limits ────────────────────────┐
│ A memory profile fixes how big Glon's memory is and how much room there   │
│ is for compiled code, tasks and names.  Choose the smallest one that      │
│ fits what you build.  "Fits" is measured for your current choices.        │
│                                                                           │
│                          memory     code   tasks  your selection         │
│   default        (the target's default: constrained)                      │
│ * constrained    64K      16,384    3      fits, 2,194 free (tested)      │
│   constrained-notask 64K  16,384    0      fits, 2,194 free               │
│   large          1.3M     16,384    3      fits, 2,140 free (tested)      │
│   server         1.6M     17,408    3      fits, 3,164 free               │
│   server-https   auto     20,480    3      fits, 6,236 free               │
│   desktop-256k   256K     17,408    3      fits (provisional profile)     │
│   desktop-1m     1M       17,408    3      fits (provisional profile)     │
│   desktop-4m     4M       17,408    3      fits (provisional profile)     │
│   help           What do these numbers mean?                              │
└───────────────────────────────────────────────────────────────────────────┘
```

A refused profile reads, for example, `NO: needs 394 more code cells` or
`NO: has no task slots (task needs one)`. The wording comes from the
validator's rule and message.

**Help: memory profiles.**
> Glon runs inside a fixed block of memory measured in *cells*; a cell
> holds one value. A profile sets that block's size and how it is divided.
> - **Memory**: the whole block. *64K* is the reference size that every
>   Glon program must work in, including the browser.
> - **Code**: room for compiled code, shared by the libraries and your
>   program's functions.
> - **Tasks**: how many cooperative tasks can run at once (0 means the
>   `task` feature cannot be used).
>
> Larger profiles also allow more global names and symbols. Profiles marked
> *provisional* belong to the desktop (View) line and have not been
> validated for the CLI.
>
> - *constrained*: the default 64K reference map.
> - *constrained-notask*: the same, but gives the task area to the program
>   loader; the G3 HTTPS application needs it.
> - *large*: a big data heap for JSON-heavy work.
> - *server* / *server-https*: application servers. *server-https* has the
>   most code space, which tasks and Glon Worlds need.
>
> Choosing a profile never changes your other choices. If something does not
> fit, the main menu says what to change.

### 3.5 Built-in host features (capabilities): checklist with optional help

The multi-selection **checklist stays**. Help is available but never
required: the item lines and the description area carry enough to choose,
and fuller help is one step away.

```
┌──────────────────────────── Built-in host features ────────────────────────┐
│ Host features are C code compiled into the glon program; they give Glon   │
│ programs access to the outside world.  Space ticks, Enter confirms.       │
│                                                                           │
│  file  read and write files in a directory you allow                      │
│  http  HTTPS server; experimental, never expose it to the internet        │
│  task  cooperative tasks; needs a profile with task slots and code space  │
│  loop  loop/while, loop/repeat, loop/range; provisional                   │
│  More: "?" in the plain menu, Help in dialog, or main menu → Help.        │
│                                                                           │
│   [x] file  Read and write files (asynchronous)      +504 code  supported │
│   [x] http  HTTPS server (CivetWeb + OpenSSL 3)      +504 code  supported │
│   [ ] task  Cooperative tasks                       +2,780 code supported │
│   [ ] loop  Loops (loop/while, loop/repeat, range)    +778 code provisional│
│                         <Ok>               <Back>                         │
└───────────────────────────────────────────────────────────────────────────┘
```

The code cost is that of the libraries the feature loads. `strings-ext` is
shared, so file + http count it once; the main-menu total is the
validator's.

**Optional contextual help, by interface:**
- **dialog**: `--item-help` puts each item's one-line help on the bottom
  line as the cursor moves, and `--help-button` opens that item's full help
  and returns to the same checklist with the ticks kept.
- **whiptail**: it has no item help or help button. The description area
  above lists every item's one-line help, which the larger window makes
  room for. Full help is under **main menu → Help → Host features**.
- **plain**: the list prints each item's one-line help. At the prompt, `?`
  prints all of them in full, and `?http` prints one; the ticks are kept,
  and the prompt returns.

Full help for `http` (from `config/help/option-http.txt`):
> **HTTPS server (CivetWeb + OpenSSL 3)**, status: supported.
> Compiles a web server into glon. A Glon program receives each request and
> returns the response.
> - Loads the Glon libraries `strings-ext` and `http` (504 code cells).
> - Building it needs the OpenSSL 3 development files and POSIX threads.
> - Platforms: Linux, macOS, Windows.
> - Run with `--host-bridge native`: the source bridge stops the server on
>   a field longer than 511 bytes.
>
> ⚠ followed by the HTTPS warning (3.2), in full.

**Help: host features and libraries, the difference.**
> **Host features** (capabilities) are **C code compiled into the `glon`
> program**. They decide what the program *can* do: open files, accept
> HTTPS connections, run tasks. Adding one makes the program larger and may
> need software on your computer, such as OpenSSL, to build it. A feature
> also brings the Glon library that gives Glon programs words to use it.
>
> **Glon libraries** are **Glon source code** (`.glon` files) that the
> interpreter loads and compiles when a program runs. They add words, such
> as JSON parsing, written in Glon itself. They need nothing extra to
> build, but they use the profile's code space.
>
> Example: **http** (a feature) is the web server inside glon; **web** (a
> library) is a set of Glon helpers for forms and HTML that a web
> application may load.
>
> In this menu, **Built-in host features** chooses what is compiled into
> glon (the `MODULES=` of a direct build). **Extra Glon libraries** tells
> the code-space check which additional libraries your application will
> load; it does not change the binary.

### 3.6 Extra Glon libraries: checklist with optional help

The same checklist form and the same optional help as 3.5. Only libraries
that are neither core nor brought by a feature are listed (today `json`,
`web`, `strings-ext`).

```
│ Glon libraries are Glon code your program loads; ticking one only makes   │
│ the code-space check count it.  Nothing is added to the binary.           │
│                                                                           │
│   [x] json         JSON parse and render                 +1,214 code      │
│   [x] web          HTML escaping and form decoding         +0 code        │
│   [ ] strings-ext  More string words (s/at, s/slice ...)  +504 code       │
│                    (loaded already by file, http or task)                │
```

**Help: libraries.**
> A library listed here is one **your program loads** (for example with
> `do %json.glon`). Ticking it does not put it into the binary: it makes the
> code-space figure include it, so you learn *before* running whether it
> fits. The core libraries (prelude, binding, strings) are always loaded,
> and a host feature loads its own. A cost of 0 means the library's
> functions use the program-loader area rather than code space.

### 3.7 Code space in detail (on demand)

```
┌──────────────────────────────── Code space ────────────────────────────────┐
│ Glon compiles functions into a fixed code area.  The libraries take part  │
│ of it; the rest is for your program's own functions.                      │
│                                                                           │
│   Code area of server-https                         20,480 cells          │
│   - reserved (base 256 + data-stack reserve 256)       512                │
│   - Glon runtime (this memory map)                  12,945                │
│   - libraries                                        5,559                │
│       prelude 416  binding 67  strings 304  strings-ext 504              │
│       file 0  file-stream 0  http 0  task 2,276  loop 778               │
│       json 1,214  web 0                                                   │
│   = free for your program                            1,464  (7%)         │
│                                                                           │
│ What it means: the selection fits.  Below 256 free cells the check warns  │
│ that it is tight; below 0 the libraries would not load.  These are        │
│ catalogue figures; `make CONFIG=FILE config-check` measures the real      │
│ build, including globals, symbols, sites and loader space.               │
└───────────────────────────────────────────────────────────────────────────┘
```

The main-menu interpretation has three levels, using the validator's
thresholds (`TIGHT_CODE`):
- **fits**: room remains;
- **tight**: below 256 free, a warning;
- **does not fit**: over by N, an error.

The bar uses *used / (capacity − reserved)*. The figures come from the kv
fields added in `52e55100` (`CODE_CAP`, `CODE_RESERVED`, `CODE_RUNTIME`,
`CODE_LIBRARIES`, `CODE_FREE`), and the per-library split from
`LIB_CHAIN` and the catalogue costs.

### 3.8 Advanced

```
│   cflags     C compiler flags ............. (Makefile default)            │
│   deps       Dependencies on this computer ... all found                  │
│   tree       Pinned dependency tree (DEPS) ... none                       │
│   platform   Build for platform ............... this host (linux)         │
│   raw        Show the validator's full output                             │
│   help       About these settings                                         │
```

**Dependencies** shows every host dependency with *found: version* or
*problem + fix*, and the Emscripten pin for WASM targets, as C6 does.

**Help: Advanced.**
> - **C compiler flags (CFLAGS)**: options for the C compiler on a native
>   build. Leave empty for the project default
>   (`-std=c17 -fwrapv -Wall -Wextra -O0 -g`). For a faster binary, the Glon
>   Worlds development base preset uses `-std=c17 -fwrapv -O2 -g`. WebAssembly targets
>   ignore CFLAGS (their flags are fixed) and the check refuses them.
> - **Dependencies**: software your computer needs in order to build: a C
>   compiler, make, and for some features OpenSSL 3 or Emscripten. Missing
>   ones are listed with the command that installs them.
> - **Pinned dependency tree (DEPS)**: a directory of exact
>   dependency versions (with a MANIFEST) for reproducible server builds.
>   Most users leave it empty.
> - **Platform**: which operating system the configuration is meant for.
>   Empty means this computer. It affects which features are allowed.

### 3.9 Review configuration

```
┌──────────────────────────── Review configuration ──────────────────────────┐
│ STATUS: VALID, SUPPORTED: tested as "verify-base, tag glon-worlds-dev-   │
│ base-1".                                                                  │
│                                                                           │
│ The build produces                                                        │
│   glon            the Glon command for linux (native-cli)                │
│   glon-lib/       the Glon libraries it loads at start                   │
│                                                                           │
│ Memory profile  server-https: code 20,480 cells, 3 task slots,           │
│                 512 globals, 2,048 symbols                                │
│ Compiled in     file    read and write files                             │
│                 http    HTTPS server (CivetWeb + OpenSSL 3.0.13)         │
│                 task    cooperative tasks                                 │
│                 loop    loops (provisional)                               │
│ Loaded at start prelude binding strings strings-ext file file-stream     │
│                 http task loop                                            │
│ Your program    json web (counted in code space; you load them)          │
│ Code space      1,464 cells free of 20,480 (fits)                        │
│ Compiler        cc 13.3.0, CFLAGS -std=c17 -fwrapv -O2 -g                 │
│                                                                           │
│ ⚠ THE HTTPS SERVER IS EXPERIMENTAL.  DO NOT EXPOSE IT TO THE PUBLIC      │
│   INTERNET.  Handlers are serialised, keep-alive connections can starve  │
│   other clients, and authentication, authorisation, CSRF protection and  │
│   production hardening are absent.  Use loopback or a trusted network.   │
│                                                                           │
│ Known limitations                                                         │
│ - http: run with --host-bridge native (the source bridge stops on a      │
│   field over 511 bytes).                                                  │
│ - loop: provisional (TASK-ITER-1).                                        │
│ - file: run with --io-root DIR and --allow-file-read/--allow-file-write. │
│ - This is the Worlds development base, not a complete W5.7 server.       │
│                                                                           │
│ Next   make CONFIG=glon.config config-check config-build                  │
│        (the build writes build/config/<hash>/manifest.glon)              │
└───────────────────────────────────────────────────────────────────────────┘
```

This is a scrolling text box (whiptail `--scrolltext`, dialog `--textbox`,
plain: printed). An unvalidated or invalid selection shows that status,
then the errors and fixes, ahead of everything else.

- **The HTTPS warning** appears directly under the status whenever `http`
  is selected, as the first thing after any errors. It is the same text as
  in the presets (`config/help/warning-https.txt`).
- **Known limitations** come from the `Limitations:` section of each
  selected item's help file, plus the preset's own note (here, Worlds).

### 3.10 How this menu works (help)

> Move with the arrow keys and press Enter to choose; Tab moves to the
> buttons, and Esc or *Back* returns. In the plain menu, type a number or a
> name. Nothing is built here: the menu writes your choices to
> `glon.config`, and `make CONFIG=glon.config config-build` builds them. The
> menu never changes a choice by itself. If something cannot work, the main
> menu shows the problem and how to fix it, and you decide. *Start from a
> ready-made configuration* is the easiest way to begin.

## 4. The profile screen's speed: caching first, sequential

Measured on WSL `/mnt/d`: one `check` takes about 0.85 s, 47 `awk`
processes, mostly filesystem latency. On the runner's ext4 it is about
0.1 s. The profile screen runs nine checks one after another (about 8 s),
and the main menu runs one per redisplay.

**This pass: a result cache with exact invalidation.** The checks stay
sequential, so at most one validator process runs at any time, as today,
and resource use stays predictable on the ProBook.

- **What is cached:** the validator's kv output, byte for byte, so every
  verdict shown is still the validator's. The cache is
  `build/menuconfig/cache/<key>.kv`; an entry is about 1 KB, so a long
  session uses well under 1 MB.
- **The key** is the sha256 of every input to the verdict:
  1. the exact selection text passed to `check` (with the profile override
     for the sweep);
  2. the check mode (`--no-host-checks` or not);
  3. the catalogue: config/options, libraries, targets, deps, runtime.conf,
     validated.list and profiles/*.profile (the same set as
     `CATALOGUE_SHA256`);
  4. `scripts/glon-config.sh` itself.

  Any edit to any of these gives a new key, so a stale result is never
  shown.
- **Host-dependent results are not kept across sessions.** A check with host
  probes also depends on the machine (installed packages, `PATH`, `EMCC`,
  `OPENSSL_CFLAGS`, `CC`). Such results are cached for the running menu
  session only, and are refreshed on entering Dependencies or Review, or
  when `PATH`, `CC`, `EMCC` or `OPENSSL_*` differ. The profile sweep and the
  verdict-only checks run without host probes (as in C6) and are cached
  across sessions.
- **Effect:** returning to the main menu, re-entering the profile screen,
  and stepping back to an earlier selection become instant. The first
  sweep for a new selection still takes about 8 s on `/mnt/d` (about 1 s on
  ext4). During it, whiptail and dialog show a `--gauge` progress bar
  ("checking profile 4 of 9"), and the plain menu prints the same lines,
  so the menu never looks hung.
- **Capacities appear without a check.** The memory, code and task columns
  come straight from the profile files.

**Deferred, each a separate decision:**
- running profile checks concurrently (not now, per review);
- a validator that reads the whole catalogue in one `awk` pass. That is a
  performance-only refactor, to be proven by the unchanged verdict table
  and parity.

## 5. Where presets and help live

- **`config/presets/*.config`**: validated, buildable configurations only.
  - They are selection files in the existing format, with the same keys
    as `glon.config`.
  - They also carry `# title:`, `# group:`, `# order:` and `# help:`
    comment lines, which the validator ignores.
  - Each is therefore a working `glon.config`, for example:
    `make CONFIG=config/presets/services-web.config config-build`.
  - A test requires every preset to check VALID, SUPPORTED.
- **`config/help/`**: all explanatory content, as plain-text files the
  validator never reads:
  - `target-*.txt`, `profile-*.txt`, `option-*.txt`, `library-*.txt` and
    `dep-*.txt`, one per catalogue entry;
  - `topic-*.txt` (features vs libraries, code space, memory, presets,
    using the menu);
  - `warning-https.txt`, the single source of the HTTPS warning;
  - `preset-intent.txt` and `preset-games.txt`, the informational entries.
    Their first line, `state: needs integration`, is what the menu uses to
    list them; they have no `.config`, so they cannot be loaded, saved or
    built.
- **Item help files** have two parts: the text, then an optional
  `Limitations:` section, which the Review screen collects. The first line
  of the text is the one-line help used in checklists.
- **The catalogue is unchanged.** Its KEY=VALUE files keep their keys,
  including their short `TITLE`/`HELP`. Help never decides anything.
- **A lint test** requires a help file for every target, profile, option,
  library and dependency, so new catalogue entries cannot lack help.

## 6. Tests (all on the Linux runner)

- **Existing:** the menu tests are updated for the new item names; plain
  sessions still accept tags, and old tags remain as aliases where
  practical.
- **Presets:**
  - every file in `config/presets/` checks VALID, SUPPORTED, and loading
    one through the menu and saving gives exactly its keys;
  - after a preset is loaded, the memory profile can be changed alone;
  - choosing Intent or Games shows its help, leaves the selection
    byte-identical, and offers no load or save;
  - no preset file, option, dependency or validated combination mentions
    `intent`, and no preset offers SQLite;
  - the Worlds preset's title is exactly "Worlds development base".
- **HTTPS warning:** with `http` selected, the warning file's text appears
  in that preset's description, in the `http` help and on the Review
  screen; without `http`, it does not appear on Review.
- **Checklists:** both remain multi-selection in whiptail, dialog and
  plain. dialog `--help-button` and plain `?` help return to the checklist
  with the ticks unchanged.
- **Help coverage:** every catalogue entry has a help file, and every help
  screen opens in plain, stub-whiptail and stub-dialog.
- **Budget screen:** the figures equal the validator's kv, and the
  per-library split adds up.
- **Review:** it lists the compiled-in features, the libraries and the
  limitations of the selection, and an invalid selection shows its errors
  first.
- **Cache:**
  - a cached and an uncached session give identical screens;
  - editing any catalogue file, a profile or `glon-config.sh` gives new
    keys, so nothing stale is shown;
  - host-probing results are not reused across sessions, and are re-probed
    when `PATH` changes (for example after hiding `emcc`);
  - the sweep's verdicts equal those of nine separate checks;
  - at most one validator process runs at a time.
- **Real whiptail and dialog** (pty): open help, load a preset, save.
- **Unchanged:** the saved file builds with config-check and config-build;
  parity, manifests, WASM validation and frozen S1 are unchanged.

## 7. Suggested commits (after this revision is accepted)

1. `config/help/`: item, topic, warning and informational texts, and the
   help-coverage lint (docs only).
2. `config/presets/`: the ready presets and the preset test.
3. The menu: layout, presets, checklists with optional help, the code-space
   screen, Advanced, and Review with the HTTPS warning.
4. The result cache with its invalidation tests.

Each is verified on the GPK-2 Linux runner; nothing heavy runs locally.

## 8. Open points

None blocking. For confirmation during implementation review:
- the exact one-line help wording per item, drafted in `config/help/`;
- whether the Standard group should also list `loop` alone on the 64K map
  (validated, `loop.config`). It is left out above to keep the list short.
