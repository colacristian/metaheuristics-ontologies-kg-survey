#!/usr/bin/env python3
"""Build the survey corpus from open sources and keep track of which papers
can be read in full.

What it does, in order:
  1. Reads the search terms from the query file (default: appendix_M.txt,
     next to this script). Blocks S and M are the query of Appendix A of the
     manuscript, X the exclusion, and S+ and M+ are extension terms. With
     --base-query only S, M and X are used.
  2. Runs the search in several open bibliographic sources: OpenAlex,
     Semantic Scholar, DBLP and Europe PMC (choose with --sources). Each source
     has its own query syntax, so the script asks each one a broad question
     and then applies ONE rule to every record it gets back: the title must
     contain a structure term and a metaheuristic term (title and abstract
     with --fields title_abstract), and no exclusion term.
  3. Optionally merges record lists you exported yourself (--add scopus.csv
     wos.txt ...). These are kept as they are, without the title rule.
  4. Removes duplicates by DOI, then by normalized title.
  5. Tries to retrieve the full text of every record from open sources: the
     open copies the sources list, arXiv, Europe PMC, Unpaywall (needs
     --email) and Semantic Scholar. With --tdm it also uses publishers'
     text-mining links, exactly as retrieve_papers.py does.
  6. Writes the corpus split in two: papers with full text, and papers that
     could not be retrieved, with the reason for each.

Nothing is deleted from the record list. A paper without full text moves to
records_not_retrieved.csv and is counted in flow_counts.txt, which is what a
PRISMA flow diagram reports as "reports not retrieved".

Output (in the folder given by --out, default corpus/):
  records_all.csv              every record, with abstract and full-text status
  records_with_full_text.csv   the records whose PDF is in pdfs/
  records_not_retrieved.csv    the rest, with the reason
  flow_counts.txt              the counts for the flow diagram
  search_log.json              terms, queries, date and counts per source
  pdfs/<key>.pdf               the full texts
  text/<key>.txt               plain text of each PDF (with --text; needs pdftotext)

Usage:
  python3 build_corpus.py --search-only
  python3 build_corpus.py --email you@university.edu
  python3 build_corpus.py --email you@university.edu --add scopus.csv wos.txt
  python3 build_corpus.py --base-query --sources openalex --search-only
  python3 build_corpus.py --records corpus/records_all.csv --email you@university.edu

A search run on another day returns other records. Once people have started
to screen a record list, do not search again: --records skips the search and
uses the list written earlier as it is, with the same keys, and only looks
for full texts.

Needs retrieve_papers.py in the same folder. Standard library only.
"""
import argparse
import csv
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
try:
    import retrieve_papers as rp
except ImportError:
    sys.exit("retrieve_papers.py must be in the same folder as this script.")

ALL_SOURCES = ["openalex", "semanticscholar", "dblp", "europepmc"]
BACKOFF = 10          # seconds; multiplied by the attempt number after a rate limit or server error


# ---------------------------------------------------------------- query file
def read_terms(path, base_only):
    """Blocks look like:  NAME = term OR "a phrase" OR prefix* ...  (lines may wrap)."""
    text = open(path, encoding="utf-8").read()
    text = "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("#"))
    blocks = {}
    parts = re.split(r"(?m)^\s*(S\+|M\+|S|M|X)\s*=", text)
    for name, body in zip(parts[1::2], parts[2::2]):
        terms = []
        for phrase, word in re.findall(r'"([^"]+)"|([A-Za-z][\w\-]*\*?)', body):
            term = (phrase or word).strip()
            if term and term.upper() != "OR" and term.lower() not in [t.lower() for t in terms]:
                terms.append(term)
        blocks[name] = blocks.get(name, []) + terms
    if not blocks.get("S") or not blocks.get("M"):
        sys.exit("%s must define at least the blocks S and M." % path)
    s = blocks["S"] + ([] if base_only else blocks.get("S+", []))
    m = blocks["M"] + ([] if base_only else blocks.get("M+", []))
    return s, m, blocks.get("X", [])


def split_term(term):
    """-> (words, wildcard). 'meta-heuristic*' -> (['meta-heuristic'], True)."""
    return term.rstrip("*").split(), term.endswith("*")


