/* tests/host-values/hv_tests.c - GPK-1 R3.2: the host value builder against
 * the parser (make host-values-test).  Build: -DR0S1_HOST_VALUES.
 *
 * Every builder case is run in a fresh, identical session twice: once the
 * host expression is parsed from its source text, once it is built with
 * r0_s1_hv_*.  The two must agree cell for cell: the program value, the
 * loader frontier, the loader bytes, all of M[] outside the free loader area
 * and the symbol table.  Rejected names must be rejected by both, with the
 * same kind, and leave no trace.  The builder's own limits (restricted
 * forms, name validation, integer range, loader and symbol exhaustion),
 * sticky failure, rollback, 1,000-turn loader lifetime with and without a
 * collection inside every turn, nested turns, and the results of running
 * built and parsed programs are checked too.
 *
 * Usage: hv_tests ROOT   (ROOT: the source tree, for the library files) */
#include "r0_s1.h"
#include "r0_s1_layout.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#ifndef GLON_PROFILE_MEM_CELLS
#define NCELLS ((long)MEM_CELLS)
#else
#define NCELLS ((long)GLON_PROFILE_MEM_CELLS)
#endif

static int checks, failures;
#define CHECK(c, ...) do { checks++; if (!(c)) { failures++; printf("  FAIL "); printf(__VA_ARGS__); printf("\n"); } } while (0)

static const char *root = ".";
static char *slurp(const char *rel) {
    char path[1024]; snprintf(path, sizeof path, "%s/%s", root, rel);
    FILE *f = fopen(path, "rb"); if (!f) return NULL;
    fseek(f, 0, SEEK_END); long n = ftell(f); rewind(f);
    char *b = malloc((size_t)n + 1);
    if (fread(b, 1, (size_t)n, f) != (size_t)n) { fclose(f); free(b); return NULL; }
    b[n] = 0; fclose(f); return b;
}
static void strip(char *s) { int q = 0; for (char *c = s; *c; c++) { if (*c == '"') q = !q; else if (!q && *c == ';') { while (*c && *c != '\n') *c++ = ' '; if (!*c) break; } } }
static int run_text(const char *src) {
    int perr = 0; cell p = r0_s1_parse(src, &perr);
    if (perr) return -1;
    r0_s1_outcome oc; r0_s1_session_run_block(p, &oc);
    return oc.status == R0S1_OUT_OK ? 0 : -1;
}
static int load(const char *rel) {
    char *s = slurp(rel); if (!s) { printf("cannot read %s\n", rel); return -1; }
    strip(s); int r = run_text(s); free(s); return r;
}

/* one identical session for both sides of every comparison */
static const char *setup =
    "[ gc/collect: masm 0 [ CALL collect ARITY 0 EXIT ]\n"
    "  vocabulary vv [ ping: func [] [ 7 ]  vocabulary inner [ z: 9 ] ]\n"
    "  kept: none  count: 0  last-id: 0  last-status: none\n"
    "  keep: func [s] [ kept: s  count: + count 1 ]\n"
    "  keep-gc: func [s] [ gc/collect  kept: s  gc/collect  count: + count 1 ]\n"
    "  t/reply: func [id status a b] [ last-id: id  last-status: status  kept: a  count: + count 1 ]\n"
    "  t/dispatch: func [id m p q body hs] [ kept: body  count: + count 1 ]\n"
    "  current-event: none  current-value: none\n"
    "  do-event: func [] [ kept: current-value  count: + count 1 ]\n"
    "]";
static int session(void) {
    r0_s1_init();
    if (load("jupyter/prelude.glon") || load("demo/shop/strings.glon") || load("demo/shop/strings-ext.glon")) return -1;
    return run_text(setup);
}

