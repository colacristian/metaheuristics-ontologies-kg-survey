#!/usr/bin/env python3
"""Pack a targeted check for the validation tool: validation_tool/data/bundle.json.

The random sample estimates how often the labels are right. This batch is not a
sample: it holds every included record of the groups whose counts the paper
reports and the sample could not secure,

  - studies coded under role R2 (structures as individuals),
  - studies in the category maintenance,
  - studies in the category graph search and similarity,
  - included studies for which no source gave an abstract,

except the records that two coders have already coded blind in the random sample
or whose label was set by a person. The two coders code the batch blind, as they
coded the sample; there are no flagged records in it. Its result corrects labels
and is not an accuracy estimate.

Run it in the repository:

    python3 validation_tool/prepare_targeted.py 2026-12-15

It writes
  validation_targeted_<date>/targeted_key.csv    the labels under test and why each record is in the batch
  validation_targeted_<date>/targeted_info.json  the counts
  validation_tool/data/bundle.json               what the tool shows (abstracts: do not publish)
The bundle that was in data/ is kept beside it under the name given with --keep-as.
"""
import argparse
import csv
import datetime
import glob
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import prepare_data as pd  # noqa: E402  (the helpers of the sample bundle)

AUTHORS_OF_THE_SURVEY = ("oliviu matei", "cristian cola", "bogdan vaduva", "bogdan văduva")   # whole names
GROUPS = ("role R2", "maintenance", "graph search and similarity", "no abstract")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("date", help="date of the batch, YYYY-MM-DD")
    parser.add_argument("--keep-as", default="bundle_second_sample_2026-12-10.json",
                        help="name under which the bundle now in data/ is kept")
    parser.add_argument("--flagged-export", default=os.path.join("..", "validation_export_15_12_2026", "flagged_review.csv"),
                        help="flagged_review.csv of the tool's export, to record who has seen a label")
    args = parser.parse_args()
    datetime.date.fromisoformat(args.date)
    out_dir = os.path.join(ROOT, "validation_targeted_" + args.date)
    if os.path.exists(os.path.join(out_dir, "targeted_key.csv")):
        sys.exit("%s already holds a batch. A batch is drawn once." % os.path.relpath(out_dir, ROOT))

    rules = pd.load("classification_rules.py")
    corpus = pd.load(os.path.join("scripts", "build_corpus.py"))
    codebook = open(os.path.join(ROOT, "taxonomy_codebook.md"), encoding="utf-8").read()
    included = pd.read("included_studies.csv")
    ai = {r["key"]: r for r in pd.read("ai_screening.csv")}
    texts = {r["key"]: r for r in pd.read(os.path.join("corpus", "records_all.csv"))}

    def first(row, *cols):
        for col in cols:
            if (row.get(col) or "").strip():
                return row[col].strip()
        return ""

    coded_blind = {r["key"] for r in pd.read(os.path.join("validation", "sample_key.csv"))}
    first_sample = set()
    for path in glob.glob(os.path.join(ROOT, "validation_first_sample_*", "sample_key.csv")):
        with open(path, encoding="utf-8-sig", newline="") as handle:
            first_sample |= {r["key"] for r in csv.DictReader(handle)}
    seen_by = {}
    flagged_path = os.path.normpath(os.path.join(ROOT, args.flagged_export))
    if os.path.exists(flagged_path):
        with open(flagged_path, encoding="utf-8-sig", newline="") as handle:
            seen_by = {r["key"]: r["reviewer"] for r in csv.DictReader(handle)}
    else:
        print("Note: %s not found; who has seen a label in the flagged review is not recorded." % args.flagged_export)

    records, key_rows = [], []
    counts = {g: {"in_the_corpus": 0, "coded_blind_in_the_sample": 0, "decided_by_a_person": 0, "in_this_batch": 0}
              for g in GROUPS}
    for row in included:
        key = row["key"]
        category, role = first(row, "final_category", "ai_category"), first(row, "final_role", "ai_role")
        abstract = (texts.get(key, {}).get("abstract") or "").strip()
        groups = [g for g, yes in (("role R2", role == "R2"), ("maintenance", category == "maintenance"),
                                   ("graph search and similarity", category == "graph search and similarity"),
                                   ("no abstract", not abstract)) if yes]
        if not groups:
            continue
        human, blind = bool(first(row, "final_decision")), key in coded_blind
        for g in groups:
            counts[g]["in_the_corpus"] += 1
            counts[g]["decided_by_a_person" if human else "coded_blind_in_the_sample" if blind else "in_this_batch"] += 1
        if human or blind:
            continue
        note = ai.get(key, {})
        authors = (row.get("authors") or "").lower()
        records.append({"key": key, "batch": "sample", "title": row["title"], "year": row["year"],
                        "venue": row.get("venue", ""), "doi": row.get("doi", ""), "abstract": abstract,
                        "suggestion": {"decision": "include", "reason": "", "category": category, "role": role,
                                       "mechanism": first(row, "mechanism", "ai_mechanism"),
                                       "note": note.get("ai_note", ""), "basis": "ai", "sure": note.get("ai_sure", "")}})
        key_rows.append({"key": key, "groups": "; ".join(groups), "label_decision": "include",
                         "label_category": category, "label_role": role, "label_basis": "ai",
                         "abstract": "yes" if abstract else "no", "doi": "yes" if row.get("doi", "").strip() else "no",
                         "label_seen_in_flagged_review_by": seen_by.get(key, ""),
                         "in_discarded_first_sample": "yes" if key in first_sample else "no",
                         "author_of_this_survey": "yes" if any(a in authors for a in AUTHORS_OF_THE_SURVEY) else "no",
                         "title": row["title"]})
        if category not in rules.CATEGORIES:
            sys.exit("%s: category '%s' is not in the codebook" % (key, category))

    structure, metaheuristic, _ = corpus.read_terms(os.path.join(ROOT, "scripts", "appendix_M.txt"), False)
    as_regex = lambda terms: "|".join("(?:%s)" % corpus.term_regex(t) for t in terms)
    reasons = {code: text for code, text in rules.REASONS.items() if code != "E5"}
    seed = int(args.date.replace("-", ""))
    bundle = {
        "created": args.date, "seed": seed, "kind": "targeted check",
        "sample_records": len(records), "flagged_records": 0,
        "codebook": {"categories": rules.CATEGORIES, "roles": rules.ROLES, "mechanisms": rules.MECHANISMS,
                     "reasons": reasons, "role_questions": pd.role_questions(codebook), "role_names": pd.ROLE_NAMES,
                     "mechanism_names": pd.MECHANISM_NAMES, "category_roles": pd.CATEGORY_ROLES, "text": codebook},
        "terms": {"structure": as_regex(structure), "metaheuristic": as_regex(metaheuristic)},
        "records": records,
    }

    os.makedirs(out_dir)
    with open(os.path.join(out_dir, "targeted_key.csv"), "w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(key_rows[0].keys()))
        writer.writeheader()
        writer.writerows(key_rows)
    info = {"date": args.date, "seed_of_the_display_order": seed, "records": len(records),
            "without_abstract": sum(1 for r in records if not r["abstract"]),
            "without_abstract_and_without_doi": sum(1 for r in records if not r["abstract"] and not r["doi"]),
            "label_seen_by_one_coder_in_the_flagged_review": sum(1 for r in key_rows if r["label_seen_in_flagged_review_by"]),
            "in_the_discarded_first_sample": sum(1 for r in key_rows if r["in_discarded_first_sample"] == "yes"),
            "with_an_author_of_this_survey": sum(1 for r in key_rows if r["author_of_this_survey"] == "yes"),
            "groups": counts,
            "note": "A record can be in more than one group. Not a random sample: no accuracy is estimated from it."}
    with open(os.path.join(out_dir, "targeted_info.json"), "w", encoding="utf-8") as handle:
        json.dump(info, handle, indent=2, ensure_ascii=False)

    os.makedirs(os.path.dirname(pd.OUT), exist_ok=True)
    if os.path.exists(pd.OUT):
        kept = os.path.join(os.path.dirname(pd.OUT), args.keep_as)
        if os.path.exists(kept):
            sys.exit("%s exists already; give another name with --keep-as." % os.path.relpath(kept, ROOT))
        shutil.move(pd.OUT, kept)
        print("Kept the earlier bundle as %s" % os.path.relpath(kept, ROOT))
    with open(pd.OUT, "w", encoding="utf-8") as handle:
        json.dump(bundle, handle, ensure_ascii=False)
    print("Written: %s, %s" % (os.path.relpath(out_dir, ROOT), os.path.relpath(pd.OUT, ROOT)))
    print(json.dumps(info, indent=2, ensure_ascii=False))
    print("\nThe bundle holds abstracts and labels. Copy it to the server's data folder; do not publish it.")


if __name__ == "__main__":
    main()
