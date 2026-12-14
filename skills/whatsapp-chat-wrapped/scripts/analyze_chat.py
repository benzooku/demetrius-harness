#!/usr/bin/env python3
"""Stats for a WhatsApp chat export.

Usage: python3 analyze_chat.py <chat.txt> > stats.json

Handles the shapes that break naive parsers: multi-line messages, a third sender
(bots in the thread), inline base64 images, media placeholders, skin-tone emoji
modifiers, and stretched spellings in the n-word counter.
"""
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime

PATH = sys.argv[1] if len(sys.argv) > 1 else "chat.txt"

LINE = re.compile(
    r"^\[(\d{1,2}/\d{1,2}/\d{2,4}), (\d{1,2}:\d{2}:\d{2}\s?[AP]M)\] ([^:]+): (.*)$"
)
CALL = re.compile(
    r"^\[(\d{1,2}/\d{1,2}/\d{2,4}), (\d{1,2}:\d{2}:\d{2}\s?[AP]M)\] - \[Call\]"
)
B64 = re.compile(r"^/9j/\S+")
MEDIA = re.compile(
    r"<(image|video|sticker|document|audio|voice message|contact|gif) omitted>", re.I
)
NWORD = re.compile(
    r"\b(nigg[a-z]*|nigg?a[s]?|nga[s]?|nig|niga|nega|neger\w*)\b", re.I
)

# --- parse -----------------------------------------------------------------

msgs = []  # [datetime, sender, text]
calls = []
cur = None
for raw in open(PATH, encoding="utf-8"):
    raw = raw.rstrip("\n")
    if B64.match(raw.strip()):
        if cur is not None:
            cur[2] += " <image omitted>"
        continue
    m = LINE.match(raw)
    if m:
        dt = datetime.strptime(
            m.group(1) + " " + m.group(2).replace(" ", ""), "%m/%d/%y %I:%M:%S%p"
        )
        body = m.group(4)
        if B64.match(body.strip()):
            body = "<image omitted>"
        cur = [dt, m.group(3), body]
        msgs.append(cur)
        continue
    if CALL.match(raw):
        calls.append(
            datetime.strptime(
                CALL.match(raw).group(1)
                + " "
                + CALL.match(raw).group(2).replace(" ", ""),
                "%m/%d/%y %I:%M:%S%p",
            )
        )
        cur = None
        continue
    if cur is not None and raw.strip():
        cur[2] += "\n" + raw

if not msgs:
    sys.exit("no messages parsed from " + PATH)

# --- emoji -----------------------------------------------------------------

EMOJI_RANGES = [
    (0x1F300, 0x1FAFF),
    (0x2600, 0x27BF),
    (0x1F000, 0x1F0FF),
    (0x2190, 0x21FF),
    (0x1F1E6, 0x1F1FF),
]
EMOJI_SINGLE = {
    0x2764, 0x2B50, 0x2B06, 0x2B07, 0x2705, 0x23F3, 0x2B05, 0x2B95, 0x23F8,
}
# modifiers that must attach to the preceding base emoji
JOINERS = {0xFE0F, 0x200D} | set(range(0x1F3FB, 0x1F400))


def clusters(s):
    out = []
    for ch in s:
        if ord(ch) in JOINERS and out:
            out[-1] += ch
        else:
            out.append(ch)
    merged = []
    for c in out:
        if c.startswith("\u200d") and merged:
            merged[-1] += c
        else:
            merged.append(c)
    return merged


def is_emoji(cluster):
    cp = ord(cluster[0])
    return any(a <= cp <= b for a, b in EMOJI_RANGES) or cp in EMOJI_SINGLE


def emojis(s):
    return [c for c in clusters(s) if is_emoji(c)]


# --- per-person ------------------------------------------------------------

LAUGH = re.compile(r"(hah|heh|😂|🤣|lol|xd|kekw|lmao|rofl|💀)", re.I)

per = defaultdict(
    lambda: {
        "msgs": 0, "chars": 0, "words": 0, "emojis": 0,
        "media": Counter(), "questions": 0, "allcaps_msgs": 0, "laugh_msgs": 0,
    }
)
media_total = Counter()
emoji_total = Counter()
emoji_by = defaultdict(Counter)

