#!/usr/bin/env python3
"""Pack what the validation tool needs into one file: validation_tool/data/bundle.json.

Run it in the repository, after `python3 analysis.py sample`:

    python3 validation_tool/prepare_data.py

It reads
  validation/coder_A.csv        the blind sheet of the random sample (titles and abstracts)
  validation/sample_key.csv     the labels under test for the sample
  validation/sample_info.json   the seed of the sample
  ai_screening.csv              the assistant's labels, reasons and "unsure" flags
  included_studies.csv, excluded_studies.csv   the current labels of all records
  corpus/records_all.csv        abstracts of the flagged records
  taxonomy_codebook.md          shown in the tool as the codebook
  scripts/appendix_M.txt        the search terms, used only to highlight them in the text

The bundle holds abstracts and must not be published: data/ is listed in .gitignore.
The labels are in the bundle because the tool shows them after the blind answers
are locked; the server never sends them to a coder before that.
"""
import csv
import datetime
import importlib.util
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(HERE, "data", "bundle.json")
csv.field_size_limit(10 ** 9)

ROLE_NAMES = {"R1": "object of optimization", "R2": "representation of individuals",
              "R3": "knowledge source", "R4": "description of algorithms"}
MECHANISM_NAMES = {"a": "seeding", "b": "pruning", "c": "biased variation", "d": "fitness shaping"}
# the pairing of categories and roles in the table of categories of the codebook
CATEGORY_ROLES = {
    "matching and alignment": ["R1"], "learning and enrichment": ["R1"], "maintenance": ["R1"],
    "graph search and similarity": ["R1"], "structures as individuals": ["R2"],
    "for or about metaheuristics": ["R3", "R4"], "coupled applications": ["R3"],
}


def load(name):
    spec = importlib.util.spec_from_file_location(os.path.splitext(os.path.basename(name))[0],
                                                  os.path.join(ROOT, name))
    module = importlib.util.module_from_spec(spec)
    sys.path.insert(0, ROOT)
    spec.loader.exec_module(module)
    return module


