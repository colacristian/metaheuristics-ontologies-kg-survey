#!/usr/bin/env python3
"""Self-test of the validation tool on invented records.   python3 validation_tool/test_tool.py

It starts the server on a free local port with a small invented bundle and checks, over HTTP as a browser
would: that nothing about the label under test reaches a coder during the blind pass, that each step opens
and locks when it should, that users cannot reach each other's steps, and that the export has the columns
that `analysis.py validate` reads.
"""
import csv
import io
import json
import os
import sys
import tempfile
import threading
import urllib.error
import urllib.request
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import server as tool  # noqa: E402

CATS = ["matching and alignment", "learning and enrichment", "maintenance", "graph search and similarity",
        "structures as individuals", "for or about metaheuristics", "coupled applications"]
SECRET_NOTE = "SECRET-REASON-OF-THE-LABEL"
ENV = {"VT_SECRET": "t" * 40, "VT_PASS_A": "passphrase-of-A", "VT_PASS_B": "passphrase-of-B",
       "VT_PASS_C": "passphrase-of-C", "VT_PASS_ADMIN": "passphrase-admin", "VT_SECURE_COOKIE": "0",
       "VT_HOST": "127.0.0.1", "VT_PORT": "0", "VT_NAME_A": "Ana", "VT_NAME_B": "Ben", "VT_NAME_C": "Cy"}


def bundle():
    records = []
    for i in range(10):
        include = i % 3 != 0
        records.append({
            "key": "S%02d" % i, "batch": "sample", "title": "Sample record %d on ontology matching" % i,
            "year": "2020", "venue": "Journal", "doi": "10.1000/s%d" % i if i % 2 else "",
            "abstract": "A genetic algorithm for ontology %d." % i if i != 4 else "",
            "suggestion": {"decision": "include" if include else "exclude", "reason": "" if include else "E2",
                           "category": CATS[i % 7] if include else "", "role": "R1" if include else "",
                           "mechanism": "", "note": "%s-%d" % (SECRET_NOTE, i), "basis": "ai",
                           "sure": "no" if i == 1 else "yes"}})
    for i in range(6):
        records.append({
            "key": "F%02d" % i, "batch": "flagged", "title": "Flagged record %d" % i, "year": "2019", "venue": "",
            "doi": "", "abstract": "Particle swarm and a knowledge graph %d." % i,
            "suggestion": {"decision": "include", "reason": "", "category": "coupled applications", "role": "R3",
                           "mechanism": "d", "note": "%s-F%d" % (SECRET_NOTE, i), "basis": "ai", "sure": "no"}})
    return {"created": "2026-12-08", "seed": 7, "sample_records": 10, "flagged_records": 6,
            "codebook": {"categories": CATS, "roles": ["R1", "R2", "R3", "R4"], "mechanisms": ["a", "b", "c", "d"],
                         "reasons": {"E1": "one", "E2": "two", "E3": "three", "E4": "four"},
                         "role_questions": [{"role": r, "question": "Question for %s?" % r} for r in ("R4", "R2", "R1", "R3")],
                         "role_names": {}, "mechanism_names": {}, "category_roles": {}, "text": "The codebook."},
            "terms": {"structure": r"\bontolog\w*", "metaheuristic": r"\bgenetic algorithm\w*"},
            "records": records}


class Client:
    def __init__(self, base):
        self.base, self.cookie = base, ""

    def call(self, path, body=None, header=True, raw=False):
        request = urllib.request.Request(self.base + path)
        if self.cookie:
            request.add_header("Cookie", self.cookie)
        if body is not None:
            request.data = json.dumps(body).encode()
            request.add_header("Content-Type", "application/json")
            if header:
                request.add_header("X-VT", "1")
        try:
            with urllib.request.urlopen(request, timeout=10) as answer:
                data, status, headers = answer.read(), answer.status, answer.headers
        except urllib.error.HTTPError as error:
            data, status, headers = error.read(), error.code, error.headers
        if headers.get("Set-Cookie"):
            self.cookie = headers["Set-Cookie"].split(";")[0]
        return status, (data if raw else json.loads(data or b"{}")), data.decode("utf-8", "replace") if not raw else ""

    def login(self, user):
        status, _, _ = self.call("/api/login", {"user": user, "passphrase": ENV["VT_PASS_" + user.upper()]})
        assert status == 200, status
        return self


