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
Science) and merged into the corpus with `scripts/build_corpus.py --add`. The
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

- **Sample.** `python3 analysis.py sample --n 160`, drawn on 8 December 2026
  from the 786 records that are not version duplicates (E5): a coder who sees one
  record alone cannot tell that it has a twin. The strata are the seven
  categories and the excluded records, as labelled when the sample is drawn.
  Allocation is proportional to stratum size, with at least five records per
  stratum, or the whole stratum when it has fewer. The seed is fixed (20261208)
  and stored with the sample, so the draw can be repeated. `--all` codes every
  record instead of a sample.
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
