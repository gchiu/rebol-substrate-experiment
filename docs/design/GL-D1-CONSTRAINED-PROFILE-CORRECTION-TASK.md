# GL-D1-CONSTRAINED-PROFILE-CORRECTION-TASK

Date: 2026-12-10
Status: **separate runtime task; not implemented; does not block the server-profile pilot**
Related: GL-RUNTIME-HTTP-FAILURE-CONTAINMENT-01

## Why this is separate

The SRS9 runtime fix caps a single SQLite row reply at:

```text
min(16,384 bytes, half the managed heap capacity)
```

That gives:

| Profile | Managed capacity | Reply cap |
|---|---:|---:|
| server | 540,000 cells | 16,384 bytes |
| constrained | 7,232 cells | 3,616 bytes |

The server-profile pilot is accepted for bounded history rows and is deployed.
The constrained-profile distribution family (D1) has different assumptions:
its packages, smoke tests and documentation were written around the older
64 KiB row limit and do not yet account for a 3,616-byte SQLite reply cap.

## Required correction

1. Audit `scripts/dist/*`, `scripts/ci/package-platform.sh`, D1 package
   manifests, `d1-smoke` scripts and the D1 guide for any SQLite/row-size
   assumption.
2. Add a constrained-profile SQLite smoke check:
   - a small row succeeds;
   - a row above 3,616 bytes returns `sqlite/too-large` and the process stays
     alive;
   - a subsequent small query succeeds.
3. Decide whether SQLite belongs in the default constrained D1 package. If it
   does, document the 3,616-byte reply cap in the package guide; if not, remove
   the capability from the constrained package rather than shipping a
   misleading limit.
4. Verify `make glon MODULES=sqlite,loop MEM_PROFILE=constrained` on each D1
   target and record the binary/profile identity.
5. Keep the server-profile cap and the SRS9 14,336-byte application bound
   unchanged.

## Acceptance for the D1 task

- Frozen S1 unchanged.
- Constrained build succeeds on every D1 target that ships SQLite.
- Oversized row returns a controlled SIN!, not a halt.
- Small query after the failure succeeds.
- Documentation states the profile-specific cap.
- No change to the server-profile pilot or the independent acceptance suites.

## Non-goal

This task does not alter the runtime allocator, the non-moving GC, the server
profile, the SRS9 application bound, or the deployed 9456 pilot. It must not
delay the server-profile pilot or Claude’s final SRS9 acceptance.
