# Review protocol

Protocol of the review "Evolutionary, swarm and local-search metaheuristics for
ontologies and knowledge graphs: A systematic survey beyond ontology matching".
It follows the PRISMA 2020 statement as far as it applies to a survey in
computer science.

Version of 8 December 2026. This protocol was written down after the first
searches had been run.

> **To complete by the authors.** Passages marked like this one state something
> that only the authors can supply or confirm. Nothing in this file should be
> read as a report that a step has been carried out: the state of each step is
> in the README.

> **To complete by the authors.** State whether the review was registered, and
> if so where.

## 1. Research questions

- RQ1. Which tasks on ontologies and knowledge graphs have been addressed with
  metaheuristics, and in what proportions?
- RQ2. Which algorithm families are used for which tasks?
- RQ3. What roles do semantic structures play in metaheuristic search?
- RQ4. How are the proposed methods evaluated?
- RQ5. Which problems remain open, particularly given embedding-based and
  language-model alternatives?

## 2. Information sources

Two sets of sources are involved, and they must not be confused.

**Subscription databases.** Scopus and the Web of Science Core Collection,
searched by the authors with the queries of Appendix A of the manuscript
(`search_queries.txt`, section 1). The search that counts is that of 8 December
2026. Its results were exported (543 records from Scopus, 398 from the Web of
Science) and merged into the corpus with `scripts/build_corpus.py --add`. On
9 December 2026 the Scopus query was corrected, because two of its terms had
returned nothing (`search_queries.txt`, "Correction of the Scopus query"); the
corrected query returned 579 records, and the 36 that the first export lacked
were added with `scripts/add_export.py`, which keeps the existing keys. The
export files themselves are not redistributed here, because the licences of the
two databases restrict that; every record they contributed is listed, with its
DOI and title, in `included_studies.csv` or `excluded_studies.csv`, and the
column `found_in` names its sources.

**Open sources.** OpenAlex and Europe PMC, queried by `scripts/build_corpus.py`
with the terms of `scripts/appendix_M.txt` (`search_queries.txt`, section 2).
Anyone can repeat this part of the search without a subscription. It searches
titles only, where the subscription databases also search author keywords, and
its coverage differs. Semantic Scholar and DBLP are supported by the script and
were tried on 8 December 2026, but are not sources of this review: the first
refused requests made without an API key and the second put a bot check in front
of its search interface.

The date of each search and the number of records returned by each source are
written to `corpus/search_log.json`. A source that fails during a run is logged
as failed and is not silently omitted.

## 3. Search strategy

A record must contain a term for the semantic structure and a term for a
metaheuristic family. Records with "gene ontology" in the searched fields are
left out at this stage: in that literature the Gene Ontology is mostly an
annotation resource for an unrelated analysis. The exclusion also removes
evolutionary algorithms guided by the Gene Ontology, so it limits the scope of
the review. `--keep-gene-ontology` runs the search without it, which gives the
size of the literature that is left out.

The base terms are those of the manuscript. The extension terms (blocks S+ and
M+) were added on 8 December 2026 to cover local search and further names of the
same families and structures; `--base-query` runs the search without them.

## 4. De-duplication

Records from all sources are merged. Two records are the same publication when
they have the same DOI or, when a DOI is missing, the same normalized title
(lower case, non-alphanumeric characters removed, first 70 characters). Two
records with the same title and two different DOIs are kept apart. The number of
duplicates removed is logged.

## 5. Eligibility

Criteria and exclusion codes E1 to E4 are defined in `taxonomy_codebook.md`,
section 2.

## 6. Screening

1. `classification_rules.py` applies keyword rules to the title and abstract of
   every record. For each record it proposes inclusion or exclusion, with the
   reason code, and for included records a category. The rule that fired is
   recorded. These proposals are a baseline and are not used for any count.
2. An AI assistant reads the title and abstract of every record against the
   written task `ai_screening_task.md` and gives the decision, the reason code,
   the category, the primary role, the mechanisms named in the abstract (role
   R3), the application domain (coupled applications), a one-line reason and a
   flag saying whether title and abstract were enough. The result is
   `ai_screening.csv`. This step was carried out on 8 December 2026
   (`ai_assisted_workflow.md`): 578 records included, 215 excluded.