def term_regex(term):
    words, wild = split_term(term)
    pieces = [r"[\s\-]?".join(re.escape(p) for p in w.split("-")) for w in words]
    return r"\b" + r"[\s\-]+".join(pieces) + (r"\w*" if wild else r"(?:s|es)?\b")


def compile_terms(terms):
    return re.compile("|".join("(?:%s)" % term_regex(t) for t in terms), re.I) if terms else None


def clean_text(text):
    text = re.sub(r"<[^>]+>", " ", text or "")
    return re.sub(r"[‐-―−]", "-", text)


class Rule:
    """The one inclusion rule applied to every record that comes from a source."""

    def __init__(self, s_terms, m_terms, x_terms, fields, keep_excluded):
        self.s, self.m = compile_terms(s_terms), compile_terms(m_terms)
        self.x = None if keep_excluded else compile_terms(x_terms)
        self.fields = fields

    def accepts(self, rec):
        text = clean_text(rec["title"])
        if self.fields == "title_abstract":
            text += " . " + clean_text(rec["abstract"])
        if self.x is not None and self.x.search(text):
            return False
        return bool(self.s.search(text) and self.m.search(text))


# ---------------------------------------------------------------- helpers
def norm_title(title):
    return re.sub(r"[^a-z0-9]", "", clean_text(title).lower())[:70]


def blank(source, **fields):
    rec = {"id": "", "doi": "", "title": "", "year": "", "type": "", "venue": "", "authors": "",
           "cited_by": "", "oa_status": "", "abstract": "", "found_in": source,
           "_urls": [], "_openalex": False}
    rec.update(fields)
    rec["doi"] = rp.clean_doi(rec["doi"] or "")
    rec["title"] = re.sub(r"\s+", " ", clean_text(rec["title"])).strip().rstrip(".")
    return rec


def get(url, delay, ua, headers=None, tries=5):
    """GET JSON with patience for rate limits. Returns the parsed answer or raises."""
    for attempt in range(tries):
        status, resp_headers, body, _ = rp.fetch(url, delay, dict({"Accept": "application/json"}, **(headers or {})), ua)
        if status == 200:
            return json.loads(body.decode("utf-8"))
        lower = {str(k).lower(): str(v) for k, v in resp_headers.items()}
        if status in (0, 429, 500, 502, 503, 504) and attempt < tries - 1:     # 0: no answer (time-out)
            wait = BACKOFF * 2 ** attempt                    # 10, 20, 40, 80 seconds
            if lower.get("retry-after", "").strip().isdigit():
                wait = max(wait, int(lower["retry-after"].strip()))     # what the service asks for
            wait = min(300, wait)
            if wait:
                rp.log("  %s answered %s; waiting %d s (attempt %d of %d)"
                       % (urllib.parse.urlsplit(url).netloc, status or "nothing", wait, attempt + 1, tries))
            time.sleep(wait)
            continue
        detail = ""
        if lower.get("error"):
            detail = ": " + lower["error"]
        elif status:                                         # say what came back, so that the cause can be found
            start = re.sub(r"\s+", " ", body[:200].decode("utf-8", "replace")).strip()[:90]
            detail = " (%s%s)" % (lower.get("content-type", "no content type"), "; starts: " + start if start else "; empty")
        raise RuntimeError("answered %s%s" % (status or "nothing", detail))


def chunks(items, size):
    return [items[i:i + size] for i in range(0, len(items), size)]


# ---------------------------------------------------------------- OpenAlex
def abstract_text(inverted):
    if not inverted:
        return ""
    words = [(pos, word) for word, positions in inverted.items() for pos in positions]
    return " ".join(word for _, word in sorted(words))


def oql_term(term):
    words, wild = split_term(term)
    if len(words) == 1 and "-" not in words[0]:
        return words[0] + ("*" if wild else "")
    return '"%s*"' % " ".join(words) if wild else 'stemmed "%s"' % " ".join(words)


def build_oql(s_terms, m_terms, x_terms, fields):
    inner = "(%s) AND (%s)" % (" OR ".join(map(oql_term, s_terms)), " OR ".join(map(oql_term, m_terms)))
    for x in x_terms:
        inner += ' NOT "%s"' % x.rstrip("*")
    where = "in the title or abstract" if fields == "title_abstract" else "in the title"
    return "get works with (%s) %s where language is [English](en)" % (inner, where)


