# Admin dashboard — make it operator-grade (YouTube Studio / Meta Business Suite class)

Goal: turn the Admin Console from a row of tabs into a professional, gap-free
operator dashboard — the shape YouTube Studio / Meta Business Suite have: a left
sidebar of clear sections, an Overview with live metrics + charts + activity, and
EVERY list fully functional (search / filter / sort / pagination) with consistent
loading / empty / error states. No dead buttons, no demo controls, no gaps.

## Guardrails (do not break these)
- Keep the existing DCLogic framework, the clean current aesthetic (Apple-ish,
  not a literal YouTube skin), and all the live Supabase wiring already in place.
- Admin-gated throughout (the existing role gate stays).
- Work SECTION BY SECTION, commit + push after each. Do NOT rewrite the whole
  Admin Console.dc.html in one unreviewable commit. Verify each section on
  localhost before moving on.
- Use the graphify graph to see what already exists before rebuilding it.

## Phase 1 — Shell: left-sidebar navigation
Replace the header tab row with a persistent left sidebar (collapsible on mobile):
Overview · Questions · Courses · Topics · Lectures · Students & Access ·
Analytics · Monetization · Settings. Active section highlighted; icons; the
content area gets a consistent page header (title + subtitle + primary action).
Every existing tab's content moves into its matching section unchanged for now.

## Phase 2 — Overview (the home dashboard)
Live metric cards (real queries, no literals): total questions / published /
draft; students (profiles); active enrollments; attempts today & this week;
trial→paid conversion; questions missing explanations or images. Plus:
- a recent-activity feed (latest questions added/edited, latest signups,
  latest enrollments)
- quick actions (New question, Bulk import, Manage access, Add course)
- small charts: attempts over time (last 30 days), accuracy by subject,
  top 10 most-missed questions. Aggregate from attempts / attempt_items /
  subject_stats. If a clean aggregate needs it, add a read-only SQL view or a
  SECURITY DEFINER RPC (admin-gated) — don't ship fake numbers or leave zeros
  unexplained (honest empty states when there's no data yet).

## Phase 3 — Content sections, each complete
- **Questions** (mostly done): keep search-by-text/topic/ID, filters, sort,
  pagination, bulk actions; add a Draft → In review → Published status filter and
  a per-status count. 
- **Courses** (the reframed Pricing/Courses manager — already built): confirm it
  has description, discipline, reorder, price, active, and live question/topic/
  lecture counts. Fill any missing state (loading/empty/error).
- **Topics**: create / rename / delete / move topics per subject from the console
  (the still-open M2 item), with question counts and a merge option.
- **Lectures**: keep CRUD; honest "no lectures yet" empty state (feature deferred).
- **Students & Access**: the real profiles list + the Manage-access panel
  (grant/revoke enrollments via admin_set_enrollment) — add search, role filter,
  suspended filter, and per-student enrollment view.

## Phase 4 — Analytics section
A dedicated analytics page: student growth, attempts/accuracy trends, per-subject
and per-topic performance, hardest questions, enrollment counts per subject. Real
data only; clear date-range control; honest empty states. Charts should be clean
and readable (follow the dataviz skill if available).

## Phase 5 — Monetization + Settings (stubs, but honest)
- Monetization: revenue/enrollment summary from real enrollments; a clear
  "online checkout coming soon — activation is manual" banner (matches the
  Payment page); payouts placeholder. No fake revenue.
- Settings: owner profile, bundle discount, anything currently loose.

## The "no gaps" acceptance checklist (must all pass)
- Every sidebar section is reachable and has a consistent page header.
- Every list has: search, filter, sort, pagination, and loading / empty / error
  states.
- Every button does something real or is removed — no dead/demo controls.
- No hard-coded numbers anywhere; every metric is a real query.
- Responsive down to mobile; sidebar collapses.
- Toasts on writes, confirms on destructive actions, unsaved-changes guards.
- Admin-only; a non-admin sees nothing.

## Output
Commit + push after each phase with a clear message, and give a short log of what
each phase added. Flag anything that needs a new DB view/RPC or a decision from me.
