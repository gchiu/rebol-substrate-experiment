# Glon Worlds architecture

Glon Worlds is an application on the Glon runtime. It is not a separate
runtime or framework.

## Layers

```text
browser UI / PWA
      |
Caddy or Glon HTTPS + static assets
      |
Glon application: examples/glon-worlds-g3b/server.glon
      |
Glon libraries: glon-lib (generated from tracked sources), modules/*.glon
      |
R0 evaluator / frozen S1 substrate
      |
C host modules: HTTP/CivetWeb, file, SQLite, security, tasks, media, preview
```

## Runtime

- **S1** is the frozen seven-operation substrate
  (`LIT DUP DROP @ ! 0BRANCH HOST`) and the 65,536-cell conformance map.
- **R0** is the REBOL-family evaluator above S1: words, blocks, closures,
  `func`, `return`, `judge`/`raise`, `do`, `reduce`, `values`.
- **Glon libraries** (`glon-lib`) are copied beside the executable at build
  time from tracked sources: `jupyter/prelude.glon`, `demo/shop/*.glon` and
  `modules/*.glon`.
- **Host modules** are opt-in C capabilities selected by `MODULES=`. The Worlds
  build uses `file,http,sqlite,sec,task,preview`, which also selects `loop`.

The frozen files are listed in `AGENTS.md` and protected by
`check-frozen-s1.sh`. Changing S1, the memory layout or a language semantic is
a separate architecture decision and is not part of application work.

## Application

`examples/glon-worlds-g3b/server.glon` is ordinary application logic:

- HTTPS routes for session, groups, messages, media, invitations, users and
  private messages;
- authentication with scrypt password verifiers and hashed session tokens;
- SQLite storage for users, groups, membership, invites, sessions, messages
  and media claims;
- a file-backed NDJSON compatibility store and the W5.7 SQLite message store;
- media uploads and links through host modules;
- M1 cooperative tasks for the HTTPS request pump;
- the W5.8 administration UI and W5.9 private conversations.

Private conversations are represented as reserved two-member groups with an
`@pm-<low-id>-<high-id>` slug. The ordinary message, reply and media routes
keep their membership checks; normal/admin group listings hide the reserved
groups. This is application-level privacy, not end-to-end encryption.

## Web assets

`examples/glon-worlds-g3b/web/` contains the dependency-free browser client:

- `index.html` — shell, group/message UI, Markdown renderer;
- `app-admin.js` — shared administration and private-message UI;
- `app.css` — dark responsive theme.

`index.html` is also copied into the PWA shell. Caddy serves `/`, `/index.html`,
`/app.css`, `/sw.js`, the manifest and icons directly; `/app-admin.js` and APIs
are proxied to Glon. The PWA service worker precaches only public static
assets, never API/media responses.

## Data and deployment boundary

- `--io-root DIR` owns `users.db`, `messages.ndjson` (legacy), `media/` and
  `web/`; the server refuses paths outside it.
- The source build has no production database or credentials.
- Deployment files (systemd, Caddy, certificates, live database, backups) are
  not part of this repository's tracked application source.

## Build and test

See `BUILD.md` and `TESTING.md`. The reproducible build is:

```sh
./scripts/worlds-build.sh
make w59-pm-test
```

The build creates `glon`, `glon-lib/`, the server-https profile and
`civetweb.o` from tracked source. No prebuilt runtime or WASM is required.
