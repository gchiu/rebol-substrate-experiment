# GLON-FIREBIRD-WIRE-02 — native Firebird 5 wire driver

Status: experimental, isolated branch `firebird-wire-02`.  Not integrated into
the canonical runtime or any production application.

## Scope

`modules/firebird.glon` speaks the Firebird 5 (protocol 17) wire protocol in
pure Glon over the accepted `tcp`, `bin` and `fb` capabilities:

* `bin/xdr` packet framing, `tcp/` transport;
* SRP256 authentication through the host `fb/srp-begin` / `fb/srp-proof`
  opaque handles, with the SHA-1 Firebird SRP session key stretched by
  SHA-256 inside the host;
* `ChaCha64` (8-byte nonce, 64-bit counter) or `ChaCha` (12-byte nonce,
  32-bit counter) wire encryption, selected from the server key list;
* attach/detach, transactions, execute-immediate, prepare/execute, and a
  one-column `INTEGER` fetch.

There is no fallback: `Srp`, `Legacy_Auth`, `Arc4`, plaintext operation after
a wire-crypt offer, or any unlisted cipher is refused.  Crypto secrets never
return to Glon; the driver holds only slot+generation handle tokens.

## Build and run

```sh
make glon MODULES=tcp,firebird,loop MEM_PROFILE=general \
  LIBSODIUM_CFLAGS='-I/var/tmp/fbc-deps/root/usr/include' \
  LIBSODIUM_LIBS='-L/var/tmp/fbc-deps/root/usr/lib/x86_64-linux-gnu -lsodium'

./glon --allow-tcp --tcp-allow-host 127.0.0.1 --tcp-allow-port 3051 \
  glon-lib/strings-ext.glon glon-lib/loop.glon glon-lib/bin.glon \
  glon-lib/tcp.glon glon-lib/fb.glon modules/firebird.glon app.glon
```

`MEM_PROFILE=general` is required by the current pipeline.  `server-https`
provides only the 4,096-cell minimum main return stack; the lazy-send
statement path plus buffered response parsing exhausted it
(`R0S1_HALT_RS_EXHAUSTED`).  `general` gives 6,144 cells and fits the loaded
code (18,432 code cap).

## Protocol exchange

1. `op_connect` (1): protocol 17 (`ffff8011`), arch 1, database path, uid with
   `Srp256`, `op_attach` (19); service list `[Srp256, Srp, Legacy_Auth]`.
2. `op_cond_accept` (98): server salt and B; auth data is
   `[u16le saltLen][salt][u16le keyLen][B]`.
3. `op_cont_auth` (92): proof hex, plugin, plugin list, empty keys.
4. `op_response` (9): key list, parsed as `[u8 type][u8 len][value]` entries;
   type 3 carries `"ChaCha64\0"+8-byte nonce` or `"ChaCha\0"+16-byte nonce`.
5. `op_crypt` (96): plugin name and `"Symmetric"` only — no extra field.
   The response is the first encrypted packet.
6. `op_attach` (19) encrypted: database path and DPB.
7. Transactions `op_transaction` (29) with TPB `[3 9 6 15 17]`, `op_commit`
   (30).
8. `op_exec_immediate` (64) for DDL/DML.
9. Statement pipeline: `op_allocate_statement` (62) and
   `op_prepare_statement` (68) with statement handle `-1` **in one write**
   (Firebird lazy send); reply 1 is the statement handle, reply 2 is the
   prepare metadata.
10. `op_execute` (63) and `op_fetch` (65) with a fixed integer BLR
    `[5 2 4 0 2 0 8 0 7 0 255 76]`; the fetch reply ends with a count-0
    `op_fetch_response`.
11. `op_free_statement` (67, mode 2) is deferred by lazy send; its reply is
    consumed alongside the following commit.
12. `op_detach` (21).

## Defects found and fixed during the live bring-up

* Cross-callback state must be a global binding.  A set-word in a callback
  creates a callback-local binding; the next callback then reads an unbound
  word and the machine fail-stops.  All driver state is declared once at load
  (`fdb-srp`, `fdb-plugin`, `fdb-a`, ...).
* Continuations are function values and must be passed with `:name`; passing
  `name` evaluates it.
* `op_crypt` must not append a fourth packed-empty field.  The extra four
  bytes stayed in the server's receive buffer and desynchronised its decrypt
  stream, so the first encrypted attach was dropped without a reply.
* Firebird `ptype_lazy_send` defers the `op_allocate_statement` reply.  Sending
  allocate and prepare separately makes the server allocate a second
  statement; batching them into one `tcp/write` binds the prepare to the
  allocated handle.
* A one-row fetch leaves the trailing count-0 `op_fetch_response` in the
  stream; it must be consumed before the next operation.
* `op_free_statement` is also lazy; the driver counts deferred replies and
  drains them in `commit`.
* Firebird source accepts no parenthesised expression group; `(s/span ...)`
  is parsed as something else and can fail-stop.  The driver uses temporary
  words instead.

## Datatype contract

The SQL representation agreed with the separate binary-builder work is
adopted as the target for the adapter:

* WF-3 tags for scalars;
* native `INTEGER!` when exact, otherwise `['big-int "decimal"]`;
* `['numeric text]` for exact scaled numerics;
* one placeholder per occurrence;
* `['blob s]` for binary/text blobs;
* `bin` is driver-only and never appears in the SQL-facing representation.

This increment implements only a single non-nullable `INTEGER` column.  The
wider mapping, parameters, NULL, blobs and text are not implemented.

## Limitations

* One live connection, one transaction at a time, no reconnect.
* One-column `INTEGER` SELECT only; no parameters, NULL, text, blobs, arrays,
  numerics, dates or `RETURNING`.
* Errors expose the first GDS code only; secondary Firebird text is not
  collected.
* DDL and DML in the same transaction was rejected by the server with
  `isc_dsql_error` (335544569); the tests commit DDL before DML.  Treat this
  as an observed server behaviour, not a driver guarantee.
* No rollback, savepoints, events, service API or blob API.
* `server-https` (4,096-cell return stack) is insufficient; use `general`.
* Provisional: no canonical integration, no deployment, no independent
  re-acceptance of this wire increment yet.

## Evidence

Live oracle: Firebird 5.0.4 at `127.0.0.1:3051`, database
`/var/tmp/fb5/test.fdb`, `SYSDBA`/`masterkey`, `Srp256` + `ChaCha64`.

`python3 tests/fb-wire-g1/run.py ./glon` — 4/4:

* connect, transaction, `SELECT 1 FROM RDB$DATABASE`, commit, detach;
* `CREATE TABLE` / commit / `INSERT` / commit / `SELECT i` (`VAL=7`) / `DROP`;
* wrong password rejected (`isc_login` 335544472 via GDS code);
* ChaCha64 selected from the server key list; an Arc4-only key list, an empty
  key list, and a handle used after detach are refused.

Regression on the same build: `tcp-g1` 13/13, `tcp-g2` all checks, `bin-g1`
66/66 plus adversarial bounds.  `tcp-g3` needs the HTTP/sec build and was not
re-run here.  `tests/fb-g1` crypto KATs remain 24/24.  `./check-frozen-s1.sh`
passes.

## Files

* `modules/firebird.glon` — the driver.
* `glon.c` — the only C change outside the module: alternate `drain_fb` and
  `drain_tcp` until neither makes progress, so a crypto callback can queue a
  TCP write and vice versa.
* `tests/fb-wire-g1/run.py` — the live scenarios above.
