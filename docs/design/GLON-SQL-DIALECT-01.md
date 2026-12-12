# GLON-SQL-DIALECT-01 — a parameterised SQL block dialect (design proposal)

Status: **PROPOSAL, for review. Nothing here is implemented.**
Date: 2026-12-12. Author: Claude. Branch: `web-foundation/01` (design only).
Builds on: GLON-WEB-FOUNDATION-01 WF-3 (`sqlite/run`, `sqlite/one`,
`sqlite/do` in `modules/sqlite.glon`), which stays the execution layer.
Principle applied: REBOL precedent first (`AGENTS.md`; catalogue
`viking://resources/glon/rebol-precedent/catalogue.md`).

Frozen S1 is untouched by this proposal. Two small runtime mechanisms are
proposed (§11, D1 and D2); both are outside the frozen files.

---

## 1. Summary

The proposal is one rule and three helpers.

**The rule.** A statement is a block that the *caller* reduces. Inside it,
every **literal block** is SQL syntax and every **other value** is data:

```glon
sql/one conn reduce [
    [SELECT id , username , status FROM students WHERE username =] name
    [AND status =] "active"
] func [row] [ ... ] :err
```

compiles to `SELECT id, username, status FROM students WHERE username = ? AND
status = ?` with parameters `[name "active"]`, and runs through `sqlite/one`.

- Data can only ever become a bound parameter. There is no code path that
  turns a value into SQL text, so a value cannot inject SQL — whatever it
  contains.
- SQL syntax can only come from **program source**: a fragment must be a
  loader (source) block. A block built at run time — from JSON, a request, or
  `reduce` — is refused as syntax (`'sql 'not-source`) before anything is
  prepared.
- Fragments are never evaluated. The compiler reads them as data, so an
  untrusted block cannot run code through the dialect.

**The helpers** produce branded pieces that the compiler accepts in value
positions: `sql/list values` (a parenthesised placeholder list for `IN` and
multi-row `VALUES`), `sql/ident text allowed` (a dynamic identifier, only
from a source allowlist) and `sql/part reduce [...]` (a composable
sub-statement with its own parameters).

Anything the dialect cannot express is written as today: a fixed SQL string
with `?` placeholders through WF-3's `sqlite/run`, which is already
injection-safe. The dialect is a convenience over that layer, not a
replacement.

The dialect compiles to a **backend-neutral** intermediate form (text pieces
and parameter slots). Only the backend adapter decides placeholder spelling
(`?` or `$1`), identifier quoting and execution. SQLite is the only adapter
proposed now.

## 2. REBOL precedent

Sources were read on 2026-12-12; each claim names its source. Items marked
**[unread]** could not be fetched and are not relied on.

### 2.1 REBOL/Command database access (ODBC, MySQL, Oracle)

Source: https://www.rebol.com/docs/database.html (same text at `odbc.html`).

- **Ports and schemes.** A connection port is opened from a URL —
  `open odbc://dsn`, `open mysql://host/db`, `open oracle://db`, with
  `user:password@` — or from a spec block for a DSN-less ODBC connection
  string. SQL is never sent to the connection port: `first connection` gives
  a **command port**, and several may be open at once.
- **Statements.** `insert db-port "SELECT ..."`; results by `first` (next
  row, error when empty), `pick db-port 1` (none when empty), `copy/part
  db-port 10` and `copy db-port`. Rows arrive in batches (`rows`, default 10).
- **Values.** The SQL string goes first in a block, `?` marks each value and
  the values follow in order: `insert db-port ["SELECT * FROM table1 WHERE
  (name=?)" name]`. The page does not say whether the block is reduced or how
  values are converted, and it lists ODBC positions where `?` is not allowed
  (both sides of a comparison, some `BETWEEN`/`IN` uses, aggregate arguments).
- **Catalogue as dialect.** `insert db-port ['tables]`,
  `insert db-port ['columns "table-name"]` — a lit-word selects a catalogue
  query; results are driver-dependent.
- **Transactions** are connection options (`auto-commit`, default true; then
  `insert db-port [COMMIT]` / `[ROLLBACK]`); `access 'read` refuses
  modifying statements. MySQL transactions were not supported.
- Not covered by the page: type mapping, NULL/none mapping, escaping.

### 2.2 DocKimbel (Softinnov) pure-REBOL MySQL and PostgreSQL protocols

Sources: https://www.softinnov.org/rebol/mysql.shtml (v1.2.1, 12-Jul-2008),
https://www.softinnov.org/rebol/mysql-usage.html,
https://www.softinnov.org/rebol/pgsql.shtml (v0.9.0, Feb 2003, "Alpha"),
https://www.softinnov.org/rebol/pgsql-usage.html.

