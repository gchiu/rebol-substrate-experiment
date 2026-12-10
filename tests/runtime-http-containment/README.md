# Runtime SQLite reply containment — reproducers

These are application-independent reproductions of the `sqlite/reply` halt
fixed by GL-RUNTIME-HTTP-FAILURE-CONTAINMENT-01.

## Build

```sh
make glon MODULES=sqlite,loop MEM_PROFILE=constrained \
  SQLITE_CFLAGS=-I/path/to/sqlite/include \
  SQLITE_LIBS='-L/path/to/sqlite/lib -lsqlite3'
```

Use the installed `sqlite3.h`/`libsqlite3` from the build host. The accounts
runtime uses `MODULES=http,sec,sqlite,loop MEM_PROFILE=server` as well.

## Minimal row reproducer (constrained profile)

`oversize8k.glon` creates an 8,192-byte text row, selects it 50 times, then
selects a small row.

```sh
rm -f io/test.db
./glon --host-bridge native --io-root io --allow-file-read --allow-file-write \
  tests/runtime-http-containment/oversize8k.glon
```

Baseline (before the fix):

```text
glon: sqlite/reply: ** halted (no SIN!: a machine-level fail-stop)
exit 1
```

Fixed:

```text
STEP-ERR      (50 times)
ok
DONE
exit 0
```

The constrained managed heap is 7,232 cells; the reply cap is half of it
(3,616 bytes), so the 8,192-byte row is rejected before the 8 KB string is
allocated.

## HTTP service availability

`httpserver.glon` serves `/big` (the same oversized row) and `/ok`.

```sh
./glon --http-bridge --host-bridge native --http-keep-alive \
  --http-cert tests/https-g1/.cert/server.pem --http-bind 127.0.0.1 \
  --io-root io --allow-file-read --allow-file-write \
  tests/runtime-http-containment/httpserver.glon
```

Then:

```sh
for i in $(seq 1 50); do curl -sk -o /dev/null -w '%{http_code} ' https://127.0.0.1:9460/big; done
curl -sk -o /dev/null -w '%{http_code}\n' https://127.0.0.1:9460/ok
```

Fixed result: 50 × `500`, then `200`; the process remains alive. Baseline on
the server profile may return `200` with an empty heap; the constrained
reproducer is the exact halt.

## Notes

- The server is hard-coded to port 9460 in `httpserver.glon`.
- No application, account, session or lesson code is used.
- Frozen S1 is not touched.
