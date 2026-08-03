// Does the Saved reader render an ECG as a picture, or as the word "[Figure]"?
//
// Run:  cscript //nologo //E:JScript tools/test-saved-blocks.js
//
// The block classifier is lifted OUT OF Saved.dc.html at run time rather than
// copied here — a copy would keep passing after the page changed, which is the
// one thing a regression test must not do. JScript is ES3, so const/let and
// arrow functions are rewritten on the way in.
var fso = new ActiveXObject('Scripting.FileSystemObject');
var here = fso.GetParentFolderName(WScript.ScriptFullName);
var root = fso.GetParentFolderName(here);

// The pages are UTF-8; FileSystemObject only knows ASCII and UTF-16, and reading
// one as the other turns the whole file into mojibake and every indexOf into -1.
function read(p) {
  var st = new ActiveXObject('ADODB.Stream');
  st.Type = 2;
  st.Charset = 'utf-8';
  st.Open();
  st.LoadFromFile(p);
  var s = st.ReadText();
  st.Close();
  return s;
}

// ---- pull the two functions out of the page ------------------------------
var page = read(root + '\\Saved.dc.html');

function slice(marker, endMarker) {
  var a = page.indexOf(marker);
  if (a < 0) throw new Error('not found in Saved.dc.html: ' + marker);
  var b = page.indexOf(endMarker, a);
  if (b < 0) throw new Error('end not found for: ' + marker);
  return page.substring(a, b);
}

var srcText = slice('const textBlock =', '    // A figure inside a table cell');
var srcCell = slice('const cellParts =', '    const view =');
var srcView = slice('const view =', '\n\n    const busy');

// ---- ES6 -> ES3 ----------------------------------------------------------
// A naive regex pass is not enough: an expression-bodied arrow
// (`x => foo(x).bar()`) needs a closing brace inserted at the END of the
// expression, and only a depth counter knows where that is. Getting this wrong
// produces a syntax error inside new Function() with a line number pointing at
// the harness, which is a miserable thing to debug.
function arrows(s) {
  var OPEN = '([{', CLOSE = ')]}';
  for (var guard = 0; guard < 200; guard++) {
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
      s = s.substring(0, pStart) + 'function ' + params + ' ' + s.substring(j);
      continue;
    }
    // expression body: run to the first comma or closer at depth 0
    var depth = 0, k = j, str = null;
    for (; k < s.length; k++) {
      var c = s.charAt(k);
      if (str) { if (c === '\\') k++; else if (c === str) str = null; continue; }
      if (c === '"' || c === "'") { str = c; continue; }
      if (OPEN.indexOf(c) >= 0) depth++;
      else if (CLOSE.indexOf(c) >= 0) { if (!depth) break; depth--; }
      else if ((c === ',' || c === ';') && !depth) break;
    }
    s = s.substring(0, pStart) + 'function ' + params + ' { return '
        + s.substring(j, k) + ' }' + s.substring(k);
  }
  return s.replace(//g, '');
}

function es3(s) {
  return arrows(s.replace(/\bconst\b/g, 'var').replace(/\blet\b/g, 'var'))
    // ES6 shorthand: `{ parts }` is a syntax error in ES3, not a typo
    .replace(/\{\s*([A-Za-z_$][A-Za-z0-9_$]*)\s*\}/g, '{ $1: $1 }');
}

// ES3 has none of these, and their absence shows up as "object doesn't support
// this property or method" from inside the code under test.
var SHIMS = ''
  + 'if(!Array.isArray)Array.isArray=function(o){return Object.prototype.toString.call(o)==="[object Array]"};'
  + 'if(!Array.prototype.map)Array.prototype.map=function(f){var o=[],i;for(i=0;i<this.length;i++)o.push(f(this[i],i,this));return o};'
  + 'if(!Array.prototype.filter)Array.prototype.filter=function(f){var o=[],i;for(i=0;i<this.length;i++)if(f(this[i],i,this))o.push(this[i]);return o};'
  + 'if(!String.prototype.trim)String.prototype.trim=function(){return this.replace(/^\\s+|\\s+$/g,"")};';

