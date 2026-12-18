#!/usr/bin/env python3
"""Build the integrated Mandarin-instruction Cantonese edition at /courses/mandarin/.

This extends the accepted GL-LANGUAGES-MANDARIN-01/02 preview into the Pilot-12
account application. It reuses the four existing Mandarin lessons, their shared
Cantonese target recordings and the accepted Mandarin narration MP3s; it does
not expand the beginner curriculum.

The edition is a small mutable shell (Simplified-Chinese student UI, localized
account/cloud client, lesson bundles, metadata) plus immutable shared assets
hard-linked from the target web root (WASM, libs, fonts, character data and the
80 shared Cantonese recordings). The 173 accepted Mandarin narration MP3s are
copied from the repository's existing narration source. Mutable files always
have independent inodes; shared assets are hard links.

Usage (preview, candidate shell snapshot, or deploy staging tree):
  python3 tools/build_mandarin_edition.py --web-root WEB_ROOT \
      --candidate-shell-out /path/to/candidate/web/courses/mandarin
  python3 tools/build_mandarin_edition.py --web-root NEW_WEB --install-assets-only
"""
import argparse
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import time

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parents[2]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import build_mandarin_preview as base  # noqa: E402

CARD_LESSONS = HERE.parent
MANDARIN = CARD_LESSONS / "mandarin"
MANDARIN_UI = MANDARIN / "ui"
NARRATION_AUDIO = MANDARIN / "audio" / "narration"
DEFAULT_INDEX_TEMPLATE = REPO / "integrations" / "glon-languages" / "student" / "mandarin-index.html"
EDITION_PATH = "/courses/mandarin/"
COURSE_ID = "yue-for-mandarin-01"
RELEASE_ID = "GL-LANGUAGES-MANDARIN-RELEASE-01"
CANDIDATE_EXCLUDE_DIRS = {"fonts", "characters", "libs"}
CANDIDATE_EXCLUDE_FILES = {"glon.wasm", "glon-constrained.wasm"}


def write_text(path, text, mode=0o644):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    path.chmod(mode)


def write_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def copy_independent(src, dst):
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dst)
    try:
        os.chmod(dst, 0o644)
    except OSError:
        pass


def hardlink_file(src, dst):
    dst.parent.mkdir(parents=True, exist_ok=True)
    os.link(src, dst)


def link_tree(src, dst):
    for base_dir, dirs, files in os.walk(src):
        rel = pathlib.Path(base_dir).relative_to(src)
        (dst / rel).mkdir(parents=True, exist_ok=True)
        for name in files:
            s = pathlib.Path(base_dir) / name
            d = dst / rel / name
            if d.exists() or d.is_symlink():
                d.unlink()
            os.link(s, d)


def apply_pairs(text, pairs, label, allow_missing=()):
    missing = []
    seen_old = set()
    for old, new in pairs:
        if old == new or old in seen_old:
            continue
        seen_old.add(old)
        if old not in text:
            if old in allow_missing:
                continue
            missing.append(old)
            continue
        text = text.replace(old, new)
    if missing:
        raise ValueError(f"{label}: localization sources missing ({len(missing)}): " +
                         "; ".join(repr(x[:120]) for x in missing[:8]))
    return text


# Candidate/Pilot-12 app.js adds account, editon-mismatch and offline/account
# status wording.  The Mandarin edition localizes these in addition to the
# accepted MAR-01/02 Simplified-Chinese player wording.
APP_ACCOUNT_REPLACEMENTS = [
    ("panel.innerHTML = '<div class=\"locked-note\"><h2>No class assigned</h2><p>No class is assigned to this account. Ask your teacher to add you to a class. Your lessons, review cards and progress are hidden until you have an active class.</p><p class=\"fine\">You do not need to choose a language or course; your teacher controls your class.</p></div>';",
     "panel.innerHTML = '<div class=\"locked-note\"><h2>尚未分配班级</h2><p>此账户尚未分配班级。请联系老师将你加入班级。在获得有效班级之前，课程、复习卡片和学习进度都会隐藏。</p><p class=\"fine\">你无需选择语言或课程；老师会为你分配班级。</p></div>';"),
    ("labels = list.map((c) => (c.kind === \"primary\" ? \"Primary class: \" : \"Supplementary self-study: \") + (c.courseTitle || c.courseId) + (c.editionPath ? \" (\" + c.editionPath + \")\" : \"\")).join(\" · \");",
     "labels = list.map((c) => (c.kind === \"primary\" ? \"主修班级：\" : \"补充自学：\") + (c.courseTitle || c.courseId) + (c.editionPath ? \" (\" + c.editionPath + \")\" : \"\")).join(\" · \");"),
    ("const title = esc(acc.courseTitle || acc.courseId || \"your class edition\");",
     "const title = esc(acc.courseTitle || acc.courseId || \"你的课程版本\");"),
    ("panel.innerHTML = '<div class=\"locked-note\"><h2>Class editions</h2><p>Your authorised course editions: ' + esc(labels) + '. Open your class or supplementary edition to study.</p><p class=\"fine\">Progress from another edition is hidden on this page.</p></div>';",
     "panel.innerHTML = '<div class=\"locked-note\"><h2>课程版本</h2><p>你已获授权的课程版本：' + esc(labels) + '。请打开你的班级或补充课程版本开始学习。</p><p class=\"fine\">其他版本的学习进度不会显示在此页面。</p></div>';"),
    ("const path = acc.editionPath ? ' Open <strong>' + esc(acc.editionPath) + '</strong> to study.' : ' Open your class edition to study.';",
     "const path = acc.editionPath ? ' 请打开 <strong>' + esc(acc.editionPath) + '</strong> 开始学习。' : ' 请打开你的课程版本开始学习。';"),
    ("panel.innerHTML = '<div class=\"locked-note\"><h2>Class edition</h2><p>Your class is assigned to ' + title + ' (' + esc(acc.courseId) + ').' + path + '</p><p class=\"fine\">Progress from another edition is hidden on this page.</p></div>';",
     "panel.innerHTML = '<div class=\"locked-note\"><h2>课程版本</h2><p>你的班级已分配至 ' + title + ' (' + esc(acc.courseId) + ')。' + path + '</p><p class=\"fine\">其他版本的学习进度不会显示在此页面。</p></div>';"),
    ("panel.innerHTML = '<div class=\"locked-note\"><h2>Change temporary password</h2><p>You are signed in, but your lessons, review cards and progress are hidden until you choose a new password. Use the <strong>Change temporary password</strong> panel on this page.</p><p class=\"fine\">Your saved progress and any unsynchronised changes on this device are kept.</p></div>';",
     "panel.innerHTML = '<div class=\"locked-note\"><h2>修改临时密码</h2><p>你已登录，但在选择新密码之前，课程、复习卡片和学习进度都会隐藏。请使用本页的<strong>修改临时密码</strong>面板。</p><p class=\"fine\">你已保存的学习进度和此设备上尚未同步的更改都会保留。</p></div>';"),
    ("panel.innerHTML = '<div class=\"locked-note\"><h2>Sign in to study</h2><p>Your lessons, review cards and progress are hidden until you sign in. Use the <strong>Cloud account</strong> panel on this page.</p><p class=\"fine\">On a shared computer, use your own browser profile or sign out when you finish.</p></div>';",
     "panel.innerHTML = '<div class=\"locked-note\"><h2>登录后学习</h2><p>登录后才会显示课程、复习卡片和学习进度。请使用本页的<strong>云账户</strong>面板登录。</p><p class=\"fine\">在共用电脑上，请使用自己的浏览器配置文件，并在使用完毕后退出登录。</p></div>';"),
    ("if (area) area.innerHTML = acc && acc.mustChangePassword\n      ? \"<p class='fine'>Change your temporary password to see your review cards. Your progress is private to your account.</p>\"\n      : \"<p class='fine'>Sign in to see your review cards. Your progress is private to your account.</p>\";",
     "if (area) area.innerHTML = acc && acc.mustChangePassword\n      ? \"<p class='fine'>修改临时密码后查看复习卡片。你的学习进度仅属于你的账户。</p>\"\n      : \"<p class='fine'>登录后查看复习卡片。你的学习进度仅属于你的账户。</p>\";"),
    ("if (accountLocked || !current) {\n    const acc = window.Cloud && Cloud.access ? Cloud.access() : null;\n    setStatus(acc && acc.mustChangePassword ? \"Change your temporary password before studying.\" : \"Sign in to study.\");\n    return;\n  }",
     "if (accountLocked || !current) {\n    const acc = window.Cloud && Cloud.access ? Cloud.access() : null;\n    setStatus(acc && acc.mustChangePassword ? \"请先修改临时密码再学习。\" : \"请登录后学习。\");\n    return;\n  }"),
    ("if (accountLocked || !current) {\n    const acc = window.Cloud && Cloud.access ? Cloud.access() : null;\n    area.innerHTML = \"<p class='fine'>\" + (acc && acc.mustChangePassword ? \"Change your temporary password to see your review cards.\" : \"Sign in to see your review cards.\") + \"</p>\";\n    return;\n  }",
     "if (accountLocked || !current) {\n    const acc = window.Cloud && Cloud.access ? Cloud.access() : null;\n    area.innerHTML = \"<p class='fine'>\" + (acc && acc.mustChangePassword ? \"修改临时密码后查看复习卡片。\" : \"登录后查看复习卡片。\") + \"</p>\";\n    return;\n  }"),
    ("finishReviewSession(area, `Review session stopped at the 5-minute limit after ${reviewSession.done} cards.`);",
     "finishReviewSession(area, `复习会话在 ${reviewSession.done} 张卡片后达到 5 分钟上限，已停止。`);"),
    ("setStatus(\"Grade not saved: \" + (err && err.message ? err.message : err));",
     "setStatus(\"评分未保存：\" + (err && err.message ? err.message : err));"),
    ("setStatus((ev && ev.detail && ev.detail.reason) || \"Sign in again to continue.\");",
     "setStatus((ev && ev.detail && ev.detail.reason) || \"请重新登录后继续。\");"),
    ("setStatus(access && access.offline ? \"Offline — progress will sync when you reconnect.\" : \"Ready\");",
     "setStatus(access && access.offline ? \"离线——重新联网后进度将同步。\" : \"准备就绪\");"),
    ("setStatus(acc && acc.mustChangePassword ? \"You are signed in. Change your temporary password before studying.\"\n      : acc && acc.unassigned ? \"No class assigned — ask your teacher.\"\n      : acc && acc.editionMismatch ? \"Class edition assigned — open your class edition to study.\"\n      : \"Signed out — sign in to study.\");",
     "setStatus(acc && acc.mustChangePassword ? \"你已登录。请先修改临时密码再学习。\"\n      : acc && acc.unassigned ? \"尚未分配班级——请联系老师。\"\n      : acc && acc.editionMismatch ? \"已分配课程版本——请打开你的课程版本学习。\"\n      : \"已退出登录——请重新登录学习。\");"),
    ("if (accountLocked || !current) { setStatus(\"Sign in to export your progress.\"); return; }",
     "if (accountLocked || !current) { setStatus(\"请登录后导出学习进度。\"); return; }"),
    ("(content.contextMeaning ? `<div class=\"fine\">Meaning: ${esc(content.contextMeaning)}</div>` : \"\");",
     "(content.contextMeaning ? `<div class=\"fine\">意思：${esc(content.contextMeaning)}</div>` : \"\");"),
    ("content.audio || \"no audio id\"", "content.audio || \"无音频编号\""),
    ("res.status);", "res.status);"),
    ("throw new Error(\"lesson bundle \" + res.status)", "throw new Error(\"课程包 \" + res.status)"),
    ("slides.push({ type: \"Review\", text: \"Review\" });", "slides.push({ type: \"Review\", text: \"复习\" });"),
    # Occasional fallback labels that can appear in legacy/progressive data.
    ("text: \"Complete sentence\"", "text: \"完成句子\""),
    ("text: \"New word · \" + surface(code - 10)", "text: \"新词 · \" + surface(code - 10)"),
    ("text: \"Recall · \" + surface(code - 20)", "text: \"回忆 · \" + surface(code - 20)"),
    ("text: \"Grammar note \" + (code - 29)", "text: \"语法说明 \" + (code - 29)"),
    ("text: \"Review · \" + surface(code - 40)", "text: \"复习 · \" + surface(code - 40)"),
    ("text: \"Build phrase \" + (code - 49)", "text: \"组句 \" + (code - 49)"),
    ("text: \"Build the sentence\"", "text: \"组装句子\""),
    ("text: \"Substitution \" + (code - 69)", "text: \"替换 \" + (code - 69)"),
    ("text: \"Adaptive review\"", "text: \"自适应复习\""),
    ("text: \"Activity\"", "text: \"活动\""),
]

