// ==UserScript==
// @name         MCQology Session Exporter (777Uni)
// @namespace    777uni
// @version      3.5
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
// TWO BUTTONS, and picking the wrong one wastes a capture:
//   FULL      — questions + every figure as base64. Use for a NEW import; it is
//               the only export carrying the pictures. Tens of MB.
//   TEXT ONLY — questions without the figures. Use when someone else is running
//               the repair for you, or when you need to send the file anywhere.
//               ~50x smaller, and loses nothing a repair needs: emphasis and
//               table structure live entirely in the `explanation` HTML.
//
// Changes in 3.5:
//   - a FULL export with no answer stats is no longer refused. The first click
//     warns ("no answer stats — click again to export anyway"); a second click
//     within 6 seconds exports. Questions, answers, explanations and figures
//     are complete without the stats; only the peer percentages and the
//     wrong-key detector go without, until our own students fill them in.
//
// Changes in 3.4:
//   - the button now reports how many questions carry the ANSWER DISTRIBUTION
//     (options[].percentage), and the FULL export refuses when that is zero.
//     The site only sends the distribution for a question you have already
//     answered, so a session captured by browsing looks complete and silently
//     has no statistics. That happened to 1100 of 1677 questions across three
//     courses before anyone noticed. ANSWER THE SESSION, THEN EXPORT.
//
// Changes in 3.3:
//   - added the TEXT ONLY button (see above).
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
      if (!json.data[0] || !('options' in json.data[0])) return; // it's the questions feed
      var sid = sessionIdFrom(url);
      var page = (String(url).match(PAGE_RE) || [])[1] || String(Object.keys(store[sid] || {}).length + 1);
      (store[sid] = store[sid] || {})[page] = json.data;
      if (json.meta) metaStore[sid] = json.meta; // carries total -> completeness check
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

  function mergedFor(sid) {
    var out = [];
    Object.keys(store[sid] || {}).map(Number).sort(function (a, b) { return a - b; })
      .forEach(function (p) { out = out.concat(store[sid][String(p)]); });
    return out;
  }

  // HOW MANY QUESTIONS CARRY THE ANSWER DISTRIBUTION.
  //
  // Each option has a `percentage` — the share of people who picked it. The site
  // only sends it for a question you have ALREADY ANSWERED, which is sensible on
  // their side: the top option is the correct one ~98% of the time, so sending it
  // early would give the answer away.
  //
  // That makes the distribution silently conditional on how the session was
  // worked, and it has already cost us: of 1677 questions captured across three
  // courses, 1100 came back with no distribution at all, and every single one of
  // those was unanswered when it was exported. Nobody noticed for months, because
  // an export with no statistics looks exactly like an export with them.
  //
  // It cannot be recovered afterwards except by answering the questions again.
  function statsCount(merged) {
    var n = 0;
    merged.forEach(function (q) {
      var opts = q && q.options;
      if (!opts || !opts.length) return;
      for (var i = 0; i < opts.length; i++) {
        if (!opts[i] || opts[i].percentage === null || opts[i].percentage === undefined) return;
      }
      n++;
    });
    return n;
  }

  function download(payload, name) {
    var blob = new Blob([JSON.stringify(payload)], { type: 'application/json' });
    var a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = name;
    document.body.appendChild(a); a.click(); a.remove();
    return blob.size;
  }

  function mb(bytes) {
    return bytes > 1048576 ? (bytes / 1048576).toFixed(1) + ' MB'
                           : Math.round(bytes / 1024) + ' KB';
  }

  // TEXT-ONLY export. Same shape as the full one, minus the base64 figures, and
  // carrying only the fields the repair actually reads.
  //
  // Why it exists: the full export embeds every figure as base64, which puts a
  // session into the tens of megabytes — fine for a local import, far too big to
  // hand to someone over chat. Emphasis and table structure live entirely in the
  // `explanation` HTML, so dropping the images loses nothing for a repair and
  // shrinks the file by ~50x.
  //
  // Use this one when someone else is going to run restore_bold.py for you.
  // Use the FULL export when you are importing new questions, because that is
  // the only one carrying the figures.
  function liteFor(merged) {
    return merged.map(function (q) {
      return {
        id: q.id,
        content: q.content,
        question: q.question,
        explanation: q.explanation, // the raw HTML — the whole point
        year: q.year,
        options: (q.options || []).map(function (o) {
          return { text: o.text, is_correct: o.is_correct };
        })
      };
    });
  }

  function showButton(sid) {
    function place() {
      if (!document.body) { setTimeout(place, 300); return; }
      var wrap = document.getElementById('mcq-export-wrap');
      if (!wrap) {
        wrap = document.createElement('div');
        wrap.id = 'mcq-export-wrap';
        wrap.style.cssText = 'position:fixed;bottom:20px;left:20px;z-index:2147483647;display:flex;flex-direction:column;gap:6px;align-items:flex-start';
        document.body.appendChild(wrap);
      }
      var base = 'padding:12px 16px;color:#fff;border:none;border-radius:10px;font:600 14px system-ui,sans-serif;box-shadow:0 3px 10px rgba(0,0,0,.35);cursor:pointer';
      var btn = document.getElementById('mcq-export-btn');
      var lite = document.getElementById('mcq-export-lite');
      if (!btn) {
        btn = document.createElement('button');
        btn.id = 'mcq-export-btn';
        btn.style.cssText = base + ';background:#22bb77';
        wrap.appendChild(btn);
      }
      if (!lite) {
        lite = document.createElement('button');
        lite.id = 'mcq-export-lite';
        lite.style.cssText = base + ';background:#3b7dd8;padding:9px 14px;font-size:13px';
        wrap.appendChild(lite);
      }

      var merged0 = mergedFor(sid);
      var count = merged0.length;
      var withStats = statsCount(merged0);
      var total = (metaStore[sid] || {}).total;
      // captured vs total makes a half-paged session obvious BEFORE it is
      // downloaded and imported as if it were the whole thing; "with stats"
      // does the same for the answer distribution, which is invisible otherwise
      btn.textContent = '⬇ Full session ' + sid + ' (' + count
        + (total ? ' / ' + total : '') + ' Q · ' + withStats + ' with stats) + figures';
      lite.textContent = '⬇ Text only (small — for a repair)';
      // green only when every captured question carries its distribution
      btn.style.background = withStats === 0 ? '#c0392b'
                           : withStats < count ? '#d68910' : '#22bb77';

      btn.onclick = function () {
        var merged = mergedFor(sid);
        // A full export with no distribution looks complete and imports cleanly,
        // so it is never silent: the button is red and asks for a second click.
        // TEXT ONLY is never gated — a repair capture legitimately has none.
        // No distribution: warn on the first click, export on a second one.
        // Everything else in the capture is complete; the statistics are the
        // only thing missing, and that is the student's call, not ours.
        if (statsCount(merged) === 0 && !btn._armed) {
          btn._armed = true;
          btn.textContent = '⚠ no answer stats — click again within 6s to export anyway';
          setTimeout(function () { if (btn._armed) { btn._armed = false; showButton(sid); } }, 6000);
          return;
        }
        btn._armed = false;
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
          var size = download({ data: merged, images: images,
                                meta: metaStore[sid] || {}, session_id: sid },
                              'mcqology_session_' + sid + '.json');
          btn.disabled = false;
          btn.textContent = '✅ full: ' + count + ' Q, ' + withStats + ' with stats, '
            + Object.keys(images).length + ' figures, ' + mb(size);
        });
      };

      lite.onclick = function () {
        var merged = mergedFor(sid);
        var size = download({ data: liteFor(merged), meta: metaStore[sid] || {},
                              session_id: sid, lite: true },
                            'mcqology_session_' + sid + '_text.json');
        lite.textContent = '✅ text only: ' + count + ' Q, ' + mb(size);
        setTimeout(function () { lite.textContent = '⬇ Text only (small — for a repair)'; }, 6000);
      };
    }
    place();
  }
})();
