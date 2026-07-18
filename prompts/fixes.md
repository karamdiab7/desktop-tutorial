# Fix batch — study-loop + admin gaps (found by live testing)

Fix these in order. Verify each on localhost. Commit + push after each.
Use the graphify graph (graphify-out/graph.json) to trace connections before
changing anything.

---

## FIX 1 — Question Bank: two study-loop bugs (Question Bank.dc.html)

**(a) Resuming an answered question shows "Incorrect · Correct answer: (blank)",
marks a correct answer wrong, and hides the explanation.**
Cause: `buildSnapshot()` (~line 421) persists answers/submittedMap/flags/times
but NOT `submittedInfo` (the `{correctLetter, correct, explanationBlocks,
wrongWhy}` payload returned by `submit_answer`). `loadProgress()` (~line 466)
restores submitted state but leaves `submittedInfo` `{}`, so the panel renders
blank/incorrect + no explanation.
Fix: include `submittedInfo` in `buildSnapshot()` and restore it in
`loadProgress()` (`submittedInfo: snap.submittedInfo || {}`). It's the student's
own answered data in their own user-owned `session_progress` row + localStorage
— no protected-column leak. Bump the snapshot version; tolerate old snapshots
missing the field. Confirm the choice rows re-render correct=green /
chosen-wrong=red on resume, not just the header.

**(b) "Save to my list" (~line 227) is an `<a href="Saved.dc.html">` nav link,
so it never saves.**
Fix: make it a real toggle wired to `saved_questions` for the signed-in user:
save = upsert (`user_id=auth.uid()`, `question_id=current qid`, `subject_id`);
unsave = delete; reflect saved state on the button and load it per question;
toast on success/failure. Keep a small separate "View my list" link if you want
navigation. Verify: save → reload/revisit still saved and shows on the Saved
page; unsave → gone from both.

---

## FIX 2 — Admin: manage student course access (enrollments)

The Payment page tells students "send us your selection, we activate manually,"
but there's no admin tool to do it. `enrollments` exists and is READ everywhere;
nothing writes it from the admin side, and student RLS blocks writing another
user's rows.
- Wire Admin Console → Accounts to real users from `profiles` (id, name/email,
  role, uni/major/year, suspended); search/filter.
- Per user: show current enrollments and GRANT/REVOKE a subject (from the real
  `subject_stats` catalogue). Grant = activate an `enrollments` row
  (status 'active'); revoke = deactivate/delete.
- Add an `admin_set_enrollment(p_user_id, p_subject_id, p_status)` SECURITY
  DEFINER RPC gated by `current_app_role()='admin'` (same pattern as migration
  0015); browser calls the RPC, never a direct table write. Migration for the RPC.
Verify: grant Internal Medicine to a test student → their side unlocks it;
revoke → re-locks. Admin-gated throughout.

---

## FIX 3 — Admin: full Course/Subject manager (info + sorting)

The "Pricing" tab (Admin Console.dc.html ~line 225-266) only edits
name/year/monthly/weekly/active, auto-sorted by year then name.
- Reframe the tab as "Courses" (keep the pricing fields as one section).
- Make editable + saved to `subjects`: description (add column if missing),
  discipline (already exists), plus the existing name/year/price/active.
- Add a `sort_order` int column (migration) with up/down reorder, and make EVERY
  student-facing list honor `sort_order` first, then year/name: Browse, Payment,
  Create Test, ProgramFunnel.
- Show read-only per course: published question count (`subject_stats`), topic
  count (`topic_stats`), lecture count (`lectures`).
- Loading/empty/error + existing save/toast pattern. If `subjects` RLS blocks the
  new admin writes, use the migration-0015 SECURITY DEFINER pattern (don't
  silently fail).
Verify: edit a course's description/discipline and reorder two courses; the new
order shows on Browse and Payment. Counts match reality.

---

Report a short fix log per item.