3. Included records that are another version of an included study (same full
   title and same authors, another DOI: a preprint, a thesis deposit, a reprint)
   are removed with reason E5, keeping the earliest version. Seven records,
   which leaves 571.
4. A person may overrule any decision by filling the `final_*` columns of
   `included_studies.csv` or `excluded_studies.csv`; a human decision always
   counts before the AI label. So far five records have been decided in this
   way, all on 8 December 2026. A conference paper that carries an IEEE notice
   of violation of publication principles was excluded with reason E4. Four
   records that the AI reading had excluded, because their abstracts do not name
   the metaheuristic or the semantic structure, were checked by C. Cola and
   B. Vaduva and included. This leaves 574 included studies.
5. A record that cannot be decided from its abstract (135 records carry the flag
   `ai_sure = no`) is decided from its full text.

The rules in this repository were written on 8 December 2026 from the category
definitions of the codebook. They are not the rules that were used for the
3 December 2026 screening reported in the manuscript, and they have not been
validated. The validation of section 8 is what measures them.

> **To complete by the authors.** Apart from those five records, steps 4 and 5 have
> not been carried out. Until
> they are, and until the validation of section 8 is complete, the counts rest on
> AI labels and must be reported as such. Name the person or persons who decide
> (`screened_by`).

## 7. Coding

Each included study gets one category and one primary role, by the ordered
questions of the codebook (section 4), and optional secondary roles and
mechanisms. Algorithm families are assigned by pattern and are not exclusive.

## 8. Validation of the screening and coding

The reliability of the labels is measured on a stratified random sample that is
coded independently by two people.

- **Sample.** `python3 analysis.py sample --n 160`. Records that are version
  duplicates (E5) are outside the frame: a coder who sees one record alone
  cannot tell that it has a twin. The strata are the seven categories and the
  excluded records, as labelled when the sample is drawn. Allocation is
  proportional to stratum size, with at least five records per stratum, or the
  whole stratum when it has fewer. The seed is fixed and stored with the
  sample, so the draw can be repeated. `--all` codes every record instead of a
  sample. Two samples were drawn. The first (8 December 2026, seed 20261208,
  from 786 records) was shown to the authors with its labels during a
  run-through of the validation tool and is not used (section 13). The sample
  that is coded is the second (10 December 2026, seed 20261210), drawn from the
  631 records that are in neither the first sample nor E5, with
  `--exclude validation_first_sample_2026-12-08/sample_key.csv`.
- **Blind coding.** Each coder receives one sheet with title, abstract, year and
  venue, in a different random order, and the codebook. The sheet shows neither
  the existing label nor the other coder's decisions. The coders do not confer.
- **Independence from the authors' own work.** A record of which a coder is an
  author is coded by the other coder and the adjudicator.
- **Agreement.** Raw agreement and Cohen's kappa between the two coders are
  computed before any discussion, for the inclusion decision, for the label
  (excluded, or the category), for the category among records that both include,
  and for the primary role.
- **Adjudication.** A third person settles each disagreement
  (`validation/to_adjudicate.csv`). The reference label of a record is the label
  on which the two coders agree or, failing that, the adjudicated one.
- **Accuracy of the labels under test.** Against the reference labels:
  precision, recall and F1 for the inclusion decision, for the excluded class
  and for each category, and overall accuracy. Because the sample is stratified
  with unequal fractions, each record is weighted by the size of its stratum
  divided by the number of its records that have a reference label. Intervals
  are 95% percentile intervals from 2000 bootstrap resamples drawn within strata.
  The expected number of mislabelled records in the corpus is derived from the
  accuracy.
- **Report.** `validation_results.csv`. A statistic that cannot be computed is
  written as "n/a" with the reason.

**AI re-check.** Separately from the human validation, the first sample was coded again
on 8 December 2026 by two further instances of the AI model, each working alone
from the codebook (`ai_recheck/`). Their agreement with each other and with the
labels used in the survey measures the stability of the AI labels, and is
reported as such. It is not a substitute for the two human coders.

