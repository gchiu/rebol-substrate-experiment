"""ACCT-R4: seed a 12-month database for 30 students (run with python3 -I).

usage: seed_year.py SCHEMA_SOURCE_DB OUT_DB
SCHEMA_SOURCE_DB is any database created by edu/schema (for example the
edu.db left by the 30-student workload).  Teacher "teacher1" gets the
password "teacher-pass-1" (scrypt N=16384 r=8 p=1, as edu/register).
"""
import hashlib, os, random, sqlite3, sys

random.seed(4)
src = sqlite3.connect(sys.argv[1])
ddl = [r[0] for r in src.execute(
    "SELECT sql FROM sqlite_master WHERE sql IS NOT NULL ORDER BY rowid")]
c = sqlite3.connect(sys.argv[2])
c.execute("PRAGMA journal_mode=WAL")
for d in ddl:
    c.execute(d)


def user(login, disp, role, pw):
    salt = os.urandom(16).hex()
    h = hashlib.scrypt(pw.encode(), salt=salt.encode(), n=16384, r=8, p=1,
                       dklen=32, maxmem=64 << 20).hex()
    return c.execute("INSERT INTO users(login,display,role,salt,hash,created) "
                     "VALUES (?,?,?,?,?,?)", (login, disp, role, salt, h, 0)).lastrowid


user("teacher1", "Teacher One", "teacher", "teacher-pass-1")
user("teacher2", "Teacher Two", "teacher", "teacher-pass-2")
c.execute("INSERT INTO classes(name,teacher_id) VALUES ('Cantonese 1',1)")
t0 = 1767225600
for i in range(1, 31):
    uid = c.execute("INSERT INTO users(login,display,role,salt,hash,created) "
                    "VALUES (?,?,?,?,?,?)",
                    ("student%d" % i, "Student %d" % i, "student", "00", "00", 0)).lastrowid
    c.execute("INSERT INTO enrolments VALUES (1,?,1)", (uid,))
    attempts, reviews, prog = [], [], {}
    for week in range(48):                      # 48 weeks x 5 study days
        for day in range(5):
            at = t0 + week * 604800 + day * 86400
            for k in range(30):                 # 30 attempts per study day
                lesson = "yue.l%d" % (((week * 5 + day) // 3) % 80 + 1)
                ex = "%s.e%d" % (lesson, random.randrange(10))
                ok = 1 if random.random() < 0.8 else 0
                ms = random.randrange(2000, 20000)
                attempts.append((uid, "yue-canto-1", lesson, ex, ok, ms, at + k * 40))
                p = prog.setdefault(lesson, [0, 0, 0])
                p[0] += 1; p[1] += ok; p[2] += ms
            for k in range(20):                 # 20 SM-2 reviews per study day
                reviews.append((uid, "yue.v%d" % random.randrange(600),
                                random.randrange(6), 2500, 1, 1, at + 86400, at))
    c.executemany("INSERT INTO attempts(user_id,course,lesson,exercise,correct,active_ms,at) "
                  "VALUES (?,?,?,?,?,?,?)", attempts)
    c.executemany("INSERT INTO reviews(user_id,item,quality,ef_milli,interval_days,reps,due,at) "
                  "VALUES (?,?,?,?,?,?,?,?)", reviews)
    c.executemany("INSERT INTO progress VALUES (?,?,?,?,?,?,?,?)",
                  [(uid, "yue-canto-1", l, v[0], v[1], v[2], 1 if v[0] >= 10 else 0, t0)
                   for l, v in prog.items()])
c.commit()
c.execute("PRAGMA wal_checkpoint(TRUNCATE)")
for t in ("users", "attempts", "reviews", "progress"):
    print(t, c.execute("SELECT COUNT(*) FROM " + t).fetchone()[0])