# Localize the Pilot-12 account/cloud client. This is the same cloud.js logic
# as the English edition (session, sync, password, offline, privacy and
# per-course pending), with every student-facing message in Simplified Chinese.
CLOUD_REPLACEMENTS = [
    # Error translation helper for server responses.
    ("  async function api(path, options = {}) {",
     """  function trError(msg) {
    const map = {
      "invalid username or password": "用户名或密码不正确",
      "username and password required": "请输入用户名和密码",
      "login required": "请先登录",
      "too many login attempts; try again later": "登录尝试次数过多，请稍后再试",
      "too many password attempts; try again later": "密码尝试次数过多，请稍后再试",
      "too many authentication attempts from this client": "此客户端的认证尝试次数过多，请稍后再试",
      "CSRF token required": "缺少安全令牌，请刷新页面后重试",
      "invalid request origin": "请求来源无效",
      "current password is incorrect": "当前密码不正确",
      "password change required": "必须先修改密码",
      "course not assigned": "未分配该课程",
      "course required": "必须指定课程",
      "no class assigned": "尚未分配班级",
      "current password, new password and confirmation are required": "请输入当前密码并两次输入新密码",
      "new password and confirmation do not match": "两次输入的新密码不一致",
      "new password must be 8..128 bytes": "新密码必须为 8–128 字节",
      "new password must be different from current password": "新密码不能与当前密码相同",
      "stale lesson version": "课程版本已过期，请重试",
      "stale or invalid lesson save": "课程版本已过期或保存无效",
      "invalid state structure": "学习进度格式无效",
      "invalid lesson fields": "课程字段无效",
      "lesson state too large": "学习进度数据过大",
      "request body too large": "请求内容过大",
      "password changed concurrently; sign in again": "密码已被同时修改，请重新登录",
      "not found": "未找到",
      "student not found": "未找到学生",
      "unknown course": "未知课程",
      "unknown course edition": "未知课程版本",
      "forbidden": "没有权限"
    };
    const text = String(msg == null ? "" : msg);
    if (map[text]) return map[text];
    if (/^HTTP \\d+$/.test(text)) return "请求失败（" + text + "）";
    return text;
  }

  async function api(path, options = {}) {"""),
    ("      const msg = (data && data.error) || (\"HTTP \" + r.status);\n      const err = new Error(msg);\n      err.status = r.status;\n      err.code = msg;\n      err.enrolmentForbidden = r.status === 403 && /course|class|enrol|assigned/i.test(msg);",
     "      const rawMsg = (data && data.error) || (\"HTTP \" + r.status);\n      const err = new Error(trError(rawMsg));\n      err.status = r.status;\n      err.code = rawMsg;\n      err.enrolmentForbidden = r.status === 403 && /course|class|enrol|assigned/i.test(rawMsg);"),
    # Status/badge strings.
    ("    if (text === \"Synced.\") lastSyncedAt = Date.now();", "    if (text === \"已同步。\") lastSyncedAt = Date.now();"),
    ("      return { cls: \"state-none\", who: \"Not signed in\",\n        where: \"Sign in to study. Nothing is saved to an account until you sign in.\" };",
     "      return { cls: \"state-none\", who: \"未登录\",\n        where: \"登录后学习。登录前不会将任何内容保存到账户。\" };"),
    ("    if (mustChangeSession()) {\n      return { cls: \"state-local\", who: \"Signed in as \" + name,\n        where: \"Password change required before studying.\" };\n    }",
     "    if (mustChangeSession()) {\n      return { cls: \"state-local\", who: \"已登录：\" + name,\n        where: \"学习前必须先修改密码。\" };\n    }"),
    ("      return { cls: \"state-local\", who: \"Signed in as \" + name,\n        where: \"No class assigned — ask your teacher.\" };",
     "      return { cls: \"state-local\", who: \"已登录：\" + name,\n        where: \"尚未分配班级——请联系老师。\" };"),
    ("      return { cls: \"state-local\", who: \"Signed in as \" + name,\n        where: \"Authorised course \" + (e.courseTitle || e.courseId) + \". Open \" + (e.editionPath || \"your class edition\") + \".\" };",
     "      return { cls: \"state-local\", who: \"已登录：\" + name,\n        where: \"已授权课程：\" + courseLabel(e) + \"。请打开 \" + (e.editionPath || \"你的课程版本\") + \"。\" };"),
    ("    const changes = n + \" change\" + (n === 1 ? \"\" : \"s\");\n    const kept = preserved ? \" \" + preserved + \" previous-course change\" + (preserved === 1 ? \"\" : \"s\") + \" kept on this device.\" : \"\";\n    if (session.offline || offline) {\n      return { cls: \"state-local\", who: \"Signed in as \" + name + \" (offline)\",\n        where: (n ? \"Saved on this device only: \" + changes + \" will upload when you reconnect.\"\n                 : \"Saved on this device. Reconnect to check your account.\") + kept };\n    }\n    if (n) {\n      return { cls: \"state-local\", who: \"Signed in as \" + name,\n        where: \"Saved on this device, not yet in your account: uploading \" + changes + \"…\" + kept };\n    }\n    const q = quarantineSize();\n    if (q) {\n      return { cls: \"state-local\", who: \"Signed in as \" + name,\n        where: q + \" save\" + (q === 1 ? \" was\" : \"s were\") + \" rejected and kept on this device. Ask your teacher.\" + kept };\n    }\n    const at = lastSyncedAt ? \" (\" + new Date(lastSyncedAt).toLocaleTimeString([], { hour: \"2-digit\", minute: \"2-digit\" }) + \")\" : \"\";\n    return { cls: \"state-synced\", who: \"Signed in as \" + name, where: \"\\u2713 Saved to your account\" + at + kept };",
     "    const kept = preserved ? \" 已在此设备保留 \" + preserved + \" 项之前课程的更改。\" : \"\";\n    if (session.offline || offline) {\n      return { cls: \"state-local\", who: \"已登录：\" + name + \"（离线）\",\n        where: (n ? \"仅保存在此设备：重新联网后将上传 \" + n + \" 项更改。\"\n                 : \"已保存在此设备。重新联网以检查账户。\") + kept };\n    }\n    if (n) {\n      return { cls: \"state-local\", who: \"已登录：\" + name,\n        where: \"已保存在此设备，尚未保存到账户：正在上传 \" + n + \" 项更改…\" + kept };\n    }\n    const q = quarantineSize();\n    if (q) {\n      return { cls: \"state-local\", who: \"已登录：\" + name,\n        where: \"有 \" + q + \" 项保存被拒绝并保留在此设备。请联系老师。\" + kept };\n    }\n    const at = lastSyncedAt ? \"（\" + new Date(lastSyncedAt).toLocaleTimeString([], { hour: \"2-digit\", minute: \"2-digit\" }) + \"）\" : \"\";\n    return { cls: \"state-synced\", who: \"已登录：\" + name, where: \"✓ 已保存到你的账户\" + at + kept };"),
    ("    setStatus(reason || \"Signed out. Progress is hidden until you sign in.\");",
     "    setStatus(reason || \"已退出登录。重新登录前将隐藏学习进度。\");"),
    ("        lockTab(\"This tab is signed in as a different student. Sign in again to continue.\");",
     "        lockTab(\"此标签页登录的是另一位学生。请重新登录后继续。\");"),
    ("        lockTab(\"Signed out. Progress is hidden until you sign in.\");",
     "        lockTab(\"已退出登录。重新登录前将隐藏学习进度。\");"),
    ("        lockTab(\"Another student signed in on this device. Sign in again to continue.\");",
     "        lockTab(\"此设备上已有其他学生登录。请重新登录后继续。\");"),
    ("        lockTab(\"Sign in again to continue.\");", "        lockTab(\"请重新登录后继续。\");"),
    ("          ? \"Class updated. Showing this class's assigned course.\"",
     "          ? \"班级已更新。正在显示当前班级分配的课程。\""),
    ("      setStatus(\"Back online. Syncing…\");", "      setStatus(\"已重新联网，正在同步…\");"),
    # UI helper names and notice.
    ("  function authorisedCourses() {",
     """  function courseLabel(c) {
    if (!c) return "";
    if (c.courseId === "yue-for-mandarin-01") return "普通话使用者学粤语";
    if (c.courseId === "cantonese-foundations") return "粤语基础（英语课堂）";
    return c.courseTitle || c.courseId || "";
  }
  function classLabel(name) {
    if (name === "English (default)") return "英语（默认）";
    return name || "—";
  }
  function authorisedCourses() {"""),
    ("  const TEACHER_NOTICE = \"Your teacher can see your individual progress: your name, which lessons you have started and completed, and when you last studied. Your saved progress is stored on the class server and included in the teacher\\u2019s backups.\";",
     "  const TEACHER_NOTICE = \"老师可以查看你的个人学习进度：你的姓名、已开始和已完成的课程，以及最近学习时间。你保存的进度存储在班级服务器上，并包含在老师的备份中。\";"),
    # Password panel.
    ("    heading.textContent = forced ? \"Change temporary password\" : \"Change password\";",
     "    heading.textContent = forced ? \"修改临时密码\" : \"修改密码\";"),
    ("      intro.textContent = \"You must choose a new password before continuing to study.\";",
     "      intro.textContent = \"继续学习前必须选择新密码。\";"),
    ("    const cur = makeInput(\"Current password\", \"current-password\", \"current_password\", \"cloud-current-password\");\n    const np = makeInput(\"New password (8-128 bytes)\", \"new-password\", \"new_password\", \"cloud-new-password\");\n    const confirm = makeInput(\"Confirm new password\", \"new-password\", \"confirm_password\", \"cloud-confirm-password\");",
     "    const cur = makeInput(\"当前密码\", \"current-password\", \"current_password\", \"cloud-current-password\");\n    const np = makeInput(\"新密码（8–128 字节）\", \"new-password\", \"new_password\", \"cloud-new-password\");\n    const confirm = makeInput(\"确认新密码\", \"new-password\", \"confirm_password\", \"cloud-confirm-password\");"),
    ("    submit.textContent = \"Change password\";", "    submit.textContent = \"修改密码\";"),
    ("    form.append(field(\"Current password\", cur), field(\"New password\", np), field(\"Confirm new password\", confirm), submit, msg);",
     "    form.append(field(\"当前密码\", cur), field(\"新密码（8–128 字节）\", np), field(\"确认新密码\", confirm), submit, msg);"),
    ("        showMsg(\"Enter your current password and the new password twice.\", \"err\");",
     "        showMsg(\"请输入当前密码，并两次输入新密码。\", \"err\");"),
    ("        showMsg(\"New password must be 8-128 bytes.\", \"err\");",
     "        showMsg(\"新密码必须为 8–128 字节。\", \"err\");"),
    ("        showMsg(\"New password and confirmation do not match.\", \"err\");",
     "        showMsg(\"两次输入的新密码不一致。\", \"err\");"),
    ("        showMsg(\"New password must be different from your current password.\", \"err\");",
     "        showMsg(\"新密码不能与当前密码相同。\", \"err\");"),
    ("      showMsg(\"Changing password...\", \"\");", "      showMsg(\"正在修改密码…\", \"\");"),
    ("          setStatus(\"Password changed. Loading your progress...\");",
     "          setStatus(\"密码已修改。正在加载你的学习进度…\");"),
    ("        setStatus(\"Password changed. Other devices signed in to this account have been signed out.\");",
     "        setStatus(\"密码已修改。此账户在其他设备上的登录已退出。\");"),
    ("        showMsg(err && err.message ? err.message : \"Could not change password.\", \"err\");",
     "        showMsg(err && err.message ? err.message : \"无法修改密码。\", \"err\");"),
    ("      out.textContent = \"Sign out\";", "      out.textContent = \"退出登录\";"),
    # No-class / edition-mismatch panels.
    ("      who.textContent = \"Signed in as \" + (session.display_name || session.username);",
     "      who.textContent = \"已登录：\" + (session.display_name || session.username);"),
    ("      out.type = \"button\"; out.className = \"btn small\"; out.textContent = \"Sign out\"; out.onclick = logout;",
     "      out.type = \"button\"; out.className = \"btn small\"; out.textContent = \"退出登录\"; out.onclick = logout;"),
    ("      msg.textContent = \"No class assigned to this account. Ask your teacher to add you to a class. Your progress is hidden until you have an active class.\";",
     "      msg.textContent = \"此账户尚未分配班级。请联系老师将你加入班级。在获得有效班级之前，学习进度会隐藏。\";"),
    ("        msg.textContent = \"Your class is assigned to \" + (e.courseTitle || e.courseId) + \" (\" + e.courseId + \"). \";",
     "        msg.textContent = \"你的班级已分配至 \" + courseLabel(e) + \" (\" + e.courseId + \")。\";"),
    ("          link.textContent = \"Open \" + e.editionPath;", "          link.textContent = \"打开 \" + e.editionPath;"),
    ("        msg.textContent = \"Your classes use these authorised editions: \";",
     "        msg.textContent = \"你的已授权课程版本：\";"),
    ("            link.textContent = (c.kind === \"primary\" ? \"Class: \" : \"Supplementary: \") + (c.courseTitle || c.courseId) + \" (\" + c.editionPath + \")\";",
     "            link.textContent = (c.kind === \"primary\" ? \"班级：\" : \"补充：\") + courseLabel(c) + \" (\" + c.editionPath + \")\";"),
    ("            msg.append(document.createTextNode((c.kind === \"primary\" ? \"Class: \" : \"Supplementary: \") + (c.courseTitle || c.courseId)));",
     "            msg.append(document.createTextNode((c.kind === \"primary\" ? \"班级：\" : \"补充：\") + courseLabel(c)));"),
    # Signed-in panel.
    ("      who.textContent = \"Signed in as \" + (session.display_name || session.username) + (session.offline ? \" (offline)\" : \"\");",
     "      who.textContent = \"已登录：\" + (session.display_name || session.username) + (session.offline ? \"（离线）\" : \"\");"),
    ("        settings.textContent = \"Account settings\";", "        settings.textContent = \"账户设置\";"),
    ("      sync.textContent = \"Sync\";", "      sync.textContent = \"同步\";"),
    ("      out.textContent = \"Sign out\";", "      out.textContent = \"退出登录\";"),
    ("          classInfo.textContent = \"Self-study course edition: \" + (pe.courseTitle || pe.courseId);",
     "          classInfo.textContent = \"自学课程版本：\" + courseLabel(pe);"),
    ("          classInfo.textContent = \"Class: \" + ((pe && pe.className) || \"—\") + \" · Course edition: \" +\n            ((pe && (pe.courseTitle || pe.courseId)) || courseId());",
     "          classInfo.textContent = \"班级：\" + classLabel(pe && pe.className) + \" · 课程版本：\" +\n            (pe ? courseLabel(pe) : courseId());"),
    ("        classInfo.textContent = \"Authorised courses: \" + authList.length;",
     "        classInfo.textContent = \"已授权课程：\" + authList.length;"),
    ("          const prefix = c.kind === \"primary\" ? \"Primary class\" : \"Supplementary self-study\";\n          const text = prefix + \": \" + (c.kind === \"primary\" && c.className ? c.className + \" — \" : \"\") +\n            (c.courseTitle || c.courseId) + (current ? \" (current)\" : \"\");",
     "          const prefix = c.kind === \"primary\" ? \"主修班级\" : \"补充自学\";\n          const text = prefix + \"：\" + (c.kind === \"primary\" && c.className ? classLabel(c.className) + \" — \" : \"\") +\n            courseLabel(c) + (current ? \"（当前）\" : \"\");"),
    ("            link.textContent = text + \" — Open \" + c.editionPath;", "            link.textContent = text + \" — 打开 \" + c.editionPath;"),
    # Offline and login panels.
    ("      title.innerHTML = \"<strong>Offline</strong><div style='color:#5d6b82;font-size:.85rem'>\" +\n        (canUnlock\n          ? \"Continue with the account saved on this browser. Enter your password to unlock its progress.\"\n          : \"Connect to the internet to sign in. Offline progress stays hidden.\") + \"</div>\";",
     "      title.innerHTML = \"<strong>离线</strong><div style='color:#5d6b82;font-size:.85rem'>\" +\n        (canUnlock\n          ? \"使用此浏览器中保存的账户继续。输入密码以解锁学习进度。\"\n          : \"请连接网络后登录。离线进度将保持隐藏。\") + \"</div>\";"),
    ("        pass.type = \"password\"; pass.placeholder = \"Password\"; pass.autocomplete = \"current-password\"; pass.required = true;",
     "        pass.type = \"password\"; pass.placeholder = \"密码\"; pass.autocomplete = \"current-password\"; pass.required = true;"),
    ("        go.textContent = \"Unlock\"; go.className = \"btn small\";", "        go.textContent = \"解锁\"; go.className = \"btn small\";"),
    ("          setStatus(\"Unlocking...\");", "          setStatus(\"正在解锁…\");"),
    ("            setStatus(\"Password not recognised.\");", "            setStatus(\"密码不正确。\");"),
    ("            setStatus(\"Offline - progress is saved on this device and will sync when you reconnect.\");",
     "            setStatus(\"离线——学习进度保存在此设备上，重新联网后将自动同步。\");"),
    ("    title.innerHTML = \"<strong>Cloud account</strong><div style='color:#5d6b82;font-size:.85rem'>Sign in to study. Your progress is hidden until you sign in.</div>\";",
     "    title.innerHTML = \"<strong>云账户</strong><div style='color:#5d6b82;font-size:.85rem'>登录后学习。登录前将隐藏你的学习进度。</div>\";"),
    ("    user.placeholder = \"Username\"; user.autocomplete = \"username\"; user.required = true;",
     "    user.placeholder = \"用户名\"; user.autocomplete = \"username\"; user.required = true;"),
    ("    pass.type = \"password\"; pass.placeholder = \"Password\"; pass.autocomplete = \"current-password\"; pass.required = true;",
     "    pass.type = \"password\"; pass.placeholder = \"密码\"; pass.autocomplete = \"current-password\"; pass.required = true;"),
    ("    go.textContent = \"Sign in\"; go.className = \"btn small\";", "    go.textContent = \"登录\"; go.className = \"btn small\";"),
    ("      setStatus(\"Signing in...\");", "      setStatus(\"正在登录…\");"),
    ("    lockTab(\"Signed out. Progress is hidden until you sign in.\");", "    lockTab(\"已退出登录。重新登录前将隐藏学习进度。\");"),
    # Internal error/labels and sync statuses.
    ("        p = L.newProfile(\"Learner\");", "        p = L.newProfile(\"学习者\");"),
    ("        p = L.newProfile((session && (session.display_name || session.username)) || \"Learner\");",
     "        p = L.newProfile((session && (session.display_name || session.username)) || \"学习者\");"),
    ("    if (!profile) throw new Error(\"could not create a local profile\");",
     "    if (!profile) throw new Error(\"无法创建本地学习档案\");"),
    ("    throw lastError || new Error(\"sync conflict could not be resolved\");",
     "    throw lastError || new Error(\"无法解决同步冲突\");"),
    ("            setStatus(\"A rejected save was quarantined; other changes continue.\");",
     "            setStatus(\"一项被拒绝的保存已隔离；其他更改继续处理。\");"),
    ("          setStatus(\"Cloud save pending — \" + pending.size + \" change\" + (pending.size === 1 ? \"\" : \"s\") + \" will retry.\");",
     "          setStatus(\"云端保存等待中——\" + pending.size + \" 项更改将重试。\");"),
    ("    setStatus(`Cloud save pending — ${pending.size} change${pending.size === 1 ? \"\" : \"s\"} queued.`);",
     "    setStatus(`云端保存等待中——${pending.size} 项更改已排队。`);"),
    ("        ? `Synced current course. ${preservedAtStart} previous-course change${preservedAtStart === 1 ? \"\" : \"s\"} kept on this device.`\n        : (quarantineSize() ? \"Cloud: \" + quarantineSize() + \" rejected save(s) quarantined.\" : \"Synced.\"));",
     "        ? `已同步当前课程。已在此设备保留 ${preservedAtStart} 项之前课程的更改。`\n        : (quarantineSize() ? \"云端：\" + quarantineSize() + \" 项被拒绝的保存已隔离。\" : \"已同步。\"));"),
    ("    setStatus(\"Syncing…\");", "    setStatus(\"正在同步…\");"),
    ("            setStatus(\"A rejected save was quarantined; other changes continue.\");",
     "            setStatus(\"一项被拒绝的保存已隔离；其他更改继续处理。\");"),
    ("                setStatus(badgeState().where + (kept ? ` ${kept} change${kept === 1 ? \"\" : \"s\"} kept on this device.` : \"\"));",
     "                setStatus(badgeState().where + (kept ? ` 已在此设备保留 ${kept} 项更改。` : \"\"));"),
    ("                setStatus(\"Class changed; previous-course changes kept on this device.\");",
     "                setStatus(\"班级已更改；之前课程的更改已保留在此设备。\");"),
    ("              setStatus(\"Save rejected for the current class; change kept on this device. \" + e.message);",
     "              setStatus(\"当前班级的保存被拒绝；更改已保留在此设备。\" + e.message);"),
    ("            setStatus(\"Sync conflict — changes kept; retrying.\");",
     "            setStatus(\"同步冲突——更改已保留，正在重试。\");"),
    ("            setStatus(\"Cloud save pending (will retry): \" + e.message);",
     "            setStatus(\"云端保存等待中（将重试）：\" + e.message);"),
    ("          setStatus(\"Synced.\");", "          setStatus(\"已同步。\");"),
    ("          setStatus(\"Cloud: \" + quarantineSize() + \" rejected save(s) quarantined; other changes synced.\");",
     "          setStatus(\"云端：\" + quarantineSize() + \" 项被拒绝的保存已隔离；其他更改已同步。\");"),
    ("          setStatus(`Synced current course. ${preservedLeft} previous-course change${preservedLeft === 1 ? \"\" : \"s\"} kept on this device.`);",
     "          setStatus(`已同步当前课程。已在此设备保留 ${preservedLeft} 项之前课程的更改。`);"),
    ("        setStatus(\"Cloud: \" + quarantineSize() + \" rejected save(s) quarantined; other changes pending.\");",
     "        setStatus(\"云端：\" + quarantineSize() + \" 项被拒绝的保存已隔离；其他更改等待同步。\");"),
    ("        setStatus(`Cloud save pending — ${activeLeft} change${activeLeft === 1 ? \"\" : \"s\"} will retry.`);",
     "        setStatus(`云端保存等待中——${activeLeft} 项更改将重试。`);"),
    ("        setStatus(\"Still offline. Saved changes will sync when the connection returns.\");",
     "        setStatus(\"仍处于离线状态。连接恢复后，已保存的更改将自动同步。\");"),
    ("        ? `Synced current course. ${preservedLeft} previous-course change${preservedLeft === 1 ? \"\" : \"s\"} kept on this device.`\n        : \"Synced.\");",
     "        ? `已同步当前课程。已在此设备保留 ${preservedLeft} 项之前课程的更改。`\n        : \"已同步。\");"),
    ("        h.textContent = !authorisedCourses().length ? \"No class assigned\" : \"Class edition\";",
     "        h.textContent = !authorisedCourses().length ? \"尚未分配班级\" : \"课程版本\";"),
    ("        setStatus(\"Sign in to study. Progress is hidden until you sign in.\");",
     "        setStatus(\"登录后学习。登录前将隐藏学习进度。\");"),
    ("        setStatus(\"Password change required before studying.\");",
     "        setStatus(\"学习前必须先修改密码。\");"),
    ("        window.dispatchEvent(new CustomEvent(\"glon-account-locked\", { detail: { reason: \"You are signed in. Change your temporary password before studying.\" } }));",
     "        window.dispatchEvent(new CustomEvent(\"glon-account-locked\", { detail: { reason: \"你已登录。请先修改临时密码再学习。\" } }));"),
    ("        const reason = \"No class assigned. Ask your teacher to add you to a class.\";",
     "        const reason = \"尚未分配班级。请联系老师将你加入班级。\";"),
    ("          ? \"Authorised course editions: \" + list.map((c) => (c.courseTitle || c.courseId) + (c.editionPath ? \" (\" + c.editionPath + \")\" : \"\")).join(\", \") + \".\"\n          : \"Your class is assigned to \" + (e.courseTitle || e.courseId) + \". Open \" + (e.editionPath || \"your class edition\") + \".\";",
     "          ? \"已授权课程版本：\" + list.map((c) => courseLabel(c) + (c.editionPath ? \" (\" + c.editionPath + \")\" : \"\")).join(\", \") + \"。\"\n          : \"你的班级已分配至 \" + courseLabel(e) + \"。请打开 \" + (e.editionPath || \"你的课程版本\") + \"。\";"),
    ("      setStatus(activeCount ? \"Cloud progress loaded; pending changes queued.\" :\n        (quarantineSize() ? \"Cloud: \" + quarantineSize() + \" rejected save(s) quarantined.\" :\n          (preservedCount ? `Cloud progress loaded. ${preservedCount} previous-course change${preservedCount === 1 ? \"\" : \"s\"} kept on this device.` : \"Cloud progress loaded.\")));",
     "      setStatus(activeCount ? \"已加载云端进度；等待上传的更改已排队。\" :\n        (quarantineSize() ? \"云端：\" + quarantineSize() + \" 项被拒绝的保存已隔离。\" :\n          (preservedCount ? `已加载云端进度。已在此设备保留 ${preservedCount} 项之前课程的更改。` : \"已加载云端进度。\")));"),
    ("        setStatus(lastAccount() ? \"Offline. Unlock your saved progress to continue.\" : \"Offline. Connect to the internet to sign in.\");",
     "        setStatus(lastAccount() ? \"离线。请解锁已保存的学习进度以继续。\" : \"离线。请连接网络后登录。\");"),
    ("      setStatus(\"Cloud: \" + e.message);", "      setStatus(\"云端：\" + e.message);"),
    ("      lockTab(\"Another student signed in on this device. Sign in again to continue.\");",
     "      lockTab(\"此设备上已有其他学生登录。请重新登录后继续。\");"),
]


