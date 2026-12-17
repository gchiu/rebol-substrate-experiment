#!/usr/bin/env python3
"""Build and start the isolated TEACHER-UI-01 preview on loopback ports 9501/9503.

Copies the accepted Pilot-12 preview web tree with immutable hardlinks, makes
all mutable files independent, adds only the new teacher page, copies the
modified candidate app (listen port changed to 9501), seeds a 1000-student
synthetic database, and starts the loopback backend + Caddy fixture. The
accepted Pilot-12 preview, candidate, live staging and production are untouched.
"""
import json
import os
import pathlib
import secrets
import shutil
import signal
import socket
import ssl
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
ACCEPTED = pathlib.Path("/var/tmp/glon-class-enrolment-01-preview")
TARGET = pathlib.Path(os.environ.get("TUI_PREVIEW_TARGET", "/var/tmp/glon-teacher-ui-01-preview"))
BACKEND_PORT = int(os.environ.get("TUI_BACKEND_PORT", "9501"))
CADDY_PORT = int(os.environ.get("TUI_CADDY_PORT", "9503"))
STUDENTS = int(os.environ.get("TUI_PREVIEW_STUDENTS", "1000"))
SEED = int(os.environ.get("TUI_PREVIEW_SEED", "20261217"))
CAND = ROOT / "docs/design/teacher-ui-01/candidate"
GLON = pathlib.Path("/var/tmp/glon-srs9-runtime/glon-o2")
WEBGLON = pathlib.Path("/var/tmp/glon-srs9-runtime/web.glon")
CADDY = pathlib.Path("/home/graham/.local/bin/caddy")
ISO = ROOT / "scripts/glon_mutable_isolation.py"
sys.path.insert(0, str(ROOT / "tests/teacher-ui-01"))
import seed_synthetic  # noqa: E402


def stop_pid_file(path):
    if path.is_file():
        try:
            pid = int(path.read_text().strip())
            os.kill(pid, signal.SIGTERM)
            for _ in range(20):
                time.sleep(0.1)
                try:
                    os.kill(pid, 0)
                except OSError:
                    break
        except Exception:
            pass
    if path.exists():
        path.unlink()


def wait_port(port, timeout=25):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            s = socket.create_connection(("127.0.0.1", port), timeout=0.4)
            s.close()
            return True
        except OSError:
            time.sleep(0.08)
    return False


