#!/usr/bin/env python3
"""First-pass screening and coding of the extracted records by keyword rules.

Reads the record list written by scripts/build_corpus.py
(corpus/records_all.csv) and writes, in the repository root,

  included_studies.csv   the records currently counted as included
  excluded_studies.csv   the records currently counted as excluded

Both files have the same columns, in three groups:

  rule_*   what the keyword rules below propose;
  ai_*     the label given by the AI-assisted reading of the record, copied
           from ai_screening.csv when that file exists;
  final_*  the decision of the person who screens the record; empty until
           someone fills it.

The decision that counts for a record is the human one when there is one,
otherwise the AI label, otherwise the rule proposal. A record is placed in the
file that matches that decision, so a record that a person overturns moves to
the other file the next time this script runs.

The rules are deterministic regular expressions over the title and abstract.
They PROPOSE labels and are not the final labels. analysis.py reports, in
every table it writes, how many labels were decided by a person, how many are
AI labels and how many are still rule proposals.

The human columns are never overwritten: on every run they are carried over
by record key, and only the rule and AI columns are refreshed.

Usage (from the repository root):
  python3 classification_rules.py
  python3 classification_rules.py path/to/records_all.csv

Standard library only; Python 3.8 or later.
"""
import csv
import os
import re
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
INCLUDED = os.path.join(ROOT, "included_studies.csv")
EXCLUDED = os.path.join(ROOT, "excluded_studies.csv")
RECORDS = os.path.join(ROOT, "corpus", "records_all.csv")
AI_FILE = os.path.join(ROOT, "ai_screening.csv")

# ------------------------------------------------------------ vocabulary
# The same lists are used by analysis.py to check what people type.
CATEGORIES = [
    "matching and alignment",
    "learning and enrichment",
    "maintenance",
    "graph search and similarity",
    "structures as individuals",
    "for or about metaheuristics",
    "coupled applications",
]
ROLES = ["R1", "R2", "R3", "R4"]
MECHANISMS = ["a", "b", "c", "d"]          # seeding, pruning, biased variation, fitness shaping (role R3)
DOMAINS = [                                 # application domain, for coupled applications only
    "text, retrieval and web mining",
    "manufacturing, scheduling and design",
    "education and e-learning",
    "recommendation",
    "transport and logistics",
    "web services and cloud",
    "health and biomedicine",
    "energy and buildings",
    "software engineering",
    "image and vision",
    "security",
    "other",
]
REASONS = {
    "E1": "the algorithmic terms are used in a non-computational sense",
    "E2": "no metaheuristic search algorithm",
    "E3": "no ontology, knowledge graph or semantic network in the computer-science sense",
    "E4": "retracted, or subject of a publisher's notice of violation of publication principles",
    "E5": "another version of a study that is already included (same title and authors)",
}

# ------------------------------------------------------------ algorithm families
# Not exclusive: a study counts for every family named in its title or abstract.
FAMILIES = [
    ("genetic algorithm", r"\bgenetic algorithm\w*|\bNSGA\w*"),
    ("genetic programming / grammatical evolution",
     r"\bgenetic (logic )?programming|\bgrammatical evolution|\bgene expression programming|\bgrammar-based genetic"),
    ("particle swarm optimization", r"\bparticle swarm\w*|\bPSO\b"),
    ("ant colony optimization", r"\bants? colon\w+|\bpheromone\w*|\bant-based|\bACO\b"),
    ("memetic algorithm", r"\bmemetic\w*"),
    ("differential evolution", r"\bdifferential evolution"),
    ("firefly algorithm", r"\bfirefly"),
    ("artificial bee colony", r"\bbees? colon\w+|\bABC algorithm"),
    ("simulated annealing", r"\bsimulated annealing"),
    ("tabu search", r"\btabu search"),
    ("other swarm- or nature-inspired method",
     r"\b(cuckoo search|grey wolf|gray wolf|whale optimi\w+|bat algorithm|harmony search|brain storm|"
     r"beetle (swarm|antennae)|cultural algorithm\w*|artificial immune|immune algorithm\w*|"
     r"biogeography-based|gravitational search|teaching-learning-based|artificial fish|moth-flame|"
     r"salp swarm|cat swarm|fruit fly)"),
]
CROSS_CUTTING = [
    ("multi_objective", r"\bmulti-?objective|\bmany-objective|\bpareto\b|\bNSGA\w*|\bMOEA\w*"),
    ("compact", r"\bcompact\b"),
]
# A broader test, used only to decide whether a record names any search algorithm.
ANY_ALGORITHM = (r"\b(evolutionary (algorithm|comput|optimi|search|approach|strateg)\w*|metaheuristic\w*|"
                 r"meta-heuristic\w*|swarm (intelligence|optimi\w+|algorithm\w*)|local search|hill climbing|"
                 r"evolution strateg\w+|estimation of distribution)")

