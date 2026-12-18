#!/usr/bin/env python3
"""Browser/audio acceptance for GL-LANGUAGES-MANDARIN-RELEASE-01.

Creates an isolated disposable root from a hard-linked copy of the deployed
Pilot-12 web tree, applies the content-only Mandarin release candidate with the
real release tool, starts the isolated account app on loopback, and runs
tests/mandarin-release-01/browser_test.js with Playwright. Never modifies the
live production tree or its database.
"""
import importlib.util
import json
import os
import pathlib
import shutil
import socket
import ssl
import subprocess
import sys
import tempfile
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
DEPLOY_ROOT = pathlib.Path(os.environ.get("DEPLOY_ROOT", "/var/tmp/glon-card-accounts-stage"))
CANDIDATE = ROOT / "docs/design/mandarin-release-01/candidate"
BASELINE = ROOT / "docs/design/mandarin-release-01/baseline/production-baseline.json"
EVIDENCE = pathlib.Path(os.environ.get("MANDARIN_RELEASE_EVIDENCE",
                                       ROOT / "docs/design/mandarin-release-01/evidence"))
KEEP = os.environ.get("MANDARIN_RELEASE_KEEP", "0") == "1"
ISO = ROOT / "scripts/glon_mutable_isolation.py"
APP = ROOT / "docs/design/teacher-ui-01/candidate/app9457.glon"
NODE_TEST = pathlib.Path(os.environ.get("MANDARIN_RELEASE_BROWSER_TEST", ROOT / "tests/mandarin-release-01/browser_test.js"))

spec = importlib.util.spec_from_file_location("release_tool",
                                              ROOT / "docs/design/mandarin-release-01/deploy/mandarin_content_release.py")
tool = importlib.util.module_from_spec(spec)
sys.modules["release_tool"] = tool
spec.loader.exec_module(tool)

spec2 = importlib.util.spec_from_file_location("acct_api", ROOT / "tests/account-management-01/acceptance.py")
api = importlib.util.module_from_spec(spec2)
sys.modules["acct_api"] = api
spec2.loader.exec_module(api)


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def main():
    temp = pathlib.Path(tempfile.mkdtemp(prefix="glon-mandarin-release-browser-", dir="/var/tmp"))
    server = None
    try:
        root = temp / "root"
        root.mkdir()
        subprocess.run(["cp", "-al", str(DEPLOY_ROOT / "web"), str(root / "web")], check=True)
        subprocess.run([sys.executable, str(ISO), "ensure", str(root / "web"),
                        "--compare", str(DEPLOY_ROOT / "web")], check=True, stdout=subprocess.DEVNULL)
        # The generic isolation tool treats audio/ as immutable; isolate the
        # mutable root audio manifest explicitly before using the copy.
        rm = root / "web/audio/manifest.json"
        src_manifest = DEPLOY_ROOT / "web/audio/manifest.json"
        data = src_manifest.read_bytes()
        rm.unlink()
        rm.write_bytes(data)
        os.chmod(rm, 0o664)
        ts = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
        summary = tool.apply(str(ROOT), str(CANDIDATE), str(root), str(BASELINE), ts)
        port = free_port()
        io = temp / "private-card-accounts"
        io.mkdir()
        app_src = APP.read_text(encoding="utf-8")
        if "http/listen 9455" not in app_src:
            raise SystemExit("candidate app has no listen 9455 marker")
        app = temp / "app.glon"
        app.write_text(app_src.replace("http/listen 9455", f"http/listen {port}"), encoding="utf-8")
        server = api.Server(api.GLON_DEFAULT, port, io, app, root / "web")
        if not server.wait():
            raise SystemExit("isolated backend did not start: " + str(server.log_path))
        EVIDENCE.mkdir(parents=True, exist_ok=True)
        result_file = EVIDENCE / "browser-result.json"
        env = dict(os.environ)
        env["MANDARIN_RELEASE_BASE"] = f"https://127.0.0.1:{port}"
        env["MANDARIN_RELEASE_EVIDENCE"] = str(EVIDENCE)
        env["MANDARIN_RELEASE_RESULT"] = str(result_file)
        if pathlib.Path("/var/tmp/pw/node_modules").is_dir():
            env.setdefault("NODE_PATH", "/var/tmp/pw/node_modules")
        libdir = "/var/tmp/acct-r4-browser-libs/root/usr/lib/x86_64-linux-gnu"
        if pathlib.Path(libdir).is_dir():
            env["LD_LIBRARY_PATH"] = libdir + ((":" + env["LD_LIBRARY_PATH"]) if env.get("LD_LIBRARY_PATH") else "")
        p = subprocess.run(["node", str(NODE_TEST)], env=env, text=True,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        print(p.stdout)
        if p.returncode != 0:
            raise SystemExit("browser acceptance failed with exit %d" % p.returncode)
        result = json.loads(result_file.read_text(encoding="utf-8"))
        result["apply"] = summary
        result_file.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print("MANDARIN_RELEASE_BROWSER_ACCEPTANCE_OK checks=%s" % result.get("checks"))
        return 0
    finally:
        if server is not None:
            server.stop()
        if KEEP:
            print("kept isolated rehearsal root:", temp)
        else:
            shutil.rmtree(temp, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
