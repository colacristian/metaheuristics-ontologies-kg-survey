#!/usr/bin/env python3
"""Self-test of classification_rules.py and analysis.py on SYNTHETIC records.

The records below are invented for the test. They are written to a temporary
folder, never to the repository, and say nothing about the literature.

  python3 tests/test_pipeline.py            (add --keep to look at the files it made)
"""
import csv
import os
import random
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)

TEMPLATES = [
    ("matching and alignment", "SYNTHETIC ontology matching with a genetic algorithm, case %d", 60),
    ("matching and alignment", "SYNTHETIC compact particle swarm optimization for ontology alignment %d", 25),
    ("learning and enrichment", "SYNTHETIC grammatical evolution for axiom discovery in a knowledge graph %d", 12),
    ("maintenance", "SYNTHETIC ontology modularization by ant colony optimization %d", 6),
    ("graph search and similarity", "SYNTHETIC semantic similarity over a knowledge graph with differential evolution %d", 8),
    ("structures as individuals", "SYNTHETIC evolutionary ontologies for scheduling %d", 5),
    ("for or about metaheuristics", "SYNTHETIC ontology of evolutionary algorithms, version %d", 9),
    ("coupled applications", "SYNTHETIC ontology-based tourism planner using simulated annealing %d", 80),
    ("excluded", "SYNTHETIC evolutionary ontology as a philosophical position %d", 10),
    ("excluded", "SYNTHETIC ontology for bio-inspired design of products %d", 8),
    ("excluded", "Retracted: SYNTHETIC ontology matching with a genetic algorithm %d", 3),
]


def run(folder, *args, expect=0):
    result = subprocess.run([sys.executable] + list(args), cwd=folder, capture_output=True, text=True)
    if result.returncode != expect and not (expect == "fail" and result.returncode != 0):
        print(result.stdout, result.stderr)
        raise AssertionError("%s exited with %s" % (" ".join(args), result.returncode))
    return result.stdout + result.stderr


