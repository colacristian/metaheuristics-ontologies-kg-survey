#!/usr/bin/env python3
"""Counts, validation sample, agreement statistics and figures for the survey.

Subcommands (run from the repository root):

  python3 analysis.py counts
      Flow counts and the tables behind the figures, written to figures/*.csv.
      Every table says how many of its labels were decided by a person, how
      many are labels of the AI-assisted reading (ai_screening.csv) and how many
      are still proposals of classification_rules.py.

  python3 analysis.py sample --n 160
      Draws a stratified random sample for independent human validation and
      writes blind coding sheets for two coders (validation/coder_A.csv and
      validation/coder_B.csv). The existing labels are not shown to the coders;
      they are kept in validation/sample_key.csv.

  python3 analysis.py validate
      Reads the two completed coding sheets. Reports the agreement between the
      coders (raw agreement and Cohen's kappa) before adjudication, lists the
      disagreements for a third person to settle (validation/to_adjudicate.csv),
      and, against the agreed or adjudicated labels, the precision, recall and
      F1 of the labels under test. Results go to validation_results.csv.

  python3 analysis.py describe
      Further descriptive tables of the included studies, written to
      figures/*.csv: document types, the most frequent author names per
      category, and how many abstracts contain each of a fixed list of cues
      (a shared benchmark, a statistical test, released code, and so on). The
      cue patterns are in ABSTRACT_CUES below. Needs corpus/records_all.csv.

  python3 analysis.py figures
      Draws the figures from the tables of `counts` (needs matplotlib).

Nothing here estimates or fills in a value that is missing: a statistic that
cannot be computed is written as "n/a" with the reason.

Standard library only, except `figures`. Python 3.8 or later.
"""
import argparse
import csv
import datetime
import json
import os
import random
import re
import sys

import classification_rules as cr

ROOT = cr.ROOT
FIG = os.path.join(ROOT, "figures")
VAL = os.path.join(ROOT, "validation")
RESULTS = os.path.join(ROOT, "validation_results.csv")
SEARCH_LOG = os.path.join(ROOT, "corpus", "search_log.json")
RESULT_COLS = ["section", "item", "measure", "value", "ci_low", "ci_high", "n", "note"]
CODER_COLS = ["key", "title", "year", "venue", "doi", "abstract",
              "include", "exclusion_reason", "category", "primary_role", "secondary_roles", "mechanism", "notes"]
EXCLUDED_LABEL = "excluded"
DEFAULT_SEED = 20261208
BOOTSTRAP = 2000


# ---------------------------------------------------------------- shared
def norm(value):
    return " ".join((value or "").strip().lower().split())


def effective(row):
    """-> (decision, category, basis). A person's decision counts first, then the AI label, then the rule."""
    human = norm(row.get("final_decision"))
    if human in ("include", "exclude"):
        category = norm(row.get("final_category")) or norm(row.get("ai_category")) or norm(row.get("rule_category"))
        return human, (category if human == "include" else ""), "human"
    ai = norm(row.get("ai_decision"))
    if ai in ("include", "exclude"):
        return ai, (norm(row.get("ai_category")) if ai == "include" else ""), "ai"
    return row.get("rule_decision", ""), norm(row.get("rule_category")), "rule"


def first(row, *columns):
    """The first non-empty value among the columns, as typed."""
    for column in columns:
        value = (row.get(column) or "").strip()
        if value:
            return value
    return ""


def label_of(row):
    decision, category, _ = effective(row)
    return category if decision == "include" else EXCLUDED_LABEL


def load_studies():
    included, excluded = cr.read_csv(cr.INCLUDED), cr.read_csv(cr.EXCLUDED)
    if not included and not excluded:
        sys.exit("included_studies.csv and excluded_studies.csv hold no records yet.\n"
                 "Run  python3 scripts/build_corpus.py --search-only  and then  python3 classification_rules.py")
    return included, excluded


def check_vocabulary(rows):
    """Values typed by people that are not in the codebook. Returned, never corrected."""
    problems = []
    for row in rows:
        key = row.get("key", "")
        decision = norm(row.get("final_decision"))
        if decision and decision not in ("include", "exclude"):
            problems.append("%s: final_decision '%s' (use include or exclude)" % (key, row["final_decision"]))
        category = norm(row.get("final_category"))
        if category and category not in cr.CATEGORIES:
            problems.append("%s: final_category '%s' is not in the codebook" % (key, row["final_category"]))
        role = (row.get("final_role") or "").strip().upper()
        if role and role not in cr.ROLES:
            problems.append("%s: final_role '%s' (use R1, R2, R3 or R4)" % (key, row["final_role"]))
        reason = (row.get("final_reason") or "").strip().upper()
        if reason and reason not in cr.REASONS:
            problems.append("%s: final_reason '%s' (use E1, E2, E3 or E4)" % (key, row["final_reason"]))
        if decision == "include" and not category:
            problems.append("%s: included by a person but final_category is empty" % key)
    return problems


def status_line(rows):
    """-> (decided by a person, AI label only, rule proposal only)."""
    basis = [effective(row)[2] for row in rows]
    return basis.count("human"), basis.count("ai"), basis.count("rule")


def fmt(value):
    return "n/a" if value is None else ("%.3f" % value)


def wilson(successes, n, z=1.959964):
    if n == 0:
        return None, None
    p = successes / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / (1 + z * z / n)
    return max(0.0, centre - half), min(1.0, centre + half)


