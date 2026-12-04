# Glon v0.2.0-rc.1 (release candidate, draft)

An experimental execution substrate for AI-generated applications. New in
0.2: configurable builds (`make menuconfig`); see `GETTING-STARTED.md` and
`RELEASE-NOTES.md`. This package is one of the relocatable CI packages
(minimal or full); to build Glon Standard or another distribution, use a
source checkout. The v0.1.0-alpha.2 text is kept in
`release/history/` of the source tree.

## What is here

- `glon` / `glon.exe` — native interpreter
- `glon-lib/` — loaded Glon vocabularies
- `examples/` — verified examples
- `modules/` — HTTP/web/JSON/file source vocabularies
- `AGENTS.md`, `AI-QUICKSTART.md`, `VOCABULARY.json` — AI-agent documentation
- `WINDOWS-QUICKSTART.md` — native Windows instructions
- `RELEASE-NOTES.md`, `GETTING-STARTED.md`, `RELEASE-MANIFEST.md`,
  `THIRD-PARTY-NOTICES.md`, `LICENSING.md`

## Linux quick start

```sh
./make-cert.sh
./run-hello.sh
# or:
./glon --http-cert server.pem examples/1-hello.glon
curl -k https://127.0.0.1:8443/
```

Packages: minimal, constrained HTTPS, and full (HTTPS + file + large profile +
membership). The full package is the only one with `run-membership.sh`.

## Windows quick start

```powershell
.\make-cert.ps1
.\glon.exe --http-cert .\server.pem .\examples\1-hello.glon
curl.exe -k https://127.0.0.1:8443/
```

See `WINDOWS-QUICKSTART.md`. The W5 Windows full package includes the native
Win32 file backend and G3A membership persistence. The published alpha.2
Windows packages predate W5 and contain only the HTTP-enabled configurations.

## Status

Alpha, experimental, pre-release. Do not expose the server directly to the
public internet. See the manifest for verified capabilities and limitations.
