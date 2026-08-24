/* 777Uni — shared page-shell polish, loaded on every student-facing page
 * (after supabase-client.js). One place instead of per-page copies:
 *  - <link rel="preconnect"> to the Supabase origin (first data call skips
 *    the DNS/TLS handshake),
 *  - cross-document View Transitions (Chrome cross-fades between pages;
 *    other browsers just navigate — progressive enhancement),
 *  - hover/first-touch prefetch of same-site .dc.html links,
 *  - a visible :focus-visible ring + prefers-reduced-motion kill-switch,
 *  - a shared .sk skeleton-shimmer class,
 *  - window.RecallCache: per-user localStorage cache for stale-while-
 *    revalidate page loads (render last-known data instantly, then patch in
 *    fresh). Cleared on sign-out by supabase-client.js.
 */
(function () {
  var SUPA = (window.RecallAuth && RecallAuth.URL) || 'https://ylvioepdnlzkmhnsvnxs.supabase.co';

  // ---- preconnect (crossorigin: the REST calls are CORS fetches) ----
  var pc = document.createElement('link');
  pc.rel = 'preconnect'; pc.href = SUPA; pc.crossOrigin = 'anonymous';
  document.head.appendChild(pc);

  // ---- shared styles: view transitions, focus ring, skeleton, reduced motion ----
  var st = document.createElement('style');
  st.textContent = [
    '@view-transition{navigation:auto}',
    '::view-transition-old(root),::view-transition-new(root){animation-duration:.16s}',
    ':focus-visible{outline:2px solid #0071e3;outline-offset:2px;border-radius:4px}',
    '.sk{position:relative;overflow:hidden;background:rgba(0,0,0,.07) !important;border-radius:8px;color:transparent !important;pointer-events:none}',
    '.sk::after{content:"";position:absolute;inset:0;transform:translateX(-100%);background:linear-gradient(90deg,transparent,rgba(255,255,255,.55),transparent);animation:skSlide 1.3s infinite}',
    '@keyframes skSlide{to{transform:translateX(100%)}}',
    // shared "couldn't load / retry" card — every page states the same thing the same way
    '.errcard{background:#fff;border-radius:16px;padding:30px 26px;margin-bottom:16px;box-shadow:rgba(0,0,0,.06) 0 1px 3px;text-align:center}',
    '.errcard h2{margin:0;font-size:19px;font-weight:600;letter-spacing:-.35px;color:#1d1d1f}',
    '.errcard p{margin:8px auto 18px;max-width:400px;font-size:14.5px;line-height:1.5;letter-spacing:-.15px;color:rgba(0,0,0,.55)}',
    '.errbtn{height:42px;padding:0 22px;border-radius:980px;border:none;background:#0071e3;color:#fff;font-size:15px;font-weight:500;letter-spacing:-.2px;font-family:inherit;cursor:pointer;transition:filter .16s}',
    '.errbtn:hover{filter:brightness(1.08)}',
    '.errbtn:active{filter:brightness(.94)}',
    '.errbtn[disabled]{opacity:.6;cursor:progress}',
    // offline banner (injected below, so no page template has to carry it)
    '#rc-offline{position:fixed;left:0;right:0;bottom:0;z-index:9000;display:none;align-items:center;justify-content:center;gap:8px;padding:11px 16px;background:#1d1d1f;color:#fff;font-size:13.5px;letter-spacing:-.15px;font-family:inherit;box-shadow:0 -4px 24px rgba(0,0,0,.2)}',
    'body.rc-off #rc-offline{display:flex}',
    // ---- shared study-page shell: left rail + main column (one system across
    //      Dashboard/Practice/Performance/Saved/My Courses). Defined here so
    //      there is a single source of truth and no per-page drift; loads in
    //      <head> before first paint, so no layout flash. ----
    '.dashwrap{max-width:1400px;margin:0 auto;padding:24px 22px 90px}',
    '.dashlayout{display:grid;grid-template-columns:236px minmax(0,1fr);gap:28px;align-items:start}',
    '.sidenav{position:sticky;top:76px;display:flex;flex-direction:column;gap:16px}',
    '.navgroup{display:flex;flex-direction:column;gap:2px}',
    '.navlabel{font-size:11px;font-weight:600;text-transform:uppercase;letter-spacing:.06em;color:rgba(0,0,0,.38);padding:0 12px 6px}',
    '.navbtn{display:flex;align-items:center;gap:11px;width:100%;text-align:left;border:none;border-radius:10px;padding:9px 12px;font-family:inherit;font-size:13.5px;letter-spacing:-.15px;cursor:pointer;background:none;color:rgba(0,0,0,.62);font-weight:450;transition:background .16s,color .16s}',
    '.navbtn:hover{background:rgba(0,0,0,.045);color:#1d1d1f}',
    '.navbtn.on{background:#fff;box-shadow:rgba(0,0,0,.07) 0 1px 3px;color:#0071e3;font-weight:600}',
    '.navbtn.on:hover{background:#fff}',
    '.navcount{margin-left:auto;font-size:11px;font-weight:600;letter-spacing:-.05px;color:rgba(0,0,0,.4);background:#ececf0;padding:1px 7px;border-radius:980px}',
    '@media(max-width:980px){',
    '  .dashlayout{grid-template-columns:1fr !important;gap:18px}',
    '  .sidenav{position:sticky;top:52px;z-index:40;flex-direction:row !important;overflow-x:auto;background:#f5f5f7;margin:0 -22px;padding:10px 22px;gap:6px;-webkit-overflow-scrolling:touch}',
    '  .navgroup{flex-direction:row !important;gap:6px}',
    '  .navlabel{display:none}',
    '  .navbtn{flex:none;white-space:nowrap;background:#fff;box-shadow:rgba(0,0,0,.05) 0 1px 2px;min-height:44px;padding:0 14px}',
    '  .navcount{display:none}',
    '}',
    '@media (prefers-reduced-motion: reduce){',
    '  @view-transition{navigation:none}',
    '  *,*::before,*::after{animation-duration:.01ms !important;animation-iteration-count:1 !important;transition-duration:.01ms !important;scroll-behavior:auto !important}',
    '}'
  ].join('\n');
  document.head.appendChild(st);

  // ---- offline banner: a dropped connection reads as "we know", not a broken page ----
  function mountOffline() {
    if (document.getElementById('rc-offline')) return;
    var bar = document.createElement('div');
    bar.id = 'rc-offline';
    bar.setAttribute('role', 'status');
    bar.innerHTML = '<span style="width:7px;height:7px;border-radius:50%;background:#ff9f0a;flex:none"></span>'
      + '<span>You’re offline — showing the last data we loaded. Changes will save when you reconnect.</span>';
    document.body.appendChild(bar);
    var sync = function () { document.body.classList.toggle('rc-off', !navigator.onLine); };
    window.addEventListener('online', sync);
    window.addEventListener('offline', sync);
    sync();
  }
  if (document.body) mountOffline();
  else document.addEventListener('DOMContentLoaded', mountOffline);

  // ---- prefetch likely-next pages on hover / first touch ----
  var prefetched = {};
  function prefetch(href) {
    if (!href || prefetched[href]) return;
    prefetched[href] = true;
    var l = document.createElement('link');
    l.rel = 'prefetch'; l.href = href; l.as = 'document';
    document.head.appendChild(l);
  }
  function prefetchable(a) {
    if (!a || !a.href || a.origin !== location.origin) return null;
    var last = '';
    try { last = decodeURIComponent(a.pathname.split('/').pop() || ''); } catch (e) { return null; }
    if (!/\.dc\.html$/i.test(last)) return null;
    if (a.href === location.href) return null;
    return a.href;
  }
  function onIntent(e) {
    var t = e.target;
    var a = t && t.closest ? t.closest('a[href]') : null;
    var href = prefetchable(a);
    if (href) prefetch(href);
  }
  document.addEventListener('mouseover', onIntent, { passive: true });
  document.addEventListener('touchstart', onIntent, { passive: true });

  // ---- stale-while-revalidate cache (per user, so a shared device never
  //      shows someone else's numbers; JSON-safe state slices only) ----
  // Bump when the SHAPE of any cached slice changes -- a new field, a renamed
  // one, a different unit. A slice written by an older build is missing the
  // field the new render reads, and a missing field reads as a WRONG NUMBER
  // rather than as an error. That is not hypothetical: adding answeredIds to
  // the practice slice would have painted every block "Not started" for one
  // frame on every existing student's next visit, which is the exact bug that
  // change was written to fix.
  //
  // The version sits in the key, so an old slice is not read, not migrated and
  // not trusted -- it simply is not found, and the page falls through to its
  // normal cold load. Stale entries are swept once on startup instead of being
  // left to sit in localStorage until the quota complains.
  var CACHE_SCHEMA = 'v2';
  var CACHE_ROOT = 'recall-cache:';
  function cacheKey(key) {
    var uid = 'anon';
    try { uid = localStorage.getItem('sb-user-id') || 'anon'; } catch (e) {}
    return CACHE_ROOT + CACHE_SCHEMA + ':' + uid + ':' + key;
  }
  function sweepOldSchemas() {
    try {
      var live = CACHE_ROOT + CACHE_SCHEMA + ':';
      for (var i = localStorage.length - 1; i >= 0; i--) {
        var k = localStorage.key(i);
        if (k && k.indexOf(CACHE_ROOT) === 0 && k.indexOf(live) !== 0) localStorage.removeItem(k);
      }
    } catch (e) {}
  }
  window.RecallCache = {
    get: function (key) {
      try {
        var raw = localStorage.getItem(cacheKey(key));
        return raw ? JSON.parse(raw).d : null;
      } catch (e) { return null; }
    },
    put: function (key, data) {
      try { localStorage.setItem(cacheKey(key), JSON.stringify({ t: Date.now(), d: data })); } catch (e) {}
    },
    // Drop one entry. Stale-while-revalidate is right for a page load and wrong
    // straight after the student changed something: rendering the last-known
    // numbers first makes a reset look like it did nothing. Anything that
    // changes progress calls this, so the next render has to go and ask.
    drop: function (key) {
      try { localStorage.removeItem(cacheKey(key)); } catch (e) {}
    },
    clear: function () {
      try {
        for (var i = localStorage.length - 1; i >= 0; i--) {
          var k = localStorage.key(i);
          if (k && k.indexOf(CACHE_ROOT) === 0) localStorage.removeItem(k);
        }
      } catch (e) {}
    }
  };
  sweepOldSchemas();

  // ---- progress changed: refresh here, and in every other open tab ----------
  // The cached slices that describe progress. A change to any of them
  // invalidates all of them, because they are different views of one thing.
  var PROGRESS_KEYS = ['nav', 'dashboard', 'practice', 'performance', 'createtest', 'saved'];
  var PING = 'recall-progress-ping';
  var listeners = [];

  function onProgressChanged(fn) { if (typeof fn === 'function') listeners.push(fn); }

  function fireLocal() {
    for (var i = 0; i < listeners.length; i++) {
      try { listeners[i](); } catch (e) {}
    }
  }

  // Call after answering, resetting, or building a block.
  function progressChanged() {
    for (var i = 0; i < PROGRESS_KEYS.length; i++) window.RecallCache.drop(PROGRESS_KEYS[i]);
    // localStorage 'storage' events fire in OTHER tabs only, never the writer —
    // so the writing tab is refreshed directly and the others by the ping.
    try { localStorage.setItem(PING, String(Date.now())); } catch (e) {}
    fireLocal();
  }

  window.addEventListener('storage', function (e) {
    if (!e || e.key !== PING) return;
    for (var i = 0; i < PROGRESS_KEYS.length; i++) window.RecallCache.drop(PROGRESS_KEYS[i]);
    fireLocal();
  });

  // Coming back to a tab that was left open: its numbers may be minutes stale.
  document.addEventListener('visibilitychange', function () {
    if (document.visibilityState === 'visible') fireLocal();
  });

  window.RecallProgress = {
    changed: progressChanged,
    onChange: onProgressChanged,
    keys: PROGRESS_KEYS
  };

  // ---- emphasis in question content ----------------------------------------
  // MCQology prints the key term of an explanation in BOLD, and shades cells in
  // its comparison tables. Both carry teaching weight — they are what the
  // student's eye is meant to land on. Explanation blocks store plain strings,
  // so the emphasis travels inside them as two markers:
  //     **bold**        the key term
  //     ==highlight==   a shaded run, or a shaded table cell
  // (see .claude/skills/mcq-import — the importers write them.)
  //
  // DCLogic templates render text, never HTML, so a page cannot drop a <b> into
  // a binding: it would show up as literal "<b>". Instead we split a string
  // into runs and let the template loop over them with an sc-for. That is also
  // the safe option — nothing from the database is ever parsed as markup, so a
  // question body cannot inject anything into the page.
  var BOLD = '**', HL = '==';
  var BOLD_CSS = 'font-weight:600;color:#1d1d1f';
  var HL_CSS = 'background:#fff3bf;border-radius:3px;padding:0 2px;box-decoration-break:clone;-webkit-box-decoration-break:clone';
  var IT_CSS = 'font-style:italic';
  // Italic and colour are written by the console's formatting toolbar rather
  // than by MCQology, so they get their own marker family: {i}…{/i} and
  // {c:name}…{/c}. Two-character sigils were the obvious alternative and are
  // wrong here — "__" already appears in real questions as a fill-in-the-blank
  // rule ("a) ______ Stature", "a maximum score of ___"), and "//" appears
  // 1888 times inside URLs. A braced marker collides with nothing in the bank,
  // and an admin reading the raw string can tell what it means.
  var IT_O = '{i}', IT_C = '{/i}', COL_C = '{/c}';
  var COL_O = /^\{c:([a-z]+)\}/;
  var COL_ANY = /\{c:[a-z]+\}/g;
  // The palette is fixed and only a NAME is ever stored. The renderer maps the
  // name to a colour here, so nothing out of the database can reach a style
  // attribute — an unrecognised name renders as unstyled text, not as CSS.
  // Every value clears 4.5:1 on white: a red the student cannot read is not
  // emphasis.
  var COLOURS = {
    red: '#c8102e', orange: '#9a4b00', green: '#1a7f37', blue: '#0055b8',
    purple: '#6b21a8', teal: '#0f6f74', grey: '#6e6e73'
  };
  // A short line that is a heading in the source ("Correct Answer:",
  // "Key point:"). These print bold in MCQology and read as run-on prose
  // without it, so a whole-line label is emphasised even with no markers.
  var LABEL_RE = /^[A-Z][^.!?]{0,58}:$/;

  // A student's own highlighter. Five colours, light enough to read black text
  // through. Stored by NAME like the text colours, so nothing out of the
  // database reaches a style attribute.
  var MARKERS = {
    yellow: '#fff3bf', green: '#d3f9d8', blue: '#d0ebff',
    pink: '#ffdeeb', orange: '#ffe8cc'
  };

  // Colour is applied last so it wins over the grey that bold carries; the
  // student's highlight is applied after that, because it is the one thing on
  // the line they put there themselves.
  function styleFor(bold, hl, it, colour, mark) {
    var css = [];
    if (bold) css.push(BOLD_CSS);
    if (it) css.push(IT_CSS);
    if (hl) css.push(HL_CSS);
    if (colour && COLOURS[colour]) css.push('color:' + COLOURS[colour]);
    if (mark && MARKERS[mark]) {
      css.push('background:' + MARKERS[mark]);
      css.push('border-radius:3px;padding:0 1px;box-decoration-break:clone;-webkit-box-decoration-break:clone');
    }
    return css.join(';');
  }

  // Markers toggle, so a scan handles nesting ("==**both**==") without the
  // pairing games a regex would need. An odd count means the source left one
  // open; those are stripped up front so a stray marker can never leak onto the
  // screen, and can never emphasise the whole rest of a paragraph.
  // `marks` is optional: a list of {start, end, color} in offsets into plain()
  // output — markers stripped — so emphasis in the source can never shift a
  // student's highlight. Called with one argument this behaves exactly as it
  // always has, which every page that already uses it depends on.
  function runs(s, marks) {
    var str = String(s == null ? '' : s);
    var hs = (marks && marks.length) ? marks : null;
    if (str.split(BOLD).length % 2 === 0) str = str.split(BOLD).join('');
    if (str.split(HL).length % 2 === 0) str = str.split(HL).join('');
    // The braced markers are not symmetric, so they are balanced by counting
    // opens against closes rather than by parity.
    if (str.split(IT_O).length !== str.split(IT_C).length) {
      str = str.split(IT_O).join('').split(IT_C).join('');
    }
    if ((str.match(COL_ANY) || []).length !== str.split(COL_C).length - 1) {
      str = str.replace(COL_ANY, '').split(COL_C).join('');
    }
    // the whole-line label shortcut cannot apply when part of that line is
    // highlighted, or the highlight would be swallowed by the single run
    if (!hs && LABEL_RE.test(str.trim()) && str.indexOf(BOLD) < 0 && str.indexOf(HL) < 0) {
      return [{ text: str, bold: true, hl: false, italic: false, colour: '', mark: '', style: BOLD_CSS }];
    }
    var out = [], buf = '', bold = false, hl = false, it = false, colour = '', i = 0;
    // pos counts characters actually emitted — i.e. the plain-text offset —
    // so it stays in step with what the offsets were measured against
    var pos = 0, mark = '';
    function markAt(p) {
      if (!hs) return '';
      for (var k = 0; k < hs.length; k++) {
        if (p >= hs[k].start && p < hs[k].end) return hs[k].color || 'yellow';
      }
      return '';
    }
    function push() {
      if (buf) out.push({
        text: buf, bold: bold, hl: hl, italic: it, colour: colour, mark: mark,
        style: styleFor(bold, hl, it, colour, mark)
      });
      buf = '';
    }
    while (i < str.length) {
      var two = str.substr(i, 2);
      if (two === BOLD) { push(); bold = !bold; i += 2; continue; }
      if (two === HL) { push(); hl = !hl; i += 2; continue; }
      if (str.substr(i, 3) === IT_O) { push(); it = true; i += 3; continue; }
      if (str.substr(i, 4) === IT_C) { push(); it = false; i += 4; continue; }
      if (str.substr(i, 4) === COL_C) { push(); colour = ''; i += 4; continue; }
      if (str.charAt(i) === '{') {
        var m = COL_O.exec(str.slice(i));
        // An unknown name still consumes its marker, so a typo shows the words
        // without their colour instead of showing "{c:mauve}" to a student.
        if (m) { push(); colour = COLOURS[m[1]] ? m[1] : ''; i += m[0].length; continue; }
      }
      // a change of highlight splits the run the same way a marker does
      var here = markAt(pos);
      if (here !== mark) { push(); mark = here; }
      buf += str.charAt(i); i++; pos++;
    }
    push();
    return out.length ? out
      : [{ text: '', bold: false, hl: false, italic: false, colour: '', mark: '', style: '' }];
  }

  // For places that can only take a flat string (chips, titles, search
  // snippets) — drop the markers rather than showing them raw.
  function plain(s) {
    return String(s == null ? '' : s)
      .split(BOLD).join('').split(HL).join('')
      .split(IT_O).join('').split(IT_C).join('')
      .replace(COL_ANY, '').split(COL_C).join('');
  }

  window.RecallText = { runs: runs, plain: plain, colours: COLOURS, markers: MARKERS };

  // ---- shared study-page sidebar: structure, launch behaviour and the data it
  //      needs, in ONE place so all five pages render an identical rail. Pages
  //      supply { activePage, subjects, subjStats, resume } to build(); the ones
  //      that don't already load that data call load() first. ----
  var ICONS = {
    home:    'M4 11l8-7 8 7M6 10v9h12v-9',
    bank:    'M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01',
    practice:'M20.59 13.41 12 22l-9-9V4h9l8.59 8.59a2 2 0 0 1 0 2.82zM7 7h.01',
    build:   'M12 5v14M5 12h14',
    play:    'M3 5.5h18v13H3zM10 9.5l5 2.5-5 2.5z',
    chart:   'M4 19V5M4 19h16M8 15l3-4 3 2 4-6',
    flag:    'M5 21V4M5 4h11l-2 4 2 4H5',
    trophy:  'M7 4h10v4a5 5 0 0 1-10 0zM12 13v4M9 20h6',
    courses: 'M3 8l9-4 9 4-9 4zM7 11v5c0 1 2 2 5 2s5-1 5-2v-5',
    user:    'M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM4 20a8 8 0 0 1 16 0',
    subject: 'M4 5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2v15l-6-3-6 3z',
    reset:   'M3 12a9 9 0 1 0 3-6.7L3 8M3 3v5h5'
  };

  function go(href) { window.location.href = href; }

  // Open a subject's study page (topics + your blocks). A subject is NEVER a
  // block: opening a course must never hand the student all 404 questions as one
  // endless session. Only a topic (or a built test) becomes a runnable block.
  // Clicking a subject in the rail should SHOW YOU THAT SUBJECT'S TOPICS. It
  // used to set the subject and reload Practice at the top of the page — so if
  // you were already on Practice, the whole visible result was a flash, and the
  // topics you asked for were further down, unopened. That is the "it just takes
  // me to the home of the Practice page" report.
  function goSubject(sub) {
    if (!sub || !sub.name) return;
    try {
      localStorage.setItem('recall-subject', sub.name);
      if (sub.id) localStorage.setItem('recall-subject-id', sub.id); else localStorage.removeItem('recall-subject-id');
      localStorage.removeItem('recall-topic');
      localStorage.removeItem('recall-test-id');
      // read by Practice on load, and by the listener below when it is already open
      localStorage.setItem('recall-open-subject', sub.name);
    } catch (e) {}
    // Already on Practice: don't navigate, just open it. A page reload to reach
    // something further down the page you are already looking at is not
    // navigation, it is a flash.
    var here = (location.pathname.split('/').pop() || '').toLowerCase();
    if (here.indexOf('practice') === 0) {
      try { window.dispatchEvent(new CustomEvent('recall-open-subject', { detail: sub.name })); } catch (e) {}
      return;
    }
    go('Practice.dc.html');
  }

  // fresh Question Bank launch — the exact hand-off keys Practice/Dashboard use.
  // A topic is REQUIRED: without one there is no bounded block to run, so we send
  // the student to the subject's page instead of opening the whole course.
  // Practising a topic opens the WHOLE topic as one block — a topic is a coherent
  // unit, unlike a whole course. It is still a real, labelled custom_tests block
  // so it shows in Practice, resumes, and tracks progress.
  //
  // Two rules keep that from causing surprises:
  //  - an open block for the same topic is resumed, not duplicated;
  //  - it is marked mode:'topic' so it does NOT consume the Create-a-test
  //    "Unused" pool (opening a topic is not the same as reserving its
  //    questions for a built test).
  // opts.unusedOnly builds the block from the questions this student has not
  // answered yet. Practice owns topics now, so it also owns the thing the test
  // builder's "Unused" pool used to be the only way to get: a student who has
  // done 80% of Cardiology should not have to wade through it to reach the 20%
  // that is new.
  function goPractise(sub, topic, opts) {
    if (!sub || !sub.name) return;
    if (!topic) { goSubject(sub); return; }
    opts = opts || {};
    var A = window.RecallAuth;
    // hand-off used whether or not the block row is written
    var handoff = function (testId) {
      try {
        localStorage.setItem('recall-subject', sub.name);
        if (sub.id) localStorage.setItem('recall-subject-id', sub.id); else localStorage.removeItem('recall-subject-id');
        localStorage.setItem('recall-topic', topic);
        if (testId) localStorage.setItem('recall-test-id', testId); else localStorage.removeItem('recall-test-id');
        sessionStorage.setItem('recall-direct', '1');
      } catch (e) {}
      go('Question Bank.dc.html');
    };
    if (!A || !A.isSignedIn() || !sub.id) { handoff(null); return; }
    var uid = A.userId(), enc = encodeURIComponent(uid);
    Promise.all([
      A.authedFetch('/rest/v1/questions?subject_id=eq.' + sub.id + '&status=eq.Published&topic=eq.' +
        encodeURIComponent(topic) + '&select=id').then(function (r) { return r.json(); }),
      // an existing open block for this exact topic is resumed, never duplicated
      A.authedFetch('/rest/v1/custom_tests?user_id=eq.' + enc + '&subject_id=eq.' + sub.id +
        '&mode=eq.topic&completed_at=is.null&select=id,topics,question_count,done&order=created_at.desc')
        .then(function (r) { return r.json(); }),
      // only needed to subtract, so it is skipped for a whole-topic block
      opts.unusedOnly
        ? A.authedFetch('/rest/v1/question_responses?user_id=eq.' + enc + '&subject_id=eq.' +
            sub.id + '&select=question_id').then(function (r) { return r.json(); })
        : Promise.resolve([])
    ]).then(function (res) {
      var qs = Array.isArray(res[0]) ? res[0] : [];
      var ids = qs.map(function (q) { return q.id; }).filter(Boolean);
      if (!ids.length) { handoff(null); return; }

      if (opts.unusedOnly) {
        var seen = {};
        (Array.isArray(res[2]) ? res[2] : []).forEach(function (r) {
          if (r && r.question_id) seen[r.question_id] = true;
        });
        var fresh = ids.filter(function (id) { return !seen[id]; });
        // nothing left unused: give the whole topic rather than an empty block,
        // and let the page say so instead of starting something with no
        // questions in it
        if (fresh.length) ids = fresh;
        else if (window.RecallToast) RecallToast.show('Nothing left unused in ' + topic + ' — showing the whole topic.');
      }

      // A block is finished when the student PRESSES Finish — which stamps
      // completed_at, and the query above already excludes those. It is not
      // finished merely because every question in it has been answered.
      //
      // That distinction was the bug behind "I answer questions, leave, come
      // back, and I am at the beginning again": the guard also required
      // done < question_count, so a block you had worked all the way through
      // was treated as unavailable and re-entering the topic silently built a
      // TWIN. The answers were never lost — they were stranded in a block
      // nothing pointed at any more, while a brand-new empty one took its
      // place. On a one-question topic it happened on the very first return.
      var open = (Array.isArray(res[1]) ? res[1] : []).filter(function (t) {
        var tp = Array.isArray(t.topics) ? t.topics : [];
        return tp.length === 1 && tp[0] === topic;
      })[0];
      // Resume wins, even over an unused-only request: an open block IS this
      // student's place in the topic, and starting a parallel one would split
      // their progress across two blocks for the same topic — the exact twin
      // this guard exists to prevent. Say so rather than silently ignoring the
      // choice they just made.
      if (open && open.id) {
        if (opts.unusedOnly && window.RecallToast) {
          RecallToast.show('Picking up where you left off in ' + topic + '. Finish or delete that block to start a fresh-questions one.');
        }
        handoff(open.id);
        return;
      }

      A.authedFetch('/rest/v1/custom_tests', {
        method: 'POST', headers: { 'Prefer': 'return=representation' },
        body: JSON.stringify({ user_id: uid, subject_id: sub.id, subject: sub.name,
          topics: [topic], question_count: ids.length, mode: 'topic', pool: ids, done: 0 })
      }).then(function (r) { return r.json(); }).then(function (rows) {
        var row = Array.isArray(rows) && rows[0];
        handoff(row && row.id ? row.id : null);
      }).catch(function () { handoff(null); });
    }).catch(function () { handoff(null); });
  }

  function goResume(r) {
    if (!r) return;
    try {
      localStorage.setItem('recall-subject', r.subject);
      if (r.subjectId) localStorage.setItem('recall-subject-id', r.subjectId); else localStorage.removeItem('recall-subject-id');
      if (r.testId) localStorage.setItem('recall-test-id', r.testId); else localStorage.removeItem('recall-test-id');
      if (r.topic) localStorage.setItem('recall-topic', r.topic); else localStorage.removeItem('recall-topic');
      sessionStorage.setItem('recall-direct', '1');
    } catch (e) {}
    go('Question Bank.dc.html');
  }

  // "Continue studying" — resume an open block if there is one, else send the
  // student to Practice to pick a topic or build a test. It must never fall back
  // to opening a whole subject as one session.
  function launchQuestionBank(ctx) {
    ctx = ctx || {};
    var subjects = ctx.subjects || [];
    if (!subjects.length) { go('Browse.dc.html'); return; }
    if (ctx.resume) { goResume(ctx.resume); return; }
    go('Practice.dc.html');
  }

  function build(opts) {
    opts = opts || {};
    var here = opts.activePage || '';
    var subjects = opts.subjects || [];
    var subjStats = opts.subjStats || [];
    var resume = opts.resume || null;
    function link(label, href, icon, title) {
      return { label: label, icon: ICONS[icon], title: title || label,
        cls: 'navbtn' + (href === here ? ' on' : ''), hasCount: false, count: '',
        onClick: (function (h) { return function () { go(h); }; })(href) };
    }
    var groups = [
      { label: 'Study', items: [
        // Resume an open block, else go to Practice to pick a topic or build a
        // test. It never starts a new set on its own — the only two ways to
        // START questions are Create-a-test and topic practice.
        { label: 'Continue', icon: ICONS.bank, cls: 'navbtn', hasCount: false, count: '',
          title: resume ? 'Resume your open block' : (subjects.length ? 'Pick a topic or build a test' : 'Unlock a subject first'),
          onClick: function () { launchQuestionBank({ subjects: subjects, subjStats: subjStats, resume: resume }); } },
        link('Practice', 'Practice.dc.html', 'practice', 'Subjects, topic blocks and your tests'),
        // The file is still Create Test.dc.html — the page became Revision, but
        // the name is referenced two dozen times and a student never sees it.
        link('Revision', 'Create Test.dc.html', 'build', 'Incorrect, flagged and due questions'),
        link('Lectures', 'Lectures.dc.html', 'play', 'Video library')
      ]}
    ];
    if (subjects.length) {
      var byId = {};
      subjStats.forEach(function (x) { if (x.subject_id) byId[x.subject_id] = x; });
      groups.push({ label: 'Your subjects', items: subjects.map(function (sub) {
        var stat = byId[sub.id] || {};
        var done = stat.questions_done || 0;
        return { label: sub.name, icon: ICONS.subject, title: 'Open ' + sub.name + ' — topics and your blocks',
          cls: 'navbtn', hasCount: done > 0, count: String(done),
          onClick: (function (s) { return function () { goSubject(s); }; })(sub) };
      }) });
    }
    groups.push({ label: 'Progress', items: [
      link('Dashboard', 'Dashboard.dc.html', 'home'),
      link('Performance', 'Performance.dc.html', 'chart', 'Accuracy, trends and weak topics'),
      link('Saved & flagged', 'Saved.dc.html', 'flag'),
      link('Results', 'Results.dc.html', 'trophy', 'Your latest score report')
    ] });
    var account = [link('Account', 'Account.dc.html', 'user')];
    // The third entry point (C4). Only offered when there is something to
    // reset, and it asks which course rather than assuming one.
    if (subjects.length) {
      account.push({ label: 'Reset progress', icon: ICONS.reset, cls: 'navbtn',
        hasCount: false, count: '', title: 'Clear a course, or just some topics',
        onClick: function () { openReset({ subjects: subjects }); } });
    }
    groups.push({ label: 'Account', items: account });
    return groups;
  }

  // load the rail's data (unlocked subjects + progress counts + resume) for pages
  // that don't already have it. SWR-cached under 'nav' so repeat visits are instant.
  function load() {
    var A = window.RecallAuth;
    if (!A || !A.isSignedIn()) return Promise.resolve({ subjects: [], subjStats: [], resume: null });
    var uid = A.userId();
    var enc = encodeURIComponent(uid);
    return Promise.all([
      A.authedFetch('/rest/v1/subject_stats?select=subject_id,subject,active&order=sort_order,year,subject').then(function (r) { return r.json(); }),
      A.authedFetch('/rest/v1/enrollments?user_id=eq.' + enc + '&product=eq.qbank&select=subject_id,status,expires_at').then(function (r) { return r.json(); }),
      A.authedFetch('/rest/v1/user_subject_stats?user_id=eq.' + enc + '&select=subject_id,subject,questions_done,last_activity').then(function (r) { return r.json(); }),
      A.authedFetch('/rest/v1/session_progress?user_id=eq.' + enc + '&select=set_key,snapshot,updated_at&order=updated_at.desc').then(function (r) { return r.json(); })
    ]).then(function (res) {
      var stats = Array.isArray(res[0]) ? res[0] : [];
      var enrolls = Array.isArray(res[1]) ? res[1] : [];
      var subjStats = Array.isArray(res[2]) ? res[2] : [];
      var progress = Array.isArray(res[3]) ? res[3] : [];
      var now = Date.now(), active = {};
      enrolls.forEach(function (e) {
        if (e.status === 'active' && (!e.expires_at || new Date(e.expires_at).getTime() > now)) active[e.subject_id] = true;
      });
      var subjects = stats.filter(function (x) { return x.active !== false && active[x.subject_id]; })
        .map(function (x) { return { id: x.subject_id, name: x.subject }; });
      var resume = null;
      for (var i = 0; i < progress.length; i++) {
        var sn = progress[i] && progress[i].snapshot;
        if (!sn || !Array.isArray(sn.qids) || !sn.qids.length) continue;
        var m = sn.submittedMap || {};
        var answered = Object.keys(m).filter(function (k) { return m[k]; }).length;
        if (answered >= sn.qids.length) continue;
        var key = String(progress[i].set_key || '');
        var isTest = !!sn.testId || key.indexOf('qbank:test:') === 0;
        var subject = sn.subject || (isTest ? '' : key.replace(/^qbank:/, ''));
        if (!subject) continue;
        resume = { subject: subject, subjectId: sn.subjectId || null, testId: sn.testId || null, topic: sn.topic || null };
        break;
      }
      var ctx = { subjects: subjects, subjStats: subjStats, resume: resume };
      if (window.RecallCache) RecallCache.put('nav', ctx);
      return ctx;
    }).catch(function () {
      return (window.RecallCache && RecallCache.get('nav')) || { subjects: [], subjStats: [], resume: null };
    });
  }

  // ---- due review ----------------------------------------------------------
  // Build a block from the questions the schedule says are due (see migrations
  // 0036/0037). Same shape as a topic block, so the runner, the resume strip
  // and progress saving all work unchanged — it is just a different way of
  // choosing which questions go in.
  function goDue(sub, limit) {
    if (!sub || !sub.id) return;
    var A = window.RecallAuth;
    var handoff = function (testId) {
      try {
        localStorage.setItem('recall-subject', sub.name || '');
        localStorage.setItem('recall-subject-id', sub.id);
        // a review block spans topics by design — never inherit a topic filter
        localStorage.removeItem('recall-topic');
        if (testId) localStorage.setItem('recall-test-id', testId); else localStorage.removeItem('recall-test-id');
        sessionStorage.setItem('recall-direct', '1');
      } catch (e) {}
      go('Question Bank.dc.html');
    };
    if (!A || !A.isSignedIn()) { handoff(null); return; }
    var uid = A.userId();
    A.authedFetch('/rest/v1/rpc/due_review_ids', {
      method: 'POST',
      body: JSON.stringify({ p_subject_id: sub.id, p_limit: limit || 40 })
    }).then(function (r) { return r.json(); }).then(function (rows) {
      // the RPC returns a set of ids; PostgREST gives scalars as bare values
      var ids = (Array.isArray(rows) ? rows : []).map(function (x) {
        return (x && typeof x === 'object') ? (x.due_review_ids || x.question_id) : x;
      }).filter(Boolean);
      if (!ids.length) { handoff(null); return; }
      return A.authedFetch('/rest/v1/custom_tests', {
        method: 'POST', headers: { 'Prefer': 'return=representation' },
        body: JSON.stringify({
          user_id: uid, subject_id: sub.id, subject: sub.name,
          topics: [], title: 'Due today · ' + sub.name,
          question_count: ids.length, mode: 'review', pool: ids, done: 0
        })
      }).then(function (r) { return r.json(); }).then(function (out) {
        var row = Array.isArray(out) && out[0];
        if (window.RecallProgress) RecallProgress.changed();
        handoff(row && row.id ? row.id : null);
      });
    }).catch(function () { handoff(null); });
  }

  // ---- reset: one implementation, however you reach it ---------------------
  // Practice used to own this: its own sheet, its own six DELETEs, its own
  // localStorage sweep. Create Test had none at all. Three copies of a
  // destructive action is how they drift apart, and the one that drifts is the
  // one that leaves a student in a state nobody can explain — so it lives here
  // and every page calls the same thing.
  //
  // The database side is migration 0038: reset_preview says what would go,
  // reset_progress does it in one transaction and hands back a token, and
  // reset_undo puts it all back. The ten-second undo is real rather than a
  // delayed delete, so closing the tab cannot leave a reset half-promised.
  var RESET_BTN = 'height:42px;padding:0 20px;border-radius:980px;font-size:15px;'
    + 'font-weight:500;letter-spacing:-.2px;font-family:inherit;cursor:pointer';

  function rpc(name, body) {
    var A = window.RecallAuth;
    if (!A || !A.isSignedIn()) return Promise.reject(new Error('signed out'));
    return A.authedFetch('/rest/v1/rpc/' + name, {
      method: 'POST', body: JSON.stringify(body || {})
    }).then(function (r) { return r.json(); });
  }

  // The progress mirror in localStorage. The RPC cannot reach it, so it is
  // swept here — and snapshotted first, because undo has to put it back too.
  function sweepLocal(subject, topics, blockIds) {
    var saved = [], whole = !topics || !topics.length;
    var take = function (k) {
      try { saved.push([k, localStorage.getItem(k)]); localStorage.removeItem(k); } catch (e) {}
    };
    try {
      if (whole) {
        take('recall-progress:' + subject);
        var pre = 'recall-progress:' + subject + ':topic:';
        for (var i = localStorage.length - 1; i >= 0; i--) {
          var k = localStorage.key(i);
          if (k && k.indexOf(pre) === 0) take(k);
        }
      } else {
        // the course-wide key spans the reset topics, so it goes with them
        take('recall-progress:' + subject);
        for (var j = 0; j < topics.length; j++) {
          take('recall-progress:' + subject + ':topic:' + topics[j]);
        }
      }
      (blockIds || []).forEach(function (id) { take('recall-progress:test:' + id); });
    } catch (e) {}
    return saved;
  }
  function restoreLocal(saved) {
    (saved || []).forEach(function (kv) {
      try { if (kv[1] != null) localStorage.setItem(kv[0], kv[1]); } catch (e) {}
    });
  }

  function resetToast(msg, token, saved) {
    var old = document.getElementById('rc-reset-toast');
    if (old) old.parentNode.removeChild(old);
    var t = document.createElement('div');
    t.id = 'rc-reset-toast';
    t.setAttribute('role', 'status');
    t.style.cssText = 'position:fixed;left:0;right:0;bottom:0;z-index:130;display:flex;'
      + 'justify-content:center;padding:0 20px 26px;pointer-events:none';
    var inner = document.createElement('div');
    inner.style.cssText = 'display:flex;align-items:center;gap:14px;max-width:520px;'
      + 'background:#1d1d1f;color:#fff;border-radius:12px;padding:13px 16px;font-size:14.5px;'
      + 'letter-spacing:-.15px;box-shadow:rgba(0,0,0,.3) 0 12px 40px;pointer-events:auto';
    var span = document.createElement('span');
    span.textContent = msg;
    inner.appendChild(span);
    if (token) {
      var b = document.createElement('button');
      b.textContent = 'Undo';
      b.style.cssText = 'border:none;background:none;color:#6cb6ff;font-family:inherit;'
        + 'font-size:14.5px;font-weight:600;cursor:pointer;padding:0;flex:none';
      b.onclick = function () {
        b.disabled = true;
        rpc('reset_undo', { p_token: token }).then(function (out) {
          var ok = out && (out.found === true || out.restored > 0);
          restoreLocal(saved);
          if (window.RecallProgress) RecallProgress.changed();
          resetToast(ok ? 'Progress restored.' : 'That undo has already expired.', null, null);
        }).catch(function () {
          resetToast('Could not undo — nothing was restored.', null, null);
        });
      };
      inner.appendChild(b);
    }
    t.appendChild(inner);
    document.body.appendChild(t);
    // ten seconds is the window the undo is offered for; the backup itself
    // lives 24h, so a lost click is still recoverable by hand
    setTimeout(function () { if (t.parentNode) t.parentNode.removeChild(t); }, token ? 10000 : 4000);
  }

  // Reached from the rail, there is no course in hand — so ask for one first
  // rather than guessing. One course means no question worth asking.
  function pickCourse(subs) {
    if (document.getElementById('rc-reset')) return;
    var back = document.createElement('div');
    back.id = 'rc-reset';
    back.style.cssText = 'position:fixed;inset:0;z-index:120;background:rgba(0,0,0,.5);'
      + 'backdrop-filter:blur(6px);-webkit-backdrop-filter:blur(6px);display:flex;'
      + 'align-items:center;justify-content:center;padding:20px';
    var sheet = document.createElement('div');
    sheet.style.cssText = 'width:100%;max-width:420px;background:#fff;border-radius:16px;'
      + 'padding:24px;box-shadow:rgba(0,0,0,.3) 0 30px 80px';
    sheet.innerHTML = '<h2 style="margin:0 0 14px;font-size:20px;font-weight:600;'
      + 'letter-spacing:-.35px">Reset which course?</h2>';
    subs.forEach(function (s) {
      var b = document.createElement('button');
      b.textContent = s.name;
      b.style.cssText = 'display:block;width:100%;text-align:left;margin-bottom:7px;height:44px;'
        + 'padding:0 14px;border-radius:10px;border:1px solid rgba(0,0,0,.12);background:#fff;'
        + 'font-family:inherit;font-size:14.5px;letter-spacing:-.2px;color:#1d1d1f;cursor:pointer';
      b.onclick = function () {
        back.parentNode.removeChild(back);
        openReset({ subjectId: s.id, subject: s.name });
      };
      sheet.appendChild(b);
    });
    var c = document.createElement('button');
    c.textContent = 'Cancel';
    c.style.cssText = RESET_BTN + ';margin-top:8px;border:1px solid rgba(0,0,0,.18);background:#fff;color:#1d1d1f';
    c.onclick = function () { back.parentNode.removeChild(back); };
    sheet.appendChild(c);
    back.appendChild(sheet);
    back.onclick = function (e) { if (e.target === back) back.parentNode.removeChild(back); };
    document.body.appendChild(back);
  }

  function openReset(opts) {
    opts = opts || {};
    var subject = opts.subject || '';
    var subjectId = opts.subjectId;
    var topics = (opts.topics || []).slice();
    if (!subjectId) {
      var subs = opts.subjects || [];
      if (subs.length === 1) { subjectId = subs[0].id; subject = subs[0].name; }
      else if (subs.length > 1) { pickCourse(subs); return; }
      else return;
    }
    if (document.getElementById('rc-reset')) return;

    var picked = {}, scope = 'all';
    // `mistakes` defaults OFF, and that default is the point. Resetting a course
    // to study it again must not erase the record of what you have got wrong —
    // that record is what the Incorrect pool and the "you got this wrong before"
    // label are built from, and it is the most useful thing the app knows about
    // a student. It goes only if they ask for it here.
    var want = { prog: true, tests: false, saved: false, mistakes: false };

    var back = document.createElement('div');
    back.id = 'rc-reset';
    back.style.cssText = 'position:fixed;inset:0;z-index:120;background:rgba(0,0,0,.5);'
      + 'backdrop-filter:blur(6px);-webkit-backdrop-filter:blur(6px);display:flex;'
      + 'align-items:center;justify-content:center;padding:20px';
    var sheet = document.createElement('div');
    sheet.style.cssText = 'width:100%;max-width:470px;max-height:88vh;overflow-y:auto;background:#fff;'
      + 'border-radius:16px;padding:26px;box-shadow:rgba(0,0,0,.3) 0 30px 80px';
    back.appendChild(sheet);
    back.onclick = function (e) { if (e.target === back) close(); };
    function close() { if (back.parentNode) back.parentNode.removeChild(back); }

    sheet.innerHTML =
      '<h2 style="margin:0;font-size:21px;font-weight:600;letter-spacing:-.4px">Reset ' + esc(subject) + '?</h2>'
      + '<p style="margin:7px 0 16px;font-size:14.5px;line-height:1.5;letter-spacing:-.15px;color:rgba(0,0,0,.6)">'
      + 'Choose what to clear. You get ten seconds to undo it.</p>'
      + '<div id="rc-scope" style="display:flex;gap:6px;margin-bottom:12px"></div>'
      + '<div id="rc-topics" style="display:none;flex-wrap:wrap;gap:6px;margin-bottom:14px;'
      + 'max-height:150px;overflow-y:auto;padding:2px"></div>'
      + '<div id="rc-opts" style="display:flex;flex-direction:column;gap:2px;margin-bottom:14px;'
      + 'border:1px solid rgba(0,0,0,.09);border-radius:12px;padding:6px"></div>'
      + '<p id="rc-counts" style="margin:0 0 18px;font-size:13.5px;line-height:1.5;'
      + 'letter-spacing:-.1px;color:rgba(0,0,0,.62);min-height:20px">Counting…</p>'
      + '<div style="display:flex;gap:10px;justify-content:flex-end">'
      + '<button id="rc-cancel" style="' + RESET_BTN + ';border:1px solid rgba(0,0,0,.18);background:#fff;color:#1d1d1f">Cancel</button>'
      + '<button id="rc-go" style="' + RESET_BTN + ';border:none;background:#d70015;color:#fff">Reset</button>'
      + '</div>';

    var elScope = sheet.querySelector('#rc-scope');
    var elTopics = sheet.querySelector('#rc-topics');
    var elOpts = sheet.querySelector('#rc-opts');
    var elCounts = sheet.querySelector('#rc-counts');
    var elGo = sheet.querySelector('#rc-go');
    sheet.querySelector('#rc-cancel').onclick = close;

    function pill(label, on) {
      return 'height:34px;padding:0 14px;border-radius:980px;font-family:inherit;font-size:13.5px;'
        + 'letter-spacing:-.15px;cursor:pointer;border:1px solid '
        + (on ? '#0071e3' : 'rgba(0,0,0,.16)') + ';background:' + (on ? '#0071e3' : '#fff')
        + ';color:' + (on ? '#fff' : '#1d1d1f');
    }
    function drawScope() {
      elScope.innerHTML = '';
      [['all', 'Whole course'], ['some', 'Choose topics']].forEach(function (o) {
        var b = document.createElement('button');
        b.textContent = o[1];
        b.style.cssText = pill(o[1], scope === o[0]);
        b.onclick = function () {
          scope = o[0];
          elTopics.style.display = (scope === 'some') ? 'flex' : 'none';
          drawScope(); refresh();
        };
        elScope.appendChild(b);
      });
    }
    function drawTopics() {
      elTopics.innerHTML = '';
      topics.forEach(function (t) {
        var b = document.createElement('button');
        b.textContent = t;
        b.style.cssText = pill(t, !!picked[t]);
        b.onclick = function () { picked[t] = !picked[t]; drawTopics(); refresh(); };
        elTopics.appendChild(b);
      });
      if (!topics.length) {
        elTopics.innerHTML = '<span style="font-size:13px;color:rgba(0,0,0,.5)">No topics to choose from.</span>';
      }
    }
    function row(key, title, hint) {
      var b = document.createElement('button');
      b.style.cssText = 'display:flex;align-items:center;gap:11px;width:100%;text-align:left;'
        + 'border:none;background:none;border-radius:9px;padding:9px 10px;cursor:pointer;font-family:inherit';
      var mark = document.createElement('span');
      var label = document.createElement('span');
      label.style.cssText = 'flex:1';
      label.innerHTML = '<span style="display:block;font-size:14.5px;font-weight:500;letter-spacing:-.2px;color:#1d1d1f">'
        + esc(title) + '</span><span style="display:block;font-size:12.5px;letter-spacing:-.1px;color:rgba(0,0,0,.5);margin-top:1px">'
        + esc(hint) + '</span>';
      var paint = function () {
        mark.textContent = want[key] ? '✓' : '';
        mark.style.cssText = 'width:21px;height:21px;border-radius:6px;flex:none;display:flex;'
          + 'align-items:center;justify-content:center;font-size:12px;color:#fff;border:1.5px solid '
          + (want[key] ? '#0071e3' : 'rgba(0,0,0,.22)') + ';background:' + (want[key] ? '#0071e3' : '#fff');
      };
      paint();
      b.onclick = function () { want[key] = !want[key]; paint(); refresh(); };
      b.appendChild(mark); b.appendChild(label);
      return b;
    }
    elOpts.appendChild(row('prog', 'Question progress', 'Your answers, finished sets and unfinished sessions'));
    elOpts.appendChild(row('tests', 'Tests you made', 'Frees their questions back into Unused'));
    elOpts.appendChild(row('saved', 'Saved & flagged questions', 'Removes bookmarks, flags and your notes'));
    elOpts.appendChild(row('mistakes', 'What you got wrong', 'Kept by default. Clearing it empties the Incorrect pool and removes the “you got this wrong before” labels'));

    function chosen() {
      if (scope === 'all') return null;
      return topics.filter(function (t) { return picked[t]; });
    }
    function refresh() {
      var list = chosen();
      var none = (scope === 'some' && (!list || !list.length))
        || (!want.prog && !want.tests && !want.saved && !want.mistakes);
      elGo.disabled = none;
      elGo.style.opacity = none ? '.45' : '1';
      elGo.style.cursor = none ? 'default' : 'pointer';
      if (scope === 'some' && (!list || !list.length)) { elCounts.textContent = 'Pick at least one topic.'; return; }
      elCounts.textContent = 'Counting…';
      rpc('reset_preview', { p_subject_id: subjectId, p_topics: list }).then(function (p) {
        if (!p) return;
        var bits = [];
        if (want.prog) {
          bits.push(p.answers + (p.answers === 1 ? ' answer' : ' answers'));
          if (p.sets) bits.push(p.sets + (p.sets === 1 ? ' finished set' : ' finished sets'));
          if (p.sessions) bits.push(p.sessions + (p.sessions === 1 ? ' unfinished session' : ' unfinished sessions'));
        }
        if (want.tests && p.blocks) bits.push(p.blocks + (p.blocks === 1 ? ' test' : ' tests'));
        if (want.saved && p.saved) bits.push(p.saved + ' saved');
        if (want.mistakes && p.mistakes) bits.push(p.mistakes + ' remembered mistake' + (p.mistakes === 1 ? '' : 's'));
        var where = p.wholeCourse ? 'this whole course'
          : (list.length + (list.length === 1 ? ' topic' : ' topics'));
        elCounts.textContent = bits.length
          ? ('This clears ' + bits.join(', ') + ' across ' + where + '.')
          : 'Nothing selected would be cleared.';
        // the honest footnote for decision 2 — say it rather than let them find out
        if (p.blocksSkipped) {
          elCounts.textContent += ' ' + p.blocksSkipped
            + (p.blocksSkipped === 1 ? ' test also covers' : ' tests also cover')
            + ' topics you are keeping, so ' + (p.blocksSkipped === 1 ? 'it stays' : 'they stay')
            + ' and their questions stay used.';
        }
      }).catch(function () { elCounts.textContent = 'Could not count what this would clear.'; });
    }

    drawScope(); drawTopics(); refresh();

    // Called from the rail the page has no topic list to hand over, so fetch
    // it rather than offering a whole-course reset as the only option.
    if (!topics.length && window.RecallAuth && RecallAuth.isSignedIn()) {
      RecallAuth.authedFetch('/rest/v1/topic_stats?subject_id=eq.' + encodeURIComponent(subjectId)
        + '&select=topic&order=topic')
        .then(function (r) { return r.json(); })
        .then(function (rows) {
          if (!back.parentNode) return;          // the sheet was closed meanwhile
          topics = (Array.isArray(rows) ? rows : []).map(function (x) { return x.topic; }).filter(Boolean);
          drawTopics();
        }).catch(function () {});
    }

    elGo.onclick = function () {
      if (elGo.disabled) return;
      elGo.disabled = true; elGo.textContent = 'Resetting…';
      var list = chosen();
      rpc('reset_progress', {
        p_subject_id: subjectId, p_topics: list,
        p_include_tests: !!want.tests, p_include_saved: !!want.saved,
        p_include_mistakes: !!want.mistakes
      }).then(function (out) {
        close();
        var saved = sweepLocal(subject, list, (out && out.blockIds) || []);
        if (window.RecallProgress) RecallProgress.changed();
        resetToast('Progress reset.', out && out.token, saved);
      }).catch(function () {
        elGo.disabled = false; elGo.textContent = 'Reset';
        elCounts.textContent = 'That did not go through. Nothing was cleared.';
      });
    };

    document.body.appendChild(back);
  }

  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c];
    });
  }

  function dueCounts() {
    var A = window.RecallAuth;
    if (!A || !A.isSignedIn()) return Promise.resolve([]);
    return A.authedFetch('/rest/v1/rpc/due_review_counts', { method: 'POST', body: '{}' })
      .then(function (r) { return r.json(); })
      .then(function (rows) { return Array.isArray(rows) ? rows : []; })
      .catch(function () { return []; });
  }

  // ---- back ----------------------------------------------------------------
  // "Back" should mean the page you came from. Every back affordance used to be
  // a hardcoded link to Dashboard, so a student who reached the runner from
  // Performance was sent somewhere they had never been.
  //
  // history.back() alone is not enough: arriving by a fresh tab, a bookmark, or
  // a redirect leaves nothing to go back to, and the button does nothing at all.
  // So: trust the referrer when it is a page of ours, fall back to history, and
  // only then to Dashboard.
  function back(fallback) {
    var here = location.pathname.split('/').pop();
    var ref = '';
    try { ref = document.referrer || ''; } catch (e) {}
    if (ref && ref.indexOf(location.origin) === 0) {
      var page = ref.split('?')[0].split('#')[0].split('/').pop();
      if (page && page !== here && /\.dc\.html$/i.test(page)) { go(page); return; }
    }
    if (history.length > 1) { history.back(); return; }
    go(fallback || 'Dashboard.dc.html');
  }

  // What the back button should be labelled, when we know where it goes.
  function backLabel(fallback) {
    var ref = '';
    try { ref = document.referrer || ''; } catch (e) {}
    if (ref && ref.indexOf(location.origin) === 0) {
      var page = decodeURIComponent(ref.split('?')[0].split('#')[0].split('/').pop() || '');
      var here = location.pathname.split('/').pop();
      if (page && page !== here && /\.dc\.html$/i.test(page)) {
        return page.replace(/\.dc\.html$/i, '');
      }
    }
    return (fallback || 'Dashboard.dc.html').replace(/\.dc\.html$/i, '');
  }

  window.RecallNav = {
    build: build, load: load,
    go: go, goPractise: goPractise, goSubject: goSubject, goResume: goResume, launchQuestionBank: launchQuestionBank,
    goDue: goDue, dueCounts: dueCounts,
    back: back, backLabel: backLabel,
    cached: function () { return (window.RecallCache && RecallCache.get('nav')) || null; }
  };

  // ---- what a block is called ---------------------------------------------
  // One line, in one place, because the same block was being named three
  // different ways: Practice's list, Practice's resume card and the runner each
  // built their own string, and blocks written before the `title` column
  // existed fell through to "2-question tutor test", which says nothing about
  // what is in it.
  //
  //   <count> <what> · <where> · <how>
  //   "2 incorrect · Cardiology · tutor"
  //   "92 questions · Cardiology · practice"
  //   "12 flagged · 3 topics · exam"
  //
  // What it is comes first because that is what a student is scanning for; the
  // date is not in here at all — it belongs next to the status chip, not in the
  // name.
  function blockName(row) {
    row = row || {};
    var count = row.question_count || (Array.isArray(row.pool) ? row.pool.length : 0) || 0;
    var topics = Array.isArray(row.topics) ? row.topics.filter(Boolean) : [];
    var mode = row.mode || 'tutor';

    // `title` holds what the questions ARE. Older rows stored it as
    // "Incorrect · Cardiology", so take the first segment and let `topics`
    // supply the where — otherwise the topic would be printed twice.
    var what = '';
    if (row.title) what = String(row.title).split('·')[0].trim().toLowerCase();
    else if (mode === 'review') what = 'due';
    if (what === 'topic') what = '';

    // A topic block is named by its topic, so "what" would be redundant there.
    var where;
    if (mode === 'topic') where = topics[0] || row.subject || '';
    else if (topics.length === 1) where = topics[0];
    else if (topics.length === 2) where = topics[0] + ' & ' + topics[1];
    else if (topics.length > 2) where = topics.length + ' topics';
    else where = row.subject || '';

    var how = mode === 'topic' ? 'practice' : mode === 'exam' ? 'exam'
            : mode === 'review' ? 'review' : 'tutor';

    var head = count + ' ' + (what || (count === 1 ? 'question' : 'questions'));
    return [head, where, how].filter(Boolean).join(' · ');
  }

  // ---- WHAT A COURSE LOOKS LIKE -------------------------------------------
  // A course belongs to exactly one university (0031), and that university has
  // a logo the Admin Console already uploads. It was drawn in precisely one
  // place — the Browse picker — while everything UNDER the university fell back
  // to a two-letter chip from a hardcoded table that Practice and Saved each
  // kept their own drifting copy of, keyed by course names that no longer
  // exist. So a real course got the first two letters of its name on a flat
  // blue tile: "IN" for Introductory Course 4th year.
  //
  // The logo is the mark for everything under the university. One resolver, so
  // the pages cannot drift again — the same reason RecallBlock.name exists.
  var UNIS = {};        // university id -> { name, logoUrl }
  var SUBJ_UNI = {};    // course id     -> university id
  var unisPromise = null;

  // Cached for the page's lifetime: a handful of rows that change only when an
  // admin uploads a logo, read by three pages that would otherwise each fetch
  // them. The course -> university map comes too, so a page holding nothing but
  // a subject_id (Saved) does not have to wire its own join to ask.
  function loadBrands() {
    if (unisPromise) return unisPromise;
    if (!(window.RecallAuth && RecallAuth.authedFetch)) return Promise.resolve(UNIS);
    unisPromise = Promise.all([
      RecallAuth.authedFetch('/rest/v1/universities?select=id,name,logo_url').then(function (r) { return r.json(); }),
      RecallAuth.authedFetch('/rest/v1/subject_stats?select=subject_id,university_id').then(function (r) { return r.json(); })
    ]).then(function (res) {
      (Array.isArray(res[0]) ? res[0] : []).forEach(function (u) {
        if (u && u.id) UNIS[u.id] = { name: u.name || '', logoUrl: u.logo_url || '' };
      });
      (Array.isArray(res[1]) ? res[1] : []).forEach(function (x) {
        if (x && x.subject_id) SUBJ_UNI[x.subject_id] = x.university_id || null;
      });
      return UNIS;
    })['catch'](function () { return UNIS; });
    return unisPromise;
  }

  // Initials of the first two WORDS, not the first two letters. "Introductory
  // Course 4th year" is IC, not IN; "Internal Medicine" is IM. Only ever seen
  // when a university has not uploaded a logo yet.
  function initials(name) {
    var words = String(name || '').split(/\s+/).filter(Boolean);
    if (!words.length) return '?';
    var out = words[0].charAt(0);
    if (words.length > 1) out += words[1].charAt(0);
    return out.toUpperCase();
  }

  // `sub` needs a name, plus either universityId or the course's own id — pages
  // hold one or the other and neither should have to go looking for the other.
  // A missing logo falls back to initials rather than rendering a broken image,
  // which is what a bare <img src=""> would do for a university nobody has got
  // round to yet.
  function brandFor(sub) {
    var uid = (sub && sub.universityId) || (sub && sub.id && SUBJ_UNI[sub.id]) || null;
    var uni = (uid && UNIS[uid]) || null;
    var logo = uni ? uni.logoUrl : '';
    return {
      logoUrl: logo || '',
      hasLogo: !!logo,
      noLogo: !logo,
      uniName: uni ? uni.name : '',
      tag: initials(sub && sub.name),
      hue: '#0071e3'
    };
  }

  // A logo is a wordmark of unknown aspect: contain it on a neutral tile so it
  // stays legible and the page rhythm does not change. cover would crop it.
  function brandTile(px, radius) {
    return {
      flex: 'none', width: px + 'px', height: px + 'px', borderRadius: (radius || 12) + 'px',
      objectFit: 'contain', background: '#fff', border: '1px solid rgba(0,0,0,.08)', padding: '4px'
    };
  }

  window.RecallBrand = { load: loadBrands, forSubject: brandFor, tile: brandTile };


  // The one reset. Practice, Create Test and the rail all call this; nobody
  // deletes progress on their own any more.
  window.RecallReset = { open: openReset };
  window.RecallBlock = { name: blockName };

  // The same toast, for any page that needs to say a write failed. Passing no
  // token means no Undo button — it just shows the message and goes.
  window.RecallToast = { show: function (msg) { resetToast(msg, null, null); } };
})();
