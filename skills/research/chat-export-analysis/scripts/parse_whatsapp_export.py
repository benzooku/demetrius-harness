#!/usr/bin/env python3
"""Parse a WhatsApp chat export into per-message records plus effort statistics.

Handles two export shapes:

  iOS text:    [17/05/26, 17:05:16] You: body
  markdown:    ## 17 May 2026  ...  [17:05] **You:** body
               (a quoted reply appears as a "> _You: original_" line above the body)

Usage:
    python3 parse_whatsapp_export.py <chat.txt|chat.md> > parsed.json
"""
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime

PATH = sys.argv[1] if len(sys.argv) > 1 else "chat.txt"

IOS_LINE = re.compile(
    r"^\[(\d{1,2}/\d{1,2}/\d{2,4}), (\d{1,2}:\d{2}:\d{2}\s?[AP]M)\] ([^:]+): (.*)$"
)
MD_DATE = re.compile(r"^## (\d{1,2}) ([A-Za-z]+) (\d{4})\s*$")
MD_MSG = re.compile(r"^\[(\d{1,2}):(\d{2})\] \*\*([^*]+):\*\*\s?(.*)$")
# a quoted reply appears as a blockquote preview above the real body, in either
# "> _Name: text_" or "> **Name:** text" form. Both are previews of an earlier
# message, not part of this one, so both must leave the body.
MD_QUOTE = re.compile(r"^\s*>.*$", re.M)
# a bold sender marker anywhere in the file, including inside a quote preview
MD_MARKER = re.compile(r"\*\*[^*\n]+:\*\*")

MONTHS = {
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6,
    "july": 7, "august": 8, "september": 9, "october": 10, "november": 11,
    "december": 12,
    "januar": 1, "februar": 2, "maerz": 3, "märz": 3, "april": 4, "mai": 5,
    "juni": 6, "juli": 7, "august": 8, "september": 9, "oktober": 10,
    "november": 11, "dezember": 12,
}


def parse_ios(text):
    recs = []
    cur = None
    for raw in text.splitlines():
        m = IOS_LINE.match(raw)
        if m:
            dt = datetime.strptime(
                m.group(1) + " " + m.group(2).replace(" ", ""), "%m/%d/%y %I:%M:%S%p"
            )
            cur = {"d": dt.date().isoformat(), "t": dt.strftime("%H:%M"),
                   "w": m.group(3).strip(), "x": m.group(4)}
            recs.append(cur)
            continue
        if cur is not None and raw.strip():
            cur["x"] += "\n" + raw
    return recs


def parse_markdown(text):
    lines = text.splitlines()
    recs = []
    date = None
    i = 0
    while i < len(lines):
        line = lines[i]
        dm = MD_DATE.match(line.strip())
        if dm:
            mo = MONTHS.get(dm.group(2).lower())
            if mo:
                date = (int(dm.group(3)), mo, int(dm.group(1)))
            i += 1
            continue
        mm = MD_MSG.match(line)
        if mm and date:
            body = [mm.group(4)]
            j = i + 1
            # a message body continues until the next message or date header
            while j < len(lines):
                nxt = lines[j]
                if (MD_MSG.match(nxt) or MD_DATE.match(nxt.strip())
                        or nxt.strip() == "---"):
                    break
                body.append(nxt)
                j += 1
            raw = "\n".join(body).strip()
            raw = MD_QUOTE.sub("", raw).strip()
            recs.append({
                "d": "%04d-%02d-%02d" % (date[0], date[1], date[2]),
                "t": "%s:%s" % (mm.group(1), mm.group(2)),
                "w": mm.group(3).strip(),
                "x": raw,
            })
            i = j
            continue
        i += 1
    return recs