def search_openalex(s_terms, m_terms, x_terms, args, ua, log_entry):
    oql = build_oql(s_terms, m_terms, x_terms, args.fields)
    log_entry["query"] = oql
    base = "https://api.openalex.org/?oql=" + urllib.parse.quote(oql, safe="")
    if args.openalex_key:
        base += "&api_key=" + urllib.parse.quote(args.openalex_key)
    if args.email:
        base += "&mailto=" + urllib.parse.quote(args.email)
    records, seen, total, page = [], set(), None, 1
    while page <= 200:
        data = get("%s&per_page=100&page=%d" % (base, page), max(args.delay, 1.0), ua)
        results = data.get("results")
        if results is None:
            raise RuntimeError("unexpected answer; top-level keys: " + ", ".join(sorted(data)))
        total = (data.get("meta") or {}).get("count", total)
        fresh = [w for w in results if w.get("id") not in seen]
        if not fresh:
            break
        for work in fresh:
            seen.add(work.get("id"))
            loc = work.get("primary_location") or {}
            urls = []
            for cand in [work.get("best_oa_location")] + list(work.get("locations") or []):
                if cand and cand.get("is_oa") and cand.get("pdf_url") and cand["pdf_url"] not in urls:
                    urls.append(cand["pdf_url"])
            authors = [((a.get("author") or {}).get("display_name") or "") for a in work.get("authorships") or []]
            records.append(blank(
                "OpenAlex", id=(work.get("id") or "").rsplit("/", 1)[-1], doi=work.get("doi") or "",
                title=work.get("title") or work.get("display_name") or "", year=work.get("publication_year") or "",
                type=work.get("type") or "", venue=((loc.get("source") or {}).get("display_name")) or "",
                authors="; ".join(a for a in authors if a), cited_by=work.get("cited_by_count", ""),
                oa_status=(work.get("open_access") or {}).get("oa_status", ""),
                abstract=abstract_text(work.get("abstract_inverted_index")), _urls=urls, _openalex=True))
        if total is not None and len(seen) >= total:
            break
        page += 1
    log_entry["reported_total"] = total
    return records


# ---------------------------------------------------------------- Semantic Scholar
def s2_term(term):
    words, wild = split_term(term)
    flat = [p for w in words for p in w.split("-")]
    if wild:
        return flat[0] + "*" if len(flat) == 1 else "(" + " + ".join(flat[:-1] + [flat[-1] + "*"]) + ")"
    return flat[0] if len(flat) == 1 else '"%s"' % " ".join(words)


def search_semanticscholar(s_terms, m_terms, x_terms, args, ua, log_entry):
    headers = {"x-api-key": os.environ["S2_API_KEY"]} if os.environ.get("S2_API_KEY") else {}
    fields = "title,abstract,year,venue,externalIds,openAccessPdf,publicationTypes,authors,citationCount"
    s_part = "(" + " | ".join(map(s2_term, s_terms)) + ")"
    records, seen, queries = [], set(), []
    for group in chunks(m_terms, 15):
        query = s_part + " + (" + " | ".join(map(s2_term, group)) + ")"
        queries.append(query)
        token, pages = None, 0
        while pages < 30:
            url = ("https://api.semanticscholar.org/graph/v1/paper/search/bulk?query="
                   + urllib.parse.quote(query, safe="") + "&fields=" + fields)
            if token:
                url += "&token=" + urllib.parse.quote(token)
            data = get(url, max(args.delay, 3.0), ua, headers)
            for paper in data.get("data") or []:
                if paper.get("paperId") in seen:
                    continue
                seen.add(paper.get("paperId"))
                ext = paper.get("externalIds") or {}
                urls = [(paper.get("openAccessPdf") or {}).get("url") or ""]
                if ext.get("ArXiv"):
                    urls.append("https://arxiv.org/pdf/" + ext["ArXiv"])
                records.append(blank(
                    "Semantic Scholar", doi=ext.get("DOI") or "", title=paper.get("title") or "",
                    year=paper.get("year") or "", type="; ".join(paper.get("publicationTypes") or []),
                    venue=paper.get("venue") or "",
                    authors="; ".join(a.get("name") or "" for a in paper.get("authors") or []),
                    cited_by=paper.get("citationCount", ""), abstract=paper.get("abstract") or "",
                    _urls=[u for u in urls if u]))
            token, pages = data.get("token"), pages + 1
            if not token:
                break
    log_entry["query"] = queries
    return records


