#!/usr/bin/env python3
"""Probe competing web services: does search filter, do filters enforce?

Two modes.

discover <url>
    Fetch one page and report how its search/filter UI is wired: form
    actions, input names, candidate result-id and title selectors, and
    links carrying filter-ish query parameters. Use the output to write a
    run config.

run --config sites.json
    For each configured site, fetch the base query, a control query, and
    any filter variants. Then measure:
      * does the control query change the results (does search filter?)
      * does each filter change the result-ID set (is it enforced?)
      * how relevant are the top titles to the query
      * is the result count live or a static marketing number

Stdlib only. Bodies are cached under --workdir (default
$TMPDIR/hermes-probe) so re-runs are cheap and the raw HTML stays
greppable for follow-up questions.

Config format: see references/search-grammar-probing.md
"""

import argparse
import hashlib
import json
import re
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from html import unescape
from pathlib import Path

UA = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"
)

WAF_MARKERS = (
    "just a moment",
    "attention required",
    "checking your browser",
    "cf-browser-verification",
    "enable javascript and cookies",
    "ddos protection by",
)

ID_CANDIDATES = (
    ("data-video-vkey", r'data-video-vkey="([^"]+)"'),
    ("data-video-id", r'data-video-id="([^"]+)"'),
    ("data-eid", r'data-eid="([^"]+)"'),
    ("data-id", r'data-id="([^"]+)"'),
    ("video path", r'/video[./]([A-Za-z0-9]{6,20})'),
    ("videos slug", r'/videos/([a-z0-9-]{6,})'),
    ("view path", r'/view/([A-Za-z0-9]{6,20})'),
)

TITLE_CANDIDATES = (
    ("a[title]", r'<a[^>]+title="([^"]{6,200})"'),
    ("img[alt]", r'<img[^>]+alt="([^"]{6,200})"'),
    ("videoBoxTitle", r'class="videoBoxTitle"[^>]*>(.*?)</span>'),
    ("h3", r'<h3[^>]*>(.*?)</h3>'),
)

FILTER_HINTS = (
    "sort", "duration", "durf", "length", "quality", "hd", "period",
    "date", "datef", "filter", "include", "exclude", "orientation",
    "couple", "couples", "categories", "category", "source", "resolution",
)

COUNT_FALLBACK = r'([\d,]{2,})\s*(?:Results|results|videos|galleries|clips|found)'
DEFAULT_CONTROL = "zzqxwvunlikelyterm991"


# ---------------------------------------------------------------- fetching


def _cache_paths(workdir, url):
    key = hashlib.sha1(url.encode("utf-8")).hexdigest()[:16]
    base = workdir / key
    return base.with_suffix(".html"), base.with_suffix(".meta.json")


def fetch(url, workdir, refresh=False):
    """Fetch a URL, caching body + metadata on disk. Never raises."""
    body_path, meta_path = _cache_paths(workdir, url)
    if body_path.exists() and meta_path.exists() and not refresh:
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            return dict(meta, body=body_path.read_text(encoding="utf-8", errors="replace"))
        except Exception:
            pass

    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": UA,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
        },
    )
    status, error, body = 0, "", ""
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            status = response.getcode()
            body = response.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        status = exc.code
        error = "HTTP %s" % exc.code
        try:
            body = exc.read().decode("utf-8", errors="replace")
        except Exception:
            body = ""
    except Exception as exc:
        error = "%s: %s" % (type(exc).__name__, exc)

    head = body[:20000].lower()
    meta = {
        "url": url,
        "status": status,
        "error": error,
        "bytes": len(body),
        "waf": any(marker in head for marker in WAF_MARKERS),
    }
    try:
        workdir.mkdir(parents=True, exist_ok=True)
        body_path.write_text(body, encoding="utf-8")
        meta_path.write_text(json.dumps(meta, indent=1), encoding="utf-8")
    except Exception:
        pass
    return dict(meta, body=body)


# ---------------------------------------------------------------- parsing


def strip_tags(fragment):
    return re.sub(r"<[^>]+>", "", fragment).strip()


def extract(pattern, text, flags=re.S):
    """Return de-duplicated values for a regex with one capture group."""
    if not pattern or not text:
        return []
    try:
        regex = re.compile(pattern, flags)
    except re.error as exc:
        raise ValueError("bad regex %r: %s" % (pattern, exc))
    found = []
    for match in regex.findall(text):
        if isinstance(match, tuple):
            match = next((part for part in match if part), "")
        value = unescape(strip_tags(match)).strip()
        if value and value not in found:
            found.append(value)
    return found


def plain_lines(text):
    cleaned = re.sub(r"(?is)<(script|style|noscript|svg)[^>]*>.*?</\1>", " ", text)
    cleaned = re.sub(r"(?s)<[^>]+>", "\n", cleaned)
    cleaned = unescape(cleaned)
    return [re.sub(r"\s+", " ", line).strip() for line in cleaned.split("\n") if line.strip()]