- **Schemes written in REBOL** (`mysql://`, `pgsql://`), deliberately "close
  to the one proposed by REBOL/Command" but not identical: `open`, `insert`,
  `copy`, `copy/part`, `first`, `close`, plus `read mysql://host/db/table`
  shortcuts and `send-sql[/flat][/named][/raw] port data`.
- **Values.** `insert db ["INSERT INTO mybooks VALUES (?,?)" "Elan" "REBOL
  Official Guide"]`; missing values become NULL, extra values are ignored.
- **Substitution is client-side.** The guide's conversion table turns each
  value into SQL text — `none!` → `NULL`, `string!`/`binary!` →
  `'sql-escaped-string'`, dates and times to quoted text, `block!` →
  `ENUM(...)`, other types FORMed — and lists the escape table. The same
  guide shows `insert db ["DELETE FROM ?" table]`, i.e. a value used as an
  identifier. PostgreSQL uses the same `?` substitution, not `$1`.
- **Result shaping** is a driver concern: `/flat`, `/named` (field names),
  `port/locals/columns`, `matched-rows`; NULL is always `none`.

### 2.3 Cheyenne RSP

Source: https://www.cheyenne-server.org/wiki/Rsp/Db.html (2011).

- Databases are **declared by name** in configuration
  (`books mysql://user:pass/localhost/books`), opened on first use and
  pooled per worker.
- `do-sql 'books "SELECT ..."` or `do-sql 'books ["SELECT ... author=?"
  request/content/author]`; the page calls the block form what "you should be
  using ... avoiding SQL injection attacks", wrapped in `validate`.
- It works with any driver implementing the REBOL/Command port API or
  Softinnov's drivers: **the application names a database, not a driver**.

### 2.4 Ren-C ODBC (metaeducation/rebol-odbc)

Sources: https://github.com/metaeducation/rebol-odbc (README,
`ext-odbc-init.r`, `mod-odbc.c`). The design thread it cites,
https://forum.rebol.info/t/1234, **[unread]** (host did not resolve).

This is the closest precedent: a real block dialect with inline values.

- `odbc-execute statement [ INSERT INTO users (id, name, email) VALUES
  ($user-id, $(uppercase of user-name), $user-email) ]` produces
  `INSERT INTO users (id, name, email) VALUES (?, ?, ?)` with the three
  values bound.
- Bare words are emitted as SQL text; a bare GROUP! is SQL parentheses;
  commas come through as commas. **Only `$`-marked items are values:**
  `$word`, `$obj.field`, `$(expr)` become `?` parameters.
- `$[expr]` splices **text** (for identifiers such as a table name) and
  refuses TEXT! "to protect against SQL injection"; `$[<!> ...]` bypasses the
  check.
- A TEXT! in the block is literal SQL, unquoted — the source notes the
  confusion that it "looks like it has quotes".
- `?` is allowed only where a data value goes; `ORDER BY ?` and `SELECT *
  FROM ?` are documented errors.
- Binding is real ODBC binding (`SQLBindParameter`) by Rebol type; anything
  unmappable panics. NULL is the quasi-word `~null~`.

### 2.5 SQLite interfaces in the REBOL family

- **Rebol 3 (Oldes/Siskin):** https://github.com/Siskin-framework/Rebol-SQLite
  (README, `ci-test.r3`, `sqlite-scheme.reb`; "under development"). Plain
  functions `open`, `exec`, `prepare`, `step`, `reset`, `finalize`, `eval db
  [sql values...]` with `?` and `:name` placeholders, missing values NULL,
  and a WIP `sqlite:` scheme that finalizes statements on close. No SQL
  dialect.
- **Red:** https://github.com/red/code/tree/master/Library/SQLite — a small
  command dialect (`open`, `exec`, `close`) whose `query` interpolates SQL
  text; no binding.
- **REBOL 2:** https://rebol2.blogspot.com/2011/12/sqlite.html shows both a
  `btn://` port scheme and plain `sqlite-exec db reduce [sql values]`
  functions; binding behaviour **[unread]**. The rebol.org `sqlite.r`
  **[unread]** (certificate failure).

### 2.6 Pure-REBOL databases with SQL-like dialects

- **RebDB** (Dobeash): https://github.com/Dobeash/RebDB (`SQL-GUIDE.md`,
  `QUICK-START.md`). `db-select/where * my-table [find note "-3"]`,
  `db-select/where * my-table compose [date < (now/date)]`; conditions are
  REBOL expressions, values come in by `compose`/`reduce`. It evaluates
  condition blocks as REBOL code, which is safe only for trusted blocks.
