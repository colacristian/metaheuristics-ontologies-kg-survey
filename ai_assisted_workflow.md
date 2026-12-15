# Use of AI assistance

This file records where an AI system was used in the review and in this
repository, and where it was not. It complements the declaration in the
manuscript.

Version of 8 December 2026.

> **To complete by the authors.** Passages marked like this one need information
> that only the authors have.

## 1. What the manuscript declares

The declaration in the manuscript (version of 8 December 2026) reads, in
substance: the authors used Claude (Anthropic) to run the database queries, to
screen and code the records and check a sample of the coding, and to prepare and
revise a draft of the manuscript; the authors reviewed and edited the content
and take full responsibility for it.

The manuscript also states (Section 3.6) that this screening, coding and check
were carried out with an AI assistant under the authors' supervision, without
independent double coding by a second human coder, and that the agreement it
reports is an internal consistency check and not an inter-rater reliability.

> **To complete by the authors.** For the screening and coding of 3 December
> 2026: the model and version used, the dates, the prompts or instructions
> given, the keyword rules, and the resulting labels. State which of these were
> saved and where they are deposited, and which were not saved.

## 2. What in this repository was written with AI assistance

The scripts (`scripts/build_corpus.py`, `scripts/retrieve_papers.py`,
`classification_rules.py`, `analysis.py`, `tests/test_pipeline.py`) and the
first version of the documents in this repository were drafted with Claude
(Anthropic; model Claude Fable 5.2) on 8 December 2026, at the request of the
first author.

The scripts were tested on invented records only (`tests/test_pipeline.py`) and,
for the search, against simulated answers of the bibliographic services. The
OpenAlex query strings were checked against the live index. The search itself
was run by the first author on his own computer on 8 December 2026; its log is
`corpus/search_log.json`.

> **To complete by the authors.** Confirm that the authors have read the code
> and the documents, and note any changes made.

## 3. AI-assisted screening and coding of 8 December 2026

The 793 records of the first record list were screened and coded by Claude
(Anthropic; model Claude Fable 5.2) on 8 December 2026, at the request of the
first author. On 9 December 2026 the corrected Scopus query added 5 records
(`search_queries.txt`); the same model read them against the same task (one
instance), and read again 3 records for which the Scopus export supplied an
abstract that had been missing. All 5 were excluded (E1); the 3 labels did not
change. The corpus now holds 798 records.

