#!/usr/bin/env python3
"""Add the records of one more export to a record list that people have
already started to screen, without touching the records that are there.

build_corpus.py builds the record list in one run and gives every record its
key. Once screening has started the list must not be built again, because the
keys would change. This script is for the case where an export has to be
added afterwards (for example a corrected database query): it reads
corpus/records_all.csv, compares every record of the export with it by the
rule of build_corpus.py (same DOI, or same normalized title when a DOI is
missing), and

  - a record that is already in the list and already carries the source
    label is left as it is (it was counted when the list was built);
  - a record that is already in the list from other sources gets the source
    label added to found_in and is counted as a duplicate;
  - a record that is not in the list is appended with a new key.

No existing key or title is changed, and no field that has a value. As in
build_corpus.py, a field that is empty in the list (for example a missing
abstract) is filled from the export; every such case is printed, so that a
record screened without its abstract can be screened again. The counts in
corpus/search_log.json and corpus/flow_counts.txt are updated, and the
addition is recorded there with its date.

Usage (from the repository root):
  python3 scripts/add_export.py scopus_2026-12-09_corrected.csv --label scopus \
          --note "corrected Scopus query of 9 December 2026"
  python3 scripts/add_export.py FILE --label scopus --dry-run

After it, run  python3 classification_rules.py  so that the new records enter
included_studies.csv / excluded_studies.csv, then screen them.

Standard library only. Needs build_corpus.py and retrieve_papers.py in the
same folder.
"""
import argparse
import datetime
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_corpus as bc          # noqa: E402
import retrieve_papers as rp       # noqa: E402


def main():
    ap = argparse.ArgumentParser(description="Add an export to an existing record list, keeping its keys.")
    ap.add_argument("export", help="Scopus CSV or Web of Science tab-delimited export")
    ap.add_argument("--label", required=True, help="source label written to found_in (e.g. scopus, wos)")
    ap.add_argument("--out", default="corpus", help="corpus folder (default: corpus)")
    ap.add_argument("--note", default="", help="one line saying why the export was added")
    ap.add_argument("--date", default=datetime.date.today().isoformat(), help="date of the export (default: today)")
    ap.add_argument("--dry-run", action="store_true", help="report what would change and write nothing")
    args = ap.parse_args()

    path_all = os.path.join(args.out, "records_all.csv")
    log_path = os.path.join(args.out, "search_log.json")
    records = bc.read_records(path_all)
    with open(log_path, encoding="utf-8") as fh:
        log = json.load(fh)
    name = os.path.basename(args.export)
    if any(src.get("file") == name for src in log["sources"]):
        sys.exit("%s was already added (see %s). Nothing written." % (name, log_path))

    by_doi, by_title = {}, {}
    for rec in records:
        if rec["doi"]:
            by_doi[rec["doi"].lower()] = rec
        title = bc.norm_title(rec["title"])
        if title:
            by_title.setdefault(title, rec)

    export = bc.read_export(args.export)
    used = {rec["key"].lower() for rec in records}
    counted, labelled, added, filled = 0, [], [], []
    for rec in export:
        rec["found_in"] = args.label
        if rec["abstract"].strip().lower() in ("[no abstract available]", "no abstract available"):
            rec["abstract"] = ""                # the database's placeholder is not an abstract
        doi, title = rec["doi"].lower(), bc.norm_title(rec["title"])
        hit = by_doi.get(doi) if doi else None
        if hit is None and title:
            hit = by_title.get(title)
            if hit is not None and doi and hit["doi"] and hit["doi"].lower() != doi:
                hit = None                      # same title, two different DOIs: two publications
        if hit is not None and args.label in hit["found_in"].split("; "):
            counted += 1
            continue
        if hit is not None:
            for field in ("doi", "abstract", "year", "type", "venue", "authors", "id", "oa_status", "cited_by"):
                if not hit[field] and rec[field]:
                    hit[field] = rec[field]
                    filled.append((hit["key"], field))
            hit["found_in"] += "; " + args.label
            labelled.append(hit)
            rec = hit
        else:
            key = rp.safe_name(rec["id"] or rec["doi"] or "record_%04d" % (len(records) + 1))
            while key.lower() in used:
                key += "_b"
            used.add(key.lower())
            rec["key"] = key
            rec.update(full_text="not tried", full_text_route="", full_text_source="", pdf_file="", why_not="")
            records.append(rec)
            added.append(rec)
        if rec["doi"]:
            by_doi[rec["doi"].lower()] = rec
        if title:
            by_title.setdefault(title, rec)

    new_to_source = len(labelled) + len(added)
    print("%s: %d records" % (name, len(export)))
    print("  already counted under the label '%s': %d" % (args.label, counted))
    print("  new under that label: %d, of which already in the list from other sources: %d, new to the list: %d"
          % (new_to_source, len(labelled), len(added)))
    for rec in added:
        print("    + %s  %s (%s)" % (rec["key"], rec["title"][:80], rec["year"]))
    for key, field in filled:
        print("    empty field filled from the export: %s  %s" % (key, field))
    if args.dry_run:
        print("Dry run: nothing written.")
        return 0

    log["sources"].append({"source": "%s (records not counted before)" % name, "file": name, "status": "ok",
                           "date": args.date, "label": args.label, "records_in_file": len(export),
                           "already_counted": counted, "records_returned": new_to_source,
                           "records_kept": new_to_source, "new_to_the_list": len(added),
                           "empty_fields_filled": ["%s: %s" % pair for pair in filled], "note": args.note})
    log["identified"] = log.get("identified", 0) + new_to_source
    log["duplicates_removed"] = log.get("duplicates_removed", 0) + len(labelled)
    log["unique"] = len(records)
    with open(log_path, "w", encoding="utf-8") as fh:
        json.dump(log, fh, indent=2)

    have = [r for r in records if r["full_text"] == "yes"]
    missing = [r for r in records if r["full_text"] != "yes"]
    bc.write_csv(path_all, records)
    bc.write_csv(os.path.join(args.out, "records_with_full_text.csv"), have)
    bc.write_csv(os.path.join(args.out, "records_not_retrieved.csv"), missing)

    flow_path = os.path.join(args.out, "flow_counts.txt")
    keep = []
    if os.path.exists(flow_path):
        with open(flow_path, encoding="utf-8") as fh:
            keep = [line.rstrip("\n") for line in fh
                    if line.startswith(("Date:", "Record list:", "Records from", "Added "))]
    keep.append("Added %s from %s: %d records in the file, %d counted before, %d new (%d already in the list "
                "from other sources, %d new to the list)%s"
                % (args.date, name, len(export), counted, new_to_source, len(labelled), len(added),
                   ". " + args.note if args.note else ""))
    keep.append("Records identified in total: %d" % log["identified"])
    keep.append("Duplicates removed: %d" % log["duplicates_removed"])
    keep.append("Unique records: %d" % len(records))
    with open(flow_path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(keep) + "\n")
    print("Written: %s (%d records), %s, %s" % (path_all, len(records), log_path, flow_path))
    return 0


if __name__ == "__main__":
    sys.exit(main())
