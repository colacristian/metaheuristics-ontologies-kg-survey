#!/usr/bin/env python3
"""Retrieve full-text PDFs for a list of papers.

Input : a .bib file (entries with a doi field) or any text/CSV file that
        contains DOIs.
Output: pdfs/<key>.pdf            one file per paper that could be retrieved
        retrieval_log.csv         one row per paper: what happened and why
        to_open_manually.md       the papers that are left, with DOI links

Routes, in this order:
  1. Open-access copies listed by OpenAlex (and by Unpaywall when --email is
     given), plus arXiv for arXiv DOIs. These are free to download.
  2. Only with --tdm: the full-text links that publishers register at Crossref
     for text and data mining, and the Elsevier article API when the
     environment variable ELSEVIER_API_KEY is set. Use --tdm only if your
     institution's licence permits text and data mining for that publisher;
     the script is slow on purpose there and stops at --max-per-host files.

The script never signs in anywhere, never solves a check that you are human,
and never downloads from a publisher's reading pages. Whatever it cannot get
by the two routes above goes to to_open_manually.md.

Usage:
  python3 retrieve_papers.py references.bib --email you@university.edu
  python3 retrieve_papers.py references.bib --email you@university.edu --tdm
  python3 retrieve_papers.py dois.txt --dry-run

Standard library only; Python 3.8 or later.
"""
import argparse
import csv
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

DOI_RE = re.compile(r"10\.\d{4,9}/[^\s\"<>{}|\\^`,;]+", re.I)
MAX_BYTES = 80 * 1024 * 1024
_last_call = {}


def log(msg):
    print(msg, flush=True)


# ---------------------------------------------------------------- input
def clean_doi(doi):
    doi = doi.strip().rstrip(".)")
    doi = re.sub(r"^https?://(dx\.)?doi\.org/", "", doi, flags=re.I)
    return doi


def safe_name(text):
    text = re.sub(r"[^A-Za-z0-9._-]+", "_", text).strip("_.")
    return text[:80] or "paper"


def read_bib(path):
    text = open(path, encoding="utf-8").read()
    items = []
    for chunk in re.split(r"(?m)^(?=@)", text):
        m = re.match(r"@(\w+)\s*\{\s*([^,\s]+)\s*,", chunk)
        if not m or m.group(1).lower() in ("comment", "string", "preamble"):
            continue
        key = m.group(2)
        doi = re.search(r"\bdoi\s*=\s*[{\"]\s*([^}\"]+)", chunk, re.I)
        year = re.search(r"\byear\s*=\s*[{\"]?\s*(\d{4})", chunk, re.I)
        title = re.search(r"\btitle\s*=\s*\{+(.*?)\}+\s*,\s*\w+\s*=", chunk, re.I | re.S)
        if not title:
            title = re.search(r"\btitle\s*=\s*\{+(.*?)\}+", chunk, re.I | re.S)
        items.append({
            "key": key,
            "doi": clean_doi(doi.group(1)) if doi else "",
            "year": year.group(1) if year else "",
            "title": re.sub(r"[{}\\]", "", title.group(1)).strip() if title else "",
        })
    return items


def read_doi_list(path):
    text = open(path, encoding="utf-8", errors="replace").read()
    seen, items = set(), []
    for doi in DOI_RE.findall(text):
        doi = clean_doi(doi)
        if doi.lower() in seen:
            continue
        seen.add(doi.lower())
        items.append({"key": safe_name(doi), "doi": doi, "year": "", "title": ""})
    return items


