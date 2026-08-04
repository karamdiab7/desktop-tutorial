// Does a block that comes back in a different order still remember your answers?
//
// Run:  cscript //nologo //E:JScript tools/test-snapshot-keys.js
//
// The three translators are lifted out of Question Bank.dc.html at run time.
// This is the piece that can silently lose a student's work: the runner keys
// everything by array position in memory, the block does not always come back
// in the same order, and the old code threw the whole snapshot away rather than
// risk attaching answers to the wrong questions.
var fso = new ActiveXObject('Scripting.FileSystemObject');
var here = fso.GetParentFolderName(WScript.ScriptFullName);
var root = fso.GetParentFolderName(here);
eval(fso.OpenTextFile(here + '/es3-harness.js', 1).ReadAll());

var page = H.read(root + '/Question Bank.dc.html');
var slice = H.slicer(page, 'Question Bank.dc.html');
var src = slice('static toQid(map, qids) {', '  buildSnapshot() {');

// `static x(...)` is class syntax; ES3 wants plain functions, and the statics
// call each other through `this`, which is the class.
// The statics call each other through `this`, which for a static IS the class;
// rewrite only THAT source, never the shims, whose own bodies rely on `this`.
var converted = H.es3(src)
  .replace(/static\s+/g, 'function ')
  .replace(/(^|[^A-Za-z0-9_$])this\./g, '$1self.');
var K = new Function(H.SHIMS
  + 'var self = {};'
  + converted
  + 'self.toQid = toQid; self.toIdx = toIdx; self.upgradeSnapshot = upgradeSnapshot;'
  + 'return self;')();
var ok = H.ok;

function keys(o) { var k = []; for (var n in o) if (o.hasOwnProperty(n)) k.push(n); return k; }

var QIDS = ['a', 'b', 'c'];

// ---- positions -> ids ------------------------------------------------------
var byQid = K.toQid({ 0: 'A', 2: 'C' }, QIDS);
ok('index 0 becomes the first question id', byQid.a === 'A');
ok('index 2 becomes the third', byQid.c === 'C');
ok('an untouched index contributes nothing', keys(byQid).length === 2);

// ---- ids -> positions, in a DIFFERENT order --------------------------------
var SHUFFLED = ['c', 'a', 'b'];
var byIdx = K.toIdx({ a: 'A', c: 'C' }, SHUFFLED);
ok('the answer to "a" follows it to its new position 1', byIdx[1] === 'A', byIdx[1]);
ok('the answer to "c" follows it to position 0', byIdx[0] === 'C', byIdx[0]);
ok('nothing lands on the question that was never answered', byIdx[2] === undefined);

// the whole point: a round trip through a reshuffle keeps every answer attached
var roundTrip = K.toIdx(K.toQid({ 0: 'A', 1: 'B', 2: 'C' }, QIDS), SHUFFLED);
ok('round trip through a reshuffle: a keeps A', roundTrip[SHUFFLED.indexOf('a')] === 'A');
ok('round trip through a reshuffle: b keeps B', roundTrip[SHUFFLED.indexOf('b')] === 'B');
ok('round trip through a reshuffle: c keeps C', roundTrip[SHUFFLED.indexOf('c')] === 'C');

// ---- a question that left the block ----------------------------------------
var shrunk = K.toIdx({ a: 'A', b: 'B', gone: 'X' }, ['a', 'b']);
ok('a qid no longer in the block is dropped', keys(shrunk).length === 2);
ok('  and the survivors are untouched', shrunk[0] === 'A' && shrunk[1] === 'B');

// ---- a v3 snapshot must not be thrown away ---------------------------------
var v3 = { v: 3, qids: ['a', 'b', 'c'], idx: 2,
           answers: { 0: 'A', 2: 'C' }, submittedMap: { 0: true, 2: true },
           submittedInfo: { 2: { correct: true } }, flags: {}, times: { 0: 11 } };
var up = K.upgradeSnapshot(v3);
ok('a v3 snapshot upgrades to v4', up.v === 4);
ok('  answers are re-keyed by id', up.answers.a === 'A' && up.answers.c === 'C');
ok('  submittedMap is re-keyed', up.submittedMap.a === true && up.submittedMap.c === true);
ok('  submittedInfo is re-keyed', up.submittedInfo.c.correct === true);
ok('  times are re-keyed', up.times.a === 11);
ok('  where the student was is remembered as an id', up.curQid === 'c', up.curQid);
ok('a v4 snapshot is returned untouched', K.upgradeSnapshot({ v: 4, answers: { a: 'A' } }).answers.a === 'A');

// and it survives the reshuffle it was upgraded for
var restored = K.toIdx(up.answers, SHUFFLED);
ok('an upgraded v3 snapshot restores into a reshuffled block',
   restored[SHUFFLED.indexOf('a')] === 'A' && restored[SHUFFLED.indexOf('c')] === 'C');

// ---- rubbish in ------------------------------------------------------------
ok('no map -> empty', keys(K.toIdx(null, QIDS)).length === 0);
ok('no qids -> empty', keys(K.toQid({ 0: 'A' }, null)).length === 0);
ok('null snapshot passes through', K.upgradeSnapshot(null) === null);

H.done();
