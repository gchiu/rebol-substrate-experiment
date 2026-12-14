# GLON-RUNTIME-RESOURCE-AUDIT-01 measurement tools

Measurement aids for `docs/design/GLON-RUNTIME-RESOURCE-AUDIT-01.md`. Apply
these only in a scratch copy of the source (`git archive 58b17fd2 | tar -x`),
never to a branch. Nothing here changes frozen S1.

## Code space per runtime routine
```
sed -i -E 's/^    (emit_esc_[a-z]+)\(\);$/    GCPROF_EMIT("\1", \1());/' r0_s1_runtime.c
patch -p0 tests/config/budget_probe.c < budget-probe-emit-breakdown.patch   # or apply by hand
sh scripts/glon-profile.sh profiles/general.profile build/profile/general
gcc -std=c17 -fwrapv -O1 -w -DR0S1_GC_PROF -include build/profile/general/glon_profile.h -I. \
    -o probe tests/config/budget_probe.c r0_s1_runtime.c r0_s1_session.c r0_s1_show.c \
    build/profile/general/s1_profile.c -lm
./probe . jupyter/prelude.glon demo/shop/strings.glon ...   # EMIT lines, then LIB lines
```

## Static masm size per word
`python3 -I masm_sizes.py FILE...` prints each `masm`/`raw` definition's
cells, following `raw_size()` in `r0_s1_runtime.c`, and a TOTAL per file. It
matched the budget probe exactly for every library measured.

## Allocator scan counters
1. Apply `alloc-scan-counters.patch` to `r0_s1_runtime.c`. It counts into
   cells 24685–24690, in the profiler gap documented in `r0_s1.h`.
2. Build: `make glon MEM_PROFILE=general MODULES=file,loop CFLAGS="-std=c17 -fwrapv -O2 -w"`.
3. Write the reproducers:
   ```
   sh mk.sh 65536 same  | sed 's#s/slice#s/raw-slice#g' > rs.glon                # no slowdown
   { echo 'big: "0123456789012345"'; echo 'loop/repeat 12 [ big: s/+ big big ]';
     sh mk.sh 65536 same | tail -n +2 | sed 's#s/slice#s/raw-slice#g'; } > bs.glon   # slowdown
   ```
4. Run: `./glon --gc-report rd.glon bs.glon`. It prints the counters in this
   order:
   - blocks visited;
   - small free blocks passed;
   - the last small block's size;
   - bumps;
   - reuses.
