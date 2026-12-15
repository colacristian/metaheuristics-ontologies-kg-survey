#!/usr/bin/env python3
"""Validation tool for the survey corpus: blind double coding, then reveal.

One small web service, Python standard library only, one SQLite file.

Who does what
  Coder A, coder B   1. code the random sample blind (no label is ever sent to
                        the browser in this step);
                     2. after the blind answers are locked, see the label under
                        test and its reason for the records where they differ,
                        and keep or change their answer (stored separately);
                     3. review the records that the AI assistant flagged as
                        unsure, with the suggested label shown from the start.
  Adjudicator C      settles the records on which the two blind codings differ,
                     without seeing the label under test; confirms the labels
                     that a reviewer changed in step 3.
  Admin              sees progress counts and downloads the results.

Agreement (Cohen's kappa) and the accuracy of the labels under test are computed
from the blind answers only, by `analysis.py validate` in the repository; this
tool exports the sheets in the format that command reads.

Configuration (environment variables)
  VT_SECRET        random string of at least 32 characters; signs the session cookie
  VT_PASS_A        passphrase of coder A        (at least 12 characters)
  VT_PASS_B        passphrase of coder B
  VT_PASS_C        passphrase of the adjudicator   (optional until it is needed)
  VT_PASS_ADMIN    passphrase for progress and export (optional)
  VT_NAME_A, VT_NAME_B, VT_NAME_C   names written to the exported files
  VT_DATA          folder with bundle.json; the database is created there (default ./data)
  VT_REVEAL        after_submit (default): labels are revealed only after the whole
                   blind pass has been submitted; per_record: after each locked answer
  VT_PORT          default 8080;  VT_HOST default 0.0.0.0
  VT_SECURE_COOKIE 1 (default) marks the cookie Secure; set 0 only for a local test
  VT_TRUST_PROXY   1 to read the client address from X-Forwarded-For
"""
import csv
import datetime
import hashlib
import hmac
import io
import json
import os
import random
import sqlite3
import sys
import threading
import time
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

VERSION = "1.0"
HERE = os.path.dirname(os.path.abspath(__file__))
STATIC = os.path.join(HERE, "static")
CODERS = ("A", "B")
EXCLUDED = "excluded"
CANNOT = "cannot decide from the abstract"
ANSWER_FIELDS = ["include", "exclusion_reason", "category", "primary_role", "secondary_roles",
                 "mechanism", "notes", "cannot_decide"]
SHEET_COLS = ["key", "title", "year", "venue", "doi", "abstract", "include", "exclusion_reason",
              "category", "primary_role", "secondary_roles", "mechanism", "notes"]
ADJ_COLS = ["key", "title", "A_include", "B_include", "A_category", "B_category", "A_role", "B_role",
            "A_notes", "B_notes", "adjudicated_include", "adjudicated_category", "adjudicated_role",
            "adjudicator", "notes"]
# batch -> (stage stored in the database, state that closes it)
STAGE = {"blind": "blind", "reveal": "final", "review": "review",
         "adjudicate": "adjudication", "confirm": "confirmation"}
CLOSED_BY = {"blind": "blind_submitted", "reveal": "final_submitted", "review": "review_submitted",
             "adjudicate": "adjudication_submitted", "confirm": "confirmation_submitted"}


