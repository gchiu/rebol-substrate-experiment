# GLON-FIREBIRD-CRYPTO-01 — SRP256 and ChaCha wire primitives

Status: design recorded before implementation. Branch `firebird-crypto-01`
from TCP-03 `b9c7adc`. No Firebird packet construction in C, no protocol state
in C, no Firebird driver yet.

## 1. Sources

Official Firebird (master, inspected 2026-12-12):

- `src/auth/SecureRemotePassword/srp.cpp` / `srp.h` — N, g, k, x, u, K, M1.
- `src/auth/SecureRemotePassword/client/SrpClient.cpp` — client sequence,
  auth-data framing, session key handoff.
- `src/auth/SecureRemotePassword/server/SrpServer.cpp` — server verification.
- `src/plugins/crypt/chacha/ChaCha.cpp` — `ChaCha` and `ChaCha64`.
- `src/plugins/crypt/arc4/Arc4.cpp` — legacy, deliberately not implemented.
- `src/remote/remote.cpp`, `src/remote/server/server.cpp` — IV/specific-data
  handoff and op_crypt ordering.

Independent references used only for cross-checking:

- `nakagami/firebirdsql` `srp.go` (MIT).
- `hgourvest/node-firebird` `src/srp.ts`, `src/wire/socket.ts` (MIT).
- RFC 8439 (ChaCha20 test vector).

No source is copied into the repository.

## 2. Firebird SRP256 is not RFC 5054 SRP-6a verbatim

Firebird uses its own 1024-bit group and a mixed hash construction. The client
must reproduce it exactly:

```
N = E67D2E99...7BD57B29E7        (1024-bit, 128 bytes)
g = 2
k = H1(N_bytes || zero_pad(128 - 1) || 02)
  = 1277432915985975349439481660349303019122249719989
u = H1(min(A) || min(B))
x = H1(salt_ascii || H1(UPPER(user) || ":" || password))
S = (B - k*g^x mod N) ^ ((a + u*x) mod N) mod N
K = H1(min(S))                    (20 raw bytes)
M1 = H256(min(H1(N)^H1(g) mod N) || min(H1(UPPER(user))) ||
          salt_ascii || min(A) || min(B) || K)
```

- `H1` is SHA-1, `H256` is SHA-256.
- `min(x)` is the minimal big-endian magnitude; Firebird strips a leading zero
  (`processStrippedInt`). Padding with 128 bytes is **wrong** for `u`, `x`, `K`
  and M1's A/B.
- `k` uses the padded form (N bytes + 127 zero bytes + `02`); it equals the
  published constant above.
- `H1(N)^H1(g)` in Firebird's code is `modPow(H1(N), H1(g), N)`, not XOR.
  Reproduce that, despite the comment saying XOR.
- `H1(user)` is SHA-1 even for Srp256; only the final M1 digest is SHA-256.
- The exponent `a + u*x` is reduced modulo N, deviating from the RFC. Reproduce.
- `a` is 128 random bytes reduced modulo N; A must be > 1.
- The login follows Firebird's `dpbItemUpper`: it is uppercased only when
  every character is ASCII `[A-Za-z0-9_$]` and it does **not** start with a
  digit; otherwise the name is hashed verbatim. Quoted names are unquoted before this layer. The password is raw
  bytes, never case-folded.
- Salt on the wire is an **ASCII hex string**, not raw salt bytes; it is hashed
  as that text. B is an ASCII hex string.
- Firebird's server verifies M1 and returns `AUTH_SUCCESS`; `SrpServer` does
  not send a separate M2 proof. There is no M2 to verify in this protocol.
- M1 is sent as hex text with no mandatory leading zeros.

## 3. Wire encryption

Firebird's `ChaCha`/`ChaCha64` plugin:

- symmetric key = `SHA256(session_key_bytes)`; the SRP key `K` is 20 bytes.
- ChaCha20 with **20 rounds**, 32-byte key.
- `ChaCha`: 16-byte plugin IV; bytes 12..15 are a 32-bit big-endian counter
  (server sets them to zero), bytes 0..11 are the nonce.