def localize_app(src_text, label="student/app.js"):
    pairs = base.APP_REPLACEMENTS + base.APP_AUDIO_REPLACEMENTS + APP_ACCOUNT_REPLACEMENTS
    # Candidate app.js no longer creates a guest profile on init; that MAR-01
    # replacement is intentionally absent.
    allow = {"current = L.newProfile(\"Learner 1\")"}
    return apply_pairs(src_text, pairs, label, allow_missing=allow)


HOST_EXTRA_REPLACEMENTS = [
    ("|| \"target language\";", "|| \"目标语言\";"),
    ("new Error(\"character animation library unavailable\")", "new Error(\"无法加载汉字笔顺动画库\")"),
    ("throw new Error(\"character data unavailable\")", "throw new Error(\"暂时无法加载汉字数据\")"),
    ("[[\"traditional\", \"Traditional\"], [\"simplified\", \"Simplified\"], [\"colloquial\", \"Colloquial Cantonese\"], [\"literary\", \"Literary\"]]",
     "[[\"traditional\", \"繁体\"], [\"simplified\", \"简体\"], [\"colloquial\", \"粤语口语\"], [\"literary\", \"书面语\"]]"),
    ("\"Component structure not documented.\"", "\"尚未记录部件结构。\""),
    ("\"Semantic–phonetic compound.\"", "\"形声字。\""),
    ("\"not documented\"", "\"未记录\""),
    ("return \"The \" + (e.semantic || \"meaning\") + \" component hints at the meaning; \" + (e.phonetic || \"the other component\") + \" gives the sound.\";",
     "return (e.semantic || \"偏旁\") + \"提示字义；\" + (e.phonetic || \"另一部件\") + \"提示读音。\";"),
    ("if (components.length) return \"Build it from \" + components.join(\" + \") + \".\";",
     "if (components.length) return \"由 \" + components.join(\" + \") + \" 组成。\";"),
    ("data.strokeDataReason || \"Verified stroke data is not available.\"", "data.strokeDataReason || \"暂无经过验证的笔顺数据。\""),
    (">Replay</button>", ">重播</button>"),
    (">Pause</button>", ">暂停</button>"),
    (">Next stroke</button>", ">下一笔</button>"),
    ("'>Stroke 0 / \"", "'>笔画 0 / \""),
    ("<strong>Semantic:</strong> ", "<strong>形旁：</strong> "),
    ("<strong>Phonetic:</strong> ", "<strong>声旁：</strong> "),
    ("<strong>Strokes:</strong> ", "<strong>笔画：</strong> "),
    ("<strong>Radical:</strong> ", "<strong>部首：</strong> "),
    ("<strong>Components:</strong> ", "<strong>部件：</strong> "),
    ("<strong>Structure:</strong> ", "<strong>结构：</strong> "),
    ("<strong>Memory aid:</strong> ", "<strong>记忆提示：</strong> "),
    ("<strong>Cantonese:</strong> ", "<strong>粤语：</strong> "),
    ("<strong>Mandarin:</strong> ", "<strong>普通话：</strong> "),
    ("<strong>Forms:</strong> ", "<strong>字形：</strong> "),
    ("Stroke graphics: ", "笔顺图形："),
    ("Character data: ", "汉字数据："),
    ("Animation: ", "动画："),
    ("Memory aids are learning mnemonics, not historical etymology; structure notes come from the character data.",
     "记忆提示仅用于学习联想，并非历史字源；结构说明来自汉字数据。"),
    ("setStatus(\"Audio muted — enable sound in Settings to listen\");", "setStatus(\"音频已静音——请在设置中开启声音后收听\");"),
    ("setStatus(\"Audio is muted — enable sound in Settings to listen\");", "setStatus(\"音频已静音——请在设置中开启声音后收听\");"),
]