# ---------------------------------------------------------------- counts
def cmd_counts(args):
    included, excluded = load_studies()
    everything = included + excluded
    os.makedirs(FIG, exist_ok=True)
    human, ai_only, rule_only = status_line(everything)
    problems = check_vocabulary(everything)

    # ---- flow
    flow = []
    if os.path.exists(SEARCH_LOG):
        with open(SEARCH_LOG, encoding="utf-8") as fh:
            log = json.load(fh)
        for src in log.get("sources", []):
            if src.get("status") == "ok":
                flow.append(("Records returned by " + src["source"], src.get("records_returned", "")))
                flow.append(("  of which pass the search rule", src.get("records_kept", "")))
            else:
                flow.append(("Search FAILED in " + src["source"], "n/a"))
        flow.append(("Records identified", log.get("identified", "")))
        flow.append(("Duplicates removed", log.get("duplicates_removed", "")))
        flow.append(("Search date", log.get("date", "")))
    else:
        flow.append(("Search log not found (corpus/search_log.json)", "n/a"))
    flow.append(("Unique records screened", len(everything)))
    flow.append(("Records excluded", len(excluded)))
    reasons = {}
    for row in excluded:
        reason = first(row, "final_reason", "ai_reason", "rule_reason").upper() or "reason not recorded"
        reasons[reason] = reasons.get(reason, 0) + 1
    for reason in sorted(reasons):
        flow.append(("  %s %s" % (reason, cr.REASONS.get(reason, "")), reasons[reason]))
    flow.append(("Studies included", len(included)))
    texts = {}
    for row in included:
        state = row.get("full_text") or "not recorded"
        texts[state] = texts.get(state, 0) + 1
    names = {"yes": "full text retrieved", "no": "full text not retrieved", "not tried": "full text not sought yet"}
    for state in sorted(texts):
        flow.append(("  included, %s" % names.get(state, state), texts[state]))
    flow.append(("Decisions made by a person", human))
    flow.append(("Decisions that are AI labels, not yet confirmed by a person", ai_only))
    flow.append(("Decisions that are keyword-rule proposals only", rule_only))
    cr.write_csv(os.path.join(FIG, "flow_counts.csv"), ["stage", "n"], [{"stage": s, "n": n} for s, n in flow])

    # ---- categories
    by_cat = {c: [0, 0, 0] for c in cr.CATEGORIES}
    for row in included:
        _, category, basis = effective(row)
        by_cat.setdefault(category or "(category not set)", [0, 0, 0])[("human", "ai", "rule").index(basis)] += 1
    total = len(included) or 1
    cat_rows = [{"category": c, "studies": h + a + r, "share_percent": "%.1f" % (100.0 * (h + a + r) / total),
                 "labelled_by_a_person": h, "ai_label_only": a, "rule_proposal_only": r}
                for c, (h, a, r) in by_cat.items()]
    cr.write_csv(os.path.join(FIG, "studies_by_category.csv"),
                 ["category", "studies", "share_percent", "labelled_by_a_person", "ai_label_only",
                  "rule_proposal_only"], cat_rows)

    # ---- years
    years = {}
    for row in included:
        year = (row.get("year") or "").strip()[:4]
        year = year if year.isdigit() else "unknown"
        slot = years.setdefault(year, {c: 0 for c in cr.CATEGORIES})
        category = effective(row)[1]
        slot[category] = slot.get(category, 0) + 1
    year_cols = ["year"] + cr.CATEGORIES + ["all"]
    year_rows = [dict({"year": y, "all": sum(v.values())}, **v) for y, v in sorted(years.items())]
    cr.write_csv(os.path.join(FIG, "studies_by_year.csv"), year_cols, year_rows)

    # ---- families (not exclusive)
    family_names = [name for name, _ in cr.FAMILIES]
    table = {f: {c: 0 for c in cr.CATEGORIES} for f in family_names}
    flags = {"multi_objective": {c: 0 for c in cr.CATEGORIES}, "compact": {c: 0 for c in cr.CATEGORIES}}
    none_named = 0
    for row in included:
        category = effective(row)[1]
        named = [f.strip() for f in (row.get("families") or "").split(";") if f.strip()]
        none_named += not named
        for family in named:
            table.setdefault(family, {c: 0 for c in cr.CATEGORIES})
            table[family][category] = table[family].get(category, 0) + 1
        for flag in flags:
            if str(row.get(flag, "")).strip() == "1":
                flags[flag][category] = flags[flag].get(category, 0) + 1
    fam_rows = [dict({"family": f, "all": sum(v.values())}, **v) for f, v in table.items()]
    fam_rows += [dict({"family": "cross-cutting: " + f.replace("_", "-"), "all": sum(v.values())}, **v)
                 for f, v in flags.items()]
    fam_rows.append({"family": "no family named in title or abstract", "all": none_named})
    cr.write_csv(os.path.join(FIG, "families_by_category.csv"), ["family"] + cr.CATEGORIES + ["all"], fam_rows)

    # ---- roles: a person's assignment first, then the AI label; the rules do not assign roles
    # A coupled application whose abstract names no mechanism by which the structure enters the
    # search has no role: it is counted as "background use" (codebook, section 4).
    background = "background use (coupled application, no mechanism named)"
    roles = {r: [0, 0] for r in cr.ROLES + [background]}
    without = 0
    for row in included:
        by_person = (row.get("final_role") or "").strip().upper()
        role = by_person if by_person in cr.ROLES else (row.get("ai_role") or "").strip().upper()
        if role == "R3" and effective(row)[1] == "coupled applications" and \
                not re.search(r"\b[abcd]\b", first(row, "mechanism", "ai_mechanism").lower()):
            role = background
        if role in roles:
            roles[role][0 if by_person in cr.ROLES else 1] += 1
        else:
            without += 1
    role_rows = [{"primary_role": r, "studies": h + a, "assigned_by_a_person": h, "ai_label_only": a}
                 for r, (h, a) in roles.items()]
    role_rows.append({"primary_role": "not assigned yet", "studies": without})
    cr.write_csv(os.path.join(FIG, "studies_by_role.csv"),
                 ["primary_role", "studies", "assigned_by_a_person", "ai_label_only"], role_rows)

    # ---- coupled applications: domain, and how the structure enters the search (role R3)
    domains = {d: 0 for d in cr.DOMAINS}
    for row in included:
        if effective(row)[1] == "coupled applications":
            domain = norm(first(row, "final_domain", "ai_domain")) or "not assigned yet"
            domains[domain] = domains.get(domain, 0) + 1
    cr.write_csv(os.path.join(FIG, "applications_by_domain.csv"), ["domain", "studies"],
                 [{"domain": d, "studies": n} for d, n in domains.items()])
    names = {"a": "a seeding", "b": "b pruning or constraints", "c": "c biased variation", "d": "d fitness shaping"}
    mech = {m: {c: 0 for c in cr.CATEGORIES} for m in list(names.values()) + ["not stated in the abstract"]}
    for row in included:
        by_person = (row.get("final_role") or "").strip().upper()
        role = by_person if by_person in roles else (row.get("ai_role") or "").strip().upper()
        if role != "R3":
            continue
        category = effective(row)[1]
        letters = [x for x in re.split(r"[;,\s]+", first(row, "mechanism", "ai_mechanism").lower()) if x in names]
        for label in ([names[x] for x in sorted(set(letters))] or ["not stated in the abstract"]):
            mech[label][category] = mech[label].get(category, 0) + 1
    cr.write_csv(os.path.join(FIG, "mechanisms_role_R3.csv"), ["mechanism"] + cr.CATEGORIES + ["all"],
                 [dict({"mechanism": m, "all": sum(v.values())}, **v) for m, v in mech.items()])

    # ---- report
    print("Flow")
    for stage, n in flow:
        print("  %-58s %s" % (stage, n))
    print("\nStudies by category")
    for row in cat_rows:
        print("  %-34s %5d  %5s%%   (person: %d, AI label: %d, rule only: %d)"
              % (row["category"], row["studies"], row["share_percent"], row["labelled_by_a_person"],
                 row["ai_label_only"], row["rule_proposal_only"]))
    print("\nTables written to figures/: flow_counts.csv, studies_by_category.csv, studies_by_year.csv,")
    print("families_by_category.csv, studies_by_role.csv, applications_by_domain.csv, mechanisms_role_R3.csv")
    if ai_only:
        print("\n*** %d of %d decisions are AI labels that no person has confirmed. Report them as such, ***"
              % (ai_only, len(everything)))
        print("*** with the validation results, and not as the result of a human screening.          ***")
    if rule_only:
        print("\n*** %d of %d decisions are keyword-rule proposals that nobody has checked. ***" % (rule_only, len(everything)))
        print("*** Do not report counts that rest on them.                               ***")
    if problems:
        print("\n%d value(s) typed in the final_* columns are not in the codebook:" % len(problems))
        for line in problems[:25]:
            print("  " + line)
        if len(problems) > 25:
            print("  ... and %d more" % (len(problems) - 25))
    return 0