# ------------------------------------------------------------ exclusion rules
# (reason, label, where, pattern, only_if_no_algorithm)
# "title": the pattern is tested on the title; "both": on title and abstract.
# only_if_no_algorithm: the rule fires only when the record names no search
# algorithm at all, which is the wording of the eligibility criteria.
EXCLUSION_RULES = [
    ("E4", "retracted", "title",
     r"^\s*\[?retract(ed|ion)\b|\bretraction (note|notice)\b|\bretracted article\b", False),
    ("E1", "philosophical sense of the terms", "title",
     r"\b(philosoph\w*|metaphysic\w*|epistemolog\w*|theolog\w*|phenomenolog\w*)\b", True),
    ("E1", "biological sense of evolution", "title",
     r"\b(evolutionary (biology|psychology)|biological evolution|phylogen\w*)\b", True),
    ("E1", "co-evolution of social or linguistic systems", "both",
     r"\bco-?evolution of\b.{0,80}\b(social|communit\w+|language|folksonom\w+|collaborat\w+|institution\w*)\b", True),
    ("E3", "semantic network in the cognitive or neural sense", "both",
     r"\b(semantic memory|fmri|neuroimaging|aphasia|lexical access|psycholinguistic\w*)\b", True),
    ("E2", "bio-inspired design without a search algorithm", "both",
     r"\b(bio-?inspired design|biomimetic\w*|biomimicry|biologically inspired design|design[- ]by[- ]analogy)\b", True),
]

# ------------------------------------------------------------ category rules
# Tested on the title, in this order; the first rule that fires gives the
# proposed category. A record on which no rule fires is proposed as a coupled
# application, which is the residual category of the codebook.
ALGO = (r"(multi-?objective )?(evolutionary|metaheuristic\w*|meta-heuristic\w*|swarm|genetic|optimi[sz]ation) "
        r"(algorithm\w*|comput\w+|method\w*)")
CATEGORY_RULES = [
    ("for or about metaheuristics",
     r"\bontolog\w+ (of|for) (the )?((preference-based|multi-?objective) )*" + ALGO
     + r"|\bontolog\w+ (representation\w*|description\w*|model\w*) (of|for) " + ALGO
     + r"|\b(evolutionary computation|swarm intelligence|particle swarm optimi[sz]ation|bee colony) ontolog\w+"
     r"|\bontolog\w+[- ](based|driven) (model|framework|description|formali[sz]ation) (of|for) .{0,60}" + ALGO
     + r"|\bontolog\w+[- ](guided|driven|based) (mutation|crossover|evolutionary|genetic|metaheuristic\w*)"
     r"|\b(algorithm|optimi[sz]ation algorithm) knowledge graphs?"
     r"|\bknowledge graphs? for (performance prediction|algorithm selection)"
     r"|\bprior knowledge for genetic programming|\bknowledge[- ]intensive evolutionary"),
    ("structures as individuals",
     r"\bevolutionary ontolog\w+|\bevolving ontologies|\bontolog\w+ as individuals"
     r"|\bsemantic network-based evolutionary|\bevolution of ideas"),
    ("matching and alignment",
     r"\b(match\w*|align\w*|meta-?matching|mapping\w*|entity alignment|ontology (integration|merging)|"
     r"(integrat\w+|merg\w+|combination of) .{0,40}ontologies)\b"),
    ("learning and enrichment",
     r"\b(axiom\w*|rule (learning|discovery|mining|acquisition)|association rules?|ontology (learning|construction|"
     r"building|generation|population|enrichment)|populating ontolog\w+|relation extraction|"
     r"knowledge graph (completion|construction|augmentation)|data augmentation of knowledge graphs?|"
     r"taxonom\w+ (learning|induction)|concept(ual)? clustering|class expression learning)\b"),
    ("maintenance",
     r"\b(ontology (evolution|optimi[sz]ation|partition\w*|modulari[sz]ation|repair|debugging|restructur\w+)|"
     r"sub-?ontolog\w+|modulari[sz]\w+|partition\w*|repair\w*|inconsisten\w+|re-?engineer\w*)\b"),
    ("graph search and similarity",
     r"\b(semantic similarity|relatedness|similarity (assessment|computation|estimation|measure\w*)|"
     r"knowledge graph similarity|"
     r"subgraph\w*|path (ranking|finding|search)|question answering|entity summari[sz]ation|"
     r"SPARQL|query (optimi[sz]ation|answering)|traversal|distance between terms)\b"),
]
DEFAULT_CATEGORY = "coupled applications"

# ------------------------------------------------------------ file layout
RECORD_COLS = ["key", "doi", "title", "year", "venue", "type", "authors", "found_in", "full_text"]
RULE_COLS = ["rule_decision", "rule_category", "rule_reason", "rule_fired", "families", "multi_objective", "compact"]
AI_COLS = ["ai_decision", "ai_reason", "ai_category", "ai_role", "ai_mechanism", "ai_domain", "ai_sure", "ai_note"]
HUMAN_COLS = ["final_decision", "final_reason", "final_category", "final_role", "secondary_roles", "mechanism",
              "final_domain", "screened_by", "notes"]
