#!/usr/bin/env python3
"""Random sample of included studies for the assessment from full texts.

The assessment of evaluation practice needs the full text of a study. Most
full texts are behind paywalls, so the assessment is made on a stratified
random sample, and the missing full texts are obtained by the authors through
their institution.

Frame:  the included studies outside the category "coupled applications".
Strata: the categories. Allocation is proportional to the size of the stratum,
        with a minimum per stratum.
Order:  every stratum is put in a random order with a fixed seed. The first
        records of that order are the sample; the following ones are reserves,
        to be used in that order when a sampled full text cannot be obtained.

Writes, in fulltext/:
  sample.csv        sampled and reserve records, with the position in the random
                    order, the link to the publisher and whether a PDF is present
  to_download.md    the sampled records whose PDF is still missing, as a checklist
  sample_info.json  seed, date, stratum sizes and allocation

Run from the repository root, after scripts/build_corpus.py has looked for open
copies (fulltext/records_all.csv):

  python3 scripts/fulltext_sample.py            # draw the sample (once)
  python3 scripts/fulltext_sample.py --status   # refresh the PDF status and the checklist

Standard library only.
"""
import argparse
import csv
import datetime
import json
import os
import random
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import analysis as an                    # noqa: E402
import classification_rules as cr       # noqa: E402

FT = os.path.join(ROOT, "fulltext")
SAMPLE = os.path.join(FT, "sample.csv")
COLS = ["key", "category", "position_in_stratum", "status", "pdf_present", "year", "title", "venue", "doi", "link"]
SEED = 20261208


def pdf_present(key):
    path = os.path.join(FT, "pdfs", key + ".pdf")
    return os.path.exists(path) and os.path.getsize(path) > 0


def checklist(rows):
    missing = [r for r in rows if r["status"] == "sample" and r["pdf_present"] != "yes"]
    lines = ["# Full texts still to obtain", "",
             "%d of the %d sampled studies have no PDF yet." % (len(missing), sum(1 for r in rows if r["status"] == "sample")),
             "Save each PDF in `fulltext/pdfs/` under the file name given, or under any name in",
             "`fulltext/inbox/` to have it matched to its record later.", ""]
    for category in cr.CATEGORIES:
        part = [r for r in missing if r["category"] == category]
        if not part:
            continue
        lines += ["## %s (%d)" % (category.capitalize(), len(part)), ""]
        for r in part:
            where = r["link"] or "no DOI: search by title"
            lines.append("- [ ] %s (%s). %s  \n      %s  \n      save as `%s.pdf`"
                         % (r["title"], r["year"], r["venue"], where, r["key"]))
        lines.append("")
    with open(os.path.join(FT, "to_download.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))
    return len(missing)


def main():
    ap = argparse.ArgumentParser(description="Sample of included studies for the full-text assessment.")
    ap.add_argument("--n", type=int, default=80, help="sample size (default 80)")
    ap.add_argument("--minimum", type=int, default=3, help="smallest number per category (default 3)")
    ap.add_argument("--seed", type=int, default=SEED)
    ap.add_argument("--status", action="store_true", help="only refresh the PDF status of an existing sample")
    args = ap.parse_args()

    if args.status:
        rows = cr.read_csv(SAMPLE)
        if not rows:
            sys.exit("fulltext/sample.csv not found. Run this script without --status first.")
        for r in rows:
            r["pdf_present"] = "yes" if pdf_present(r["key"]) else "no"
        cr.write_csv(SAMPLE, COLS, rows)
        left = checklist(rows)
        sample = [r for r in rows if r["status"] == "sample"]
        print("%d of %d sampled studies have a PDF; %d still to obtain (fulltext/to_download.md)."
              % (len(sample) - left, len(sample), left))
        return 0

    if os.path.exists(SAMPLE):
        sys.exit("fulltext/sample.csv already exists. Nothing was changed. Use --status to refresh it.")
    included, _ = an.load_studies()
    frame = [r for r in included if an.effective(r)[1] != "coupled applications"]
    strata = {}
    for r in frame:
        strata.setdefault(an.effective(r)[1], []).append(r)
    sizes = {c: len(v) for c, v in strata.items()}
    alloc = an.allocate(sizes, args.n, args.minimum)
    rng = random.Random(args.seed)
    rows = []
    for category in sorted(strata):
        order = sorted(strata[category], key=lambda r: r["key"])
        rng.shuffle(order)
        for position, r in enumerate(order, 1):
            rows.append({"key": r["key"], "category": category, "position_in_stratum": position,
                         "status": "sample" if position <= alloc[category] else "reserve",
                         "pdf_present": "yes" if pdf_present(r["key"]) else "no", "year": r.get("year", ""),
                         "title": r.get("title", ""), "venue": r.get("venue", ""), "doi": r.get("doi", ""),
                         "link": "https://doi.org/" + r["doi"] if r.get("doi") else ""})
    os.makedirs(FT, exist_ok=True)
    cr.write_csv(SAMPLE, COLS, rows)
    with open(os.path.join(FT, "sample_info.json"), "w", encoding="utf-8") as fh:
        json.dump({"date": datetime.date.today().isoformat(), "seed": args.seed, "requested": args.n,
                   "minimum_per_category": args.minimum, "frame": len(frame),
                   "strata": {c: {"size": sizes[c], "sampled": alloc[c]} for c in sorted(sizes)}}, fh, indent=2)
    left = checklist(rows)
    print("Sample of %d from %d studies (seed %d)" % (sum(alloc.values()), len(frame), args.seed))
    for category in sorted(sizes):
        have = sum(1 for r in rows if r["category"] == category and r["status"] == "sample" and r["pdf_present"] == "yes")
        print("  %-30s %3d of %3d   PDF present for %d" % (category, alloc[category], sizes[category], have))
    print("%d full texts still to obtain: fulltext/to_download.md" % left)
    return 0


if __name__ == "__main__":
    sys.exit(main())
