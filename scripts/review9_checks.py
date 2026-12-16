#!/usr/bin/env python3
"""Checks asked for in the review of 16 December 2026. Nothing here changes a label.

  python3 scripts/review9_checks.py

1. Coupled applications by what the abstract offers: a mechanism named, an abstract that names none, no abstract.
2. The validation figures with the label that the two coders settled for W2468013040 as its reference,
   beside the figures as computed with the adjudicated reference (the adjudicator is an author of that study).
3. Algorithm families named in the matching studies, with the studies that carry the most frequent Scopus
   author identifier kept apart. Needs the authors' Scopus exports of the primary query, which are not redistributed.
4. Included studies among the records of the broad Scopus query of 15 December 2026 (same exports needed).

Written: figures/applications_by_evidence.csv, validation/reference_sensitivity.csv,
figures/matching_families_by_group.csv, sensitivity_2026-12-15/coverage_reconciliation.json
"""
import csv, json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import analysis as an           # noqa: E402
import classification_rules as cr   # noqa: E402

csv.field_size_limit(10 ** 9)
PRIMARY_EXPORTS = ("scopus.csv", "scopus_2026-12-09.csv", "scopus_2026-12-09_corrected.csv")
BROAD_EXPORT = "scopus_2026-12-15_string9_title_abs_key.csv"
SET_ASIDE = {"W2468013040": "structures as individuals"}


def read(path, encoding="utf-8-sig"):
    with open(os.path.join(ROOT, path), encoding=encoding, newline="") as handle:
        return list(csv.DictReader(handle))