# ---------------------------------------------------------------- describe
# Regular expressions looked for in the abstracts (case-insensitive). A count says how many abstracts
# contain the cue, and nothing about whether the study did what the words suggest.
ABSTRACT_CUES = [
    ("names the OAEI benchmark", r"\bOAEI\b|ontology alignment evaluation initiative"),
    ("names a statistical test or significance",
     r"wilcoxon|friedman|mann-whitney|nemenyi|\bholm\b|\banova\b|\bt-test|statistical(ly)? (test|significan)|"
     r"significance test|p\s*<\s*0?\.\d"),
    ("mentions released code or data",
     r"github|gitlab|zenodo|source code|open[- ]source|(code|data|dataset|implementation)s? (is|are) (made )?"
     r"(publicly |freely |openly )?available|publicly available|available (online )?at https?"),
    ("claims a comparison with the state of the art", r"state[- ]of[- ]the[- ]art"),
    ("reports run time or memory",
     r"run(ning)?[- ]?time|execution time|memory (consumption|usage|cost)|time and memory|computational (cost|time)"),
    ("mentions neural networks, embeddings or language models",
     r"neural network|deep learning|embedding|language model|\bBERT\b|transformer|\bLLMs?\b"),
    ("biomedical subject", r"biomedic|medical|anatom|disease|clinical|\bSNOMED|\bFMA\b|\bNCI\b|gene ontology|health"),
    ("sensor or Internet-of-Things subject", r"\bsensors?\b|internet of things|\bIoT\b"),
]
TYPE_GROUPS = [
    ("journal article", r"^article|journal|^review"),
    ("conference paper", r"conference|proceedings|meeting"),
    ("book chapter", r"chapter"),
    ("preprint", r"preprint|posted-content"),
    ("dissertation", r"dissertation|thesis"),
    ("book", r"^book$|monograph|edited"),
]


def author_names(text):
    """-> names as 'surname initial', from the formats of the four sources. Names are not disambiguated."""
    text = (text or "").strip()
    if not text:
        return []
    parts = [p.strip() for p in text.split(";")] if ";" in text else \
        ([p.strip() for p in text.split(",")] if re.fullmatch(r"(\s*[^,]+ [A-Z]{1,3}\.?\s*,?)+", text) else [text])
    names = []
    for part in parts:
        part = re.sub(r"\s+", " ", part).strip(" .")
        if not part:
            continue
        if "," in part:                                   # Surname, Given
            surname, given = [x.strip() for x in part.split(",", 1)]
        else:
            tokens, initials = part.split(" "), []
            while len(tokens) > 1 and re.fullmatch(r"([A-Z]\.?-?){1,4}", tokens[-1]):   # Surname X. Y. or Surname XY
                initials.insert(0, tokens.pop())
            if initials:
                surname, given = " ".join(tokens), "".join(initials)
            else:                                         # Given Surname
                surname, given = tokens[-1], " ".join(tokens[:-1])
        if surname:
            names.append(("%s %s" % (surname, given[:1])).strip().lower())
    return sorted(set(names))


