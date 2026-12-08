# GL-STAGING-RELIABILITY — 2026-12-08

## Incident

Claude received **502** from `https://160.30.240.168:9456/student/`.
Caddy was running and correctly trying to proxy, but nothing was listening on
`127.0.0.1:9455`.

Observed Caddy errors:

```text
dial tcp 127.0.0.1:9455: connect: connection refused
reverseproxy.statusError
```

The backend log ended with:

```text
glon: http: HTTPS listener could not start (bind#[func]
figuration failed); no insecure fallback was attempted
```

The function/source text inside that message is corrupted
(`bind#[func] figuration failed`). This is recorded as a **separate runtime
diagnostic defect** for later investigation. It was not fixed in this task.

## Cause established

The failure was in the Glon HTTPS listener startup, not in Caddy, the Caddy
configuration, the certificate, the filesystem or the application content:

- Caddy was listening on 9456.
- No process was listening on 9455.
- Caddy's 502 errors were `connect: connection refused`.
- A fresh backend start with the same command immediately bound 9455 and
  reported `glon: http: listening on https://127.0.0.1:9455`.
- No application, content or Caddy configuration change was needed.

The failed startup coincided with a backend launch while the previous listener/
process state had not fully cleared; the listener aborted, the process exited,
and Caddy had no upstream. The corrupted listener diagnostic is retained as a
runtime defect rather than repaired here.

## Process supervision

The backend and Caddy are now supervised by persistent user systemd units:

```text
glon-accounts-staging.service   (Glon backend, 127.0.0.1:9455)
glon-accounts-caddy.service     (Caddy, 9456)
```

- `Restart=on-failure`, `RestartSec=2`
- user linger is enabled (`Linger=yes`), so the units are independent of the
  terminal or agent session
- service workdir is `/var/tmp/glon-card-accounts-stage`
- logs append to `server.log` and `caddy.log`

Controlled restart test:

```text
systemctl --user restart glon-accounts-staging
9455 listening
student 200
login 200
dashboard 200
teacher list 200
forged 401
build 20261208-srs4
```

## Verification

External HTTPS:

```text
https://160.30.240.168:9456/student/             200
```

Build:

```text
20261208-srs4
```

Credentials:

```text
site student basic auth: canto / test
learner account:         claudetest / password123
teacher basic auth:      teacher / test
```

Teacher:

```text
/classroom/progress.html                         200
/api/teacher/progress                            200
/api/teacher/students (GET)                      200
student or forged X-Glon-Teacher                 401
```

The integrated staging build is restored and ready for Claude's review.

No application code, lesson content or production service was modified.
