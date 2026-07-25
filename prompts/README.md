# Prompt files — how to use

Ready-to-run task briefs, saved as files so you never have to paste long
multi-line prompts into a terminal (newlines get treated as Enter and break the
paste). To run one:

```
Read prompts/<name>.md and do everything in it.
```

## Status

| File | What it is | Status |
|---|---|---|
| `fixes.md` | Question Bank resume + Save-to-list, admin enrolment, Course manager | ✅ done |
| `converter-storage.md` | Converter emits Supabase Storage URLs | ✅ done |
| `admin-dashboard.md` | Operator-grade admin console (5 phases) | ✅ done — verified 2026-07-24 (Overview cards/charts/feed/quick-actions, Analytics ranges + hardest questions all present) |
| `student-experience-plan.md` | Progress correctness → subscriptions → programs → clarity → smoothness (5 phases) | 🟡 Phases 1–4 done; **Phase 5 partial** — see `SCORECARD.md` |
| `study-blocks-fix.md` | Kill mega-blocks, fix Unused pool, Dashboard/Saved/Performance | ✅ done |
| `admin-course-control.md` | Topics as a subtab of Courses | ✅ done |
| `student-ia.md` | Information-architecture rebuild (A–E) | ✅ done — all five phases verified against code |
| `graph-figures.md` | Add the ~230 question figures to the graphify graph (vision pass) | 🔴 not run — low priority, costs credits |

## Outstanding (not prompt-file work)

- **Verify on localhost** — the headline test: two consecutive 50 Q **Unused**
  blocks must share **zero** questions. Then Dashboard (course/topic hero),
  Saved (full review), Performance (Practise + Review my mistakes), Admin
  Courses › Topics subtab, and the question Preview.
- **Rotate the Supabase service_role key** — it appeared on screen earlier.
- **3D brain** — waiting on Higgsfield support to restore job
  `aa6079df-67d9-4a49-b44f-68657833cba4`; drop the file at `assets/3d/brain.glb`
  and the hero renders unchanged.
- **Decisions that unblock milestones:** payment provider (M5), video host (M6).
