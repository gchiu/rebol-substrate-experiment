# GLON-TCP-01 acceptance tests

Run:

```sh
make tcp-test
```

or, with an already built TCP binary:

```sh
python3 tests/tcp-g1/run.py ./glon
```

The harness starts loopback TCP servers and runs the real `glon` built with
`MODULES=tcp,loop`. It checks:

1. fragmented server writes produce multiple partial `tcp/read` results;
2. embedded NUL bytes survive a write/read round trip;
3. orderly peer disconnect surfaces as an empty read with state `eof`;
4. a read timeout surfaces as `SIN! 'tcp 'timeout` and the connection remains
   closable;
5. `tcp/cancel` cancels a pending read;
6. two independent connections can be open at once;
7. a callback can open a second connection (nested callbacks);
8. network access is denied without `--allow-tcp`;
9. `--tcp-max-conns` rejects an extra connection with `SIN! 'tcp 'limit`;
10. a read above the host cap fails with `SIN! 'tcp 'too-large`;
11. ten open/close cycles reuse slots without a stale handle or leak;
12. a 256-byte write/read path with `--tcp-short-write 64` exercises the
    partial-write loop;
13. a simulated slow resolver (`--tcp-resolver-delay 2000`) with a 200 ms
    connect deadline reports `timeout` in about 0.2 s, so DNS never blocks the
    evaluator (GLON-TCP-02).

The tests use only loopback addresses and ephemeral ports. They do not require
root, Docker, TLS or a database. They are not part of `make test`; the TCP
module is optional.

## Limits observed

- `tcp/read` returns at most the requested count and at most
  `--tcp-max-read` (default 64 KiB).
- `tcp/write` returns the bytes accepted by one send; callers must loop with
  the remainder. The public API never hides a partial write.
- `--tcp-max-conns` is bounded by the compile-time 64-slot table.
- Each completed read can be up to 64 KiB. TCP-02 pays for read data only
  while a completion waits: the idle queue is about 21 KiB, with a bounded
  transient worst case of about 4 MiB (64 completed reads).
- DNS runs on a detached resolver thread with a bounded connect deadline
  (TCP-02); `--tcp-resolver-delay` is a test hook, not a production option.
- There is no finalizer. Call `tcp/close`; the service also closes all
  remaining sockets at process exit.