def localize_host(src_text):
    # Host replacements were accepted in MAR-01/01A.  The live Pilot-11 host
    # does not include the later vocabulary practice popover strings.
    skip = {
        "'>Practice</button>",
        "'>Practice again</button>",
        "\"<div class='wp-target' style='font-size:1rem'>Say this in Cantonese</div>\"",
        "\"<div class='wp-note'>Listen, say the word aloud, then show the answer.</div>\"",
        "\"<button class='btn small' data-word-reveal>Show answer</button>\"",
        "rv.textContent = \"Answer shown\";",
    }
    pairs = [(o, n) for (o, n) in base.HOST_REPLACEMENTS if o not in skip] + HOST_EXTRA_REPLACEMENTS
    return apply_pairs(src_text, pairs, "host.js")


def render_sw(src_text, build_id):
    out, count = re.subn(r'const VERSION = "[^"]*";', f'const VERSION = "{build_id}";', src_text, count=1)
    if count != 1:
        raise ValueError("could not replace sw.js VERSION")
    out = out.replace(
        'const CACHE = "glon-static-" + VERSION;',
        'const SCOPE_PATH = new URL(self.registration.scope).pathname;\n'
        'const SCOPE_TAG = SCOPE_PATH.replace(/^\\/|\\/$/g, "").replace(/[^A-Za-z0-9._-]+/g, "_");\n'
        'const CACHE_PREFIX = SCOPE_TAG ? "glon-path-" + SCOPE_TAG + "-" : "glon-static-";\n'
        'const CACHE = CACHE_PREFIX + VERSION;', 1)
    out = out.replace('k.indexOf("glon-static-") === 0', 'k.indexOf(CACHE_PREFIX) === 0', 1)
    old_cache = """async function cacheFirst(req) {
  const c = await caches.open(CACHE);
  const key = cacheKey(req);
  const hit = await c.match(key);
  if (hit) return hit;
  const res = await fetch(req);
  if (res.ok) c.put(key, res.clone());
  return res;
}"""
    new_cache = """async function cacheFirst(req) {
  const c = await caches.open(CACHE);
  const key = cacheKey(req);
  const hit = await c.match(key);
  if (hit) return hit;
  // Media Range requests return 206, which Cache.put rejects. Fetch the
  // complete versioned resource once for small lesson audio and cache it so
  // independent Cantonese replay and narration replay remain available offline.
  const wantsRange = !!(req.headers && req.headers.has("range"));
  const fetchReq = wantsRange ? new Request(req.url, { method: "GET" }) : req;
  const res = await fetch(fetchReq);
  if (res.status === 200) {
    try { await c.put(key, res.clone()); } catch (e) {}
  }
  return res;
}"""
    if old_cache not in out:
        raise ValueError("sw.js cacheFirst block not found")
    out = out.replace(old_cache, new_cache, 1)
    if "CACHE_PREFIX" not in out or 'url.pathname === "/api"' not in out:
        raise ValueError("sw.js path-scope/API skip not applied")
    return out


