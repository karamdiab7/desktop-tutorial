// Shared plumbing for the JScript harnesses.
//
// Loaded, not imported — JScript has no modules:
//     eval(new ActiveXObject('Scripting.FileSystemObject') …)   see any test-*.js
//
// Everything here exists to support one rule: a harness lifts the function it
// tests OUT OF the page at run time. A copied-in copy keeps passing after the
// page changes, which is the single thing a regression test must never do.

var H = {};

// The pages are UTF-8. FileSystemObject only knows ASCII and UTF-16, and reading
// one as the other turns the file into mojibake and every indexOf into -1.
H.read = function (path) {
  var st = new ActiveXObject('ADODB.Stream');
  st.Type = 2;
  st.Charset = 'utf-8';
  st.Open();
  st.LoadFromFile(path);
  var s = st.ReadText();
  st.Close();
  return s;
};

// Cut source between two markers, loudly rather than silently returning ''.
H.slicer = function (text, label) {
  return function (from, to) {
    var a = text.indexOf(from);
    if (a < 0) throw new Error('not found in ' + label + ': ' + from);
    var b = text.indexOf(to, a);
    if (b < 0) throw new Error('end marker not found in ' + label + ' for: ' + from);
    return text.substring(a, b);
  };
};

// ---- ES6 -> ES3 ----------------------------------------------------------
// A naive regex pass is not enough: an expression-bodied arrow
// (`x => foo(x).bar()`) needs a closing brace inserted at the END of the
// expression, and only a depth counter knows where that is. Getting it wrong
// produces a syntax error inside new Function() whose reported line number
// points at the harness, which is a miserable thing to debug.
function arrows(s) {
  var OPEN = '([{', CLOSE = ')]}';
  for (var guard = 0; guard < 400; guard++) {
    var at = s.indexOf('=>');
    if (at < 0) break;
    // params: either (a, b) or a bare identifier, immediately left of =>
    var i = at - 1;
    while (i >= 0 && /\s/.test(s.charAt(i))) i--;
    var pStart;
    if (s.charAt(i) === ')') {
      var d = 0;
      for (pStart = i; pStart >= 0; pStart--) {
        if (s.charAt(pStart) === ')') d++;
        else if (s.charAt(pStart) === '(') { d--; if (!d) break; }
      }
    } else {
      pStart = i;
      while (pStart >= 0 && /[A-Za-z0-9_$]/.test(s.charAt(pStart))) pStart--;
      pStart++;
    }
    var params = s.substring(pStart, i + 1);
    if (params.charAt(0) !== '(') params = '(' + params + ')';

    var j = at + 2;
    while (j < s.length && /\s/.test(s.charAt(j))) j++;
    if (s.charAt(j) === '{') {                 // block body: leave it alone
      s = s.substring(0, pStart) + 'function ' + params + ' ' + s.substring(j);
      continue;
    }
    // expression body: run to the first comma, semicolon or closer at depth 0
    var depth = 0, k = j, str = null;
    for (; k < s.length; k++) {
      var c = s.charAt(k);
      if (str) { if (c === '\\') k++; else if (c === str) str = null; continue; }
      if (c === '"' || c === "'") { str = c; continue; }
      if (OPEN.indexOf(c) >= 0) depth++;
      else if (CLOSE.indexOf(c) >= 0) { if (!depth) break; depth--; }
      else if ((c === ',' || c === ';') && !depth) break;
    }
    s = s.substring(0, pStart) + 'function ' + params + ' { return '
        + s.substring(j, k) + ' }' + s.substring(k);
  }
  return s;
}

H.es3 = function (s) {
  return arrows(s.replace(/\bconst\b/g, 'var').replace(/\blet\b/g, 'var'))
    // ES6 shorthand: `{ parts }` is a syntax error in ES3, not a typo
    .replace(/\{\s*([A-Za-z_$][A-Za-z0-9_$]*)\s*\}/g, '{ $1: $1 }')
    // `delete` and `catch` are reserved words, so ES3 rejects them as property
    // names even though every modern API uses them — searchParams.delete(),
    // promise.catch(). Bracket notation is legal and means the same thing.
    .replace(/\.delete\(/g, "['delete'](")
    .replace(/\.catch\(/g, "['catch'](");
};

// ES3 has none of these, and their absence surfaces as "object doesn't support
// this property or method" thrown from inside the code under test.
H.SHIMS = ''
  + 'if(!Array.isArray)Array.isArray=function(o){return Object.prototype.toString.call(o)==="[object Array]"};'
  + 'if(!Array.prototype.map)Array.prototype.map=function(f){var o=[],i;for(i=0;i<this.length;i++)o.push(f(this[i],i,this));return o};'
  + 'if(!Array.prototype.filter)Array.prototype.filter=function(f){var o=[],i;for(i=0;i<this.length;i++)if(f(this[i],i,this))o.push(this[i]);return o};'
  + 'if(!Array.prototype.forEach)Array.prototype.forEach=function(f){var i;for(i=0;i<this.length;i++)f(this[i],i,this)};'
  + 'if(!Array.prototype.indexOf)Array.prototype.indexOf=function(v){var i;for(i=0;i<this.length;i++)if(this[i]===v)return i;return -1};'
  + 'if(!Array.prototype.findIndex)Array.prototype.findIndex=function(f){var i;for(i=0;i<this.length;i++)if(f(this[i],i,this))return i;return -1};'
  + 'if(!Object.keys)Object.keys=function(o){var k=[],n;for(n in o)if(Object.prototype.hasOwnProperty.call(o,n))k.push(n);return k};'
  + 'if(!String.prototype.trim)String.prototype.trim=function(){return this.replace(/^\\s+|\\s+$/g,"")};';

// ---- reporting -----------------------------------------------------------
H.pass = 0;
H.fail = 0;
H.ok = function (name, cond, got) {
  if (cond) { H.pass++; WScript.Echo('  ok   ' + name); }
  else { H.fail++; WScript.Echo('  FAIL ' + name + (got === undefined ? '' : '  got: ' + got)); }
};
H.done = function () {
  WScript.Echo('');
  WScript.Echo(H.pass + ' passed, ' + H.fail + ' failed');
  WScript.Quit(H.fail ? 1 : 0);
};
