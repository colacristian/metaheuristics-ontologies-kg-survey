# Metaheuristics for ontologies and knowledge graphs: review data and code

Reproducibility material for the survey

> C. Cola, O. Matei, B. Vaduva. *Evolutionary, swarm and local-search
> metaheuristics for ontologies and knowledge graphs: A systematic survey beyond
> ontology matching.* Manuscript, 2026.

The repository holds the search queries, the review protocol, the codebook, the
code that builds the record list from open bibliographic sources, the keyword
rules that propose a first screening, and the code for the validation statistics,
the counts and the figures.

## Status on 8 December 2026

Read this before using anything here.

| File | State |
|---|---|
| `search_queries.txt` | Complete. |
| `review_protocol.md`, `taxonomy_codebook.md`, `ai_assisted_workflow.md` | Written. Passages marked "To complete by the authors" are open. |
| `scripts/`, `classification_rules.py`, `analysis.py` | Working code, with a self-test (`tests/test_pipeline.py`). The search was run on 8 December 2026. |
| `corpus/search_log.json`, `corpus/flow_counts.txt` | The search of 8 December 2026 (1,424 records identified, 631 duplicates removed, 793 unique records) and the corrected Scopus query of 9 December 2026, which added 36 records, 31 of them duplicates: 1,460 identified, 662 duplicates removed, 798 unique records. See `search_queries.txt`, "Correction of the Scopus query". |
| `ai_screening.csv`, `ai_screening_task.md` | The AI-assisted screening and coding of the 793 records on 8 December 2026 and of the 5 records added on 9 December 2026 (label and one-line reason per record), and the task text it followed. |
| `included_studies.csv`, `excluded_studies.csv` | The 798 records: 573 included, 225 excluded (state of 15 December 2026, after the two later decisions named at the end of this entry). The 28 decisions of the validation were applied on 15 December 2026 (`validation/applied_labels.csv`, `scripts/apply_labels.py`); 33 decisions are those of the authors and 765 are AI labels. The 765 AI labels have not been confirmed one by one; the validation measures how reliable they are. Before the validation the authors had overruled the AI label on five records: one exclusion (a paper under a publisher's notice of violation) and four inclusions (`screened_by` and `notes` say who and why). Two of the 28 were replaced later the same day (`validation/later_decisions.csv`): the label of a study that its own co-author had adjudicated, and the exclusion of a study on semantic networks whose sister studies are included. |
| `validation/` | The blind coding sheets for two coders: the second sample, 160 records drawn on 10 December 2026 from the 631 records outside the first sample. Coded blind by two of the authors between 10 and 14 December 2026 and adjudicated on 15 December; `coded_labels.csv` holds, for every sampled record, the label under test, the two coders' labels and the reference. The sheets with abstracts and the tool's log are kept by the authors and not redistributed. |
| `validation_first_sample_2026-12-08/` | The first sample (160 records, drawn on 8 December 2026). It was used on 10 December 2026 for a run-through of the validation tool in which the labels were shown, so it can no longer be coded blind. No result from it is reported. |
| `validation_results.csv` | Agreement between the two coders and accuracy of the AI labels against the adjudicated reference, written by `python3 analysis.py validate` on 15 December 2026: inclusion kappa 0.69, label kappa 0.63, label accuracy 0.86 (95% interval 0.81 to 0.91). |
| `validation/confusion_matrix.csv` | Labels under test against the adjudicated reference, as counts in the sample (written by `python3 analysis.py validate`). |
| `validation_targeted_2026-12-15/` | A targeted check of 15 December 2026, coded blind by the two coders the same day (`coded_labels.csv`, `results.json`: the outcome equalled the AI label for 54 of 63; the other nine were re-examined with the label known and kept, `recheck_2026-12-15.csv`; the corpus is unchanged): the 63 included records under role R2, in maintenance, in graph search and similarity, or without an abstract, that no person has coded yet. `targeted_key.csv` says why each record is in the batch. Not a random sample. |
| `sensitivity_2026-12-15/` | Two AI readings of 15 December 2026 that measure what the search leaves out, **not** part of the corpus and not checked by a person: the 63 Scopus records removed by the "gene ontology" exclusion (`gene_ontology_records.csv`: 43 meet the criteria) and a random sample of 140 records that Scopus returns when both term groups may be anywhere in title, abstract or keywords (`broad_search_sample.csv`: 28 of 120 non-proceedings records meet the criteria). `python3 scripts/sensitivity_audit.py` prints the estimates and writes `summary.json`. |
| `ai_recheck/` | A second and third AI reading of the first validation sample (8 December 2026). A stability check of the AI labels; **not** the human validation. |
| `figures/` | Tables and figures computed from the AI labels. |

Three further points.

- The record list of 8 December 2026 merges four sources: Scopus and the Web of
  Science Core Collection (searched and exported by the authors) and OpenAlex and
  Europe PMC (searched by `scripts/build_corpus.py`). Semantic Scholar and DBLP
  were tried on the same day and are not part of the corpus: Semantic Scholar
  refused requests made without an API key, and DBLP answered with a bot check,
  which the script does not go around.
- An earlier version of the manuscript reports counts from a search of
  3 December 2026 (600 records, 466 studies). The record list and the labels of
  that search were not kept and are not in this repository. The counts of this
  repository replace them.
- The keyword rules in `classification_rules.py` were written for this
  repository. They are not the rules of the 3 December 2026 screening, and their
  accuracy has not been measured yet.

## Which file reproduces which table or figure

Numbers of the manuscript as of 16 December 2026. Commands are run in this folder.

| In the manuscript | File | Written by |
|---|---|---|
| Table 1, search results; Fig. 1, flow of records | `corpus/search_log.json`, `corpus/flow_counts.txt`, `figures/flow_counts.csv` | `scripts/build_corpus.py`, `scripts/add_export.py`, `python3 analysis.py counts` |
| Table 2, validation sample by stratum; agreement and accuracy in Section 3.5 | `validation/sample_info.json`, `validation_results.csv`, `validation/confusion_matrix.csv`, `validation/coded_labels.csv`; `validation/reference_sensitivity.csv` for the figures with the coders' label of W2468013040 as its reference | `python3 analysis.py validate`; `python3 scripts/review9_checks.py` |
| Labels changed after the validation (Section 3.5) | `validation/applied_labels.csv`, `validation/later_decisions.csv` | `python3 scripts/apply_labels.py`, then `python3 classification_rules.py` |
| Targeted check (Section 3.5) | `validation_targeted_2026-12-15/results.json`, `coded_labels.csv`, `recheck_2026-12-15.csv` | `validation_tool/prepare_targeted.py` for the batch; the answers are those of the coders |
| Stability of the AI reading (Section 3.3) | `ai_recheck/results.csv` | the two re-readings in `ai_recheck/`, statistics as for the validation |
| Gene Ontology records (Section 3.2) and audit of the broad Scopus query (Section 3.6) | `sensitivity_2026-12-15/summary.json`, `gene_ontology_records.csv`, `broad_search_sample.csv` | `python3 scripts/sensitivity_audit.py` (with `--check` it also redraws the sample from the Scopus exports); the included studies among the records of the broad query (451) are in `sensitivity_2026-12-15/coverage_reconciliation.json`, written by `python3 scripts/review9_checks.py` |
| Scopus variations of 4 December (Section 3.6) | `search_queries.txt`, `scopus_queries_to_paste.txt` | counts read off Scopus by the authors |
| Table 3, existing surveys | compiled by hand; the survey queries are in `search_queries.txt` | |
| Fig. 2, studies per year | `figures/studies_by_year.csv`, `figures/studies_per_year.pdf` | `python3 analysis.py counts`, `python3 analysis.py figures` |
| Table 4, studies by category | `figures/studies_by_category.csv` | `python3 analysis.py counts` |
| Table 5, algorithm families by category | `figures/families_by_category.csv`; the patterns are `FAMILIES` in `classification_rules.py` | `python3 analysis.py counts` |
| Check of the family patterns by the coders (Section 4.3) | `family_check_2026-12-15/sample_key.csv`, `sample_info.json`, `answers.csv` | filled in by the two coders |
| Concentration of authorship (Section 4.4) | `figures/authors_by_category.csv`; `figures/matching_families_by_group.csv` (families named in the matching studies, with the studies of the most frequent Scopus author identifier kept apart); the counts by identifier need the Scopus export, which is not redistributed | `python3 analysis.py describe`; `python3 scripts/review9_checks.py` |
| Roles (Section 5) | `figures/studies_by_role.csv` | `python3 analysis.py counts` |
| Tables 6 and 7, design choices and representative studies | compiled by hand from the studies cited in them | |
| Table 8, mechanisms and domains of the coupled applications | `figures/mechanisms_role_R3.csv`, `figures/applications_by_domain.csv`, `figures/applications_by_evidence.csv` (mechanism named, abstract that names none, no abstract) | `python3 analysis.py counts`; `python3 scripts/review9_checks.py` |
| What the abstracts report on evaluation (Section 11); document types | `figures/abstract_cues.csv`, `figures/document_types.csv` | `python3 analysis.py describe` |
| Table 9, OAEI Anatomy results | the result pages of the track, linked under the table | |
| Table 10, open problems | written by hand; the counts it cites are those of Sections 4 and 11 | |
| Search strings (supplementary material S1 of the manuscript) | `search_queries.txt`, `scopus_queries_to_paste.txt` | |
| PRISMA 2020 checklist (Section 3) | `prisma_2020_checklist.md` | written by hand |

`python3 tests/test_pipeline.py` checks that the study files, the counts and the validation files agree with each other.

## Contents

```
README.md
search_queries.txt         every query, for the subscription databases and the open sources
review_protocol.md         questions, sources, eligibility, screening, validation, synthesis
taxonomy_codebook.md       categories, roles R1-R4, mechanisms, exclusion codes, columns
ai_assisted_workflow.md    where an AI system was used and where it was not
ai_screening.csv           AI-assisted screening: decision, reason, category, role, mechanism, domain per record
ai_screening_task.md       the task text that the AI-assisted screening followed
included_studies.csv       records counted as included, with rule proposal, AI label and human decision
excluded_studies.csv       records counted as excluded, with reason
validation_results.csv     agreement between coders; precision, recall, F1 of the labels
classification_rules.py    keyword rules: proposed decision, category, algorithm families
analysis.py                counts, validation sample, agreement statistics, figures
ai_recheck/                two further AI readings of the validation sample, and their agreement
figures/                   tables behind the figures (CSV) and the figures (PNG, PDF)
scripts/
  build_corpus.py          search in OpenAlex, Semantic Scholar, DBLP, Europe PMC; merge; full texts
  retrieve_papers.py       full-text retrieval by lawful open routes (used by build_corpus.py)
  appendix_M.txt           the search terms, read by build_corpus.py
tests/test_pipeline.py     self-test on invented records
```

Created when the pipeline runs: `corpus/` (record list, search log, full texts)
and `validation/` (sample, coding sheets, adjudication).

## Requirements

Python 3.8 or later. No package is needed except matplotlib (3.4 or later) for
`analysis.py figures`, and `pdftotext` (poppler) for `build_corpus.py --text`.

## How to run

All commands are run from the root of the repository.

```
python3 tests/test_pipeline.py                 # 0. check that the code works here

python3 scripts/build_corpus.py --search-only --sources openalex,europepmc --add scopus.csv wos.txt
                                               # 1. record list   -> corpus/   (done on 8 December 2026)
python3 scripts/add_export.py scopus_2026-12-09_corrected.csv --label scopus
                                               # 1b. records of the corrected Scopus query, added without
                                               #     changing existing keys (done on 9 December 2026)
python3 classification_rules.py                # 2. rule proposals and AI labels (ai_screening.csv) -> the two study files
python3 analysis.py sample --n 160 --seed 20261210 --exclude validation_first_sample_2026-12-08/sample_key.csv
                                               # 3. validation sample -> validation/   (second sample, 10 December 2026)
                                               # 4. two people code validation/coder_A.csv and coder_B.csv
python3 analysis.py validate                   # 5. agreement, disagreements to adjudicate, accuracy
                                               # 6. a person fills the final_* columns of the two study files
python3 classification_rules.py                # 7. moves overturned records; keeps every human entry
python3 analysis.py counts                     # 8. flow counts and tables -> figures/*.csv
python3 analysis.py describe                   #    document types, author names, cues in the abstracts
python3 analysis.py figures                    # 9. figures -> figures/*.png, *.pdf
```

Full texts, for the assessment from full text, are fetched for the record list
that step 1 wrote, without searching again:

```
python3 scripts/build_corpus.py --records corpus/records_all.csv --email you@university.edu --text
```

Other options of `build_corpus.py`: `--base-query` (only the terms of the supplementary material S1 of the manuscript,
without the extension terms), `--sources openalex,dblp`, `--add scopus.csv wos.txt`
(merge record lists exported from Scopus or the Web of Science),
`--keep-gene-ontology`, `--tdm` (publishers' text-mining links; check your
institution's licence first). Without `--add`, step 1 needs no subscription and
searches the open sources only. `python3 scripts/build_corpus.py --help` lists them all.

### Fix the record list once

A search run on another day returns other records. Run step 1 once, keep
`corpus/search_log.json`, and make all decisions on that record list. Every later
run of `build_corpus.py` should carry `--records corpus/records_all.csv`, which
skips the search and keeps the list and its keys as they are. As a safeguard,
`classification_rules.py` stops without writing anything if a record that already
carries a human decision is missing from the record list it is given.

### How the two study files work

Both files have the same columns (`taxonomy_codebook.md`, section 7). The `rule_*`
and `ai_*` columns are rewritten on every run of `classification_rules.py`, the
second from `ai_screening.csv`. The `final_*` columns belong to the person who
screens and are never overwritten. The decision that counts for a record is the
human one when there is one, otherwise the AI label, otherwise the rule proposal,
and the record sits in the file that matches it.

`analysis.py counts` follows the same order and says how many decisions of each
kind it used. Figures that rest on unchecked rule proposals carry a footnote that
says so.

Step 2 does not call an AI system. The AI-assisted screening was done once, in a
separate session, and its result is the file `ai_screening.csv`; how it was done
is described in `ai_assisted_workflow.md`.

### Validation

`analysis.py sample` draws a stratified random sample with a fixed seed and writes
two blind coding sheets. `analysis.py validate` reports raw agreement and Cohen's
kappa between the coders before adjudication, lists the disagreements in
`validation/to_adjudicate.csv`, and compares the labels under test with the agreed
or adjudicated labels: precision, recall and F1 per category, weighted for the
stratification, with bootstrap intervals. The design is in `review_protocol.md`,
section 8.

## What is not in the repository

- Abstracts and full texts. They are the publishers' texts. `corpus/records_*.csv`
  (which contain abstracts), `corpus/ai_screening_raw.csv` (which holds short
  quotations from abstracts), `corpus/pdfs/`, `corpus/text/` and the coding sheets
  `validation/coder_*.csv` are listed in `.gitignore`. The scripts fetch them
  again; `included_studies.csv` and `excluded_studies.csv` identify every record
  by DOI and title.
- Record lists exported from Scopus or the Web of Science, whose redistribution
  the database licences restrict.

## Licence and citation

- Program code (`analysis.py`, `classification_rules.py`, `scripts/`, `tests/`,
  `validation_tool/`): MIT licence, file `LICENSE`.
- Data and documents (the study lists, the validation and sensitivity files,
  the figures, the protocol, the codebook and the other documents): Creative
  Commons Attribution 4.0 International (CC BY 4.0), file `LICENSE-DATA.md`.

To cite this material, cite the article it accompanies and give the address of
this repository with the commit you used. No archived release with a DOI has
been made.

## Contact

Cristian Cola, Technical University of Cluj-Napoca, cristian.cola@campus.utcluj.ro