// The two are mutually dependent and reference `this`, so they are evaluated
// inside an object that provides the same helpers the page does.
var host = {
  plain: function (t) { return String(t == null ? '' : t).replace(/\*\*/g, '').replace(/==/g, ''); },
  runs: function (t) { return [{ text: String(t), style: '' }]; },
  figurePart: function (src, caption) {
    var cap = caption || '';
    return {
      isImg: true, isText: false, src: src || '', alt: this.plain(cap),
      caption: this.plain(cap), hasCaption: !!cap.replace(/^\s+|\s+$/g, ''),
      onOpen: function () {}
    };
  }
};

// `es3` leaves the arrow bodies as functions, which rebinds `this`; capture it
// the way the page's own arrow functions do.
var body = SHIMS + 'var self = this;\n'
  + es3(srcText + '\n' + srcCell + '\n' + srcView).replace(/\bthis\./g, 'self.')
  + '\nreturn { cellParts: cellParts, view: view };';
if (WScript.Arguments.length && WScript.Arguments(0) === '--dump') {
  WScript.Echo(body); WScript.Quit(0);
}
var api = (new Function(body)).call(host);

// ---- cases ---------------------------------------------------------------
var pass = 0, fail = 0;
function ok(name, cond, got) {
  if (cond) { pass++; WScript.Echo('  ok   ' + name); }
  else { fail++; WScript.Echo('  FAIL ' + name + (got === undefined ? '' : '  got: ' + got)); }
}

// 1. an image block is an image, not a word
var r = api.view([{ type: 'image', src: 'ecg.png', caption: 'Lead II' }]);
ok('image block renders as an image', r.length === 1 && r[0].isImg === true && r[0].src === 'ecg.png');
ok('image block is not text', r[0].isText === false && r[0].isTable === false);
ok('image caption survives', r[0].caption === 'Lead II' && r[0].hasCaption === true);

// 2. the old behaviour is really gone
var flat = '';
for (var i = 0; i < r.length; i++) flat += (r[i].text || '');
ok('no "[Figure]" anywhere in the output', flat.indexOf('[Figure]') < 0, flat);

// 3. a table block is a table with real rows
r = api.view([{ type: 'table', title: 'Murmurs', headers: ['Lesion', 'Sound'],
                rows: [['AS', 'ejection systolic'], ['MR', 'pansystolic']] }]);
ok('table block renders as a table', r.length === 1 && r[0].isTable === true);
ok('table keeps its headers', r[0].headers.length === 2 && r[0].headers[1].text === 'Sound');
ok('table keeps its rows', r[0].rows.length === 2 && r[0].rows[1].cells.length === 2);
ok('table title is shown', r[0].hasTitle === true && r[0].title === 'Murmurs');

// 4. a figure INSIDE a cell stays in its own row — the legend-table case
var cell = api.cellParts('**Apex beat**![tapping](apex.png)');
ok('cell splits into label + figure', cell.parts.length === 2);
ok('cell label is text', cell.parts[0].isText === true);
ok('cell figure keeps its src', cell.parts[1].isImg === true && cell.parts[1].src === 'apex.png');

// two figures and two labels in one cell: neither figure is dropped
cell = api.cellParts('**A**![](a.png) **B**![](b.png)');
var imgs = 0;
for (i = 0; i < cell.parts.length; i++) if (cell.parts[i].isImg) imgs++;
ok('both figures in a two-step cell survive', imgs === 2, imgs);

// 5. empty and text blocks
r = api.view([{ type: 'text', value: 'Aortic stenosis.' }, { type: 'text', value: '   ' }]);
ok('blank text blocks are dropped', r.length === 1 && r[0].isText === true);
r = api.view([{ type: 'table', rows: [] }, { type: 'image' }, null]);
ok('a table with no rows and an image with no src are dropped', r.length === 0, r.length);

WScript.Echo('');
WScript.Echo(pass + ' passed, ' + fail + ' failed');
WScript.Quit(fail ? 1 : 0);
