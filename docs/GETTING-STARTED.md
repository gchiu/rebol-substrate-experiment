# Getting started with Glon (v0.2.0-rc.1)

This page takes you from a fresh checkout to a running Glon program: choose
a distribution, build it, then run a program. It assumes no knowledge of
Glon's build system (GPK-2).

## 1. What you need

| To build | Linux (Debian/Ubuntu) | macOS | Windows |
|---|---|---|---|
| any native distribution | `gcc` (or `cc`), `make`, `git` | Xcode command-line tools | MSYS2 UCRT64: `mingw-w64-ucrt-x86_64-gcc`, `make` |
| Glon Services (HTTPS server) | `libssl-dev` (OpenSSL 3) | `brew install openssl@3` | `mingw-w64-ucrt-x86_64-openssl` |
| Glon WASM | Emscripten 6.0.9 | Emscripten 6.0.9 | Emscripten 6.0.9 |
| the optional HTTPS client (`net`) | `libcurl4-openssl-dev` | not available | not available |

The menu checks these for you. If something is missing, it names the
package to install.

## 2. Choose a distribution

From the top of the checkout, run:

```sh
make menuconfig
```

The menu uses `whiptail` or `dialog` when they are installed, and a plain
numbered menu otherwise. You can force the plain menu with
`MENUCONFIG_UI=plain`, which is useful over SSH. Choose a distribution,
read its page, then choose **Build**.

| Distribution | What it is | Status |
|---|---|---|
| **Minimal Glon** | the language on its own, 64K reference memory | ready |
| **Glon Standard** | everyday command-line Glon: files, loops, the Standard libraries (text, lists, blocks, numbers, block PARSE, JSON, atomic file writes), general memory (about 11 MB) | ready (the general profile is provisional) |
| **Glon Services** | files and an HTTPS **server**, with server memory. Experimental: never expose it to the internet. | ready |
| **Glon Worlds** | a development runtime (files, HTTPS server, tasks, loops, JSON, web helpers) | development |
| **Glon WASM** | one WebAssembly module for a browser | ready |
| Glon Intent, Glon Games | explanation only | not yet integrated |
| **Custom build** | the full configurator: memory profile, built-in features, extra libraries | — |

Without the menu screens, the same choices can be made in one command:

```sh
make menuconfig DIST=standard BUILD=1     # choose, save glon.config, build
make menuconfig DIST=wasm MODULE=shop BUILD=1
```

What the menu does:
- It saves your choice in `glon.config`, and asks before replacing a
  different one.
- It builds with `make CONFIG=glon.config config-check config-build`.
- It reports **BUILT** only when the build succeeded, the memory budget
  check passed and the build manifest was written.

To build the same selection again later, without the menu:

```sh
make CONFIG=glon.config config-check config-build
```

## 3. Run a program

A successful Standard build ends like this:

```
Glon Standard: BUILT.
  glon             …/glon   (with its libraries in …/glon-lib/)
  manifest         …/build/config/<hash>/manifest.glon   (record: reproducible)
  run it           …/glon your-program.glon --io-root DIR --allow-file-read --allow-file-write
```

`record: reproducible` means a tested selection built from an unmodified
checkout. On Linux, rebuilding it gives the same bytes. On macOS and
Windows it gives the same build configuration, though not necessarily
byte-identical binaries.

**Hello.** Write this one line into `hello.glon`:

```glon
s/print "Hello from Glon Standard"
```

Then run it:

```sh
./glon hello.glon
```

**Using the Standard libraries.**
- The libraries are staged in `glon-lib/`.
- A program names the libraries it uses, in dependency order, before its
  own file.
- Each library may print `#[func]` when it loads. That is expected and
  harmless.

Put this in `words.glon`:

```glon
;; split a line into words, count them and join them again in upper case
words: s/split "alpha beta gamma" 32
s/print s/+ "words: " s/from-int list/length words
s/print s/upper s/join words ", "
```

Run it, listing the libraries it uses first:

```sh
./glon glon-lib/strings-ext.glon glon-lib/case.glon glon-lib/block.glon \
       glon-lib/list.glon glon-lib/strings-text.glon words.glon
```

It prints:

```
words: 3
ALPHA, BETA, GAMMA
```

**Files need a grant.**
- A program can reach only the directory named by `--io-root`, and only
  with the access you allow (`--allow-file-read`, `--allow-file-write`).
- Without a grant, the request fails with `io permission`.
- File access is asynchronous: you pass a success function and a failure
  function.

Put this in `info.glon`:

```glon
file/read "info.json"
    func [text] [ s/print json/object-get json/decode text "name" ]
    func [e] [ raise e ]
```

Then create the data file and run the program:

```sh
mkdir -p data && printf '{ "name": "glon" }\n' > data/info.json
./glon --io-root data --allow-file-read glon-lib/json.glon info.glon
# prints: glon
```

A larger example is in `examples/standard/`. It reads a CSV file and
writes a JSON report atomically. Its first lines show the full command.

## 4. Where to go next

- **The language:**
  - `docs/language/primer.md` and `docs/language/spec.md`;
  - `GLON-ALPHA-LAWS.md`, the frozen rules.
- **Libraries:**
  - each library's help text is in `config/help/library-*.txt`, also
    shown by the menu;
  - its source is in `glon-lib/`.
- **Build reference:** `config/README.md`, which covers the selection
  file format, the validator, memory profiles, manifests and
  reproducibility.
- **Optional features in Custom build:**
  - **HTTPS client** (`net`, HTTPS GET only): provisional, Linux only, needs
    libcurl. See `docs/design/GPK-2-HC2-HTTPS-CLIENT.md`.
  - **String PARSE** (`string-parse`): experimental; its interface may
    change.
- **What is tested on which platform:** see `release/RELEASE-NOTES.md`.
