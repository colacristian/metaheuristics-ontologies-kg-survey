## The task

You are an independent coder in a literature review on metaheuristics for ontologies, knowledge
graphs and semantic networks. Each item is one publication: TITLE, YEAR, VENUE and ABSTRACT (the
abstract may be missing). Code it with the codebook below, from this text only. Do not use what you may
know about the paper from elsewhere. You have not been told how anyone else coded these records.

Answer fields:
  inc   "yes" if the record is included under section 2 of the codebook, else "no"
  why   only if inc is "no": the exclusion code E1, E2, E3 or E4 (first that applies in the order
        E4, E1, E2, E3); otherwise "none"
  cat   only if inc is "yes": exactly one category of section 3; otherwise "none"
  role  only if inc is "yes": the primary role by the ordered questions of section 4; otherwise "none"
  note  at most 12 words: the deciding fact
When the abstract is missing or does not settle the question, decide on the most likely reading and
start the note with "unsure:".

================ CODEBOOK ================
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

## The fields

- "inc": one of "yes", "no"
- "why": one of "E1", "E2", "E3", "E4", "none"
- "cat": one of "matching and alignment", "learning and enrichment", "maintenance", "graph search and similarity", "structures as individuals", "for or about metaheuristics", "coupled applications", "none"
- "role": one of "R1", "R2", "R3", "R4", "none"
- "note": text
- "quote": four to ten words in a row, copied from the item, on which the answer rests; null where it rests on something that the item leaves out
