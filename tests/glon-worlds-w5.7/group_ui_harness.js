#!/usr/bin/env node
/* W5.7 Phase C: exercise the group-switching state machine without a browser.
 * The harness provides only the DOM surface the application script touches and
 * a fetch stub for the group/message endpoints. Server-side enforcement is
 * tested separately by tests/glon-worlds-w5.7/ui.py. */
"use strict";

const fs = require("fs");

const html = fs.readFileSync(process.argv[2], "utf8");
const match = /<script>\n([\s\S]*)\n<\/script>/.exec(html);
if (!match) { console.error("FAIL: application script not found"); process.exit(1); }
let code = match[1].replace(/\ncheckSession\(\);\n/, "\n");

class ClassList {
  constructor(el) { this.el = el; }
  add(c) { const set = new Set(String(this.el.className || "").split(/\s+/).filter(Boolean)); set.add(c); this.el.className = [...set].join(" "); }
  remove(c) { const set = new Set(String(this.el.className || "").split(/\s+/).filter(Boolean)); set.delete(c); this.el.className = [...set].join(" "); }
  contains(c) { return String(this.el.className || "").split(/\s+/).includes(c); }
}

class TextNode {
  constructor(text) { this.kind = "text"; this.text = String(text); this.parent = null; }
  remove() { if (this.parent) this.parent.children = this.parent.children.filter(c => c !== this); }
}

class El {
  constructor(tag) {
    this.kind = "el";
    this.tagName = String(tag || "div").toUpperCase();
    this.children = [];
    this.attrs = {};
    this.dataset = {};
    this.className = "";
    this.classList = new ClassList(this);
    this.hidden = false;
    this.disabled = false;
    this.value = "";
    this.files = null;
    this.style = {};
    this._text = "";
    this.parent = null;
    this.listeners = {};
    this.scrollTop = 0;
    this.scrollHeight = 100;
    this.clientHeight = 50;
  }
  set textContent(v) { this._text = String(v); this.children = []; }
  get textContent() {
    return this._text + this.children.map(c => c.textContent || "").join("");
  }
  append(...nodes) {
    for (const node of nodes) {
      const n = (typeof node === "string") ? new TextNode(node) : node;
      n.parent = this;
      this.children.push(n);
    }
  }
  appendChild(node) { this.append(node); }
  replaceChildren(...nodes) {
    for (const c of this.children) c.parent = null;
    this.children = [];
    this._text = "";
    this.append(...nodes);
  }
  remove() { if (this.parent) this.parent.children = this.parent.children.filter(c => c !== this); }
  setAttribute(k, v) { this.attrs[String(k)] = String(v); if (k === "class") this.className = String(v); }
  getAttribute(k) { return this.attrs[String(k)]; }
  removeAttribute(k) { delete this.attrs[String(k)]; }
  addEventListener(type, fn) { (this.listeners[type] = this.listeners[type] || []).push(fn); }
  focus() {}
  scrollTo() { this.scrollTop = this.scrollHeight; }
  reset() { this.value = ""; }
  querySelector(selector) {
    const wanted = String(selector).replace(/^\./, "");
    const stack = [...this.children];
    while (stack.length) {
      const node = stack.shift();
      if (node.kind !== "el") continue;
      if (node.classList.contains(wanted)) return node;
      stack.push(...node.children);
    }
    return null;
  }
}

const els = new Map();
function el(id) {
  if (!els.has(id)) els.set(id, new El("div"));
  return els.get(id);
}

const document = {
  visibilityState: "visible",
  getElementById: id => el(id),
  createElement: tag => new El(tag),
  createTextNode: text => new TextNode(text),
  addEventListener() {}
};
const window = { addEventListener() {}, confirm() { return true; } };
const navigator = {};
const timers = [];
function setTimeoutStub(fn) { timers.push(fn); return timers.length; }
function clearTimeoutStub() {}

const data = {
  groups: [
    { slug: "general", name: "General", description: "", archived: false, role: "member" },
    { slug: "team", name: "Team", description: "", archived: false, role: "member" },
    { slug: "old", name: "Old", description: "", archived: true, role: "member" },
    { slug: "secret", name: "Secret", description: "", archived: false, role: "none" }
  ],
  messages: {
    general: [
      { id: 1, author: "alice", text: "general one", created_at: "2026-11-30T00:00:00Z", group: "general" },
      { id: 2, author: "alice", text: "general two", created_at: "2026-11-30T00:01:00Z", group: "general" }
    ],
    team: [
      { id: 3, author: "bob", text: "team one", created_at: "2026-11-30T00:02:00Z", group: "team" }
    ],
    old: [
      { id: 4, author: "bob", text: "old one", created_at: "2026-11-30T00:03:00Z", group: "old" }
    ],
    secret: [
      { id: 5, author: "carol", text: "secret one", created_at: "2026-11-30T00:04:00Z", group: "secret" }
    ]
  },
  revoked: new Set()
};

function response(status, body) {
  return { ok: status >= 200 && status < 300, status, json: async () => body };
}

