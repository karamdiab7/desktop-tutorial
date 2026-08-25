/* 777Uni — shared Supabase auth/session helper.
 * Loaded on every page (after support.js) so the login session stays alive:
 *  - proactively refreshes the access token ~2 min before it expires,
 *  - refreshes on-demand before any authed request and retries once on 401,
 *  - exposes window.RecallAuth for sign up / in / out, password reset, and
 *    authedFetch() for future data calls (M4+).
 * No secrets here: the anon/publishable key is meant to live in the browser;
 * all real protection is the RLS + SECURITY DEFINER functions on the server.
 */
(function () {
  var URL = 'https://ylvioepdnlzkmhnsvnxs.supabase.co';
  var ANON = 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InlsdmlvZXBkbmx6a21obnN2bnhzIiwicm9sZSI6ImFub24iLCJpYXQiOjE3ODM2MjA2OTIsImV4cCI6MjA5OTE5NjY5Mn0.q8Bc1Dd-oQvX5ksawYM8qv4cjXR-AWJyGq8ESuAEOUc';
  var K = { access: 'sb-access-token', refresh: 'sb-refresh-token', uid: 'sb-user-id', exp: 'sb-expires-at' };

  function get(k) { try { return localStorage.getItem(k); } catch (e) { return null; } }
  function set(k, v) { try { localStorage.setItem(k, v); } catch (e) {} }
  function del(k) { try { localStorage.removeItem(k); } catch (e) {} }

  function decodeExp(jwt) {
    try { var p = JSON.parse(atob(jwt.split('.')[1])); return p.exp ? p.exp * 1000 : 0; }
    catch (e) { return 0; }
  }

  function storeSession(d) {
    if (!d || !d.access_token) return;
    set(K.access, d.access_token);
    if (d.refresh_token) set(K.refresh, d.refresh_token);
    if (d.user && d.user.id) set(K.uid, d.user.id);
    var expMs = d.expires_at ? d.expires_at * 1000 : decodeExp(d.access_token);
    set(K.exp, String(expMs));
    scheduleRefresh();
  }

  function clearSession() {
    del(K.access); del(K.refresh); del(K.uid); del(K.exp);
    del('recall-signed-in'); del('recall-role'); del('recall-profile');
    // stale-while-revalidate page caches (shell.js) are per-user data — never
    // leave them behind for the next account on this device
    try {
      for (var i = localStorage.length - 1; i >= 0; i--) {
        var k = localStorage.key(i);
        if (k && k.indexOf('recall-cache:') === 0) localStorage.removeItem(k);
      }
    } catch (e) {}
    if (timer) { clearTimeout(timer); timer = null; }
  }

  var refreshing = null;
  function refresh() {
    var rt = get(K.refresh);
    if (!rt) return Promise.reject(new Error('no refresh token'));
    if (refreshing) return refreshing;
    refreshing = fetch(URL + '/auth/v1/token?grant_type=refresh_token', {
      method: 'POST', headers: { 'Content-Type': 'application/json', 'apikey': ANON },
      body: JSON.stringify({ refresh_token: rt })
    }).then(function (r) {
      return r.json().then(function (d) {
        if (!r.ok) throw new Error(d.error_description || d.msg || 'refresh failed');
        storeSession(d); return d.access_token;
      });
    }).catch(function (e) { clearSession(); throw e; })
      .then(function (t) { refreshing = null; return t; },
            function (e) { refreshing = null; throw e; });
    return refreshing;
  }

  function getValidToken() {
    var at = get(K.access), exp = parseInt(get(K.exp) || '0', 10);
    if (at && exp && Date.now() < exp - 60000) return Promise.resolve(at);
    if (get(K.refresh)) return refresh();
    return Promise.resolve(at);
  }

  var timer = null;
  function scheduleRefresh() {
    if (timer) clearTimeout(timer);
    var exp = parseInt(get(K.exp) || '0', 10);
    if (!exp || !get(K.refresh)) return;
    var delay = exp - Date.now() - 120000; // 2 min before expiry
    if (delay < 1000) delay = 1000;
    if (delay > 2147483000) delay = 2147483000;
    timer = setTimeout(function () { refresh().catch(function () {}); }, delay);
  }

  function fullUrl(path) { return path.indexOf('http') === 0 ? path : URL + path; }

  function authedFetch(path, opts) {
    opts = opts || {};
    return getValidToken().then(function (tok) {
      var headers = Object.assign({ 'Content-Type': 'application/json', 'apikey': ANON }, opts.headers || {});
      if (tok) headers['Authorization'] = 'Bearer ' + tok;
      return fetch(fullUrl(path), Object.assign({}, opts, { headers: headers })).then(function (res) {
        if (res.status === 401 && get(K.refresh)) {
          return refresh().then(function (tok2) {
            headers['Authorization'] = 'Bearer ' + tok2;
            return fetch(fullUrl(path), Object.assign({}, opts, { headers: headers }));
          });
        }
        return res;
      });
    });
  }

  function req(path, body) {
    return fetch(URL + path, {
      method: 'POST', headers: { 'Content-Type': 'application/json', 'apikey': ANON },
      body: JSON.stringify(body)
    }).then(function (r) {
      return r.json().then(function (d) {
        if (!r.ok) throw new Error(d.error_description || d.msg || d.message || 'Request failed');
        return d;
      });
    });
  }

  function signUp(email, password, meta) { return req('/auth/v1/signup', { email: email, password: password, data: meta || {} }); }
  function signInWithPassword(email, password) { return req('/auth/v1/token?grant_type=password', { email: email, password: password }); }
  function resetPasswordForEmail(email, redirectTo) {
    return req('/auth/v1/recover' + (redirectTo ? ('?redirect_to=' + encodeURIComponent(redirectTo)) : ''), { email: email });
  }
  function signOut() {
    var at = get(K.access);
    if (at) {
      fetch(URL + '/auth/v1/logout', {
        method: 'POST', headers: { 'Content-Type': 'application/json', 'apikey': ANON, 'Authorization': 'Bearer ' + at }
      }).catch(function () {});
    }
    clearSession();
  }

  // Upload a question figure to the public question-images bucket and return
  // its permanent public URL. Accepts a File/Blob or a data: URI string.
  // SHA-named keys (content-addressed) so re-uploads dedupe and URLs aren't
  // guessable. Storage RLS allows writes only for admins (migration 0019) —
  // never store base64 in the database; store the URL this returns.
  var IMG_BUCKET = 'question-images';
  var IMG_EXT = { 'image/png': '.png', 'image/jpeg': '.jpg', 'image/gif': '.gif', 'image/webp': '.webp', 'image/svg+xml': '.svg' };
  function dataUriToBlob(uri) {
    var m = /^data:([^;,]*)(;base64)?,([\s\S]*)$/.exec(uri);
    if (!m) return null;
    var type = m[1] || 'application/octet-stream';
    if (m[2]) {
      var bin = atob(m[3]), arr = new Uint8Array(bin.length);
      for (var i = 0; i < bin.length; i++) arr[i] = bin.charCodeAt(i);
      return new Blob([arr], { type: type });
    }
    return new Blob([decodeURIComponent(m[3])], { type: type });
  }
  function uploadImage(input, prefix) {
    var blob = (typeof input === 'string') ? dataUriToBlob(input) : input;
    if (!blob) return Promise.reject(new Error('Not an image I can upload.'));
    return blob.arrayBuffer().then(function (buf) {
      return crypto.subtle.digest('SHA-256', buf);
    }).then(function (digest) {
      var sha = Array.prototype.map.call(new Uint8Array(digest), function (b) { return ('0' + b.toString(16)).slice(-2); }).join('').slice(0, 16);
      var ext = IMG_EXT[blob.type] || '.png';
      var key = (prefix || 'admin') + '/' + sha + ext;
      return authedFetch('/storage/v1/object/' + IMG_BUCKET + '/' + key, {
        method: 'POST',
        headers: { 'Content-Type': blob.type || 'application/octet-stream', 'x-upsert': 'true' },
        body: blob
      }).then(function (res) {
        if (!res.ok) throw new Error('Image upload failed (' + res.status + ') — are you signed in as an admin?');
        return URL + '/storage/v1/object/public/' + IMG_BUCKET + '/' + key;
      });
    });
  }

  // WHO IS THIS, for display. Lives here rather than in shell.js because the
  // header needs it and the header does not load shell.js -- it loads this file
  // for the session, and the name travels with the session.
  //
  // There were three copies of this two-line initials calculation before this
  // existed (Account, Admin Console, and shell.js for subject branding) and a
  // FOURTH place that gave up and hard-coded the string 'AM' into the avatar on
  // every page: AppHeader. That is the bug this is here to make un-writable.
  function profileName() {
    try {
      var raw = localStorage.getItem('recall-profile');
      if (!raw) return '';
      var p = JSON.parse(raw);
      return (p && p.name) ? String(p.name) : '';
    } catch (e) { return ''; }
  }

  function initials(name) {
    var n = (name || '').trim();
    if (!n) return '';                  // '' not '?' -- the caller decides what
    return n.split(/\s+/).filter(Boolean).slice(0, 2)
            .map(function (w) { return w[0].toUpperCase(); }).join('') || '';
  }

  // Where to send someone who needs to sign in, remembering where they were.
  // Auth.dc.html validates this against its own allowlist -- never trust it as
  // a redirect target just because it came from here.
  function signInHref(fromPage) {
    var here = fromPage;
    if (here === undefined) {
      try { here = decodeURIComponent((location.pathname.split('/').pop() || '')); }
      catch (e) { here = ''; }
    }
    return here ? ('Auth.dc.html?next=' + encodeURIComponent(here)) : 'Auth.dc.html';
  }

  window.RecallAuth = {
    URL: URL, ANON: ANON,
    storeSession: storeSession, clearSession: clearSession,
    getValidToken: getValidToken, authedFetch: authedFetch, refresh: refresh,
    uploadImage: uploadImage,
    signUp: signUp, signInWithPassword: signInWithPassword,
    resetPasswordForEmail: resetPasswordForEmail, signOut: signOut,
    profileName: profileName, initials: initials, signInHref: signInHref,
    userId: function () { return get(K.uid); },
    isSignedIn: function () { return !!get(K.refresh); }
  };

  // Keep the session warm on any page that includes this script.
  if (get(K.refresh)) scheduleRefresh();
})();