def read(path):
    with open(path, encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def write(path, rows):
    with open(path, "w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    folder = tempfile.mkdtemp(prefix="survey_selftest_")
    for name in ("classification_rules.py", "analysis.py"):
        shutil.copy(os.path.join(REPO, name), folder)
    os.makedirs(os.path.join(folder, "corpus"))

    # empty state: a clear message and no crash
    out = run(folder, "classification_rules.py", expect="fail")
    assert "not found" in out, out

    truth, records, n = {}, [], 0
    for label, template, count in TEMPLATES:
        for i in range(count):
            n += 1
            key = "T%04d" % n
            truth[key] = label
            records.append({"key": key, "id": key, "doi": "", "title": template % i, "year": str(2005 + n % 20),
                            "type": "article", "venue": "Synthetic Journal", "authors": "Test, A.", "cited_by": "0",
                            "oa_status": "", "found_in": "synthetic", "full_text": "not tried", "full_text_route": "",
                            "full_text_source": "", "pdf_file": "", "why_not": "",
                            "abstract": "Synthetic abstract %d." % n})
    write(os.path.join(folder, "corpus", "records_all.csv"), records)

    out = run(folder, "classification_rules.py")
    included, excluded = read(os.path.join(folder, "included_studies.csv")), read(os.path.join(folder, "excluded_studies.csv"))
    assert len(included) + len(excluded) == len(records)
    assert len(excluded) == 21, len(excluded)
    wrong = [r["title"] for r in included if r["rule_category"] != truth[r["key"]]]
    assert not wrong, wrong[:3]
    assert "Decisions made by a person: 0; AI labels: 0;" in out
    assert "abstract" not in included[0], "abstracts must not be copied into the public study files"
    compact = [r for r in included if r["compact"] == "1"]
    assert len(compact) == 25, len(compact)

    # a person overturns one rule decision; the record moves and the decision survives a second run
    moved = excluded[0]["key"]
    for row in excluded:
        if row["key"] == moved:
            row.update(final_decision="include", final_category="coupled applications", final_role="R3", screened_by="AB")
    write(os.path.join(folder, "excluded_studies.csv"), excluded)
    run(folder, "classification_rules.py")
    included = read(os.path.join(folder, "included_studies.csv"))
    hit = [r for r in included if r["key"] == moved]
    assert hit and hit[0]["final_role"] == "R3" and hit[0]["rule_decision"] == "exclude"
    run(folder, "classification_rules.py")
    assert [r for r in read(os.path.join(folder, "included_studies.csv")) if r["key"] == moved][0]["screened_by"] == "AB"

    # a record list that lost a human-coded record is refused
    write(os.path.join(folder, "corpus", "short.csv"), [r for r in records if r["key"] != moved])
    out = run(folder, "classification_rules.py", os.path.join("corpus", "short.csv"), expect="fail")
    assert "nothing written" in out, out

    out = run(folder, "analysis.py", "counts")
    assert "keyword-rule proposals that nobody has checked" in out
    cats = {r["category"]: r for r in read(os.path.join(folder, "figures", "studies_by_category.csv"))}
    assert int(cats["matching and alignment"]["studies"]) == 85
    assert int(cats["coupled applications"]["labelled_by_a_person"]) == 1

    # AI labels: they outrank the rules and are outranked by a person
    ai_rows, flipped = [], None
    for rec in records:
        label = truth[rec["key"]]
        if rec["key"] == moved:
            label = "excluded"                   # the AI disagrees with the person here; the person wins
        elif flipped is None and label == "coupled applications":
            flipped, label = rec["key"], "excluded"      # the AI excludes one record that the rules include
        ai_rows.append({"key": rec["key"], "ai_decision": "exclude" if label == "excluded" else "include",
                        "ai_reason": "E2" if label == "excluded" else "", "ai_category": "" if label == "excluded" else label,
                        "ai_role": "" if label == "excluded" else ("R3" if label == "coupled applications" else "R1"),
                        "ai_mechanism": "d" if label == "coupled applications" else "",
                        "ai_domain": "recommendation" if label == "coupled applications" else "",
                        "ai_sure": "yes", "ai_note": "synthetic"})
    write(os.path.join(folder, "ai_screening.csv"), ai_rows)
    out = run(folder, "classification_rules.py")
    assert "Decisions made by a person: 1; AI labels: %d; keyword-rule proposals only: 0" % (len(records) - 1) in out, out
    included = {r["key"]: r for r in read(os.path.join(folder, "included_studies.csv"))}
    excluded = {r["key"]: r for r in read(os.path.join(folder, "excluded_studies.csv"))}
    assert moved in included and flipped in excluded and excluded[flipped]["rule_decision"] == "include"
    out = run(folder, "analysis.py", "counts")
    assert "AI labels that no person has confirmed" in out and "nobody has checked" not in out
    cats = {r["category"]: r for r in read(os.path.join(folder, "figures", "studies_by_category.csv"))}
    assert int(cats["coupled applications"]["studies"]) == 80 and int(cats["coupled applications"]["ai_label_only"]) == 79
    doms = {r["domain"]: int(r["studies"]) for r in read(os.path.join(folder, "figures", "applications_by_domain.csv"))}
    assert doms["recommendation"] == 79 and doms["not assigned yet"] == 1, doms
    mech = {r["mechanism"]: int(r["all"]) for r in read(os.path.join(folder, "figures", "mechanisms_role_R3.csv"))}
    assert mech["d fitness shaping"] == 79, mech
    roles = {r["primary_role"]: int(r["studies"]) for r in read(os.path.join(folder, "figures", "studies_by_role.csv"))}
    assert roles["R3"] == 79 and roles["R1"] == 125, roles           # the person's record names no mechanism
    assert roles["background use (coupled application, no mechanism named)"] == 1, roles
    truth[flipped] = "excluded"

    # validation sample
    out = run(folder, "analysis.py", "sample", "--n", "60")
    key = read(os.path.join(folder, "validation", "sample_key.csv"))
    assert len(key) == 60, len(key)
    sheet_a = read(os.path.join(folder, "validation", "coder_A.csv"))
    assert "label_category" not in sheet_a[0] and "stratum" not in sheet_a[0], "coding sheets must be blind"
    assert sheet_a[0]["abstract"].startswith("Synthetic abstract")
    out = run(folder, "analysis.py", "sample", expect="fail")
    assert "Nothing was changed" in out
    out = run(folder, "analysis.py", "validate")
    assert "No record has been coded by both coders" in out

    # two simulated coders: A follows the synthetic truth, B differs on every seventh record
    rng = random.Random(1)
    for coder, noise in (("A", 0), ("B", 7)):
        path = os.path.join(folder, "validation", "coder_%s.csv" % coder)
        rows = read(path)
        for i, row in enumerate(rows):
            label = truth[row["key"]]
            if row["key"] == moved:
                label = "coupled applications"
            if noise and i % noise == 0:
                label = rng.choice(["matching and alignment", "coupled applications", "excluded"])
            row["include"] = "no" if label == "excluded" else "yes"
            row["category"] = "" if label == "excluded" else label
            row["primary_role"] = "" if label == "excluded" else "R1"
        write(path, rows)
    out = run(folder, "analysis.py", "validate")
    results = read(os.path.join(folder, "validation_results.csv"))
    kappas = [r for r in results if r["measure"] == "Cohen's kappa" and r["item"] == "inclusion decision"]
    assert kappas and 0.0 < float(kappas[0]["value"]) <= 1.0, kappas
    pending = [r for r in results if r["item"] == "label disagreements not yet adjudicated"][0]
    assert int(pending["value"]) > 0
    adjudicate = read(os.path.join(folder, "validation", "to_adjudicate.csv"))
    for row in adjudicate:                      # the third person sides with coder A
        row["adjudicated_include"] = row["A_include"]
        row["adjudicated_category"] = row["A_category"]
        row["adjudicator"] = "C"
    write(os.path.join(folder, "validation", "to_adjudicate.csv"), adjudicate)
    out = run(folder, "analysis.py", "validate")
    results = read(os.path.join(folder, "validation_results.csv"))
    assert int([r for r in results if r["item"] == "label disagreements not yet adjudicated"][0]["value"]) == 0
    acc = [r for r in results if r["measure"] == "accuracy"][0]
    assert abs(float(acc["value"]) - 1.0) < 1e-9, acc      # the labels under test reproduce the synthetic truth
    under_test = [r for r in results if r["item"] == "labels under test that are AI labels"][0]
    assert int(under_test["value"]) >= 59, under_test
    assert read(os.path.join(folder, "validation", "to_adjudicate.csv"))[0]["adjudicator"] == "C"
    public = read(os.path.join(folder, "validation", "coded_labels.csv"))
    assert "abstract" not in public[0] and "title" not in public[0]

    out = run(folder, "analysis.py", "describe")
    cues = {r["cue"]: r for r in read(os.path.join(folder, "figures", "abstract_cues.csv"))}
    assert int(cues["abstracts available"]["all"]) == len(read(os.path.join(folder, "included_studies.csv")))
    authors = read(os.path.join(folder, "figures", "authors_by_category.csv"))
    assert authors[0]["author_name"] == "test a" and authors[0]["share_percent"] == "100.0", authors[0]

    out = run(folder, "analysis.py", "figures")
    try:
        import matplotlib  # noqa: F401
        assert os.path.exists(os.path.join(folder, "figures", "studies_per_year.png"))
    except ImportError:
        assert "matplotlib is not installed" in out
    if "--keep" in sys.argv:
        print("Test folder kept: " + folder)
    else:
        shutil.rmtree(folder, ignore_errors=True)
    print("All checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
