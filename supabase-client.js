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

  window.RecallAuth = {
    URL: URL, ANON: ANON,
    storeSession: storeSession, clearSession: clearSession,
    getValidToken: getValidToken, authedFetch: authedFetch, refresh: refresh,
    signUp: signUp, signInWithPassword: signInWithPassword,
    resetPasswordForEmail: resetPasswordForEmail, signOut: signOut,
    userId: function () { return get(K.uid); },
    isSignedIn: function () { return !!get(K.refresh); }
  };

  // Keep the session warm on any page that includes this script.
  if (get(K.refresh)) scheduleRefresh();
})();
