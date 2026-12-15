# Taxonomy and codebook

This is the coding manual for the review. It defines every value that a coder may
enter in `included_studies.csv`, `excluded_studies.csv` and the validation sheets.
The definitions are those of the manuscript (Sections 2.2 to 2.4, 3.3, 3.4 and 5);
where this file and the manuscript differ, that is an error to be reported.

Version of 8 December 2026.

## 1. What is coded

One row is one record (a publication). A coder decides, in this order:

1. whether the record is included (`include`: yes or no);
2. if not, why (`exclusion_reason`: E1 to E4);
3. if so, its category (`category`: one of seven);
4. its primary role (`primary_role`: R1 to R4) and, where there are any, its
   secondary roles (`secondary_roles`);
5. for role R3 only, the mechanism by which the structure enters the search
   (`mechanism`: a, b, c, d; several are allowed).

Coding at the screening stage uses the title and the abstract. When they do not
allow a decision, the coder writes "cannot decide from the abstract" in `notes`
and leaves the field empty; the record is then settled from the full text.

## 2. Eligibility

A record is included when both conditions hold.

- It uses a metaheuristic: an evolutionary algorithm (genetic algorithm, genetic
  programming, grammatical evolution, differential evolution, evolution strategy,
  estimation-of-distribution or compact algorithm, memetic algorithm), a
  swarm-intelligence method (particle swarm, ant colony, bee colony and the
  later methods named after animals or natural phenomena), or a single-solution
  method (simulated annealing, tabu search, other local search).
- It involves an ontology, a knowledge graph or a semantic network in the
  computer-science sense, in any of the four roles of Section 4.

A record that meets both conditions is included whatever its application domain
and whatever its quality.

### Reasons for exclusion

| Code | Reason | Typical case |
|---|---|---|
| E1 | The algorithmic terms are used in a non-computational sense | "Evolutionary ontology" as a philosophical position; the co-evolution of social and semantic networks |
| E2 | No metaheuristic search algorithm | An ontology for bio-inspired product design in which nothing is searched or optimized |
| E3 | No ontology, knowledge graph or semantic network in the computer-science sense | "Semantic network" as a model of human memory |
| E4 | Retracted, or subject of a publisher's notice of violation of publication principles | The record is a retracted article, a retraction notice, or a paper that its publisher has marked as plagiarised |
| E5 | Another version of a study that is already included | A preprint, a thesis deposit or a reprint with the same title and authors and another DOI |

When several reasons apply, the first in the order E4, E1, E2, E3 is recorded.
E5 is not a screening decision on one record: it is applied afterwards, to
included records with identical titles and authors, and keeps the earliest.

The codes were introduced in this repository so that exclusions can be counted by
reason. The manuscript states the same criteria in words (Section 3.3).

The "gene ontology" exclusion is not a screening decision. It is applied by the
search itself (see `search_queries.txt`) and such records never reach the coder.

## 3. Categories

Each included record gets exactly one category.

| Category | Definition | Role |
|---|---|---|
| matching and alignment | The search produces correspondences between two or more ontologies or knowledge graphs, or tunes the weights and thresholds of matchers (meta-matching). Includes entity alignment and ontology integration or merging. | R1 |
| learning and enrichment | The search produces new content for a structure: axioms, rules, classes, relations or instances. Includes ontology construction and population from text or data. | R1 |
| maintenance | The search changes an existing structure while keeping its content: evolution, modularization or partitioning, optimization, restructuring, repair of inconsistencies. | R1 |
| graph search and similarity | The search produces an answer drawn from a structure (a path, a subgraph, a summary, a query plan) or a measure of similarity or relatedness defined over it. | R1 |
| structures as individuals | Each individual of the population is itself an ontology or a semantic network, and the variation operators act on it directly. | R2 |
| for or about metaheuristics | The structure describes metaheuristics themselves (R4), or it supplies knowledge to a search in another domain and that use of the structure inside the algorithm is the subject of the study (R3). | R3 or R4 |
| coupled applications | The output of the search lies in another domain (a route, a schedule, a recommendation, a design). The structure supplies data or knowledge, and how it does so is not what the study is about. | R3 |

"Coupled applications" is the residual category: an included record that fits
none of the first six belongs here.

## 4. Roles

| Role | Name | The structure is... |
|---|---|---|
| R1 | Object of optimization | what the search produces, or a relation between or a selection from structures |
| R2 | Representation of individuals | the form of each individual in the population |
| R3 | Knowledge source | a source of knowledge for a search whose solutions lie in another domain |
| R4 | Description of algorithms | a formal vocabulary or knowledge graph about the metaheuristics themselves |

### Primary role

Every included record has one primary role. It is found by asking four questions
in this order; the first that is answered with yes decides.

1. Does the structure formally describe the metaheuristics themselves? Then R4.
2. Do the variation operators act directly on semantic structures? Then R2.
3. Is the output of the search a semantic structure, or a relation between or a
   selection from semantic structures? Then R1, whatever the application domain.
