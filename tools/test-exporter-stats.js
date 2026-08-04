// Does the exporter know when a capture is missing its answer distribution?
//
// Run:  cscript //nologo //E:JScript tools/test-exporter-stats.js
//
// statsCount is lifted out of the userscript at run time. It is the guard that
// stops a session being exported as FULL when nothing in it carries
// options[].percentage — the mistake that cost 1100 questions across three
// courses, because a capture with no statistics looks exactly like one with them.
var fso = new ActiveXObject('Scripting.FileSystemObject');
var here = fso.GetParentFolderName(WScript.ScriptFullName);
eval(fso.OpenTextFile(here + '/es3-harness.js', 1).ReadAll());

var src = H.read(here + '/mcqology-session-exporter.user.js');
var body = H.slicer(src, 'exporter')('function statsCount(merged) {', 'function download(');
var statsCount = new Function(H.SHIMS + body + '\nreturn statsCount;')();
var ok = H.ok;

ok('every option has a percentage -> counted',
   statsCount([{ options: [{ percentage: 50 }, { percentage: 50 }] }]) === 1);
ok('one null percentage -> not counted (a partial row is not data)',
   statsCount([{ options: [{ percentage: 50 }, { percentage: null }] }]) === 0);
ok('a missing percentage key -> not counted',
   statsCount([{ options: [{ percentage: 50 }, {}] }]) === 0);
ok('percentage 0 is a real measurement, not an absence',
   statsCount([{ options: [{ percentage: 0 }, { percentage: 100 }] }]) === 1);
ok('empty options -> not counted', statsCount([{ options: [] }]) === 0);
ok('no options key -> not counted', statsCount([{}]) === 0);
ok('null question in the array does not throw', statsCount([null]) === 0);
ok('empty session -> 0, which is what blocks the FULL export',
   statsCount([]) === 0);
ok('a mixed session counts only the complete questions',
   statsCount([{ options: [{ percentage: 1 }, { percentage: 99 }] },
               { options: [{ percentage: null }] },
               { options: [{ percentage: 40 }, { percentage: 60 }] }]) === 2);

// The shape the real captures actually have, both ways round. Measured with
// Python over the files: INTERNALMED 512 of 513, Introductory 0 of 655.
var answered = { options: [{ percentage: 17.99, is_correct: false },
                           { percentage: 71.01, is_correct: true },
                           { percentage: 11.00, is_correct: false }] };
var browsed  = { options: [{ percentage: null, is_correct: false },
                           { percentage: null, is_correct: true }] };
ok('an ANSWERED question, as captured -> counted', statsCount([answered]) === 1);
ok('a BROWSED question, as captured -> not counted', statsCount([browsed]) === 0);
ok('a whole browsed session -> 0, so FULL is refused',
   statsCount([browsed, browsed, browsed]) === 0);

H.done();
