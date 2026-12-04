# Glon v0.2.0-rc.1: release manifest (DRAFT)

- **Release identifier:** `v0.2.0-rc.1`; the version also appears in `VERSION`.
- **Status:** release candidate in preparation. It is **not tagged and not
  published**.
- **Source branch:** `release/v0.2.0`, an integration branch created from
  `design/gpk-2-build-config`.
- **Candidate commit:** to be recorded when the verification below passes.
- **Frozen S1:** `f90496c26dc45c7a387d8fc8639cd2781507d3d2` (unchanged;
  `./check-frozen-s1.sh`).
- **Previous release:** `v0.1.0-alpha.2` (see
  `release/history/v0.1.0-alpha.2-RELEASE-MANIFEST.md`).

## Contents

| Part | Notes |
|---|---|
| Native `glon` built from source | `make menuconfig`, or `make CONFIG=FILE config-build`; direct `make glon MODULES=… MEM_PROFILE=…` is unchanged |
| `glon-lib/` | Glon libraries, staged by a CONFIG build with their dependency closure |
| `config/` | the catalogue: options, libraries, profiles, targets, dependencies, presets, distributions, help |
| `docs/GETTING-STARTED.md` | the newcomer guide |
| `release/RELEASE-NOTES.md` | what changed, status, platforms, limitations |
| CI packages | the existing relocatable minimal and full packages (`scripts/ci/package-platform.sh`), versioned from `VERSION`; they do not yet contain the GPK-2 Standard configuration |

## Accepted evidence so far (Linux x86_64, GitHub Ubuntu 24.04)

| Item | Evidence |
|---|---|
| GPK-2 suite, full (18 steps) | run 47403220904, commit e839e6ed |
| HTTPS client `net` (101 checks) | run 47403220904, commit e839e6ed |
| Glon Standard = general + file loop + Standard libraries + json | validated in GPK-2 P1 (run 47236723164); preset changed for RC1 in 04f7650c |
| Five-platform native matrix | **pending** on the candidate commit; the last pass was at aaf2bf88, before GPK-2 |
| GPK-2 checks on Windows and macOS | **pending** |

## Measured sizes (Linux, -O2, general profile)

| Build | Code (.text) | File |
|---|---:|---:|
| file + loop | 109,097 | 166,152 |
| file + loop + net | 121,556 | 189,136 |

`net` links the system libcurl: 30 more shared libraries, 17,267 KiB
installed, none bundled. The default `make glon` does not link libcurl.
