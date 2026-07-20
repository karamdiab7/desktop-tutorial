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
  function cacheKey(key) {
    var uid = 'anon';
    try { uid = localStorage.getItem('sb-user-id') || 'anon'; } catch (e) {}
    return 'recall-cache:' + uid + ':' + key;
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
    clear: function () {
      try {
        for (var i = localStorage.length - 1; i >= 0; i--) {
          var k = localStorage.key(i);
          if (k && k.indexOf('recall-cache:') === 0) localStorage.removeItem(k);
        }
      } catch (e) {}
    }
  };
})();