static int nsyms_now(void) { int n = 0; while (r0_s1_sym_name(n)) n++; return n; }
static unsigned long long fnv(unsigned long long h, unsigned long long v) { return (h ^ v) * 1099511628211ULL; }
typedef struct {
    int failed;          /* parse error / builder kind */
    cell prog, lhp0, lhp1;
    int nsym;
    unsigned long long hloader, hmem, hsym;
} snap_t;
static void take(snap_t *s, cell lhp0, cell prog, int failed) {
    s->failed = failed; s->prog = prog; s->lhp0 = lhp0; s->lhp1 = M[GC_LOADER_HP];
    unsigned long long h = 1469598103934665603ULL, hm = h, hs = h;
    for (cell a = lhp0; a < s->lhp1; a++) h = fnv(h, (unsigned long long)M[a]);
    for (long a = 0; a < NCELLS; a++) {
        if (a >= (long)s->lhp1 && a < (long)R0S1_HEAP_LIMIT) continue;   /* free loader area */
        hm = fnv(hm, (unsigned long long)M[a]);
    }
    int n = 0; const char *nm;
    while ((nm = r0_s1_sym_name(n)) != NULL) { for (const char *c = nm; *c; c++) hs = fnv(hs, (unsigned char)*c); hs = fnv(hs, 0xff); n++; }
    s->nsym = n; s->hloader = h; s->hmem = hm; s->hsym = hs;
}

typedef cell (*build_fn)(r0_s1_hv *h);
static void parsed(const char *src, snap_t *s) {
    if (session()) { printf("session setup failed\n"); exit(2); }
    cell l0 = M[GC_LOADER_HP]; int perr = 0;
    cell p = r0_s1_parse(src, &perr);
    take(s, l0, p, perr ? r0_s1_parse_error_kind() : 0);
}
static void built(build_fn f, snap_t *s, r0_s1_hv *hout) {
    if (session()) { printf("session setup failed\n"); exit(2); }
    cell l0 = M[GC_LOADER_HP];
    r0_s1_hv h; r0_s1_hv_begin(&h);
    cell p = f(&h);
    int k = r0_s1_hv_failed(&h);
    take(s, l0, k ? R0_NONE : p, k);
    if (hout) *hout = h;
}
/* the builder and the parser make the same program */
static void same(const char *label, const char *src, build_fn f) {
    snap_t a, b; parsed(src, &a); built(f, &b, NULL);
    CHECK(a.failed == 0 && b.failed == 0, "%s: parse kind %d, builder kind %d", label, a.failed, b.failed);
    CHECK(a.prog == b.prog && a.lhp1 == b.lhp1 && a.hloader == b.hloader && a.hmem == b.hmem &&
          a.nsym == b.nsym && a.hsym == b.hsym,
          "%s: built program differs (prog %ld/%ld lhp %ld/%ld syms %d/%d)", label,
          (long)a.prog, (long)b.prog, (long)a.lhp1, (long)b.lhp1, a.nsym, b.nsym);
}
/* both reject, with the same kind, and leave the session as it was */
static void both_reject(const char *label, const char *src, build_fn f) {
    snap_t a, b; r0_s1_hv h; parsed(src, &a); built(f, &b, &h);
    if (b.failed) r0_s1_hv_abort(&h);
    cell lhp_after = M[GC_LOADER_HP]; int ns_after = nsyms_now();
    CHECK(a.failed != 0 && b.failed == a.failed, "%s: parse kind %d, builder kind %d", label, a.failed, b.failed);
    CHECK(a.lhp1 == a.lhp0 && lhp_after == b.lhp0, "%s: a rejection left loader cells", label);
    CHECK(ns_after == a.nsym, "%s: symbols after abort %d, after failed parse %d", label, ns_after, a.nsym);
}
/* the builder alone: expect `kind` (0 = success), then roll back cleanly */
static void builder_only(const char *label, build_fn f, int kind) {
    snap_t b; r0_s1_hv h; built(f, &b, &h);
    int ns0 = -1;
    (void)ns0;
    CHECK(b.failed == kind, "%s: builder kind %d, expected %d", label, b.failed, kind);
    if (b.failed) {
        r0_s1_hv_abort(&h);
        CHECK(M[GC_LOADER_HP] == b.lhp0, "%s: abort did not restore the loader", label);
    } else r0_s1_hv_end(&h);
}