def main():
    text = open(PATH, encoding="utf-8", errors="replace").read()
    if MD_DATE.search(text) or MD_MSG.search(text):
        recs = parse_markdown(text)
        shape = "markdown"
    else:
        recs = parse_ios(text)
        shape = "ios"

    if not recs:
        sys.exit("no messages parsed from " + PATH)

    # Three different counts, and they disagree on a markdown export:
    #   header_count  - timestamped message headers, i.e. real messages
    #   marker_count  - every bold sender marker anywhere, so a sender named
    #                   inside a quoted-reply preview is counted twice
    #   message_count - parsed records, after quote previews are stripped
    # Quote one of them explicitly when you give a number.
    if shape == "markdown":
        marker_count = len(MD_MARKER.findall(text))
        header_count = len(MD_MSG.findall(text))
    else:
        marker_count = len(re.findall(r"^\[[^\]]+\] [^:]+:", text, re.M))
        header_count = len(IOS_LINE.findall(text))

    senders = sorted({r["w"] for r in recs})
    by_month = defaultdict(lambda: defaultdict(int))
    chars = defaultdict(lambda: defaultdict(int))
    per_sender = defaultdict(Counter)
    for r in recs:
        mo = r["d"][:7]
        by_month[mo][r["w"]] += 1
        chars[mo][r["w"]] += len(r["x"])
        per_sender[r["w"]]["messages"] += 1
        per_sender[r["w"]]["chars"] += len(r["x"])
        per_sender[r["w"]]["questions"] += 1 if "?" in r["x"] else 0
        if "[Voice message]" in r["x"]:
            per_sender[r["w"]]["voice"] += 1

    months = []
    for mo in sorted(by_month):
        row = {"month": mo}
        for s in senders:
            n = by_month[mo][s]
            row[s] = n
            row[s + "_avg_chars"] = round(chars[mo][s] / n, 1) if n else 0
        total = sum(by_month[mo][s] for s in senders)
        row["total"] = total
        row["share_" + senders[0]] = round(
            100 * by_month[mo][senders[0]] / total, 1) if total else 0
        months.append(row)

    # who opens a conversation after a silence of N hours
    def dts(r):
        return datetime.strptime(r["d"] + " " + r["t"], "%Y-%m-%d %H:%M")

    times = [dts(r) for r in recs]
    initiations = {}
    for thresh_h in (4, 8, 12, 24):
        c = Counter()
        prev = None
        for r, t in zip(recs, times):
            if prev is None or (t - prev).total_seconds() > thresh_h * 3600:
                c[r["w"]] += 1
            prev = t
        initiations[str(thresh_h) + "h"] = dict(c)

    # reply latency, only where the other side answered
    lat = defaultdict(list)
    for i in range(1, len(recs)):
        if recs[i]["w"] != recs[i - 1]["w"]:
            gap = (times[i] - times[i - 1]).total_seconds() / 60.0
            if 0 <= gap <= 12 * 60:
                lat[recs[i]["w"]].append(gap)

    def stats(v):
        if not v:
            return {}
        s = sorted(v)
        return {
            "median_min": round(s[len(s) // 2], 1),
            "mean_min": round(sum(s) / len(s), 1),
            "p90_min": round(s[int(len(s) * 0.9)], 1),
            "n": len(s),
        }

    longest = sorted(recs, key=lambda r: len(r["x"]), reverse=True)[:8]

    out = {
        "source": PATH,
        "shape": shape,
        "marker_count": marker_count,
        "header_count": header_count,
        "message_count": len(recs),
        "senders": senders,
        "first": recs[0]["d"] + " " + recs[0]["t"],
        "last": recs[-1]["d"] + " " + recs[-1]["t"],
        "span_days": (times[-1] - times[0]).days,
        "per_sender": {s: dict(per_sender[s]) for s in senders},
        "by_month": months,
        "initiation_after_gap": initiations,
        "reply_latency": {s: stats(v) for s, v in lat.items()},
        "longest_messages": [
            {"w": r["w"], "d": r["d"], "t": r["t"], "x": r["x"][:300]}
            for r in longest
        ],
        "records": recs,
    }
    print(json.dumps(out, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
