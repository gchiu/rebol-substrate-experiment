# Glon v0.2.0-rc.1: release notes (DRAFT, not tagged)

RC1 excludes the W5.10 Worlds work and the issue #10 unbound-word change
(owner decision, 2026-12-05).

**Status:** release-candidate preparation. Nothing is tagged or published.
Verification on the candidate commit is still to run; see "Verification"
below. This is a pre-release of an experimental runtime: interfaces may
change, and the HTTPS server must never be exposed to the internet.

## What is new since v0.1.0-alpha.2 (Developer Preview 1)

**Configurable builds (GPK-2).** Choose what goes into your `glon`:
- `make menuconfig` opens an installer-style menu. You choose a
  distribution, read its page, then build.
- `make menuconfig DIST=standard BUILD=1` does the same in one command.
- The menu has a Custom build mode for full control: memory profile,
  built-in features and extra libraries.
- Selections are plain `glon.config` files (`KEY=VALUE`), checked by
  `scripts/glon-config.sh` before anything is built. The checker reports
  missing tools, conflicting features, memory budgets, and whether the
  combination was tested.
- `make CONFIG=FILE config-check config-build` builds a selection and
  measures its memory budget.
- Each build writes a reproducible manifest in `build/config/<hash>/`.
- On Linux, a CONFIG build gives a binary byte-identical to the equivalent
  direct `make glon MODULES=…` build.
- On macOS and Windows, only configuration parity is guaranteed: the same
  compile command and the same manifest. The binary bytes may differ,
  because those toolchains are not byte-deterministic (`config/README.md`).
- Existing `make glon` defaults are unchanged.

**Distributions:**

| Distribution | Contents |
|---|---|
| Minimal Glon | the language, 64K reference memory |
| **Glon Standard** (new contents) | the `general` memory profile (about 11 MB); `file` and `loop`; the Standard libraries: case, block, list, strings-text, numbers, block PARSE, JSON, atomic file writes |
| Glon Services | files plus the HTTPS server, with server memory |
| Glon Worlds | development runtime |
| Glon WASM | four browser modules: standalone, shop, live, kaka |
| Glon Intent, Glon Games | described, not yet buildable |

**New in the library and feature catalogue:**
- the `general` memory profile (provisional);
- `loop`: constant-depth loops (provisional);
- the Standard library set;
- block PARSE;
- string PARSE (**experimental**);
- `net`, an HTTPS client: **GET only, provisional, Linux only**, through the
  system libcurl.
  - Certificate and hostname verification are always on.
  - Plain http is allowed only to loopback.
  - Deadlines, caps and redirects are bounded.
  - Grants are given with `--allow-net` and `--net-allow-host`.
  - HTTPS bodies that end only at connection close are refused.

**Reproducibility:** CivetWeb's build-date stamp is pinned to the source
commit's date.

## Capability status

| Status | Capabilities |
|---|---|
| Supported | core / Minimal (64K); file; HTTPS server (local use only); cooperative tasks; WASM standalone, shop, live and kaka; memory profiles constrained, constrained-notask, large and server |
| Provisional | `loop`; the `general` profile and Glon Standard; `net` HTTPS GET (Linux only); memory profiles server-https, desktop-256k, desktop-1m and desktop-4m; Glon Worlds |
| Experimental | string PARSE |
| Not available | `net` on Windows, macOS or WASM; POST, PUT and `net/download`; features inside WASM builds; Glon Intent and Glon Games; a graphical installer |

## Platform coverage

| Platform | Status at this draft |
|---|---|
| Linux x86_64 | GPK-2 fully verified on the GitHub Ubuntu 24.04 runner at e839e6ed (run 47403220904): GPK-2 suite 18/18, HTTPS client 101/101 |
| Linux aarch64, Windows x86_64 (MSYS2/MinGW), macOS arm64, macOS x86_64 | Native suite and packages last verified before GPK-2, at aaf2bf88. The RC1 candidate must pass the five-platform matrix and the GPK-2 checks before tagging. |
| WASM | the four modules are built and validated on the Linux runner |

## Known limitations
- A library prints `#[func]` when a program loads it, which is harmless.
- The HTTPS server is experimental and serialised; never expose it to the
  internet.
- `net`:
  - one outstanding request;
  - bodies limited by the profile's loader heap (128 KiB host cap by
    default);
  - its host allowlist matches names, not resolved addresses.
- Integers are about ±2^59 natively and about ±2^27 in WASM.
- Licence: Apache 2.0 for the original Glon source (`LICENSE`, `NOTICE`),
  subject to final provenance verification. The AI-generated Kaka demo
  images are excluded (see `release/LICENSING.md`).

## Verification (to complete on the candidate commit before tagging)
- Frozen S1 (`./check-frozen-s1.sh`).
- The GPK-2 Linux suite, full (18 steps), and the HTTPS client job.
- The five-platform native matrix: native suite, package smoke tests and
  the GPK-2 checks on Windows and macOS.
- WASM validation of the four modules.
- A fresh-clone walkthrough of `docs/GETTING-STARTED.md`.