def read(name):
    path = os.path.join(ROOT, name)
    if not os.path.exists(path):
        sys.exit("%s not found. Run this script in the repository, after  python3 analysis.py sample." % name)
    with open(path, encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def role_questions(text):
    """The four ordered questions of the codebook, as written there."""
    block = text.split("### Primary role", 1)[1].split("Criterion for question", 1)[0]
    found = re.findall(r"(?ms)^\d\.\s+(.*?)(?=^\d\.\s|\Z)", block)
    out = []
    for item in found:
        item = " ".join(item.split())
        role = re.search(r"\bR[1-4]\b", item)
        if role:
            out.append({"role": role.group(0), "question": item})
    if [q["role"] for q in out] != ["R4", "R2", "R1", "R3"]:
        sys.exit("The four role questions were not found in taxonomy_codebook.md in the order R4, R2, R1, R3.")
    return out


def main():
    rules = load("classification_rules.py")
    corpus = load(os.path.join("scripts", "build_corpus.py"))
    codebook = open(os.path.join(ROOT, "taxonomy_codebook.md"), encoding="utf-8").read()
    info = json.load(open(os.path.join(ROOT, "validation", "sample_info.json"), encoding="utf-8"))

    sheet = read(os.path.join("validation", "coder_A.csv"))
    key_rows = {r["key"]: r for r in read(os.path.join("validation", "sample_key.csv"))}
    ai = {r["key"]: r for r in read("ai_screening.csv")}
    current = {}
    for name, decision in (("included_studies.csv", "include"), ("excluded_studies.csv", "exclude")):
        for row in read(name):
            current[row["key"]] = dict(row, _decision=decision)
    texts = {r["key"]: r for r in read(os.path.join("corpus", "records_all.csv"))}

    def first(row, *cols):
        for col in cols:
            if (row.get(col) or "").strip():
                return row[col].strip()
        return ""

    def suggestion(key, decision, category, role, basis):
        row, note = current.get(key, {}), ai.get(key, {})
        return {"decision": decision,
                "reason": first(row, "final_reason", "ai_reason", "rule_reason") if decision == "exclude" else "",
                "category": category if decision == "include" else "",
                "role": role if decision == "include" else "",
                "mechanism": first(row, "mechanism", "ai_mechanism") if decision == "include" else "",
                "note": note.get("ai_note", "") if basis == "ai" else first(row, "notes"),
                "basis": basis, "sure": note.get("ai_sure", "") if basis == "ai" else ""}

    records, problems = [], []
    for row in sheet:
        key = row["key"]
        label = key_rows.get(key)
        if not label:
            sys.exit("Record %s of the blind sheet is not in validation/sample_key.csv." % key)
        now = current.get(key, {})
        if now and now["_decision"] != label["label_decision"]:
            problems.append("%s: the label under test (%s) is no longer the label in the corpus files (%s)"
                            % (key, label["label_decision"], now["_decision"]))
        records.append({"key": key, "batch": "sample", "title": row["title"], "year": row["year"],
                        "venue": row["venue"], "doi": row["doi"], "abstract": row["abstract"],
                        "suggestion": suggestion(key, label["label_decision"], label["label_category"],
                                                 label["label_role"], label["label_basis"])})
    in_sample = {r["key"] for r in records}

    skipped = {"already decided by a person": 0, "other version of an included study (E5)": 0, "not in the corpus files": 0}
    for key, note in ai.items():
        if (note.get("ai_sure") or "").strip().lower() != "no" or key in in_sample:
            continue
        row = current.get(key)
        if not row:
            skipped["not in the corpus files"] += 1
            continue
        if first(row, "final_decision"):
            skipped["already decided by a person"] += 1
            continue
        if first(row, "final_reason", "ai_reason") == "E5":
            skipped["other version of an included study (E5)"] += 1
            continue
        text = texts.get(key, {})
        records.append({"key": key, "batch": "flagged", "title": row["title"], "year": row["year"],
                        "venue": row.get("venue", ""), "doi": row.get("doi", ""), "abstract": text.get("abstract", ""),
                        "suggestion": suggestion(key, row["_decision"], first(row, "final_category", "ai_category"),
                                                 first(row, "final_role", "ai_role"), "ai")})

    structure, metaheuristic, _ = corpus.read_terms(os.path.join(ROOT, "scripts", "appendix_M.txt"), False)
    as_regex = lambda terms: "|".join("(?:%s)" % corpus.term_regex(t) for t in terms)
    reasons = {code: text for code, text in rules.REASONS.items() if code != "E5"}

    bundle = {
        "created": datetime.date.today().isoformat(),
        "seed": info.get("seed", 0),
        "sample_records": sum(1 for r in records if r["batch"] == "sample"),
        "flagged_records": sum(1 for r in records if r["batch"] == "flagged"),
        "codebook": {"categories": rules.CATEGORIES, "roles": rules.ROLES, "mechanisms": rules.MECHANISMS,
                     "reasons": reasons, "role_questions": role_questions(codebook), "role_names": ROLE_NAMES,
                     "mechanism_names": MECHANISM_NAMES, "category_roles": CATEGORY_ROLES, "text": codebook},
        "terms": {"structure": as_regex(structure), "metaheuristic": as_regex(metaheuristic)},
        "records": records,
    }
    for record in records:          # the labels must fit the codebook, or the tool would show nonsense
        s = record["suggestion"]
        if s["decision"] == "include" and s["category"] not in rules.CATEGORIES:
            problems.append("%s: category '%s' is not in the codebook" % (record["key"], s["category"]))
        if s["decision"] == "exclude" and s["reason"] not in reasons:
            problems.append("%s: exclusion reason '%s' is not E1 to E4" % (record["key"], s["reason"]))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as handle:
        json.dump(bundle, handle, ensure_ascii=False)

    human = sum(1 for r in records if r["batch"] == "sample" and r["suggestion"]["basis"] == "human")
    print("Written: %s (%.1f MB)" % (os.path.relpath(OUT, ROOT), os.path.getsize(OUT) / 1e6))
    print("  random sample: %d records (%d without an abstract; %d whose label was set by a person)"
          % (bundle["sample_records"], sum(1 for r in records if r["batch"] == "sample" and not r["abstract"]), human))
    print("  flagged records outside the sample: %d (%d without an abstract)"
          % (bundle["flagged_records"], sum(1 for r in records if r["batch"] == "flagged" and not r["abstract"])))
    for why, count in skipped.items():
        if count:
            print("  flagged records left out, %s: %d" % (why, count))
    if problems:
        print("\nCheck before use:")
        for line in problems:
            print("  " + line)
    print("\nThe bundle holds abstracts and labels. Copy it to the server's data folder; do not publish it.")


if __name__ == "__main__":
    main()
