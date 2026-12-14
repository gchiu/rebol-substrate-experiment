# Configuration for the TEACHER-PROGRESS-02 candidate tests. Environment only:
#   TP_BASE            candidate base URL, e.g. https://HOST:PORT (required)
#   TP_TEACHER_USER    teacher Basic user (default "teacher")
#   TP_TEACHER_PASS    teacher Basic password (required)
#   TP_SITE_USER/PASS  shared student-site Basic credentials (required for browser tests)
#   TP_STUDENTS        path of the JSON file seed.py writes with the synthetic
#                      students' passwords (mode 0600; never commit it)
import os, sys
def env(name, default=None):
    v = os.environ.get(name, default)
    if not v:
        sys.exit(f"{name} is not set; see README.md")
    return v
BASE = env("TP_BASE").rstrip("/")
TEACHER = (os.environ.get("TP_TEACHER_USER", "teacher"), env("TP_TEACHER_PASS"))