def cmd_describe(args):
    included, _ = load_studies()
    os.makedirs(FIG, exist_ok=True)
    abstracts = {rec.get("key", ""): rec.get("abstract") or "" for rec in cr.read_csv(cr.RECORDS)}
    full = {rec.get("key", ""): rec for rec in cr.read_csv(cr.RECORDS)}
    if not abstracts:
        print("note: corpus/records_all.csv not found, so the abstract cues cannot be counted.")
    cats = cr.CATEGORIES

    types = {name: {c: 0 for c in cats} for name, _ in TYPE_GROUPS}
    types["other or not recorded"] = {c: 0 for c in cats}
    for row in included:
        kind = norm(row.get("type"))
        name = next((n for n, pattern in TYPE_GROUPS if re.search(pattern, kind)), "other or not recorded")
        types[name][effective(row)[1]] = types[name].get(effective(row)[1], 0) + 1
    cr.write_csv(os.path.join(FIG, "document_types.csv"), ["document_type"] + cats + ["all"],
                 [dict({"document_type": t, "all": sum(v.values())}, **v) for t, v in types.items()])

    author_rows = []
    for category in cats:
        rows = [row for row in included if effective(row)[1] == category]
        counts = {}
        for row in rows:
            for name in author_names((full.get(row["key"]) or row).get("authors", "")):
                counts[name] = counts.get(name, 0) + 1
        for name, n in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:10]:
            author_rows.append({"category": category, "author_name": name, "studies": n, "studies_in_category": len(rows),
                                "share_percent": "%.1f" % (100.0 * n / len(rows))})
    cr.write_csv(os.path.join(FIG, "authors_by_category.csv"),
                 ["category", "author_name", "studies", "studies_in_category", "share_percent"], author_rows)

    # Authors by Scopus author identifier, where the authors' own Scopus export is present. The export
    # is not redistributed, so this table can only be rebuilt by someone who has it.
    exports = sorted(name for name in os.listdir(ROOT) if name.lower().startswith("scopus") and name.endswith(".csv"))
    if exports:
        def title_key(text):
            return re.sub(r"[^a-z0-9]", "", (text or "").lower())[:70]
        by_doi, by_title = {}, {}
        for name in exports:
            for rec in cr.read_csv(os.path.join(ROOT, name)):
                if rec.get("DOI"):
                    by_doi.setdefault(rec["DOI"].lower(), rec)
                by_title.setdefault(title_key(rec.get("Title")), rec)
        id_rows = []
        for category in cats:
            rows = [row for row in included if effective(row)[1] == category]
            matched = [by_doi.get((row.get("doi") or "").lower()) or by_title.get(title_key(row.get("title"))) for row in rows]
            matched = [m for m in matched if m]
            counts, names = {}, {}
            for rec in matched:
                ids = [x.strip() for x in (rec.get("Author(s) ID") or "").split(";") if x.strip()]
                full_names = [x.strip() for x in (rec.get("Author full names") or "").split(";") if x.strip()]
                for position, author_id in enumerate(ids):
                    counts[author_id] = counts.get(author_id, 0) + 1
                    if position < len(full_names):
                        names.setdefault(author_id, re.sub(r"\s*\(\d+\)$", "", full_names[position]))
            for author_id, n in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:10]:
                id_rows.append({"category": category, "scopus_author_id": author_id, "name": names.get(author_id, ""),
                                "studies": n, "studies_in_category_indexed_in_scopus": len(matched),
                                "studies_in_category": len(rows),
                                "share_percent": "%.1f" % (100.0 * n / len(matched))})
        cr.write_csv(os.path.join(FIG, "authors_by_scopus_id.csv"),
                     ["category", "scopus_author_id", "name", "studies", "studies_in_category_indexed_in_scopus",
                      "studies_in_category", "share_percent"], id_rows)

    available = {c: 0 for c in cats}
    cues = {label: {c: 0 for c in cats} for label, _ in ABSTRACT_CUES}
    for row in included:
        text = abstracts.get(row["key"], "")
        category = effective(row)[1]
        if not text.strip() or category not in available:
            continue
        available[category] += 1
        for label, pattern in ABSTRACT_CUES:
            if re.search(pattern, text, re.I):
                cues[label][category] += 1
    cue_rows = [dict({"cue": "abstracts available", "all": sum(available.values())}, **available)]
    cue_rows += [dict({"cue": label, "all": sum(v.values())}, **v) for label, v in cues.items()]
    cr.write_csv(os.path.join(FIG, "abstract_cues.csv"), ["cue"] + cats + ["all"], cue_rows)

    print("Written to figures/: document_types.csv, authors_by_category.csv, abstract_cues.csv")
    for row in cue_rows:
        print("  %-58s %s" % (row["cue"], "  ".join("%4d" % row[c] for c in cats) + "  | %4d" % row["all"]))
    print("  columns: " + "; ".join(cats) + " | all")
    return 0


# ---------------------------------------------------------------- sample
def allocate(sizes, n, minimum):
    """Proportional allocation with a floor per stratum; whole stratum when it is smaller than the floor."""
    total = sum(sizes.values())
    if n >= total:
        return dict(sizes)
    alloc = {h: min(size, max(minimum, int(round(n * size / total)))) for h, size in sizes.items()}
    while sum(alloc.values()) > n:
        above = [h for h in alloc if alloc[h] > min(minimum, sizes[h])]
        if not above:
            break
        alloc[max(above, key=lambda h: (alloc[h], h))] -= 1
    while sum(alloc.values()) < n:
        room = [h for h in alloc if alloc[h] < sizes[h]]
        if not room:
            break
        alloc[max(room, key=lambda h: (sizes[h] - alloc[h], h))] += 1
    return alloc