/* ---- builder cases (each mirrors one source text) ------------------------- */
#define B(name) static cell name(r0_s1_hv *h)
#define W(s) r0_s1_hv_word(h, s)
#define S(s) r0_s1_hv_set(h, s)
#define L(s) r0_s1_hv_lit(h, s)
#define I(v) r0_s1_hv_int(h, v)
#define BLK(...) ({ cell e_[] = { __VA_ARGS__ }; r0_s1_hv_block(h, e_, sizeof e_ / sizeof e_[0]); })
static const unsigned char b123[] = { 1, 2, 3 }, b45[] = { 4, 5 }, get_[] = { 71, 69, 84 }, slash_[] = { 47 }, hh[] = { 104 }, hv_[] = { 118 }, hi[] = { 104, 105 };
#define BYTES(a) r0_s1_hv_bytes(h, a, sizeof a)
B(c_open)    { return BLK(W("t/reply"), I(7), L("ok"), I(3), I(9)); }
B(c_read)    { cell a = W("t/reply"), i = I(8), st = L("ok"), plus = W("s/+"), m1 = W("mk-string"), x = BYTES(b123), m2 = W("mk-string"), y = BYTES(b45), z = I(0);
               return BLK(a, i, st, plus, m1, x, m2, y, z); }
B(c_err)     { return BLK(W("t/reply"), I(9), L("denied"), I(0), I(0)); }
B(c_http)    { cell d = W("t/dispatch"), id = I(3), m1 = W("mk-string"), b1 = BYTES(get_), m2 = W("mk-string"), b2 = BYTES(slash_),
                    m3 = W("mk-string"), b3 = r0_s1_hv_bytes(h, NULL, 0), m4 = W("mk-string"), b4 = r0_s1_hv_bytes(h, NULL, 0), red = W("reduce");
               cell hm1 = W("mk-string"), hb1 = BYTES(hh), hm2 = W("mk-string"), hb2 = BYTES(hv_);
               cell hs = BLK(hm1, hb1, hm2, hb2);
               return BLK(d, id, m1, b1, m2, b2, m3, b3, m4, b4, red, hs); }
B(c_g1a)     { cell a = S("current-event"), b = L("start"), c = S("current-value"), d = W("mk-string"), e = BYTES(hi), f = W("do"), g = W("do-event");
               return BLK(a, b, c, d, e, f, g); }
static unsigned char all256[256], many[600];
B(c_256)     { cell k = W("keep"), m = W("mk-string"), b = BYTES(all256); return BLK(k, m, b); }
B(c_511)     { cell k = W("keep"), m = W("mk-string"), b = r0_s1_hv_bytes(h, many, 511); return BLK(k, m, b); }
B(c_512)     { cell k = W("keep"), m = W("mk-string"), b = r0_s1_hv_bytes(h, many, 512); return BLK(k, m, b); }
B(c_ints)    { return BLK(W("keep"), I(0), I(-1), I(42), I(576460752303423487LL), I(-576460752303423488LL)); }
B(c_member)  { return BLK(W("vv/ping")); }
B(c_nested)  { return BLK(W("vv/inner/z")); }
B(c_global)  { return BLK(W("global/keep"), I(1)); }
B(c_local)   { return BLK(W("keep"), L("local/x")); }
B(c_none)    { return BLK(W("keep"), W("none")); }
B(c_set)     { return BLK(S("kept"), I(5)); }
B(c_slash)   { return BLK(W("/"), I(6), I(3)); }
static char n63[64], n64[65];
B(c_63)      { return BLK(W(n63)); }
B(c_64)      { return BLK(W(n64)); }
B(r_nosuch)  { return BLK(W("vv/nosuch")); }
B(r_malform) { return BLK(W("vv//x")); }
B(r_globset) { return BLK(S("global/kept"), I(1)); }
B(r_setnone) { return BLK(S("vv/nosuch"), I(1)); }
B(x_setmem)  { return BLK(S("vv/ping"), I(1)); }
B(x_func)    { return BLK(W("func")); }
B(x_masm)    { return BLK(W("masm")); }
B(x_raw)     { return BLK(W("raw")); }
B(x_set)     { return BLK(W("set"), L("kept"), I(1)); }
B(x_vocab)   { return BLK(W("vocabulary")); }
B(x_return)  { return BLK(W("return")); }
B(x_get)     { return BLK(W(":kept")); }
B(x_lit)     { return BLK(W("'kept")); }
B(x_colon)   { return BLK(W("kept:")); }
B(x_digit)   { return BLK(W("1abc")); }
B(x_neg)     { return BLK(W("-5")); }
B(x_space)   { return BLK(W("a b")); }
B(x_brack)   { return BLK(W("a[b")); }
B(x_quote)   { return BLK(W("a\"b")); }
B(x_semi)    { return BLK(W("a;b")); }
B(x_empty)   { return BLK(W("")); }
B(x_bigint)  { return BLK(W("keep"), I(576460752303423488LL)); }
B(x_sticky)  { cell a = W("func"); cell i = I(5); cell w = W("keep"); cell b = BLK(a, i, w);
               return (i == R0_NONE && w == R0_NONE && b == R0_NONE) ? b : (cell)1; }

