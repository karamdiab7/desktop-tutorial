# Graph Report - .  (2026-07-18)

## Corpus Check
- 25 files · ~5,237,704 words
- Verdict: corpus is large enough that graph structure adds value.

## Summary
- 396 nodes · 649 edges · 66 communities (47 shown, 19 thin omitted)
- Extraction: 97% EXTRACTED · 3% INFERRED · 0% AMBIGUOUS · INFERRED: 22 edges (avg confidence: 0.82)
- Token cost: 261,969 input · 0 output

## Community Hubs (Navigation)
- Support Page Framework
- Live Student Pages & Data Flow
- Image Slot Component
- Admin Console & Anti-Cheat
- Question Import Schema Briefs
- MCQology JSON Converter
- Supabase Client Auth
- Initial DB Schema
- MCQ Dedupe & Split
- PDF Question Extractor
- Internal Medicine Batch Load
- Table Merge Utilities
- Question Loader Script
- Image Upload Script
- Auth Triggers & RLS
- Lectures Coming Soon
- Figure Hosting Pattern
- Protected Video Plan
- Skill Seed SQL Generator
- Content Protection RPCs
- Paywall Business Rules
- Table Page Cropper
- Pre-load QA Check
- MCQ Validator
- Session Progress Table
- Catalog Stats Views
- Community 30
- Community 31
- Community 33
- Community 34
- Community 38
- Community 40
- Community 41
- Community 51
- Community 52
- Community 53
- Community 54
- Community 60
- Community 61

## God Nodes (most connected - your core abstractions)
1. `ImageSlot` - 20 edges
2. `Create Test Page Component` - 20 edges
3. `Question Bank Runtime Component` - 20 edges
4. `Practice Page Component` - 15 edges
5. `Admin Console Page Component` - 13 edges
6. `ProgramFunnel Modal Component` - 13 edges
7. `Browse Page Component` - 12 edges
8. `Dashboard Page Component` - 12 edges
9. `profiles table (Supabase)` - 12 edges
10. `MCQ Import Skill Pipeline` - 11 edges

## Surprising Connections (you probably didn't know these)
- `Import/friendly question schema` --semantically_similar_to--> `Screenshot-import question JSON schema`  [INFERRED] [semantically similar]
  CLAUDE-CODE-BRIEF.md → IMPORT-GUIDE.md
- `Admin internal question schema (DB contract)` --semantically_similar_to--> `MCQ admin/internal question schema`  [INFERRED] [semantically similar]
  CLAUDE-CODE-BRIEF.md → .claude/skills/mcq-import/SKILL.md
- `MCQ admin/internal question schema` --semantically_similar_to--> `Screenshot-import question JSON schema`  [INFERRED] [semantically similar]
  .claude/skills/mcq-import/SKILL.md → IMPORT-GUIDE.md
- `Figure hosting pattern (Supabase Storage vs base64)` --semantically_similar_to--> `Question images stored as base64 data-URI (scale caveat)`  [INFERRED] [semantically similar]
  IMPORT-GUIDE.md → ADMIN-CONSOLE.md
- `Paywall interstitial component` --semantically_similar_to--> `Paywall.dc.html (referenced)`  [INFERRED] [semantically similar]
  DESIGN-UPDATES.md → CLAUDE-CODE-BRIEF.md

## Import Cycles
- None detected.

## Hyperedges (group relationships)
- **Subject id+name handoff into the Question Bank runtime** — browse_dc_component, search_dc_component, my_courses_dc_component, dashboard_dc_component, practice_dc_component, saved_dc_component, create_test_dc_component, programfunnel_dc_component, question_bank_dc_component [EXTRACTED 1.00]
- **Shared enrollment unlock gating (active + not expired)** — browse_dc_component, search_dc_component, dashboard_dc_component, my_courses_dc_component, create_test_dc_component, practice_dc_component, payment_dc_component, programfunnel_dc_component, account_dc_component, question_bank_dc_component, enrollments_table [EXTRACTED 1.00]
- **Attempt analytics pipeline: Question Bank writes, analytics pages aggregate** — question_bank_dc_component, attempts_table, attempt_items_table, results_dc_component, performance_dc_component, dashboard_dc_component, create_test_dc_component [EXTRACTED 1.00]
- **Pages composing the AppHeader component via <dc-import>** — account_dc_component, auth_dc_component, browse_dc_component, create_test_dc_component, dashboard_dc_component, home_dc_component, home_classic_archived_dc_component, appheader_dc_component [EXTRACTED 1.00]
- **Registered-vs-locked subject gating applied across pages** — design_updates_registered_vs_locked_gating, create_test_dc_component, browse_dc_component, dashboard_dc_component [EXTRACTED 1.00]
- **RecallAuth-mediated authenticated fetch flow across pages** — supabase_client_module, auth_dc_component, admin_console_dc_component, account_dc_component, browse_dc_component [INFERRED 0.85]

## Communities (66 total, 19 thin omitted)

### Community 0 - "Support Page Framework"
Cohesion: 0.08
Nodes (42): boot(), collectProps(), compileAttr(), compileTemplate(), contentKey(), createComponentFactory(), createHelmetManager(), createPseudoSheet() (+34 more)

### Community 1 - "Live Student Pages & Data Flow"
Cohesion: 0.13
Nodes (47): Account Page Component, attempt_items table (Supabase), Attempt persistence on Finish (attempts + attempt_items), attempts table (Supabase), Browse Page Component, Create Test Page Component, custom_tests table (Supabase), Dashboard Page Component (+39 more)

### Community 2 - "Image Slot Component"
Cohesion: 0.17
Nodes (7): getSlot(), ImageSlot, load(), save(), setSlot(), toDataUrl(), createExternalModules()