If the labels under test were themselves decided by one of the two coders, the
comparison is not independent. The sample should be drawn, and coded, before or
apart from the full human screening of section 6.

> **To complete by the authors.** Name coder A, coder B and the adjudicator, and
> state whether either coder used an AI tool while coding (see
> `ai_assisted_workflow.md`).

## 9. Retrieval of full texts

`scripts/build_corpus.py` looks for a copy of every record that may lawfully be
read without payment: the open copies listed by the sources, arXiv, Europe PMC
and Unpaywall. With `--tdm` it also uses publishers' text-mining links, for which
the user's institution must hold a licence. It never circumvents a paywall.

No record is removed because its full text could not be obtained. Such records
are listed in `corpus/records_not_retrieved.csv` with the reason and are reported
in the flow as reports not retrieved.

## 10. Assessment from full texts

> **To complete by the authors.** The assessment of evaluation quality from the
> full texts (research question RQ4) is not part of this repository yet. Its
> items, and the sheet in which they are coded, are to be added here.

## 11. Synthesis

`python3 analysis.py counts` writes the flow counts and the tables behind the
figures (`figures/*.csv`): studies by category, by year, by algorithm family and
category, and by primary role. Each table states how many of its labels were
decided by a person and how many are rule proposals. The corpus is treated as a
census of what the search returned, so no sampling interval is attached to the
counts; their uncertainty is the label error measured in section 8 and the
recall of the search.

## 12. Limits known in advance

- Requiring both term groups in the title favours precision over recall. Studies
  that name their method only in the abstract are missed.
- The Gene Ontology exclusion removes one line of knowledge-guided search.
- Screening on titles and abstracts cannot code experimental protocols.
- Matching on titles can miss duplicates whose titles differ between sources.
- A later run of the search returns a different record list. The record list on
  which decisions are made is fixed once, and its search log is kept.

## 13. Changes to this protocol

