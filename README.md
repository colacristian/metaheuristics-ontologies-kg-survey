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
| `corpus/search_log.json`, `corpus/flow_counts.txt` | The search of 8 December 2026: 1,424 records identified, 631 duplicates removed, 793 unique records. |
| `ai_screening.csv`, `ai_screening_task.md` | The AI-assisted screening and coding of all 793 records on 8 December 2026 (label and one-line reason per record), and the task text it followed. |
| `included_studies.csv`, `excluded_studies.csv` | The 793 records: 574 included, 219 excluded. **All decisions but five are AI labels that no person has confirmed yet.** The authors overruled the AI label on five records: one exclusion (a paper under a publisher's notice of violation) and four inclusions (`screened_by` and `notes` say who and why). |
| `validation/` | The blind coding sheets for two coders (160 records, drawn on 8 December 2026). Not coded yet. |
| `validation_results.csv` | **Empty** (header only). It is filled when two people have coded the validation sample. |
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
python3 classification_rules.py                # 2. rule proposals and AI labels (ai_screening.csv) -> the two study files
python3 analysis.py sample --n 160             # 3. validation sample -> validation/   (done on 8 December 2026)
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

Other options of `build_corpus.py`: `--base-query` (only the terms of Appendix A,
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

> **To complete by the authors.** Choose a licence for the code and one for the
> data, add the `LICENSE` file, and give the DOI of the archived release (for
> example from Zenodo) once the repository is public. The manuscript's "Data
> availability" statement should cite that DOI.

## Contact

Cristian Cola, Technical University of Cluj-Napoca, cristian.cola@campus.utcluj.ro
