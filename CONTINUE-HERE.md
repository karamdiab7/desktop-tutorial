# 777Uni — Continue-here (session handoff)

**Last updated:** 2026-07-24
**Purpose:** single place to resume work. Captures exactly where the project
stands, what's verified vs. only claimed, and the ordered next actions.
Reconciles the stale `ROADMAP.md` (last touched 2026-07-18) with everything
shipped since. When you finish an item, tick it here and update `ROADMAP.md`.

---

## TL;DR — where we are

- **Student-experience plan (`prompts/student-experience-plan.md`): Phases 1–4
  ✅ done, Phase 5 🟡 partially done.** Phase 5 is the only unfinished plan work.
- **Roadmap milestones:** M1 ✅, M3 ✅, M4 ✅ (effectively, via the plan),
  M2 🟡 (built; needs your localhost visual confirmation), M5/M6/M7 🔴
  (blocked on your business/infra decisions or not started).
- **Open mystery:** a file `prompts/student-ia.md` with a "Phase A" was
  referenced but **does not exist** anywhere on this machine or in git. If it's
  real, paste its contents and we re-map against it. Everything below is
  measured against the plan that *does* exist.

---

## Student-experience plan — phase status

| Phase | What | Status | Commit |
|-------|------|--------|--------|
| 1 — Progress data correctness | user-scoped SQL views, test progress wired, silent wrong-answer bug fixed | ✅ done (verified in code) | `848c0b2` |
| 2 — Subscription-driven access | expiry grants, duration picker, countdowns, renew flows | ✅ done | `9420586` |
| 3 — Programs (funnel-linked courses) | `major_id`, admin Programs section, funnel filtering | ✅ done | `4f9752a` |
| 4 — Practice + Dashboard redesign | clarity pass, honest progress bars, true test status | ✅ done | `553fc8f` |
| 5 — "Big-company" smoothness pass | audit→fix loop + scorecard + Lighthouse | 🟡 **partial** | `3746e09`, `047aaf1` (+ follow-ups) |

**Phase 1 verified in code this session (not just trusting the commit):**
- 3 views + `completed_at` + indexes — `supabase/migrations/0026_user_progress_views.sql:20,32,52,89`
- QB writes `done`/`completed_at` back — `Question Bank.dc.html:479-485,574`
- Test autosave keyed separately (`qbank:test:<id>`) — `Question Bank.dc.html:444`
- Wrong-answer bug fix (persist `'incorrect'`, not `'wrong'`) — `Question Bank.dc.html:564`
- Practice lists ALL in-progress sessions + reads the view — `Practice.dc.html:370,372`
- v3 snapshot carries subject/subjectId/testId — `Practice.dc.html:403,408`

---

## Phase 5 — the unfinished work (this is the next block)

Phase 5 was a 10-point rubric + two required deliverables. Honest state:

| Item | Status | Notes |
|------|--------|-------|
| Honest failure states + **Retry** everywhere | ✅ | 12 pages have retry |
| Shared shell polish / sidebar rail | ✅ | `shell.js` rail across 5 student pages |
| **"Instant on repeat"** SWR cache (`window.RecallCache` in `shell.js`) | 🟡 | infra built, wired into only **3 of ~16 pages**: Practice, Dashboard, Browse |
| `preconnect` to Supabase in every page `<head>` | 🔴 | **0 pages** |
| **View Transitions** cross-fade between pages | 🔴 | **0 pages** |
| `prefetch` likely-next pages on hover/idle | 🔴 | **0 pages** |
| `prefers-reduced-motion` honored | 🔴 | only Home |
| **5a: page-by-page scorecard** (before/after table) | 🔴 | never produced/committed |
| **5b: Lighthouse** on top-5 pages, report 90+/95+ | 🔴 | never measured/reported |

**To finish Phase 5:**
1. Extend `RecallCache` SWR to the remaining student pages (Search,
   ProgramFunnel, Payment, Paywall, Question Bank, Create Test, Results,
   Performance, Saved, My Courses, Account).
2. Add `<link rel="preconnect">` to the Supabase origin in every page head.
3. Add View Transitions cross-fade (progressive enhancement, ~few lines).
4. Add `<link rel="prefetch">` for likely-next pages on hover/idle.
5. Honor `prefers-reduced-motion` in shared CSS.
6. **5a:** produce the page × criterion pass/fail scorecard (before/after).
7. **5b:** run Lighthouse on Dashboard, Question Bank, Practice, Browse,
   Payment; report performance/accessibility scores. Do NOT rearchitect the
   `.dc.html`/Babel runtime — if runtime compilation dominates, report it and
   propose a precompile build step as a separate decision.

---

## Roadmap milestones (big picture)

- **M1 — Question bank foundation** ✅ done
- **M2 — Admin dashboard reliability & UX** 🟡 built end-to-end; two items need
  **your localhost visual confirmation**: (a) question **Preview** renders
  correctly, (b) full admin click-through (sidebar, Overview metrics/charts,
  status filter, Topics manager, Analytics ranges, Monetization, Settings).
- **M3 — Real data across the site** ✅ done
- **M4 — Student experience & progress** ✅ done (via the plan)
- **M5 — Monetization** 🔴 **blocked on your decision**: payment provider
  (Stripe vs. manual/bank-transfer for Jordan). Enrollment side is already
  wired everywhere; only the payment→enrollment write is missing.
- **M6 — Video lectures** 🔴 deferred (needs a video-host decision: Mux /
  Cloudflare Stream). `get_lecture_playback` RPC exists server-side, unwired.
- **M7 — Launch readiness** 🔴 not started: security review (RLS coverage, key
  handling, anti-cheat), performance, deploy off localhost + domain, backups /
  monitoring / error reporting.

---

## Decisions needed from you (unblockers)

1. **Payment provider** for M5 — Stripe (cards, global) vs. manual/bank-transfer
   flow suited to Jordan.
2. **Video host** for M6 — Mux vs. Cloudflare Stream (only when lecture content
   exists; currently an honest "coming soon").
3. **`major_id`** question (REALDATA-PLAN §8.1) — resolve once a second major's
   catalogue actually diverges (nullable `major_id` shipped in Phase 3 as the
   default-shared behavior).
4. **`prompts/student-ia.md` / "Phase A"** — does this file exist? If so, paste
   it; the phases above use Phase 1–5, not "Phase A".

---

## Recommended order to continue

1. **Finish Phase 5** (smoothness items + scorecard + Lighthouse) — the only
   open plan work; not blocked on any decision. Stop for review after it.
2. **Close out M2** — walk the admin console on localhost, fix anything off,
   mark M2 done.
3. **Decide M5 provider**, then build real checkout + payment→enrollment write.
4. **M7 launch readiness** (security review first).

---

## Key files reference

- Roadmap / status: `ROADMAP.md`, `REALDATA-PLAN.md`, this file
- The plan being executed: `prompts/student-experience-plan.md`
- Shared shell + SWR cache: `shell.js` (`window.RecallCache`), `supabase-client.js`
- Student pages: `*.dc.html` (Question Bank, Practice, Dashboard, Performance,
  Saved, My Courses, Browse, Search, ProgramFunnel, Payment, Paywall,
  Create Test, Results, Account, Auth, Home)
- Admin: `Admin Console.dc.html`
- Migrations: `supabase/migrations/0001…0030` (latest: `0030_question_responses.sql`)
- Codebase knowledge graph: `graphify-out/` (+ `GRAPH_REPORT.md`)
