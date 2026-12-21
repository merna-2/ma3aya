# Decisions & Blockers — Readiness Engine (`readiness-0.3`)

Source of every decision: `docs/readiness/readiness_spec.md` v0.3 §9 (draft) and the master spec. Nothing here records a reply that was not received.


> **Repo status (2026-12-21):** this log was kept in Merna's readiness package and moved here unchanged except for paths
> (`tools/` → `scripts/readiness/`, `data/taxonomy` → `migrations/data/0005_aya_taxonomy`). Sections marked "read, not run"
> describe older backend snapshots. Since then: migrations 0006 (aliases) and 0007 (CV analyzer) exist, `latest_cv_score()`
> and `cv_source` read the CV tables, and D-C12 also applies to CV skills (C23: score, `cv_source` and `cv_level` all come
> from the same analysis). The current, authoritative state is the spec (`docs/readiness/readiness_spec.md`).

## ✅ Confirmed (implemented as-is)
| ID | Decision | Where in code |
|---|---|---|
| D-C1 | Assessment mandatory → `409 NO_ASSESSMENT`; no weight redistribution; no zero for a missing assessment; other features unaffected | `preconditions.py` |
| D-C2 | α = 0.70, β = 0.30 | `config.ALPHA_GENERAL`, `BETA_ROLE_FIT` |
| D-C3 | Label `Employability Score: X/100`; no hiring-probability wording | `response.success_body`, test `test_no_probability_wording_*` |
| D-C4 | Role Fit rule-based | `scoring.role_fit` |
| D-C10 | **T-5 decided 2026-12-16:** precondition order track → assessment → CV → skill data, as the backend already does; first missing gives the code, `missing_prerequisites` lists all | `preconditions.py`, spec v0.3.7 |
| D-C9 | **Demand (Q8) decided 2026-12-15:** demand(track, skill) = share of that track's job postings that require the skill (0–1). A track keeps the default demand until it has ≥ 30 postings; then all its skills are filled at once (partly filled = data error, O-2). When real demand is first used, the Bias Statement gets a new version (O-5: `bfs-0.3` says demand is default) | `taxonomy_csv.load_demand`, `readiness_inputs.demand_from_rows` |
| D-C8 | **Q9 decided 2026-12-15:** roadmap progress does not count toward the Employability Score. Skill level = max(`cv_level`, `assessment_level`); `roadmap_level` and the merged `student_skills.level` are ignored. A student proves a roadmap-learned skill by retaking the assessment or updating the CV. Side effect: the Skill Gap screen (uses merged `level`) can show a skill as met while readiness still lists it as a gap → frontend copy should say readiness counts verified skills only | adapter rule (Phase 5) |
| D-C15 | **cv_source (Nayera's proposal, 2026-12-16):** the success body carries `cv_source: {cv_id, analyzed_at}` (or null) so the UI can say which CV the score uses — the answer to the partial-analysis case (D-C12). Nayera's final statuses: `DONE` / `FAILED` / `PROCESSING`, with `evaluation: complete | partial` on DONE. CV upload error codes (N2): UNSUPPORTED_FILE_TYPE, FILE_TOO_LARGE ({max_mb}), FILE_EMPTY, NO_TEXT_FOUND (scanned_pdf / too_little_text), FILE_PASSWORD_PROTECTED, FILE_CORRUPTED, CV_NOT_ENGLISH | engine `CvSource`, spec §5.2, backend patch update 7 |
| D-C14 | **Posting level (team, 2026-12-16):** stated years of experience decide the level when present (overall experience = the largest figure, lower bound of a range): 0–2 junior, 3–4 mid, 5+ senior; otherwise the title. Applied on v6 as a proposal (`level_changes_v6.csv`, 27 rows) for Ethar to verify; projected after D-C13: backend 6, data_ai 10, devops 13, frontend 7, mobile 4 → still default | Ethar re-tags the dataset |
| D-C14a | **Amendment (Merna, 2026-12-21):** a title with Senior / Sr. / Lead / Principal is always senior; stated years decide only when the title states no level. On v7 minus the duplicate `workable-436F5145F4`: 43 → 31 postings after D-C13 (backend 4, data_ai 7, devops_cloud 12, frontend 3, mobile 2) → still all default | `scripts/readiness/compute_demand.py` (`effective_level`), test `test_senior_title_counts_as_senior_whatever_the_level_says`; Ethar re-tags for v8 |
| D-C13 | **Demand postings filter (team, 2026-12-16):** only `experience_level` entry/junior/mid (senior + unspecified dropped); at most 3 postings per company per track (most recent); the 30-posting threshold (D-C9) counts after both filters. On the v4 file every track falls to 2–8 postings → all stay default | `scripts/readiness/compute_demand.py` (`filter_postings`, `--levels`, `--max-per-company`), 3 new tests |
| D-C12 | **N1 (2026-12-16):** a partially read CV analysis ends DONE with a partial evaluation and no overall score; readiness uses the latest analysis whose overall score is not null | `latest_cv_score()` docstring in the backend patch, spec v0.3.8 |
| D-C11 | **U-1…U-4 decided by Mayada (2026-12-16):** no track → `409 TRACK_SELECTION_REQUIRED`; unknown → `404 TRACK_NOT_FOUND`; inactive → `409 TRACK_NOT_SUPPORTED`; `missing_prerequisites` = names; empty details `{}`; `track_id` in details when known. These are the spec's shapes, so the backend route now passes the engine's errors through unchanged | backend patch update 2, spec v0.3.8 |
| D-C7 | **I-4 (track part) decided 2026-12-15:** no track → `409 TRACK_SELECTION_REQUIRED` (the code already in the backend and its tests); `TRACK_NOT_FOUND` 404 and `TRACK_NOT_SUPPORTED` 409 kept for their own, different cases — never as replacements for it | `preconditions.py`, spec v0.3.3 |
| D-C5 | Error envelope `{success, error:{code,message,details}}` | `response.error_body` |
| D-C6 | **T-1 resolved, option (a):** the Diagnostic Assessment is offered to **every** student with a track, including students who uploaded a CV; it can be postponed, but the score appears only after it is completed | no code change (precondition already enforces it) |

## 🟡 Provisional (implemented, clearly tagged in `config.py`, changeable without touching the engine)
| ID | Value | Pending |
|---|---|---|
| D-P1 | General weights 0.40 / 0.30 / 0.30 — provisional initial weights, not research-derived | calibration (master §13) |
| D-P2 → ✅ | must/should/nice = 3/2/1 — **confirmed by Aya 2026-12-15**; an alternative group counts as one requirement (mobile_framework: weight 2) | — |
| D-P3 | Default demand 1.0/0.6/0.3, `demand_source: "default"` — stays until a track reaches 30 postings (D-C9) | real job-postings data |
| D-P4 | Level scale 0–3 and its CV/assessment mapping | Q2 (Nayera), Q3 (Mayada) — **the engine only consumes levels; the mapping lives upstream** |
| D-P5 | Gap ranking `w·(1−coverage)` | alignment with Skill Gap API ranking (master §4.2) |
| D-P6 | Double counting documented, not mitigated | Merna, after Q2/Q3 |
| D-P7 | Half-up rounding; strengths ≥ 0.5, max 5; gaps max 5 | — |
| D-P8 | `TRACK_NOT_SUPPORTED` 409, `TRACK_NOT_FOUND` 404, `READINESS_UNAVAILABLE` 503 | Q5 (Mayada) |

## ⏳ Pending team confirmation
| ID | Question | Owner | Blocks |
|---|---|---|---|
| Q1 ✅ | Requirement weights 3/2/1 — **confirmed by Aya (2026-12-15)** | Aya | — |
| Q2 ✅ | **Answered by Nayera (2026-12-15), agreed by Merna:** level 1 = skill only mentioned (Skills / Summary / Certifications); level 2 = used in Projects / Experience; never 3 from the CV. Each skill also returns `found_in`. cv_score = int 0–100 from the latest successful analysis, no partial score; no score → analysis `failed`. Images not accepted (P1 → SUP-5); OCR spelling issue (P2) deferred | Nayera | storage still open (S3/S4 with Mayada) |
| Q3 | Are raw assessment answers stored (question, difficulty, correct)? Is StudentSkill derived from them? Are `level 0` rows written for wrong answers? | Mayada | `AssessmentAttempt` adapter; `NO_SKILL_DATA` semantics |
| Q5 | Error codes in the shared list? Success envelope `{success, data}`? `trackId` = `career_code` or int id? Is `trackId` optional (default = student's track)? | Mayada | the FastAPI route |
| Q6 ✅ | **Answered by data (`taxonomy_updated.zip`):** Aya's validator now enforces `is_active` 0/1, ≥1 requirement and a `must_have` per active track, exactly 10 questions per active track, and one `requirement_type` **and** one `target_level` per alternative group | Aya | — |
| Q8 ✅ | **Decided (Aya, 2026-12-15):** `demand_score` = share of the track's postings requiring the skill, 0–1. Aya's validator/DDL now `NUMERIC(4,3)` with `CHECK 0..1` | Aya + Merna | — |
| Q7 | Can the CV schema emit internship experience / project count? (only if SUP-2 approves) | Nayera | ML features |

## ⚖️ Supervisor decisions (none assumed)
| ID | Decision needed | Current state in code |
|---|---|---|
| SUP-1 | Use `general_rule_based` instead of the Random Forest (master §4.4/§6) in this release | `GENERAL_SOURCE = "rule_based"`; response says `score_type: rule_based`, `ml_component: not_deployed`. Any other value raises `NotImplementedError` |
| SUP-2 | RF feature subset; IQ excluded | no ML code written |
| SUP-3 | Whether `general_ml` may feed the final score after evaluation | not deployed |
| SUP-4 | Assessment is mandatory for the score **and offered to all students** (D-C6), which widens master §5 ("for students with no CV yet") | implemented per D-C1/D-C6; supervisor to approve or be informed |

## 🔎 Open items — spec silent; most conservative behaviour implemented, needs a decision
| ID | Situation | Implemented behaviour | Ask |
|---|---|---|---|
| O-1 | Completed attempt with 0 questions (`max_points = 0`) | `InvalidDataError` → 500 (no score invented) | Mayada: can this happen? |
| O-2 | Real demand table missing some required skills, or all-zero demand | `InvalidDataError` (no silent mix with defaults) | Aya/Ethar: coverage guarantee of the demand table |
| O-3 | `target_level` ∉ 1..3, unknown `requirement_type`, duplicate requirement, required skill missing from catalog, cv_score ∉ 0..100 int, unknown difficulty/source | `InvalidDataError` → 500 (extends the §1.1 "data error, never clamp" rule to the other fields in §0 scales) | confirm |
| O-4 | Duplicate StudentSkill rows from the **same** source | highest level (extends "highest across sources") | Mayada: should duplicates exist at all? |
| O-5 | Bias statement says demand values "are currently default estimates" | text is fixed at `bfs-0.3`; when real demand is used the statement must get a new version | Merna: write `bfs-0.4` together with real demand |
| O-6 | §5.3 stale fallback vs §1.1 data errors | data errors → 500 (explicit §1.1 rule); any other exception after preconditions → stale (same student+track) or 503 | confirm |
| O-7 ✅ | resolved: `careers.csv` now has `is_active` (0/1) | loader reads it; anything else → `InvalidDataError`; `0` → `409 TRACK_NOT_SUPPORTED` (tested) | — |
| O-8 | Message copy | §5.4 error messages and §4.1 statement are verbatim. **Spec §5.2 example text says "Backend"; the engine uses the track name "Backend Development"**. Partial-gap and `maintain` messages are provisional English copy (spec shows no example). No Arabic copy yet (spec §0: UI language) | Merna/Nada: final copy + Arabic — ✅ closed by D-C16 (2026-12-21): `docs/readiness/messages_catalog.json` + `messages_ar.md`, neutral Arabic, rendered by the frontend |
| O-9 | Gap/strength list for a group | item shows the representative member's `skill_code` and the group in `alternative_group` | — |

## ⚠️ Conflicts with the Test Plan (`Maaya_AI_Test_Plan_EN_1.pdf`, from UCD-Overview)
| ID | Conflict | Impact | Needs |
|---|---|---|---|
| T-1 ✅ RESOLVED (D-C6, option a) | Test Plan §1 / TC6–7: Diagnostic Assessment is taken **only when no CV is uploaded** and is "not forced" when a CV exists (also master §5: "for students with no CV yet"). D-C1 makes the assessment **mandatory** for the score. | A student who follows TC7 → TC15 (CV + track, no assessment) gets `409 NO_ASSESSMENT`, so **TC15 (High) fails as written**. | **Decided: (a).** Remaining actions: update the UCD note and TC7 (Amina), show the assessment prompt to CV students (Salma — frontend), inform supervisor (SUP-4). |
| T-2 | TC16 expects "no error" when no CV is analyzed; the API returns `409 NO_CV_SCORE` (by design, spec §5.4). | None if the frontend maps 409 + `next_step` to a guidance screen. | Salma (frontend)/Amina: TC16 should check the UI shows guidance, not the HTTP status. |
| T-3 | TC14 expects gaps "in priority order" (Skill Gap formula 0.45/0.35/0.20); the readiness profile orders its gaps by `w·(1−coverage)` (D-P5). | Two screens may list the same gaps in different orders. | Align readiness gaps with the Skill Gap API ranking (D-P5). |
| T-4 | TC15 checks score, general, role fit and bias statement only. | explanation, strengths, gaps, next action, `NO_ASSESSMENT`, `TRACK_NOT_SUPPORTED`, stale and wording rules are untested end-to-end. | Proposed extra cases sent to Amina. |


## 🔍 Findings from Mayada's backend (`backend.zip`, 2026-12-13) — read, not run (FastAPI not installed here; no network)

**Answered by her code**
| Q | Answer in code |
|---|---|
| Q3 ✅ | Per-question results stored in `assessment_question_results` (`question_level` 1–3, `is_correct`) for release ≥ 3; completion = `assessments.submitted_at`; attempt carries `career_id`; legacy attempts without rows → "start a new assessment". Wrong answers still create a `StudentSkill` row with level 0 → `NO_SKILL_DATA` only on pipeline failure (matches spec §1.4). |
| Q5 (part) ✅ | `trackId` = career code string, optional, defaults to the onboarding career (matches spec). Her readiness mock uses `{success: true, data}` for 200 (matches spec). |
| Language ✅ | `student_profiles.language` (2 chars) exists. |

**New conflicts / blockers**
| ID | Finding | Why it matters | Owner |
|---|---|---|---|
| I-1 🔴 | **Two different taxonomies.** Her DB seeds its own catalog (`migrations/data/0002_catalog.json`): 12 careers, 27 skills (kebab-case ids, e.g. `ci-cd`), 93 requirements with `required_level` + `market_demand` 0–1, 35 questions with levels 1–2 only. Aya's taxonomy: 5 careers, 56 skills (snake_case, e.g. `ci_cd`), 85 requirements with `requirement_type` + `alternative_group`, 50 questions easy/medium/hard. Only 8 skills and 3 careers in common; backend shares 5 of 10/20 requirements. Her `career_required_skills` has **no `requirement_type` and no `alternative_group`**, which the engine needs (weights D-P2, groups §2.1). | The engine cannot run on her DB as-is, and the Skill Gap and Readiness screens would be built on different skill lists. | **Aya + Mayada + Merna** — one source of truth |
| I-2 🔴 | **No CV score or CV skill level is stored anywhere** (no table/column). | Every student gets `NO_CV_SCORE`; no 200 is possible until Nayera's CV output is persisted. | Nayera + Mayada |
| I-3 🟠 | `student_skills` is one merged row per skill: `level = max(assessment_level, roadmap_level)`; no CV column/source. **Roadmap progress raises `level`.** | Spec §1.1 uses CV + ASSESSMENT only. Should completing a roadmap item count toward the Employability Score? (new **Q9**) | Merna + Mayada |
| I-4 ✅ (D-C11) | Error contract differs: she uses one code `READINESS_PREREQUISITES_MISSING` (+ `READINESS_PROCESSING`) with `missing_prerequisites` as action keys (`["start_assessment","upload_cv"]`); unknown track → 409 not 404; `details: null` not `{}`. Spec §5 uses `NO_TRACK`/`NO_CV_SCORE`/`NO_ASSESSMENT`/`NO_SKILL_DATA`/`TRACK_NOT_FOUND`/`TRACK_NOT_SUPPORTED` and prerequisite names. | Frontend (Salma) needs exactly one contract. | Merna + Mayada |
| I-5 🟢 | `question_level` 1–3 vs spec difficulty easy/medium/hard. Points are the same (1/2/3) if level ≡ difficulty. Her attempts include all track questions + 3 foundation skills (not 10). | Adapter maps level→difficulty; assessment_score already uses the attempt's own max (C5). Confirm level ≡ difficulty. | Mayada |
| I-6 🟢 | Her mock's bias text is demo copy, not spec §4.1. | Replace with `bfs-0.3` text when wired. | Mayada |

**Integration point:** `app/readiness.py` already checks track → completed assessment → per-question evidence, then returns `503`. That final `raise` is where `build_readiness_input()` + `get_readiness()` go — once I-1 and I-2 are resolved.

## 🔍 Update — `ma3aya-backend-taxonomy.zip` (2026-12-15) — read, not run

| ID | Status | What changed |
|---|---|---|
| I-1 | ✅ **resolved** | Migration `0005_aya_taxonomy` imports Aya's CSVs (byte-identical to `migrations/data/0005_aya_taxonomy/`): `careers.is_active`, `career_required_skills.requirement_type` / `alternative_group` / `catalog_position`, `career_skill_demand`, `question_bank.career_id` / `difficulty` (easy/medium/hard → level 1/2/3). Legacy catalog rows are **kept** (legacy careers set inactive; legacy requirements keep `catalog_position = NULL`). |
| I-5 | ✅ resolved | `difficulty` column now stored; `level` = 1/2/3 from easy/medium/hard (same points as spec §1.3). Assessment = the track's 10 questions in catalog order. |
| I-4 | ✅ resolved (D-C11) — backend patch update 2 returns the spec bodies | Readiness now returns `NO_ASSESSMENT` (matches spec) but `TRACK_SELECTION_REQUIRED` for null **and** unknown **and** inactive tracks (spec: `NO_TRACK` 409 / `TRACK_NOT_FOUND` 404 / `TRACK_NOT_SUPPORTED` 409). `missing_prerequisites` still holds action keys. |
| I-2 | 🔴 open | Still no CV score / CV skill level storage (only `student_profiles.has_cv`). |
| I-3 / Q9 | ✅ decided (D-C8) | Readiness reads `assessment_level` (+ `cv_level` once it exists) and **never** `roadmap_level` or the merged `level`. Verified in `roadmap.py`: marking a step `completed` (a student PATCH, no evidence) sets `roadmap_level = required_level`, i.e. full coverage in one click. |
| **I-7** | ✅ **resolved (2026-12-15)** | Aya changed her DDL/validator to `NUMERIC(4,3)`, `CHECK 0..1` — same range as Mayada's table. No conversion needed. |

**Rule for the adapter (from her schema):** read only `career_required_skills` rows with `catalog_position IS NOT NULL`, ordered by `catalog_position` — exactly what `gap.py` does — otherwise legacy rows (no `requirement_type`) leak into the engine and raise `InvalidDataError`.

## 🔧 Remaining API contract differences (spec v0.3.3 vs Mayada's `readiness.py`) — to unify for Salma
| # | Item | Spec / engine | Backend today | Proposal |
|---|---|---|---|---|
| U-1 | Unknown or inactive `trackId` | `404 TRACK_NOT_FOUND` / `409 TRACK_NOT_SUPPORTED` | `409 TRACK_SELECTION_REQUIRED` for all three | ✅ agreed: backend splits the three cases |
| U-2 | `missing_prerequisites` values | prerequisite names: `track`, `cv`, `assessment`, `skill_data` | action keys: `choose_or_explore_track`, `start_assessment` | ✅ names |
| U-3 | `details` when empty (503, 500) | `{}` | `null` (`ErrorDetail.details` default) | ✅ `{}` across the whole API (Mayada, 2026-12-16): `ErrorDetail` default + `APIError` in patch update 3; 422 validation errors under `details.fields` (patch update 4) |
| U-4 | `details.track_id` | present in 409 bodies | absent | ✅ added when known |
| U-5 | `message` wording | spec §5.4 text | backend's own text | ✅ resolved by the patch: the route passes the engine's messages, i.e. the spec text (legacy-attempt message kept) |
| U-6 | `NO_CV_SCORE`, `NO_SKILL_DATA` | defined | not returned yet (no CV storage) | 🟠 returned by the patch now; `NO_CV_SCORE` for everyone until S3/S4 lands |

## 📊 Job Market Dataset (`report_ar.pdf`, 2026-12-15) → real `skill_demand`
| Finding | Impact on readiness | Proposal |
|---|---|---|
| 74 postings, 65 with a track; every track < 30 (data_ai 26, backend 15, mobile 14, devops_cloud 6, frontend 4); target 150 | too few to replace the default demand: one posting moves frontend demand by 25 points | keep `demand_source: "default"` until a track has ≥ 30 postings (the report's own target) |
| 42% of rows from one recruiting agency (MigrationIT), 20% from one company (Yassir) | not representative (report says so) | add to Bias Statement L4 when real demand is used |
| Alias gaps: `git` (20 postings) and `docker` (19) only match inside compound names; `fastapi` text doesn't match while Flask/Django do; `GitHub Copilot` → git; `hive` → local_storage_offline | under-counts the most demanded skills — **and the same aliases drive Nayera's CV skill extraction**, so CV coverage is also under-counted | Aya fixes aliases before demand is computed and before CV levels are trusted |
| **Q8 proposal:** demand(track, skill) = share of that track's postings that require the skill, a number in 0–1 | fits Mayada's `CHECK (demand_score BETWEEN 0 AND 1)` directly and resolves I-7 without a 1–5 scale | Aya + Mayada + Merna to confirm; script to compute it written once the dataset CSV is shared |
| Collection method (scripted one-time pulls) needs team approval; terms reviewed by Ethar | legal/ethical, not technical | Ethar + team |

## 🔤 Aliases update (`taxonomy_updated_1.zip`, 2026-12-15)
Only `skill_aliases.csv` (+32 net) and `load_taxonomy.py` (demand 0–1) changed; skills, requirements, questions, demand rows identical → engine fixtures unaffected (100 tests pass).
| Report issue | Status |
|---|---|
| `git`, `docker`, `fastapi`, `oop`, `statistics`, push notification(s) as standalone words | ✅ added |
| `hive` → local_storage_offline | ✅ replaced by `flutter hive` / `hive database` |
| `performance optimization` → web_performance | ✅ replaced by `web performance optimization` / `page speed` |
| `problem solving` → dsa | ✅ removed (no longer matches anything) |
| `GitHub Copilot` → git | 🟠 **fix in the matcher, not the aliases (Aya, 2026-12-15):** `github` stays a git alias; matchers match the longest phrase first and skip an ignore list (`github copilot`). Proposed: keep the list as data (`skill_ignore_phrases.csv`) so the CV Analyzer and `skills_match.py` share it — Aya + Nayera |
| Flask / Django → fastapi | ✅ **intentional (Aya, 2026-12-15):** the skill is "Python web frameworks"; its demand counts postings for any of them. If misleading in the UI, change the display name, not the `skill_code` |
| mlops, java, php, graphql, angular, c#, .net | ⏸ **scope decision (Aya, 2026-12-15):** kept in `unmapped_skills` with their counts; revisited when every track reaches 30 postings |
| **Follow-ups** | Mayada: migration 0005 already ran, so the DB keeps the old aliases — a new migration must upsert the new ones **and delete** the 3 removed ones (`hive`, `performance optimization`, `problem solving`). Nayera: re-load aliases in the CV Analyzer. Dataset owner: re-run `skills_match.py`. |

## 📊 Job market dataset v4 (`job_postings_final_v4.csv` + report, 2026-12-16)
| Finding | Impact | Action |
|---|---|---|
| 97 postings: data_ai 23, devops_cloud 18, frontend 18, backend 15, mobile 15, unknown 8 | every track < 30 → **default demand stays** (D-C9) | none now; `scripts/readiness/compute_demand.py` fills a track automatically once it reaches 30 |
| Report numbers re-computed from the CSV: shares match (e.g. data_ai/python 21/23 = 91.3%, backend/docker 8/15 = 53.3%) | — | — |
| ⚠️ **CSV ≠ report on Nest.js:** report says the fix moved backend/javascript 2 → 1 and total codes 957 → 956; the CSV still has 2 and 957, and `nest j.s` still sits in `unmapped_skills` of 3 Yassir rows | the shared CSV is the pre-fix version | Ethar: send the post-fix CSV |
| **Market vs default demand differ a lot** (backend preview): auth_jwt must_have but 0/15 postings; fastapi must_have 2/15; python must_have 4/15; docker should_have 8/15; mongodb nice_to_have 7/15 | confirms Bias Statement L4: the default demand does not reflect the market. Small sample (15, 4 from Yassir) → not enough to change requirement types | Aya: revisit `requirement_type` when tracks reach 30 |
| Report proposes a 91-skill taxonomy (+35 skills, 483 aliases), pending Aya | if approved: new migration; e2e `test_catalog…` (expects 56 skills) changes; engine fixtures unaffected unless requirements change | Aya decides |
| Skew: 63/97 senior; mobile from 8 companies, 3 postings > 1 year old | add to Bias Statement when real demand is first used (new `bfs` version, O-5) | later |
| `ai-train=no` on Workable/Lever; Deloitte/Pharos copy conditions | demand ratios are analysis (allowed); the RF trains on Kaggle, never on postings; the postings CSV is **not** copied into this package | keep it that way |

## 🧪 Test Plan rev2 (2026-12-16) — open points touching readiness
| ID | Point | Proposal |
|---|---|---|
| T-5 ✅ | **Decided by Merna (2026-12-16) → D-C10:** order = track → assessment → CV → skill data (the backend's order). Was: error order when CV **and** assessment are missing: spec checks CV first (`NO_CV_SCORE`); backend (with the patch) checks the assessment first (`NO_ASSESSMENT`) because its own checks run before the engine | Merna decides. Proposal: adopt the backend order (track → assessment → CV → skill data) in the spec — no code change; once CV storage exists, add `upload_cv` to `missing_prerequisites` of `NO_ASSESSMENT` |
| T-6 | TC-READY-R4 expects `missing_prerequisites` to contain `cv`; backend sends `upload_cv` (U-2). TC-READY-R2 expects `track_id` in details; backend omits it (U-4) | ✅ U-2/U-4 decided in the test plan's favour — TC-READY-R2/R4 stand as written; the backend patch now matches them |

## 🚧 Blockers
| # | Blocker | Blocks | Severity |
|---|---|---|---|
| T-1 | ✅ resolved (D-C6) — follow-ups: UCD + TC7 update, assessment prompt for CV students | TC15 passes once TC7 is updated | 🟠 follow-ups |
| I-1 | ~~Two taxonomies~~ ✅ resolved by migration 0005 | — | ✅ |
| I-7 | ~~Demand scale~~ ✅ resolved (Q8) | — | ✅ |
| I-2 | No CV score/level stored | no 200 response possible | 🔴 integration |
| B0 | ~~Backend repo not available~~ received as `backend.zip` (2026-12-13) | wiring into the real codebase; DB adapter; route | 🔴 integration |
| B1 | Q3 | assessment adapter, `NO_SKILL_DATA` | 🔴 integration |
| B2 | ~~Q2~~ ✅ resolved — CV levels 1/2 defined | — | ✅ |
| B3 | Q5 | route / envelope | 🟠 endpoint |
| B4 | SUP-1 | presenting this as the spec's Employability Engine in the report/demo | 🟠 delivery |
| B5–B7 | Q1, real demand (+ Q8 scale), Kaggle/SUP-2 | nothing in this build | 🟢 |

The calculation core is **not** blocked: 84 tests pass on the spec fixtures.

## Data notes — job postings v5 (2026-12-16)
- After D-C13 every track < 30 → default demand. 34 undated rows, 3 older than 12 months, `workable-advansys-4ED195BAA4` titled Senior but tagged mid.
- Alias false positives in postings (and potentially CVs): `node`→nodejs_express ("node management", "node based interfaces"), `rest`→rest_api ("rest of technical team"), `charts`→data_viz ("Helm Charts"), `provider`→mobile_state_nav ("cloud provider"). Owner: Aya (aliases / ignore phrases) + Nayera (matcher).
- SUP-8 (supervisor): keep default demand in this build, or relax the seniority filter?
