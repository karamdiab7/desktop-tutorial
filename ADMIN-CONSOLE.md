# Admin Console — operations runbook

How `Admin Console.dc.html` works, what each tab writes to, and the steps to
get it live. Written so a future session (or a new maintainer) can pick up
without re-deriving anything.

## Access & gating

The console is admin-only. On load, `resolveRole()` reads the signed-in user's
role straight from `public.profiles` (via `RecallAuth.authedFetch`) and only
unlocks for `role = 'admin'`. There is **no** localStorage bypass — setting
`recall-role` in the browser does nothing.

States the gate can show:
- **Checking access…** — while the profile role is being fetched.
- **Sign in** — no Supabase session; links to `Auth.dc.html`.
- **Not an admin** — signed in, but `role <> 'admin'`; links to the dashboard.

### Granting admin
Run once, as the user you want promoted (or by service role):
```sql
update public.profiles set role = 'admin' where email = 'you@example.com';
```
The `guard_profile_role` trigger blocks users from self-promoting, but an
existing admin (or a service-role/SQL call with no `auth.uid()`) may set it.

## Migrations this console depends on

Apply in order against the live project (`ylvioepdnlzkmhnsvnxs`):

| Migration | Why it's needed |
|---|---|
| `0009_column_lockdown.sql` | (already live) hides `correct` / `explanation_blocks` / `wrong_why` from direct REST reads — anti-cheat. |
| `0012_admin_list_questions.sql` | SECURITY DEFINER RPC `admin_list_questions()` so an admin can bulk-read those locked columns for the editor. |
| `0013_profile_suspended.sql` | adds `profiles.suspended` so Accounts can suspend/restore. Console falls back gracefully if not yet applied. |

## What each tab reads and writes

| Tab | Reads | Writes |
|---|---|---|
| **Questions** | `admin_list_questions()` RPC (full rows incl. locked columns) + `subjects` + `topics` | `questions` (insert / update / delete / bulk status / bulk move); auto-creates rows in `topics` when a new topic name is used |
| **Pricing** | `subjects` (`price_cents_monthly`, `price_cents_weekly`, `active`) | `subjects` — Save PATCHes each row (dollars→cents), Add inserts, Remove deletes (with a question-count-aware confirm) |
| **Lectures** | `lectures` (joined to subject name) | `lectures` — full CRUD; status maps Draft/In review/Published ↔ `draft`/`in_review`/`published`; duration mm:ss ↔ `duration_sec` |
| **Accounts** | `profiles` (all rows, admin RLS) | `profiles` — Approve sets `role='creator'`; Suspend/Restore toggles `suspended` |

### Known localStorage-only bit
The **bundle discount %** on the Pricing tab persists to `localStorage`, not the
DB — there is no column for it yet. It's cosmetic until checkout is built. If it
needs to drive real pricing, add a settings table / column and wire `setBundle`.

## Explanation block schema

`questions.explanation_blocks` is an ordered JSONB array. Three block types,
all rendered by both the student `Question Bank.dc.html` and the admin editor:

```jsonc
{ "type": "text",  "value": "…" }
{ "type": "image", "src": "…", "caption": "…" }
{ "type": "table", "title": "…", "headers": ["…"], "rows": [["…","…"]] }
```

The editor supports inline table editing (title, header/body cells, add/remove
row & column, header-row toggle). `blockKeep()` drops any block with no real
content on save, so empty blocks never persist.

### Image storage caveat
Images are currently stored **inline as base64 data-URIs** inside the row. That
works but bloats every row and every query. Before scaling, move uploads to
Supabase Storage and store a URL instead (touch `onQFile` / `onExpFiles` /
`readFile`).

## Importing questions

Pipeline lives in the `mcq-import` skill. Two entry points:
- **MCQology session JSON** (fast path): `mcqology_json_to_admin.py` — converts
  a captured session straight to the admin schema, tables and figures included.
- **PDF exports**: the extract/merge scripts in the same skill.

Before loading into the DB, run the pre-load QA gate:
```bash
python .claude/skills/mcq-import/scripts/pre_load_qa.py data/imports
```
It reports missing/invalid answers, empty stems, malformed tables, and
duplicate stems across the whole batch. Fix HIGH/MED findings before loading.

### Staged batch (as of this branch)
`data/courses/<course>/<topic>/questions.admin.json` holds **399 questions
across 7 topics** under
subject **Internal Medicine** (`7cece2df-7fd8-49e8-87ef-75e56c6ae4fc`):
Rheumatology 52, Nephrology 49, Infectious Disease 26, Cardiology 92,
Respiratory 73, Gastrointestinal 87, Others 20. All passed QA.

**Best way to load (any batch, cheap + repeatable):** run the local loader —
`python data/imports/load_questions.py` with `SUPABASE_SERVICE_KEY` set. It is
file-driven (auto-creates subjects/topics by name, upserts every
`questions.admin.json` under `data/courses/`), so future batches need zero code
changes — just drop the new
files in and re-run. The question bytes go straight from disk to the database,
never through an AI context, which is what kept the earlier chat/agent-based
loads hitting token and usage limits. `--dry-run` validates without touching
the DB. This is the recommended method; the SQL files below are fallbacks for
when only the Supabase SQL editor is available.

**One-shot SQL load:** `data/imports/load_internal_medicine.sql` is a single
idempotent transaction that creates the subject + 7 topics (if missing) and
upserts all 399 questions (`on conflict (id) do update`). Run it directly —
no MCP round-trips needed:
```bash
psql "<session-pooler-conn-string>" -f data/imports/load_internal_medicine.sql
# or paste it into the Supabase SQL editor
```
Regenerate it from the admin.json files with `scratchpad/build_load_sql.py`
if the batch changes. At the time of writing ~24 rheumatology rows are already
loaded; re-running the file is safe (upsert) and brings the rest in.

Per the product owner's rule: **filename = topic/subject** (not the internal
MCQology `session_id`), and `internalMINIOSCE` is a **separate subject** from
Internal Medicine.

## Still open

- [ ] Resume the DB load for the remaining ~375 staged questions.
- [ ] Apply migrations 0012 and 0013 to the live project.
- [ ] Browser smoke-test of all five tabs signed in as a real admin.
- [ ] Stage the remaining sessions (internalMINIOSCE subject, Endocrinology,
      Hematology).
- [ ] (Scale) move question images from base64 to Supabase Storage.
- [ ] (Scale) server-side search + pagination for the question list.