function pageFor(group, after) {
  const info = data.groups.find(g => g.slug === group);
  if (!info || info.role === "none" || data.revoked.has(group)) {
    return response(404, { error: "group not found" });
  }
  const all = data.messages[group] || [];
  const messages = all.filter(m => m.id > after);
  return response(200, { messages, has_more: false, has_older: false, next_after: 0 });
}

async function fetchStub(url) {
  const u = String(url);
  if (u === "/api/auth/session") {
    return response(200, { user: { id: 1, username: "alice", display_name: "Alice", role: "admin" }, csrf: "csrf" });
  }
  if (u === "/api/groups") {
    return response(200, { groups: data.groups, can_create: true });
  }
  if (u.startsWith("/api/groups?members=")) {
    const slug = decodeURIComponent(u.split("=")[1]);
    if (data.revoked.has(slug)) return response(404, { error: "group not found" });
    return response(200, { group: slug, members: [{ user_id: 1, username: "alice", display_name: "Alice", role: "admin", joined_at: "x" }] });
  }
  if (u.startsWith("/api/messages?")) {
    const query = new URLSearchParams(u.split("?")[1]);
    const group = query.get("group") || "general";
    const after = Number(query.get("after") || "0");
    return pageFor(group, after);
  }
  if (u === "/api/auth/logout") return response(200, { ok: true });
  throw new Error("unexpected fetch " + u);
}

const factory = new Function(
  "document", "navigator", "window", "fetch", "setTimeout", "clearTimeout",
  code + `
  return {
    checkSession, selectGroup, refresh, setReply,
    get currentGroup() { return currentGroup; },
    get groups() { return groups; },
    isReadOnly,
    viewFor,
    get state() {
      return {
        currentGroup,
        groupLabel: groupEl.textContent,
        byIdSize: byId.size,
        sendDisabled: sendEl.disabled,
        textDisabled: textEl.disabled,
        status: statusEl.textContent,
        statusKind: statusEl.dataset.kind || "",
        messageRows: messagesEl.children.length,
        replyHidden: replyBannerEl.hidden,
        replyId: replyTarget ? replyTarget.id : null,
        groups: groups.map(g => g.slug),
        readOnly: isReadOnly(),
        archivedBadge: groupArchivedEl.hidden
      };
    }
  };`
);

const api = factory(document, navigator, window, fetchStub, setTimeoutStub, clearTimeoutStub);

function assert(cond, msg) {
  if (!cond) throw new Error(msg);
}

(async () => {
  await api.checkSession();
  let s = api.state;
  assert(s.currentGroup === "general", "general should be the default, got " + s.currentGroup);
  assert(s.groupLabel === "General", "selected group label, got " + s.groupLabel);
  assert(s.byIdSize === 2, "general messages not loaded: " + s.byIdSize);
  assert(s.groups.join(",") === "general,team,old,secret", "group list: " + s.groups.join(","));
  assert(s.readOnly === false && s.sendDisabled === false, "general must be writable");

  api.setReply({ id: 2, author: "alice", text: "general two" });
  s = api.state;
  assert(s.replyId === 2 && s.replyHidden === false, "general reply context not set");

  await api.selectGroup("team");
  s = api.state;
  assert(s.currentGroup === "team", "switch to team failed");
  assert(s.groupLabel === "Team", "team label: " + s.groupLabel);
  assert(s.byIdSize === 1, "team message count: " + s.byIdSize);
  assert(s.replyId === null && s.replyHidden === true, "team inherited a general reply");
  api.setReply({ id: 3, author: "bob", text: "team one" });

  await api.selectGroup("general");
  s = api.state;
  assert(s.currentGroup === "general", "switch back to general failed");
  assert(s.byIdSize === 2, "general view was not retained: " + s.byIdSize);
  assert(s.replyId === 2 && s.replyHidden === false, "general reply context not restored");
  assert(api.viewFor("team").byId.size === 1, "team view was not retained");
  await api.selectGroup("team");
  assert(api.state.replyId === 3, "team reply context not restored");

  await api.selectGroup("old");
  s = api.state;
  assert(s.currentGroup === "old", "archived group switch failed");
  assert(s.readOnly === true, "archived group must be read-only");
  assert(s.sendDisabled === true && s.textDisabled === true, "archived composer must be disabled");
  assert(s.archivedBadge === false, "archived badge should be visible");

  await api.selectGroup("secret");
  s = api.state;
  assert(s.currentGroup === "secret", "admin non-member group should stay selected");
  assert(s.byIdSize === 0, "non-member messages must not be shown: " + s.byIdSize);
  assert(s.groups.includes("secret"), "non-member group removed from admin list");
  assert(s.status.includes("not a member"), "missing non-member feedback: " + s.status);

  data.revoked.add("team");
  await api.selectGroup("team", { force: true });
  s = api.state;
  assert(s.currentGroup === "general", "revoked group did not fall back to general: " + s.currentGroup);
  assert(!s.groups.includes("team"), "revoked group still listed");
  assert(s.status.includes("no longer"), "missing revocation feedback: " + s.status);

  console.log("PASS: group switching keeps independent views and reply context");
  console.log("PASS: archived groups are read-only and private groups stay hidden");
  console.log("PASS: admin non-member view and membership revocation fall back safely");
})().catch(e => {
  console.error("FAIL:", e && e.message ? e.message : e);
  process.exit(1);
});