for dt, sender, text in msgs:
    d = per[sender]
    d["msgs"] += 1
    d["chars"] += len(text)
    d["words"] += len(text.split())
    found = emojis(text)
    d["emojis"] += len(found)
    emoji_total.update(found)
    emoji_by[sender].update(found)
    mk = MEDIA.search(text)
    if mk:
        kind = mk.group(1).lower()
        d["media"][kind] += 1
        media_total[kind] += 1
    if "?" in text:
        d["questions"] += 1
    letters = [c for c in text if c.isalpha()]
    if len(letters) >= 4 and all(c.isupper() for c in letters):
        d["allcaps_msgs"] += 1
    if LAUGH.search(text):
        d["laugh_msgs"] += 1

for sender, d in per.items():
    own = [t for _, s, t in msgs if s == sender]
    d["avg_words"] = round(d["words"] / d["msgs"], 2)
    d["avg_chars"] = round(d["chars"] / d["msgs"], 2)
    d["share"] = round(100 * d["msgs"] / len(msgs), 1)
    d["share_under_10_chars"] = round(
        100 * sum(1 for t in own if len(t) < 10) / len(own), 1
    )
    d["share_over_100_chars"] = round(
        100 * sum(1 for t in own if len(t) > 100) / len(own), 1
    )
    d["media"] = dict(d["media"])

# --- time ------------------------------------------------------------------

by_day = Counter(dt.date().isoformat() for dt, _, _ in msgs)
by_month = Counter(dt.strftime("%Y-%m") for dt, _, _ in msgs)
by_weekday = Counter(dt.strftime("%A") for dt, _, _ in msgs)
by_hour = Counter(dt.hour for dt, _, _ in msgs)

gaps = sorted(
    ((msgs[i][0] - msgs[i - 1][0], msgs[i - 1][0], msgs[i][0])
     for i in range(1, len(msgs))),
    reverse=True,
)

reply = defaultdict(list)
for i in range(1, len(msgs)):
    prev, now = msgs[i - 1], msgs[i]
    if prev[1] != now[1]:
        reply[now[1]].append((now[0] - prev[0]).total_seconds())

# a gap over 4h starts a new conversation
convos, current = [], [msgs[0]]
for m in msgs[1:]:
    if (m[0] - current[-1][0]).total_seconds() > 4 * 3600:
        convos.append(current)
        current = []
    current.append(m)
convos.append(current)
longest = max(convos, key=len)

days = sorted({dt.date() for dt, _, _ in msgs})
streak = best = 1
for i in range(1, len(days)):
    if (days[i] - days[i - 1]).days == 1:
        streak += 1
        best = max(best, streak)
    else:
        streak = 1

# --- runs of same sender ---------------------------------------------------

run_len = defaultdict(list)
i = 0
while i < len(msgs):
    j = i
    while j + 1 < len(msgs) and msgs[j + 1][1] == msgs[i][1]:
        j += 1
    run_len[msgs[i][1]].append(j - i + 1)
    i = j + 1

# --- vocabulary ------------------------------------------------------------

STOP = set("""
aber alle allem allen aller alles als also am an ander andere anderem anderen anderer
anderes anders auch auf aus bei beim bin bis bist da damit dann der den des dem die das
dass dazu dein deine denn dich dir du dies diese diesem diesen dieser dieses doch dort
durch ein eine einem einen einer eines er es euer eure fuer für gegen gewesen hab habe
haben hat hatte hatten hier hin hinter ich ihm ihn ihnen ihr ihre ihrem ihren ihrer ihres
im in indem ins ist ja jede jedem jeden jeder jedes jene jenem jenen jener jenes jetzt
kann kein keine keinem keinen keiner keines koennen können koennte könnte machen man
manche manchem manchen mancher manches mein meine meinem meinen meiner meines mich mir
mit muss musste nach nicht nichts noch nun nur ob oder ohne sehr sein seine seinem seinen
seiner seines seit selbst sich sie sind so solche solchem solchen solcher solches soll
sollte sondern sonst ueber über um und uns unse unsem unsen unser unses unter viel vom
von vor wann war waren warst was weg weil weiter welche welchem welchen welcher welches
wenn werde werden wie wieder will wir wird wirst wo wollen wollte wuerde würde wuerden
würden zu zum zur zwar zwischen beim schon nochmal mal grad gerade eigentlich halt echt
voll
""".split())
PLACEHOLDERS = {
    "omitted", "sticker", "image", "video", "gif", "voice", "message",
    "document", "audio",
}

words_by = defaultdict(Counter)
for _, sender, text in msgs:
    for w in re.findall(r"[a-zA-ZäöüÄÖÜß]{2,}", text.lower()):
        if w not in STOP and w not in PLACEHOLDERS and not w.isdigit():
            words_by[sender][w] += 1
words_all = Counter()
for c in words_by.values():
    words_all.update(c)

# --- links -----------------------------------------------------------------