- `ChaCha64`: 8-byte IV, 64-bit block counter starting at 0.
- The server generates the IV and sends it in the auth key's specific data;
  the client copies it. Both directions use the same key and IV, with
  independent block counters. This is Firebird's design; the client mirrors it
  for interoperability.
- The keystream is continuous across calls, including mid-block. Each
  direction buffers the unused tail of its current 64-byte block; the counter
  advances only when that block is exhausted. Firebird's `chacha_crypt` keeps
  the same state in its per-connection cipher.
- Encryption starts after the client sends `op_crypt` in plaintext; the server
  switches before its response. Packet framing/state remains in Glon.
- `Arc4` is legacy and is never selected or fallen back to.

## 4. Trusted libraries

- **OpenSSL 3** (`libcrypto`): `BN_*` modexp, `EVP_Digest` SHA-1/SHA-256,
  `RAND_bytes`, `CRYPTO_memcmp`, constant-time compare. No custom bignum.
- **libsodium 1.0.18** (`libsodium`): `crypto_stream_chacha20_xor_ic`
  (8-byte nonce, 64-bit counter) and
  `crypto_stream_chacha20_ietf_xor_ic` (12-byte nonce, 32-bit counter), plus
  `sodium_malloc`/`sodium_memzero`/`sodium_free` for secret storage.
  OpenSSL's `EVP_chacha20` only offers a 32-bit counter/96-bit nonce, so it
  cannot implement `ChaCha64`; libsodium provides both Firebird variants.

Both are optional-capability dependencies, not linked into non-Firebird builds.

## 5. Host API and opaque handles

The host owns only primitives; Glon owns packets and state.

```
fb/srp-begin user password success failure
    -> success [srp_handle A_hex]         ; Srp256 only, no plugin choice

fb/srp-proof srp_handle salt_hex B_hex success failure
    -> success [proof_hex session_handle]
    ; computes M1 and K; wipes password/a/x/S; session handle owns K

fb/close handle success failure

fb/chacha-open session_handle plugin iv_hex success failure
    plugin: "ChaCha" | "ChaCha64"; "Arc4" and anything else -> 'unsupported
    -> success cipher_handle               ; key stays in the host

fb/chacha-crypt cipher_handle direction bytes success failure
    direction: "enc" | "dec"; returns same-length bytes; counter advances
```

`fb/close` is the single close operation for SRP, session and cipher handles.

- Handles are 16 lowercase hex characters (slot + generation), type-checked.
- A stale/closed handle is `SIN! 'fb 'stale-handle`; wrong type is
  `'invalid-handle`; exhaustion is `'limit`.
- The host never returns password, `a`, `x`, `S`, K or the ChaCha key.
- Session keys are separate handles so an SRP handle can be closed after M1.
- `fb` grants no network/file authority; it only computes on caller data.

## 6. Secret lifecycle

- Secrets live in `sodium_malloc` guarded memory; request copies are transient
and wiped after every call.  The originating Glon string itself is managed
memory that the host cannot wipe.
- `sodium_memzero` runs before `sodium_free` on every secret buffer, BIGNUM
  (`BN_clear_free`) and digest context.
- `fb/srp-proof` wipes the password, `a`, `x`, `u`, and `S` immediately after
  computing K; only K remains in the session handle.
- Closing an SRP/cipher/session handle wipes and frees its contents and bumps
  the generation, so a reused slot cannot accept the old handle.
- Service destruction closes every handle; a `--fb-report` counter records
  handles wiped.
- No finalizer: the Glon module must call `fb/*-close`; process exit wipes
  remaining handles.

## 7. No silent fallback

- There is no `Srp`, `Legacy_Auth` or `Arc4` code path in this capability.
- `fb/srp-begin` always computes Srp256. A future driver that cannot negotiate
  Srp256 must fail, never retry weaker auth.
- `fb/chacha-open` accepts only `ChaCha`/`ChaCha64`; Arc4 is `'unsupported`.
- The future Firebird driver must refuse `WireCrypt = Disabled` when policy
  requires encryption; this layer offers no downgrade.
- Unknown plugin names, weak key lengths or malformed IVs are errors.

