# 777Uni — Continue-here (session handoff)

**Last updated:** 2026-08-25
**Branch:** `main` — Phase 3 landed (`prompts/runner-phase-3.md`);
**Phase 4 is IN PROGRESS** (`prompts/runner-phase-4.md`).

> ## RESUMING? START HERE
> **`prompts/runner-phase-4.md` has a status board at the top** saying exactly
> which phases are done and which is next. It also carries the owner's decisions
> — plans, currency, phone, roles, expiry behaviour — which were agreed on
> 25 August and do **not** need asking again.
>
> Done so far: the `reset_progress` repo/DB drift (Phase 0), the header's
> hard-coded `AM` avatar and its missing Sign in / Sign out (1.1), and `?next=`
> return-to-destination with a 26-case open-redirect test (1.3).
>
> **Next up: 1.2 — the eight signed-out dead ends.**
`main` was a one-file stub until 25 Aug; the branch `claude/test-wqbg7q` was
the real trunk and has been fast-forwarded onto `main`. They now point at the
same commit. Work on `main`.

> ## READ THIS FIRST
> **The site is live at https://777uni-app.pages.dev and the database is awake.**
> Both were fixed on 25 August. `python tools/healthcheck.py --site
> https://777uni-app.pages.dev` exits 0 and is the one command that proves it.
>
> The Supabase project had been paused since ~4 August and **nothing said so for
> twenty days, because every page still serves a 200 when the data is gone.**
> That is why the health check reads the database rather than pinging the site,
> and why a GitHub Action runs it every 6 hours. Set the `SITE_URL` repository
> variable to the URL above so the scheduled run covers the site half too.
>
> The Cloudflare project is `777uni-app`, **not** `desktop-tutorial` and not
> `777uni` -- both of those names are taken by strangers. Pages project names are
> globally unique across all of Cloudflare. See `deploy/README.md`.

Single place to resume. Everything below was checked against the code or the
database on the date above, not carried forward from the last version of this
file — the version it replaces still listed migration 0030 (we are at 0044) and
marked five shipped features as not started, which is how a handoff doc becomes
worse than no handoff doc.

---

## Run it

```
Launch 777Uni.bat                 # or: python tools/serve.py 8000
```

**Not `python -m http.server`.** It sends no `Cache-Control`, so the browser
invents its own freshness rule and serves pages from disk — an edit is then live
on disk and simply not on screen. `tools/serve.py` revalidates HTML (cheap 304)
and caches `?v=` assets for a year. Check nothing stale is already on port 8000:
two servers can bind it and the old one wins.

**Editing `shell.js` means bumping `?v=` in all 23 pages that carry it**, or the
change is invisible. Currently `?v=20260825b` (bumped from `a` when `supabase-client.js` gained the shared auth helpers -- that file is served `immutable`, so a change without a bump reaches nobody who has visited before).

`RecallCache` keys now carry a schema version (`recall-cache:v2:…`). **Bump
`CACHE_SCHEMA` in `shell.js` whenever the shape of a cached slice changes** — a
missing field reads as a wrong number, not as an error.

## Verify it

```
python tools/check-pages.py                              # 24 pages, 9 checks
cscript //nologo //E:JScript tools/test-saved-blocks.js  # 14 cases
cscript //nologo //E:JScript tools/test-search-deeplink.js   # 16 cases
cscript //nologo //E:JScript tools/test-snapshot-keys.js     # 22 cases
python tools/build-site.py                               # the deploy gate
python tools/healthcheck.py                              # is it actually up
python data/imports/doctor.py                            # content integrity
```
All green as of Phase 3, except `healthcheck` and `doctor`, which need the
database. Then drive it in Chrome — that is where the last dozen real bugs were
found, not in the suites.

---

## Where the product stands

**Done and verified.** Runner Phase 2 in full (block identity in the URL, the
navigator's three channels, flag as one switch, block naming, the mistake
history that survives a reset); the Part C layout; question-figure sizing;
search that opens the exact question; the whole-course block removed; the
university logo on everything under it; Due-today surfaced; student problem
reports; cohort statistics; security hygiene; the cache fix above.

**Roadmap `prompts/ROADMAP-NEXT.md`** now carries per-item status inline. Blocks
A and C are done; B1, B2, B3 and B5 are done; B4 was dropped by decision.

