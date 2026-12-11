#!/bin/sh
# GLON-WEB-FOUNDATION-01 WF-3: fixtures for scripts/check-sql-construction.sh.
# The checker is a review aid; the injection regression tests are in
# tests/web-foundation/sqlite_test.py.
set -u
cd "$(dirname "$0")/../.."
F=tests/web-foundation/sql-lint
L=$F/allowlist.txt
pass=0; fail=0
ok()  { pass=$((pass + 1)); echo "  ok: $1"; }
bad() { fail=$((fail + 1)); echo "  FAIL: $1"; }
lint() { sh scripts/check-sql-construction.sh --allowlist "$L" "$@"; }

out=$(lint $F/good); r=$?
[ $r = 0 ] && ok "clean fixtures pass" || bad "clean fixtures: $out"
echo "$out" | grep -q "exception $F/good/reviewed.glon:5: slug is built only" && ok "the reviewed exception is listed with its reason" || bad "exception not listed"
for f in $F/bad/*.glon; do
    out=$(lint "$f"); r=$?
    [ $r = 1 ] && ok "flagged: $(basename "$f") ($(echo "$out" | grep -c '^FAIL') finding(s))" || bad "not flagged: $f"
done
lint $F/bad/b2_manage.glon | grep -q "non-literal username" && ok "B2 shape names the spliced value" || bad "B2 detail"
t=$(mktemp -d "${TMPDIR:-/tmp}/sql-lint.XXXXXX")
mkdir -p "$t/good"
sed 's/integer database ids/integer database ids or a name/' $F/good/reviewed.glon > "$t/good/reviewed.glon"
sed "s#$F/good/reviewed.glon#$t/good/reviewed.glon#" $L > "$t/allow.txt"
out=$(sh scripts/check-sql-construction.sh --allowlist "$t/allow.txt" "$t/good"); r=$?
[ $r = 1 ] && echo "$out" | grep -q "not reviewed" && echo "$out" | grep -q "stale entry" \
  && ok "editing a reviewed line fails (unreviewed + stale)" || bad "edited exception: $out"
printf '%s\t%s\t\n' x y > "$t/blank.txt"
out=$(sh scripts/check-sql-construction.sh --allowlist "$t/blank.txt" $F/good); r=$?
[ $r = 1 ] && ok "allowlist entry without a reviewer note fails" || bad "blank note accepted"
out=$(sh scripts/check-sql-construction.sh); r=$?
[ $r = 0 ] && ok "repository (apps examples modules demo): $(echo "$out" | tail -1)" || bad "repository: $out"
echo "SQL_LINT $([ $fail = 0 ] && echo PASS || echo FAIL) ($pass ok, $fail failed)"
[ $fail = 0 ]
