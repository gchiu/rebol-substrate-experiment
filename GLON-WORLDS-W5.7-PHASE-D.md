# W5.7 Phase D — storage scalability investigation

Status: **investigation complete; no storage rewrite committed**
Branch: `w5.7/phase-d` (from `w5.7/phase-c` @ `a3b212e7`)
Constraint: no frozen-S1, group API or capacity-limit change.

## 1. Reproduction

`scripts/w5.7d-probe.py` builds an NDJSON store of N messages, starts the
application on a free HTTPS port, logs in and requests
`GET /api/messages?group=general&latest=9`.

Observed on the 1,024-site development build:

| Records | Startup | First GET |
|---:|---:|---|
| 1 | 0.8 s | 200; 2.6 s |
| 10 | 1.5 s | no response within 5 s |
| 100 | 9.2 s | no response within 5 s |
| 1,000 | no listener within ~10 s | not reachable |
| 10,000 | no listener within ~10 s | not reachable |

With one record, five sequential GETs took 2.6 s, 3.5 s (median) and 3.8 s
(last): latency grows even when the history is tiny. The server is
single-threaded for HTTP request handling; a slow history scan blocks other
requests.

## 2. Root cause

Path:

```
HTTP handler
  -> gw/get-messages / gw/get-one / gw/post-reply-send
    -> gw/scan-store
      -> gw/scan-read            (io/read chunk callback)
        -> gw/scan-lines         (one recursive frame per line)
          -> gw/scan-line
            -> gw/line-group      (extra frames per line)
```

`gw/scan-lines` is a recursive function with no tail-call elimination: each
NDJSON line remains on the return stack while the next is processed.
`gw/line-group` adds a bounded parse per line. The runtime's return stack is
small (the documented plain-recursion depth is about 84; M1 task stacks are
bounded per slot). At about ten mixed-group lines the callback no longer
returns; the HTTP request never completes. The startup scan (`gw/start` ->
`gw/scan-store` mode 1) uses the same recursion, so 1,000 and 10,000 records
never reach `http/listen`. This is an application/file-I/O recursion problem,
not a frozen-S1 fault.

The 4,096-byte asset read is safe: `GLON_IO_MAX_CHUNK` is 4,096 and is the
maximum the file host accepts. The earlier 400-byte constant was a streaming
choice, not a parser block limit. No restore is needed.

## 3. Alternatives evaluated

1. **Fixed header prefix + byte parser** — tested locally. It removes JSON
   decoding but every line still costs a recursive frame; the 10-line failure
   remains.
2. **`stream/find-first` / `s/scan-set`** — tested in the file callback. These
   masm-backed closures fail inside the callback with
   `managed block: not executable` / `bad opcode`, so they cannot be used for
   line scanning.
3. **SQLite row store (`line` TEXT)** — tested. The SQLite bridge returns a
   row by building a Glon `mk-string [ ... ]` literal. That literal is limited
   to 512 values, so a message row above about 500 bytes fails with
   `sqlite/reply: parse error: too_large`. Long messages cannot use this path.
4. **SQLite aggregate JSON** — tested. Aggregating more than ~2 messages
   exceeds the same 512-value bridge limit.
5. **SQLite offset index + host `io/seek`** — a local prototype added
   `GLON_IO_OP_SEEK` (POSIX/Windows), stored `(id,group,offset,length)` and
   read message lines from `messages.ndjson` by offset. Seeking and reading
   worked from a normal Glon program, but starting a file read inside the
   auth SQLite callback did not complete in the current async pump
   (`message read failed`). The prototype was reverted; it is the most
   promising direction if the nested pump is fixed.
6. **Per-group / fixed-size page files** — proposed, not implemented. It
   removes mixed-group scans and keeps each read to a small page, but needs
   a migration, a global ID index and dual-write/crash policy.

None of these was committed: each either leaves the recursion or needs a
storage/pump redesign beyond this task's safe scope.

## 4. Capacity / performance

No capacity limit was raised. The Phase C measurements remain
790 / 1,024 sites, 437 / 512 globals and 802 / 1,024 symbols. The 10-record
request failure is not a site/global/symbol limit; the site table still has
234 free entries.

Memory and simultaneous-request measurements at 1,000/10,000 records were not
possible because the server never starts listening. At one record the
single-threaded server serialises requests; a slow scan blocks all others.

## 5. Tests / reproducibility

- `scripts/w5.7d-probe.py --db <migrated users.db> --count N --port P`.
- Existing W5.7A, W5.7B and W5.7C tests still pass on this branch (no
  application changes were kept).
- W5.6.1 PWA remains unaffected.

## 6. Recommendation

Do **not** deploy Phase D or claim the NDJSON limit is fixed. The smallest
credible fix is one of:

- fix nested async file I/O from a SQLite callback, then land the offset index
  + `io/seek` design (preserves `messages.ndjson`, stable IDs, no per-group
  files); or
- migrate to fixed-size page files with a global ID index (bounded page reads,
  no seek).

Both require a storage migration and a separate approval. A return-stack
increase would only move the threshold and still leave O(N) scans; it is not
recommended. No production change was made.