## 8. Tests and evidence

- SRP KAT with fixed `a`, fixed salt, fixed server `b`: compare A, M1 and the
  ChaCha ciphertext derived from K against an independent Python reference.
- RFC 8439 ChaCha20 vector (key 00..1f, nonce 000000000000004a00000000,
  counter 1, 114-byte plaintext), both one-shot and split calls.
- ChaCha64 vector generated with Node/OpenSSL's 64-bit-counter mapping.
- Wrong password/B<=1/stale handles/Arc4 rejection/oversized inputs.
- Handle generation reuse and close/double-close.
- ASan/LeakSanitizer runs; `sodium_memzero` paths exercised.
- A test-only `--fb-test-a HEX` (fixed SRP private key) and
  `--fb-test-k HEX`/`--fb-test-counter N` (fixed cipher key/counter) feed the
  KATs. They are explicit, documented test hooks, not production API.

Packet construction and protocol state are intentionally absent: the future
`modules/firebird.glon` will use `bin.glon` for packets and these handles for
crypto.

## 9. Packaging and cost

- `MODULES=firebird,loop` adds `modules/fb.glon`, `glon_fb_crypto.c`, links
  `-lcrypto -lsodium`, and lazily loads the vocabulary on `fb/`.
- No-TCP, no-Firebird builds are unchanged; frozen S1 is untouched.
- Measure binary delta, per-handle memory (BIGNUMs, 32-byte keys, IVs,
  counters) and KAT runtime.

## 10. Decisions

| # | Decision |
|---|---|
| F1 | Reproduce Firebird's mixed SHA-1/SHA-256 construction exactly |
| F2 | OpenSSL BIGNUM for modexp; no custom bignum |
| F3 | libsodium for both ChaCha variants and secure memory |
| F4 | Opaque handles only; never return secret bytes |
| F5 | Srp256-only, ChaCha/ChaCha64-only; no fallback |
| F6 | Host computes primitives; Glon owns packets/state |
| F7 | Fixed test hooks for KATs, never production arguments |
| F8 | Firebird interface still needs Claude's SQL/binary answers |

## 11. Implementation results

Branch `firebird-crypto-01` at the commit that adds this section.

Files:

- `glon_fb_crypto.c` / `.h` — OpenSSL BIGNUM/SHA and libsodium ChaCha;
- `modules/fb.glon` — request queue and opaque-handle vocabulary;
- `tests/fb-g1/reference.py` — independent Python SRP256 reference;
- `tests/fb-g1/run.py` — 24-check acceptance harness;
- `config/options/firebird.option`, `config/libraries/fb.library`,
  `config/deps/libsodium.dep` and help files;
- Makefile `MODULES=firebird` and `make fb-test`.

### 11.1 SRP256 KAT

Fixed test private key `a = SHA256("glon-a")*4 mod N`, server
`b = SHA256("glon-b")*4 mod N`, salt
`02E268...0054F`, user `SYSDBA`, password `masterkey`.

The host produced exactly the independent Python values:

```
A  9478ffb790...3278cd64
M1 8bd6872da28c6db4778596f7ca262ecbe0414210dffb20d120f0f4a08dbfc53c
K  0de855361e61d9d8f8c130358b4fd40cc63ecd47   (never returned)
```

`k` was recomputed at init and checked against
`1277432915985975349439481660349303019122249719989`.

### 11.2 ChaCha KAT

- Firebird ChaCha with the SRP-derived key:
  `SHA256(K)`, IV `000102...0b00000000`, plaintext `glon-firebird`
  → ciphertext `412792f6fbbd497d818da8e07f`; decryption returns the plaintext.
- RFC 8439 §2.4.2, counter 1, key `00..1f`, nonce
  `000000000000004a00000000`: exact 114-byte ciphertext match.
- ChaCha64 (8-byte nonce `000000000000004a`, key `00..1f`):
  counter 0 → `2c305157...d7a6e5`; counter 1 → `1d196a04...488165`.
  References generated with Node/OpenSSL's 64-bit-counter mapping used by
  node-firebird.

### 11.3 Lifecycle, fallback and cleanup