def cmd_sample(args):
    existing = [name for name in ("sample_key.csv", "coder_A.csv", "coder_B.csv")
                if os.path.exists(os.path.join(VAL, name))]
    if existing:
        sys.exit("validation/ already holds %s. Nothing was changed.\n"
                 "To draw a new sample, first rename the validation/ folder so that no coding is lost."
                 % ", ".join(existing))
    included, excluded = load_studies()
    # A record removed as another version of an included study (E5) is outside the sampling frame:
    # a coder who sees one record alone cannot tell that it has a twin.
    twins = [row for row in excluded if first(row, "final_reason", "ai_reason").upper() == "E5"]
    frame = [row for row in included + excluded if row not in twins]
    if twins:
        print("%d record(s) excluded as another version of an included study (E5) are left out of the sampling frame."
              % len(twins))
    # Records of an earlier sample can be left out, for example when that sample was shown to the coders
    # together with its labels and can no longer be coded blind.
    earlier = set()
    for path in args.exclude:
        rows = cr.read_csv(path)
        if not rows or "key" not in rows[0]:
            sys.exit("%s: not a sample key (no 'key' column). Nothing was changed." % path)
        earlier.update(row["key"] for row in rows)
    if earlier:
        before = len(frame)
        frame = [row for row in frame if row["key"] not in earlier]
        print("%d record(s) of earlier sample(s) are left out of the sampling frame." % (before - len(frame)))
    strata = {}
    for row in frame:
        strata.setdefault(label_of(row) or "(category not set)", []).append(row)
    sizes = {h: len(rows) for h, rows in strata.items()}
    population = sum(sizes.values())
    alloc = dict(sizes) if args.all else allocate(sizes, args.n, args.minimum)

    rng = random.Random(args.seed)
    chosen = []
    for stratum in sorted(strata):
        rows = sorted(strata[stratum], key=lambda r: r["key"])
        for row in rng.sample(rows, alloc[stratum]):
            decision, category, basis = effective(row)
            role = first(row, "final_role", "ai_role").upper() if decision == "include" else ""
            chosen.append({"key": row["key"], "stratum": stratum, "stratum_size": sizes[stratum],
                           "sampled_from_stratum": alloc[stratum], "label_decision": decision,
                           "label_category": category, "label_role": role, "label_basis": basis, "_row": row})

    abstracts = {rec.get("key", ""): rec.get("abstract", "") for rec in cr.read_csv(cr.RECORDS)}
    if not abstracts:
        print("note: corpus/records_all.csv not found, so the coding sheets have no abstracts.")
    os.makedirs(VAL, exist_ok=True)
    cr.write_csv(os.path.join(VAL, "sample_key.csv"),
                 ["key", "stratum", "stratum_size", "sampled_from_stratum", "label_decision", "label_category",
                  "label_role", "label_basis"], chosen)
    for coder in ("A", "B"):
        order = list(chosen)
        rng.shuffle(order)                      # a different order for each coder
        sheet = [dict({c: "" for c in CODER_COLS}, key=item["key"], title=item["_row"].get("title", ""),
                      year=item["_row"].get("year", ""), venue=item["_row"].get("venue", ""),
                      doi=item["_row"].get("doi", ""), abstract=abstracts.get(item["key"], ""))
                 for item in order]
        cr.write_csv(os.path.join(VAL, "coder_%s.csv" % coder), CODER_COLS, sheet)
    info = {"date": datetime.date.today().isoformat(), "seed": args.seed, "requested": "all" if args.all else args.n,
            "minimum_per_stratum": args.minimum, "population": population, "sampled": len(chosen),
            "left_out_of_the_frame_E5": len(twins),
            "left_out_of_the_frame_earlier_samples": len(earlier),
            "earlier_samples": [os.path.relpath(os.path.abspath(path), ROOT) for path in args.exclude],
            "strata": {h: {"size": sizes[h], "sampled": alloc[h]} for h in sorted(sizes)},
            "labels_under_test": {basis: sum(1 for c in chosen if c["label_basis"] == basis)
                                  for basis in ("ai", "rule", "human")}}
    with open(os.path.join(VAL, "sample_info.json"), "w", encoding="utf-8") as fh:
        json.dump(info, fh, indent=2)

    print("Sample of %d from %d records (seed %d)" % (len(chosen), population, args.seed))
    for stratum in sorted(sizes):
        print("  %-34s %4d of %d" % (stratum, alloc[stratum], sizes[stratum]))
    print("\nWritten: validation/coder_A.csv, validation/coder_B.csv (blind sheets),")
    print("         validation/sample_key.csv (labels under test; do not show it to the coders),")
    print("         validation/sample_info.json")
    print("Give each coder one sheet and taxonomy_codebook.md. They work separately.")
    return 0


# ---------------------------------------------------------------- validate
def read_sheet(path, who):
    if not os.path.exists(path):
        sys.exit("%s not found. Run  python3 analysis.py sample  first." % path)
    coded, problems = {}, []
    for row in cr.read_csv(path):
        key = row.get("key", "")
        raw = norm(row.get("include"))
        if raw in ("yes", "y", "include", "included", "1", "true"):
            decision = "include"
        elif raw in ("no", "n", "exclude", "excluded", "0", "false"):
            decision = "exclude"
        elif not raw:
            decision = ""
        else:
            decision = ""
            problems.append("coder %s, %s: include '%s' (use yes or no)" % (who, key, row.get("include")))
        category = norm(row.get("category"))
        if category and category not in cr.CATEGORIES:
            problems.append("coder %s, %s: category '%s' is not in the codebook" % (who, key, row.get("category")))
            category = ""
        role = (row.get("primary_role") or "").strip().upper()
        if role and role not in cr.ROLES:
            problems.append("coder %s, %s: primary_role '%s' (use R1 to R4)" % (who, key, row.get("primary_role")))
            role = ""
        if decision == "include" and not category:
            problems.append("coder %s, %s: included but no valid category" % (who, key))
        label = "" if not decision or (decision == "include" and not category) else \
            (category if decision == "include" else EXCLUDED_LABEL)
        coded[key] = {"decision": decision, "category": category if decision == "include" else "",
                      "role": role if decision == "include" else "", "label": label,
                      "notes": row.get("notes", ""), "title": row.get("title", "")}
    return coded, problems


def kappa(pairs):
    """-> (raw agreement, Cohen's kappa or None when it is undefined)."""
    n = len(pairs)
    if n == 0:
        return None, None
    observed = sum(1 for a, b in pairs if a == b) / n
    values = {a for a, _ in pairs} | {b for _, b in pairs}
    expected = sum((sum(1 for a, _ in pairs if a == v) / n) * (sum(1 for _, b in pairs if b == v) / n)
                   for v in values)
    return observed, (None if expected >= 1.0 else (observed - expected) / (1.0 - expected))


def scores(items, target):
    """Weighted precision, recall and F1 of the tested label for one class. items: (test, reference, weight)."""
    tp = sum(w for t, r, w in items if t == target and r == target)
    predicted = sum(w for t, r, w in items if t == target)
    actual = sum(w for t, r, w in items if r == target)
    precision = tp / predicted if predicted else None
    recall = tp / actual if actual else None
    f1 = None if precision is None or recall is None or precision + recall == 0 \
        else 2 * precision * recall / (precision + recall)
    return precision, recall, f1