static char *text_of_bytes(const char *pre, const unsigned char *b, int n, const char *post) {
    char *s = malloc((size_t)n * 4 + strlen(pre) + strlen(post) + 8); int k = sprintf(s, "%s", pre);
    for (int i = 0; i < n; i++) k += sprintf(s + k, " %u", b[i]);
    sprintf(s + k, "%s", post); return s;
}
static int string_eq(cell v, const unsigned char *b, int n) {
    if (r0_tag(v) != T_STRING) return 0;
    cell p = r0_untag(v); if (M[p] != n) return 0;
    for (int i = 0; i < n; i++) if ((unsigned char)M[p + 1 + i] != b[i]) return 0;
    return 1;
}
static cell global_value(const char *name) {
    char src[128]; snprintf(src, sizeof src, "[ %s ]", name);
    int perr = 0; cell p = r0_s1_parse(src, &perr); if (perr) return R0_NONE;
    int n = r0_s1_run_persistent(p); return n >= 1 ? r0_s1_result(0, n) : R0_NONE;
}

int main(int argc, char **argv) {
    if (argc > 1) root = argv[1];
    for (int i = 0; i < 256; i++) all256[i] = (unsigned char)i;
    for (int i = 0; i < 600; i++) many[i] = (unsigned char)(i * 7 + 3);
    memset(n63, 'q', 63); n63[63] = 0; memset(n64, 'q', 64); n64[64] = 0;
    char src256[4096], src511[4096], src63[128];
    { char *t = text_of_bytes("[ keep mk-string [", all256, 256, " ] ]"); strcpy(src256, t); free(t); }
    { char *t = text_of_bytes("[ keep mk-string [", many, 511, " ] ]"); strcpy(src511, t); free(t); }
    snprintf(src63, sizeof src63, "[ %s ]", n63);

    printf("== builder vs parser: identical programs\n");
    same("io/reply open", "[ t/reply 7 'ok 3 9 ]", c_open);
    same("io/reply read (s/+ chain)", "[ t/reply 8 'ok s/+ mk-string [ 1 2 3 ] mk-string [ 4 5 ] 0 ]", c_read);
    same("io/reply error", "[ t/reply 9 'denied 0 0 ]", c_err);
    same("http dispatch", "[ t/dispatch 3 mk-string [ 71 69 84 ] mk-string [ 47 ] mk-string [ ] mk-string [ ] reduce [ mk-string [ 104 ] mk-string [ 118 ] ] ]", c_http);
    same("G1A dispatch", "[ current-event: 'start current-value: mk-string [ 104 105 ] do do-event ]", c_g1a);
    same("all 256 byte values", src256, c_256);
    same("511 bytes (the parser's block limit)", src511, c_511);
    same("integers, native range ends", "[ keep 0 -1 42 576460752303423487 -576460752303423488 ]", c_ints);
    same("VOCAB-1 member vv/ping", "[ vv/ping ]", c_member);
    same("VOCAB-1 nested member vv/inner/z", "[ vv/inner/z ]", c_nested);
    same("VOCAB-1 global/keep", "[ global/keep 1 ]", c_global);
    same("VOCAB-1 'local/x", "[ keep 'local/x ]", c_local);
    same("none", "[ keep none ]", c_none);
    same("plain set-word", "[ kept: 5 ]", c_set);
    same("the word /", "[ / 6 3 ]", c_slash);
    same("63-byte name", src63, c_63);

    printf("== rejected names: same kind, no trace\n");
    both_reject("vv/nosuch (no such member)", "[ vv/nosuch ]", r_nosuch);
    both_reject("vv//x (malformed)", "[ vv//x ]", r_malform);
    both_reject("global/kept: (set past a member)", "[ global/kept: 1 ]", r_globset);
    both_reject("vv/nosuch: (set, no such member)", "[ vv/nosuch: 1 ]", r_setnone);

    printf("== builder restrictions and limits\n");
    { snap_t a; parsed("[ vv/ping: 1 ]", &a); CHECK(a.failed == 0, "vv/ping: parses (%d)", a.failed); }
    builder_only("vv/ping: (member assignment) restricted", x_setmem, R0S1_PARSE_HOST_RESTRICTED);
    builder_only("func restricted", x_func, R0S1_PARSE_HOST_RESTRICTED);
    builder_only("masm restricted", x_masm, R0S1_PARSE_HOST_RESTRICTED);
    builder_only("raw restricted", x_raw, R0S1_PARSE_HOST_RESTRICTED);
    builder_only("set restricted", x_set, R0S1_PARSE_HOST_RESTRICTED);
    builder_only("vocabulary restricted", x_vocab, R0S1_PARSE_HOST_RESTRICTED);
    builder_only("return restricted", x_return, R0S1_PARSE_HOST_RESTRICTED);
    builder_only(":kept as a word name", x_get, R0S1_PARSE_SYNTAX);
    builder_only("'kept as a word name", x_lit, R0S1_PARSE_SYNTAX);
    builder_only("kept: as a word name", x_colon, R0S1_PARSE_SYNTAX);
    builder_only("1abc", x_digit, R0S1_PARSE_SYNTAX);
    builder_only("-5", x_neg, R0S1_PARSE_SYNTAX);
    builder_only("a b", x_space, R0S1_PARSE_SYNTAX);
    builder_only("a[b", x_brack, R0S1_PARSE_SYNTAX);
    builder_only("a\"b", x_quote, R0S1_PARSE_SYNTAX);
    builder_only("a;b", x_semi, R0S1_PARSE_SYNTAX);
    builder_only("empty name", x_empty, R0S1_PARSE_SYNTAX);
    builder_only("64-byte name (the parser would truncate)", c_64, R0S1_PARSE_SYNTAX);
    builder_only("integer beyond the native range", x_bigint, R0S1_PARSE_TOO_LARGE);
    builder_only("sticky failure", x_sticky, R0S1_PARSE_HOST_RESTRICTED);
    {   /* 512 bytes: the parser refuses the literal, the builder does not */
        char *t = text_of_bytes("[ keep mk-string [", many, 512, " ] ]");
        snap_t a; parsed(t, &a); free(t);
        CHECK(a.failed == R0S1_PARSE_TOO_LARGE, "512-byte literal: parse kind %d", a.failed);
        snap_t b; r0_s1_hv h; built(c_512, &b, &h);
        CHECK(b.failed == 0, "512 bytes: builder kind %d", b.failed);
        if (!b.failed) {
            r0_s1_outcome oc; r0_s1_session_run_block(b.prog, &oc); r0_s1_hv_end(&h);
            CHECK(oc.status == R0S1_OUT_OK && string_eq(global_value("kept"), many, 512), "512 bytes: the string arrives intact");
        }
    }

    printf("== capacity failures and rollback\n");
    {   /* the loader heap */
        session(); cell l0 = M[GC_LOADER_HP]; int ns0 = nsyms_now();
        r0_s1_hv h; r0_s1_hv_begin(&h);
        size_t big = (size_t)(R0S1_HEAP_LIMIT - l0) + 16;
        unsigned char *junk = calloc(big, 1);
        cell w = r0_s1_hv_word(&h, "brand-new-word-1");
        cell b = r0_s1_hv_bytes(&h, junk, big); free(junk);
        CHECK(w != R0_NONE && b == R0_NONE && r0_s1_hv_failed(&h) == R0S1_PARSE_LOADER_EXHAUSTED, "loader exhaustion: kind %d", r0_s1_hv_failed(&h));
        r0_s1_hv_abort(&h);
        CHECK(M[GC_LOADER_HP] == l0 && nsyms_now() == ns0, "loader exhaustion: abort restores the loader and symbols");
        int fills = 0;    /* many small blocks until the loader is full */
        r0_s1_hv_begin(&h);
        while (!r0_s1_hv_failed(&h) && fills < 10000000) { r0_s1_hv_bytes(&h, many, 500); fills++; }
        CHECK(r0_s1_hv_failed(&h) == R0S1_PARSE_LOADER_EXHAUSTED, "loader filled by %d blocks: kind %d", fills, r0_s1_hv_failed(&h));
        r0_s1_hv_abort(&h);
        CHECK(M[GC_LOADER_HP] == l0, "loader filled: abort restores it");
        CHECK(run_text("[ keep 1 ]") == 0, "the session runs after the loader failures");
    }
    {   /* the symbol table */
        session(); cell l0 = M[GC_LOADER_HP]; int ns0 = nsyms_now();
        r0_s1_hv h; r0_s1_hv_begin(&h);
        int made = 0; char nm[32];
        while (!r0_s1_hv_failed(&h) && made < 1000000) { snprintf(nm, sizeof nm, "fresh-%d", made); r0_s1_hv_word(&h, nm); made++; }
        CHECK(r0_s1_hv_failed(&h) == R0S1_PARSE_SYMBOL_TABLE_FULL, "symbol table filled after %d names: kind %d", made, r0_s1_hv_failed(&h));
        r0_s1_hv_abort(&h);
        CHECK(nsyms_now() == ns0 && M[GC_LOADER_HP] == l0, "symbol table full: abort removes the %d new symbols", made - 1);
        CHECK(run_text("[ keep 2 ]") == 0, "the session runs after the symbol-table failure");
    }

    printf("== lifetime: 1,000 turns, with and without a collection in every turn\n");
    for (int gc = 0; gc <= 1; gc++) {
        session(); cell l0 = M[GC_LOADER_HP]; int ns0 = -1, moved = 0, bad = 0, changed = 0;
        unsigned char v[300];
        for (int t = 0; t < 1000; t++) {
            for (int i = 0; i < 300; i++) v[i] = (unsigned char)(t + i * 13);
            r0_s1_hv h; r0_s1_hv_begin(&h);
            cell e[3] = { r0_s1_hv_word(&h, gc ? "keep-gc" : "keep"), r0_s1_hv_word(&h, "mk-string"), r0_s1_hv_bytes(&h, v, 300) };
            cell prog = r0_s1_hv_block(&h, e, 3);
            if (r0_s1_hv_failed(&h)) { bad++; r0_s1_hv_abort(&h); continue; }
            unsigned long long before = 1469598103934665603ULL, after = before;
            for (cell a = l0; a < M[GC_LOADER_HP]; a++) before = fnv(before, (unsigned long long)M[a]);
            r0_s1_outcome oc; r0_s1_session_run_block(prog, &oc);
            for (cell a = l0; a < M[GC_LOADER_HP]; a++) after = fnv(after, (unsigned long long)M[a]);
            if (before != after) changed++;
            if (oc.status != R0S1_OUT_OK) bad++;
            r0_s1_hv_end(&h);
            if (M[GC_LOADER_HP] != l0) moved++;
            if (ns0 < 0) ns0 = nsyms_now(); else if (nsyms_now() != ns0) moved++;
        }
        cell cnt = global_value("count");
        CHECK(bad == 0 && moved == 0 && changed == 0 && cnt == mk_int(1000) && string_eq(global_value("kept"), v, 300),
              "%s: failures %d, loader/symbols moved %d, built block changed during run %d, count %ld",
              gc ? "with gc/collect twice per turn" : "plain", bad, moved, changed, (long)(cnt / 16));
    }
    {   /* nested turns: an inner turn restores only its own frontier */
        session(); cell l0 = M[GC_LOADER_HP];
        r0_s1_hv a; r0_s1_hv_begin(&a);
        cell ea[3] = { r0_s1_hv_word(&a, "keep"), r0_s1_hv_word(&a, "mk-string"), r0_s1_hv_bytes(&a, hi, 2) };
        cell pa = r0_s1_hv_block(&a, ea, 3); cell after_a = M[GC_LOADER_HP];
        r0_s1_hv b; r0_s1_hv_begin(&b);
        cell eb[2] = { r0_s1_hv_word(&b, "keep"), r0_s1_hv_int(&b, 5) }; cell pb = r0_s1_hv_block(&b, eb, 2);
        r0_s1_outcome oc; r0_s1_session_run_block(pb, &oc); r0_s1_hv_end(&b);
        CHECK(M[GC_LOADER_HP] == after_a, "nested: the inner end restores the outer turn's frontier");
        r0_s1_session_run_block(pa, &oc); r0_s1_hv_end(&a);
        CHECK(oc.status == R0S1_OUT_OK && M[GC_LOADER_HP] == l0 && string_eq(global_value("kept"), hi, 2), "nested: the outer program still runs, then its frontier is restored");
    }
    {   /* 1,000 aborted turns, each interning a new name */
        session(); cell l0 = M[GC_LOADER_HP]; int ns0 = nsyms_now(), off = 0; char nm[32];
        for (int t = 0; t < 1000; t++) {
            r0_s1_hv h; r0_s1_hv_begin(&h);
            snprintf(nm, sizeof nm, "temp-%d", t); r0_s1_hv_word(&h, nm); r0_s1_hv_bytes(&h, many, 100); r0_s1_hv_word(&h, "func");
            r0_s1_hv_abort(&h);
            if (M[GC_LOADER_HP] != l0 || nsyms_now() != ns0) off++;
        }
        CHECK(off == 0, "1,000 aborted turns: loader or symbols off after %d", off);
    }

    printf("== built and parsed programs give the same results\n");
    {
        const char *srcs[] = { "[ t/reply 8 'ok s/+ mk-string [ 1 2 3 ] mk-string [ 4 5 ] 0 ]", src256, "[ current-event: 'start current-value: mk-string [ 104 105 ] do do-event ]" };
        build_fn fns[] = { c_read, c_256, c_g1a };
        for (int k = 0; k < 3; k++) {
            char ra[2048] = "", rb[2048] = "";
            snap_t a, b; r0_s1_hv h;
            parsed(srcs[k], &a); r0_s1_outcome oa; r0_s1_session_run_block(a.prog, &oa);
            r0_s1_mold(global_value("kept"), ra, sizeof ra); cell ca = global_value("count");
            built(fns[k], &b, &h); r0_s1_outcome ob; r0_s1_session_run_block(b.prog, &ob); r0_s1_hv_end(&h);
            r0_s1_mold(global_value("kept"), rb, sizeof rb); cell cb = global_value("count");
            CHECK(oa.status == R0S1_OUT_OK && ob.status == oa.status && ca == cb && strcmp(ra, rb) == 0, "run %d: parsed and built results differ", k);
        }
    }

    printf("GLON_HOST_VALUES %s (%d checks, %d failures; profile %s, loader %ld cells)\n",
           failures ? "FAIL" : "PASS", checks, failures,
#ifdef GLON_PROFILE_NAME
           GLON_PROFILE_NAME,
#else
           "frozen 64K",
#endif
           (long)(R0S1_HEAP_LIMIT - R0S1_LOAD_BASE));
    return failures ? 1 : 0;
}