def read_build_id(web_root):
    text = (web_root / "version.js").read_text(encoding="utf-8")
    m = re.search(r'__GLON_BUILD__\s*=\s*"([^"]+)"', text)
    if not m:
        raise ValueError("could not read build id from version.js")
    return m.group(1)


def narration_plan(rec, derived):
    entry = rec["entry"]
    selection = rec["selection"]
    return {
        "schema": "glon-narration-plan",
        "version": 1,
        "lessonId": entry["id"],
        "bundleHash": rec["bundleHash"],
        "goals": selection["goals"],
        "cards": derived["narrationByLesson"][entry["id"]],
    }



def build_curriculum(course_meta, lesson_records):
    curriculum_lessons = []
    total_targets = 0
    for rec in lesson_records:
        entry, selection = rec["entry"], rec["selection"]
        total_targets += len(selection["targetExpressions"])
        curriculum_lessons.append({
            "id": entry["id"], "title": entry["title"], "bundle": entry["bundle"], "label": entry["label"],
        })
    curriculum_lessons_by_id = {x["id"]: x for x in curriculum_lessons}
    if course_meta.get("units") and course_meta.get("mainUnits"):
        units = []
        for unit in course_meta["units"]:
            unit_out = {k: v for k, v in unit.items() if k != "lessonIds"}
            unit_out["lessons"] = [curriculum_lessons_by_id[lid] for lid in unit.get("lessonIds", []) if lid in curriculum_lessons_by_id]
            for lid in unit.get("lessonIds", []):
                if lid not in curriculum_lessons_by_id:
                    raise ValueError(f"curriculum unit references unknown lesson {lid}")
            units.append(unit_out)
        used = {lesson["id"] for unit in units for lesson in unit.get("lessons", [])}
        missing = [lid for lid in curriculum_lessons_by_id if lid not in used]
        if missing:
            raise ValueError(f"curriculum omits lessons: {missing}")
        return {
            "course": {
                "id": course_meta["courseId"],
                "title": course_meta["courseTitle"],
                "language": "粤语",
                "targetLanguage": "yue",
            },
            "defaultMainUnitId": course_meta.get("defaultMainUnitId", course_meta["mainUnits"][0]["id"]),
            "defaultUnitId": course_meta.get("defaultUnitId", units[0]["id"]),
            "mainUnits": course_meta["mainUnits"],
            "units": units,
            "preview": {
                "experiment": course_meta["experiment"],
                "courseId": course_meta["courseId"],
                "lessons": len(curriculum_lessons),
                "targetExpressions": total_targets,
                "narration": "Mandarin instructional narration + shared Cantonese target audio",
            },
        }
    return {
        "course": {
            "id": course_meta["courseId"],
            "title": course_meta["courseTitle"],
            "language": "粤语",
            "targetLanguage": "yue",
        },
        "defaultMainUnitId": "main-1",
        "defaultUnitId": "unit-1",
        "mainUnits": [{"id": "main-1", "number": 1, "title": course_meta["courseTitle"], "status": "preview"}],
        "units": [{
            "id": "unit-1", "mainUnitId": "main-1", "number": 1,
            "title": course_meta["unitTitle"], "status": "preview", "lessons": curriculum_lessons,
        }],
        "preview": {
            "experiment": course_meta["experiment"],
            "courseId": course_meta["courseId"],
            "lessons": len(curriculum_lessons),
            "targetExpressions": total_targets,
            "narration": "Mandarin instructional narration + shared Cantonese target audio",
        },
    }