def extract_titles(body, pattern):
    """Titles from the configured selector only.

    No plain-text fallback: the control-query test compares title lists, and
    a whole-page fallback differs on incidental markup (timestamps, ad
    slots) even when the site ignores the query -- which would make every
    site look like it filters. Without a title_regex, titles are simply
    unavailable and relevance stays unmeasured.
    """
    if not pattern:
        return []
    return extract(pattern, body)


def extract_ids(body, pattern):
    if not pattern:
        return []
    return extract(pattern, body)


def extract_count(body, pattern):
    patterns = [pattern] if pattern else []
    patterns.append(COUNT_FALLBACK)
    for candidate in patterns:
        values = extract(candidate, body, flags=re.S)
        if values:
            return values[0]
    return ""


def relevance(titles, query, window=40):
    """Fraction of the top titles containing every query term."""
    terms = [t for t in re.split(r"\s+", query.lower()) if len(t) > 2]
    if not terms or not titles:
        return 0.0
    head = titles[:window]
    hits = sum(1 for title in head if all(term in title.lower() for term in terms))
    return round(hits / float(len(head)), 3)


def fill(template, query, control):
    """Substitute placeholders. {query_path} percent-encodes for path segments."""
    result = template
    result = result.replace("{query_path}", urllib.parse.quote(query, safe=""))
    result = result.replace("{control_path}", urllib.parse.quote(control, safe=""))
    result = result.replace("{query}", urllib.parse.quote_plus(query))
    result = result.replace("{control}", urllib.parse.quote_plus(control))
    return result


# ---------------------------------------------------------------- discover


def discover(url, workdir, refresh=False):
    result = fetch(url, workdir, refresh)
    body = result["body"]
    forms = re.findall(r'(?is)<form[^>]*action="([^"]*)"', body)
    inputs = re.findall(r'(?is)<input[^>]*name="([^"]*)"', body)
    hrefs = re.findall(r'(?is)<a[^>]+href="([^"]+)"', body)
    filter_links = sorted({h for h in hrefs if any(k in h.lower() for k in FILTER_HINTS)})
    id_hits = {}
    for name, pattern in ID_CANDIDATES:
        count = len(set(re.findall(pattern, body)))
        if count:
            id_hits[name] = {"pattern": pattern, "matches": count}
    title_hits = {}
    for name, pattern in TITLE_CANDIDATES:
        count = len(set(re.findall(pattern, body, re.S)))
        if count:
            title_hits[name] = {"pattern": pattern, "matches": count}
    title_match = re.search(r"(?is)<title[^>]*>(.*?)</title>", body)
    text = plain_lines(body)
    return {
        "url": url,
        "status": result["status"],
        "bytes": result["bytes"],
        "waf": result["waf"],
        "error": result["error"],
        "page_title": unescape(strip_tags(title_match.group(1))).strip() if title_match else "",
        "form_actions": sorted(set(forms))[:12],
        "input_names": sorted(set(inputs))[:20],
        "filter_links": filter_links[:30],
        "id_selectors": id_hits,
        "title_selectors": title_hits,
        "text_preview": text[:40],
    }


# ---------------------------------------------------------------- run


def measure(site, query, control, workdir, refresh):
    base_url = fill(site["url"], query, control)
    control_url = site.get("control_url")
    if not control_url:
        control_url = site["url"].replace("{query_path}", "{control_path}")
        control_url = control_url.replace("{query}", "{control}")
    control_url = fill(control_url, query, control)

    base = fetch(base_url, workdir, refresh)
    ctrl = fetch(control_url, workdir, refresh)

    id_pattern = site.get("id_regex")
    title_pattern = site.get("title_regex")
    count_pattern = site.get("count_regex")

    base_titles = extract_titles(base["body"], title_pattern)
    ctrl_titles = extract_titles(ctrl["body"], title_pattern)
    base_ids = extract_ids(base["body"], id_pattern)
    ctrl_ids = extract_ids(ctrl["body"], id_pattern)
    base_count = extract_count(base["body"], count_pattern)
    ctrl_count = extract_count(ctrl["body"], count_pattern)

    ids_differ = bool(base_ids or ctrl_ids) and set(base_ids) != set(ctrl_ids)
    count_differ = base_count != ctrl_count
    titles_differ = base_titles[:8] != ctrl_titles[:8]
    control_ignored = not (ids_differ or count_differ or titles_differ)

    variants = []
    for variant in site.get("variants", []):
        variant_url = fill(variant["url"], query, control)
        res = fetch(variant_url, workdir, refresh)
        v_titles = extract_titles(res["body"], title_pattern)
        v_ids = extract_ids(res["body"], id_pattern)
        v_count = extract_count(res["body"], count_pattern)
        base_id_set = set(base_ids)
        v_id_set = set(v_ids)
        overlap = len(base_id_set & v_id_set)
        overlap_ratio = round(overlap / float(len(v_id_set)), 3) if v_id_set else None
        variants.append({
            "label": variant.get("label", variant["url"]),
            "url": variant_url,
            "status": res["status"],
            "bytes": res["bytes"],
            "waf": res["waf"],
            "count": v_count,
            "ids": len(v_id_set),
            "overlap_ids": overlap,
            "overlap_ratio": overlap_ratio,
            "changes_set": bool(v_id_set) and v_id_set != base_id_set,
            "title_overlap": len(set(base_titles[:20]) & set(v_titles[:20])),
            "relevance": relevance(v_titles, query),
        })

    notes = []
    if base["waf"] or ctrl["waf"]:
        notes.append("WAF interstitial on scripted fetch - retry in browser")
    if base["status"] != 200:
        notes.append("base fetch status %s" % base["status"])
    if not title_pattern:
        notes.append("no title_regex configured - relevance and the title half of the control test are unmeasured")
    elif not base_ids:
        notes.append("no result ids extracted - filter enforcement could not be measured")
    if control_ignored:
        notes.append("control query produced the same results - search may ignore the query")
    if base_count and base_count == ctrl_count and not ids_differ:
        notes.append("result count identical for real and control query - likely a static counter")

    return {
        "name": site.get("name", site["url"]),
        "url": base_url,
        "status": base["status"],
        "bytes": base["bytes"],
        "waf": base["waf"],
        "count_base": base_count,
        "count_control": ctrl_count,
        "count_static": bool(base_count) and base_count == ctrl_count,
        "control_ignored": control_ignored,
        "base_ids": len(set(base_ids)),
        "control_ids": len(set(ctrl_ids)),
        "relevance_base": relevance(base_titles, query),
        "relevance_control": relevance(ctrl_titles, query),
        "variants": variants,
        "notes": notes,
    }