urls = [u for _, _, t in msgs for u in re.findall(r"https?://\S+", t)]
domains = Counter(
    re.sub(r"^https?://(www\.)?", "", u).split("/")[0] for u in urls
)

# --- n-word counter --------------------------------------------------------

nword_per = defaultdict(Counter)
nword_days = Counter()
nword_hits = []
for dt, sender, text in msgs:
    for w in NWORD.findall(text):
        nword_per[sender][w.lower()] += 1
        nword_days[dt.date().isoformat()] += 1
        nword_hits.append((dt.strftime("%Y-%m-%d %H:%M"), sender, w.lower()))
nword_total = Counter()
for c in nword_per.values():
    nword_total.update(c)

# --- output ----------------------------------------------------------------

stats = {
    "total_messages": len(msgs),
    "total_calls": len(calls),
    "first": msgs[0][0].strftime("%Y-%m-%d %H:%M"),
    "last": msgs[-1][0].strftime("%Y-%m-%d %H:%M"),
    "span_days": (msgs[-1][0] - msgs[0][0]).days,
    "active_days": len(by_day),
    "msgs_per_active_day": round(len(msgs) / len(by_day), 1),
    "msgs_per_calendar_day": round(
        len(msgs) / max(1, (msgs[-1][0] - msgs[0][0]).days), 1
    ),
    "per_person": {k: dict(v) for k, v in per.items()},
    "media_total": dict(media_total),
    "total_emoji_uses": sum(emoji_total.values()),
    "distinct_emojis": len(emoji_total),
    "top_emojis": emoji_total.most_common(30),
    "top_emojis_by_person": {
        s: c.most_common(15) for s, c in emoji_by.items()
    },
    "by_month": sorted(by_month.items()),
    "by_weekday": dict(by_weekday),
    "by_hour": dict(sorted(by_hour.items())),
    "busiest_days": by_day.most_common(8),
    "longest_gaps": [
        [str(g), a.strftime("%Y-%m-%d %H:%M"), b.strftime("%Y-%m-%d %H:%M")]
        for g, a, b in gaps[:5]
    ],
    "longest_streak_days": best,
    "conversations": len(convos),
    "convo_openers": dict(Counter(c[0][1] for c in convos)),
    "median_convo_size": sorted(len(c) for c in convos)[len(convos) // 2],
    "convo_sizes": sorted((len(c) for c in convos), reverse=True)[:10],
    "longest_convo": [
        longest[0][0].strftime("%Y-%m-%d %H:%M"),
        longest[-1][0].strftime("%Y-%m-%d %H:%M"),
        len(longest),
    ],
    "replies": {s: len(v) for s, v in reply.items()},
    "median_reply_min": {
        s: round(sorted(v)[len(v) // 2] / 60, 1) for s, v in reply.items()
    },
    "avg_reply_min": {
        s: round(sum(v) / len(v) / 60, 1) for s, v in reply.items()
    },
    "pct_reply_under_5min": {
        s: round(100 * sum(1 for x in v if x < 300) / len(v), 1)
        for s, v in reply.items()
    },
    "longest_run": {s: max(v) for s, v in run_len.items()},
    "avg_run": {s: round(sum(v) / len(v), 2) for s, v in run_len.items()},
    "runs_of_3plus": {
        s: sum(1 for n in v if n >= 3) for s, v in run_len.items()
    },
    "vocab_size": {s: len(c) for s, c in words_by.items()},
    "top_words": {s: c.most_common(25) for s, c in words_by.items()},
    "top_words_all": words_all.most_common(30),
    "urls": len(urls),
    "urls_by_person": dict(
        Counter(s for _, s, t in msgs if re.search(r"https?://", t))
    ),
    "domains": domains.most_common(12),
    "longest_messages": [
        [s, dt.strftime("%Y-%m-%d"), t[:200]]
        for dt, s, t in sorted(msgs, key=lambda m: len(m[2]), reverse=True)[:6]
    ],
    "nword_total": sum(nword_total.values()),
    "nword_variants": dict(nword_total.most_common()),
    "nword_per_person": {s: dict(c) for s, c in nword_per.items()},
    "nword_per_person_total": {s: sum(c.values()) for s, c in nword_per.items()},
    "nword_top_days": nword_days.most_common(5),
    "nword_first": nword_hits[0] if nword_hits else None,
    "nword_last": nword_hits[-1] if nword_hits else None,
    "nword_peak_day": nword_days.most_common(1)[0] if nword_days else None,
}

print(json.dumps(stats, indent=1, ensure_ascii=False, default=str))