# ---------------------------------------------------------------- DBLP
def search_dblp(s_terms, m_terms, x_terms, args, ua, log_entry):
    """DBLP has prefix search and no phrases: one broad query per metaheuristic term."""
    firsts = []
    for term in s_terms:
        first = re.split(r"[\s\-]", term.rstrip("*"))[0].lower()
        if first not in firsts:
            firsts.append(first)
    s_part = "|".join(firsts)
    records, seen, failed, in_a_row = [], set(), [], 0
    for term in m_terms:
        m_words = " ".join(p for p in re.split(r"[\s\-]+", term.rstrip("*")) if p)
        start = 0
        while start < 3000:
            url = ("https://dblp.org/search/publ/api?format=json&h=1000&f=%d&q=" % start
                   + urllib.parse.quote(s_part + " " + m_words, safe="|"))
            try:
                data = get(url, max(args.delay, 2.0), ua)
            except RuntimeError as err:
                failed.append("%s (%s)" % (term, err))
                in_a_row += 1
                if in_a_row >= 3:
                    raise RuntimeError("three terms in a row failed, last one %s" % err)
                break
            in_a_row = 0
            hits = (((data.get("result") or {}).get("hits") or {}).get("hit")) or []
            for hit in hits:
                info = hit.get("info") or {}
                key = info.get("key") or info.get("url") or info.get("title")
                if key in seen:
                    continue
                seen.add(key)
                authors = (info.get("authors") or {}).get("author") or []
                if isinstance(authors, dict):
                    authors = [authors]
                records.append(blank(
                    "DBLP", doi=info.get("doi") or "", title=info.get("title") or "", year=info.get("year") or "",
                    type=info.get("type") or "", venue=info.get("venue") if isinstance(info.get("venue"), str) else "",
                    authors="; ".join((a.get("text") if isinstance(a, dict) else str(a)) or "" for a in authors)))
            if len(hits) < 1000:
                break
            start += 1000
    log_entry["query"] = "one query per metaheuristic term: '%s <term>'" % s_part
    if failed:
        log_entry["terms_that_failed"] = failed
    return records


# ---------------------------------------------------------------- Europe PMC
def epmc_term(term, fields):
    words, wild = split_term(term)
    flat = [p for w in words for p in w.split("-")]

    def one(field):
        if wild:
            parts = ["%s:%s" % (field, p) for p in flat[:-1]] + ["%s:%s*" % (field, flat[-1])]
            return "(" + " AND ".join(parts) + ")" if len(parts) > 1 else parts[0]
        return '%s:"%s"' % (field, " ".join(words))

    if fields == "title_abstract":
        return "(%s OR %s)" % (one("TITLE"), one("ABSTRACT"))
    return one("TITLE")


def search_europepmc(s_terms, m_terms, x_terms, args, ua, log_entry):
    s_part = "(" + " OR ".join(epmc_term(t, args.fields) for t in s_terms) + ")"
    records, seen, queries = [], set(), []
    for group in chunks(m_terms, 20):
        query = s_part + " AND (" + " OR ".join(epmc_term(t, args.fields) for t in group) + ")"
        queries.append(query)
        cursor, pages = "*", 0
        while pages < 20:
            url = ("https://www.ebi.ac.uk/europepmc/webservices/rest/search?format=json&resultType=core"
                   "&pageSize=1000&cursorMark=%s&query=%s"
                   % (urllib.parse.quote(cursor, safe=""), urllib.parse.quote(query, safe="")))
            data = get(url, max(args.delay, 1.0), ua)
            results = ((data.get("resultList") or {}).get("result")) or []
            for item in results:
                key = "%s/%s" % (item.get("source"), item.get("id"))
                if key in seen:
                    continue
                seen.add(key)
                urls = []
                for link in ((item.get("fullTextUrlList") or {}).get("fullTextUrl")) or []:
                    if link.get("documentStyle") == "pdf" and link.get("availability") in ("Open access", "Free"):
                        urls.append(link.get("url") or "")
                records.append(blank(
                    "Europe PMC", doi=item.get("doi") or "", title=item.get("title") or "",
                    year=item.get("pubYear") or "", type=((item.get("pubTypeList") or {}).get("pubType") or [""])[0],
                    venue=((item.get("journalInfo") or {}).get("journal") or {}).get("title") or "",
                    authors=(item.get("authorString") or "").rstrip("."), cited_by=item.get("citedByCount", ""),
                    oa_status="open" if item.get("isOpenAccess") == "Y" else "",
                    abstract=item.get("abstractText") or "", _urls=[u for u in urls if u]))
            nxt = data.get("nextCursorMark")
            pages += 1
            if not results or not nxt or nxt == cursor:
                break
            cursor = nxt
    log_entry["query"] = queries
    return records