def accuracy(items):
    total = sum(w for _, _, w in items)
    return sum(w for t, r, w in items if t == r) / total if total else None


def bootstrap(by_stratum, statistic, seed):
    """Percentile interval from resampling within strata. None when the statistic is often undefined."""
    rng = random.Random(seed)
    values = []
    for _ in range(BOOTSTRAP):
        resample = []
        for rows in by_stratum.values():
            resample += [rows[rng.randrange(len(rows))] for _ in rows]
        value = statistic(resample)
        if value is not None:
            values.append(value)
    if len(values) < BOOTSTRAP * 0.9:
        return None, None
    values.sort()
    return values[int(0.025 * len(values))], values[min(len(values) - 1, int(0.975 * len(values)))]


def cmd_validate(args):
    key_rows = cr.read_csv(os.path.join(VAL, "sample_key.csv"))
    if not key_rows:
        sys.exit("validation/sample_key.csv not found. Run  python3 analysis.py sample  first.")
    coder_a, problems_a = read_sheet(os.path.join(VAL, "coder_A.csv"), "A")
    coder_b, problems_b = read_sheet(os.path.join(VAL, "coder_B.csv"), "B")
    problems = problems_a + problems_b
    seed = DEFAULT_SEED
    info_path = os.path.join(VAL, "sample_info.json")
    if os.path.exists(info_path):
        with open(info_path, encoding="utf-8") as fh:
            seed = json.load(fh).get("seed", DEFAULT_SEED)

    blank = {"decision": "", "category": "", "role": "", "label": "", "notes": "", "title": ""}
    both = [k["key"] for k in key_rows
            if coder_a.get(k["key"], blank)["label"] and coder_b.get(k["key"], blank)["label"]]
    if not both:
        print("No record has been coded by both coders yet (%d records in the sample)." % len(key_rows))
        print("validation_results.csv was not changed.")
        for line in problems[:25]:
            print("  " + line)
        return 0

    out = []

    def add(section, item, measure, value, low=None, high=None, n="", note=""):
        out.append({"section": section, "item": item, "measure": measure,
                    "value": value if isinstance(value, (str, int)) else fmt(value),
                    "ci_low": "" if low is None else low if isinstance(low, str) else fmt(low),
                    "ci_high": "" if high is None else high if isinstance(high, str) else fmt(high),
                    "n": n, "note": note})

    add("sample", "records in the sample", "count", len(key_rows))
    add("sample", "records coded by both coders", "count", len(both))
    add("sample", "labels under test that are AI labels", "count",
        sum(1 for k in key_rows if k.get("label_basis") == "ai"))
    add("sample", "labels under test that are keyword-rule proposals", "count",
        sum(1 for k in key_rows if k.get("label_basis") == "rule"))
    add("sample", "labels under test already decided by a person", "count",
        sum(1 for k in key_rows if k.get("label_basis") == "human"),
        note="for these the comparison is not independent")
    add("sample", "random seed", "value", str(seed))
    add("sample", "date of this report", "value", datetime.date.today().isoformat())

    # ---- agreement between the two coders, before adjudication
    def agreement(item, pairs, note=""):
        observed, k = kappa(pairs)
        agree = sum(1 for a, b in pairs if a == b)
        low, high = wilson(agree, len(pairs))
        add("agreement between coders", item, "raw agreement", observed, low, high, len(pairs),
            "Wilson 95% interval. " + note if note else "Wilson 95% interval")
        add("agreement between coders", item, "Cohen's kappa", k, n=len(pairs),
            note="" if k is not None else "undefined: both coders used a single value")

    agreement("inclusion decision", [(coder_a[k]["decision"], coder_b[k]["decision"]) for k in both])
    agreement("label (excluded, or category)", [(coder_a[k]["label"], coder_b[k]["label"]) for k in both])
    in_both = [k for k in both if coder_a[k]["decision"] == "include" and coder_b[k]["decision"] == "include"]
    agreement("category", [(coder_a[k]["category"], coder_b[k]["category"]) for k in in_both],
              "records that both coders include")
    with_role = [k for k in in_both if coder_a[k]["role"] and coder_b[k]["role"]]
    if with_role:
        agreement("primary role", [(coder_a[k]["role"], coder_b[k]["role"]) for k in with_role],
                  "records that both coders include and both gave a role")
    else:
        add("agreement between coders", "primary role", "Cohen's kappa", None, n=0,
            note="no record has a primary role from both coders")

    # ---- disagreements, for the third person
    adj_path = os.path.join(VAL, "to_adjudicate.csv")
    previous = {row.get("key", ""): row for row in cr.read_csv(adj_path)}
    adj_cols = ["key", "title", "A_include", "B_include", "A_category", "B_category", "A_role", "B_role",
                "A_notes", "B_notes", "adjudicated_include", "adjudicated_category", "adjudicated_role",
                "adjudicator", "notes"]
    adj_rows, reference, reference_role, pending = [], {}, {}, 0
    for key in both:
        a, b = coder_a[key], coder_b[key]
        label_agree = a["label"] == b["label"]
        role_agree = a["role"] == b["role"] or not (a["role"] and b["role"])
        if label_agree:
            reference[key] = a["label"]
        if a["role"] and a["role"] == b["role"]:
            reference_role[key] = a["role"]
        if label_agree and role_agree:
            continue
        old = previous.get(key, {})
        row = {"key": key, "title": a["title"] or b["title"],
               "A_include": a["decision"], "B_include": b["decision"], "A_category": a["category"],
               "B_category": b["category"], "A_role": a["role"], "B_role": b["role"],
               "A_notes": a["notes"], "B_notes": b["notes"]}
        row.update({c: old.get(c, "") for c in ("adjudicated_include", "adjudicated_category", "adjudicated_role",
                                                "adjudicator", "notes")})
        adj_rows.append(row)
        decision = norm(row["adjudicated_include"])
        decision = "include" if decision in ("yes", "y", "include") else "exclude" if decision in ("no", "n", "exclude") else ""
        category = norm(row["adjudicated_category"])
        role = row["adjudicated_role"].strip().upper()
        if category and category not in cr.CATEGORIES:
            problems.append("adjudication, %s: category '%s' is not in the codebook" % (key, row["adjudicated_category"]))
            category = ""
        if not label_agree:
            if decision == "exclude":
                reference[key] = EXCLUDED_LABEL
            elif decision == "include" and category:
                reference[key] = category
            else:
                pending += 1
        if role in cr.ROLES and reference.get(key, EXCLUDED_LABEL) != EXCLUDED_LABEL:
            reference_role[key] = role
    cr.write_csv(adj_path, adj_cols, adj_rows)
    add("adjudication", "records on which the coders disagree", "count", len(adj_rows),
        note="inclusion, category or primary role")
    add("adjudication", "label disagreements not yet adjudicated", "count", pending,
        note="left out of the accuracy figures below until they are settled")

    # ---- labels under test against the reference labels
    key_by = {k["key"]: k for k in key_rows}
    per_stratum_n = {}
    for key in reference:
        per_stratum_n[key_by[key]["stratum"]] = per_stratum_n.get(key_by[key]["stratum"], 0) + 1
    by_stratum = {}
    for key, ref in reference.items():
        k = key_by[key]
        tested = norm(k["label_category"]) if k["label_decision"] == "include" else EXCLUDED_LABEL
        weight = float(k["stratum_size"]) / per_stratum_n[k["stratum"]]
        by_stratum.setdefault(k["stratum"], []).append((tested, ref, weight))
    items = [item for rows in by_stratum.values() for item in rows]
    section = "labels under test against reference"
    weighted = "weighted by stratum size; stratified bootstrap 95%% interval, %d resamples" % BOOTSTRAP
    if items:
        low, high = bootstrap(by_stratum, accuracy, seed)
        add(section, "all labels", "accuracy", accuracy(items), low, high, len(items), weighted)
        population = sum(int(k["stratum_size"]) for k in {k["stratum"]: k for k in key_rows}.values())
        acc = accuracy(items)
        add(section, "all labels", "estimated number of mislabelled records in the corpus",
            "%.0f" % ((1 - acc) * population),
            None if high is None else "%.0f" % ((1 - high) * population),
            None if low is None else "%.0f" % ((1 - low) * population),
            population, "(1 - accuracy) x records in the sampled strata; interval from the accuracy interval")
        two = [("included" if t != EXCLUDED_LABEL else EXCLUDED_LABEL,
                "included" if r != EXCLUDED_LABEL else EXCLUDED_LABEL, w) for t, r, w in items]
        two_by = {h: [("included" if t != EXCLUDED_LABEL else EXCLUDED_LABEL,
                       "included" if r != EXCLUDED_LABEL else EXCLUDED_LABEL, w) for t, r, w in rows]
                  for h, rows in by_stratum.items()}
        classes = [("inclusion decision: included", two, two_by, "included")]
        classes += [(c, items, by_stratum, c) for c in [EXCLUDED_LABEL] + cr.CATEGORIES]
        for name, data, data_by, target in classes:
            support_ref = sum(1 for t, r, w in data if r == target)
            support_test = sum(1 for t, r, w in data if t == target)
            if not support_ref and not support_test:
                add(section, name, "precision / recall / F1", None, n=0, note="no record of this class in the sample")
                continue
            for index, measure in enumerate(("precision", "recall", "F1")):
                value = scores(data, target)[index]
                low, high = bootstrap(data_by, lambda rows, i=index, t=target: scores(rows, t)[i], seed + index)
                note = weighted if value is not None else "undefined: no record with this %s label" % (
                    "tested" if measure == "precision" else "reference")
                add(section, name, measure, value, low if value is not None else None,
                    high if value is not None else None,
                    support_test if measure == "precision" else support_ref if measure == "recall" else "", note)
    add("primary role", "records with an agreed or adjudicated primary role", "count", len(reference_role))
    tested_roles = [(k.get("label_role", ""), reference_role[k["key"]]) for k in key_rows
                    if k["key"] in reference_role and k.get("label_role", "")]
    if tested_roles:
        agree = sum(1 for a, b in tested_roles if a == b)
        low, high = wilson(agree, len(tested_roles))
        add("primary role", "role under test against reference role", "raw agreement", agree / len(tested_roles),
            low, high, len(tested_roles), "unweighted; Wilson 95% interval")
    else:
        add("primary role", "role under test against reference role", "raw agreement", None, n=0,
            note="no record has both a role under test and a reference role")

    cr.write_csv(RESULTS, RESULT_COLS, out)
    public = []
    for k in key_rows:
        key = k["key"]
        a, b = coder_a.get(key, blank), coder_b.get(key, blank)
        public.append({"key": key, "stratum": k["stratum"],
                       "label_under_test": norm(k["label_category"]) if k["label_decision"] == "include" else EXCLUDED_LABEL,
                       "label_basis": k.get("label_basis", ""), "coder_A_label": a["label"], "coder_B_label": b["label"],
                       "coder_A_role": a["role"], "coder_B_role": b["role"],
                       "reference_label": reference.get(key, ""), "reference_role": reference_role.get(key, "")})
    cr.write_csv(os.path.join(VAL, "coded_labels.csv"),
                 ["key", "stratum", "label_under_test", "label_basis", "coder_A_label", "coder_B_label",
                  "coder_A_role", "coder_B_role", "reference_label", "reference_role"], public)
    # Confusion matrix: rows are the labels under test, columns the reference labels (sample counts).
    labels = sorted({row["label_under_test"] for row in public} | {row["reference_label"] or "no reference" for row in public})
    matrix = {a: {b: 0 for b in labels} for a in labels}
    for row in public:
        matrix[row["label_under_test"]][row["reference_label"] or "no reference"] += 1
    cr.write_csv(os.path.join(VAL, "confusion_matrix.csv"), ["label_under_test \\ reference"] + labels,
                 [dict({"label_under_test \\ reference": a}, **matrix[a]) for a in labels if any(matrix[a].values())])

    for row in out:
        interval = " [%s, %s]" % (row["ci_low"], row["ci_high"]) if row["ci_low"] else ""
        print("%-36s %-34s %-22s %s%s%s" % (row["section"], row["item"][:34], row["measure"][:22], row["value"],
                                              interval, "  (n=%s)" % row["n"] if row["n"] != "" else ""))
    print("\nWritten: validation_results.csv, validation/to_adjudicate.csv, validation/coded_labels.csv,\n         validation/confusion_matrix.csv")
    if pending:
        print("%d label disagreement(s) wait for the third person: fill the adjudicated_* columns of" % pending)
        print("validation/to_adjudicate.csv and run this command again.")
    if problems:
        print("\n%d value(s) in the coding sheets are not in the codebook and were treated as not coded:" % len(problems))
        for line in problems[:25]:
            print("  " + line)
    return 0


