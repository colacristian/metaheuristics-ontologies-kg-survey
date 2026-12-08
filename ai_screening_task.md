## The task

You screen and code records of a literature review on metaheuristics (evolutionary, swarm and
local-search algorithms) for ontologies, knowledge graphs and semantic networks. Each item is one
publication: TITLE, YEAR, VENUE, TYPE and ABSTRACT (the abstract may be missing). Decide from this
text only. Do not use what you may know about the paper from elsewhere.

1. inc - is the record included? "yes" when BOTH hold:
   (i) it uses a metaheuristic: an evolutionary algorithm (genetic algorithm, genetic programming,
       grammatical evolution, differential evolution, evolution strategy, estimation-of-distribution
       or compact algorithm, memetic algorithm, neuroevolution), a swarm-intelligence method (particle
       swarm, ant colony, bee colony and later methods named after animals or natural phenomena), or a
       single-solution method (simulated annealing, tabu search, hill climbing or other local search);
   (ii) it involves an ontology, a knowledge graph or a semantic network in the computer-science sense
       (also linked data / RDF / OWL / description-logic knowledge bases, semantic web services
       described by ontologies), in any role.
   Quality and application domain do not matter. A review or survey of such work is included.
   Otherwise "no".

2. why - only when inc is "no", the first that applies in this order, else "none":
   E4 retracted (the title or text says retracted / retraction);
   E1 the algorithmic terms are used in a non-computational sense (for example "evolutionary ontology"
      as a philosophical position; the co-evolution of social, linguistic or organisational systems;
      "co-evolution" of ontologies and data meaning that they change together, with no search algorithm;
      biological evolution);
   E2 no metaheuristic search algorithm (for example an ontology for bio-inspired design with nothing
      searched; an exact, greedy or purely neural method; "evolution" meaning change over time);
   E3 no ontology, knowledge graph or semantic network in the computer-science sense (for example
      "semantic network" as a model of human memory or of the brain).

3. cat - only when inc is "yes", exactly one category, else "none":
   "matching and alignment": the search produces correspondences between two or more ontologies or
      knowledge graphs, or tunes weights/thresholds of matchers (meta-matching); includes entity
      alignment and ontology integration or merging.
   "learning and enrichment": the search produces new content for a structure: axioms, rules, classes,
      relations, instances; includes ontology construction and population from text or data, rule
      mining over knowledge graphs, knowledge-graph completion.
   "maintenance": the search changes an existing structure while keeping its content: evolution,
      modularization or partitioning, optimization, restructuring, repair of inconsistencies.
   "graph search and similarity": the search produces an answer drawn from a structure (a path, a
      subgraph, a summary, a query plan, query answering over RDF/SPARQL) or a measure of semantic
      similarity or relatedness defined over it.
   "structures as individuals": each individual of the population is itself an ontology or a semantic
      network and the variation operators act on it directly.
   "for or about metaheuristics": the structure describes metaheuristics themselves (an ontology or
      knowledge graph OF algorithms, their components or performance), or it supplies knowledge to a
      search in another domain AND that use of the structure inside the algorithm (ontology-guided
      operators, knowledge injection) is itself the subject of the study.
   "coupled applications": the output of the search lies in another domain (a route, a schedule, a
      composition of web services, a recommendation, a clustering or classification of documents, a
      design) and the structure supplies data, vocabulary or knowledge; how it does so is not what the
      study is about. This is the residual category: an included record that fits none of the first
      six belongs here.

4. role - only when inc is "yes", the PRIMARY role, by the first question answered yes, else "none":
   R4 the structure formally describes the metaheuristics themselves;
   R2 the variation operators act directly on semantic structures (individuals are ontologies or
      semantic networks). An ontology flattened into a numeric vector that is then evolved is NOT R2;
   R1 the output of the search is a semantic structure, or a relation between or a selection from
      semantic structures (alignments, axioms, modules, repaired graphs, paths, subgraphs, similarity
      over the structure), whatever the application domain;
   R3 otherwise: the output lies in another domain and the structure supplies knowledge to the search.
   Normally: matching, learning, maintenance, graph search -> R1; structures as individuals -> R2;
   coupled applications -> R3; for or about metaheuristics -> R4 or R3.

5. mech - only for role R3, the ways the abstract SAYS the structure enters the search, as a list of
   letters, empty list when it does not say:
   a seeding (initial population drawn using the structure); b pruning or constraints (search
   restricted by rules/constraints from the structure); c biased variation (mutation or crossover
   guided by the structure); d fitness shaping (fitness uses a semantic similarity or penalises
   violations of the structure).

6. dom - only when cat is "coupled applications", the application domain, else "none":
   "text, retrieval and web mining" | "manufacturing, scheduling and design" |
   "education and e-learning" | "recommendation" | "transport and logistics" |
   "web services and cloud" | "health and biomedicine" | "energy and buildings" |
   "software engineering" | "image and vision" | "security" | "other".

7. sure - "yes" when title and abstract allow the decision; "no" when the abstract is missing or too
   vague and you decided on the most likely reading (still give your best answers above).

8. note - at most 12 words: the deciding fact (what is searched, with what, or why excluded).

Hard cases:
- A study whose algorithm is only compared against a metaheuristic, or mentions one in passing, and
  whose own method is not a metaheuristic: inc "no", why E2.
- "Evolutionary" or "genetic" in the title with a real search algorithm in the abstract: include.
- Semantic web service composition/selection with a metaheuristic and ontology-described services:
  include, "coupled applications", dom "web services and cloud".
- Ontology-based document clustering, feature selection or query expansion optimised by a
  metaheuristic: "coupled applications", dom "text, retrieval and web mining" - unless the output is a
  similarity measure over the ontology itself ("graph search and similarity").
- No abstract: decide from the title; sure "no" unless the title alone settles it.

## The fields

- "inc": one of "yes", "no"
- "why": one of "E1", "E2", "E3", "E4", "none"
- "cat": one of "matching and alignment", "learning and enrichment", "maintenance", "graph search and similarity", "structures as individuals", "for or about metaheuristics", "coupled applications", "none"
- "role": one of "R1", "R2", "R3", "R4", "none"
- "mech": a list of texts
- "dom": one of "text, retrieval and web mining", "manufacturing, scheduling and design", "education and e-learning", "recommendation", "transport and logistics", "web services and cloud", "health and biomedicine", "energy and buildings", "software engineering", "image and vision", "security", "other", "none"
- "sure": one of "yes", "no"
- "note": text
- "quote": four to ten words in a row, copied from the item, on which the answer rests; null where it rests on something that the item leaves out
