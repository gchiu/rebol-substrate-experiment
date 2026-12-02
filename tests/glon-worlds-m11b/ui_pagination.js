#!/usr/bin/env node
/* M11B: exercise the shared UI pagination without a browser.
 *
 * Loads the real index.html application script and app-admin.js in one VM
 * context with a small DOM and a paginated fetch stub.  Covers groups,
 * members, users and invitations at 0/1/32/33/64 records, forward/back,
 * search, selected-group preservation and error display. */
"use strict";

const fs = require("fs");
const path = require("path");
const vm = require("vm");

const ROOT = path.resolve(__dirname, "../..");
const INDEX = path.join(ROOT, "examples/glon-worlds-g3b/web/index.html");
const ADMIN = path.join(ROOT, "examples/glon-worlds-g3b/web/app-admin.js");
const PAGE = 32;
let FAILS = 0;
let PASSES = 0;

function ok(label) { PASSES++; console.log("PASS: " + label); }
function fail(label, detail) {
  FAILS++;
  console.log("FAIL: " + label + (detail === undefined ? "" : " " + JSON.stringify(detail)));
}
function expect(label, condition, detail) {
  if (condition) ok(label); else fail(label, detail);
}

let doc = null;
class ClassList {
  constructor(el) { this.el = el; }
  add(c) { const s = new Set(String(this.el.className || "").split(/\s+/).filter(Boolean)); s.add(c); this.el.className = [...s].join(" "); }
  remove(c) { const s = new Set(String(this.el.className || "").split(/\s+/).filter(Boolean)); s.delete(c); this.el.className = [...s].join(" "); }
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
    this.style = {};
    this._text = "";
    this.parent = null;
    this.listeners = {};
    this._id = "";
    this.maxLength = 0;
    this.autocomplete = "";
    this.placeholder = "";
    this.type = "";
    this.readOnly = false;
  }
  set id(v) { this._id = String(v); if (doc) doc._byId.set(this._id, this); }
  get id() { return this._id; }
  set textContent(v) { this._text = String(v); this.children = []; }
  get textContent() {
    return this._text + this.children.map(c => c.textContent || c.text || "").join("");
  }
  append(...nodes) {
    for (const node of nodes) {
      const n = (typeof node === "string") ? new TextNode(node) : node;
      if (!n) continue;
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
  scrollTo() {}
  get options() { return this.children.filter(c => c.kind === "el" && c.tagName === "OPTION"); }
  querySelector(selector) {
    const wanted = String(selector).trim().split(/\s+/).pop().replace(/^\./, "");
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
class OptionEl extends El {
  constructor(text, value) {
    super("option");
    this.textContent = String(text);
    this.value = value === undefined ? String(text) : String(value);
  }
}

function makeDocument() {
  const byId = new Map();
  const body = new El("body");
  doc = {
    _byId: byId,
    body: body,
    listeners: {},
    createElement: tag => new El(tag),
    createTextNode: text => new TextNode(text),
    getElementById: id => {
      if (byId.has(id)) return byId.get(id);
      const el = new El("div");
      el.id = id;
      return el;
    },
    querySelector: selector => {
      if (String(selector).includes(".admin-card")) return null; // replaced below
      const id = String(selector).replace(/^#/, "");
      return byId.get(id) || null;
    },
    addEventListener(type, fn) {
      (this.listeners[type] = this.listeners[type] || []).push(fn);
    }
  };
  return doc;
}

function makeDom() {
  const document = makeDocument();
  const panel = document.createElement("div");
  panel.id = "admin-panel";
  const card = document.createElement("div");
  card.className = "admin-card";
  panel.append(card);
  document.body.append(panel);
  // The only compound selector app-admin uses.
  document.querySelector = selector => {
    if (String(selector).includes(".admin-card")) return card;
    const id = String(selector).replace(/^#/, "");
    return document.getElementById(id);
  };
  return document;
}

const GROUPS = [];
const MEMBERS = [];
const USERS = [];
const INVITES = [];
const PMS = [];
let FAIL = false;
let LAST_URL = "";
let LAST_METHOD = "";
let LAST_BODY = null;
let FETCH_LOG = [];
let NEXT_MESSAGE_ID = 1;

function page(arr, offset) {
  return arr.slice(offset, offset + PAGE);
}
function more(arr, offset) { return offset + PAGE < arr.length; }
function response(status, body) {
  return { ok: status >= 200 && status < 300, status: status, json: async () => body };
}
async function fetchStub(url, options) {
  const opts = options || {};
  const method = String(opts.method || "GET").toUpperCase();
  const body = opts.body === undefined ? null : opts.body;
  LAST_URL = String(url);
  LAST_METHOD = method;
  LAST_BODY = body;
  FETCH_LOG.push({ method: method, url: String(url), body: body });
  if (FAIL) return response(500, { error: "stub failure" });
  const u = new URL(String(url), "https://example.test");
  const off = Number(u.searchParams.get("offset") || "0") || 0;
  if (u.pathname === "/api/groups") {
    if (method === "POST") {
      const payload = body ? JSON.parse(String(body)) : {};
      if (payload.action === "pm") {
        return response(200, { slug: "@pm-1-2", username: String(payload.username || "") });
      }
      return response(200, { ok: true });
    }
    if (u.searchParams.get("pm")) {
      return response(200, { conversations: PMS.slice() });
    }
    if (u.searchParams.get("members")) {
      return response(200, { group: u.searchParams.get("members"),
        members: page(MEMBERS, off), has_more: more(MEMBERS, off) });
    }
    if (u.searchParams.get("users")) {
      const q = String(u.searchParams.get("q") || "").toLowerCase();
      const filtered = USERS.filter(x => String(x.username || "").toLowerCase().includes(q) ||
                                          String(x.display_name || "").toLowerCase().includes(q));
      return response(200, { users: page(filtered, off), has_more: more(filtered, off) });
    }
    return response(200, { groups: page(GROUPS, off), can_create: true,
      has_more: more(GROUPS, off) });
  }
  if (u.pathname === "/api/messages") {
    if (method === "POST") {
      const payload = body ? JSON.parse(String(body)) : {};
      return response(201, {
        id: NEXT_MESSAGE_ID++, group: payload.group, author: "alice", text: String(payload.text || ""),
        created_at: "2026-01-01T00:00:00Z", user_id: 1, legacy: true,
        preview: null, reply: null, preview_pending: false, youtube: null,
        image: null, html: ""
      });
    }
    return response(200, { messages: [], next_after: 0, has_more: false, has_older: false });
  }
  if (u.pathname === "/api/invites") {
    return response(200, { invitations: page(INVITES, off), has_more: more(INVITES, off) });
  }
  throw new Error("unexpected fetch " + url);
}

function setGroups(n) {
  GROUPS.splice(0, GROUPS.length);
  for (let i = 0; i < n; i++) GROUPS.push({
    slug: "g" + String(i).padStart(3, "0"), name: "Group " + i,
    description: "", archived: false, role: "admin"
  });
}
function setMembers(n) {
  MEMBERS.splice(0, MEMBERS.length);
  for (let i = 0; i < n; i++) MEMBERS.push({
    user_id: i + 1, username: "m" + String(i).padStart(3, "0"),
    display_name: "Member " + i, role: "member", joined_at: "x"
  });
}
function setUsers(n) {
  USERS.splice(0, USERS.length);
  for (let i = 0; i < n; i++) USERS.push({
    username: "u" + String(i).padStart(3, "0"),
    display_name: "User " + i, status: "active", groups: "general"
  });
}
function setInvites(n) {
  INVITES.splice(0, INVITES.length);
  for (let i = 0; i < n; i++) INVITES.push({
    id: i + 1, label: "Invite " + i, group: "", status: "pending",
    created_at: 1, expires_at: 2, used_at: null, revoked_at: null, used_by: ""
  });
}
function setPM(n) {
  PMS.splice(0, PMS.length);
  for (let i = 0; i < n; i++) PMS.push({
    slug: "@pm-1-" + (i + 2), username: "p" + String(i).padStart(2, "0"),
    display_name: "Person " + i, updated_at: "2026-01-01T00:00:00Z"
  });
}

function descendants(el, cls) {
  const out = [];
  const stack = [...el.children];
  while (stack.length) {
    const node = stack.shift();
    if (node.kind !== "el") continue;
    if (String(node.className || "").split(/\s+/).includes(cls)) out.push(node);
    stack.push(...node.children);
  }
  return out;
}
function pagerButtons(id) {
  const pager = descendants(doc.getElementById(id), "pager")[0];
  if (!pager) return [];
  return pager.children.filter(c => c.kind === "el" && c.tagName === "BUTTON");
}
function rowCount(id) {
  return descendants(doc.getElementById(id), "member-row").length;
}
function groupRows() {
  return descendants(doc.getElementById("group-list"), "group-item").length;
}
function click(button) {
  for (const fn of button.listeners.click || []) fn();
}
function eventFor(target) {
  return {
    target: target,
    defaultPrevented: false,
    stopped: false,
    preventDefault() { this.defaultPrevented = true; },
    stopPropagation() { this.stopped = true; },
    stopImmediatePropagation() { this.stopped = true; }
  };
}
function dispatchSubmit(target) {
  const ev = eventFor(target);
  for (const fn of doc.listeners.submit || []) {
    if (ev.stopped) break;
    fn(ev);
  }
  if (!ev.stopped) {
    for (const fn of target.listeners.submit || []) fn(ev);
  }
  return ev;
}
function dispatchKeydown(target, key, ctrl) {
  const ev = eventFor(target);
  ev.key = key;
  ev.ctrlKey = !!ctrl;
  ev.metaKey = false;
  for (const fn of doc.listeners.keydown || []) {
    if (ev.stopped) break;
    fn(ev);
  }
  if (!ev.stopped) {
    for (const fn of target.listeners.keydown || []) fn(ev);
  }
  return ev;
}
function tick() {
  return new Promise(resolve => setTimeout(resolve, 0));
}
async function settle() {
  await tick();
  await Promise.resolve();
  await Promise.resolve();
}
function state() {
  return {
    prev: pagerButtons("groups-panel")[0],
    next: pagerButtons("groups-panel")[1]
  };
}

async function checkList(name, load, count, parentId, n) {
  await load(0);
  const pager = pagerButtons(parentId);
  expect(name + " n=" + n + " has two pager buttons", pager.length === 2, pager.length);
  if (pager.length !== 2) return;
  const [prev, next] = pager;
  const first = Math.min(n, 32);
  expect(name + " n=" + n + " page 0 rows", count() === first, count());
  expect(name + " n=" + n + " Previous disabled on first page", prev.disabled === true, prev.disabled);
  expect(name + " n=" + n + " Next disabled iff no more", next.disabled === (n <= 32), next.disabled);
  if (n > 32) {
    click(next);
    await settle();
    const second = n - 32;
    expect(name + " n=" + n + " Next requests offset=32", LAST_URL.includes("offset=32"), LAST_URL);
    expect(name + " n=" + n + " page 1 rows", count() === second, count());
    expect(name + " n=" + n + " Previous enabled on later page", prev.disabled === false, prev.disabled);
    expect(name + " n=" + n + " Next disabled at end", next.disabled === (n <= 64), next.disabled);
    click(prev);
    await settle();
    expect(name + " n=" + n + " Previous returns to page 0", count() === first, count());
    expect(name + " n=" + n + " Previous disabled again", prev.disabled === true, prev.disabled);
  }
}

async function main() {
  for (const p of [INDEX, ADMIN]) {
    if (!fs.existsSync(p)) { console.error("missing " + p); process.exit(1); }
  }
  const html = fs.readFileSync(INDEX, "utf8");
  const match = /<script>\n([\s\S]*)\n<\/script>/.exec(html);
  if (!match) { console.error("index script not found"); process.exit(1); }
  let indexCode = match[1].replace(/\ncheckSession\(\);\n/, "\n");
  const adminCode = fs.readFileSync(ADMIN, "utf8");
  const document = makeDom();
  const navigator = {};
  const window = { addEventListener() {}, confirm() { return true; } };
  const location = { search: "", origin: "https://example.test" };
  const context = vm.createContext({
    console, document, navigator, window, location, fetch: fetchStub,
    setTimeout, clearTimeout, Option: OptionEl, URL, URLSearchParams, AbortSignal
  });
  vm.runInContext(indexCode, context, { filename: "index.html" });
  vm.runInContext(adminCode, context, { filename: "app-admin.js" });
  vm.runInContext(`
    globalThis.api = { loadGroups, loadMembers, loadAdminUsers, loadInvites,
      adminSelectGroup, setAdminTab, selectGroup };
    globalThis.setCurrentGroup = function (s) { currentGroup = s; };
    globalThis.getCurrentGroup = function () { return currentGroup; };
    globalThis.getStatus = function () { return statusEl.textContent; };
    globalThis.getHint = function () { return adminHintEl.textContent; };
    globalThis.setCurrentUser = function (u) { currentUser = u; };
    globalThis.setCsrf = function (t) { csrfToken = t; };
    globalThis.pmApi = { loadPM, openPM, pmCommand, isPMView };
  `, context);

  const api = context.api;

  // W5.8: four tabs, one visible panel, collapsible forms, and the admin
  // groups list/pager all use the real index/app-admin scripts.
  const tabIds = ["groups", "members", "users", "invites"];
  const tabButtons = tabIds.map(id => doc.getElementById("admin-tab-" + id));
  const tabPanels = tabIds.map(id => doc.getElementById("admin-panel-" + id));
  expect("W5.8 four administration tabs", tabButtons.every(Boolean), tabButtons.map(Boolean));
  expect("W5.8 only Groups visible initially",
         tabPanels[0].hidden === false && tabPanels.slice(1).every(p => p.hidden === true),
         tabPanels.map(p => p.hidden));
  for (let i = 1; i < tabIds.length; i++) {
    click(tabButtons[i]);
    expect("W5.8 tab " + tabIds[i] + " selected",
           tabButtons[i].getAttribute("aria-selected") === "true" &&
           tabPanels[i].hidden === false &&
           tabPanels.filter((_, j) => j !== i).every(p => p.hidden === true),
           { tab: tabButtons[i].getAttribute("aria-selected"), panels: tabPanels.map(p => p.hidden) });
  }
  click(tabButtons[0]);
  expect("W5.8 Groups tab restored", tabPanels[0].hidden === false && tabButtons[0].getAttribute("aria-selected") === "true");

  const groupForm = doc.getElementById("create-group-form");
  const groupToggle = doc.getElementById("admin-group-create-toggle");
  expect("W5.8 create-group form starts hidden", groupForm.hidden === true);
  click(groupToggle);
  expect("W5.8 create-group form expands", groupForm.hidden === false);
  click(groupToggle);
  expect("W5.8 create-group form collapses", groupForm.hidden === true);

  const inviteForm = doc.getElementById("invite-form");
  const inviteToggle = doc.getElementById("admin-invite-toggle");
  expect("W5.8 invite form starts hidden", inviteForm.hidden === true);
  click(inviteToggle);
  expect("W5.8 invite form expands", inviteForm.hidden === false);
  click(inviteToggle);
  expect("W5.8 invite form collapses", inviteForm.hidden === true);

  setGroups(64);
  await api.loadGroups(0);
  expect("W5.8 admin group list page", descendants(doc.getElementById("admin-group-list"), "admin-group-row").length === 32,
         descendants(doc.getElementById("admin-group-list"), "admin-group-row").length);
  const adminGroupPager = pagerButtons("admin-panel-groups");
  expect("W5.8 admin group pager", adminGroupPager.length === 2, adminGroupPager.length);
  if (adminGroupPager.length === 2) {
    click(adminGroupPager[1]);
    await settle();
    expect("W5.8 admin group next offset", LAST_URL.includes("offset=32"), LAST_URL);
    expect("W5.8 admin group next page",
           descendants(doc.getElementById("admin-group-list"), "admin-group-row").length === 32,
           descendants(doc.getElementById("admin-group-list"), "admin-group-row").length);
    click(adminGroupPager[0]);
    await settle();
    expect("W5.8 admin group previous page",
           descendants(doc.getElementById("admin-group-list"), "admin-group-row").length === 32,
           descendants(doc.getElementById("admin-group-list"), "admin-group-row").length);
  }
  await api.adminSelectGroup("g005");
  expect("W5.8 admin group selection", context.getCurrentGroup() === "g005", context.getCurrentGroup());
  expect("W5.8 admin returns to Groups tab", tabPanels[0].hidden === false && tabButtons[0].getAttribute("aria-selected") === "true");

  for (const n of [0, 1, 32, 33, 64]) {
    setGroups(n);
    await checkList("groups", api.loadGroups, groupRows, "groups-panel", n);
  }

  // Paging the groups panel must not change the selected group.
  setGroups(64);
  await api.loadGroups(0);
  context.setCurrentGroup("g005");
  await api.loadGroups(32, { preserveSelection: true });
  expect("groups paging preserves selected group", context.getCurrentGroup() === "g005",
         context.getCurrentGroup());

  for (const n of [0, 1, 32, 33, 64]) {
    setMembers(n);
    await checkList("members", api.loadMembers, () => rowCount("member-list"), "members-section", n);
  }

  for (const n of [0, 1, 32, 33, 64]) {
    setUsers(n);
    await checkList("users", api.loadAdminUsers, () => rowCount("user-list"),
                    "registered-users-section", n);
  }

  // Search terms are preserved and reset to page 0.
  setUsers(64);
  const search = doc.getElementById("user-search");
  search.value = "u01";
  await api.loadAdminUsers(0);
  expect("user search term reaches the API", LAST_URL.includes("q=u01") && LAST_URL.includes("offset=0"), LAST_URL);
  expect("user search result count", rowCount("user-list") === 10, rowCount("user-list"));
  search.value = "";
  await api.loadAdminUsers(0);
  expect("cleared search returns full first page", rowCount("user-list") === 32, rowCount("user-list"));

  for (const n of [0, 1, 32, 33, 64]) {
    setInvites(n);
    await checkList("invitations", api.loadInvites, () => rowCount("invite-list"),
                    "invite-section", n);
  }

  // API errors must be displayed, not thrown, and must not break the pager.
  FAIL = true;
  await api.loadMembers(0);
  expect("members error shown", context.getHint().includes("Members unavailable"), context.getHint());
  const mp = pagerButtons("members-section");
  expect("members pager disabled after error", mp[0].disabled === true && mp[1].disabled === true);
  await api.loadAdminUsers(0);
  expect("users error shown", context.getHint().includes("Users unavailable"), context.getHint());
  await api.loadInvites(0);
  expect("invitations error shown", context.getHint().includes("Invitations unavailable"), context.getHint());

  FAIL = false;
  setGroups(64);
  await api.loadGroups(0);
  FAIL = true;
  const gp = pagerButtons("groups-panel");
  click(gp[1]);
  await settle();
  expect("groups error shown", context.getStatus().includes("Groups unavailable"), context.getStatus());
  FAIL = false;
  click(gp[1]);
  await settle();
  expect("groups pager recovers after error", groupRows() === 32 && gp[1].disabled === true,
         { rows: groupRows(), next: gp[1].disabled });

  // W5.9: private-message section, list, open/create, and @pm routing.
  setPM(2);
  context.setCurrentUser({ id: 1, username: "alice", display_name: "Alice", role: "user" });
  context.setCsrf("csrf-test");
  await context.pmApi.loadPM();
  const groupsPanel = doc.getElementById("groups-panel");
  const pmSection = doc.getElementById("pm-section");
  const pmList = doc.getElementById("pm-list");
  expect("W5.9 PM section is beneath groups", pmSection && pmSection.parent === groupsPanel,
         pmSection && pmSection.parent && pmSection.parent.id);
  expect("W5.9 management label", doc.getElementById("group-manage").textContent === "Management",
         doc.getElementById("group-manage").textContent);
  const pmItems = descendants(pmList, "pm-item");
  expect("W5.9 PM list uses other participant name", pmItems.length === 2 &&
         pmItems[0].textContent.includes("Person 0") && pmItems[0].textContent.includes("@p00"),
         pmItems.map(x => x.textContent));
  expect("W5.9 PM list is separate from groups",
         descendants(doc.getElementById("group-list"), "pm-item").length === 0);

  await context.api.selectGroup("g000");
  click(pmItems[0]);
  await settle();
  expect("W5.9 PM click selects conversation", context.getCurrentGroup() === "@pm-1-2",
         context.getCurrentGroup());
  expect("W5.9 PM header uses display name", doc.getElementById("group").textContent === "Person 0",
         doc.getElementById("group").textContent);
  expect("W5.9 PM messages use group route", LAST_URL.includes("group=%40pm-1-2") ||
         LAST_URL.includes("group=@pm-1-2"), LAST_URL);

  const pmToggle = doc.getElementById("pm-new");
  const pmForm = doc.getElementById("pm-new-form");
  const pmInput = doc.getElementById("pm-new-username");
  expect("W5.9 new PM form starts hidden", pmForm.hidden === true);
  click(pmToggle);
  expect("W5.9 new PM form expands", pmForm.hidden === false);
  pmInput.value = "p01";
  FETCH_LOG = [];
  dispatchSubmit(pmForm);
  await settle();
  const newPm = FETCH_LOG.find(x => x.method === "POST" && x.url === "/api/groups" &&
    String(x.body || "").includes('"action":"pm"') &&
    String(x.body || "").includes('"username":"p01"'));
  expect("W5.9 new PM action creates conversation", !!newPm, FETCH_LOG);
  expect("W5.9 new PM form hides on success", pmForm.hidden === true, pmForm.hidden);

  await context.api.selectGroup("g000");
  doc.getElementById("text").value = "@pm p01";
  FETCH_LOG = [];
  const cmdEvent = dispatchSubmit(doc.getElementById("send"));
  await settle();
  expect("W5.9 @pm is navigation, not a public post", cmdEvent.defaultPrevented === true &&
         cmdEvent.stopped === true, cmdEvent);
  expect("W5.9 @pm opens through /api/groups", FETCH_LOG.some(x =>
    x.method === "POST" && x.url === "/api/groups" &&
    String(x.body || "").includes('"action":"pm"') &&
    String(x.body || "").includes('"username":"p01"')), FETCH_LOG);
  expect("W5.9 @pm does not post a message", !FETCH_LOG.some(x =>
    x.method === "POST" && x.url === "/api/messages"), FETCH_LOG);
  expect("W5.9 @pm selects the conversation", context.getCurrentGroup() === "@pm-1-2",
         context.getCurrentGroup());

  doc.getElementById("text").value = "@pm p01 draft text";
  FETCH_LOG = [];
  const draftEvent = dispatchSubmit(doc.getElementById("send"));
  await settle();
  const draftText = doc.getElementById("text");
  expect("W5.9 @pm trailing text stays a draft", draftText.value === "draft text" &&
         !FETCH_LOG.some(x => x.method === "POST" && x.url === "/api/messages"), FETCH_LOG);
  expect("W5.9 draft is visibly marked", draftText.classList.contains("pm-draft") &&
         String(draftText.getAttribute("data-draft") || "").includes("Person 0") &&
         String(draftText.placeholder || "").includes("Draft") &&
         context.getStatus().includes("Nothing has been posted"), {
           cls: draftText.className, draft: draftText.getAttribute("data-draft"),
           placeholder: draftText.placeholder, status: context.getStatus()
         });
  expect("W5.9 draft command is still navigation", draftEvent.defaultPrevented === true &&
         draftEvent.stopped === true, draftEvent);

  FETCH_LOG = [];
  dispatchSubmit(doc.getElementById("send"));
  await settle();
  const draftPost = FETCH_LOG.find(x => x.method === "POST" && x.url === "/api/messages" &&
    String(x.body || "").includes('"group":"@pm-1-2"') &&
    String(x.body || "").includes("draft text"));
  expect("W5.9 draft Send posts the draft", !!draftPost, FETCH_LOG);
  expect("W5.9 draft marker clears on Send", !doc.getElementById("text").classList.contains("pm-draft"),
         doc.getElementById("text").className);

  setGroups(64);
  await context.api.loadGroups(0);
  await context.api.selectGroup("g000", { force: true });
  doc.getElementById("text").value = "hello @pm p01";
  FETCH_LOG = [];
  const mentionEvent = dispatchSubmit(doc.getElementById("send"));
  await settle();
  const publicMention = FETCH_LOG.find(x => x.method === "POST" && x.url === "/api/messages" &&
    String(x.body || "").includes("hello @pm p01"));
  expect("W5.9 ordinary @mention still posts publicly", !!publicMention &&
         String(publicMention.body || "").includes('"group":"g000"'), FETCH_LOG);
  expect("W5.9 ordinary @mention is not a PM command", mentionEvent.stopped === false &&
         !FETCH_LOG.some(x => x.method === "POST" && x.url === "/api/groups" &&
           String(x.body || "").includes('"action":"pm"')), FETCH_LOG);

  doc.getElementById("text").value = "@pm";
  FETCH_LOG = [];
  dispatchSubmit(doc.getElementById("send"));
  await settle();
  expect("W5.9 bare @pm is rejected, not posted", !FETCH_LOG.some(x =>
    x.method === "POST" && (x.url === "/api/messages" || x.url === "/api/groups")), FETCH_LOG);
  expect("W5.9 bare @pm explains usage", context.getStatus().includes("Use @pm username"),
         context.getStatus());

  await context.api.selectGroup("@pm-1-2", { force: true });
  doc.getElementById("text").value = "private text";
  FETCH_LOG = [];
  dispatchSubmit(doc.getElementById("send"));
  await settle();
  const pmPost = FETCH_LOG.find(x => x.method === "POST" && x.url === "/api/messages" &&
    String(x.body || "").includes('"group":"@pm-1-2"') &&
    String(x.body || "").includes("private text"));
  expect("W5.9 PM send reuses message route", !!pmPost, FETCH_LOG);
  const pmRendered = descendants(doc.getElementById("messages"), "message");
  expect("W5.9 PM message renders", pmRendered.some(x => x.textContent.includes("private text")),
         pmRendered.map(x => x.textContent));

  setPM(0);
  await context.pmApi.loadPM();
  expect("W5.9 empty PM list", descendants(doc.getElementById("pm-list"), "pm-empty").length === 1,
         doc.getElementById("pm-list").textContent);

  console.log("M11B_UI_PAGINATION " + (FAILS ? "FAIL" : "PASS") +
              " (" + PASSES + " checks, " + FAILS + " failures)");
  console.log("W5.8_UI_TABS " + (FAILS ? "FAIL" : "PASS") +
              " (tabs, forms, group selection, pagination; same harness)");
  console.log("W5.9_PM_UI " + (FAILS ? "FAIL" : "PASS") +
              " (PM list, @pm routing, ordinary mention, PM send)");
  process.exit(FAILS ? 1 : 0);
}

main().catch(err => { console.error("FAIL: harness crashed: " + (err && err.stack || err)); process.exit(1); });
