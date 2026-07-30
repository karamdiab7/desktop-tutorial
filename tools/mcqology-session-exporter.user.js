// ==UserScript==
// @name         MCQology Session Exporter (777Uni)
// @namespace    777uni
// @version      3.2
// @description  Downloads a whole question session as ONE self-contained JSON: all questions/pages in order, plus every figure embedded as base64.
// @match        https://www.mcqology.com/*
// @match        https://mcqology.com/*
// @run-at       document-start
// @grant        none
// ==/UserScript==

// The capture half of the import pipeline. It hooks XHR/fetch, keeps every
// /api/questions response VERBATIM (the raw `explanation` HTML is the whole
// point — <strong>, <mark> and rowspan all live in there), and bundles the
// figures as base64 so the export is self-contained.
//
// Feed the downloaded file to:
//   .claude/skills/mcq-import/scripts/mcqology_json_to_admin.py   (new import)
//   data/imports/restore_bold.py                                  (repair)
//
// Output shape — what those scripts expect:
//   { data: [question, ...], images: {src: dataURI}, meta: {...}, session_id }
//
// Changes in 3.2:
//   - figure keys use the canonical www origin. They are looked up by the
//     converter's norm_src(), which hard-codes https://www.mcqology.com; a
//     capture made on the bare mcqology.com domain produced keys that never
//     matched, and every figure was silently reported "not embedded".
//   - `meta` is carried through, so the converter can print "N / total in
//     session" and an interrupted capture is visible instead of looking whole.

(function () {
  'use strict';

  var SID_RE = /[?&]session_id=(\d+)/;
  var PAGE_RE = /[?&]page=(\d+)/;
  // must match norm_src() in mcqology_json_to_admin.py, or the base64 figures
  // key off one origin and get looked up under another
  var CANON_ORIGIN = 'https://www.mcqology.com';
  var store = {};
  var metaStore = {};

  function sessionIdFrom(url) {
    return (String(url).match(SID_RE) || [])[1]
        || (location.pathname.match(/question_sessions\/(\d+)/) || [])[1]
        || 'session';
  }

  function ingest(url, text) {
    try {
      if (!text || text.length < 100 || text.indexOf('Unauthenticated') !== -1) return;
      // must look like the questions feed: address OR body shape
      if (!/questions\?/.test(url) && text.indexOf('"options"') === -1) return;
      var json = JSON.parse(text);
      if (!json || !Array.isArray(json.data) || !json.data.length) return;
      if (!json.data[0] || !('options' in json.data[0])) return;   // it's the questions feed
      var sid = sessionIdFrom(url);
      var page = (String(url).match(PAGE_RE) || [])[1] || String(Object.keys(store[sid] || {}).length + 1);
      (store[sid] = store[sid] || {})[page] = json.data;
      if (json.meta) metaStore[sid] = json.meta;   // carries total -> completeness check
      showButton(sid);
    } catch (e) {}
  }

  var oOpen = XMLHttpRequest.prototype.open, oSend = XMLHttpRequest.prototype.send;
  XMLHttpRequest.prototype.open = function (m, u) { this.__u = u; return oOpen.apply(this, arguments); };
  XMLHttpRequest.prototype.send = function () {
    var x = this;
    x.addEventListener('load', function () {
      var t = ''; try { t = x.responseText; } catch (e) {}
      if (!t && x.response) { try { t = typeof x.response === 'string' ? x.response : JSON.stringify(x.response); } catch (e) {} }
      ingest(String(x.__u || ''), t);
    });
    return oSend.apply(this, arguments);
  };
  if (window.fetch) {
    var oFetch = window.fetch;
    window.fetch = function () {
      var a = arguments;
      return oFetch.apply(this, a).then(function (r) {
        try { var u = (typeof a[0] === 'string') ? a[0] : (a[0] && a[0].url); r.clone().text().then(function (t) { ingest(String(u || ''), t); }); } catch (e) {}
        return r;
      });
    };
  }

  // Mirror of norm_src() in mcqology_json_to_admin.py. The converter stores
  // this exact string as the image block's src and then looks the base64 up by
  // it, so the two MUST agree character for character.
  function normSrc(s) {
    s = String(s || '').trim().replace(/^(\.\.\/)+/, '/');
    if (s.charAt(0) === '/') return CANON_ORIGIN + s;
    return s;
  }

  function figureUrls(dataArr) {
    var set = {};
    dataArr.forEach(function (q) {
      var html = (q.content || '') + ' ' + (q.explanation || '');
      var re = /<img[^>]+src\s*=\s*["']([^"']+)["']/gi, m;
      while ((m = re.exec(html))) set[normSrc(m[1])] = true;
    });
    return Object.keys(set);
  }

  function toDataURL(url) {
    return fetch(url, { credentials: 'include' })
      .then(function (r) { return r.ok ? r.blob() : null; })
      .then(function (b) {
        if (!b) return null;
        return new Promise(function (res) {
          var fr = new FileReader();
          fr.onload = function () { res(fr.result); };
          fr.onerror = function () { res(null); };
          fr.readAsDataURL(b);
        });
      })
      .catch(function () { return null; });
  }

  function showButton(sid) {
    function place() {
      if (!document.body) { setTimeout(place, 300); return; }
      var btn = document.getElementById('mcq-export-btn');
      if (!btn) {
        btn = document.createElement('button');
        btn.id = 'mcq-export-btn';
        btn.style.cssText = 'position:fixed;bottom:20px;left:20px;z-index:2147483647;padding:12px 16px;background:#22bb77;color:#fff;border:none;border-radius:10px;font:600 14px system-ui,sans-serif;box-shadow:0 3px 10px rgba(0,0,0,.35);cursor:pointer';
        document.body.appendChild(btn);
      }
      var pages = Object.keys(store[sid] || {});
      var count = pages.reduce(function (n, p) { return n + store[sid][p].length; }, 0);
      var total = (metaStore[sid] || {}).total;
      // showing captured vs total makes a half-paged session obvious BEFORE
      // it gets downloaded and imported as if it were the whole thing
      btn.textContent = '⬇ Download session ' + sid + ' (' + count
        + (total ? ' / ' + total : '') + ' Q)';
      btn.onclick = function () {
        var merged = [];
        pages.map(Number).sort(function (a, b) { return a - b; }).forEach(function (p) { merged = merged.concat(store[sid][String(p)]); });
        var urls = figureUrls(merged);
        btn.disabled = true;
        btn.textContent = '⏳ fetching ' + urls.length + ' figures…';
        var images = {}, done = 0;
        Promise.all(urls.map(function (u) {
          return toDataURL(u).then(function (d) {
            if (d) images[u] = d;
            btn.textContent = '⏳ figures ' + (++done) + '/' + urls.length;
          });
        })).then(function () {
          var payload = { data: merged, images: images, meta: metaStore[sid] || {}, session_id: sid };
          var blob = new Blob([JSON.stringify(payload)], { type: 'application/json' });
          var a = document.createElement('a');
          a.href = URL.createObjectURL(blob);
          a.download = 'mcqology_session_' + sid + '.json';
          document.body.appendChild(a); a.click(); a.remove();
          btn.disabled = false;
          btn.textContent = '✅ downloaded (' + count + ' Q, ' + Object.keys(images).length + ' figures)';
        });
      };
    }
    place();
  }
})();