### Community 3 - "Admin Console & Anti-Cheat"
Cohesion: 0.11
Nodes (26): Admin Console Page Component, guard_profile_role trigger, resolveRole() admin gate, admin_list_questions RPC, Server-verified role gate (profiles.role, recall-role cache), admin_upsert_questions RPC, Anti-cheat column lockdown (answer key unreadable by students), AppHeader Component class (+18 more)

### Community 4 - "Question Import Schema Briefs"
Cohesion: 0.09
Nodes (24): Admin internal question schema (DB contract), Backend build milestones M1-M6, convertOne() friendly-to-admin converter, Import/friendly question schema, M4 - Question import pipeline milestone, Answer-key cross-check guard, Completeness / coverage check, Extraction-integrity checks (5-point) (+16 more)

### Community 5 - "MCQology JSON Converter"
Cohesion: 0.17
Nodes (13): convert(), ExplParser, fallback_correct_from_explanation(), finalize_table(), html_to_text(), main(), match_score(), norm_src() (+5 more)

### Community 6 - "Supabase Client Auth"
Cohesion: 0.23
Nodes (17): authedFetch(), clearSession(), dataUriToBlob(), decodeExp(), del(), fullUrl(), get(), getValidToken() (+9 more)

### Community 7 - "Initial DB Schema"
Cohesion: 0.26
Nodes (18): public.attempt_items, public.attempts, public.custom_tests, public.enrollments, public.lectures, public.majors, public.profiles, public.questions (+10 more)

### Community 8 - "MCQ Dedupe & Split"
Cohesion: 0.19
Nodes (14): label(), main(), norm(), Blend stem similarity with option-set similarity., score(), sig(), crop_flags(), find_question_starts() (+6 more)

### Community 9 - "PDF Question Extractor"
Cohesion: 0.38
Nodes (9): detect_media(), is_chrome(), main(), match_score(), norm(), parse_pdf(), Robust similarity that tolerates abbreviations (e.g. 'SLE' vs     'SLE (Systemi, Return (has_table, figure_candidates). Conservative: we only report     presenc (+1 more)

### Community 11 - "Internal Medicine Batch Load"
Cohesion: 0.33
Nodes (6): Internal Medicine staged batch (399 Qs / 7 topics), mcqology_json_to_admin.py, pre_load_qa.py, data/imports/load_internal_medicine.sql, data/imports/load_questions.py loader, scratchpad/build_load_sql.py

### Community 12 - "Table Merge Utilities"
Cohesion: 0.47
Nodes (4): caption_cut(), norm(), Index where this block's flattened table starts, or None. Located by an     all, toks()

### Community 13 - "Question Loader Script"
Cohesion: 0.67
Nodes (4): api(), ensure_subject(), ensure_topic(), main()

### Community 14 - "Image Upload Script"
Cohesion: 0.67
Nodes (4): ensure_bucket(), main(), req(), upload()

### Community 15 - "Auth Triggers & RLS"
Cohesion: 0.47
Nodes (4): on_auth_user_created, profiles_guard_role, public.guard_profile_role(), public.handle_new_user()

### Community 16 - "Lectures Coming Soon"
Cohesion: 0.50
Nodes (4): Cupertino Design System README, Lectures Page Component ("coming soon"), Decision: honest 'coming soon' instead of a mock lecture player, PillCTA Reusable Pill Button Component

### Community 17 - "Figure Hosting Pattern"
Cohesion: 0.50
Nodes (4): explanation_blocks JSONB schema, Question images stored as base64 data-URI (scale caveat), Figure hosting pattern (Supabase Storage vs base64), Question Bank.dc.html (referenced)

### Community 18 - "Protected Video Plan"
Cohesion: 0.50
Nodes (4): M6 - Protected video milestone, Lectures library -> subject -> player flow, Protected video player pattern, Lectures.dc.html (referenced)

### Community 19 - "Skill Seed SQL Generator"
Cohesion: 0.83
Nodes (3): main(), sql_json(), sql_str()

### Community 22 - "Paywall Business Rules"
Cohesion: 0.67
Nodes (3): Business rules (subscriptions, free trial, expiry), Paywall interstitial component, Paywall.dc.html (referenced)

## Knowledge Gaps
- **41 isolated node(s):** `supabase`, `public.session_progress`, `trg_session_progress_updated`, `public.profiles`, `public.topic_stats` (+36 more)
  These have ≤1 connection - possible missing edges or undocumented components.
- **19 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `Page inventory table` connect `Admin Console & Anti-Cheat` to `Live Student Pages & Data Flow`, `Question Import Schema Briefs`?**
  _High betweenness centrality (0.028) - this node is a cross-community bridge._
- **Why does `createExternalModules()` connect `Image Slot Component` to `Support Page Framework`?**
  _High betweenness centrality (0.024) - this node is a cross-community bridge._
- **What connects `supabase`, `public.session_progress`, `trg_session_progress_updated` to the rest of the system?**
  _41 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Support Page Framework` be split into smaller, more focused modules?**
  _Cohesion score 0.07896575821104122 - nodes in this community are weakly interconnected._
- **Should `Live Student Pages & Data Flow` be split into smaller, more focused modules?**
  _Cohesion score 0.1322849213691027 - nodes in this community are weakly interconnected._
- **Should `Admin Console & Anti-Cheat` be split into smaller, more focused modules?**
  _Cohesion score 0.11076923076923077 - nodes in this community are weakly interconnected._
- **Should `Question Import Schema Briefs` be split into smaller, more focused modules?**
  _Cohesion score 0.09057971014492754 - nodes in this community are weakly interconnected._