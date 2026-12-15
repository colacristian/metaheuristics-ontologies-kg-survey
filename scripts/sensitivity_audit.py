#!/usr/bin/env python3
"""Sensitivity readings of 15 December 2026: the Gene Ontology records and the broad Scopus query.

    python3 scripts/sensitivity_audit.py            # the counts and estimates reported in the manuscript
    python3 scripts/sensitivity_audit.py --check     # also redraw the sample from the Scopus exports

Reads sensitivity_2026-12-15/gene_ontology_records.csv and broad_search_sample.csv (one row per record
read, with the answers of the AI assistant to the task in ai_screening_task.md) and audit_sample.json
(frame, allocation and seed of the sample), and writes sensitivity_2026-12-15/summary.json.

With --check it needs the three Scopus exports (not redistributed): the corrected primary query, string 5
(without the "gene ontology" exclusion) and string 9 (both term groups in TITLE-ABS-KEY); see
scopus_queries_to_paste.txt. It rebuilds the frame and the sample and compares them with the files.

The readings were made by the AI assistant only. They are estimates of what the search leaves out,
not additions to the corpus, and no person has checked them.
"""
import csv
import json
import os
import random
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "sensitivity_2026-12-15")
csv.field_size_limit(10 ** 9)


def read(path):
    with open(os.path.join(ROOT, path), encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def binom_cdf(k, n, p):
    """P(X <= k) for X ~ Binomial(n, p)."""
    if k < 0:
        return 0.0
    total, term = 0.0, (1 - p) ** n
    for i in range(k + 1):
        total += term
        if p < 1:
            term *= (n - i) / (i + 1) * p / (1 - p)
    return min(1.0, total)


def exact_interval(k, n, alpha=0.05):
    """Clopper-Pearson interval for a proportion, by bisection."""
    def solve(target, kk):
        lo, hi = 0.0, 1.0
        for _ in range(80):
            mid = (lo + hi) / 2
            if binom_cdf(kk, n, mid) > target:
                lo = mid
            else:
                hi = mid
        return (lo + hi) / 2
    low = 0.0 if k == 0 else solve(1 - alpha / 2, k - 1)
    high = 1.0 if k == n else solve(alpha / 2, k)
    return low, high


def count(rows, **conditions):
    return sum(all(r[c] == v for c, v in conditions.items()) for r in rows)


def tally(rows, column):
    out = {}
    for r in rows:
        out[r[column]] = out.get(r[column], 0) + 1
    return dict(sorted(out.items(), key=lambda kv: -kv[1]))


def main():
    go = read("sensitivity_2026-12-15/gene_ontology_records.csv")
    audit = read("sensitivity_2026-12-15/broad_search_sample.csv")
    info = json.load(open(os.path.join(OUT, "audit_sample.json"), encoding="utf-8"))
    enters = "structure enters the method"

    go_in = [r for r in go if r["include"] == "yes"]
    summary = {"gene_ontology": {
        "records_read": len(go), "meet_the_criteria": len(go_in),
        "of_which_structure_enters_the_method": count(go_in, use_of_the_structure=enters),
        "of_which_ontology_only_analyses_the_output": len(go_in) - count(go_in, use_of_the_structure=enters),
        "role": tally(go_in, "role"), "category": tally(go_in, "category"),
        "excluded_by_reason": tally([r for r in go if r["include"] == "no"], "reason")}}
    print("Gene Ontology records read: %d; meet the criteria: %d (structure enters the method: %d)"
          % (len(go), len(go_in), count(go_in, use_of_the_structure=enters)))

    summary["broad_search"] = {"seed": info["seed"], "strata": {}}
    for name, size in info["frame"].items():
        rows = [r for r in audit if r["stratum"] == name]
        hits = [r for r in rows if r["include"] == "yes"]
        block = {"frame": size, "sampled": len(rows), "category_of_those_meeting_the_criteria": tally(hits, "category")}
        for label, k in (("meet_the_criteria", len(hits)),
                         ("meet_the_criteria_and_structure_enters_the_method", count(hits, use_of_the_structure=enters))):
            low, high = exact_interval(k, len(rows))
            block[label] = {"records": k, "share": round(k / len(rows), 3), "interval_95": [round(low, 3), round(high, 3)],
                            "estimate_in_frame": round(k / len(rows) * size),
                            "interval_in_frame": [round(low * size), round(high * size)]}
            print("%-18s %-52s %3d of %3d = %.3f [%.3f, %.3f] -> %d [%d, %d] of %d"
                  % (name, label, k, len(rows), k / len(rows), low, high, round(k / len(rows) * size),
                     round(low * size), round(high * size), size))
        summary["broad_search"]["strata"][name] = block
    with open(os.path.join(OUT, "summary.json"), "w", encoding="utf-8") as handle:
        json.dump(summary, handle, indent=2)
    print("Written: sensitivity_2026-12-15/summary.json")

    if "--check" in sys.argv:
        names = ("scopus_2026-12-09_corrected.csv", "scopus_2026-12-15_string5_with_gene_ontology.csv",
                 "scopus_2026-12-15_string9_title_abs_key.csv", os.path.join("corpus", "records_all.csv"))
        missing = [n for n in names if not os.path.exists(os.path.join(ROOT, n))]
        if missing:
            sys.exit("--check needs these files, which are not redistributed: " + ", ".join(missing))
        base = {r["EID"] for r in read(names[0])}
        corpus = read(names[3])
        norm = lambda t: re.sub(r"[^a-z0-9]+", " ", (t or "").lower()).strip()
        dois = {r["doi"].lower().strip() for r in corpus if r["doi"].strip()}
        titles = {norm(r["title"]) for r in corpus}
        known = lambda x: (x["DOI"].strip() and x["DOI"].lower().strip() in dois) or norm(x["Title"]) in titles
        beyond5 = [x for x in read(names[1]) if x["EID"] not in base]
        beyond9 = [x for x in read(names[2]) if x["EID"] not in base]
        frame = [x for x in beyond9 if not known(x)]
        strata = {"conference review": [x for x in frame if x["Document Type"] == "Conference review"],
                  "other documents": [x for x in frame if x["Document Type"] != "Conference review"]}
        drawn = []
        for name in sorted(strata):
            rows = sorted(strata[name], key=lambda x: x["EID"])
            drawn += [x["EID"] for x in random.Random("%d|%s" % (info["seed"], name)).sample(rows, info["allocation"][name])]
        print("\nstring 5 beyond the primary query: %d (in the corpus already: %d)" % (len(beyond5), sum(bool(known(x)) for x in beyond5)))
        print("string 9 beyond the primary query: %d (in the corpus already: %d); frame %s"
              % (len(beyond9), len(beyond9) - len(frame), {k: len(v) for k, v in strata.items()}))
        same = drawn == [s["eid"] for s in info["sample"]] and set(drawn) == {r["eid"] for r in audit}
        print("sample redrawn with seed %d: %s" % (info["seed"], "identical to the files" if same else "DIFFERENT from the files"))
        read_go = {r["eid"] for r in go}
        print("Gene Ontology records read are those beyond the primary query and not in the corpus: %s"
              % (read_go == {x["EID"] for x in beyond5 if not known(x)}))


if __name__ == "__main__":
    main()
