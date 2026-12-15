# figures/

This folder is filled by `analysis.py`. Each table says, or is accompanied by a
count in `flow_counts.csv` that says, how many of the labels behind it were
decided by a person, how many are AI labels and how many are rule proposals.

`python3 analysis.py counts` writes the tables:

| File | Content |
|---|---|
| `flow_counts.csv` | Records per source, duplicates, records screened, excluded by reason, included, full-text status, and how many decisions were made by a person |
| `studies_by_category.csv` | Included studies per category, with the share and the number labelled by a person |
| `studies_by_year.csv` | Included studies per publication year and category |
| `families_by_category.csv` | Studies naming each algorithm family, by category (a study can name several) |
| `studies_by_role.csv` | Included studies per primary role |
| `applications_by_domain.csv` | Coupled applications per application domain |
| `mechanisms_role_R3.csv` | For role R3: how many abstracts name each mechanism by which the structure enters the search |

`python3 analysis.py describe` writes:

| File | Content |
|---|---|
| `document_types.csv` | Included studies per document type and category |
| `authors_by_category.csv` | The ten most frequent author names per category (surname and first initial; names are not disambiguated) |
| `authors_by_scopus_id.csv` | The same by Scopus author identifier, for the studies indexed in Scopus. Written only where the authors' Scopus export is present, which is not redistributed |
| `abstract_cues.csv` | How many abstracts contain each cue of `ABSTRACT_CUES` in `analysis.py`, per category |

`python3 analysis.py figures` draws `studies_per_year`, `studies_by_category` and
`families_by_category` as PNG and PDF from those tables. While any decision is
still a rule proposal, each figure carries a footnote that says so.
