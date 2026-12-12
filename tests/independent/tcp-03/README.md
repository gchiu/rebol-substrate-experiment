# Independent GLON-TCP-03 / BINARY-DIALECT-01 acceptance probes

Written by the independent reviewer (Claude), not the implementer. They test
commit b9c7adc (branch `tcp-03`). The report is
`tests/independent/glon-languages-acceptance/reports/GLON-TCP-03-INDEPENDENT-ACCEPTANCE.md`.

Requirements: Linux, Python 3.10+, a C toolchain, sqlite3 and libcurl
development files for `tcp-g3-test`. All probes are local (127.0.0.1).

| Probe | Build | Run | Expected on b9c7adc |
|---|---|---|---|
| `run_bin_probes.sh` | `make glon MODULES=loop MEM_PROFILE=general` | `sh run_bin_probes.sh ./glon .` | B1-B4 "returned" (defects); i64 edges correct |
| `run_bin_probes.sh --halt` | same | | process halts (B5) |
| `run_bin_probes.sh --hex` | same | | 4 KB about 3.5 s, 16 KB about 49 s (B6) |
| `callback_isolation.py` | `make glon MODULES=http,tcp,loop` | `python3 -I callback_isolation.py callback_isolation_app.glon ./glon <server.pem> <workdir>` | raising callbacks contained (500), other requests 200 |
| `callback_leak.py` | same | same arguments | after 64 raising callbacks every tcp/open fails "limit" (T1) |
| `resolver_fd_stress.py` | `make glon MODULES=tcp,loop MEM_PROFILE=general` | `python3 -I resolver_fd_stress.py ./glon 200 3000` | 5 threads, descriptors flat |

`server.pem` comes from `sh tests/https-g1/make-cert.sh`
(`tests/https-g1/.cert/server.pem`). The HTTPS probes listen on port 9443.

A corrected build passes when B1-B5 raise a `bin` SIN!, B6 is linear (or
capped), and `callback_leak.py` reports `after: (200, 'ping')`. Do not change
these probes to make a build pass.