COLUMNS = RECORD_COLS + RULE_COLS + AI_COLS + HUMAN_COLS


def clean(text):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text or "")).strip()


def families(title, abstract):
    both = "%s . %s" % (title, abstract)
    named = [name for name, pattern in FAMILIES if re.search(pattern, both, re.I)]
    flags = {name: int(bool(re.search(pattern, both, re.I))) for name, pattern in CROSS_CUTTING}
    return named, flags


def classify(title, abstract):
    """-> (decision, category, reason, rule_fired) as proposed by the rules."""
    title, abstract = clean(title), clean(abstract)
    both = "%s . %s" % (title, abstract)
    named, _ = families(title, abstract)
    names_algorithm = bool(named) or bool(re.search(ANY_ALGORITHM, both, re.I))
    for reason, label, where, pattern, only_if_no_algorithm in EXCLUSION_RULES:
        if only_if_no_algorithm and names_algorithm:
            continue
        if re.search(pattern, title if where == "title" else both, re.I):
            return "exclude", "", reason, label
    for category, pattern in CATEGORY_RULES:
        if re.search(pattern, title, re.I):
            return "include", category, "", "title rule: " + category
    return "include", DEFAULT_CATEGORY, "", "no category rule fired"


def read_csv(path):
    if not os.path.exists(path):
        return []
    csv.field_size_limit(10 ** 9)
    with open(path, encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def write_csv(path, columns, rows):
    with open(path, "w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def decision_of(row):
    """The decision that counts: the human one, otherwise the AI label, otherwise the rule's."""
    for column in ("final_decision", "ai_decision"):
        value = (row.get(column) or "").strip().lower()
        if value in ("include", "exclude"):
            return value
    return row.get("rule_decision", "")


def category_of(row):
    for column in ("final_category", "ai_category", "rule_category"):
        value = " ".join((row.get(column) or "").strip().lower().split())
        if value:
            return value
    return ""


def main():
    source = sys.argv[1] if len(sys.argv) > 1 else RECORDS
    if not os.path.exists(source):
        sys.exit("%s not found. Run  python3 scripts/build_corpus.py --search-only  first." % source)
    records = read_csv(source)

    human = {}
    for path in (INCLUDED, EXCLUDED):
        for row in read_csv(path):
            human[row.get("key", "")] = {c: row.get(c) or "" for c in HUMAN_COLS}
    known = {rec.get("key", "") for rec in records}
    orphans = [key for key, cols in human.items() if key not in known and any(v.strip() for v in cols.values())]
    if orphans:
        sys.exit("Stopped, nothing written: %d record(s) with human decisions are in the study files but not in %s\n"
                 "(first: %s). Check that you are reading the same record list as before."
                 % (len(orphans), source, ", ".join(orphans[:5])))

    ai = {row.get("key", ""): {c: row.get(c) or "" for c in AI_COLS} for row in read_csv(AI_FILE)}
    unknown = [key for key in ai if key not in known]
    if unknown:
        sys.exit("Stopped, nothing written: %d record(s) of ai_screening.csv are not in %s (first: %s)."
                 % (len(unknown), source, ", ".join(unknown[:5])))

    included, excluded = [], []
    for rec in records:
        decision, category, reason, fired = classify(rec.get("title", ""), rec.get("abstract", ""))
        named, flags = families(clean(rec.get("title", "")), clean(rec.get("abstract", "")))
        row = {c: rec.get(c, "") for c in RECORD_COLS}
        row.update(rule_decision=decision, rule_category=category, rule_reason=reason, rule_fired=fired,
                   families="; ".join(named), **flags)
        row.update(ai.get(rec.get("key", ""), {c: "" for c in AI_COLS}))
        row.update({c: "" for c in HUMAN_COLS})
        row.update(human.get(rec.get("key", ""), {}))
        (included if decision_of(row) == "include" else excluded).append(row)

    write_csv(INCLUDED, COLUMNS, included)
    write_csv(EXCLUDED, COLUMNS, excluded)

    print("%d records read from %s" % (len(records), source))
    print("  counted as included: %d    counted as excluded: %d" % (len(included), len(excluded)))
    counts = {}
    for row in included:
        category = category_of(row) or "(category not set)"
        counts[category] = counts.get(category, 0) + 1
    for category, n in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])):
        print("    %-34s %d" % (category, n))
    done = sum(1 for row in included + excluded if (row["final_decision"] or "").strip())
    by_ai = sum(1 for row in included + excluded
                if not (row["final_decision"] or "").strip() and (row["ai_decision"] or "").strip())
    print("Decisions made by a person: %d; AI labels: %d; keyword-rule proposals only: %d (of %d records)."
          % (done, by_ai, len(records) - done - by_ai, len(records)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