def summarise(sites):
    counts = {}
    for site in sites:
        if site["count_base"]:
            counts.setdefault(site["count_base"], []).append(site["name"])
    shared = {c: names for c, names in counts.items() if len(names) > 1}
    return {
        "sites": sites,
        "shared_count_strings": shared,
        "unmeasured": [s["name"] for s in sites if not s["variants"]],
    }


def render_md(report):
    lines = [
        "| site | http | count | control ignored? | relevance | filters |",
        "|---|---|---|---|---|---|",
    ]
    for site in report["sites"]:
        filters = "; ".join(
            "%s=%s" % (v["label"], "enforced" if v["changes_set"] else "NO EFFECT")
            for v in site["variants"]
        ) or "-"
        lines.append(
            "| %s | %s | %s | %s | %s | %s |" % (
                site["name"],
                site["status"],
                site["count_base"] or "-",
                "YES" if site["control_ignored"] else "no",
                site["relevance_base"],
                filters,
            )
        )
    if report["shared_count_strings"]:
        lines.append("")
        lines.append("Shared result-count strings (likely one backend, or static counters):")
        for count, names in report["shared_count_strings"].items():
            lines.append("- `%s` -> %s" % (count, ", ".join(names)))
    notes = [(s["name"], n) for s in report["sites"] for n in s["notes"]]
    if notes:
        lines.append("")
        lines.append("Notes:")
        for name, note in notes:
            lines.append("- %s: %s" % (name, note))
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["discover", "run"])
    parser.add_argument("url", nargs="?", help="URL for discover mode")
    parser.add_argument("--config", help="JSON config for run mode")
    parser.add_argument("--out", help="write the JSON report here")
    parser.add_argument("--md", action="store_true", help="print a markdown table")
    parser.add_argument("--workdir", help="body cache dir (default $TMPDIR/hermes-probe)")
    parser.add_argument("--refresh", action="store_true", help="ignore cached bodies")
    args = parser.parse_args(argv)

    workdir = Path(args.workdir) if args.workdir else Path(tempfile.gettempdir()) / "hermes-probe"

    if args.mode == "discover":
        if not args.url:
            parser.error("discover mode needs a URL")
        print(json.dumps(discover(args.url, workdir, args.refresh), indent=1))
        return 0

    if not args.config:
        parser.error("run mode needs --config")
    with open(args.config, "r", encoding="utf-8") as handle:
        config = json.load(handle)
    query = config.get("query", "")
    control = config.get("control_query") or DEFAULT_CONTROL

    sites = []
    for site in config.get("sites", []):
        try:
            sites.append(measure(site, query, control, workdir, args.refresh))
        except Exception as exc:
            sites.append({
                "name": site.get("name", site.get("url", "?")),
                "url": site.get("url", ""),
                "status": 0,
                "bytes": 0,
                "waf": False,
                "count_base": "",
                "count_control": "",
                "count_static": False,
                "control_ignored": True,
                "base_ids": 0,
                "control_ids": 0,
                "relevance_base": 0.0,
                "relevance_control": 0.0,
                "variants": [],
                "notes": ["measurement failed: %s: %s" % (type(exc).__name__, exc)],
            })

    report = summarise(sites)
    if args.out:
        Path(args.out).write_text(json.dumps(report, indent=1), encoding="utf-8")
    if args.md:
        print(render_md(report))
    else:
        print(json.dumps(report, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