def run(mode):
    work = tempfile.mkdtemp(prefix="vt_test_")
    json.dump(bundle(), open(os.path.join(work, "bundle.json"), "w"))
    server, store, _ = tool.build(dict(ENV, VT_DATA=work, VT_REVEAL=mode))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = "http://127.0.0.1:%d" % server.server_address[1]
    checks = []

    def check(name, condition):
        checks.append(name)
        assert condition, "%s [%s]" % (name, mode)

    anon = Client(base)
    check("no session, no data", anon.call("/api/me")[0] == 401)
    check("a post without the tool's header is refused", anon.call("/api/login", {"user": "A", "passphrase": "x"}, header=False)[0] == 400)
    check("a wrong passphrase is refused", anon.call("/api/login", {"user": "A", "passphrase": "wrong-passphrase"})[0] == 401)
    forged = Client(base); forged.cookie = "vt=A.9999999999.deadbeef"
    check("a forged cookie is refused", forged.call("/api/me")[0] == 401)
    status, page, _ = anon.call("/", raw=True)
    check("the page is served", status == 200 and b"app.js" in page)
    check("no file outside static/ is served", anon.call("/static/../server.py", raw=True)[0] == 404)

    a, b, c, admin = Client(base).login("A"), Client(base).login("B"), Client(base).login("C"), Client(base).login("admin")
    sugg = {r["key"]: r["suggestion"] for r in bundle()["records"]}

    def label_answer(key, other=False):
        s = sugg[key]
        if s["decision"] == "exclude":
            return ({"include": "yes", "category": CATS[0], "primary_role": "R1"} if other
                    else {"include": "no", "exclusion_reason": "E2"})
        if other:
            return {"include": "no", "exclusion_reason": "E1", "notes": "not computational"}
        return {"include": "yes", "category": s["category"], "primary_role": s["role"]}

    # ---- blind pass: nothing about the label may reach the coder
    status, me, text = a.call("/api/me")
    check("coder sees three steps", status == 200 and set(me["steps"]) == {"blind", "reveal", "review"})
    check("nothing about the labels in the overview", SECRET_NOTE not in text and '"suggestion"' not in text)
    check("flagged records closed before the blind pass is submitted", me["steps"]["review"]["open"] is False)
    if mode == "after_submit":
        check("labels closed before the blind pass is submitted", a.call("/api/item?batch=reveal&i=0")[0] == 403)
    check("a coder cannot adjudicate", a.call("/api/item?batch=adjudicate&i=0")[0] == 403)
    check("a coder cannot export", a.call("/api/export", raw=True)[0] == 403)
    check("the adjudicator waits for both coders", c.call("/api/item?batch=adjudicate&i=0")[0] == 403)
    check("the export waits for both coders", admin.call("/api/export", raw=True)[0] == 409)
    check("the admin sees counts only", SECRET_NOTE not in admin.call("/api/me")[2])

    orders = {}
    differ = {"A": {"S01", "S03"}, "B": {"S03", "S05", "S06"}}      # where each coder departs from the label
    for who, client in (("A", a), ("B", b)):
        keys = []
        for i in range(10):
            status, item, text = client.call("/api/item?batch=blind&i=%d" % i)
            check("blind record is served", status == 200 and item["record"])
            check("blind record carries no label and no reason",
                  SECRET_NOTE not in text and "suggestion" not in text and "codings" not in text and "basis" not in text)
            key = item["record"]["key"]
            keys.append(key)
            if i == 0:
                check("an incomplete answer is refused",
                      client.call("/api/save", {"batch": "blind", "key": key, "answer": {"include": "yes"}})[0] == 400)
                check("an unknown category is refused",
                      client.call("/api/save", {"batch": "blind", "key": key,
                                                "answer": {"include": "yes", "category": "nonsense", "primary_role": "R1"}})[0] == 400)
            status, saved, text = client.call("/api/save", {"batch": "blind", "key": key, "opened_doi": i == 2,
                                                            "answer": label_answer(key, other=key in differ[who])})
            check("blind answer saved", status == 200)
            if mode == "per_record":
                check("per record: the answer says whether a comparison follows", saved["reveal"] == (key in differ[who]))
                check("per record: a locked blind answer cannot be changed",
                      client.call("/api/save", {"batch": "blind", "key": key, "answer": label_answer(key)})[0] == 409)
            else:
                check("after submit: saving tells nothing about the label", "reveal" not in saved and SECRET_NOTE not in text)
            if i == 4:
                check("submitting an unfinished pass is refused", client.call("/api/submit", {"batch": "blind"})[0] == 409)
        orders[who] = keys
        check("all sample records were shown once", sorted(keys) == sorted(k for k in sugg if k.startswith("S")))
        check("a record outside the list is refused",
              client.call("/api/save", {"batch": "blind", "key": "F00", "answer": label_answer("F00")})[0] == 404)
    check("the two coders see different orders", orders["A"] != orders["B"])
    check("adjudication still closed with one coder left", a.call("/api/submit", {"batch": "blind"})[0] == 200
          and c.call("/api/item?batch=adjudicate&i=0")[0] == 403)
    check("a submitted blind answer cannot be changed",
          a.call("/api/save", {"batch": "blind", "key": "S00", "answer": label_answer("S00")})[0] == 409)
    check("coder B submits", b.call("/api/submit", {"batch": "blind"})[0] == 200)
    check("a second submission is refused", b.call("/api/submit", {"batch": "blind"})[0] == 409)

    # ---- reveal: only the differing records, with label and reason; the blind answer stays
    for who, client in (("A", a), ("B", b)):
        status, item, text = client.call("/api/item?batch=reveal&i=0")
        check("the comparison lists the differing records", status == 200 and item["total"] == len(differ[who]))
        check("the comparison shows label and reason", item["suggestion"]["note"].startswith(SECRET_NOTE) and item["blind"])
        seen = set()
        for i in range(item["total"]):
            item = client.call("/api/item?batch=reveal&i=%d" % i)[1]
            key = item["record"]["key"]
            seen.add(key)
            change = key == "S03" and who == "A"           # coder A is convinced on one record
            check("answer after the reveal saved", client.call("/api/save", {
                "batch": "reveal", "key": key, "answer": label_answer(key, other=not change)})[0] == 200)
        check("the comparison covered the differing records", seen == differ[who])
        check("a record on which the coder agreed is not in the comparison",
              client.call("/api/item?batch=reveal&key=S00")[0] == 404)
        check("comparison submitted", client.call("/api/submit", {"batch": "reveal"})[0] == 200)

    # ---- flagged records: split between the coders, label shown
    shares = {}
    for who, client in (("A", a), ("B", b)):
        status, item, _ = client.call("/api/item?batch=review&i=0")
        check("flagged records open after the blind pass", status == 200 and item["suggestion"]["note"].startswith(SECRET_NOTE))
        shares[who] = []
        for i in range(item["total"]):
            item = client.call("/api/item?batch=review&i=%d" % i)[1]
            key = item["record"]["key"]
            shares[who].append(key)
            answer = ({"include": "no", "exclusion_reason": "E3"} if key == shares[who][0]
                      else {"include": "yes", "category": "coupled applications", "primary_role": "R3", "mechanism": ["d"]})
            check("review saved", client.call("/api/save", {"batch": "review", "key": key, "answer": answer})[0] == 200)
        check("review submitted", client.call("/api/submit", {"batch": "review"})[0] == 200)
    check("every flagged record has exactly one reviewer",
          sorted(shares["A"] + shares["B"]) == sorted(k for k in sugg if k.startswith("F")) and not set(shares["A"]) & set(shares["B"]))

    # ---- adjudication: both blind answers, no label under test
    disagree = differ["A"] ^ differ["B"]
    status, item, text = c.call("/api/item?batch=adjudicate&i=0")
    check("adjudication lists the blind disagreements", status == 200 and item["total"] == len(disagree))
    for i in range(item["total"]):
        status, item, text = c.call("/api/item?batch=adjudicate&i=%d" % i)
        check("the adjudicator sees both codings and no label",
              len(item["codings"]) == 2 and "suggestion" not in text and SECRET_NOTE not in text)
        check("adjudication without a decision is refused",
              c.call("/api/save", {"batch": "adjudicate", "key": item["record"]["key"], "answer": {"cannot_decide": True}})[0] == 400)
        check("adjudication saved", c.call("/api/save", {"batch": "adjudicate", "key": item["record"]["key"],
                                                         "answer": {"include": "no", "exclusion_reason": "E2", "notes": "settled"}})[0] == 200)
    check("the adjudicator cannot code", c.call("/api/item?batch=blind&i=0")[0] == 403)
    status, item, _ = c.call("/api/item?batch=confirm&i=0")
    check("changed flagged labels go to the adjudicator", status == 200 and item["total"] == 2 and item["suggestion"])
    for i in range(item["total"]):
        item = c.call("/api/item?batch=confirm&i=%d" % i)[1]
        check("confirmation saved", c.call("/api/save", {"batch": "confirm", "key": item["record"]["key"],
                                                         "answer": {"include": "no", "exclusion_reason": "E3"}})[0] == 200)
    check("adjudication submitted", c.call("/api/submit", {"batch": "adjudicate"})[0] == 200)

    # ---- export
    status, data, _ = admin.call("/api/export", raw=True)
    check("export delivered", status == 200)
    archive = zipfile.ZipFile(io.BytesIO(data))
    check("export holds the expected files", set(archive.namelist()) == {
        "coder_A.csv", "coder_B.csv", "to_adjudicate.csv", "after_reveal.csv", "flagged_review.csv", "log.csv", "summary.json"})
    table = lambda name: list(csv.DictReader(io.StringIO(archive.read(name).decode("utf-8"))))
    sheet_a = table("coder_A.csv")
    check("coder sheet has the columns of the blind sheet", list(sheet_a[0].keys()) == tool.SHEET_COLS and len(sheet_a) == 10)
    blind_s03 = next(r for r in sheet_a if r["key"] == "S03")
    check("the exported sheet holds the blind answer, not the one after the reveal",
          (blind_s03["include"], blind_s03["category"]) == ("yes", CATS[0]))
    after = [r for r in table("after_reveal.csv") if r["coder"] == "A"]
    row = next(r for r in after if r["key"] == "S03")
    check("the change after the reveal is recorded apart",
          row["changed_after_reveal"] == "yes" and row["after_include"] == "no" and row["blind_include"] == "yes")
    check("unchanged answers are marked so", sum(1 for r in after if r["changed_after_reveal"] == "yes") == 1)
    adjudicate = table("to_adjudicate.csv")
    check("adjudication file has the columns analysis.py reads",
          list(adjudicate[0].keys()) == tool.ADJ_COLS and {r["key"] for r in adjudicate} == disagree
          and all(r["adjudicated_include"] == "no" and r["adjudicator"] == "Cy" for r in adjudicate))
    flagged = table("flagged_review.csv")
    check("flagged review exported with reviewer and confirmation",
          len(flagged) == 6 and sum(1 for r in flagged if r["changed"] == "yes") == 2
          and all(r["confirmed_by"] == "Cy" for r in flagged if r["changed"] == "yes"))
    summary = json.loads(archive.read("summary.json"))
    check("summary records the mode and the opened links",
          summary["reveal_mode"] == mode and any(o["stage"] == "blind" for o in summary["records_with_doi_link_opened"]))
    server.shutdown()
    return len(checks)


def main():
    total = sum(run(mode) for mode in ("after_submit", "per_record"))
    print("validation tool: %d checks passed (both reveal modes)" % total)


if __name__ == "__main__":
    main()