SEARCHERS = {"openalex": ("OpenAlex", search_openalex), "semanticscholar": ("Semantic Scholar", search_semanticscholar),
             "dblp": ("DBLP", search_dblp), "europepmc": ("Europe PMC", search_europepmc)}

# ---------------------------------------------------------------- your own exports
COLS = {
    "doi": ["doi", "di"],
    "title": ["title", "ti", "article title", "document title"],
    "year": ["year", "py", "publication year"],
    "abstract": ["abstract", "ab"],
    "authors": ["authors", "au", "author full names"],
    "venue": ["source title", "so", "publication name"],
    "type": ["document type", "dt"],
}


def read_export(path):
    """Read a Scopus CSV export or a Web of Science tab-delimited export."""
    with open(path, encoding="utf-8-sig", errors="replace", newline="") as fh:
        head = fh.readline()
        fh.seek(0)
        delimiter = "\t" if head.count("\t") > head.count(",") else ","
        reader = csv.DictReader(fh, delimiter=delimiter)
        lower = {(name or "").strip().lower(): name for name in reader.fieldnames or []}
        pick = {field: next((lower[c] for c in names if c in lower), None) for field, names in COLS.items()}
        if not pick["title"] and not pick["doi"]:
            sys.exit("%s: no DOI or title column found (columns: %s)" % (path, ", ".join(reader.fieldnames or [])))
        label = os.path.splitext(os.path.basename(path))[0]
        records = []
        for row in reader:
            value = lambda f: (row.get(pick[f]) or "").strip() if pick[f] else ""
            if value("title") or value("doi"):
                records.append(blank(label, **{f: value(f) for f in COLS}))
    return records


# ---------------------------------------------------------------- merge
def merge(records):
    """Duplicates share a DOI, or a normalized title when a DOI is missing."""
    by_doi, by_title, merged, duplicates = {}, {}, [], 0
    for rec in records:
        doi, title = rec["doi"].lower(), norm_title(rec["title"])
        hit = by_doi.get(doi) if doi else None
        if hit is None and title:
            hit = by_title.get(title)
            if hit is not None and doi and hit["doi"] and hit["doi"].lower() != doi:
                hit = None                      # same title, two different DOIs: two publications
        if hit is None:
            merged.append(rec)
        else:
            duplicates += 1
            for field in ("doi", "abstract", "year", "type", "venue", "authors", "id", "oa_status", "cited_by"):
                if not hit[field] and rec[field]:
                    hit[field] = rec[field]
            if rec["found_in"] not in hit["found_in"].split("; "):
                hit["found_in"] += "; " + rec["found_in"]
            hit["_urls"] += [u for u in rec["_urls"] if u not in hit["_urls"]]
            hit["_openalex"] = hit["_openalex"] or rec["_openalex"]
            rec = hit
        if rec["doi"]:
            by_doi[rec["doi"].lower()] = rec
        if title:
            by_title.setdefault(title, rec)
    return merged, duplicates


# ---------------------------------------------------------------- full text
def open_candidates(rec, args, ua):
    urls = list(rec["_urls"])
    doi = rec["doi"]
    if doi:
        m = re.match(r"10\.48550/arxiv\.(.+)", doi, re.I)
        if m:
            urls.append("https://arxiv.org/pdf/" + m.group(1))
        if rec["_openalex"]:
            if args.email:
                q = ("https://api.unpaywall.org/v2/" + urllib.parse.quote(doi, safe="/")
                     + "?email=" + urllib.parse.quote(args.email))
                data = rp.get_json(q, args.delay, ua) or {}
                for loc in [data.get("best_oa_location")] + list(data.get("oa_locations") or []):
                    if loc and loc.get("url_for_pdf"):
                        urls.append(loc["url_for_pdf"])
        else:                                   # not seen by OpenAlex yet: ask it, and Unpaywall
            urls += rp.oa_candidates(doi, args.email, args.delay, ua)
        if "Semantic Scholar" not in rec["found_in"] and "semanticscholar" in args.source_list:
            data = rp.get_json("https://api.semanticscholar.org/graph/v1/paper/DOI:"
                               + urllib.parse.quote(doi, safe="/") + "?fields=openAccessPdf",
                               max(args.delay, 3.0), ua) or {}
            urls.append((data.get("openAccessPdf") or {}).get("url") or "")
    seen, out = set(), []
    for u in urls:
        if u and u not in seen:
            seen.add(u)
            out.append(u)
    return out


