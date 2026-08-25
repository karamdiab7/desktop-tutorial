// Can ?next= on the sign-in page be pointed at somebody else's site?
//
// Run:  cscript //nologo //E:JScript tools/test-auth-next.js
//
// safeNext() is lifted OUT OF Auth.dc.html at run time rather than copied here.
// A copy of a security check is worse than no test: it keeps passing after the
// real one is weakened, which is exactly when you need to hear about it.
//
// The value arrives in the URL, so it is attacker-controlled. It is validated
// by SHAPE — a bare page filename in this directory — rather than by hunting
// for bad substrings. A string with no slash, backslash, colon, query or
// fragment cannot address another origin, because the browser resolves it
// relative to the current page. That property is what these cases pin down.
var fso = new ActiveXObject('Scripting.FileSystemObject');
var here = fso.GetParentFolderName(WScript.ScriptFullName);
var root = fso.GetParentFolderName(here);
eval(fso.OpenTextFile(here + '/es3-harness.js', 1).ReadAll());

var page = H.read(root + '/Auth.dc.html');
var slice = H.slicer(page, 'Auth.dc.html');

var src = slice('  safeNext() {', '  friendly(msg) {');

var NL = String.fromCharCode(10);

// safeNext reads window.location.search through URLSearchParams. Neither exists
// in cscript, so both are shimmed. ES3 has no method shorthand and no getters,
// so the method header is rewritten to a function declaration and the query is
// a plain property the returned wrapper assigns.
var shims = [
  'var window = { location: { search: "" } };',
  'function URLSearchParams(qs) {',
  '  this.get = function (k) {',
  '    var s = String(qs || "");',
  '    if (s.charAt(0) === "?") s = s.substring(1);',
  '    var parts = s.split("&");',
  '    for (var i = 0; i < parts.length; i++) {',
  '      var eq = parts[i].indexOf("=");',
  '      var name = eq < 0 ? parts[i] : parts[i].substring(0, eq);',
  '      if (name === k) return eq < 0 ? "" : parts[i].substring(eq + 1);',
  '    }',
  '    return null;',
  '  };',
  '}'
].join(NL);

var fn = src.replace('safeNext() {', 'function safeNext() {');

var body = H.SHIMS + NL + shims + NL + H.es3(fn) + NL
  + 'return function (q) { window.location.search = q; return safeNext(); };';

var safeNext = (new Function(body))();

function ok(name, cond, got) { H.ok(name, cond, got); }

// ---------- it must ACCEPT the ordinary case ----------
ok('a plain page is accepted', safeNext('?next=Performance.dc.html') === 'Performance.dc.html');
ok('the extensionless form Pages serves is accepted', safeNext('?next=Performance.dc') === 'Performance.dc');
ok('a space in the filename is accepted', safeNext('?next=Create%20Test.dc.html') === 'Create Test.dc.html');
ok('no next at all yields nothing', safeNext('') === '');
ok('an empty next yields nothing', safeNext('?next=') === '');
ok('another param is ignored', safeNext('?mode=signup&next=Saved.dc.html') === 'Saved.dc.html');

// ---------- it must REFUSE anything that could leave the origin ----------
ok('absolute http is refused', safeNext('?next=http://evil.com') === '');
ok('protocol-relative is refused', safeNext('?next=//evil.com') === '');
ok('javascript: is refused', safeNext('?next=javascript:alert(1)') === '');
ok('data: is refused', safeNext('?next=data:text/html,<script>') === '');

// The one that a hand-written check usually misses. Browsers normalise
// backslashes to forward slashes in URLs, so \\evil.com is //evil.com.
ok('backslash-relative is refused', safeNext('?next=\\\\evil.com') === '');
ok('encoded backslash is refused', safeNext('?next=%5C%5Cevil.com') === '');
ok('mixed slash is refused', safeNext('?next=/\\evil.com') === '');

// Encoding must not be a way past the shape check: it decodes FIRST, then tests.
ok('encoded slash is refused', safeNext('?next=%2F%2Fevil.com') === '');
ok('encoded colon is refused', safeNext('?next=http%3A%2F%2Fevil.com') === '');
ok('double-encoded slash is refused', safeNext('?next=%252F%252Fevil.com') === '');

ok('path traversal is refused', safeNext('?next=../../etc/passwd') === '');
ok('a subdirectory is refused', safeNext('?next=sub/Page.dc.html') === '');
ok('a smuggled query is refused', safeNext('?next=Home.dc.html%3Fx%3D1') === '');
ok('a fragment is refused', safeNext('?next=Home.dc.html%23x') === '');
ok('a non-page file is refused', safeNext('?next=supabase-client.js') === '');
ok('a bare word is refused', safeNext('?next=Dashboard') === '');
ok('malformed encoding is refused', safeNext('?next=%E0%A4%A') === '');
ok('an over-long value is refused', safeNext('?next=' + (new Array(200).join('a')) + '.dc.html') === '');

// Bouncing back to the sign-in page would loop a student who just signed in.
ok('Auth itself is refused', safeNext('?next=Auth.dc.html') === '');
ok('Auth extensionless is refused', safeNext('?next=Auth.dc') === '');

H.done();