# ---------------------------------------------------------------- figures
def cmd_figures(args):
    cmd_counts(args)
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from matplotlib.ticker import MaxNLocator
    except ImportError:
        print("\nmatplotlib is not installed, so no figure was drawn (pip install matplotlib).")
        print("The tables in figures/*.csv hold the numbers.")
        return 0
    included, excluded = load_studies()
    human, ai_only, rule_only = status_line(included + excluded)
    footnote = ""
    if rule_only:
        footnote = "Draft: %d of %d decisions are keyword-rule proposals that nobody has checked." \
            % (rule_only, human + ai_only + rule_only)
    blue, orange, grey = "#0072B2", "#E69F00", "#555555"
    plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False})

    def finish(fig, name):
        if footnote:
            fig.text(0.01, 0.005, footnote, fontsize=7, color=grey, ha="left", va="bottom")
        fig.tight_layout(rect=(0, 0.04 if footnote else 0, 1, 1))
        for ext in ("png", "pdf"):
            fig.savefig(os.path.join(FIG, "%s.%s" % (name, ext)), dpi=300)
        plt.close(fig)

    rows = [r for r in cr.read_csv(os.path.join(FIG, "studies_by_year.csv")) if r["year"].isdigit()]
    if rows:
        years = [int(r["year"]) for r in rows]
        matching = [int(r["matching and alignment"] or 0) for r in rows]
        other = [int(r["all"] or 0) - m for r, m in zip(rows, matching)]
        fig, ax = plt.subplots(figsize=(6.5, 3.2))
        ax.bar(years, matching, color=blue, label="Matching and alignment")
        ax.bar(years, other, bottom=matching, color=orange, label="All other categories")
        ax.set_xlabel("Publication year")
        ax.set_ylabel("Included studies")
        ax.xaxis.set_major_locator(MaxNLocator(integer=True))
        ax.yaxis.set_major_locator(MaxNLocator(integer=True))
        ax.legend(frameon=False, loc="lower left", bbox_to_anchor=(0, 1.0), ncol=2, borderaxespad=0)
        finish(fig, "studies_per_year")

    rows = cr.read_csv(os.path.join(FIG, "studies_by_category.csv"))
    if rows:
        rows = sorted(rows, key=lambda r: int(r["studies"]))
        fig, ax = plt.subplots(figsize=(6.5, 3.0))
        bars = ax.barh([r["category"].capitalize() for r in rows], [int(r["studies"]) for r in rows], color=blue)
        ax.bar_label(bars, padding=3)
        ax.set_xlabel("Included studies")
        ax.xaxis.set_major_locator(MaxNLocator(integer=True))
        finish(fig, "studies_by_category")

    rows = [r for r in cr.read_csv(os.path.join(FIG, "families_by_category.csv"))
            if not r["family"].startswith(("cross-cutting", "no family"))]
    if rows:
        rows = sorted(rows, key=lambda r: int(r["all"]))
        matching = [int(r["matching and alignment"] or 0) for r in rows]
        other = [int(r["all"]) - m for r, m in zip(rows, matching)]
        names = [r["family"].capitalize() for r in rows]
        fig, ax = plt.subplots(figsize=(6.5, 3.6))
        ax.barh(names, matching, color=blue, label="Matching and alignment")
        ax.barh(names, other, left=matching, color=orange, label="All other categories")
        ax.set_xlabel("Included studies that name the family")      # a study can name several families
        ax.xaxis.set_major_locator(MaxNLocator(integer=True))
        ax.legend(frameon=False, loc="lower right")
        finish(fig, "families_by_category")
    print("\nFigures written to figures/ as PNG and PDF.")
    return 0