def retrieve(rec, target, args, ua, per_host):
    """Returns (how, source, note). how is '' when nothing was retrieved."""
    notes = []
    for url in open_candidates(rec, args, ua):
        status, _, body, _ = rp.fetch(url, args.delay, {"Accept": "application/pdf,*/*"}, ua)
        if status == 200 and rp.is_pdf(body):
            with open(target, "wb") as fh:
                fh.write(body)
            return "open access", url, ""
        notes.append("open copy at %s answered %s" % (urllib.parse.urlsplit(url).netloc, status or "nothing"))
    doi = rec["doi"]
    if args.tdm and doi:
        if doi.lower().startswith("10.1016/"):
            host = "api.elsevier.com"
            if per_host.get(host, 0) >= args.max_per_host:
                notes.append("limit of %d files from %s reached" % (args.max_per_host, host))
            else:
                body, note = rp.elsevier_pdf(doi, args.tdm_delay, ua)
                notes.append(note)
                if body:
                    with open(target, "wb") as fh:
                        fh.write(body)
                    per_host[host] = per_host.get(host, 0) + 1
                    return "text-mining route", host, ""
        else:
            for url in rp.tdm_candidates(doi, args.email, args.delay, ua):
                host = urllib.parse.urlsplit(url).netloc.lower()
                if per_host.get(host, 0) >= args.max_per_host:
                    notes.append("limit of %d files from %s reached" % (args.max_per_host, host))
                    continue
                status, _, body, _ = rp.fetch(url, args.tdm_delay, {"Accept": "application/pdf"}, ua)
                if status == 200 and rp.is_pdf(body):
                    with open(target, "wb") as fh:
                        fh.write(body)
                    per_host[host] = per_host.get(host, 0) + 1
                    return "text-mining route", url, ""
                notes.append("text-mining link at %s answered %s" % (host, status or "nothing"))
    if not notes:
        notes.append("no open copy listed" if doi else "no DOI and no open copy listed")
    return "", "", "; ".join(notes)


FIELDS = ["key", "id", "doi", "title", "year", "type", "venue", "authors", "cited_by", "oa_status",
          "found_in", "full_text", "full_text_route", "full_text_source", "pdf_file", "why_not", "open_urls",
          "abstract"]


def read_records(path):
    """A record list written by an earlier run, used as it is (option --records)."""
    csv.field_size_limit(10 ** 9)
    with open(path, encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh))
    if not rows or "key" not in rows[0] or "title" not in rows[0]:
        sys.exit("%s is not a record list written by this script (no 'key' and 'title' columns)." % path)
    for rec in rows:
        for field in FIELDS:
            rec.setdefault(field, "")
        rec["_urls"] = [u for u in (rec.get("open_urls") or "").split(" | ") if u]
        rec["_openalex"] = "OpenAlex" in (rec.get("found_in") or "")
    return rows


