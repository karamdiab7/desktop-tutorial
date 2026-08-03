// Search finds a question — does opening it land on THAT question?
//
// Run:  cscript //nologo //E:JScript tools/test-search-deeplink.js
//
// Two halves of one journey, each lifted out of its own page at run time:
//   Search.questionHref()      builds the link
//   QuestionBank.applyDeepLink() consumes it
// The pair is what matters, so both are exercised against the same ids.
var fso = new ActiveXObject('Scripting.FileSystemObject');
var here = fso.GetParentFolderName(WScript.ScriptFullName);
var root = fso.GetParentFolderName(here);
eval(fso.OpenTextFile(here + '/es3-harness.js', 1).ReadAll());

var NL = String.fromCharCode(10);
var ok = H.ok;

// ---- half one: the link Search builds -------------------------------------
var searchPage = H.read(root + '/Search.dc.html');
var srcHref = H.slicer(searchPage, 'Search.dc.html')('questionHref(r) {', 'setFilter(f)');

// Class-method syntax becomes a function declaration by prefixing one word.
var questionHref = new Function(H.SHIMS + 'function ' + H.es3(srcHref)
  + NL + 'return questionHref;')();

var link = questionHref({ _cat: 'questions', qid: 'mcq-20964', topic: 'Neurology' });
ok('a question result links to the runner, not the chooser',
   link.indexOf('Question Bank.dc.html') === 0, link);
ok('it carries the topic, so the block is the real one',
   link.indexOf('topic=Neurology') > 0, link);
ok('it carries the question id', link.indexOf('qid=mcq-20964') > 0, link);
ok('a topic with a space is encoded, not left to break the URL',
   questionHref({ _cat: 'questions', qid: 'q1', topic: 'General History and Examination' })
     .indexOf('topic=General%20History%20and%20Examination') > 0);
ok('a subject result still opens the chooser',
   questionHref({ _cat: 'subjects', qid: null, topic: '' }) === 'Practice.dc.html');
ok('a question with no topic still opens at the question',
   questionHref({ _cat: 'questions', qid: 'q9', topic: '' }) === 'Question Bank.dc.html?qid=q9');

// ---- half two: what the runner does with it -------------------------------
var runnerPage = H.read(root + '/Question Bank.dc.html');
var srcApply = H.slicer(runnerPage, 'Question Bank.dc.html')(
  'applyDeepLink() {', '  // Honor a custom-test pool');

function runner(qid, questions) {
  var probe = {
    QUESTIONS: questions,
    urlParam: function (n) { return n === 'qid' ? qid : null; },
    state: {},
    wentTo: null,
    stripped: false,
    goTo: function (i) { this.wentTo = i; },
    setState: function (o) { for (var k in o) this.state[k] = o[k]; }
  };
  // history and URL live in the browser; stand them in so the logic can run
  var body = H.SHIMS
    + 'var history = { replaceState: function () { probe.stripped = true; } };'
    + 'function URL(h) { this.searchParams = { "delete": function () {} };'
    + '  this.toString = function () { return h; }; }'
    + 'var window = { location: { href: "run" } };'
    + NL + 'function ' + H.es3(srcApply)
    + NL + 'return applyDeepLink;';
  var fn = new Function('probe', body)(probe);
  fn.call(probe);
  return probe;
}

var BLOCK = [{ qid: 'a1' }, { qid: 'a2' }, { qid: 'a3' }, { qid: 'a4' }];

var r = runner('a3', BLOCK);
ok('opens AT the question the link named', r.wentTo === 2, r.wentTo);
ok('and takes the id back out of the address, so a refresh keeps your place',
   r.stripped === true);
ok('no complaint when the question was found', !r.state.deepLinkMissed);

r = runner('a1', BLOCK);
ok('the first question resolves to index 0, not to "falsy, so missing"',
   r.wentTo === 0, r.wentTo);

r = runner('zz9', BLOCK);
ok('a question that is not in this block does not jump anywhere', r.wentTo === null);
ok('and says so rather than landing silently on an unrelated question',
   r.state.deepLinkMissed === 'zz9', r.state.deepLinkMissed);

r = runner('a2', []);
ok('an empty block is handled without throwing', r.wentTo === null);
ok('an empty block still reports the miss', r.state.deepLinkMissed === 'a2');

r = runner(null, BLOCK);
ok('no ?qid at all: nothing moves, nothing is reported',
   r.wentTo === null && !r.state.deepLinkMissed);
ok('and the address is left alone when there was no link to consume',
   r.stripped === false);

H.done();
