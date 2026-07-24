# Admin: fold Topics into Course control (master → detail)

A topic only exists inside a course, but the console currently manages the two
in separate top-level sections — so managing "Cardiology" means visiting
**Courses** for its year/price and a different **Topics** section for its
topics. One object, two places. Fix it by making Courses a master → detail
view with subtabs, and retiring Topics as a top-level section.

Hold the engineering standard from `prompts/student-ia.md` (security, all
states, no regressions, accessibility, verification). Commit + push + verify on
localhost. Read the existing code via the graphify graph before changing it.

## Current state (verified in `Admin Console.dc.html`)
- Sidebar `NAV` (~line 2008) has 10 sections incl. `['pricing','Courses',…]`
  and `['topics','Topics',…]`.
- **Courses** (`tabPricing`, template ~line 318): a FLAT list of course cards.
  Every course's fields (name, year, discipline, monthly, weekly, status,
  university, major, description, sort order via ↑/↓, remove) are edited inline
  across the whole list, with ONE batch **"Save pricing"** button at the bottom
  (~line 357) writing the entire `pricing` array.
- **Topics** (`tabTopics`, template ~line 508): a grid of cards, one per
  subject, each with add-topic, and per-topic **rename / merge / delete** plus
  question counts and an **"unlisted"** badge (topics that exist only on
  questions, registrable on rename/merge).
- `'topics'` is referenced ONLY in `NAV` and the `tabTopics` renderVals binding
  (~line 2514) — no other page deep-links to it, so removing it is clean.

## Target structure
**Courses (list)** → click a course → **Course control** (detail) with subtabs:

| Subtab | Contents |
|---|---|
| **Details** | The course's own fields: name, year, discipline, university, major, monthly/weekly price, active, description. Per-course **Save**. |
| **Topics** | That course's topics — the ENTIRE existing topic manager (add / rename / merge / delete, counts, unlisted badges), scoped to this course. |
| **Content** | Read-only counts for this course (published/draft questions, topics, lectures) with **"View →"** links that deep-link into the existing **Questions** and **Lectures** sections pre-filtered to this course. |

The **Courses list** keeps what is inherently list-level: add course, reorder
(↑/↓ → `sort_order`), remove, and a compact per-row summary (name · year ·
price · active · question/topic counts) that opens the detail view.

## Design decisions (deliberate — flag if you disagree)
1. **Do NOT rebuild the questions list inside the course view.** The Questions
   section already has search/filters/status chips/pagination; duplicating it
   would fork behaviour. The Content subtab shows counts + deep links instead.
2. **Save model changes from batch to per-course.** Editing many courses then
   hitting one global Save is ambiguous once you're inside a detail view. The
   detail view gets its own **Save** (+ the existing unsaved-changes guard);
   list-level actions (reorder / add / remove) save immediately as they do now.
3. **Move the topic manager, don't rewrite it.** Reuse the existing add/rename/
   merge/delete handlers, counts, and unlisted logic verbatim — only the
   container and the scoping (one course instead of a grid of all) change.
4. **Topics leaves the sidebar.** Any stale `tab === 'topics'` state falls back
   to the Courses list so a bookmarked/persisted tab never renders blank.

## Build steps
1. **Detail state**: add a selected-course id to state (e.g. `courseId`) plus a
   `courseSubtab` (`details` | `topics` | `content`). Courses section renders
   the LIST when no course is selected, the DETAIL when one is.
2. **List view**: compact rows (name, year, price, active chip, question/topic
   counts) + ↑/↓ reorder + Add course + Remove (with the existing confirm).
   Clicking a row opens detail. Keep loading / empty / error states.
3. **Detail view**: shared page header (course name + a "‹ All courses" back
   link) and the three subtabs. Details subtab = the current field set, now for
   one course, with a per-course Save + unsaved-changes guard. Topics subtab =
   the existing manager scoped to this course. Content subtab = counts +
   deep links.
4. **Deep links**: "View questions →" opens the Questions section with the
   subject filter already applied; "View lectures →" likewise. Use the existing
   filter state — don't invent a parallel filtering path.
5. **Retire the section**: remove `['topics', …]` from `NAV`; keep/redirect the
   `tabTopics` code path only as a fallback that routes to the Courses list.
6. **Sweep references**: check Overview quick actions, any "Manage ›" buttons,
   and the empty-state copy that says "…organize its topics here" so nothing
   points at a section that no longer exists.

## Done when
- Sidebar shows **9** sections; Topics is gone from it.
- Clicking a course opens its control view; Details / Topics / Content all work.
- Every topic capability still works, scoped to the open course: add, rename,
  merge (with targets), delete, live question counts, the "unlisted" badge and
  its register-on-rename/merge behaviour.
- Editing a course's fields and saving persists correctly; leaving with unsaved
  edits warns; reorder/add/remove still work from the list.
- Content subtab counts match reality and its links land on the right
  pre-filtered section.
- States covered: loading, no courses at all, a course with **0 topics**, a
  course with **0 questions**, a course whose topics are all "unlisted",
  save-failure (toast + no silent data loss), non-admin sees nothing.
- No dead reference to a `topics` section remains anywhere (grep `'topics'`).
- Nothing that worked before regressed: the Questions, Lectures, and Programs
  sections are untouched in behaviour.
- Post a short QA log covering the above.
