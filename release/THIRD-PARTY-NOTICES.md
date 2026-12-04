# Third-party notices: Glon v0.2.0-rc.1 (draft)

## CivetWeb 1.16 (compiled in with the `http` feature)

Vendored under `third_party/civetweb/`, unmodified, under the MIT licence.
- The licence text is in `third_party/civetweb/LICENSE.md`.
- Copyright and contributor credits are in
  `third_party/civetweb/CREDITS.md`.
- The vendored `md5.inl`, `sha1.inl` and `mod_zlib.inl` are part of
  CivetWeb's distribution and covered by its notices.

## OpenSSL 3 (linked with the `http` feature)

- **Linux:** links dynamically to the system OpenSSL 3; Linux packages do
  not redistribute it.
- **macOS:** CI packages bundle `libssl.3.dylib` and `libcrypto.3.dylib`
  from Homebrew `openssl@3`.
- **Windows:** HTTPS packages include the OpenSSL 3 DLLs.

OpenSSL is licensed under the Apache License 2.0; the text is in
`release/OPENSSL-APACHE-2.0.txt`.

## libcurl (linked only with the optional `net` feature; Linux only)

- A `glon` built with `net` links the **system's shared libcurl**
  dynamically. libcurl is not vendored, bundled or redistributed by Glon,
  and no Glon package includes `net`.
- libcurl is under the curl licence, an MIT/X-style licence
  (https://curl.se/docs/copyright.html).
- Through the distribution's libcurl package, it brings in further system
  libraries under their own licences: OpenSSL, GnuTLS, nettle, Kerberos,
  OpenLDAP, Cyrus SASL, libssh, librtmp, nghttp2, brotli, zstd, zlib,
  libidn2, libpsl and others.
- Anyone who redistributes a `net` build together with those libraries must
  follow their licences.

## MinGW-w64 runtime (Windows MSYS2 builds)

The licence text is in `ci/licenses/MINGW-W64-RUNTIME.txt`, which Windows
packages include.

## Microsoft C runtime (MSVC builds)

The `/MT` builds link the MSVC C runtime statically; no redistributable is
required.

## In the source tree, not in packages

- **KaTeX** (`experiments/glon-latex/web/katex/`): MIT, with its `LICENSE`
  and `VENDOR.md`. Experimental; not built into `glon`.
- **Kaka demo images** (`demos/kaka/assets/`): AI-generated images whose
  files carry C2PA content credentials. See `release/LICENSING.md` for the
  open question about them.

## Glon source

There is no root `LICENSE` file yet. The owner proposes Apache 2.0, subject
to the provenance audit in `release/LICENSING.md`. This notice grants no
rights beyond those the copyright holder grants.