def main():
    parser = argparse.ArgumentParser(description="Counts, validation and figures for the survey corpus.")
    sub = parser.add_subparsers(dest="command")
    sub.add_parser("counts", help="flow counts and the tables behind the figures")
    sample = sub.add_parser("sample", help="draw the validation sample and write blind coding sheets")
    sample.add_argument("--n", type=int, default=160, help="sample size (default 160)")
    sample.add_argument("--all", action="store_true", help="code every record instead of a sample")
    sample.add_argument("--minimum", type=int, default=5, help="smallest number per stratum (default 5)")
    sample.add_argument("--seed", type=int, default=DEFAULT_SEED, help="random seed (default %d)" % DEFAULT_SEED)
    sample.add_argument("--exclude", nargs="*", default=[], metavar="SAMPLE_KEY",
                        help="sample_key.csv of earlier sample(s) whose records are left out of the frame")
    sub.add_parser("validate", help="agreement between coders and accuracy of the labels under test")
    sub.add_parser("describe", help="document types, frequent author names and cues in the abstracts")
    sub.add_parser("figures", help="draw the figures (needs matplotlib)")
    args = parser.parse_args()
    commands = {"counts": cmd_counts, "sample": cmd_sample, "validate": cmd_validate, "describe": cmd_describe,
                "figures": cmd_figures}
    if args.command not in commands:
        parser.print_help()
        return 1
    return commands[args.command](args)


if __name__ == "__main__":
    sys.exit(main())