def main():
    if TARGET.exists():
        stop_pid_file(TARGET / "caddy.pid")
        stop_pid_file(TARGET / "glon.pid")
        shutil.rmtree(TARGET)
    TARGET.mkdir(parents=True)
    # Shared immutable assets via hardlinks; mutable files copied independently.
    subprocess.run(["cp", "-al", str(ACCEPTED / "web"), str(TARGET / "web")], check=True)
    subprocess.run([sys.executable, str(ISO), "ensure", str(TARGET / "web"),
                    "--compare", str(ACCEPTED / "web")], check=True, stdout=subprocess.DEVNULL)
    # New page (mutable independent file).
    dst = TARGET / "web/classroom/teacher.html"
    shutil.copyfile(CAND / "web/classroom/teacher.html", dst)
    os.chmod(dst, 0o644)
    # Modified app with isolated backend port.
    app_src = (CAND / "app9457.glon").read_text(encoding="utf-8")
    if "http/listen 9455" not in app_src:
        raise SystemExit("candidate app has no expected listen port 9455")
    (TARGET / "app.glon").write_text(app_src.replace("http/listen 9455", f"http/listen {BACKEND_PORT}"),
                                      encoding="utf-8")
    os.chmod(TARGET / "app.glon", 0o600)
    # Independent TLS certificate/key copy for the isolated loopback fixture.
    shutil.copyfile(ACCEPTED / "candidate.crt", TARGET / "candidate.crt")
    shutil.copyfile(ACCEPTED / "candidate.key", TARGET / "candidate.key")
    os.chmod(TARGET / "candidate.key", 0o600)
    # New teacher credential for this isolated preview only (not committed).
    teacher_pw = "tui-" + secrets.token_urlsafe(18)
    (TARGET / "private-teacher.txt").write_text(teacher_pw + "\n", encoding="utf-8")
    os.chmod(TARGET / "private-teacher.txt", 0o600)
    teacher_hash = subprocess.check_output(
        [str(CADDY), "hash-password", "--plaintext", teacher_pw], text=True).strip()
    caddyfile = f"""{{
    admin off
    auto_https off
    servers {{
        protocols h1 h2
    }}
}}
https://127.0.0.1:{CADDY_PORT} {{
    bind 127.0.0.1
    tls {TARGET / 'candidate.crt'} {TARGET / 'candidate.key'}
    request_body {{
        max_size 12KB
    }}
    request_header -X-Glon-Teacher
    redir / /classroom/teacher.html permanent
    handle /api/teacher/* {{
        basic_auth {{
            teacher {teacher_hash}
        }}
        reverse_proxy https://127.0.0.1:{BACKEND_PORT} {{
            header_up X-Glon-Teacher "1"
            header_up -X-Forwarded-For
            transport http {{
                tls_insecure_skip_verify
            }}
        }}
    }}
    handle /api/* {{
        reverse_proxy https://127.0.0.1:{BACKEND_PORT} {{
            header_up -X-Forwarded-For
            transport http {{
                tls_insecure_skip_verify
            }}
        }}
    }}
    handle /classroom/* {{
        basic_auth {{
            teacher {teacher_hash}
        }}
        root * {TARGET / 'web'}
        file_server
    }}
    handle /author/* {{
        basic_auth {{
            teacher {teacher_hash}
        }}
        root * {TARGET / 'web'}
        file_server
    }}
    handle {{
        root * {TARGET / 'web'}
        file_server
        encode gzip
    }}
    log {{
        output file {TARGET / 'access.log'}
        format filter {{
            wrap json
            fields {{
                request>headers>Cookie delete
                request>headers>Authorization delete
                request>headers>X-Csrf-Token delete
                resp_headers>Set-Cookie delete
            }}
        }}
    }}
}}
"""
    (TARGET / "Caddyfile").write_text(caddyfile, encoding="utf-8")
    os.chmod(TARGET / "Caddyfile", 0o600)
    # Synthetic 1000-student database (disposable, isolated).
    priv = TARGET / "private-card-accounts"
    priv.mkdir()
    meta = seed_synthetic.create_db(priv / "accounts.db", STUDENTS, seed=SEED)
    (TARGET / "synthetic-meta.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    os.chmod(TARGET / "synthetic-meta.json", 0o644)
    # Start backend.
    log = open(TARGET / "server.log", "a+")
    p = subprocess.Popen(
        [str(GLON), "--http-bridge", "--host-bridge", "native",
         "--http-cert", str(ROOT / "tests/https-g1/.cert/server.pem"),
         "--http-bind", "127.0.0.1", "--http-max-body", "12288",
         "--http-threads", "32", "--http-max-requests", "100000",
         "--http-root", str(TARGET / "web"), "--io-root", str(priv),
         "--allow-file-read", "--allow-file-write",
         str(WEBGLON), str(TARGET / "app.glon")],
        cwd=str(priv), stdout=log, stderr=subprocess.STDOUT, text=True, start_new_session=True)
    if not wait_port(BACKEND_PORT, 25):
        raise SystemExit("teacher-ui backend did not listen; see " + str(TARGET / "server.log"))
    (TARGET / "glon.pid").write_text(str(p.pid) + "\n", encoding="utf-8")
    # Validate and start Caddy fixture.
    v = subprocess.run([str(CADDY), "validate", "--config", str(TARGET / "Caddyfile"),
                        "--adapter", "caddyfile"], text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if v.returncode != 0:
        raise SystemExit("Caddyfile validation failed: " + v.stdout)
    clog = open(TARGET / "caddy.log", "a+")
    c = subprocess.Popen([str(CADDY), "run", "--config", str(TARGET / "Caddyfile"),
                          "--adapter", "caddyfile"], cwd=str(TARGET), stdout=clog,
                         stderr=subprocess.STDOUT, text=True, start_new_session=True)
    if not wait_port(CADDY_PORT, 20):
        raise SystemExit("teacher-ui Caddy did not listen; see " + str(TARGET / "caddy.log"))
    (TARGET / "caddy.pid").write_text(str(c.pid) + "\n", encoding="utf-8")
    # Verify isolation after adding the new page.
    iso = subprocess.run([sys.executable, str(ISO), "check", str(TARGET / "web"),
                          "--compare", str(ACCEPTED / "web")], text=True,
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if iso.returncode != 0:
        raise SystemExit("isolated preview web tree failed mutable isolation check: " + iso.stdout)
    info = {
        "internalPreviewUrl": f"https://127.0.0.1:{CADDY_PORT}/classroom/teacher.html",
        "internalRootUrl": f"https://127.0.0.1:{CADDY_PORT}/",
        "teacherFile": str(TARGET / "private-teacher.txt"),
        "backendPort": BACKEND_PORT, "caddyPort": CADDY_PORT,
        "previewRoot": str(TARGET), "syntheticMeta": str(TARGET / "synthetic-meta.json"),
        "students": STUDENTS,
        "isolation": json.loads(iso.stdout),
    }
    (TARGET / "preview-info.json").write_text(json.dumps(info, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(info, indent=2))


if __name__ == "__main__":
    main()
