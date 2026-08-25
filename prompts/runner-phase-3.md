# Phase 3 — the in-flight fix, the choice bars, and getting this deployable

Follows `runner-phase-2.md`, which shipped in full. Written and executed
2026-08-25.

Four blocks: land the work that was interrupted, switch on the per-choice bars
the last two migrations were laid for, extend the speed work, and make the
project publishable without giving the question bank away.

**The most important thing in this document is not in any of the four.** It is
in *What stopped us*, at the bottom. Read that first if you read nothing else.

---

## Where this started

The session on 4 August hit a hard session limit **mid-fix**. `Practice.dc.html`
was left with 48 lines of uncommitted, unverified work in the tree, addressing
the last thing reported: *"Your blocks shows Not started while the topic block
shows real progress."* Twenty days later nothing had been committed, and
`git log` showed none of it, because git log shows what finished, not what was
in flight.

---

## Block A — a block's progress is counted from what happened

`custom_tests.done` is written by the runner's `pushTestProgress()`, and only
when the block was entered **as a test**. The same questions reached through
their topic card record answers in `question_responses` and never touch that
column. So a block read "Not started" beside a topic card and a runner that both
showed real progress. Reproduced in the data before fixing: **53 questions,
`done` = 0, 30 of them answered.**

The interrupted work was right — count from the durable record, as the runner
already does. It had two defects, and both are the same shape:

**A cached slice re-created the exact bug.** `myTestGroups` reads `answeredIds`
at *render* time, which on a repeat visit comes from a `cache:practice` slice
written before that field existed. `new Set([])` matches nothing, so every block
with a pool paints "Not started" until revalidation lands — the bug it was
written to fix, handed back to every existing student on their next visit.
`answeredIds` now starts `null`, so **"not known" and "none answered" are no
longer the same value**, and unknown falls back to `t.done`.

**`pct` could exceed 100.** `done` counts pool ∩ answered while the ring divides
by `question_count`. A block whose count drifted from its pool drew past the end
of the circle. Clamped.

That first defect is a class, not an instance, which is why Block D opens with
the fix for the class.

---

## Block B — the bars under each choice

`pct` has been a hardcoded `0` since the day it was written. Both halves of the
data were already in the database, and both migrations said so in their headers:

- **0045** kept the imported `by_letter` distribution *"so the per-choice bars
  have a source when they are built"* — 499 questions, cohorts 10 to 444.
- **0047** started recording `first_letter` and ended: *"This does not switch the
  choice bars on. It makes them possible."*

**0049** blends them. Three decisions worth keeping:

**It carries its own denominator.** `first_letter` arrived in 0047 and cannot be
backfilled — the data was never recorded. So every answer given before that
migration counts toward `question_cohort.answers` but *not* toward this. Gating
on the cohort's `n` would draw a five-bar breakdown of two people's choices under
a question forty people have answered. It gates on its own total, against the
same `cohort_min_n()`.

**Only for a question you have already answered.** Stronger than
`question_peer_pct` needs, and not symmetry for its own sake: *"82% got this
right"* tells you nothing about **which** option is right. *"63% picked C"*
usually does. Ungated it is a hint machine, and it undoes the column locks in
0008/0009 through the side door. Same rule and same proof as
`get_answered_question` (0048): the row in `question_responses` is the evidence.

**Largest remainder, so the bars total 100.** Rounding each letter independently
gives 99 or 101 often enough to be noticed, and percentages that do not add up
undermine every other number on the page. Simulated over 20,000 random
distributions and the degenerate cases: every one totals exactly 100.

Client-side, `showBar` rides on `showMarks` — never before the answer is in,
never while an exam-mode set is live. No data means no bars, not a row of 0%.

---

## Block D — speed and polish

**`RecallCache` versions its keys.** The key carries a schema segment, so a slice
written by an older build is not read, not migrated and not trusted — the page
cold-loads as it would on a first visit. Old-schema entries are swept once at
startup. This retires the class of bug A1 belonged to: without it, *adding a
field to a cached slice reads as a wrong number, not as an error.*

Cost: one `?v=` bump across all 23 pages that carry it, `20260804i` →
`20260825a`.

**SWR 6 pages → 9.** Search, Account, Results. Each needed a different boundary
and the boundaries are the interesting part — see `SCORECARD.md`. Two pages are
deliberately **not** cached and that is recorded as a result: Question Bank
(caching a pool is caching progress) and Paywall (a stale price is the one number
there a student could act on).

**`SCORECARD.md` re-measured**, and 5b now carries real numbers with a hard line
around what they are — no Lighthouse score, because no Lighthouse run happened;
FCP/LCP/CLS absent rather than estimated, because the Performance API returned no
paint entries through this harness. One finding: **there is no runtime Babel on
these pages**, so the precompile decision the old note asked for does not need
taking.

---

## Block C — launch readiness

**The finding.** There is no deploy config in this repo, and publishing the repo
root as the site root would have served the entire paid question bank as static
files: `data/courses/*/*/questions.admin.json` carries `correct`,
`explanationBlocks` and `wrongWhy` for every question, `backups/` holds 5 MB
more, `supabase/migrations/` holds the schema and every gate in it. The column
locks in 0008/0009, the earned-content rule in 0032 and the bucket narrowing in
0033 all protect content that would then have been one plain URL away.

`assets/imported/` is the same mistake by a different door: 51 MB of question
figures, referenced by no page or script since they moved to Storage, and exactly
what 0033 stopped anyone from enumerating.