def write_csv(path, rows):
    for rec in rows:
        rec["open_urls"] = " | ".join(rec.get("_urls") or [])
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=FIELDS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description="Build the survey corpus from open sources.")
    ap.add_argument("--query-file", default=os.path.join(HERE, "appendix_M.txt"),
                    help="file with the term blocks S, M, X, S+, M+ (default: appendix_M.txt)")
    ap.add_argument("--base-query", action="store_true", help="use only S, M and X (the query of Appendix A)")
    ap.add_argument("--sources", default=",".join(ALL_SOURCES),
                    help="comma-separated: " + ", ".join(ALL_SOURCES) + " (default: all); 'none' for --add files only")
    ap.add_argument("--fields", choices=["title", "title_abstract"], default="title",
                    help="where the terms must occur (default: title)")
    ap.add_argument("--keep-gene-ontology", action="store_true", help="do not apply the exclusion terms (block X)")
    ap.add_argument("--add", nargs="*", default=[], metavar="FILE",
                    help="Scopus CSV or Web of Science tab-delimited exports to merge in")
    ap.add_argument("--records", default="", metavar="FILE",
                    help="skip the search and use this record list (a records_all.csv written earlier) as it is")
    ap.add_argument("--out", default="corpus", help="output folder (default: corpus)")
    ap.add_argument("--email", default="", help="your e-mail address (needed for Unpaywall)")
    ap.add_argument("--openalex-key", default=os.environ.get("OPENALEX_API_KEY", ""),
                    help="OpenAlex API key (free; optional, raises the daily budget)")
    ap.add_argument("--search-only", action="store_true", help="build the record list and stop")
    ap.add_argument("--tdm", action="store_true", help="also use publishers' text-mining links (check your licence)")
    ap.add_argument("--text", action="store_true", help="also write the plain text of each PDF (needs pdftotext)")
    ap.add_argument("--delay", type=float, default=2.0, help="seconds between requests to one host (default 2)")
    ap.add_argument("--tdm-delay", type=float, default=20.0, help="seconds between text-mining requests (default 20)")
    ap.add_argument("--max-per-host", type=int, default=25, help="with --tdm, files per publisher host per run")
    ap.add_argument("--limit", type=int, default=0, help="only the first N records (for a trial run)")
    args = ap.parse_args()

    args.source_list = [] if args.sources.strip().lower() == "none" else \
        [s.strip().lower() for s in args.sources.split(",") if s.strip()]
    unknown = [s for s in args.source_list if s not in SEARCHERS]
    if unknown:
        sys.exit("Unknown source(s): %s. Choose from: %s" % (", ".join(unknown), ", ".join(ALL_SOURCES)))

    s_terms, m_terms, x_terms = read_terms(args.query_file, args.base_query)
    used_x = [] if args.keep_gene_ontology else x_terms
    rule = Rule(s_terms, m_terms, x_terms, args.fields, args.keep_gene_ontology)
    rp.log("Query file %s: %d structure terms, %d metaheuristic terms, %d exclusion terms%s"
           % (os.path.basename(args.query_file), len(s_terms), len(m_terms), len(used_x),
              " (base query only)" if args.base_query else " (base and extension terms)"))

    ua = "build_corpus/2.3 (literature survey%s)" % ("; mailto:" + args.email if args.email else "")
    os.makedirs(os.path.join(args.out, "pdfs"), exist_ok=True)
    today = datetime.date.today().isoformat()
    log = {"date": today, "query_file": os.path.basename(args.query_file), "base_query_only": args.base_query,
           "fields": args.fields, "structure_terms": s_terms, "metaheuristic_terms": m_terms,
           "exclusion_terms": used_x, "sources": []}
    records = []
    log_path = os.path.join(args.out, "search_log.json")
    if args.records:
        records = read_records(args.records)
        if os.path.exists(log_path):
            with open(log_path, encoding="utf-8") as fh:
                log = json.load(fh)
        else:
            log = {"date": "", "sources": [], "identified": len(records), "duplicates_removed": 0}
        rp.log("Record list %s used as it is: %d records, no new search" % (args.records, len(records)))

    for name in ([] if args.records else args.source_list):
        label, searcher = SEARCHERS[name]
        entry = {"source": label}
        rp.log("Searching %s ..." % label)
        try:
            found = searcher(s_terms, m_terms, used_x, args, ua, entry)
        except Exception as err:               # one source failing must not stop the others
            entry.update(status="failed", error=str(err), records_returned=0, records_kept=0)
            rp.log("  %s failed: %s" % (label, err))
            log["sources"].append(entry)
            continue
        kept = [r for r in found if rule.accepts(r)]
        entry.update(status="ok", records_returned=len(found), records_kept=len(kept))
        rp.log("  %s: %d records returned, %d pass the title rule" % (label, len(found), len(kept)))
        log["sources"].append(entry)
        records += kept
    for path in ([] if args.records else args.add):
        extra = read_export(path)
        rp.log("%s: %d records" % (path, len(extra)))
        log["sources"].append({"source": path, "status": "ok", "records_returned": len(extra),
                               "records_kept": len(extra)})
        records += extra

    if args.records:
        identified, duplicates = log.get("identified", len(records)), log.get("duplicates_removed", 0)
        if args.limit:
            records = records[:args.limit]
    else:
        identified = len(records)
        records, duplicates = merge(records)
        if args.limit:
            records = records[:args.limit]
        used = set()
        for n, rec in enumerate(records, 1):
            key = rp.safe_name(rec["id"] or rec["doi"] or "record_%04d" % n)
            while key.lower() in used:
                key += "_b"
            used.add(key.lower())
            rec["key"] = key
        rp.log("%d records identified, %d duplicates removed, %d unique" % (identified, duplicates, len(records)))
        log.update(identified=identified, duplicates_removed=duplicates, unique=len(records))
        with open(log_path, "w", encoding="utf-8") as fh:
            json.dump(log, fh, indent=2)

    per_host = {}
    for n, rec in enumerate(records, 1):
        target = os.path.join(args.out, "pdfs", rec["key"] + ".pdf")
        earlier = (rec.get("full_text_route") or "already in pdfs", rec.get("full_text_source") or "")
        rec.update(full_text="", full_text_route="", full_text_source="", pdf_file="", why_not="")
        if os.path.exists(target) and os.path.getsize(target) > 0:
            rec.update(full_text="yes", full_text_route=earlier[0], full_text_source=earlier[1], pdf_file=target)
        elif args.search_only:
            rec.update(full_text="not tried")
        else:
            how, source, note = retrieve(rec, target, args, ua, per_host)
            if how:
                rec.update(full_text="yes", full_text_route=how, full_text_source=source, pdf_file=target)
            else:
                rec.update(full_text="no", why_not=note)
            rp.log("[%d/%d] %s: %s" % (n, len(records), rec["key"], rec["full_text_route"] or "not retrieved"))

    if args.text:
        tool = shutil.which("pdftotext")
        if not tool:
            rp.log("note: pdftotext not found, --text skipped (on macOS: brew install poppler)")
        else:
            os.makedirs(os.path.join(args.out, "text"), exist_ok=True)
            for rec in records:
                txt = os.path.join(args.out, "text", rec["key"] + ".txt")
                if rec["pdf_file"] and not os.path.exists(txt):
                    subprocess.run([tool, "-layout", rec["pdf_file"], txt], check=False)

    have = [r for r in records if r["full_text"] == "yes"]
    missing = [r for r in records if r["full_text"] != "yes"]
    write_csv(os.path.join(args.out, "records_all.csv"), records)
    write_csv(os.path.join(args.out, "records_with_full_text.csv"), have)
    write_csv(os.path.join(args.out, "records_not_retrieved.csv"), missing)
    with open(os.path.join(args.out, "flow_counts.txt"), "w", encoding="utf-8") as fh:
        fh.write("Date: %s\n" % today)
        if args.records:
            fh.write("Record list: %s, used as it is (search of %s)\n" % (args.records, log.get("date") or "unknown date"))
        for src in log["sources"]:
            if src["status"] == "ok":
                fh.write("Records from %s: %d returned, %d kept\n"
                         % (src["source"], src["records_returned"], src["records_kept"]))
            else:
                fh.write("Records from %s: SEARCH FAILED (%s)\n" % (src["source"], src.get("error", "")))
        fh.write("Records identified in total: %d\n" % identified)
        fh.write("Duplicates removed: %d\n" % duplicates)
        fh.write("Unique records: %d\n" % len(records))
        if args.search_only:
            fh.write("Full texts: not sought in this run (--search-only)\n")
        else:
            fh.write("Reports sought for retrieval: %d\n" % len(records))
            fh.write("Reports not retrieved: %d\n" % len(missing))
            fh.write("Reports retrieved (full text available): %d\n" % len(have))
    failed = [s["source"] for s in log["sources"] if s["status"] != "ok"]
    rp.log("\nDone. %d unique records; full text for %d, not retrieved %d. See %s/"
           % (len(records), len(have), len(missing), args.out))
    if failed:
        rp.log("Sources that failed and are NOT in the corpus: " + ", ".join(failed))
    return 0


if __name__ == "__main__":
    sys.exit(main())