- **SQL-Protocol** (public domain): only a secondary description exists
  (https://en.wikibooks.org/wiki/Rebol_Programming/Language_Features/Database:
  "an SQL like dialect and allows you to make JOINs"); source **[unread]**.

### 2.7 What Glon takes, and where it departs

| Precedent | Glon |
|---|---|
| Value-after-SQL block, `["... ?" v]` (REBOL/Command, Softinnov, Cheyenne, R3) | kept as the **fallback**: WF-3 `sqlite/run db "... ?" reduce [v]` is exactly this form |
| Inline values distinguished from SQL words (Ren-C `$v`, `$(expr)`) | kept in spirit, but the marker is **structural**: "outside a literal block" instead of a `$` sigil, because Glon's reader has no parentheses, no sigil types beyond `: '`, and cannot evaluate in the caller's context (§3) |
| Words emitted as SQL text, commas as commas, groups as parentheses (Ren-C) | kept: bare words, `,` and nested literal blocks |
| Identifier splicing guarded against text (Ren-C `$[...]`) | kept, stricter: `sql/ident` accepts text only if it equals an entry of a **source allowlist**; there is no `<!>` bypass |
| Client-side escaping and `?` as an identifier (Softinnov) | **rejected**: every backend must bind server-side; there is no escape function and a value can never be an identifier |
| Text in the block is literal SQL (Ren-C) | kept for **source** strings only, and they may not contain `?`, `;` or NUL (§4.3) |
| Ports and URL schemes; connection vs command port (REBOL/Command) | **departure**: Glon has no ports; a connection is a small record `[adapter handle]` (§6). The REBOL idea kept is that the application talks to a connection, not a driver |
| Named databases in configuration (Cheyenne) | noted for a later facility; not part of this dialect |
| Catalogue queries as dialect words (REBOL/Command `['tables]`) | not proposed; SQLite exposes `sqlite_schema`/`pragma_*` as ordinary queries |
| Transactions as port options (REBOL/Command) | **separate facility** (§7) |
| Conditions as evaluated REBOL code (RebDB) | **rejected**: fragments are never evaluated |

## 3. Glon constraints found (measured on this runtime)

Tested with `./glon` from `web-foundation/01` (scratch programs, not
committed):

1. **A callee cannot evaluate the caller's words.** A function that does
   `do` on a block from its caller that mentions a caller local halts the
   machine (a fail-stop, not a catchable SIN!). Words in a data block are
   plain WORDs (tag 2), resolved dynamically at evaluation. So a dialect
   function **cannot** look up `$id`-style markers itself, unlike REBOL,
   whose words carry their binding. Values must be produced by the caller:
   `reduce` in the caller is the only correct and cheap mechanism. Existing
   Glon already does this (`sqlite/one db "..." reduce [ ... ]` in
   `modules/session.glon`).
2. **`reduce` leaves literal blocks untouched and evaluates everything
   else.** `reduce [ [SELECT ... =] id [AND ...] st ]` gives
   `[<block> 42 <block> "active"]`: blocks keep their identity (loader
   blocks), values are evaluated left to right. This is what makes the
   structural rule possible without new syntax.
3. **No parentheses, no floats, no dates.** The reader's only delimiters are
   `[` `]`. SQL parentheses must be nested blocks; Glon values are integers,
   strings, NONE, words, blocks and closures.
4. **A string literal is two forms.** Inside a block, `"txt"` is the word
   `mk-string` followed by a block of byte integers; it becomes a string
   only when evaluated. The compiler must recognise that pair.
5. **Glon code cannot read a word's spelling.** The symbol table is
   host-side (`r0_s1_sym_name`); there is no Glon primitive that turns a
   word into a string, and S1's HOST list is frozen. Rendering bare SQL
   words therefore needs a mechanism outside S1 (D1).
6. **Glon code cannot tell a loader block from a managed one.** Both are tag
   6; the runtime distinguishes them by address (`GC_HEAP_BASE`,
   `GC_HEAP_LIMIT`), but masm exposes no such constant. The source-only rule
   needs a small predicate (D2).
7. **Symbols are a budget.** Every distinct word costs one symbol: 512 on
   the constrained profiles, 1,024 on `server`, 2,048 on `server-https`. The
   pilot Languages app's SQL uses about 52 distinct keywords and 91 other
   identifiers and functions; Worlds W5.10 about 59 and 120. Writing all of
   it as words would add roughly 140–180 symbols per application.
8. **Recursion is bounded** (~84 nested calls); string literals are at most
   512 bytes; a block holds at most 512 forms.

## 4. Proposed grammar and semantics

### 4.1 Grammar

The input is the **reduced** statement block. In EBNF over Glon values:

```ebnf
statement   = fragment , { item } ;
item        = fragment | value | piece ;
fragment    = LOADER-BLOCK of { token } ;          (* syntax; never evaluated *)
token       = sql-word | "," | "(" | ")" | integer | sql-text | group ;
                                                   (* bare "(" ")" subject to D3 *)
sql-word    = WORD whose spelling matches
              identifier ( "." identifier )?  |  operator ;
identifier  = [A-Za-z_] [A-Za-z0-9_]* ;
operator    = "=" | "<>" | "!=" | "<" | ">" | "<=" | ">=" | "+" | "-"
            | "*" | "/" | "%" | "||" ;
sql-text    = string literal (mk-string pair) without "?", ";" or NUL ;
group       = LOADER-BLOCK of { token } ;          (* rendered "( ... )" *)
value       = INT | STRING | NONE | blob ;         (* bound as one parameter *)
blob        = [ 'blob STRING ] ;                   (* WF-3's blob form *)
piece       = list | ident | part ;                (* branded, made by sql/... *)
list        = sql/list block-of-values ;           (* "(?, ?, ...)" *)
ident       = sql/ident STRING allowlist ;         (* quoted identifier *)
part        = sql/part statement ;                 (* sub-statement + params *)
```

### 4.2 Evaluation semantics

1. **Evaluation happens once, in the caller, before the dialect sees the
   block.** `reduce` evaluates each item left to right to exactly one value.
   The dialect never calls `do`, `reduce` or `values` on its input.
2. **Classification is by kind, then by provenance.** For each item of the
   reduced block:
   - a block that passes the source predicate (D2) is a fragment;
   - a block carrying the dialect's private brand is a piece;
   - `[ 'blob s ]` is a blob value;
   - an integer, string or NONE is a value;
   - anything else — a run-time block, word, closure, SIN! — fails with
     `'sql 'bad-item` before any database call.
3. **Values never become text.** A value contributes one placeholder and
   one parameter, in order. Its content is irrelevant to the compiler.
4. **Fragments are read, not run.** Tokens are rendered in order with
   single spaces; `,` renders without a preceding space; a group renders as
   `(`…`)`; integers render as decimal literals; source strings render
   verbatim. A get-word, set-word, lit-word, closure, managed block or
   unrecognised word shape fails with `'sql 'bad-token` naming its position.
5. **Two values may not be adjacent.** `... = x y` fails with
   `'sql 'adjacent-values`; use `sql/list` or a fragment between them. This
   catches a missing operator and keeps every placeholder's place explicit.
6. **A statement must start with a fragment** (`'sql 'no-sql`), and an empty
   fragment is an error.
7. **The compiled result is data.** `sql/compile reduce [...]` returns a
   branded statement holding the rendered text pieces, the placeholder
   positions and the parameter block. `sql/text st` (for the active adapter)
   and `sql/params st` make it inspectable; `sql/show st` prints both.
8. **Limits fail safely** (`'sql 'too-large`, argument = the limit): at most
   64 items, 128 tokens per fragment, 64 parameters, 4,096 bytes of SQL text
   and 8 levels of `group`/`part` nesting. All loops are `loop/while`;
   recursion depth follows nesting only, never input length. The limits are
   proposed values (D8).
9. **Execution is WF-3's.** `sql/run conn st max-rows on-rows on-error`,
   `sql/one`, `sql/do` take a compiled statement (or a reduced block, compiled
   on the spot) and call the adapter, which for SQLite is exactly
   `sqlite/run`/`one`/`do` with the rendered text and parameters. Statement
   finalisation, the row limit, exactly-once callbacks and error ordering are
   WF-3's guarantees, unchanged and not reimplemented.

### 4.3 Words or strings inside fragments

Both are allowed and mean the same thing — SQL syntax — because both can only
come from source:

```glon
[SELECT id , username FROM students WHERE status =]         ;; words (needs D1)
["SELECT id, username FROM students WHERE status ="]        ;; text
["SELECT" id , username "FROM students WHERE status ="]      ;; mixed
```

- **Words** read naturally and are checked token by token (identifier or
  operator shape), but cost symbols (§3.7) and need D1.
- **Source text** costs no symbols, needs no new mechanism, and carries
  anything SQLite accepts (`CASE`, `json_valid(...)`, `strftime('%s','now')`,
  `ON CONFLICT ... DO UPDATE`). It is not tokenised; the compiler only refuses
  `?` (placeholders are the dialect's job), `;` (one statement per call) and
  NUL. SQL string constants inside text are ordinary SQL (`'active'`).
- A Glon string **value** (outside a fragment) is always a parameter, never
  text. This is the opposite of Ren-C's TEXT! rule only in value positions;
  inside a fragment it agrees with Ren-C.

If D1 is declined, the dialect still works with text fragments only; words
can be added later without changing any program that uses text.

### 4.4 Identifiers, lists and composition

- **Fixed identifiers** are written in the fragment.
- **Dynamic identifiers** (a sort column chosen by a request parameter):
  `sql/ident sort ["username" "created_at" "status"]`. `sort` must equal one
  allowlist string exactly; the allowlist must be a source block of strings,
  each a valid identifier. The adapter quotes the result (`"username"` for
  SQLite, PostgreSQL and ODBC; `` `username` `` for MySQL). Otherwise
  `'sql 'ident-not-allowed`. Directions are fragments: `either desc? [DESC]
  [ASC]` evaluates to one of two source blocks.
- **Value lists:** `[WHERE id IN] sql/list ids` renders `(?, ?, ?)` and
  binds each element; an empty list is `'sql 'empty-list` (SQL has no empty
  `IN ()`); elements follow the value rules.
- **Reusable syntax:** a variable holding a source block is a fragment,
  because `reduce` yields the block itself: `users-cols: [id , username ,
  display_name , role , status , created_at]` and then
  `reduce [[SELECT] users-cols [FROM users WHERE id =] uid]`.
- **Sub-statements with values:** `sql/part reduce [...]` compiles a part
  and keeps its parameters; splicing it inserts its text and parameters in
  place. `sql/group` is `sql/part` rendered in parentheses, for conditions
  with values (`[WHERE] sql/group reduce [[a =] x [OR b =] y] [AND c = 1]`).
- **Optional clauses** are ordinary Glon: `either filter [ sql/part reduce
  [[AND course_id =] filter] ] [ sql/part reduce [[]] ]` — or simply two
  statements. (An empty part renders nothing.)

### 4.5 Coverage

| SQL | Dialect | Notes |
|---|---|---|
| SELECT, WHERE, JOIN … ON, ORDER BY, GROUP BY, HAVING | fragments + values | identifiers qualified as `s.id` |
| LIMIT / OFFSET | `[LIMIT 50]` or `[LIMIT] n` | a value binds; SQLite, PostgreSQL and MySQL prepared statements accept it |
| INSERT … VALUES | `[INSERT INTO t (a , b) VALUES] sql/list reduce [x y]` | multi-row: one `sql/list` per row, `,` fragments between |
| UPDATE … SET | `[UPDATE t SET a =] x [, b =] y [WHERE id =] k` | |
| DELETE | `[DELETE FROM t WHERE id =] k` | |
| RETURNING | `[... RETURNING id]` with `sql/run` or `sql/one` | `sql/do` refuses a row, as in WF-3 |
| Upsert, CASE, JSON functions, window functions | source text inside fragments | |
| Numbered parameters `?1` reused | write the value twice | the dialect numbers placeholders itself |
| Several statements, DDL migrations, `PRAGMA` | not the dialect: `sqlite/exec` or WF-3 | §7 |

## 5. Comparative examples

### 5.1 One parameterised lookup

REBOL/Command (and Softinnov, Cheyenne):

```rebol
insert db-port ["SELECT id, status FROM students WHERE username = ?" name]
row: pick db-port 1
```

Ren-C ODBC:

```rebol
odbc-execute stmt [SELECT id, status FROM students WHERE username = $name]
```

Glon today (WF-3):

```glon
sqlite/one db "SELECT id, status FROM students WHERE username = ?" reduce [ name ]
    func [row] [ ... ] :err
```

Glon proposed:

```glon
sql/one conn reduce [ [SELECT id , status FROM students WHERE username =] name ]
    func [row] [ ... ] :err
```

### 5.2 Languages: session lookup (`app.glon`, pilot-09)

Today:

```glon
"SELECT s.id,s.student_id,u.username,u.display_name,s.csrf_token,s.token_hash FROM sessions s JOIN students u ON u.id=s.student_id WHERE s.token_hash=? AND s.revoked_at IS NULL AND s.expires_at > strftime('%s','now') AND u.status='active'"
```

Proposed (words, with one text fragment for the SQLite function call):

```glon
reduce [
    [SELECT s.id , s.student_id , u.username , u.display_name , s.csrf_token , s.token_hash
     FROM sessions s JOIN students u ON u.id = s.student_id
     WHERE s.token_hash =] th
    [AND s.revoked_at IS NULL AND s.expires_at > "strftime('%s','now')" AND u.status = "'active'"]
]
```

### 5.3 Languages: teacher student list with an optional course filter

Today the statement uses `(?1='' OR l.course_id=?1)` to make the filter
optional inside one fixed string. Proposed:

```glon
filter: either = course "" [ [] ] [ sql/part reduce [ [AND l.course_id =] course ] ]
sql/run conn reduce [
    ["SELECT s.id, s.username, s.display_name,
      COALESCE(SUM(CASE WHEN l.started=1 THEN 1 ELSE 0 END),0),
      COALESCE(SUM(CASE WHEN l.completed=1 THEN 1 ELSE 0 END),0),
      COALESCE(MAX(l.updated_at),0)
      FROM students s LEFT JOIN student_lessons l ON l.student_id = s.id"]
    filter
    ["WHERE s.status = 'active' GROUP BY s.id ORDER BY s.username LIMIT 500"]
] 500 :on-rows :err
```

(`[]` is a source block, so an empty fragment-valued variable is legal as an
item; rule 6 applies only to the first item.)

### 5.4 Languages: progress upsert — stays on WF-3

The `student_lessons` upsert validates JSON with a 1 KB `CASE`/`json_type`
expression that reuses `?1` many times. The dialect could carry it as text,
but the fixed WF-3 string is clearer and already safe. **Rule of thumb:** use
the dialect when values and clauses vary; keep a fixed WF-3 string when the
statement is fixed.

### 5.5 Worlds W5.10: private-conversation group (`server.glon` 1797–1799)

Today the slug and user id are spliced into SQL text with `s/+` (safe on
review only because both are built from integers):

```glon
sql: s/+ "INSERT INTO groups(slug,name,description,created_at,created_by) VALUES('" slug
sql: s/+ sql "','Private conversation','Private conversation',strftime('%Y-%m-%dT%H:%M:%SZ','now'),"
sql: s/+ sql suid
sql: s/+ sql ") ON CONFLICT(slug) DO NOTHING"
sqlite/exec gw/users-db sql ...
```

Proposed — the safety no longer depends on how `slug` was built. `sql/list`
is enough when every column is a value; here `created_at` is an SQL
expression, so the row is written with fragments between the values:

```glon
sql/do conn reduce [
    [INSERT INTO groups (slug , name , description , created_at , created_by) VALUES (] slug
    [,] "Private conversation" [,] "Private conversation"
    [, "strftime('%Y-%m-%dT%H:%M:%SZ','now')" ,] block-at urow 0
    [) ON CONFLICT (slug) DO NOTHING]
] func [x] [ ... ] :err
```

The `(` in one fragment and the `)` in a later one are bare parenthesis
tokens, because a nested block cannot span values. Whether bare `(` and `)`
words are accepted is decision D3; without them they are written as text,
`"("` and `")"`.

### 5.6 Worlds W5.10: `users-cols` (lines 2937–2993)

Today a constant column string is joined into four statements. Proposed: the
column list is a source block reused as a fragment —

```glon
users-cols: [id , username , display_name , role , status , created_at]
sql/one conn reduce [ [SELECT] users-cols [FROM users WHERE id =] uid ] ...
```

— which the SQL construction checker no longer needs to flag.

### 5.7 Dynamic sort column

```glon
sql/run conn reduce [
    [SELECT id , username FROM students ORDER BY] sql/ident sort ["username" "created_at"]
    either = dir "desc" [ [DESC] ] [ [ASC] ]
    [LIMIT] 100
] 100 :on-rows :err
```

## 6. Backend independence

### 6.1 Layers

```text
application        sql/run conn reduce [...]
  dialect          sql/compile  -> backend-neutral statement (text pieces, slots, params)
  adapter          render placeholders and identifiers; execute
    SQLite         sqlite/run | sqlite/one | sqlite/do   (WF-3, unchanged)
    (later)        PostgreSQL, MySQL, ODBC adapters — not implemented
```

- The **compiled statement** stores text pieces and parameter *slots*, not
  `?`. The adapter renders slot *n* as `?` (SQLite, MySQL, ODBC) or `$n`
  (PostgreSQL), and quotes identifiers its own way. The same compiled
  statement can therefore be shown for, or run on, any adapter.
- A **connection** is a small branded record `[adapter handle]`. For SQLite:
  `conn: sql/sqlite db` around an open WF-3 handle. This replaces REBOL's
  connection port; there is no command port because WF-3 statements are
  prepared, run and finalized in one call.
- An **adapter** is a record of four functions: `placeholder n`,
  `quote-ident text`, `run text params max-rows on-rows on-error` and
  `do text params on-done on-error`. Nothing in the dialect names SQLite.

### 6.2 Contract every future adapter must meet

- Server-side binding for every value (PostgreSQL extended protocol, MySQL
  `COM_STMT_PREPARE`, ODBC `SQLBindParameter`). **Client-side escaping is not
  an acceptable implementation** (departure from Softinnov, §2.2).
- The same value model: INT, STRING, NONE, `[ 'blob s ]` in; rows as WF-3
  blocks out, with backend types that Glon lacks returned as tagged text
  (`[ 'real s ]`, `[ 'big-int s ]` today; e.g. `[ 'numeric s ]`,
  `[ 'timestamp s ]` for PostgreSQL).
- WF-3's lifetime guarantees: statement or cursor released on every path,
  bounded rows, exactly-once callbacks, host-side request limits.

### 6.3 What is not abstracted

SQL itself. Function names, upsert syntax, `RETURNING`, quoting rules and
type names differ between databases; REBOL/Command and Cheyenne also passed
SQL through. The dialect does not translate SQL between databases, and does
not pretend that one statement runs everywhere.

## 7. Schema and transactions: separate facilities

- **Schema (DDL, migrations)** is not part of the dialect. It is run at
  start-up from fixed source text (`sqlite/exec` or WF-3), has no values, and
  benefits from being reviewable as plain SQL. A migration facility (ordered,
  recorded, idempotent) would be its own design.
- **Transactions** need a separate design because of Glon's execution model:
  one SQLite connection is shared, many requests' callbacks are pending at
  once, and the host serialises operations in request order. A `BEGIN` from
  one handler would capture other handlers' statements queued in between. A
  correct facility must **lease the connection** (hold other requests'
  statements until `COMMIT`/`ROLLBACK`, with a time and statement bound) and
  roll back on every failure path. Current applications avoid the problem
  with single-statement atomicity (upserts, `UPDATE … RETURNING`,
  `INSERT … SELECT … WHERE NOT EXISTS`), which the dialect supports.
  REBOL/Command made transactions a connection option; Glon would make them
  an explicit, bounded scope.

## 8. Security

- **No injection through values:** values are bound, never rendered (§4.2.3),
  for every adapter (§6.2).
- **No syntax from data:** fragments must be source blocks (D2); run-time
  blocks are refused before preparation. Text in fragments is source text.
- **No evaluation of dialect input:** the compiler reads blocks as data. A
  program must still not *reduce* untrusted blocks itself; that is a general
  Glon rule, restated in the library's documentation.
- **Malformed input fails before execution**, with a SIN! naming the item,
  and no `prepare` request is issued (tested with `--sqlite-report`).
- **Identifiers from data only through an allowlist** (§4.4).
- **Limits** bound compile time, memory and parameter count (§4.2.8); the
  host's existing SQLite limits (reply size, pending requests, row limits)
  are unchanged.
- **The SQL construction checker** (WF-3) keeps flagging `s/+` joins of SQL
  text; dialect calls contain none.

## 9. Implementation and test strategy (after approval)

1. **Runtime mechanisms (D1, D2)** with their own tests and the HTTP parity
   baseline procedure, on a separate commit.
2. **`modules/sql.glon`** — compiler, `sql/list`, `sql/ident`, `sql/part`,
   `sql/group`, `sql/compile`, `sql/text`, `sql/params`, `sql/show`, the
   SQLite adapter and `sql/run`/`one`/`do`. Optional GPK-2 library (`sql`,
   requires `sqlite`, `strings-ext`, `loop`); loaded only by programs that
   name `sql/`.
3. **Tests** (`tests/sql-dialect/`):
   - golden rendering: each example in §5 compiles to the expected text and
     parameters, for the SQLite renderer and a test-only `$n` renderer (to
     keep the backend-neutral form honest without a PostgreSQL driver);
   - negative: every error in §4 fails before any `prepare` (checked with
     `--sqlite-report`), including run-time blocks in fragment positions,
     JSON-decoded blocks, words of the wrong shape, `?`/`;` in text,
     adjacent values, empty lists, an identifier outside the allowlist, and
     each limit;
   - injection corpus as values (quotes, `--`, `;`, `DROP TABLE`, NUL,
     invalid UTF-8): stored and read back unchanged;
   - equivalence: the Languages and Worlds statements of §5 return the same
     rows through the dialect as through their fixed strings;
   - resources: 10,000 compiles under `--gc-report` with no growth; nesting
     at the limit; no statement left open;
   - HTTP: 32 concurrent clients through `--http-bridge` with some malformed
     statements, as in WF-3's `sqlite_http.glon`;
   - constrained profiles: the configurator's cost record, and refusal where
     the library does not fit.
4. **No live application changes.** Adoption in Languages or Worlds is a
   later, separate decision.

## 10. Expected costs

Measured, `-O0` build, scratch stand-in compiler (text fragments, two values,
three fragments): **2,000 compiles in 2.91 s, about 1.45 ms each**, peak RSS
13 MB. For comparison, every SQLite host round trip costs about 0.7 ms at
`-O0` (WF-3), so an uncached compile roughly doubles the cost of a small
query. Most of the time is rebuilding source strings (`mk-string`) and
concatenating.

- **Plan cache (D7):** fragments are permanent loader blocks, so a compiled
  plan can be cached by the identities of its fragments and the kinds of its
  items; a hit only collects parameters. Bounded (e.g. 64 entries, LRU),
  a few KB of managed heap. Expected to bring the cost close to that of
  building the `reduce` block.
- **Code size:** estimated 2,000–4,000 loader cells and 30–50 globals for
  `sql.glon` (WF-3's `sqlite.glon` is 3,069 cells, 35 globals, 90 symbols).
  It fits the `server` profiles; the 64K constrained profile is unlikely to
  have room, and the configurator would refuse it there.
- **Symbols:** the library itself ~40. Applications pay one symbol per
  distinct SQL word written as a word (§3.7: ~140–180 for Languages or
  Worlds if written entirely as words); text fragments cost none.
- **Runtime:** D1 and D2 add a few cells of code to the runtime or the
  SQLite host module and nothing to builds that do not use them.
- Figures for `-O2`, the cache, and the real library will be measured in
  step 3 and recorded in this document.

## 11. Decisions requiring approval

| # | Decision | Recommendation |
|---|---|---|
| D1 | A mechanism for Glon code to obtain a word's spelling (needed to render bare SQL words). Options: (a) a request on the existing SQLite host bridge (no runtime change, but tied to SQLite and asynchronous); (b) a small general runtime word, e.g. `word/spelling`, outside frozen S1 | (b): it is a general mechanism ("mechanisms in the kernel"), useful beyond SQL, and keeps the dialect backend-neutral. If declined: text fragments only |
| D2 | A predicate distinguishing source (loader) blocks from run-time (managed) blocks | Approve: a read-only check against the heap bounds the runtime already uses; required for the source-only rule |
| D3 | Strings inside fragments are verbatim SQL text (refusing `?`, `;`, NUL); whether bare `(` `)` words are accepted as parentheses | Approve text; accept `(` and `)` as tokens so a parenthesis may span values |
| D4 | The call form: caller-side `reduce`, with literal blocks as syntax and everything else as data | Approve; it is forced by §3.1 and matches existing Glon practice |
| D5 | Backend-neutral compiled form and a four-function adapter record; SQLite the only adapter | Approve; no other drivers now |
| D6 | Schema/migrations and transactions are separate facilities; transactions require a connection lease | Approve; design transactions separately when an application needs one |
| D7 | Plan cache keyed by fragment identity | Approve, bounded, after measuring the uncached cost |
| D8 | Limits: 64 items, 128 tokens per fragment, 64 parameters, 4,096 bytes of text, nesting 8 | Approve as starting values; revisit with measurements |
| D9 | Library name and packaging: `modules/sql.glon`, vocabulary `sql/`, optional GPK-2 library `sql` | Approve |
| D10 | Where to implement: this branch (`web-foundation/01`, which holds WF-3) or a new branch from it | A new branch from `web-foundation/01` after WF-6, so the suspended Web Foundation work is not mixed with the dialect |

## 12. Sources

- REBOL/Command database access: https://www.rebol.com/docs/database.html
- Softinnov MySQL: https://www.softinnov.org/rebol/mysql.shtml,
  https://www.softinnov.org/rebol/mysql-usage.html
- Softinnov PostgreSQL: https://www.softinnov.org/rebol/pgsql.shtml,
  https://www.softinnov.org/rebol/pgsql-usage.html
- Cheyenne RSP databases: https://www.cheyenne-server.org/wiki/Rsp/Db.html
- Ren-C ODBC: https://github.com/metaeducation/rebol-odbc
  (`README.md`, `ext-odbc-init.r`, `mod-odbc.c`)
- Rebol 3 SQLite: https://github.com/Siskin-framework/Rebol-SQLite
- Red SQLite: https://github.com/red/code/tree/master/Library/SQLite
- REBOL 2 SQLite: https://rebol2.blogspot.com/2011/12/sqlite.html
- RebDB: https://github.com/Dobeash/RebDB
- REBOL database interfaces list:
  https://en.wikibooks.org/wiki/Rebol_Programming/Language_Features/Database
- Unread: https://forum.rebol.info/t/1234 (Ren-C dialect design thread),
  rebol.org `sqlite.r` and `sql-protocol.r`.
- Glon: `modules/sqlite.glon` (WF-3), `docs/language/spec.md` §1–§3,
  `GLON-ARCHITECTURE-MEMORY.md` §3–§4, `profiles/*.profile`,
  `docs/design/GLON-WEB-FOUNDATION-01.md` §8–§8.1.