`make fb-test`: **24/24**. It checks:

- A/M1/session ChaCha ciphertext and round trip;
- M1 for a user whose SHA-1 starts 0x00 (minimal H(user) bytes);
- M1 for non-simple logins (`sys.dba`, `1user`), which Firebird does not
  uppercase;
- RFC 8439 split 33+81 and ChaCha64 split 13+101 calls (mid-block carry);
- oversized user/payload, short handles and NUL credentials rejected as
  `SIN!`, not a process abort;
- RFC 8439 and both ChaCha64 counters;
- Arc4 → `SIN! 'fb 'unsupported` (never selected);
- close then close → `'stale-handle`;
- slot reuse does not accept the old handle;
- B ≤ 1 → `'auth`;
- `--fb-report` shows `handles=0 wipes=3` and `closed_handles=0` after the
  KAT (SRP, session, cipher all wiped).

ASan + LeakSanitizer over the same harness: clean. Secrets are held in
`sodium_malloc`; every close and service destroy does `sodium_memzero` before
`sodium_free`; `BN_clear_free` clears private BIGNUMs. The KAT never sees K,
the password or the cipher key from the Glon side.

### 11.4 Packaging and size

| Build (`-O2`) | Bytes |
|---|---:|
| minimal | 130,104 |
| `loop` | 130,144 |
| `firebird,loop` | 162,872 |

The capability adds **32,728 bytes** over `loop`; OpenSSL and libsodium are
shared libraries, not bundled. `config-check` with `firebird loop` passes;
the library costs are 0 code cells, 1,920 loader cells, 19 globals,
61 symbols and 14 sites. `config-test` passes 98/98.

### 11.5 Limits

1. **No Firebird driver yet.** Packet framing, op_connect/op_cont_auth/
   op_crypt and protocol state remain future Glon work.
2. **No live Firebird server test.** The KAT is against official-source
   formulas and independent implementations; a Firebird 5 instance is the
   next acceptance gate.
3. **Windows is not built** for this capability; libsodium/OpenSSL exist
   there, but no runner was used.
4. **Srp256 only.** `Srp`, `Legacy_Auth` and `Arc4` are absent by design.
5. **No M2.** Firebird's server returns success after M1; there is no server
   proof to verify in this protocol.
6. **Same key/IV both directions** is Firebird's plugin design; the client
   mirrors it for interoperability rather than inventing a different scheme.
7. **Test hooks** `--fb-test-a`, `--fb-test-k`, `--fb-test-counter` are
   explicit KAT inputs, not production API.

### 11.6 SQL/binary coordination

The seven questions in `GLON-BINARY-DIALECT-01-SQL-COORDINATION.md` remain
open. This capability does not choose SQL value representations; it only
supplies authentication and wire encryption. Firebird driver work still waits
for agreement on the binary/SQL interface and Claude's independent acceptance.

## 12. Independent review

An independent reviewer compared the code with the official Firebird sources
and RFC 8439, and rejected the first implementation for one HIGH and two
MEDIUM defects:

1. ChaCha restarted at block boundaries, while Firebird's libtomcrypt cipher
   continues mid-block. Fixed with per-direction 64-byte keystream buffers;
   the counter advances only when a block is exhausted. Added 33+81 and
   13+101 split KATs.
2. The login was uppercased too broadly. Fixed to Firebird's `dpbItemUpper`
   rule (only ASCII `[A-Za-z0-9_$]`, not starting with a digit; otherwise
   verbatim). Added `sys.dba` and `1user` vectors.
3. Oversized fields aborted the CLI. `fb.glon` now checks lengths and handles
   and raises `SIN! 'fb 'too-large`/`'bad-spec` before queueing; malformed
   handles and NUL text are also SINs. Request passwords/payloads and result
   buffers are wiped after use.

The reviewer re-checked and **accepted** the crypto construction and lifecycle;
the remaining LOW items were then fixed. Final state: `make fb-test` 24/24,
ASan+UBSan+LSan clean, frozen S1 unchanged, config-test 98/98.

Not verified: a live Firebird 5 server (none available), and actual
in-memory zeroization beyond code review + sanitizers.
