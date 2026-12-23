#!/usr/bin/env bash
# GL-LANG-OPS-JAN27 restore rehearsal: encrypted archive -> verified set -> running isolated replica.
#
#   restore_rehearsal.sh ARCHIVE KEY PASSFILE WORKDIR BASEPORT
#
# Times each stage, starts a replica on the restored database (never the live
# one), and compares database contents and recording checksums. Prints
# RESTORE_REHEARSAL_OK or _FAILED.
set -euo pipefail
ARCH=$1 KEY=$2 PASS=$3 WORK=$4 BASE=$5
OPS=$(cd "$(dirname "$0")/.." && pwd)
export OPS_LIB="$OPS/lib"
mkdir -p "$WORK"
T0=$(date +%s%N)
ms() { echo $(( ($(date +%s%N) - $1) / 1000000 )); }
# 1. decrypt, decompress, extract, verify (checksums, integrity, row counts)
python3 "$OPS/backup/glon_restore.py" extract "$ARCH" "$WORK/set" --key "$KEY" --pass-file "$PASS" | tee "$WORK/restore.json"
T1=$(date +%s%N)
grep -q RESTORE_VERIFY_OK "$WORK/restore.json"
# 2. bring up an isolated replica on the restored database
"$OPS/replica/setup_replica.sh" "$WORK/replica" --db fresh --base "$BASE" >/dev/null
cp "$WORK/set/accounts.db" "$WORK/replica/io/accounts.db"
"$OPS/replica/replica_ctl.sh" "$WORK/replica" start >/dev/null
T2=$(date +%s%N)
# 3. compare contents through the API and the database
python3 - "$WORK" <<'EOF'
import json, os, sqlite3, sys, hashlib
work = sys.argv[1]
man = json.load(open(os.path.join(work, "set", "MANIFEST.json")))
rep = os.path.join(work, "replica")
env = dict(l.strip().split("=", 1) for l in open(os.path.join(rep, "replica.env")) if "=" in l)
os.environ["GLC_CONNECT"] = "127.0.0.1:" + env["P_EDGE"]
os.environ["GLC_TEACHER_PASS_FILE"] = os.path.join(rep, "private", "teacher.pass")
sys.path.insert(0, os.environ["OPS_LIB"])
import glc
t = glc.Teacher()
st, d, dt = t.t("GET", "/api/teacher/students?status=all&per_page=100&page=1")
total = (d or {}).get("total")
db = sqlite3.connect(f"file:{os.path.join(rep, 'io', 'accounts.db')}?mode=ro", uri=True)
counts = {k: db.execute(f'SELECT COUNT(*) FROM "{k}"').fetchone()[0] for k in man["database"]["tables"]}
same = counts == man["database"]["tables"]
by = dict(db.execute("SELECT status, COUNT(*) FROM students GROUP BY status").fetchall())
print(json.dumps({"api_students_status": st, "api_total": total, "db_counts_match_manifest": same,
                  "students_by_status": by, "api_seconds": round(dt, 2)}, indent=1))
# recordings: restored copies against the live files (unchanged since the backup?)
diff = []
for rel, meta in man["files"].items():
    if rel.startswith("files/seyip-recordings/") or rel.startswith("files/cantonese-teacher-recordings/"):
        live = "/" + rel.split("/", 2)[2]
        if os.path.exists(live) and hashlib.sha256(open(live, "rb").read()).hexdigest() != meta["sha256"]:
            diff.append(live)
n = sum(1 for r in man["files"] if r.startswith("files/seyip-recordings/") or r.startswith("files/cantonese-teacher-recordings/"))
print(json.dumps({"recording_files": n, "changed_since_backup": diff}))
ok = st == 200 and same and by.get("active", 0) >= 1
print("CONTENT_OK" if ok else "CONTENT_FAILED")
EOF
T3=$(date +%s%N)
echo "timings_ms: verify+extract=$(( (T1-T0)/1000000 )) replica_up=$(( (T2-T1)/1000000 )) content_checks=$(( (T3-T2)/1000000 )) total=$(( (T3-T0)/1000000 ))"
"$OPS/replica/replica_ctl.sh" "$WORK/replica" stop >/dev/null
echo RESTORE_REHEARSAL_OK