def build_deploy_meta(course_meta, lesson_records, derived, build_id, web_root,
                      edition_path=EDITION_PATH, status="pilot-candidate", release=""):
    try:
        head = subprocess.check_output(["git", "-C", str(REPO), "rev-parse", "--short", "HEAD"], text=True).strip()
    except Exception:
        head = ""
    lesson_meta = []
    for rec in lesson_records:
        entry = rec["entry"]
        d = rec["derived"]
        lesson_meta.append({
            "id": entry["id"], "bundle": entry["bundle"], "title": entry["title"], "label": entry["label"],
            "bundleHash": rec["bundleHash"], "cards": len(rec["lesson"]["cards"]),
            "targetExpressions": len(rec["selection"]["targetExpressions"]),
            "narration": d["narrationStats"],
        })
    meta = {
        "status": status,
        "experiment": "GL-LANGUAGES-MANDARIN-03",
        "integration": "GL-LANGUAGES-MANDARIN-03",
        "build": build_id,
        "courseId": course_meta["courseId"],
        "courseTitle": course_meta["courseTitle"],
        "editionPath": edition_path,
        "lessonId": "course",
        "bundleHash": lesson_records[0]["bundleHash"],
        "lessonCards": len(lesson_records[0]["lesson"]["cards"]),
        "targetExpressions": sum(len(rec["selection"]["targetExpressions"]) for rec in lesson_records),
        "lessons": lesson_meta,
        "narration": derived["narrationStats"],
        "baseline": str(web_root),
        "sourceCommit": head,
        "builtAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    if release:
        meta["release"] = release
    return meta


def build_shell(web_root, staging, derived, lesson_records, course_meta, build_id, edition_path=EDITION_PATH):
    student = staging / "student"
    student.mkdir(parents=True, exist_ok=True)
    # Shared, account-scoped runtime modules are mutable files and therefore
    # independent copies in the edition.
    copy_independent(web_root / "student/learner.js", student / "learner.js")
    copy_independent(web_root / "student/scheduler.js", student / "scheduler.js")
    copy_independent(web_root / "student/scheduler.glon", student / "scheduler.glon")
    copy_independent(web_root / "student/style.css", student / "style.css")
    copy_independent(web_root / "style.css", staging / "style.css")
    copy_independent(web_root / "version.js", staging / "version.js")

    app_text = (web_root / "student/app.js").read_text(encoding="utf-8")
    write_text(student / "app.js", localize_app(app_text))
    cloud_text = (web_root / "student/cloud.js").read_text(encoding="utf-8")
    write_text(student / "cloud.js", apply_pairs(cloud_text, CLOUD_REPLACEMENTS, "student/cloud.js"))
    host_text = (web_root / "host.js").read_text(encoding="utf-8")
    write_text(staging / "host.js", localize_host(host_text))

    write_text(staging / "register-sw.js",
               '// Mandarin edition service worker registration (path-scoped).\n'
               '"use strict";\n'
               'if ("serviceWorker" in navigator) {\n'
               '  window.addEventListener("load", () => {\n'
               '    navigator.serviceWorker.register("/courses/mandarin/sw.js").catch((e) => {\n'
               '      if (window.console) console.log("[glon] service worker not registered: " + e.message);\n'
               '    });\n'
               '  });\n'
               '}\n')
    sw_src = (web_root / "sw.js").read_text(encoding="utf-8")
    write_text(staging / "sw.js", render_sw(sw_src, build_id))

    student_html = (REPO / "integrations/glon-languages/student/mandarin-index.html").read_text(encoding="utf-8")
    write_text(student / "index.html", student_html.replace("__BUILD__", build_id))
    preview_html = (MANDARIN_UI / "preview.html").read_text(encoding="utf-8").replace("__BUILD__", build_id)
    write_text(staging / "preview.html", preview_html)
    script_map_src = web_root / "script-map.json"
    if not script_map_src.is_file():
        raise ValueError("target web root script-map.json missing: " + str(script_map_src))
    copy_independent(script_map_src, staging / "script-map.json")
    write_text(staging / "index.html",
               "<!doctype html><html lang=\"zh-Hans\"><head><meta charset=\"utf-8\">"
               "<meta http-equiv=\"refresh\" content=\"0; url=student/\">"
               "<title>普通话使用者学粤语</title></head>"
               "<body><p><a href=\"student/\">进入课程</a></p>"
               "<script>location.replace(\"student/\");</script></body></html>\n")

    # Lesson bundles and localized card engine.
    write_json(staging / "lexicon.json", derived["lexicon"])
    cards_dir = staging / "bundles/cards"
    cards_dir.mkdir(parents=True, exist_ok=True)
    copy_independent(web_root / "bundles/cards/emit-min.glon", cards_dir / "emit-min.glon")
    prog_src = (web_root / "bundles/cards/progressive-engine.glon").read_text(encoding="utf-8")
    prog_out = prog_src
    for old, new in base.PROGRESSIVE_REPLACEMENTS:
        if old not in prog_out:
            raise ValueError(f"progressive-engine.glon missing localization source: {old!r}")
        prog_out = prog_out.replace(old, new)
    write_text(cards_dir / "progressive-engine.glon", prog_out)
    copy_independent(MANDARIN_UI / "card-engine.glon", cards_dir / "card-engine.glon")
    for rec in lesson_records:
        entry = rec["entry"]
        copy_independent(rec["lessonPath"], staging / "bundles" / (entry["bundle"] + ".glon"))
        write_json(staging / "narration" / (entry["id"] + ".json"), narration_plan(rec, derived))
        write_json(staging / "prompt-roles" / (entry["id"] + ".json"), {
            "schema": "glon-prompt-roles",
            "version": 1,
            "lessonId": entry["id"],
            "cards": [],
        })

    curriculum = build_curriculum(course_meta, lesson_records)
    write_json(staging / "student/curriculum.json", curriculum)

    write_json(staging / "audio/manifest.json", derived["manifest"])
    write_json(staging / "deploy-meta.json",
               build_deploy_meta(course_meta, lesson_records, derived, build_id, web_root,
                                 edition_path=edition_path))


def install_assets(web_root, edition_root, manifest, narration_paths=None, shared_audio_paths=None):
    """Shared immutable assets and accepted Mandarin narration audio."""
    edition_root.mkdir(parents=True, exist_ok=True)
    for name in ("glon.wasm", "glon-constrained.wasm"):
        src = web_root / name
        if not src.is_file():
            raise ValueError(f"shared asset missing: {src}")
        dst = edition_root / name
        if dst.exists() or dst.is_symlink():
            dst.unlink()
        hardlink_file(src, dst)
    for name in ("libs", "fonts", "characters"):
        src = web_root / name
        if not src.is_dir():
            raise ValueError(f"shared asset directory missing: {src}")
        dst = edition_root / name
        if dst.exists():
            shutil.rmtree(dst)
        link_tree(src, dst)
    audio_dir = edition_root / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    # Clean old audio files (immutable hard links/copies) before reinstall.
    for p in audio_dir.iterdir():
        if p.name == "manifest.json":
            continue
        if p.is_file() or p.is_symlink():
            p.unlink()
    shared = 0
    shared_copies = 0
    narration = 0
    for entry in manifest["entries"]:
        url = entry.get("url", "")
        if not url.startswith("audio/"):
            raise ValueError("unexpected audio manifest URL: " + url)
        name = url[len("audio/"):]
        if entry.get("resourceId", "").startswith("nar-zh-"):
            rid = entry.get("resourceId", "")
            src = (pathlib.Path(narration_paths[rid]) if narration_paths and rid in narration_paths
                   else NARRATION_AUDIO / name)
            if not src.is_file():
                raise ValueError("Mandarin narration source missing: " + str(src))
            size = entry.get("bytes")
            if size is not None and src.stat().st_size != int(size):
                raise ValueError(f"Mandarin narration size mismatch for {name}: {src.stat().st_size} != {size}")
            dst = audio_dir / name
            copy_independent(src, dst)
            narration += 1
        else:
            root_src = web_root / "audio" / name
            dst = audio_dir / name
            if dst.exists() or dst.is_symlink():
                dst.unlink()
            if root_src.is_file():
                hardlink_file(root_src, dst)
                shared += 1
            elif shared_audio_paths and name in shared_audio_paths and pathlib.Path(shared_audio_paths[name]).is_file():
                copy_independent(pathlib.Path(shared_audio_paths[name]), dst)
                shared_copies += 1
            else:
                raise ValueError("shared audio missing: " + str(root_src))
    return {"sharedAudioHardlinks": shared, "sharedAudioCopies": shared_copies,
            "mandarinNarrationCopies": narration}


def install_assets_only(web_root):
    edition_root = web_root / "courses" / "mandarin"
    manifest_path = edition_root / "audio" / "manifest.json"
    if not manifest_path.is_file():
        raise ValueError(f"candidate Mandarin shell missing manifest: {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    result = install_assets(web_root, edition_root, manifest)
    # Verify local shell does not have mutable symlinks/shared inodes.
    problems = verify_mutable_isolation(edition_root, web_root)
    if problems:
        raise ValueError("mutable isolation check failed: " + "; ".join(problems[:5]))
    return result


def verify_mutable_isolation(edition_root, web_root):
    sys.path.insert(0, str(REPO / "scripts"))
    import glon_mutable_isolation as iso
    # The edition lives inside the web root, so comparing against the whole
    # web root would compare the edition with itself. Check local nlink/symlink
    # rules; the deployment/preview flow also runs the full-tree check.
    res = iso.check(edition_root, [])
    return res["problems"]


def copy_shell(src_root, dst_root):
    if dst_root.exists():
        shutil.rmtree(dst_root)
    dst_root.mkdir(parents=True, exist_ok=True)
    for p, rel, is_file in _walk(src_root):
        parts = pathlib.PurePosixPath(*rel.parts)
        if parts.parts and parts.parts[0] in CANDIDATE_EXCLUDE_DIRS:
            continue
        if str(rel) in CANDIDATE_EXCLUDE_FILES:
            continue
        if is_file and p.suffix.lower() in (".mp3", ".wav"):
            continue
        dst = dst_root / rel
        if is_file:
            copy_independent(p, dst)
        else:
            dst.mkdir(parents=True, exist_ok=True)


def _walk(root):
    for base_dir, dirs, files in os.walk(root):
        b = pathlib.Path(base_dir)
        for d in list(dirs):
            dp = b / d
            if dp.is_symlink():
                yield dp, dp.relative_to(root), False
                dirs.remove(d)
        for f in files:
            p = b / f
            yield p, p.relative_to(root), True


def load_shared_audio_additions(path):
    path = pathlib.Path(path).resolve()
    addition_dir = path.parent
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("schema") != "glon-shared-audio-additions":
        raise ValueError("bad shared audio additions schema: " + str(path))
    entries = data.get("entries") or []
    files = data.get("files") or {}
    overrides = {}
    for entry in entries:
        url = entry.get("url", "")
        if not url.startswith("audio/"):
            raise ValueError("unexpected shared audio addition URL: " + url)
        name = pathlib.PurePosixPath(url).name
        src = addition_dir / name
        if not src.is_file():
            raise ValueError("shared audio addition file missing: " + str(src))
        info = files.get(name)
        if info:
            if "bytes" in info and src.stat().st_size != int(info["bytes"]):
                raise ValueError(f"shared audio addition size mismatch: {name}")
            if "sha256" in info and base.sha256_file(src) != info["sha256"]:
                raise ValueError(f"shared audio addition sha256 mismatch: {name}")
        overrides[url] = str(src)
    return entries, overrides


def candidate_shell_metadata(web_root, old_build, new_build):
    edition = web_root / "courses" / "mandarin"
    out = {}
    for rel in ("version.js", "sw.js", "preview.html", "student/index.html"):
        src = edition / rel
        if not src.is_file():
            raise ValueError(f"live Mandarin shell metadata missing: {src}")
        out[rel] = src.read_text(encoding="utf-8")
    def replace_once(text, old, new, label):
        if old not in text:
            raise ValueError(f"{label}: missing build marker for {old!r}")
        if text.count(old) != 1:
            raise ValueError(f"{label}: expected exactly one build marker for {old!r}")
        return text.replace(old, new, 1)
    out["version.js"] = replace_once(
        out["version.js"], f'window.__GLON_BUILD__ = "{old_build}";',
        f'window.__GLON_BUILD__ = "{new_build}";', "version.js")
    out["sw.js"] = replace_once(
        out["sw.js"], f'const VERSION = "{old_build}";',
        f'const VERSION = "{new_build}";', "sw.js")
    for rel in ("preview.html", "student/index.html"):
        needle = f"?v={old_build}"
        if needle not in out[rel]:
            raise ValueError(f"{rel}: missing versioned asset query for {old_build!r}")
        out[rel] = out[rel].replace(needle, f"?v={new_build}")
    return out


def write_sha256sums(root):
    rows = []
    for p in sorted(p for p in root.rglob("*") if p.is_file() and p.name != "SHA256SUMS"):
        rel = p.relative_to(root).as_posix()
        rows.append(f"{base.sha256_file(p)}  {rel}\n")
    write_text(root / "SHA256SUMS", "".join(rows))


def write_content_candidate(web_root, candidate_root, derived, course_meta, build_id,
                            edition_path=EDITION_PATH):
    lesson_records = derived["lessonRecords"]
    old_build = read_build_id(web_root)
    if old_build == build_id:
        raise ValueError("content candidate build id must differ from baseline for cache invalidation")
    candidate_root = pathlib.Path(candidate_root).resolve()
    candidate_root.parent.mkdir(parents=True, exist_ok=True)
    staging = pathlib.Path(tempfile.mkdtemp(prefix=".mandarin-candidate-", dir=str(candidate_root.parent)))
    try:
        edition = staging / "web" / "courses" / "mandarin"
        write_json(edition / "deploy-meta.json",
                   build_deploy_meta(course_meta, lesson_records, derived, build_id, web_root,
                                     edition_path=edition_path,
                                     status="content-release-candidate", release=RELEASE_ID))
        write_json(edition / "student/curriculum.json", build_curriculum(course_meta, lesson_records))
        write_json(edition / "lexicon.json", derived["lexicon"])
        write_json(edition / "audio/manifest.json", derived["manifest"])
        script_map = web_root / "script-map.json"
        if not script_map.is_file():
            raise ValueError("target web root script-map.json missing: " + str(script_map))
        copy_independent(script_map, edition / "script-map.json")
        for rel, text in candidate_shell_metadata(web_root, old_build, build_id).items():
            write_text(edition / rel, text)
        for rec in lesson_records:
            entry = rec["entry"]
            copy_independent(rec["lessonPath"], edition / "bundles" / (entry["bundle"] + ".glon"))
            write_json(edition / "narration" / (entry["id"] + ".json"), narration_plan(rec, derived))
            write_json(edition / "prompt-roles" / (entry["id"] + ".json"), {
                "schema": "glon-prompt-roles",
                "version": 1,
                "lessonId": entry["id"],
                "cards": [],
            })
        write_sha256sums(staging)
        if candidate_root.exists():
            shutil.rmtree(candidate_root)
        staging.rename(candidate_root)
    finally:
        if staging.exists():
            shutil.rmtree(staging, ignore_errors=True)
    return candidate_root


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--web-root", required=True)
    ap.add_argument("--candidate-shell-out", default="")
    ap.add_argument("--install-assets-only", action="store_true")
    ap.add_argument("--validate-only", action="store_true")
    ap.add_argument("--course", default="", help="optional combined course manifest (default: accepted four-lesson course.json)")
    ap.add_argument("--report", default="")
    ap.add_argument("--build-id", default="", help="optional edition build id override")
    ap.add_argument("--shared-audio-additions", default="",
                    help="optional shared audio additions JSON (entries + relative files)")
    ap.add_argument("--content-candidate-out", default="",
                    help="write only content/shell-metadata candidate tree (no shell code regeneration)")
    args = ap.parse_args(argv)

    web_root = pathlib.Path(args.web_root).resolve()
    if args.install_assets_only:
        res = install_assets_only(web_root)
        res["mode"] = "install-assets-only"
        if args.report:
            write_json(pathlib.Path(args.report), res)
        print("MANDARIN_EDITION_ASSETS_OK:", json.dumps(res, sort_keys=True))
        return 0

    build_id = args.build_id or read_build_id(web_root)
    baseline_lexicon = json.loads((web_root / "lexicon.json").read_text(encoding="utf-8"))
    baseline_manifest = json.loads((web_root / "audio/manifest.json").read_text(encoding="utf-8"))
    baseline_manifest["entries"] = list(baseline_manifest.get("entries") or [])
    audio_overrides = {}
    if args.shared_audio_additions:
        add_entries, audio_overrides = load_shared_audio_additions(args.shared_audio_additions)
        by_rid = {e.get("resourceId"): e for e in baseline_manifest["entries"]}
        for entry in add_entries:
            rid = entry.get("resourceId")
            if rid in by_rid:
                if by_rid[rid] != entry:
                    raise ValueError("shared audio addition conflicts with baseline manifest: " + str(rid))
            else:
                baseline_manifest["entries"].append(entry)
                by_rid[rid] = entry
    course_file = pathlib.Path(args.course).resolve() if args.course else None
    course_meta, records = base.load_course_records(course_file=course_file)
    derived = base.build_course_derived(course_meta, records, baseline_lexicon, baseline_manifest,
                                        web_root, audio_overrides=audio_overrides)
    if derived["errors"]:
        sys.stderr.write("MANDARIN_EDITION_VALIDATION_FAILED\n")
        for e in derived["errors"]:
            sys.stderr.write(" - " + e + "\n")
        return 1
    if args.validate_only:
        print(f"MANDARIN_EDITION_VALIDATION_OK: lessons={len(derived['lessonRecords'])} "
              f"cards={sum(len(r['lesson']['cards']) for r in derived['lessonRecords'])} "
              f"manifest={len(derived['manifest']['entries'])}")
        return 0
    if args.content_candidate_out:
        candidate = write_content_candidate(web_root, args.content_candidate_out, derived,
                                            course_meta, build_id)
        report = {
            "mode": "content-candidate",
            "webRoot": str(web_root),
            "candidateRoot": str(candidate),
            "build": build_id,
            "courseId": course_meta["courseId"],
            "editionPath": EDITION_PATH,
            "lessons": len(derived["lessonRecords"]),
            "cards": sum(len(r["lesson"]["cards"]) for r in derived["lessonRecords"]),
            "manifestEntries": len(derived["manifest"]["entries"]),
            "sharedAudioEntries": sum(1 for e in derived["manifest"]["entries"] if not str(e.get("resourceId", "")).startswith("nar-zh-")),
            "narrationEntries": sum(1 for e in derived["manifest"]["entries"] if str(e.get("resourceId", "")).startswith("nar-zh-")),
            "narration": derived["narrationStats"],
            "sharedAudioAdditions": sorted(audio_overrides),
            "classroomShellFilesChanged": ["version.js", "sw.js", "preview.html", "student/index.html"],
        }
        if args.report:
            write_json(pathlib.Path(args.report), report)
        print("MANDARIN_CONTENT_CANDIDATE_OK:", json.dumps({
            "candidateRoot": str(candidate), "build": build_id, "lessons": report["lessons"],
            "cards": report["cards"], "manifestEntries": report["manifestEntries"]}, sort_keys=True))
        return 0

    courses_dir = web_root / "courses"
    courses_dir.mkdir(parents=True, exist_ok=True)
    staging = pathlib.Path(tempfile.mkdtemp(prefix=".mandarin-edition-", dir=str(courses_dir)))
    try:
        build_shell(web_root, staging, derived, derived["lessonRecords"], course_meta, build_id)
        narration_paths = {rid: info["path"] for rid, info in derived["narrationAudioFiles"].items()}
        shared_audio_paths = {pathlib.PurePosixPath(info["url"]).name: info["path"]
                              for rid, info in derived["audioFiles"].items()
                              if not str(rid).startswith("nar-zh-")}
        assets = install_assets(web_root, staging, derived["manifest"], narration_paths,
                                shared_audio_paths=shared_audio_paths)
        problems = verify_mutable_isolation(staging, web_root)
        if problems:
            raise ValueError("mutable isolation check failed: " + "; ".join(problems[:5]))
        target = courses_dir / "mandarin"
        old = None
        if target.exists() or target.is_symlink():
            old = courses_dir / (".mandarin-old-" + str(int(time.time() * 1000)))
            target.rename(old)
        staging.rename(target)
        if old is not None:
            if old.is_symlink() or old.is_file():
                old.unlink()
            else:
                shutil.rmtree(old, ignore_errors=True)
        if args.candidate_shell_out:
            copy_shell(target, pathlib.Path(args.candidate_shell_out))
        report = {
            "mode": "build",
            "webRoot": str(web_root),
            "editionRoot": str(target),
            "build": build_id,
            "courseId": course_meta["courseId"],
            "editionPath": EDITION_PATH,
            "lessons": len(derived["lessonRecords"]),
            "cards": sum(len(r["lesson"]["cards"]) for r in derived["lessonRecords"]),
            "manifestEntries": len(derived["manifest"]["entries"]),
            "narration": derived["narrationStats"],
            **assets,
            "mutableProblems": [],
        }
        if args.report:
            write_json(pathlib.Path(args.report), report)
        print("MANDARIN_EDITION_BUILD_OK:", json.dumps({
            "editionRoot": str(target), "build": build_id, "lessons": report["lessons"],
            "cards": report["cards"], "manifestEntries": report["manifestEntries"],
            **assets}, sort_keys=True))
        return 0
    finally:
        if staging.exists():
            shutil.rmtree(staging, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
