# PRISMA 2020 checklist

Reporting checklist for the survey, after Page et al., "The PRISMA 2020 statement" (BMJ 2021;372:n71).
Item topics are paraphrased. Section numbers are those of the manuscript of 16 December 2026.
"Not applicable" marks items written for reviews of the effects of interventions, which this survey
of methods is not; the reason is given each time.

| Item | Topic | Where reported, or why it does not apply |
|---|---|---|
| 1 | Title identifies the report as a systematic review | Title ("A systematic survey") |
| 2 | Structured abstract | Abstract: sources, number of records and studies, how they were coded and validated, limits of the search, main results. Not structured under headings; the journal asks for a single paragraph |
| 3 | Rationale | Section 1 |
| 4 | Objectives or questions | Section 3.1 (RQ1 to RQ5) |
| 5 | Eligibility criteria | Section 3.3; `taxonomy_codebook.md` (exclusion reasons E1 to E5) |
| 6 | Information sources and dates | Section 3.2, Table 1 |
| 7 | Full search strategies | Supplementary material S1; `search_queries.txt`, `scopus_queries_to_paste.txt` |
| 8 | Selection process | Section 3.3 (AI-assisted screening of titles and abstracts, records overruled by the authors); Section 3.5 (blind coding of a sample by two authors); `ai_screening_task.md`, `ai_assisted_workflow.md` |
| 9 | Data collection process | Sections 3.3 and 3.4: one reading by an AI assistant from titles and abstracts; no full text was read for the counts |
| 10a | Outcomes for which data were sought | Not applicable as worded: no outcomes of interventions. The items coded are in item 10b |
| 10b | Other variables | Section 3.4: category, primary role, mechanisms (role R3), application domain, algorithm families (by pattern), document type |
| 11 | Risk of bias in the included studies | Not assessed study by study. Section 11.3 reports what titles and abstracts say about evaluation (benchmarks, repeated runs, statistical tests, code); Section 3.8 states this limit |
| 12 | Effect measures | Not applicable: no effect of an intervention is estimated |
| 13a | Eligibility of studies for each synthesis | Section 3.4 (unit of analysis and the denominator of each count) |
| 13b | Preparation of the data | Section 3.3 (merging and de-duplication); Section 3.5 (labels replaced after validation) |
| 13c | Tabulation and display | Tables 4, 5 and 8; Figs. 1 and 2 |
| 13d | Synthesis methods | Counts and shares by category, family and role; narrative synthesis by role (Sections 5 to 10). No meta-analysis |
| 13e | Exploration of heterogeneity | Not applicable: no pooled estimate. Differences between tasks are described in Section 5 (Table 6) |
| 13f | Sensitivity analyses | Section 3.6 (search); Section 3.5 (labels, reference); Section 4.4 (the most prolific group kept apart); Section 3.4 (secondary studies) |
| 14 | Reporting bias | Not assessed with a formal method. Section 11.3 (reporting in abstracts) and Section 3.8 |
| 15 | Certainty of the evidence | Not graded with a formal scheme. Section 3.5 gives the accuracy of the labels by stratum; Table 10 grades the basis of each open problem |
| 16a | Results of the search and selection, flow diagram | Table 1, Fig. 1, Section 3.3 |
| 16b | Studies that seem to meet the criteria and were excluded | `excluded_studies.csv` lists every excluded record with its reason; Section 3.3 names the records on which the authors overruled the assistant |
| 17 | Characteristics of the studies | `included_studies.csv`; Table 7 for representative studies |
| 18 | Risk of bias in each study | Not applicable: see item 11 |
| 19 | Results of individual studies | Sections 6 to 10 report the published results of the studies discussed; no summary statistic per study |
| 20a | Characteristics of the contributing studies, per synthesis | Section 4 |
| 20b | Results of the syntheses | Sections 4, 5 and 11.1 |
| 20c | Causes of heterogeneity | Not applicable: see item 13e |
| 20d | Results of the sensitivity analyses | Sections 3.5, 3.6 and 4.4 |
| 21 | Reporting biases | Not applicable: see item 14 |
| 22 | Certainty of the evidence, per outcome | Not applicable: see item 15 |
| 23a | Interpretation in the context of other evidence | Section 11 |
| 23b | Limitations of the evidence | Sections 3.8 and 11.3 |
| 23c | Limitations of the review process | Sections 3.5, 3.6 and 3.8 |
| 23d | Implications | Sections 11.6 and 12 |
| 24a | Registration | **To complete by the authors** (see the note at the head of `review_protocol.md`) |
| 24b | Protocol | `review_protocol.md` |
| 24c | Amendments to the protocol | `review_protocol.md`, section 13 |
| 25 | Support | Funding statement of the manuscript |
| 26 | Competing interests | Declaration of competing interest; Section 3.8 (author involvement) |
| 27 | Availability of data, code and other materials | Data availability statement; this repository |
