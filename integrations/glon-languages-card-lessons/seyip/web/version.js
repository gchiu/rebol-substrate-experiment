// GL-L5.1 asset build version. Bump this on every deploy that changes any
// static asset; the service worker cache name and all versioned asset URLs
// derive from it, so a bump invalidates every previously cached asset.
"use strict";
(function () {
  var m = location.pathname.match(/^\/experimental\/[^/]+\/[^/]+\//) || location.pathname.match(/^\/experimental\/[^/]+\//);
  var scope = m ? m[0] : "/";
  window.__GLON_PATH_SCOPE__ = scope;
  if (scope === "/" || typeof Storage === "undefined" || window.__GLON_STORAGE_PREFIX__) return;
  var tag = scope.replace(/^\/|\/$/g, "").replace(/[^A-Za-z0-9._-]+/g, "_");
  var prefix = "glon-scope:" + tag + ":";
  window.__GLON_STORAGE_PREFIX__ = prefix;
  var proto = Storage.prototype;
  var getItem = proto.getItem, setItem = proto.setItem, removeItem = proto.removeItem;
  var clear = proto.clear, key = proto.key;
  proto.getItem = function (k) { return getItem.call(this, prefix + String(k)); };
  proto.setItem = function (k, v) { return setItem.call(this, prefix + String(k), v); };
  proto.removeItem = function (k) { return removeItem.call(this, prefix + String(k)); };
  proto.clear = function () {
    var doomed = [];
    for (var i = 0; i < this.length; i++) {
      var name = key.call(this, i);
      if (name && name.indexOf(prefix) === 0) doomed.push(name);
    }
    for (var j = 0; j < doomed.length; j++) removeItem.call(this, doomed[j]);
  };
})();
window.__GLON_BUILD__ = "20261224-seyip-04b";
// Append the build version to a same-origin static asset URL so that the
// service worker can cache it immutably and a deploy invalidates it.
window.glonVer = function (u) {
  if (!u || typeof u !== "string") return u;
  if (u.indexOf("data:") === 0 || u.indexOf("blob:") === 0) return u;
  if (u.indexOf("?") >= 0 || u.indexOf("#") >= 0) return u;
  return u + "?v=" + window.__GLON_BUILD__;
};
