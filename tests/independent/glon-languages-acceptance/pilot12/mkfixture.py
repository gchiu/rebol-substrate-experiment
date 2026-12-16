#!/usr/bin/env python3
"""Install DeepSeek's synthetic, contract-valid tutorial fixture into a stack's repo copy
(never into a committed candidate). Used only to deploy the candidate for targeted tests
and to show whether the validator accepts a fixture.
usage: mkfixture.py REPO_ROOT"""
import ast, hashlib, json, pathlib, struct, sys, zlib
root = pathlib.Path(sys.argv[1])
src = (root / "tests/class-enrolment-01/rollback_rehearsal.py").read_text()
tree = ast.parse(src)
code = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in ("sha256", "make_png", "write_tutorial_package")]
ns = {"hashlib": hashlib, "json": json, "pathlib": pathlib, "struct": struct, "zlib": zlib}
exec(compile(ast.Module(body=code, type_ignores=[]), "fixture", "exec"), ns)
NEW = "20261216-srs9-pilot-12"; c = root / "docs/design/class-enrolment-01/candidate/web"
ns["write_tutorial_package"](c / "student", "en", "en", NEW, "tut-20261216p12",
                             "GL-LANGUAGES-PILOT-12 synthetic tutorial: class, supplementary, password")
ns["write_tutorial_package"](c / "courses/mandarin/student", "zh", "zh", NEW, "tut-20261216p12-zh",
                             "GL-LANGUAGES-PILOT-12 简明中文教程（合成测试）",
                             {"language": "zh-Hans", "narration": {"voice": "zh-CN-XiaoxiaoNeural", "rate": "-5%", "lang": "zh"}})
print("synthetic fixture installed (NOT a release tutorial)")
