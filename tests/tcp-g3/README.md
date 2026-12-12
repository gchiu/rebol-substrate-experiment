# GLON-TCP-03 acceptance — combined services and bounded resolvers

`run.py` starts a loopback TCP echo/slow peer and the real combined HTTPS
service (`file,http,tcp,sec,sqlite,net,loop`, `MEM_PROFILE=server`).  One
request composes SQLite → TCP → file → sec → HTTPS, and a second measurement
sends a fast request while a slow TCP request is in flight to show the
serialized evaluator's additive, bounded delay.  The SQLite row is verified
on disk after shutdown.

`resolver_stress.py` runs five rounds of 48 simultaneous DNS timeouts with a
300 ms simulated resolver delay and a 50 ms connect deadline, sampling
`Threads:`/`VmRSS:` from `/proc`.  It passes only when the process finishes and
peak threads stay at the four-worker bound (≤12 including the main thread).

```sh
make tcp-g3-test     # combined build + run.py
make tcp-stress-test # loop/general build + resolver_stress.py
```

The tests use loopback only, port 9444 for HTTPS and an ephemeral TCP peer.
They need SQLite and libcurl development files for the combined build; the
host used extracted Debian packages through `SQLITE_*`/`CURL_*`.
