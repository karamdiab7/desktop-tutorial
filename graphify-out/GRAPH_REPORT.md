# Graph Report - .  (2026-07-16)

## Corpus Check
- Large corpus: 350 files � ~3,461,039 words. Semantic extraction will be expensive (many Claude tokens). Consider running on a subfolder.

## Summary
- 374 nodes · 565 edges · 59 communities (40 shown, 19 thin omitted)
- Extraction: 94% EXTRACTED · 6% INFERRED · 0% AMBIGUOUS · INFERRED: 35 edges (avg confidence: 0.84)
- Token cost: 363,722 input · 0 output

## Community Hubs (Navigation)
- Support Page Framework
- App Pages & Auth Shell
- Question Import Schema
- Supabase Tables & Pages
- Image Slot Component
- MCQology JSON Converter
- Initial DB Schema
- Supabase Client Auth
- MCQ Dedupe & Split
- PDF Question Extractor
- Internal Medicine Batch Load
- Table Merge Utilities
- Question Loader Script
- Image Upload Script
- Auth Triggers & RLS
- Protected Lectures Flow
- Seed SQL Generator
- Content Protection RPCs
- Table Page Cropper
- Pre-load QA Check
- MCQ Validator
- Session Progress Table
- Catalog Stats Views
- Bundle Pricing Logic
- Pill CTA Button
- Logo Concepts
- MCP Supabase Config
- Profile Suspension
- Accounts Tab
- Import Limitations
- Question Bank Flow
- Archived Home Page
- Home Page
- Repo README
- Column Lockdown SQL
- Profile Suspended SQL

## God Nodes (most connected - your core abstractions)
1. `ImageSlot` - 20 edges
2. `777Uni Demo → Real Data Conversion Plan` - 18 edges
3. `Cupertino Design System README` - 13 edges
4. `MCQ Import Skill Pipeline` - 12 edges
5. `Question Bank Runtime Page (question-answering engine)` - 11 edges
6. `ExplParser` - 10 edges
7. `public.profiles` - 10 edges
8. `public.subjects` - 9 edges
9. `createRuntime()` - 9 edges
10. `walkChildren()` - 8 edges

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
- **Pages composing the AppHeader component via <dc-import>** — account_dc_component, auth_dc_component, browse_dc_component, create_test_dc_component, dashboard_dc_component, home_dc_component, home_classic_archived_dc_component, appheader_dc_component [EXTRACTED 1.00]
- **Registered-vs-locked subject gating applied across pages** — design_updates_registered_vs_locked_gating, create_test_dc_component, browse_dc_component, dashboard_dc_component [EXTRACTED 1.00]
- **RecallAuth-mediated authenticated fetch flow across pages** — supabase_client_module, auth_dc_component, admin_console_dc_component, account_dc_component, browse_dc_component [INFERRED 0.85]
- **Shared 'recall-subject' localStorage hand-off across pages** — my_courses_dc_component, practice_dc_component, programfunnel_dc_component, question_bank_dc_component, saved_dc_component, search_dc_component [INFERRED 0.90]
- **Shared 'recall-program' (university/major/year) localStorage state** — my_courses_dc_component, payment_dc_component, practice_dc_component, programfunnel_dc_component, question_bank_dc_component [INFERRED 0.90]
- **Practice set finish → Results summary → Performance analytics pipeline** — question_bank_dc_component, results_dc_component, performance_dc_component [INFERRED 0.90]

## Communities (59 total, 19 thin omitted)

### Community 0 - "Support Page Framework"
Cohesion: 0.08
Nodes (43): boot(), collectProps(), compileAttr(), compileTemplate(), contentKey(), createComponentFactory(), createExternalModules(), createHelmetManager() (+35 more)

### Community 1 - "App Pages & Auth Shell"
Cohesion: 0.09
Nodes (34): Account page Component class, Admin Console Component class, guard_profile_role trigger, resolveRole() admin gate, AppHeader Component class, Auth page Component class, Browse page Component class, Backend build milestones M1-M6 (+26 more)

### Community 2 - "Question Import Schema"
Cohesion: 0.07
Nodes (30): admin_list_questions() RPC, Questions tab logic, explanation_blocks JSONB schema, Question images stored as base64 data-URI (scale caveat), Admin internal question schema (DB contract), convertOne() friendly-to-admin converter, Import/friendly question schema, M4 - Question import pipeline milestone (+22 more)

### Community 3 - "Supabase Tables & Pages"
Cohesion: 0.17
Nodes (28): Cupertino Design System README, Supabase `enrollments` table, Supabase `profiles` table, Supabase `questions` table, Supabase `session_progress` table, Supabase `subject_stats` view, Supabase `subjects` table, Supabase `topics` table (+20 more)

### Community 4 - "Image Slot Component"
Cohesion: 0.18
Nodes (6): getSlot(), ImageSlot, load(), save(), setSlot(), toDataUrl()

### Community 5 - "MCQology JSON Converter"
Cohesion: 0.17
Nodes (13): convert(), ExplParser, fallback_correct_from_explanation(), finalize_table(), html_to_text(), main(), match_score(), norm_src() (+5 more)

### Community 6 - "Initial DB Schema"
Cohesion: 0.26
Nodes (18): public.attempt_items, public.attempts, public.custom_tests, public.enrollments, public.lectures, public.majors, public.profiles, public.questions (+10 more)

### Community 7 - "Supabase Client Auth"
Cohesion: 0.26
Nodes (15): authedFetch(), clearSession(), decodeExp(), del(), fullUrl(), get(), getValidToken(), refresh() (+7 more)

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

### Community 16 - "Protected Lectures Flow"
Cohesion: 0.40
Nodes (5): Lectures tab logic, M6 - Protected video milestone, Lectures library -> subject -> player flow, Protected video player pattern, Lectures.dc.html (referenced)

### Community 17 - "Seed SQL Generator"
Cohesion: 0.83
Nodes (3): main(), sql_json(), sql_str()

## Knowledge Gaps
- **44 isolated node(s):** `supabase`, `public.session_progress`, `trg_session_progress_updated`, `public.profiles`, `public.topic_stats` (+39 more)
  These have ≤1 connection - possible missing edges or undocumented components.
- **19 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `createExternalModules()` connect `Support Page Framework` to `Image Slot Component`?**
  _High betweenness centrality (0.027) - this node is a cross-community bridge._
- **Why does `load()` connect `Image Slot Component` to `Support Page Framework`?**
  _High betweenness centrality (0.026) - this node is a cross-community bridge._
- **Why does `createRegistry()` connect `Support Page Framework` to `Supabase Client Auth`?**
  _High betweenness centrality (0.020) - this node is a cross-community bridge._
- **What connects `supabase`, `public.session_progress`, `trg_session_progress_updated` to the rest of the system?**
  _44 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Support Page Framework` be split into smaller, more focused modules?**
  _Cohesion score 0.07744107744107744 - nodes in this community are weakly interconnected._
- **Should `App Pages & Auth Shell` be split into smaller, more focused modules?**
  _Cohesion score 0.08912655971479501 - nodes in this community are weakly interconnected._
- **Should `Question Import Schema` be split into smaller, more focused modules?**
  _Cohesion score 0.0735632183908046 - nodes in this community are weakly interconnected._