| Date | Change |
|---|---|
| 8 December 2026 | First written version. Extension terms S+ and M+ added. Exclusion codes E1 to E4 introduced. |
| 8 December 2026 | Search run. Sources fixed as Scopus, Web of Science, OpenAlex and Europe PMC; Semantic Scholar and DBLP dropped (not reachable as described in section 2). Record list fixed at 793 records. |
| 8 December 2026 | AI-assisted screening added as step 2 of section 6; reason E5 (another version of an included study) introduced; validation sample drawn. |
| 8 December 2026 | AI re-check of the validation sample added (section 8). |
| 15 December 2026 | Validation carried out on the second sample. Blind coding by C. Cola and B. Vaduva in the validation tool (10 to 14 December), 47 disagreements settled by a third assessor without the label (15 December). Results in `validation_results.csv`. The 107 flagged records outside the sample were reviewed with the label visible, one coder each: 9 labels changed, 3 of the changes accepted by the assessor. The reference labels of the sample and the accepted changes are applied to the corpus only by decision of the authors, through the `final_*` columns. |
| 15 December 2026 | By decision of the first author, the 28 labels on which the validation differs from the AI label (25 in the sample, 3 accepted changes among the flagged records) were written to the `final_*` columns (`validation/applied_labels.csv`, `scripts/apply_labels.py`). Corpus now 572 included, 226 excluded. The third assessor was O. Matei; he is an author of three sampled studies and decided the label of one of them (W2468013040), on which the coders had disagreed. Where both coders excluded a record for different reasons (one record), the reason that comes first in the order of the codebook was recorded. The coders' form has no domain field, so the six records they placed among the coupled applications have no domain. |
| 15 December 2026 | The third assessor of the validation was O. Matei. He is an author of three sampled studies and settled the label of one of them (W2468013040), on which the coders had disagreed; the manuscript says so and gives the count of role R2 with the AI label kept. A targeted check was prepared for the groups whose counts the sample could not secure (`validation_tool/prepare_targeted.py`, `validation_targeted_2026-12-15/`): every included record under role R2 (8), in maintenance (15), in graph search and similarity (25) or without an abstract (38), 81 records in all, less the 18 already coded blind in the second sample or decided by a person: 63 records. The two coders code them blind in the validation tool; for the 32 without an abstract they read the publication itself, and the tool records that its link was opened. The coders know what the batch is made of and not the label of any record; 13 of the 63 labels were seen by one coder in the flagged review, and 23 were in the discarded first sample. For a study with an author of this survey among its authors (4 of the 63), that author's answer is not used and that author does not adjudicate it. The batch is not a random sample and no accuracy is estimated from it; its decisions correct labels. Reason: a review of the manuscript asked for it, because the counts of the small categories rest on few validated records. |
| 15 December 2026 | Two sensitivity readings were added (`sensitivity_2026-12-15/`, `scripts/sensitivity_audit.py`). (1) The corrected Scopus query without the "gene ontology" exclusion returned 643 records against 579 with it; of the 64 further records one is in the corpus through Web of Science, and the AI assistant read the other 63 with the task of `ai_screening_task.md`: 43 meet the eligibility criteria (in 35 the Gene Ontology enters the method, in 8 it only analyses the output). (2) The corrected query with both term groups in TITLE-ABS-KEY returned 3223 records, 2644 beyond the primary query, of which 38 are in the corpus and 776 are records of whole proceedings volumes. A stratified random sample (seed 20261215) of 120 of the other 1830 records and 20 of the volumes was read in the same way: 28 of the 120 and none of the 20 meet the criteria, that is 23% (exact 95% interval 16 to 32%), or about 427 (295 to 584) eligible records that the search does not retrieve. Both readings were made by one instance of the assistant, in the conversation in which the manuscript was being revised, and were not checked by a person. By decision of the first author (15 December 2026) the records were not added to the corpus and the remaining records of the broad query are not screened: the eligibility criteria and the search strategy are unchanged, and the manuscript reports the readings as limits of the search. Reason: a review of the manuscript asked that the excluded Gene Ontology records and the broad query be screened or the claims of completeness limited. |
| 15 December 2026 | The label of W2468013040 (Matei and Contraş, 2016) was changed back from coupled applications, role R3, to structures as individuals, role R2, by agreement of the two coders, C. Cola and B. Vaduva (reported by the first author). In the validation sample the two coders had disagreed on it (coder A: structures as individuals; coder B: coupled applications) and the third assessor, who is an author of the study, had settled it as a coupled application; an author cannot adjudicate his own study, so that decision is set aside; the two coders settled the label between them and kept the one given by the assistant and by coder A. Recorded in `validation/later_decisions.csv`, which `scripts/apply_labels.py` applies after `validation/applied_labels.csv`. Counts after the change: structures as individuals 9, coupled applications 250, 322 method studies, role R2 9. The validation statistics (`validation_results.csv`, `validation/confusion_matrix.csv`) are left as computed, with the adjudicated reference for this record. The targeted check of `validation_targeted_2026-12-15/` was drawn before this change and does not contain the record, which both coders had coded blind. |
| 15 December 2026 | Targeted check carried out (`validation_targeted_2026-12-15/coded_labels.csv`, `results.json`, `recheck_2026-12-15.csv`). The two coders coded the 63 records blind in the validation tool (50 and 57 minutes); they agreed on 49 labels (kappa 0.73), a third assessor settled the other 14, and the outcome equalled the AI label for 54 records. No publication link was opened, so the 32 records without an abstract were coded from the title. For the four studies with an author of this survey among their authors the rule of the previous entry was applied: the coders agreed on the three by O. Matei, and for the one by C. Cola only the answer of coder B is used. The nine records on which the outcome differed from the AI label were then re-examined by the two coders, who knew the label; the assistant had pointed out that most of the nine changes conflicted with the codebook. They first returned seven to the AI label and excluded two (W1570052846 and 10.1007_978-3-319-69459-7_11, both as E3), and kept the AI label for these two as well after the assistant pointed to other studies by the same authors on the same method that the corpus includes. All 63 labels therefore stand and the corpus is unchanged. The re-examination is not independent of the AI label and is reported as such. W2145339419 (Rychtyckyj and Reynolds, 2002), excluded as E3 in the validation sample (coder A: maintenance; coder B: excluded; third assessor: excluded), was then returned to maintenance, role R1, by decision of the first author, because three other studies of the same authors on the same method are included under maintenance and a semantic network is one of the three structures of the eligibility criteria (`validation/later_decisions.csv`). Counts after this change: 573 included, 225 excluded (E3: 29), maintenance 16, 323 method studies, role R1 279. The validation statistics are left as computed. |
| 15 December 2026 | A check of the algorithm-family patterns by the two coders was prepared (`family_check_2026-12-15/sample_key.csv`, `sample_info.json`): 60 included studies with an abstract, 40 drawn at random from the 409 to which the patterns assign at least one family and 20 from the 126 to which they assign none (seed 20261215). Each coder answers alone, from title and abstract, whether every assigned family is a method of the study and whether a family of the list is named and was not assigned. The coders see the assigned families: the check is of the patterns and is not blind. Coded the same day by C. Cola and B. Vaduva (`family_check_2026-12-15/answers.csv`): of the 43 family assignments in the 40 studies, 42 are a method of the study and one is only the name of a compared system (marked by one coder; the abstract bears it out); in none of the 60 studies is a listed family named and not assigned. Reason: a review of the manuscript asked how the patterns handle variants and methods that are only mentioned. |
| 16 December 2026 | Checks added in answer to a review, with no change of any label (`scripts/review9_checks.py`). (1) Coupled applications split by what the abstract offers: 34 name a mechanism, 197 have an abstract that names none, 19 have no abstract (`figures/applications_by_evidence.csv`). (2) Validation figures recomputed with the label that the two coders settled for W2468013040 as its reference, beside the figures as computed: 135 instead of 134 of 159 labels correct, weighted accuracy 0.861 [0.808, 0.909] against 0.860 [0.805, 0.907] (`validation/reference_sensitivity.csv`). (3) Families named in the matching studies with the studies of the most frequent Scopus author identifier kept apart (`figures/matching_families_by_group.csv`; base: the 154 matching studies matched to a record of the primary Scopus query, 82 with the identifier). (4) Count corrected: the included studies among the records of the broad Scopus query of 15 December are 451 and not 453. Of the 38 records beyond the primary query that match the corpus, 36 are included studies and 2 are excluded records, and 3 of the 36 are reprints (book chapters, a second journal) of studies that the primary query already returns; 418 + 33 = 451. The share retrieved becomes 51% (44% to 60%) instead of 51% (44% to 61%) (`sensitivity_2026-12-15/coverage_reconciliation.json`). (5) Five secondary studies identified in the corpus by title and through the table of existing surveys (the overview of Xue and Pan 2018 under matching; the reviews of Ferranti et al. 2021, Pardeshi et al. 2024 and Mugwagwa et al. 2023 under ontologies for or about metaheuristics; the chapter of Sajja and Akerkar 2013 among the applications); they stay in the counts, and the manuscript states the unit of analysis and the denominators. A PRISMA 2020 checklist was added (`prisma_2020_checklist.md`); its item on registration is open. |
| 10 December 2026 | Second validation sample. The first sample (8 December, seed 20261208) was used for a run-through of the validation tool by the authors; its answers were not readings of the records, and the run showed the labels under test for most of the sample, so it can no longer be coded blind. No result from it is reported; its export is kept as a test run. A second sample of 160 was drawn from the 631 records that are neither version duplicates (E5) nor in the first sample (seed 20261210, `analysis.py sample --exclude`). The five records added on 9 December are in this frame. The first sample being a stratified random draw from the same frame, the 631 remaining records represent the corpus, and the estimates are reported for them. The records the assistant marked as unsure and that are outside the second sample (107, after leaving out five already decided by a person) are reviewed with the label shown, as before. |
| 9 December 2026 | Scopus query corrected: the terms `"co-evolution*"` and `"meta-heuristic*"` returned nothing in Scopus and were rewritten without the wildcard. The corrected query returned 579 records (543 before). The 36 further records were added to the record list: 31 were already in it from other sources, 5 were new. Record list now 798 records; no existing key or label changed. The 5 new records were screened by the AI assistant (all excluded, E1), and 3 records that gained an abstract from the Scopus export were read again (labels unchanged). The validation sample was drawn on 8 December from the 786 records then in its frame; the 5 new records were outside that frame; since 10 December they are in the frame of the second sample. |
