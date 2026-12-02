# Releasing Glon Worlds source

This procedure publishes source, not a deployed application. Do not include
production data, credentials, certificates, databases, media or build products.

## 1. Freeze the source commit

```sh
git status --short
git rev-parse HEAD
./check-frozen-s1.sh
```

The working tree must be clean and frozen S1 must match
`f90496c26dc45c7a387d8fc8639cd2781507d3d2`.

Record the commit hash in the release report. The W5.10 verified baseline must
be a commit whose tests pass from a fresh clone.

## 2. Verify from a clean clone

Use a new directory, not any existing worktree:

```sh
git clone --branch development/glon-worlds-k2-integration \
    https://github.com/gchiu/rebol-substrate-experiment.git glon-worlds-release
cd glon-worlds-release
./scripts/worlds-build.sh
./scripts/worlds-test.sh
```

The second run of the procedure must follow `BUILD.md` and `TESTING.md`
without copying files or binaries from another checkout. Record the commands,
commit hash and test counts.

The tracked CI workflow `.github/workflows/glon-worlds.yml` performs the same
build and full test sequence from a fresh checkout.

## 3. Audit publication contents

Before any push or publication:

```sh
git status --short
git ls-files | wc -l
git grep -nE 'BEGIN (RSA|OPENSSH|EC) PRIVATE KEY|ghp_|xox[baprs]-|api[_-]?key[[:space:]]*=' || true
```

Ensure:

- no `.env`, private key, certificate, `users.db`, `messages.ndjson`, media,
  build output, `.glon-config`, `glon`, `glon-lib/`, `build/` or `.glon-tmp`
  is tracked;
- no production hostnames, account names, passwords or absolute developer
  paths are required by build/test documents;
- test passwords and self-signed certificates are clearly test-only;
- `tests/support/glon-worlds-w5.7.3/` is included so tests do not need the
  historical K3 worktree.

## 4. Build artifacts

A source release consists of tracked source only:

- `glon` runtime C sources, headers and Makefile/profiles;
- `glon-lib` inputs under `jupyter/`, `demo/shop/` and `modules/`;
- `examples/glon-worlds-g3b/` server and web assets;
- `modules/`, tests, support fixtures and documentation;
- third-party CivetWeb source and licenses.

Do not publish `glon`, `glon-lib/`, `build/`, `.glon-config`,
`third_party/civetweb/civetweb.o`, generated certificates, databases or media.

## 5. Release notes

State:

- source commit and branch;
- clean-build environment and dependency versions;
- exact build/test commands and results;
- known limitations (Linux x86_64 only, application-level PM privacy,
  test-only passwords, no browser visual verification);
- that no production deployment, database migration or live backup change is
  part of the source release.

## 6. Approval gate

Pushing a branch, publishing a release, tagging, deployment and live-database
migration are separate approved actions. A local clean build and test pass do
not authorise publication.
