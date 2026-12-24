# Master Spec Amendments

The master specification (`Ma3aya_Project_Specification.pdf`, Drive folder "ma3aya specification") is a fixed PDF
with no editable source. Every approved change to it is recorded here; **where the two disagree, this file wins.**

**Owner:** Merna · **Last update:** 2026-12-23

| # | Master spec | Original text | Amended to | Decision | Status |
|---|---|---|---|---|---|
| A1 | §4.1 AI CV Analyzer | "Accepts PDF/DOCX, English only" | Accepts **PDF, DOCX, PNG or JPG** (max 5 MB), English only. Scanned PDFs and images are read with OCR (Tesseract, English). Other image types (HEIC, WEBP…) are rejected | SUP-5 (supervisor, 2026-12-21) · CV D22 | Implemented in PR #8 (merged 2026-12-24). OCR thresholds (confidence 80, low quality above 0.30 uncertain or under 30 words) finalised in PR #11 (D30) |
| A2 | §4.1 CV Score table | "GitHub Link Presence — 20" | **Public code profile link (GitHub, GitLab or Bitbucket) — 20**. The other criteria and all weights are unchanged | CV R1 (Merna, 2026-12-23) | Approved; to be implemented by Nayera |
| A3 | §4.4 Component 1 | "real ML: classifier trained on the Kaggle 'College Student Placement Factors' dataset → General Employability" | General Employability is **rule-based** in this release (`score_type: rule_based`, `ml_component: not_deployed`). The Random Forest is trained and evaluated offline only, as an evaluation artifact | SUP-1 (supervisor, 2026-12-21) · readiness D-C1 | Implemented |
| A4 | §4.4 Final formula | "α = 0.70, β = 0.30 (initial defaults, to be recalibrated with real data during implementation)" | Unchanged values, kept as provisional defaults. Recalibration with industry experts is planned for next term (`docs/readiness/validation_plan.md`) | SUP-6 (approved as defaults) · C28 (calibration postponed, needs the supervisor's confirmation) | Defaults implemented; calibration postponed |
| A5 | §4.4 Cold-start rule + §5 Mentor "Onboarding diagnostic assessment for students with no CV yet" | Assessment for students with no CV; score shown once a real CV is analyzed | The Diagnostic Assessment is **offered to every student who chose a track**, with or without a CV, and can be postponed. The Employability Score appears only when **both** an analyzed CV (with a CV score) **and** a completed assessment exist; otherwise a guidance screen with the next step is shown | SUP-4 (supervisor, 2026-12-21) · readiness D-C6, D-C10 | Implemented |
| A6 | §6 Tech stack: Embeddings | "all-MiniLM-L6-v2 (sentence-transformers)" | **BAAI/bge-m3**, computed locally | AI Mentor override (Rahma) | In PR #10 |
| A7 | §5 AI Mentor Knowledge Base | "8 topics × 10 entries, 80 total to start" | **114 entries across 10 topics** | AI Mentor override (Rahma) | In PR #10 |

## Not amendments (deferred decisions)

SUP-2 (CGPA), SUP-3 (ML in the score), SUP-7 (synthetic dataset) and SUP-8 (market demand) are deferred. The master
spec text stays as written; this release keeps the behaviour recorded in `docs/readiness/readiness_spec.md` (C27).