def write(path, columns, rows):
    with open(os.path.join(ROOT, path), "w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def applications(included, records):
    abstract = {r["key"]: (r.get("abstract") or "").strip() for r in records}
    apps = [r for r in included if an.effective(r)[1] == "coupled applications"]
    named = [r for r in apps if (r.get("mechanism") or r.get("ai_mechanism") or "").strip()]
    silent = [r for r in apps if r not in named]
    with_abs = [r for r in silent if abstract.get(r["key"])]
    without = [r for r in silent if not abstract.get(r["key"])]
    named_without_abs = [r for r in named if not abstract.get(r["key"])]
    rows = [{"group": "abstract names a mechanism", "studies": len(named)},
            {"group": "abstract available, names no mechanism", "studies": len(with_abs)},
            {"group": "no abstract in any source", "studies": len(without)},
            {"group": "all coupled applications", "studies": len(apps)}]
    write("figures/applications_by_evidence.csv", ["group", "studies"], rows)
    print("1. coupled applications:", "; ".join("%s: %d" % (r["group"], r["studies"]) for r in rows),
          "| mechanism named without an abstract: %d" % len(named_without_abs))


def validation():
    key = {k["key"]: k for k in read("validation/sample_key.csv")}
    coded = read("validation/coded_labels.csv")
    seed = json.load(open(os.path.join(ROOT, "validation", "sample_info.json"), encoding="utf-8"))["seed"]
    out = []
    for name, override in (("adjudicated reference, as computed", {}),
                           ("with the coders' label for W2468013040", SET_ASIDE)):
        reference = {r["key"]: override.get(r["key"], r["reference_label"]) for r in coded if r["reference_label"]}
        n = {}
        for k in reference:
            n[key[k]["stratum"]] = n.get(key[k]["stratum"], 0) + 1
        by = {}
        for k, ref in reference.items():
            row = key[k]
            tested = an.norm(row["label_category"]) if row["label_decision"] == "include" else an.EXCLUDED_LABEL
            by.setdefault(row["stratum"], []).append((tested, ref, float(row["stratum_size"]) / n[row["stratum"]]))
        items = [i for rows in by.values() for i in rows]
        low, high = an.bootstrap(by, an.accuracy, seed)
        correct = sum(1 for t, r, w in items if t == r)
        out.append({"reference": name, "class": "all labels", "measure": "accuracy", "value": an.fmt(an.accuracy(items)),
                    "ci_low": an.fmt(low), "ci_high": an.fmt(high), "n": len(items), "correct_in_sample": correct})
        for target in [an.EXCLUDED_LABEL] + cr.CATEGORIES:
            for index, measure in enumerate(("precision", "recall")):
                value = an.scores(items, target)[index]
                lo, hi = an.bootstrap(by, lambda rows, i=index, t=target: an.scores(rows, t)[i], seed + index)
                support = sum(1 for t, r, w in items if (t if measure == "precision" else r) == target)
                confirmed = sum(1 for t, r, w in items if t == target and r == target)
                out.append({"reference": name, "class": target, "measure": measure,
                            "value": "" if value is None else an.fmt(value),
                            "ci_low": "" if lo is None or value is None else an.fmt(lo),
                            "ci_high": "" if hi is None or value is None else an.fmt(hi),
                            "n": support, "correct_in_sample": confirmed})
    write("validation/reference_sensitivity.csv",
          ["reference", "class", "measure", "value", "ci_low", "ci_high", "n", "correct_in_sample"], out)
    print("2. validation, labels under test against the reference:")
    for r in out:
        if r["class"] in ("all labels", "structures as individuals", "coupled applications", "maintenance"):
            print("   %-40s %-28s %-9s %s [%s, %s] n=%s correct=%s" % (r["reference"], r["class"], r["measure"], r["value"],
                                                                     r["ci_low"], r["ci_high"], r["n"], r["correct_in_sample"]))


def title_key(text):
    return re.sub(r"[^a-z0-9]", "", (text or "").lower())[:70]


def groups(included):
    present = [n for n in PRIMARY_EXPORTS if os.path.exists(os.path.join(ROOT, n))]
    if not present:
        print("3. skipped: the Scopus exports of the primary query are not here.")
        return
    by_doi, by_title = {}, {}
    for name in present:
        for rec in read(name):
            if rec.get("DOI"):
                by_doi.setdefault(rec["DOI"].lower(), rec)
            by_title.setdefault(title_key(rec.get("Title")), rec)
    matching = [r for r in included if an.effective(r)[1] == "matching and alignment"]
    method = [r for r in included if an.effective(r)[1] != "coupled applications"]
    pairs = [(r, by_doi.get((r.get("doi") or "").lower()) or by_title.get(title_key(r.get("title")))) for r in matching]
    indexed = [(r, m) for r, m in pairs if m]
    counts = {}
    for r, m in indexed:
        for author_id in {x.strip() for x in (m.get("Author(s) ID") or "").split(";") if x.strip()}:
            counts[author_id] = counts.get(author_id, 0) + 1
    top = max(counts, key=lambda a: (counts[a], a))
    has = lambda m: top in {x.strip() for x in (m.get("Author(s) ID") or "").split(";")}
    sets = [("all matching studies", matching),
            ("indexed in Scopus (primary query)", [r for r, m in indexed]),
            ("with the most frequent author identifier", [r for r, m in indexed if has(m)]),
            ("indexed, without that identifier", [r for r, m in indexed if not has(m)]),
            ("not matched to a Scopus record of the primary query", [r for r, m in pairs if not m])]
    names = [f for f, _ in cr.FAMILIES] if isinstance(cr.FAMILIES, (list, tuple)) else list(cr.FAMILIES)
    rows = []
    for family in names + ["cross-cutting: multi-objective", "cross-cutting: compact", "no family named", "studies"]:
        row = {"family": family}
        for label, group in sets:
            if family == "studies":
                row[label] = len(group)
            elif family == "cross-cutting: multi-objective":
                row[label] = sum(1 for r in group if r.get("multi_objective") == "1")
            elif family == "cross-cutting: compact":
                row[label] = sum(1 for r in group if r.get("compact") == "1")
            elif family == "no family named":
                row[label] = sum(1 for r in group if not (r.get("families") or "").strip())
            else:
                row[label] = sum(1 for r in group if family in [x.strip() for x in (r.get("families") or "").split(";")])
        rows.append(row)
    write("figures/matching_families_by_group.csv", ["family"] + [label for label, _ in sets], rows)
    n_top = len(sets[2][1])
    print("3. most frequent identifier %s on %d of %d matching studies matched to Scopus (of %d)" % (top, n_top, len(indexed), len(matching)))
    for row in rows:
        print("   %-46s %s" % (row["family"], "  ".join("%4d" % row[label] for label, _ in sets)))
    print("   columns: " + "; ".join(label for label, _ in sets))
    print("   method studies %d, matching %d (%.1f%%); without the %d: %d of %d (%.1f%%)"
          % (len(method), len(matching), 100.0 * len(matching) / len(method), n_top, len(matching) - n_top,
             len(method) - n_top, 100.0 * (len(matching) - n_top) / (len(method) - n_top)))


def coverage(included, records):
    needed = ("scopus_2026-12-09_corrected.csv", BROAD_EXPORT)
    if any(not os.path.exists(os.path.join(ROOT, n)) for n in needed):
        print("4. skipped: the Scopus exports are not here.")
        return
    norm = lambda t: re.sub(r"[^a-z0-9]+", " ", (t or "").lower()).strip()
    by_doi = {r["doi"].lower().strip(): r["key"] for r in records if r["doi"].strip()}
    by_title = {norm(r["title"]): r["key"] for r in records}
    inc = {r["key"] for r in included}
    primary = {r["EID"] for r in read(needed[0])}
    found = {"primary": set(), "beyond": set()}
    known_beyond = 0
    for x in read(BROAD_EXPORT):
        doi = x["DOI"].lower().strip()
        key = by_doi.get(doi) if doi and doi in by_doi else by_title.get(norm(x["Title"]))
        if not key:
            continue
        if x["EID"] in primary:
            found["primary"].add(key)
        else:
            known_beyond += 1
            found["beyond"].add(key)
    inc_primary = found["primary"] & inc
    inc_beyond = found["beyond"] & inc
    result = {"records_beyond_the_primary_query_that_match_the_corpus": known_beyond,
              "included_studies_among_records_of_the_primary_query": len(inc_primary),
              "included_studies_among_the_matching_records_beyond_it": len(inc_beyond),
              "of_which_other_editions_of_studies_already_counted": len(inc_beyond & inc_primary),
              "included_studies_among_records_of_the_broad_query": len(inc_primary | inc_beyond),
              "included_studies_not_returned_by_the_broad_query": len(inc - inc_primary - inc_beyond),
              "included_studies": len(inc)}
    summary = json.load(open(os.path.join(ROOT, "sensitivity_2026-12-15", "summary.json"), encoding="utf-8"))
    block = summary["broad_search"]["strata"]["other documents"]["meet_the_criteria"]
    have = result["included_studies_among_records_of_the_broad_query"]
    est, (low, high) = block["estimate_in_frame"], block["interval_in_frame"]
    result["share_of_eligible_studies_retrieved"] = {"estimate": round(have / (have + est), 3),
                                                      "low": round(have / (have + high), 3),
                                                      "high": round(have / (have + low), 3)}
    with open(os.path.join(ROOT, "sensitivity_2026-12-15", "coverage_reconciliation.json"), "w", encoding="utf-8") as handle:
        json.dump(result, handle, indent=2)
    print("4. " + json.dumps(result))


def main():
    included, _ = an.load_studies()
    records = read(os.path.join("corpus", "records_all.csv")) if os.path.exists(os.path.join(ROOT, "corpus", "records_all.csv")) else []
    applications(included, records)
    validation()
    groups(included)
    if records:
        coverage(included, records)


if __name__ == "__main__":
    main()
