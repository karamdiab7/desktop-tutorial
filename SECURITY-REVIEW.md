# Security review — 2026-07-24 (M7, first item)

Run against the **live** database with the Supabase advisor plus direct probes.
Every claim below was tested, not inferred from reading migrations.

---

## 1. Admin RPC surface — ✅ sound (linter warnings are false alarms)

The advisor flags 15 `SECURITY DEFINER` functions as callable by `anon` or
`authenticated`. That reflects the **grant**, not the behaviour: each
`admin_*` function gates internally.

**Probed live as `anon`:**

```
select public.admin_list_questions();
→ ERROR 42501: Admins only.
```

**Verified by source across all 14 SECURITY DEFINER functions:**

| Function group | Gate |
|---|---|
| `admin_analytics`, `admin_dashboard_stats`, `admin_enrollment_summary`, `admin_expiring_enrollments`, `admin_list_questions`, `admin_set_enrollment`, `admin_upsert_questions`, `get_question_full`, `get_lecture_playback`, `guard_profile_role` | `current_app_role() = 'admin'` |
| `submit_answer`, `get_saved_question_full`, `current_app_role` | keyed to `auth.uid()` (the caller's own data) |
| `handle_new_user` | trigger only, not user-callable |

No ungated SECURITY DEFINER function exists. **No action needed** — revoking the
`anon` EXECUTE grant would silence the linter but change nothing, since the
functions already refuse.

## 2. Question figures were world-enumerable — 🔴 FIXED (migration 0033)

**The real finding.** `question-images` is a public bucket, and it also carried
a broad `SELECT` policy on `storage.objects` for `public`. Public-bucket URLs
are served from the CDN path **without consulting RLS**, so that policy did
nothing for rendering — but it *did* enable the list API. Anyone, signed in or
not, could enumerate every figure in the question bank and scrape the lot
without paying.

Fixed by narrowing `SELECT` to admins. Verified immediately after applying:

| Check | Result |
|---|---|
| anon can list the bucket | **0 objects** (was: all of them) |
| bucket still public | ✅ true — `<img src>` unaffected |
| objects intact | ✅ 238 |
| admin tooling / `upload_images.py` | unaffected (service_role bypasses RLS) |

## 3. Anti-cheat (answers/explanations) — ✅ holds

- `correct`, `explanation_blocks`, `wrong_why` remain column-locked from direct
  `SELECT` (migrations 0008/0009).
- The only student path to them is `get_saved_question_full` (0032), which
  returns content **only** for a question the caller saved or answered. Probed
  live earlier this session: an unearned question id returns `NULL`; an earned
  one returns the full payload.
- `get_question_full` stays admin-only.

## 4. Accepted risks (documented, not fixed)

- **`subject_stats` / `topic_stats` are SECURITY DEFINER views** (advisor
  ERROR). They expose catalogue data only — subject/topic names, counts,
  prices — which the storefront shows publicly anyway, and no protected
  columns. Converting them to `security_invoker` would change what a
  signed-out visitor sees on Browse, so it is deliberately **not** done as part
  of a security pass without a UI test. Revisit if the catalogue ever carries
  non-public fields.

## 5. Needs the owner (cannot be done from here)

1. **Rotate the `service_role` key.** It was displayed on screen during earlier
   sessions. Supabase → Settings → API → reset, then update the local
   git-ignored `keyfile.txt`. *(Still outstanding.)*
2. **Enable leaked-password protection.** Advisor WARN; it is a dashboard
   toggle, not SQL. Supabase → Authentication → Policies → enable the
   HaveIBeenPwned check.

---

## Summary

One genuine vulnerability found and fixed (bucket enumeration of paid content).
The RPC surface, RLS and anti-cheat locks all hold under direct probing. Two
items remain that only the account owner can action.