# ---------------------------------------------------------------- http
def fetch(url, delay, headers=None, user_agent="retrieve_papers/1.0", timeout=60):
    """GET with one request per host every `delay` seconds.

    Returns (status, headers, body, final_url); status 0 means no answer."""
    host = urllib.parse.urlsplit(url).netloc.lower()
    wait = _last_call.get(host, 0) + delay - time.time()
    if wait > 0:
        time.sleep(wait)
    req = urllib.request.Request(url, headers={"User-Agent": user_agent, **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read(MAX_BYTES + 1)
            return resp.status, dict(resp.headers.items()), body, resp.geturl()
    except urllib.error.HTTPError as err:
        return err.code, dict(err.headers.items()) if err.headers else {}, b"", url
    except Exception as err:  # timeouts, DNS, TLS, connection reset
        return 0, {"error": str(err)}, b"", url
    finally:
        _last_call[host] = time.time()


def get_json(url, delay, user_agent):
    status, _, body, _ = fetch(url, delay, {"Accept": "application/json"}, user_agent)
    if status != 200 or not body:
        return None
    try:
        return json.loads(body.decode("utf-8"))
    except ValueError:
        return None


def is_pdf(body):
    return body[:1024].lstrip().startswith(b"%PDF") and len(body) <= MAX_BYTES


# ---------------------------------------------------------------- lookups
def oa_candidates(doi, email, delay, user_agent):
    """Open-access PDF addresses, best first, without duplicates."""
    urls = []
    m = re.match(r"10\.48550/arxiv\.(.+)", doi, re.I)
    if m:
        urls.append("https://arxiv.org/pdf/" + m.group(1))

    q = "https://api.openalex.org/works/https://doi.org/" + urllib.parse.quote(doi, safe="/")
    q += "?select=best_oa_location,locations"
    if email:
        q += "&mailto=" + urllib.parse.quote(email)
    data = get_json(q, delay, user_agent) or {}
    locations = [data.get("best_oa_location")] + list(data.get("locations") or [])
    for loc in locations:
        if loc and loc.get("is_oa") and loc.get("pdf_url"):
            urls.append(loc["pdf_url"])

    if email:
        q = "https://api.unpaywall.org/v2/" + urllib.parse.quote(doi, safe="/")
        q += "?email=" + urllib.parse.quote(email)
        data = get_json(q, delay, user_agent) or {}
        locations = [data.get("best_oa_location")] + list(data.get("oa_locations") or [])
        for loc in locations:
            if loc and loc.get("url_for_pdf"):
                urls.append(loc["url_for_pdf"])

    seen, out = set(), []
    for u in urls:
        if u not in seen:
            seen.add(u)
            out.append(u)
    return out


def tdm_candidates(doi, email, delay, user_agent):
    """Full-text links that the publisher registered at Crossref for text mining."""
    q = "https://api.crossref.org/works/" + urllib.parse.quote(doi, safe="/")
    if email:
        q += "?mailto=" + urllib.parse.quote(email)
    data = get_json(q, delay, user_agent) or {}
    links = (data.get("message") or {}).get("link") or []
    pdf, other = [], []
    for link in links:
        if link.get("intended-application") != "text-mining" or not link.get("URL"):
            continue
        ctype = (link.get("content-type") or "").lower()
        if ctype == "application/pdf":
            pdf.append(link["URL"])
        elif ctype in ("unspecified", ""):
            other.append(link["URL"])
    return pdf + other


def elsevier_pdf(doi, delay, user_agent):
    """Elsevier's article API. Returns (body or None, note)."""
    key = os.environ.get("ELSEVIER_API_KEY")
    if not key:
        return None, "Elsevier: set ELSEVIER_API_KEY to use the article API"
    headers = {"X-ELS-APIKey": key, "Accept": "application/pdf"}
    token = os.environ.get("ELSEVIER_INSTTOKEN")
    if token:
        headers["X-ELS-Insttoken"] = token
    url = "https://api.elsevier.com/content/article/doi/" + urllib.parse.quote(doi, safe="/")
    status, resp_headers, body, _ = fetch(url, delay, headers, user_agent)
    els_status = " ".join(v for k, v in resp_headers.items() if k.lower() == "x-els-status")
    if status != 200 or not is_pdf(body):
        return None, "Elsevier API answered %s" % (status or resp_headers.get("error", "nothing"))
    if "warning" in els_status.lower() or "limited" in els_status.lower():
        return None, "Elsevier API gave a first-page preview only (no entitlement found)"
    return body, "Elsevier article API"


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description="Retrieve full-text PDFs for a list of papers.")
    ap.add_argument("source", help=".bib file, or a text/CSV file that contains DOIs")
    ap.add_argument("--out", default="pdfs", help="folder for the PDFs (default: pdfs)")
    ap.add_argument("--email", default="", help="your e-mail address; required by Unpaywall, "
                    "and it puts you in the polite pool at OpenAlex and Crossref")
    ap.add_argument("--tdm", action="store_true",
                    help="also use publishers' text-mining links (check your licence first)")
    ap.add_argument("--delay", type=float, default=2.0,
                    help="seconds between requests to one host, open-access route (default 2)")
    ap.add_argument("--tdm-delay", type=float, default=20.0,
                    help="seconds between requests to one publisher host with --tdm (default 20)")
    ap.add_argument("--max-per-host", type=int, default=25,
                    help="with --tdm, stop after this many files from one host per run (default 25)")
    ap.add_argument("--limit", type=int, default=0, help="only the first N papers (for a trial run)")
    ap.add_argument("--dry-run", action="store_true", help="list the papers and stop")
    args = ap.parse_args()

    items = read_bib(args.source) if args.source.lower().endswith(".bib") else read_doi_list(args.source)
    if args.limit:
        items = items[:args.limit]
    with_doi = sum(1 for it in items if it["doi"])
    log("%d papers read from %s, %d with a DOI" % (len(items), args.source, with_doi))
    if args.dry_run:
        for it in items:
            log("  %-28s %s" % (it["key"], it["doi"] or "(no DOI)"))
        return 0
    if not args.email:
        log("note: without --email, Unpaywall is skipped and only OpenAlex is asked for open copies")

    ua = "retrieve_papers/1.0 (literature survey%s)" % ("; mailto:" + args.email if args.email else "")
    os.makedirs(args.out, exist_ok=True)
    per_host = {}
    rows = []

    for n, it in enumerate(items, 1):
        key, doi = it["key"], it["doi"]
        target = os.path.join(args.out, safe_name(key) + ".pdf")
        row = {"key": key, "doi": doi, "year": it["year"], "title": it["title"],
               "status": "", "source": "", "file": "", "note": ""}
        rows.append(row)
        prefix = "[%d/%d] %s" % (n, len(items), key)

        if os.path.exists(target) and os.path.getsize(target) > 0:
            row.update(status="already_have", file=target)
            log(prefix + ": already in " + args.out)
            continue
        if not doi:
            row.update(status="no_doi", note="no DOI in the source file")
            log(prefix + ": no DOI")
            continue

        notes = []
        saved = False

        # route 1: open-access copies
        for url in oa_candidates(doi, args.email, args.delay, ua):
            status, _, body, _ = fetch(url, args.delay, {"Accept": "application/pdf,*/*"}, ua)
            if status == 200 and is_pdf(body):
                with open(target, "wb") as fh:
                    fh.write(body)
                row.update(status="downloaded_open_access", source=url, file=target)
                saved = True
                break
            notes.append("open copy at %s answered %s" % (urllib.parse.urlsplit(url).netloc, status or "nothing"))

        # route 2: publishers' text-mining links (opt-in)
        if not saved and args.tdm:
            if doi.lower().startswith("10.1016/"):
                host = "api.elsevier.com"
                if per_host.get(host, 0) >= args.max_per_host:
                    notes.append("limit of %d files from %s reached for this run" % (args.max_per_host, host))
                else:
                    body, note = elsevier_pdf(doi, args.tdm_delay, ua)
                    notes.append(note)
                    if body:
                        with open(target, "wb") as fh:
                            fh.write(body)
                        per_host[host] = per_host.get(host, 0) + 1
                        row.update(status="downloaded_text_mining", source=host, file=target)
                        saved = True
            else:
                for url in tdm_candidates(doi, args.email, args.delay, ua):
                    host = urllib.parse.urlsplit(url).netloc.lower()
                    if per_host.get(host, 0) >= args.max_per_host:
                        notes.append("limit of %d files from %s reached for this run" % (args.max_per_host, host))
                        continue
                    status, _, body, _ = fetch(url, args.tdm_delay, {"Accept": "application/pdf"}, ua)
                    if status == 200 and is_pdf(body):
                        with open(target, "wb") as fh:
                            fh.write(body)
                        per_host[host] = per_host.get(host, 0) + 1
                        row.update(status="downloaded_text_mining", source=url, file=target)
                        saved = True
                        break
                    notes.append("text-mining link at %s answered %s%s" % (
                        host, status or "nothing", "" if status != 200 else " but no PDF"))

        if not saved:
            row.update(status="not_retrieved")
        row["note"] = "; ".join(notes)
        log("%s: %s" % (prefix, row["status"]))

    # ------------------------------------------------------------ reports
    with open("retrieval_log.csv", "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()) if rows else ["key"])
        writer.writeheader()
        writer.writerows(rows)

    left = [r for r in rows if r["status"] in ("not_retrieved", "no_doi")]
    with open("to_open_manually.md", "w", encoding="utf-8") as fh:
        fh.write("# Papers to open manually\n\n")
        fh.write("Save each PDF in `%s/` under the name shown, then run the script again: "
                 "it skips what is already there.\n\n" % args.out)
        fh.write("| Save as | Year | Title | Link |\n|---|---|---|---|\n")
        for r in left:
            link = "[%s](https://doi.org/%s)" % (r["doi"], r["doi"]) if r["doi"] else "no DOI"
            fh.write("| %s.pdf | %s | %s | %s |\n" % (
                safe_name(r["key"]), r["year"], r["title"].replace("|", "/"), link))

    counts = {}
    for r in rows:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    log("\nDone. " + ", ".join("%s: %d" % kv for kv in sorted(counts.items())))
    log("Log: retrieval_log.csv   Left to do: to_open_manually.md (%d papers)" % len(left))
    return 0


if __name__ == "__main__":
    sys.exit(main())