- **Input.** For each record: title, year, venue, document type and abstract
  (on 8 December 56 records had an empty abstract and one carried only the database's placeholder "[No abstract available]"; since 9 December, 53 and one). Nothing else: no full text, no author names, no
  earlier label.
- **Model and access.** Claude Fable 5.2 (Anthropic), model identifier
  `claude-fable-5-2`, used through the Claude application and not through the
  programming interface. The application exposes no sampling settings (such as
  temperature) and none was set.
- **Task.** The text in `ai_screening_task.md`, written from the codebook. It
  was fixed before the records were read and was the same for every record.
- **How it was run.** A trial batch of 16 records was coded first. The other 777
  were divided among five instances of the same model, each given the task and
  about 155 records in batches of 25 to 37. Every record received an answer.
  No instance saw the answers of another, and consistency between instances was
  not measured.
- **Output.** `ai_screening.csv`: decision, reason code, category, primary role,
  mechanisms, application domain, a flag for decisions that the abstract did not
  settle (135 records), and a one-line reason. Each answer also cites a few
  words of the record on which it rests; those quotations are kept in
  `corpus/ai_screening_raw.csv`, which is not redistributed.
- **After the reading.** Seven included records with the same full title and
  authors as another included record were marked as another version (reason E5)
  by a script, not by the model.
- **Not done.** No AI label was changed by hand. No record was read in full text.
  The labels have not been confirmed by a person. Where a person disagrees, the
  decision goes into the `final_*` columns and the AI label stays as it was; five
  records have been overruled in this way so far (see `review_protocol.md`,
  section 6). Four of them are studies that the manuscript discusses and that
  this reading had excluded, because their abstracts do not name the
  metaheuristic or the semantic structure; two of the authors checked them and
  included them.

## 3a. What runs without any AI model

Re-running the pipeline involves no language model: it reads the labels from
`ai_screening.csv`.

| Step | Done by |
|---|---|
| Search | Queries run by the authors in Scopus and the Web of Science; fixed queries sent by the script to the public interfaces of OpenAlex and Europe PMC |
| Selection of records from the answers | One regular-expression rule (`Rule` in `scripts/build_corpus.py`) |
| De-duplication | DOI, then normalized title |
| Proposed screening decision and category | Regular expressions in `classification_rules.py` |
| Algorithm families | Regular expressions in `classification_rules.py` |
| Validation sample | Pseudo-random draw with a fixed seed |
| Statistics and figures | `analysis.py` |

Each of these steps gives the same output for the same input. The one exception
is the search, whose answer depends on the day it is run.

## 4. What is done by people

- The screening decision and the coding of each record (`final_*` columns).
- The blind coding of the validation sample by two coders.
- The adjudication of their disagreements.
- The assessment of studies from their full texts.
- Every statement in the manuscript about what a study shows.

## 5. Rules for AI assistance from here on

1. The `final_*` columns and the validation sheets are filled by people. A label
   proposed by an AI system or by a keyword rule is a proposal, and is recorded
   as one (`rule_*` columns).
2. A coder of the validation sample does not ask an AI system for the label of a
   record. If one is used for anything else during coding (translation of an
   abstract, for example), that is noted in the `notes` column.
3. Any later use of an AI system on the records is added to the table below,
   with the model, the date, the input it was given and where its output is
   kept.

| Date | Step | System and version | Input | Output kept in |
|---|---|---|---|---|
| 8 December 2026 | Writing of the scripts and first version of the documents | Claude Fable 5.2 (Anthropic) | The manuscript, its Appendix A, the reviewers' reports | This repository |
| 8 December 2026 | Screening and coding of the 793 records from title and abstract | Claude Fable 5.2 (Anthropic), six instances | `ai_screening_task.md` and the records of `corpus/records_all.csv` | `ai_screening.csv` |
| 8 December 2026 | Revision of the manuscript to the new counts | Claude Fable 5.2 (Anthropic) | The tables in `figures/` | The manuscript |
| 9 December 2026 | Diagnosis of the Scopus count (543 against 577 to 579), the corrected query string, `scripts/add_export.py`, and the merge of the corrected export | Claude Fable 5.2 (Anthropic) | The two Scopus exports and the counts the first author read off Scopus | `search_queries.txt`, `corpus/search_log.json` |
| 9 December 2026 | Screening of the 5 records added by the corrected Scopus query; second reading of 3 records that gained an abstract | Claude Fable 5.2 (Anthropic), one instance | `ai_screening_task.md` and the 8 records | `ai_screening.csv` |
| 9 December 2026 | Revision of the manuscript to the counts after the correction | Claude Fable 5.2 (Anthropic) | The tables in `figures/` | The manuscript |
| 8 December 2026 | Re-check: the 160 records of the validation sample coded again, independently, twice | Claude Fable 5.2 (Anthropic), two instances | `ai_recheck/task.md` (the codebook) and the title, year, venue and abstract of the sampled records | `ai_recheck/` |
| 15 December 2026 | Sensitivity readings: the 63 Scopus records removed by the "gene ontology" exclusion and a random sample of 140 records of the broad Scopus query, each read from title and abstract; sample drawn and estimates computed by script | Claude Fable 5.2 (Anthropic), one instance, in the conversation in which the manuscript was revised (it knew the manuscript) | `ai_screening_task.md` and the two Scopus exports of 15 December | `sensitivity_2026-12-15/`, `scripts/sensitivity_audit.py`; not checked by a person |

> **To complete by the authors.** Add the rows for 3 and 4 December 2026 and for
> any later use.