class Refused(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status, self.message = status, message


def now():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def label_of(ans):
    """'excluded', the category, or '' when the answer gives no label."""
    if not ans:
        return ""
    if ans.get("include") == "no":
        return EXCLUDED
    if ans.get("include") == "yes":
        return ans.get("category") or ""
    return ""


def differs(a, b):
    """The rule of analysis.py validate: the labels differ, or both gave a role and the roles differ."""
    if label_of(a) != label_of(b):
        return True
    ra, rb = (a or {}).get("primary_role", ""), (b or {}).get("primary_role", "")
    return bool(ra and rb and ra != rb)


class Store:
    def __init__(self, data_dir, reveal_mode="after_submit", names=None):
        self.reveal_mode = reveal_mode
        self.names = {"A": "Coder A", "B": "Coder B", "C": "Adjudicator", "admin": "Admin"}
        self.names.update({k: v for k, v in (names or {}).items() if v})
        path = os.path.join(data_dir, "bundle.json")
        if not os.path.exists(path):
            sys.exit("%s not found. Run prepare_data.py in the repository and copy data/bundle.json here." % path)
        with open(path, encoding="utf-8") as handle:
            self.bundle = json.load(handle)
        book = self.bundle["codebook"]
        self.categories, self.roles = book["categories"], book["roles"]
        self.mechanisms, self.reasons = book["mechanisms"], book["reasons"]
        self.records = {r["key"]: r for r in self.bundle["records"]}
        self.sample = [r["key"] for r in self.bundle["records"] if r["batch"] == "sample"]
        self.flagged = [r["key"] for r in self.bundle["records"] if r["batch"] == "flagged"]
        self.seed = str(self.bundle.get("seed", 0))
        shuffled = self.shuffled(self.flagged, "flagged-split")
        self.assigned = {"A": set(shuffled[0::2]), "B": set(shuffled[1::2])}
        self.lock = threading.RLock()
        db_path = os.path.join(data_dir, "validation.db")
        try:
            self.db = sqlite3.connect(db_path, check_same_thread=False, isolation_level=None)
            self.db.execute("PRAGMA journal_mode=WAL")
            self.db.execute("BEGIN IMMEDIATE")      # fails at once when the file or its folder cannot be written
            self.db.execute("ROLLBACK")
        except sqlite3.OperationalError as error:
            uid = os.getuid() if hasattr(os, "getuid") else "?"
            sys.exit("Cannot start: the answers file %s cannot be written (%s).\n"
                     "  The service runs as user id %s. That user must own the data folder and the files in it,\n"
                     "  because the database also creates validation.db-wal and validation.db-shm beside the file.\n"
                     "  On the host:  chown -R <uid>:<gid> data   and start the container with the same VT_UID and VT_GID."
                     % (db_path, error, uid))
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS answers (
                coder TEXT NOT NULL, key TEXT NOT NULL, stage TEXT NOT NULL, answer TEXT NOT NULL,
                opened_doi INTEGER NOT NULL DEFAULT 0, saved_at TEXT NOT NULL,
                PRIMARY KEY (coder, key, stage));
            CREATE TABLE IF NOT EXISTS state (
                coder TEXT NOT NULL, name TEXT NOT NULL, at TEXT NOT NULL, PRIMARY KEY (coder, name));
            CREATE TABLE IF NOT EXISTS log (
                id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT NOT NULL, coder TEXT NOT NULL,
                action TEXT NOT NULL, key TEXT NOT NULL DEFAULT '', payload TEXT NOT NULL DEFAULT '');
            CREATE TABLE IF NOT EXISTS meta (name TEXT PRIMARY KEY, value TEXT NOT NULL);
        """)
        # The answers belong to one bundle. Starting on the answers of another bundle would mix two
        # samples and keep steps closed that nobody has coded, so the service refuses to do it.
        mark = hashlib.sha256(("\n".join(sorted(self.sample)) + "|" + "\n".join(sorted(self.flagged)))
                              .encode("utf-8")).hexdigest()[:16]
        other = "Cannot start: the answers file %s belongs to another bundle than data/bundle.json.\n" \
                "  Move validation.db, validation.db-wal and validation.db-shm out of the data folder\n" \
                "  (keep them: they are the record of the earlier coding) and start again." % db_path
        row = self.db.execute("SELECT value FROM meta WHERE name = 'bundle'").fetchone()
        if row is None:
            stored = {r[0] for r in self.db.execute("SELECT DISTINCT key FROM answers")}
            if not stored <= set(self.records):
                sys.exit(other)
            self.db.execute("INSERT INTO meta (name, value) VALUES ('bundle', ?)", (mark,))
        elif row[0] != mark:
            sys.exit(other)

    # ------------------------------------------------------------ small helpers
    def shuffled(self, keys, salt):
        out = sorted(keys)
        random.Random("%s|%s" % (self.seed, salt)).shuffle(out)
        return out

    def order(self, coder, batch):
        """Each coder sees the records in an order of their own, fixed by the seed."""
        keys = self.sample if batch == "sample" else [k for k in self.flagged if k in self.assigned[coder]]
        return self.shuffled(keys, "%s|%s" % (coder, batch))

    def log(self, coder, action, key="", payload=None):
        self.db.execute("INSERT INTO log (at, coder, action, key, payload) VALUES (?,?,?,?,?)",
                        (now(), coder, action, key, json.dumps(payload, ensure_ascii=False) if payload else ""))

    def state(self, coder, name):
        row = self.db.execute("SELECT at FROM state WHERE coder=? AND name=?", (coder, name)).fetchone()
        return row[0] if row else None

    def answers(self, coder, stage):
        rows = self.db.execute("SELECT key, answer, opened_doi, saved_at FROM answers WHERE coder=? AND stage=?",
                               (coder, stage)).fetchall()
        out = {}
        for key, text, opened, at in rows:
            ans = json.loads(text)
            ans["_opened_doi"], ans["_saved_at"] = bool(opened), at
            out[key] = ans
        return out

    def suggestion(self, key):
        s = self.records[key]["suggestion"]
        return {"include": "yes" if s["decision"] == "include" else "no",
                "exclusion_reason": s.get("reason", ""), "category": s.get("category", ""),
                "primary_role": s.get("role", ""), "mechanism": s.get("mechanism", ""),
                "note": s.get("note", ""), "basis": s.get("basis", "ai"), "sure": s.get("sure", "")}

    def public(self, key):
        r = self.records[key]
        return {k: r.get(k, "") for k in ("key", "title", "year", "venue", "doi", "abstract")}

    # ------------------------------------------------------------ answers
    def clean(self, raw, judge=False):
        """Validate one answer from the browser; returns the stored form or raises Refused."""
        if not isinstance(raw, dict):
            raise Refused(400, "The answer is not readable.")
        def text(name, limit=40):
            value = raw.get(name, "")
            return value.strip()[:limit] if isinstance(value, str) else ""
        def several(name, allowed):
            value = raw.get(name, "")
            items = value if isinstance(value, list) else str(value).replace(",", ";").split(";")
            items = [str(i).strip() for i in items]
            return [i for i in allowed if i in items]
        include = text("include").lower()
        cannot = bool(raw.get("cannot_decide")) and not judge
        ans = {"include": "", "exclusion_reason": "", "category": "", "primary_role": "",
               "secondary_roles": "", "mechanism": "", "notes": text("notes", 2000), "cannot_decide": cannot}
        if include == "no":
            reason = text("exclusion_reason").upper()
            if reason not in self.reasons:
                raise Refused(400, "Choose the reason for the exclusion.")
            ans.update(include="no", exclusion_reason=reason)
        elif include == "yes":
            category = text("category", 80).lower()
            role = text("primary_role").upper()
            if category not in self.categories:
                raise Refused(400, "Choose the category.")
            if role and role not in self.roles:
                raise Refused(400, "The primary role is not in the codebook.")
            if not role and not cannot and not judge:
                raise Refused(400, "Choose the primary role, or mark that the abstract does not allow a decision.")
            secondary = [r for r in several("secondary_roles", self.roles) if r != role]
            mechanism = several("mechanism", self.mechanisms) if "R3" in [role] + secondary else []
            ans.update(include="yes", category=category, primary_role=role,
                       secondary_roles="; ".join(secondary), mechanism="; ".join(mechanism))
        elif not cannot:
            raise Refused(400, "Answer the first question: include or not.")
        return ans

    def keys_for(self, user, batch):
        """The records a user may work on in a batch, in the order shown. Raises Refused when closed to them."""
        if batch in ("blind", "reveal", "review"):
            if user not in CODERS:
                raise Refused(403, "This step is for the two coders.")
            if batch == "blind":
                return self.order(user, "sample")
            if batch == "review":
                if not self.state(user, "blind_submitted"):
                    raise Refused(403, "The flagged records open after you have submitted the blind coding.")
                return self.order(user, "flagged")
            blind = self.answers(user, "blind")
            if self.reveal_mode == "after_submit" and not self.state(user, "blind_submitted"):
                raise Refused(403, "The labels are shown after you have submitted the blind coding.")
            return [k for k in self.order(user, "sample") if k in blind and differs(blind[k], self.suggestion(k))]
        if batch in ("adjudicate", "confirm"):
            if user != "C":
                raise Refused(403, "This step is for the adjudicator.")
            if batch == "adjudicate":
                if not all(self.state(c, "blind_submitted") for c in CODERS):
                    raise Refused(403, "Adjudication opens when both coders have submitted the blind coding.")
                a, b = self.answers("A", "blind"), self.answers("B", "blind")
                return [k for k in self.shuffled(self.sample, "adjudicate") if differs(a.get(k), b.get(k))]
            out = []
            for coder in CODERS:
                if not self.state(coder, "review_submitted"):
                    continue
                review = self.answers(coder, "review")
                out += [k for k in self.order(coder, "flagged") if k in review and differs(review[k], self.suggestion(k))]
            return out
        raise Refused(400, "Unknown step.")

    def reviewer_of(self, key):
        return "A" if key in self.assigned["A"] else "B"

    def strip(self, ans):
        return {k: v for k, v in ans.items() if not k.startswith("_")} if ans else None

    def item(self, user, batch, index=None, key=None):
        with self.lock:
            keys = self.keys_for(user, batch)
            saved = self.answers(user, STAGE[batch])
            total = len(keys)
            if key is not None:
                if key not in keys:
                    raise Refused(404, "This record is not in the list.")
                index = keys.index(key)
            if index is None or index < 0:      # first record without an answer
                index = next((i for i, k in enumerate(keys) if k not in saved), total)
            closed = bool(self.state(user, CLOSED_BY[batch]))
            head = {"batch": batch, "total": total, "done": sum(1 for k in keys if k in saved),
                    "closed": closed, "index": index}
            if index >= total:
                return dict(head, record=None)
            key = keys[index]
            out = dict(head, record=self.public(key), answer=self.strip(saved.get(key)))
            if batch == "blind":
                # per_record mode: a saved blind answer cannot be changed any more
                out["locked"] = closed or (self.reveal_mode == "per_record" and key in saved)
                return out          # never anything about the label under test
            out["locked"] = closed
            if batch == "reveal":
                out["blind"] = self.strip(self.answers(user, "blind").get(key))
                out["suggestion"] = self.suggestion(key)
            elif batch == "review":
                out["suggestion"] = self.suggestion(key)
            elif batch == "adjudicate":
                out["codings"] = [{"who": "Coder %s" % c, "answer": self.strip(self.answers(c, "blind").get(key))}
                                  for c in CODERS]
            elif batch == "confirm":
                reviewer = self.reviewer_of(key)
                out["suggestion"] = self.suggestion(key)
                out["codings"] = [{"who": "Reviewer (coder %s)" % reviewer,
                                   "answer": self.strip(self.answers(reviewer, "review").get(key))}]
            return out

    def save(self, user, batch, key, raw, opened=False):
        with self.lock:
            if key not in self.keys_for(user, batch):
                raise Refused(404, "This record is not in the list.")
            if self.state(user, CLOSED_BY[batch]):
                raise Refused(409, "This step has been submitted and can no longer be changed.")
            stage = STAGE[batch]
            exists = self.db.execute("SELECT 1 FROM answers WHERE coder=? AND key=? AND stage=?",
                                     (user, key, stage)).fetchone()
            if batch == "blind" and self.reveal_mode == "per_record" and exists:
                raise Refused(409, "This blind answer is locked.")
            ans = self.clean(raw, judge=batch in ("adjudicate", "confirm"))
            self.db.execute(
                "INSERT INTO answers (coder, key, stage, answer, opened_doi, saved_at) VALUES (?,?,?,?,?,?) "
                "ON CONFLICT (coder, key, stage) DO UPDATE SET answer=excluded.answer, saved_at=excluded.saved_at, "
                "opened_doi=MAX(opened_doi, excluded.opened_doi)",
                (user, key, stage, json.dumps(ans, ensure_ascii=False), 1 if opened else 0, now()))
            self.log(user, "save " + stage, key, ans)
            out = {"ok": True}
            if batch == "blind" and self.reveal_mode == "per_record":
                out["reveal"] = differs(ans, self.suggestion(key))
            return out

    def opened(self, user, batch, key):
        with self.lock:
            if key not in self.keys_for(user, batch):
                raise Refused(404, "This record is not in the list.")
            self.db.execute("UPDATE answers SET opened_doi=1 WHERE coder=? AND key=? AND stage=?",
                            (user, key, STAGE[batch]))
            self.log(user, "opened doi " + STAGE[batch], key)
            return {"ok": True}

    def submit(self, user, batch):
        with self.lock:
            keys = self.keys_for(user, batch)
            if self.state(user, CLOSED_BY[batch]):
                raise Refused(409, "Already submitted.")
            if batch == "reveal" and not self.state(user, "blind_submitted"):
                raise Refused(409, "Submit the blind coding first.")
            saved = self.answers(user, STAGE[batch])
            missing = [k for k in keys if k not in saved]
            if missing:
                raise Refused(409, "%d record(s) have no answer yet." % len(missing))
            self.db.execute("INSERT INTO state (coder, name, at) VALUES (?,?,?)", (user, CLOSED_BY[batch], now()))
            self.log(user, "submit " + batch, payload={"records": len(keys)})
            return {"ok": True}

    # ------------------------------------------------------------ overview
    def progress(self, user, batch):
        try:
            keys = self.keys_for(user, batch)
        except Refused as refusal:
            return {"open": False, "why": refusal.message, "submitted": self.state(user, CLOSED_BY[batch])}
        saved = self.answers(user, STAGE[batch])
        return {"open": True, "total": len(keys), "done": sum(1 for k in keys if k in saved),
                "submitted": self.state(user, CLOSED_BY[batch])}

    def me(self, user):
        with self.lock:
            out = {"user": user, "name": self.names.get(user, user), "version": VERSION,
                   "reveal_mode": self.reveal_mode}
            if user in CODERS:
                out["steps"] = {b: self.progress(user, b) for b in ("blind", "reveal", "review")}
            elif user == "C":
                out["steps"] = {b: self.progress(user, b) for b in ("adjudicate", "confirm")}
            else:
                out["coders"] = {c: {"name": self.names[c],
                                     "steps": {b: self.progress(c, b) for b in ("blind", "reveal", "review")}}
                                 for c in CODERS}
                out["adjudicator"] = {"name": self.names["C"],
                                      "steps": {b: self.progress("C", b) for b in ("adjudicate", "confirm")}}
                out["export_ready"] = all(self.state(c, "blind_submitted") for c in CODERS)
            return out

    def config(self):
        book = self.bundle["codebook"]
        return {"categories": book["categories"], "roles": book["roles"], "role_questions": book["role_questions"],
                "role_names": book.get("role_names", {}), "category_roles": book.get("category_roles", {}),
                "mechanism_names": book.get("mechanism_names", {}),
                "mechanisms": book["mechanisms"], "reasons": book["reasons"], "text": book["text"],
                "terms": self.bundle.get("terms", {})}

    # ------------------------------------------------------------ export
    def export(self):
        """-> bytes of a zip with the sheets for analysis.py validate and the records of the later steps."""
        with self.lock:
            if not all(self.state(c, "blind_submitted") for c in CODERS):
                raise Refused(409, "The export opens when both coders have submitted the blind coding.")
            blind = {c: self.answers(c, "blind") for c in CODERS}
            final = {c: self.answers(c, "final") for c in CODERS}
            review = {c: self.answers(c, "review") for c in CODERS}
            judged = self.answers("C", "adjudication")
            confirmed = self.answers("C", "confirmation")
            files = {}

            def table(name, cols, rows):
                out = io.StringIO()
                writer = csv.DictWriter(out, fieldnames=cols, extrasaction="ignore", lineterminator="\n")
                writer.writeheader()
                writer.writerows(rows)
                files[name] = out.getvalue()

            def notes(ans):
                text = ans.get("notes", "")
                if ans.get("cannot_decide") and CANNOT not in text.lower():
                    text = (CANNOT + ". " + text).strip()
                return text

            def decision(ans):
                return {"yes": "include", "no": "exclude"}.get((ans or {}).get("include", ""), "")

            for coder in CODERS:
                rows = []
                for key in self.sample:
                    ans = blind[coder].get(key, {})
                    row = self.public(key)
                    row.update({f: ans.get(f, "") for f in ANSWER_FIELDS if f not in ("notes", "cannot_decide")})
                    row["notes"] = notes(ans)
                    rows.append(row)
                table("coder_%s.csv" % coder, SHEET_COLS, rows)

            rows = []
            for key in self.sample:
                a, b = blind["A"].get(key, {}), blind["B"].get(key, {})
                if not differs(a, b):
                    continue
                j = judged.get(key, {})
                rows.append({"key": key, "title": self.records[key]["title"],
                             "A_include": decision(a), "B_include": decision(b),
                             "A_category": a.get("category", ""), "B_category": b.get("category", ""),
                             "A_role": a.get("primary_role", ""), "B_role": b.get("primary_role", ""),
                             "A_notes": notes(a), "B_notes": notes(b),
                             "adjudicated_include": j.get("include", ""),
                             "adjudicated_category": j.get("category", ""),
                             "adjudicated_role": j.get("primary_role", ""),
                             "adjudicator": self.names["C"] if j else "", "notes": j.get("notes", "")})
            table("to_adjudicate.csv", ADJ_COLS, rows)

            rows = []
            for coder in CODERS:
                for key in self.sample:
                    b, s = blind[coder].get(key, {}), self.suggestion(key)
                    shown = differs(b, s)
                    f = final[coder].get(key) if shown else None
                    after = f or b
                    rows.append({
                        "coder": coder, "key": key, "title": self.records[key]["title"],
                        "blind_include": b.get("include", ""), "blind_exclusion_reason": b.get("exclusion_reason", ""),
                        "blind_category": b.get("category", ""), "blind_role": b.get("primary_role", ""),
                        "label_include": s["include"], "label_exclusion_reason": s["exclusion_reason"],
                        "label_category": s["category"], "label_role": s["primary_role"], "label_basis": s["basis"],
                        "differed_from_label": "yes" if shown else "no",
                        "seen_after_reveal": "yes" if f else "no",
                        "after_include": after.get("include", ""),
                        "after_exclusion_reason": after.get("exclusion_reason", ""),
                        "after_category": after.get("category", ""), "after_role": after.get("primary_role", ""),
                        "changed_after_reveal": "yes" if f and differs(f, b) else "no",
                        "notes_after_reveal": (f or {}).get("notes", "")})
            table("after_reveal.csv", list(rows[0].keys()) if rows else ["coder", "key"], rows)

            rows = []
            for key in self.flagged:
                coder = self.reviewer_of(key)
                r, s, c = review[coder].get(key, {}), self.suggestion(key), confirmed.get(key, {})
                rows.append({
                    "key": key, "title": self.records[key]["title"], "reviewer": self.names[coder] if r else "",
                    "label_include": s["include"], "label_exclusion_reason": s["exclusion_reason"],
                    "label_category": s["category"], "label_role": s["primary_role"],
                    "label_mechanism": s["mechanism"],
                    "reviewed_include": r.get("include", ""), "reviewed_exclusion_reason": r.get("exclusion_reason", ""),
                    "reviewed_category": r.get("category", ""), "reviewed_role": r.get("primary_role", ""),
                    "reviewed_secondary_roles": r.get("secondary_roles", ""),
                    "reviewed_mechanism": r.get("mechanism", ""),
                    "changed": ("yes" if differs(r, s) else "no") if r else "", "reviewer_notes": notes(r) if r else "",
                    "confirmed_include": c.get("include", ""), "confirmed_category": c.get("category", ""),
                    "confirmed_role": c.get("primary_role", ""), "confirmed_by": self.names["C"] if c else "",
                    "confirmation_notes": c.get("notes", "")})
            table("flagged_review.csv", list(rows[0].keys()) if rows else ["key"], rows)

            log = self.db.execute("SELECT at, coder, action, key, payload FROM log ORDER BY id").fetchall()
            table("log.csv", ["at", "user", "action", "key", "payload"],
                  [dict(zip(["at", "user", "action", "key", "payload"], row)) for row in log])

            states = self.db.execute("SELECT coder, name, at FROM state ORDER BY at").fetchall()
            opened = self.db.execute("SELECT coder, stage, COUNT(*) FROM answers WHERE opened_doi=1 "
                                     "GROUP BY coder, stage").fetchall()
            summary = {
                "tool_version": VERSION, "exported_at": now(), "reveal_mode": self.reveal_mode,
                "bundle": {k: self.bundle.get(k) for k in ("created", "seed", "sample_records", "flagged_records")},
                "names": self.names,
                "submitted": [{"user": c, "step": n, "at": at} for c, n, at in states],
                "records_with_doi_link_opened": [{"user": c, "stage": s, "records": n} for c, s, n in opened],
                "sample_records": len(self.sample),
                "blind_disagreements_for_adjudication": len(files["to_adjudicate.csv"].splitlines()) - 1,
                "note": ("coder_A.csv and coder_B.csv hold the blind answers. Copy them and to_adjudicate.csv "
                         "into validation/ in the repository and run: python3 analysis.py validate"),
            }
            files["summary.json"] = json.dumps(summary, indent=1, ensure_ascii=False)
            self.log("admin", "export")
            out = io.BytesIO()
            with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
                for name, text in files.items():
                    archive.writestr(name, text)
            return out.getvalue()


# ------------------------------------------------------------------ web layer
class Auth:
    def __init__(self, secret, passes, secure=True):
        self.secret, self.passes, self.secure = secret.encode(), passes, secure
        self.failed, self.guard = {}, threading.Lock()

    def token(self, user, hours=12):
        expires = str(int(time.time()) + hours * 3600)
        body = "%s.%s" % (user, expires)
        return body + "." + hmac.new(self.secret, body.encode(), hashlib.sha256).hexdigest()

    def user_of(self, token):
        try:
            user, expires, mac = token.split(".")
        except (ValueError, AttributeError):
            return None
        good = hmac.new(self.secret, ("%s.%s" % (user, expires)).encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(mac, good) or not expires.isdigit() or int(expires) < time.time():
            return None
        return user if user in self.passes else None

    def login(self, address, user, phrase):
        with self.guard:
            count, until = self.failed.get(address, (0, 0))
            if until > time.time():
                raise Refused(429, "Too many attempts. Try again in a few minutes.")
        known = self.passes.get(user)
        good = bool(known) and hmac.compare_digest(hashlib.sha256(str(phrase).encode()).digest(),
                                                   hashlib.sha256(known.encode()).digest())
        with self.guard:
            if good:
                self.failed.pop(address, None)
            else:
                count += 1
                self.failed[address] = (0, time.time() + 300) if count >= 5 else (count, 0)
        if not good:
            time.sleep(1)
            raise Refused(401, "The passphrase is not right for this user.")
        return self.token(user)


TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
         ".css": "text/css; charset=utf-8", ".svg": "image/svg+xml"}


def make_handler(store, auth, trust_proxy=False):
    class Handler(BaseHTTPRequestHandler):
        server_version = "validation-tool/" + VERSION

        def log_message(self, fmt, *args):          # request lines hold no passphrases; keep them short
            sys.stderr.write("%s %s\n" % (now(), fmt % args))

        def send(self, status, body, ctype="application/json; charset=utf-8", extra=None):
            data = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode()
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("X-Robots-Tag", "noindex, nofollow")
            self.send_header("Content-Security-Policy",
                             "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
            for name, value in (extra or {}).items():
                self.send_header(name, value)
            self.end_headers()
            self.wfile.write(data)

        def user(self):
            for part in (self.headers.get("Cookie") or "").split(";"):
                name, _, value = part.strip().partition("=")
                if name == "vt":
                    return auth.user_of(value)
            return None

        def address(self):
            if trust_proxy and self.headers.get("X-Forwarded-For"):
                return self.headers["X-Forwarded-For"].split(",")[0].strip()
            return self.client_address[0]

        def body(self):
            length = int(self.headers.get("Content-Length") or 0)
            if length > 65536:
                raise Refused(413, "The request is too large.")
            try:
                return json.loads(self.rfile.read(length) or b"{}")
            except ValueError:
                raise Refused(400, "The request is not readable.")

        def cookie(self, token, age):
            return "vt=%s; Path=/; HttpOnly; SameSite=Strict; Max-Age=%d%s" % (
                token, age, "; Secure" if auth.secure else "")

        def do_GET(self):
            url = urlparse(self.path)
            try:
                if url.path in ("/", "/index.html"):
                    return self.static("app.html")
                if url.path.startswith("/static/"):
                    return self.static(url.path[len("/static/"):])
                if url.path == "/healthz":
                    return self.send(200, {"ok": True})
                if url.path == "/favicon.ico":
                    return self.send(204, b"", "image/x-icon")
                if not url.path.startswith("/api/"):
                    raise Refused(404, "Not found.")
                user = self.user()
                if url.path == "/api/users":
                    roles = {"A": "Coder A", "B": "Coder B", "C": "Adjudicator", "admin": "Admin"}
                    return self.send(200, {"users": [{"id": u, "name": roles[u]}
                                                     for u in ("A", "B", "C", "admin") if u in auth.passes]})
                if not user:
                    raise Refused(401, "Sign in first.")
                query = {k: v[0] for k, v in parse_qs(url.query).items()}
                if url.path == "/api/me":
                    return self.send(200, dict(store.me(user), config=store.config()))
                if url.path == "/api/item":
                    index = int(query["i"]) if query.get("i", "").lstrip("-").isdigit() else None
                    return self.send(200, store.item(user, query.get("batch", ""), index, query.get("key")))
                if url.path == "/api/export":
                    if user != "admin":
                        raise Refused(403, "The export is for the admin user.")
                    name = "validation_export_%s.zip" % datetime.date.today().isoformat()
                    return self.send(200, store.export(), "application/zip",
                                     {"Content-Disposition": 'attachment; filename="%s"' % name})
                raise Refused(404, "Not found.")
            except Refused as refusal:
                self.send(refusal.status, {"error": refusal.message})
            except Exception as error:      # never send a stack trace to the browser
                sys.stderr.write("%s error: %r\n" % (now(), error))
                self.send(500, {"error": "The server could not answer. Nothing was changed."})

        def do_POST(self):
            url = urlparse(self.path)
            try:
                if self.headers.get("X-VT") != "1":         # a page of another site cannot set this header
                    raise Refused(400, "The request did not come from the tool's own page.")
                data = self.body()
                if url.path == "/api/login":
                    token = auth.login(self.address(), str(data.get("user", "")), data.get("passphrase", ""))
                    with store.lock:
                        store.log(str(data.get("user")), "login")
                    return self.send(200, {"ok": True}, extra={"Set-Cookie": self.cookie(token, 12 * 3600)})
                if url.path == "/api/logout":
                    return self.send(200, {"ok": True}, extra={"Set-Cookie": self.cookie("", 0)})
                user = self.user()
                if not user:
                    raise Refused(401, "Sign in first.")
                batch, key = str(data.get("batch", "")), str(data.get("key", ""))
                if batch not in STAGE:
                    raise Refused(400, "Unknown step.")
                if url.path == "/api/save":
                    return self.send(200, store.save(user, batch, key, data.get("answer"),
                                                     bool(data.get("opened_doi"))))
                if url.path == "/api/opened":
                    return self.send(200, store.opened(user, batch, key))
                if url.path == "/api/submit":
                    return self.send(200, store.submit(user, batch))
                raise Refused(404, "Not found.")
            except Refused as refusal:
                self.send(refusal.status, {"error": refusal.message})
            except Exception as error:
                sys.stderr.write("%s error: %r\n" % (now(), error))
                self.send(500, {"error": "The server could not answer. Nothing was changed."})

        def static(self, name):
            path = os.path.normpath(os.path.join(STATIC, name))
            if not path.startswith(STATIC + os.sep) or not os.path.isfile(path):
                raise Refused(404, "Not found.")
            with open(path, "rb") as handle:
                self.send(200, handle.read(), TYPES.get(os.path.splitext(path)[1], "application/octet-stream"))

    return Handler


def settings(env):
    """Read and check the configuration; exits with a plain message when it is not safe to start."""
    problems = []
    secret = env.get("VT_SECRET", "")
    if len(secret) < 32:
        problems.append("VT_SECRET must be a random string of at least 32 characters.")
    passes = {u: env.get("VT_PASS_" + n, "") for u, n in (("A", "A"), ("B", "B"), ("C", "C"), ("admin", "ADMIN"))}
    for user in CODERS:
        if not passes[user]:
            problems.append("VT_PASS_%s is not set." % user)
    passes = {u: p for u, p in passes.items() if p}
    for user, phrase in passes.items():
        if len(phrase) < 12:
            problems.append("The passphrase of %s is shorter than 12 characters." % user)
    if len(set(passes.values())) != len(passes):
        problems.append("Two users have the same passphrase.")
    mode = env.get("VT_REVEAL", "after_submit")
    if mode not in ("after_submit", "per_record"):
        problems.append("VT_REVEAL must be after_submit or per_record.")
    if problems:
        sys.exit("Cannot start:\n  " + "\n  ".join(problems))
    return {"secret": secret, "passes": passes, "mode": mode,
            "names": {"A": env.get("VT_NAME_A"), "B": env.get("VT_NAME_B"), "C": env.get("VT_NAME_C")},
            "data": env.get("VT_DATA", os.path.join(HERE, "data")),
            "host": env.get("VT_HOST", "0.0.0.0"), "port": int(env.get("VT_PORT", "8080")),
            "secure": env.get("VT_SECURE_COOKIE", "1") != "0", "proxy": env.get("VT_TRUST_PROXY", "0") == "1"}


def build(env):
    conf = settings(env)
    store = Store(conf["data"], conf["mode"], conf["names"])
    auth = Auth(conf["secret"], conf["passes"], conf["secure"])
    server = ThreadingHTTPServer((conf["host"], conf["port"]), make_handler(store, auth, conf["proxy"]))
    return server, store, conf


def main():
    server, store, conf = build(os.environ)
    print("Validation tool %s on port %d: %d sample records, %d flagged records, labels revealed %s."
          % (VERSION, conf["port"], len(store.sample), len(store.flagged),
             "after the blind pass is submitted" if conf["mode"] == "after_submit" else "after each locked answer"))
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
