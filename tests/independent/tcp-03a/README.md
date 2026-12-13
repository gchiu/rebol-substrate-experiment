# Independent GLON-TCP-03A acceptance probes

Written by the independent reviewer (Claude). They test
`integration/tcp-bin-03a` at 12a2a0ef (code/test fce58abc). The report is
`tests/independent/glon-languages-acceptance/reports/GLON-TCP-03A-INDEPENDENT-ACCEPTANCE.md`.
The original TCP-03 probes in `../tcp-03/` are rerun unchanged.

Requirements: Linux, Python 3.10+, a C toolchain. HTTPS probes listen on
port 9443 and need `tests/https-g1/.cert/server.pem` (`sh tests/https-g1/make-cert.sh`).

| Probe | Build | Run | Expected on 12a2a0ef |
|---|---|---|---|
| `ownership.py` | `make glon MODULES=http,tcp,loop` | `python3 -I ownership.py ownership_app.glon ./glon <server.pem> <workdir>` | short idle survives; idle past timeout reclaimed, later write raises; a connection cannot stay idle longer than `--tcp-io-timeout` (F1) |
| `file_callback.py` | `make glon MODULES=file,http,loop` | `python3 -I file_callback.py file_callback_app.glon ./glon <server.pem> <workdir>` | a raising file callback stops the server, rc 2 (F2, pre-existing) |
| `file_callback.py` | `make glon MODULES=file,http,tcp,loop` | same | the first request halts in `tcp/take-request` because the app never loads tcp.glon (T2) |
| `perf_o2.sh` | builds its own -O2 binary | `sh perf_o2.sh <source tree>` | hex 64 KiB about 12.5 s, prototype 0.02 s; 66-byte-only allocation about 25x slower than interleaved |

A corrected build passes when `file_callback.py` reports `ok after: (200, 'hello')`
on both builds. Do not change these probes to make a build pass.
`raw_hex_prototype.glon` is a measurement prototype, not proposed code.