**Not built, by choice:** D1 streaks, D2 mock exam, D3 offline.

### Milestones

| | | |
|---|---|---|
| M1 Question bank | ✅ | 1044 published across 2 courses |
| M2 Admin console | ✅ | reports and suspect keys now feed "Needs attention" |
| M3 Real data | ✅ | |
| M4 Student experience | ✅ | |
| M5 Monetization | 🔴 | **blocked on your decision** — Stripe vs manual/bank transfer for Jordan. Enrollment is wired; only payment→enrollment is missing |
| M6 Video lectures | 🔴 | **blocked on your decision** — Mux vs Cloudflare Stream. `get_lecture_playback` exists server-side, unwired (0 references in `Lectures.dc.html`) |
| M7 Launch readiness | 🟡 | security done; deploy build, cache headers, backups and monitoring all built in Phase 3. **Cloudflare Pages is connected** (`desktop-tutorial`) but has published nothing yet — it needs the build command set. `deploy/README.md` |

---

## What is actually left

### Yours alone — nobody else can do these
1. **Rotate the Supabase key.** It appeared in old screenshots.
2. **Enable leaked-password protection.** One toggle; the advisor still reports
   it off.

### Decisions that unblock work
3. **Payment provider** (M5) and **video host** (M6), as above.
4. **`subject_stats` / `topic_stats` are SECURITY DEFINER views.** The advisor
   calls this an ERROR. They hold catalogue metadata Browse shows to signed-out
   visitors by design, so the severity overstates it — but it is a product
   decision to take deliberately rather than a lint to silence.

### Work with no blocker
5. **Deploy off localhost — connected, not yet published.** Cloudflare Pages
   project `desktop-tutorial` answers at https://desktop-tutorial.pages.dev but
   serves 404 for every path, because **`dist/` is gitignored** and the build
   command was never set. Fix it in the dashboard — build command
   `python tools/build-site.py`, output directory `dist` — then retry the
   deployment. A clean clone was built this way on 25 Aug and passed. **Do not
   set the output directory to `/`**: that publishes the answer keys. The full
   reasoning, the post-publish `SITE_URL` step and what to verify on a live
   response are in `deploy/README.md`.
6. **Phase 5a is current** (`SCORECARD.md`, re-measured 25 Aug; SWR now on 9
   pages). **5b has real request/byte/timing numbers** but no Lighthouse score
   and no FCP/LCP/CLS — those need a DevTools run against a deployed URL.
7. **Per-choice answer distribution — built, not yet live.** Migration 0049
   blends the imported `by_letter` seed with our `first_letter`, and the runner
   reads it. It is inert until 0049 is applied, which needs the project back.

---

## Things that will bite you if you forget them

- **Cohort statistics are silent until 10 first-time answers per question.**
  Both the peer tile and the wrong-key detector return nothing below that.
  Today, with one student, both are correctly invisible. That is not a bug —
  dropping the threshold to 1 produces "only 0% get this right first time
  (1 answers)" across 31 questions, which is what it exists to suppress.
- **Never `revoke ... from anon`** on these functions. `anon` inherits EXECUTE
  from `PUBLIC`; revoking from `anon` succeeds, changes nothing, and looks like
  a fix. Revoke from `PUBLIC` and grant to `authenticated`.
- **Never DELETE or UPDATE production rows to tidy up test data.** Use the
  product's own path — a test report gets `dismissed`, not deleted.
- **`this.CONSTANT` typos** are now caught by check-pages.py (check 7); it was
  added after `this.POOLS` for a field named `POOL_DEFS` passed clean and would
  have thrown at runtime.

---

## Key files

- Resume doc: this file. Roadmap with live status: `prompts/ROADMAP-NEXT.md`.
- Shared shell: `shell.js` — `RecallText`, `RecallNav` (incl. `goDue`,
  `dueCounts`), `RecallBlock.name`, `RecallBrand`, `RecallReset`, `RecallCache`.
  **Look here before writing a helper; two were written this session that
  already existed.**
- Local server: `tools/serve.py`. Checks: `tools/check-pages.py`. Harness
  plumbing: `tools/es3-harness.js`.
- Migrations: `supabase/migrations/0001…0044` (latest `0044_security_hygiene`).
  Recent: 0041 mistakes, 0042 question reports, 0043 cohort stats.
