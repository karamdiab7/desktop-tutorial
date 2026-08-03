// Does the Saved reader render an ECG as a picture, or as the word "[Figure]"?
//
// Run:  cscript //nologo //E:JScript tools/test-saved-blocks.js
//
// The block classifier is lifted OUT OF Saved.dc.html at run time rather than
// copied here — a copy would keep passing after the page changed, which is the
// one thing a regression test must not do.
var fso = new ActiveXObject('Scripting.FileSystemObject');
var here = fso.GetParentFolderName(WScript.ScriptFullName);
var root = fso.GetParentFolderName(here);
eval(fso.OpenTextFile(here + '/es3-harness.js', 1).ReadAll());

var page = H.read(root + '/Saved.dc.html');
var slice = H.slicer(page, 'Saved.dc.html');

var srcText = slice('const textBlock =', '    // A figure inside a table cell');
var srcCell = slice('const cellParts =', '    const view =');
var srcView = slice('const view =', 'const busy = s.readerLoading');

// The three are mutually dependent and reference `this`, so they are evaluated
// inside an object providing the same helpers the page does.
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

// es3 turns the arrow bodies into functions, which rebinds `this`; capture it
// the way the page's own arrow functions do.
var NL = String.fromCharCode(10);
var body = H.SHIMS + 'var self = this;' + NL
  + H.es3(srcText + NL + srcCell + NL + srcView).replace(/(^|[^A-Za-z0-9_$])this\./g, '$1self.')
  + NL + 'return { cellParts: cellParts, view: view };';
var api = (new Function(body)).call(host);

// ---- cases ---------------------------------------------------------------
var ok = H.ok;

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

H.done();