**`tools/build-site.py` copies an allowlist**, not a denylist. A denylist is the
obvious way to write it and the wrong one — it is defeated by the next folder
somebody adds, silently, and its failure mode is publishing paid content. An
allowlist fails the other way: something legitimate goes missing, which is loud
and harmless.

`verify()` is the part worth having. It exits non-zero if a `.py`, `.sql`, `.md`,
a keyfile or **any** JSON reaches the build, and names answer-key markers when it
finds them. It caught three real files on its first run, and when handed a
`questions.admin.json` on purpose it says so in those words.

**`deploy/_headers`** carries the same two cache rules `serve.py` sends, because
a host that sends none makes the `?v=` scheme decoration in production. It
records why `immutable` on `/shell.js` is safe — the query string is part of the
browser's cache key, so a bump is a new URL — and names the four scripts one at a
time rather than globbing, so the next unversioned script cannot be frozen in
every cache for a year.

**`tools/backup-db.py`** dumps 18 tables and pages through every one, because a
backup that silently stopped at PostgREST's cap is the worst kind. It does *not*
reimplement the question dump — `data/imports/export_questions.py` already does
that and is invoked. Exits 1 on any short read. Its limit is stated in the file:
`auth.users` is not reachable through PostgREST, so it restores the product, not
the ability to log in.

**`tools/healthcheck.py`** exists because the site would have stayed green. See
below.

---

## What stopped us

**The Supabase project is unreachable.** `ylvioepdnlzkmhnsvnxs.supabase.co` fails
to resolve in Chrome, every query through the management API times out, and
`get_advisors` returns an empty list where it previously returned 15+ notices.
Re-checked 25 August, still down, and the DNS answer is worth writing down
precisely: the host returns **NXDOMAIN** while `supabase.com` resolves normally
from the same resolver. So this is not local network trouble and not a slow
host -- the record is simply not published, which is what a paused project
looks like.
The management API still knows the project and reports the same URL, so it
exists — it is not responding. Last database activity was 4 August; free-tier
projects auto-pause after inactivity.

**Nothing said so for twenty days.** That is the part to fix, and it is why
`tools/healthcheck.py` checks the database rather than the site: **every page
still serves with a 200 when the data is gone.** A plain uptime ping on the site
is checking the wrong half. The check also verifies the cache headers, which fail
just as silently, and asks the live site for `questions.admin.json`, because the
build gate only proves what was uploaded, not what is being served.
`.github/workflows/healthcheck.yml` runs it every 6 hours and needs no secret.

### Owed once the project is restored -- DONE 25 August, except where noted

The project was restored on 25 August and the list was worked through.

1. **Block A in Chrome -- PARTIAL.** The live site renders, routes, and gates a
   signed-out visitor correctly ("Sign in to practise"). Browse reads the real
   catalogue over the network, so browser -> Pages -> Supabase is proven end to
   end. The number-agreement check itself (Practice card, topic card and runner
   quoting the same figure) **still needs a signed-in session** and nobody but
   the account holder can create one.
2. **0049 applied and probed live -- DONE.** Applied 25 August. Probed as
   `7504ba1a-...` with `role authenticated`, not by reading the grants:
   - answered `mcq-6509` -> `{A:88, B:0, C:3, D:2, E:7}`, sums to 100
   - unanswered `mcq-10726` -> `null` **even though it has a full cohort of
     data**, which is the only way to prove the earned-it gate rather than the
     threshold is what withholds it
   - not signed in -> `null`
   - `anon` cannot execute the function or read the view; `authenticated`
     cannot read the view either, only call the function
   - largest-remainder rounding checked across **all 289** seeded questions:
     289 sum to exactly 100, zero do not
3. **`get_advisors` re-run -- DONE.** 30 lints, not the empty list a paused
   project returns. 2 ERROR (`subject_stats` / `topic_stats` SECURITY DEFINER
   views, a deliberate product decision), the rest WARN/INFO, plus leaked
   password protection still off.
4. **The three vitals -- MEASURED.** Against the live site in Chrome:
   **FCP 444 ms, LCP 444 ms, CLS 0**, TTFB 46-51 ms over 3 runs, 31 requests /
   82.5 KB cold. Recorded in `SCORECARD.md` with the method and its limits, and
   explicitly **not** as a Lighthouse score -- no throttling, no mobile
   emulation. Two of the three runs produced no paint entries at all because
   Chrome does not record them for a hidden tab; those were discarded rather
   than averaged in as zeros. A throttled Lighthouse score is still absent:
   PageSpeed Insights returns 429 on its anonymous quota and there is no Node
   here for the CLI.

### Yours alone

1. ~~Restore the project~~ -- **done 25 August.** The database is awake and
   serving.
2. **Rotate the `service_role` key** -- still owed. It appeared in old
   screenshots.
3. **Enable leaked-password protection** -- still owed. One dashboard toggle;
   `get_advisors` still reports it off.
4. ~~Finish the first publish~~ -- **done 25 August.** The site is live at
   **https://777uni-app.pages.dev**, project `777uni-app`. The earlier note here
   was wrong in a way worth recording: it named `desktop-tutorial` and blamed
   the build settings. There was never a project on this account at all --
   `desktop-tutorial.pages.dev` belongs to a stranger, and so does `777uni`.
   See `deploy/README.md`.
5. **Sign in once so the last Block A check can run.** The number-agreement
   check needs a session, and passwords are not something to hand over.
