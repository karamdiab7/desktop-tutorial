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
    '@media (prefers-reduced-motion: reduce){',
    '  @view-transition{navigation:none}',
    '  *,*::before,*::after{animation-duration:.01ms !important;animation-iteration-count:1 !important;transition-duration:.01ms !important;scroll-behavior:auto !important}',
    '}'
  ].join('\n');
  document.head.appendChild(st);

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
