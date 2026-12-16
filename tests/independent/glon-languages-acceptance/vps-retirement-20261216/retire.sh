#!/bin/bash
# Retire candidate-pilot-06..09: preserve all non-Git material (minus throwaway secrets), verify, then remove.
set -euo pipefail
MODE=${1:-dry}; S=/var/tmp/glon-card-accounts-stage; R=/home/graham/repos/glon-acct-r
A=$S/backups/retired-candidates-20261216; W=$(dirname "$0")
[ "$MODE" = apply ] && { mkdir -p -m 700 "$A"; }
for n in 06 07 08 09; do
  d=$S/candidate-pilot-$n; [ -d "$d" ] || { echo "$n: absent"; continue; }
  # no process may use it
  for p in /proc/[0-9]*; do c=$(readlink $p/cwd 2>/dev/null || true); case "$c" in $d*) echo "$n BUSY cwd $p"; exit 1;; esac
    ls -l $p/fd 2>/dev/null | grep -q -- "$d" && { echo "$n BUSY fd $p"; exit 1; } ; done
  man=$W/manifest-pilot-$n.txt; list=$W/keep-pilot-$n.txt; : > "$man"; : > "$list"
  while IFS= read -r f; do rel=${f#$d/}; h=$(git -C $R hash-object --no-filters "$f")
    if git -C $R cat-file -e "$h" 2>/dev/null; then where=git
    else case "$rel" in candidate.key|private-candidate-teacher.txt|*.pid|caddy-data/data/caddy/*) where=dropped-throwaway;;
         *) where=archive; printf "%s\n" "$rel" >> "$list";; esac; fi
    printf "%s %s %s %s\n" "$(sha256sum "$f" | cut -c1-64)" "$(stat -c %s "$f")" "$where" "$rel" >> "$man"
  done < <(find "$d" -type f | sort)
  for db in $(grep -E "\.db$" "$list"); do python3 -I -c "import sqlite3,sys;c=sqlite3.connect(\"file:\"+sys.argv[1]+\"?mode=ro\",uri=True);r=c.execute(\"pragma integrity_check\").fetchone()[0];print(\"  db\",sys.argv[1].split(\"/candidate-\")[1],r);sys.exit(r!=\"ok\")" "$d/$db"; done
  echo "$n: $(du -sk "$d" | cut -f1) KB; git=$(grep -c " git " "$man") archive=$(wc -l < "$list") dropped=$(grep -c " dropped-throwaway " "$man")"
  if [ "$MODE" = apply ]; then
    t=$A/candidate-pilot-$n-unique.tar.gz
    tar -czf "$t" -C "$d" -T "$list"; chmod 600 "$t"; cp "$man" "$A/"; chmod 600 "$A/$(basename "$man")"
    tar -d -z -f "$t" -C "$d" >/dev/null || { echo "$n VERIFY FAILED"; exit 1; }
    [ "$(tar -tzf "$t" | grep -v "/$" | wc -l)" = "$(wc -l < "$list")" ] || { echo "$n COUNT MISMATCH"; exit 1; }
    echo "  archived $(stat -c %s "$t") bytes, verified byte-identical"
    rm -rf -- "$d"; echo "  removed $d"
  fi
done
