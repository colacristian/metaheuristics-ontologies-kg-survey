#!/usr/bin/env python3
"""Write decisions taken by people into the final_* columns of the study files.

Reads validation/applied_labels.csv (one row per record: the decision, the
reason for an exclusion, the category and primary role for an inclusion, and
who decided) and writes it to final_decision, final_reason, final_category,
final_role, screened_by and notes of that record in included_studies.csv or
excluded_studies.csv. The rule and AI columns are not touched, so the label
that the assistant gave stays visible beside the decision of the coders.

A record that already carries a different decision of a person is not
overwritten: the script stops and names it. The one exception is a row of
validation/later_decisions.csv (same columns): a decision taken after the
labels were applied, which replaces the earlier one for that record and says
why in its "decided" column.

Usage (from the repository root):
  python3 scripts/apply_labels.py            # write
  python3 scripts/apply_labels.py --dry-run  # show what would change
  python3 classification_rules.py            # afterwards: moves records between the two files

Standard library only.
"""
import csv
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import classification_rules as cr      # noqa: E402

SOURCE = os.path.join(ROOT, "validation", "applied_labels.csv")
LATER = os.path.join(ROOT, "validation", "later_decisions.csv")


def main():
    dry = "--dry-run" in sys.argv[1:]
    decisions = {row["key"]: row for row in cr.read_csv(SOURCE)}
    if not decisions:
        sys.exit("%s not found or empty." % SOURCE)
    later = {row["key"]: row for row in cr.read_csv(LATER)} if os.path.exists(LATER) else {}
    decisions.update(later)
    files = {path: cr.read_csv(path) for path in (cr.INCLUDED, cr.EXCLUDED)}
    seen, clash = set(), []
    for rows in files.values():
        for row in rows:
            new = decisions.get(row["key"])
            if new is None:
                continue
            seen.add(row["key"])
            old = (row.get("final_decision") or "").strip().lower()
            differs = (old, (row.get("final_category") or "").strip()) != (new["decision"], new["category"])
            if old and differs and row["key"] not in later:
                clash.append(row["key"])
                continue
            note = "%s, December 2026: %s; label before: %s" % (new["source"], new["decided"], new["label_before"])
            if row["key"] in later:
                note = "%s: %s; label before: %s" % (new["source"], new["decided"], new["label_before"])
            row.update(final_decision=new["decision"], final_reason=new["reason"], final_category=new["category"],
                       final_role=new["role"], screened_by=new["screened_by"], notes=note)
    missing = sorted(set(decisions) - seen)
    if missing or clash:
        sys.exit("Stopped, nothing written. Not in the study files: %s. Already decided differently by a person: %s."
                 % (", ".join(missing) or "none", ", ".join(clash) or "none"))
    print("%d decisions %s." % (len(decisions), "would be written" if dry else "written"))
    if not dry:
        for path, rows in files.items():
            cr.write_csv(path, cr.COLUMNS, rows)
        print("Now run: python3 classification_rules.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
