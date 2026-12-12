# GLON-TCP-02 acceptance — HTTPS and asynchronous services

`run.py` starts a loopback TCP echo/slow peer, then the real `glon` HTTPS
listener with `--http-bridge`, and drives it with a TLS client.  It proves that
a handler can start a TCP operation, that the bridge drains it before the
response is taken, that a TCP callback can start file work, that an aborted
HTTPS client does not take the server down, and that concurrent clients get
independent TCP round trips.

Run:

```sh
make tcp-g2-test     # MODULES=file,http,tcp,loop
make tcp-http-test   # MODULES=http,tcp,loop (no file leg)
```

The app uses `http/listen 9443` because 8443 may be occupied on a development
host; the TCP peer binds an ephemeral loopback port.  No external network,
Docker or database is used.  The certificate comes from
`tests/https-g1/make-cert.sh`.

Scope is behavioural, not a throughput or timing claim.