4. Otherwise the output lies in another domain and the structure supplies
   knowledge to the search: R3.

Criterion for question 2: what counts is the space in which variation takes
place, not the object finally produced. If an ontology is flattened into a vector
and the vector is evolved, the operators see no classes or relations; the study
optimizes a semantic structure (R1) but does not search in a space of semantic
structures (not R2).

A record with role R3 belongs to the category "for or about metaheuristics" only
when the use of the structure within the algorithm is itself the subject of the
study. Otherwise it is a coupled application.

**Background use.** R3 requires that the structure enters the search, through one
of the mechanisms below. A coupled application whose abstract names no such
mechanism is counted as *background use*: as far as the abstract shows, the
structure is the data, the vocabulary or the description of the objects that the
application optimizes, and it has no role in the search. `analysis.py counts`
derives this label (a coupled application with role R3 and an empty mechanism);
it is not typed by the coder. A reading of the full text may move such a study
to R3.

### Secondary roles

The roles are not mutually exclusive. Any further role whose condition holds is
entered in `secondary_roles` (for example `R1; R3`). The two usual cases:

- an R2 study also satisfies R1, because its output is a semantic structure;
- an R1 or R2 study whose operators draw on a further knowledge base also has R3.

Only the primary role is used for counts.

### Mechanism (role R3 only)

For a record whose primary or secondary role is R3, the coder records how the
structure K enters the search, when the abstract says so.

| Code | Mechanism | The structure is used to... |
|---|---|---|
| a | seeding | draw the initial population from solutions that K makes plausible |
| b | pruning | restrict the search to solutions that satisfy constraints entailed by K |
| c | biased variation | weight a mutation or recombination operator by compatibility derived from K |
| d | fitness shaping | penalize violations of K in the fitness, or compute the fitness from a similarity defined on K |

Several codes may be given (`b; d`). If the abstract does not say, the field
stays empty.

### Application domain (coupled applications only)

One domain per study: text, retrieval and web mining; manufacturing, scheduling
and design; education and e-learning; recommendation; transport and logistics;
web services and cloud; health and biomedicine; energy and buildings; software
engineering; image and vision; security; other.

## 5. Algorithm families

Families are not coded by hand. A study counts for every family that is named in
its title or abstract, so the assignment is not exclusive. The patterns are in
`classification_rules.py` (`FAMILIES` and `CROSS_CUTTING`).

Genetic algorithm; genetic programming and grammatical evolution; particle swarm
optimization; ant colony optimization; memetic algorithm; differential evolution;
firefly algorithm; artificial bee colony; simulated annealing; tabu search; other
swarm- or nature-inspired method. Two properties cut across the families and are
recorded as flags: multi-objective, and compact.

## 6. Three levels of validity

The manuscript keeps three notions apart, and coders' notes should use the same
words.

- Syntactic validity: the candidate is a well-formed expression of its language.
- Logical consistency: adding it does not make the ontology contradictory.
- Empirical correctness: it describes the domain accurately.

A representation such as a grammar can guarantee the first. The second needs a
reasoner or a constraint check, and the third needs evidence from data or from an
expert.

## 7. Columns

`included_studies.csv` and `excluded_studies.csv`

| Column | Filled by | Content |
|---|---|---|
| key, doi, title, year, venue, type, authors, found_in, full_text | script | The record, from `corpus/records_all.csv` |
| rule_decision, rule_category, rule_reason, rule_fired | script | What the keyword rules propose, and which rule fired |
| families, multi_objective, compact | script | Families named in title or abstract; flags 1 or 0 |
| ai_decision, ai_reason, ai_category, ai_role, ai_mechanism, ai_domain | AI-assisted screening | The label given by the reading of 8 December 2026, copied from `ai_screening.csv` |
| ai_sure | AI-assisted screening | no when title and abstract did not settle the decision |
| ai_note | AI-assisted screening | The deciding fact, in one line |
| final_decision | person | include or exclude |
| final_reason | person | E1 to E5, when excluded |
| final_category | person | One of the seven categories, when included |
| final_role | person | R1 to R4 |
| secondary_roles | person | Further roles, separated by semicolons |
| mechanism | person | a to d, for R3 |
| final_domain | person | Application domain, for coupled applications |
| screened_by | person | Initials of the person who decided |
| notes | person | Free text |

A record is counted by its `final_*` values when they are filled, otherwise by
its `ai_*` values, otherwise by the rule proposal. `analysis.py counts` states
how many of each there are.

Validation sheets (`validation/coder_A.csv`, `validation/coder_B.csv`)

| Column | Content |
|---|---|
| include | yes or no |
| exclusion_reason | E1 to E4 |
| category | One of the seven categories, spelled as in Section 3 |
| primary_role | R1 to R4 |
| secondary_roles, mechanism, notes | As above |
