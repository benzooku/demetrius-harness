#!/usr/bin/env python3
"""Run one authorized ILIAS test: start, read, save, gate, finish.

    PY=~/.local/share/pferd-venv/bin/python
    $PY ilias_test.py start  --ref 3105614 --work w6
    $PY ilias_test.py read   --work w6
    $PY ilias_test.py check-key --work w6 --key key.json
    $PY ilias_test.py save   --work w6 --key key.json [--start 3]
    $PY ilias_test.py gate   --work w6 --key key.json
    $PY ilias_test.py finish --work w6

`start` and `finish` are the only writes; everything else is a GET. Run
`read` and `check-key` before the first `save`: reading the whole test first
is what catches a key-prefix mismatch before it costs a save.

key.json maps question number to a list of option-text prefixes:
    {"1": ["Faire Entscheidungsverfahren können Vertrauen stärken"],
     "4": ["Chancengerechtigkeit kann es erforderlich machen", ...]}

Option ids shuffle per run, so everything matches on the label text and reads
the ids off the live page. Needs requests + bs4 (the PFERD venv has both).
"""
import argparse
import json
import os
import random
import re
import sys
import time
import urllib.parse as up

import requests
from bs4 import BeautifulSoup

BASE = "https://ilias.studium.kit.edu"
CREDS = "~/.config/PFERD/ilias.creds"
UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/126.0 Safari/537.36")
PLAYER = "ILIAS%5CTest%5CPresentation%5CTestScreenGUI"


# ---------------------------------------------------------------- session

def creds():
    out = {}
    with open(CREDS) as fh:
        for line in fh:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            out[key.strip()] = value.strip()
    return out


def login(session):
    """Shibboleth dance. Enter at /shib_login.php, never the local login form."""
    account = creds()
    response = session.get(BASE + "/shib_login.php", timeout=60)
    if response.url.startswith(BASE) and "ilDashboard" in response.url:
        return True
    soup = BeautifulSoup(response.text, "html.parser")
    for _ in range(4):
        if soup.find("input", {"name": "SAMLResponse"}):
            break
        form = soup.find("form", {"method": "post"})
        if not form:
            return False
        action = form["action"]
        if action.startswith("http"):
            url = action
        else:
            origin = up.urlparse(response.url)
            path = action if action.startswith("/") else "/" + action
            url = "%s://%s%s" % (origin.scheme, origin.netloc, path)
        data = {"_eventId_proceed": "", "j_username": account["username"],
                "j_password": account["password"],
                "fudis_web_authn_assertion_input": ""}
        token = form.find("input", {"name": "csrf_token"})
        if token:
            data["csrf_token"] = token.get("value", "")
        response = session.post(url, data=data, timeout=60)
        soup = BeautifulSoup(response.text, "html.parser")
        if soup.find(id="fudiscr-form"):
            print("TFA required, cannot continue unattended", file=sys.stderr)
            return False
        if soup.find(id="attributeRelease"):
            print("attribute release changed, confirm once in a browser", file=sys.stderr)
            return False
    relay = soup.find("input", {"name": "RelayState"})
    assertion = soup.find("input", {"name": "SAMLResponse"})
    form = soup.find("form", {"method": "post"})
    if not (relay and assertion and form):
        return False
    session.post(up.urljoin(response.url, form["action"]),
                 data={"RelayState": relay.get("value", ""),
                       "SAMLResponse": assertion.get("value", "")}, timeout=60)
    response = session.get(BASE + "/ilias.php?baseClass=ilDashboardGUI", timeout=60)
    return "ilDashboardGUI" in response.url


def session_or_die():
    session = requests.Session()
    session.headers["User-Agent"] = UA
    if not login(session):
        print("login failed", file=sys.stderr)
        raise SystemExit(2)
    return session


# ------------------------------------------------------------------ pages

def norm(text):
    return " ".join((text or "").split())


def parse_question(html, url):
    """Option ids, label texts, the taForm action and its timestamp."""
    soup = BeautifulSoup(html, "html.parser")
    page = {"url": url, "action": "", "formtimestamp": "", "options": [],
            "nav": None, "review": None, "qst_id": None}
    form = soup.find("form", {"id": "taForm"})
    if form:
        page["action"] = up.urljoin(url, form.get("action") or url)
        stamp = form.find("input", {"name": "formtimestamp"})
        page["formtimestamp"] = stamp.get("value", "") if stamp else ""
    for box in soup.find_all("input", {"name": re.compile(r"multiple_choice_result")}):
        box_id = box.get("id") or ""
        label = soup.find("label", {"for": box_id})
        page["options"].append({"name": box.get("name"), "id": box_id,
                                "value": box.get("value", ""),
                                "qst_id": box.get("data-qst-id"),
                                "text": norm(label.get_text()) if label else "",
                                "checked": box.has_attr("checked")})
        if box.get("data-qst-id"):
            page["qst_id"] = box.get("data-qst-id")
    for anchor in soup.find_all("a"):
        href = (anchor.get("href") or "").replace("&amp;", "&")
        if "cmd=nextQuestion" in href:
            page["nav"] = up.urljoin(url, href)
            break
    # Newer ILIAS wires the nav buttons through JS rather than anchors, so fall
    # back to the checkNavigation argument. The save sticks without it (the
    # cmd[submitSolution] field is what makes it a save), but the real player
    # sends it and the server uses it for the redirect after saving.
    if not page["nav"]:
        match = re.search(r"checkNavigation\('([^']*cmd=nextQuestion[^']*)'", html)
        if match:
            page["nav"] = up.urljoin(url, match.group(1).replace("&amp;", "&"))
    # The review link only exists as a JS argument, and its cmdNode is a
    # third-level node that cannot be guessed. Pull it out of the page.
    match = re.search(r"checkNavigation\('([^']*ilTestSubmissionReviewGUI[^']*)'", html)
    if match:
        page["review"] = up.urljoin(url, match.group(1).replace("&amp;", "&"))
    return page


def state_path(work):
    return os.path.join(work, "run.json")


def load_state(work):
    with open(state_path(work)) as fh:
        return json.load(fh)


def save_state(work, state):
    os.makedirs(work, exist_ok=True)
    with open(state_path(work), "w") as fh:
        json.dump(state, fh, indent=1)


def load_key(path):
    with open(path) as fh:
        return {int(k): v for k, v in json.load(fh).items()}


def show_url(state, seq):
    return ("%s/ilias.php?baseClass=ilobjtestgui&cmdNode=%s"
            "&cmdClass=ilTestPlayerFixedQuestionSetGUI&cmd=showQuestion"
            "&ref_id=%s&sequence=%d&active_id=%s"
            % (BASE, state["cmd_node"], state["ref"], seq, state["active"]))


def pick(options, prefixes, seq):
    """Options whose text starts with a prefix. Ambiguous or missing aborts."""
    chosen = []
    for prefix in prefixes:
        hits = [o for o in options if o["text"].startswith(prefix)]
        if len(hits) != 1:
            print("F%d: prefix %r hits %d options" % (seq, prefix[:60], len(hits)),
                  file=sys.stderr)
            for o in options:
                print("    opt: %s" % o["text"][:120], file=sys.stderr)
            raise SystemExit(3)
        chosen.append(hits[0])
    return chosen


# -------------------------------------------------------------- commands

def cmd_start(args):
    session = session_or_die()
    # The pre-start page is only a launcher; the real start is its data-action.
    info = session.get("%s/ilias.php?baseClass=ilObjTestGUI&cmd=infoScreen&ref_id=%s"
                       % (BASE, args.ref), timeout=60)
    soup = BeautifulSoup(info.text, "html.parser")
    start = None
    for button in soup.find_all("button"):
        action = (button.get("data-action") or "").replace("&amp;", "&")
        if "cmd=initTest" in action:
            start = up.urljoin(info.url, action)
            break
    if not start:
        print("no initTest launcher on the info screen; is the test open?",
              file=sys.stderr)
        return 2
    landed = session.get(start, timeout=60)
    match = re.search(r"active_id=(\d+)", landed.url)
    node = re.search(r"cmdNode=([^&]+)", landed.url)
    if not match:
        print("initTest did not land on a question page: %s" % landed.url[:160],
              file=sys.stderr)
        return 3
    state = {"ref": str(args.ref), "active": match.group(1),
             "cmd_node": node.group(1) if node else "s5:13t"}
    save_state(args.work, state)
    print("run started: ref=%s active_id=%s cmdNode=%s"
          % (state["ref"], state["active"], state["cmd_node"]))
    return 0


def cmd_read(args):
    """Pure reads: saves nothing, leaves every box unticked."""
    session = session_or_die()
    state = load_state(args.work)
    os.makedirs(args.work, exist_ok=True)
    questions, seen = [], set()
    seq = 1
    while seq <= 40:
        response = session.get(show_url(state, seq), timeout=60)
        page = parse_question(response.text, response.url)
        if not page["options"]:
            break
        if page["qst_id"] in seen:
            break  # a repeated qst_id means we walked past the last question
        seen.add(page["qst_id"])
        with open(os.path.join(args.work, "q%02d.html" % seq), "w") as fh:
            fh.write(response.text)
        page["seq"] = seq
        questions.append(page)
        print("F%-2d qst=%s options=%d" % (seq, page["qst_id"], len(page["options"])))
        seq += 1
        time.sleep(1.5)
    with open(os.path.join(args.work, "questions.json"), "w") as fh:
        json.dump(questions, fh, indent=1, ensure_ascii=False)
    print("\n%d questions. Now derive the key and run check-key." % len(questions))
    return 0


def cmd_check_key(args):
    """Dry-run every prefix against the captured options. No session needed."""
    with open(os.path.join(args.work, "questions.json")) as fh:
        questions = {q["seq"]: q for q in json.load(fh)}
    key = load_key(args.key)
    bad = 0
    for seq in sorted(questions):
        for prefix in key.get(seq, []):
            hits = [o for o in questions[seq]["options"] if o["text"].startswith(prefix)]
            if len(hits) != 1:
                bad += 1
                print("F%-2d MISS %r hits=%d" % (seq, prefix[:70], len(hits)))
                for o in questions[seq]["options"]:
                    print("      opt: %s" % o["text"][:130])
    missing = sorted(set(questions) - set(key))
    if missing:
        print("no key for questions: %s" % missing)
        bad += len(missing)
    print("\nbad prefixes: %d" % bad)
    return 0 if bad == 0 else 1


def cmd_save(args):
    """Save one question at a time, paced, verifying each with a fresh read."""
    session = session_or_die()
    state = load_state(args.work)
    key = load_key(args.key)
    report = []
    for seq in range(args.start, max(key) + 1):
        page = parse_question(session.get(show_url(state, seq), timeout=60).text,
                              show_url(state, seq))
        if not page["action"] or not page["options"]:
            print("F%d: no form or options, abort" % seq, file=sys.stderr)
            return 2
        pick(page["options"], key[seq], seq)

        delay = random.uniform(args.min_delay, args.max_delay)
        print("F%d: reading %.0fs ..." % (seq, delay))
        time.sleep(delay)

        # re-read right before saving so ids and formtimestamp are current
        fresh = session.get(show_url(state, seq), timeout=60)
        page = parse_question(fresh.text, fresh.url)
        chosen = pick(page["options"], key[seq], seq)

        data = {"formtimestamp": page["formtimestamp"]}
        for option in chosen:
            data[option["name"]] = option["value"]
        # Without these two fields the POST is a no-op re-render that echoes
        # the boxes back as checked. See references/ilias-test-player-mechanics.md
        data["test_player_navigation_url"] = page["nav"] or ""
        data["cmd[submitSolution]"] = "Save"

        action = page["action"]
        if "test_answer_changed" not in action:
            action += "&test_answer_changed=1"
        session.post(action, data=data, timeout=60)

        time.sleep(random.uniform(2, 4))
        verify = parse_question(session.get(show_url(state, seq), timeout=60).text,
                                show_url(state, seq))
        got = sorted(o["id"] for o in verify["options"] if o["checked"])
        want = sorted(o["id"] for o in chosen)
        ok = got == want
        print("F%-2d saved=%s ticked=%s want=%s" % (seq, ok, got, want))
        report.append({"seq": seq, "ok": ok, "texts": [o["text"] for o in chosen]})
        if not ok:
            print("F%d save did not stick, stopping before the next question" % seq,
                  file=sys.stderr)
            return 3
        time.sleep(random.uniform(4, 9))
    with open(os.path.join(args.work, "save_report.json"), "w") as fh:
        json.dump(report, fh, indent=1, ensure_ascii=False)
    print("\nall saved. Run gate before finish.")
    return 0


def cmd_gate(args):
    """Hard gate: the review screen must match the key, or nothing is finished."""
    session = session_or_die()
    state = load_state(args.work)
    key = load_key(args.key)
    last = max(key)
    page = parse_question(session.get(show_url(state, last), timeout=60).text,
                          show_url(state, last))
    if not page["review"]:
        print("no review link on the last question page", file=sys.stderr)
        return 2
    response = session.get(page["review"], timeout=60)
    with open(os.path.join(args.work, "review.html"), "w") as fh:
        fh.write(response.text)
    soup = BeautifulSoup(response.text, "html.parser")

    # Selections render as images, not as checked attributes.
    blocks = []
    for block in soup.select("div.ilc_question_Standard"):
        rows = []
        for answer in block.select("div.ilc_qanswer_Answer"):
            image = answer.find("img", src=re.compile("checkbox", re.I))
            if not image:
                continue
            src = (image.get("src") or "").lower()
            rows.append(("checked" in src and "unchecked" not in src,
                         norm(answer.get_text())))
        if rows:
            blocks.append(rows)

    print("question blocks: %d" % len(blocks))
    problems = []
    for index, rows in enumerate(blocks, 1):
        ticked = sorted(text for hit, text in rows if hit)
        wanted = sorted(next((text for _, text in rows if text.startswith(prefix)),
                             "MISSING:%s" % prefix)
                        for prefix in key.get(index, []))
        ok = ticked == wanted
        print("F%-2d %s ticked=%d want=%d" % (index, "OK " if ok else "FAIL",
                                              len(ticked), len(wanted)))
        for text in ticked:
            print("     + %s" % text[:140])
        if not ok:
            problems.append(index)

    finish = None
    for form in soup.find_all("form"):
        action = (form.get("action") or "").replace("&amp;", "&")
        if "cmd=finishTest" in action:
            finish = up.urljoin(response.url, action)
            break

    if len(blocks) != len(key) or problems:
        print("\nNOT finishing: blocks=%d problems=%s" % (len(blocks), problems))
        return 5
    if not finish:
        print("\nreview matches but no finishTest form; not submitting")
        return 6
    with open(os.path.join(args.work, "finish.json"), "w") as fh:
        json.dump({"finish": finish}, fh)
    print("\ngate passed. Run finish to submit.")
    return 0


def cmd_finish(args):
    session = session_or_die()
    with open(os.path.join(args.work, "finish.json")) as fh:
        finish = json.load(fh)["finish"]
    if "reviewed=1" not in finish or "finalization_confirmed" not in finish:
        print("finish URL lacks the review confirmation, refusing", file=sys.stderr)
        return 3
    time.sleep(args.delay)
    response = session.post(finish, timeout=60)
    print("submitted: status %s" % response.status_code)
    lines = [line.strip() for line in
             BeautifulSoup(response.text, "html.parser").get_text("\n").splitlines()
             if line.strip()]
    for line in lines:
        if re.search(r"Erreichte Punkte|%|bestanden|Punkte", line, re.I):
            print("  >", line[:140])
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("start", help="start the one authorized run (WRITE)")
    p.add_argument("--ref", required=True)
    p.add_argument("--work", required=True)
    p.set_defaults(func=cmd_start)

    p = sub.add_parser("read", help="dump every question page, no ticks")
    p.add_argument("--work", required=True)
    p.set_defaults(func=cmd_read)

    p = sub.add_parser("check-key", help="validate key prefixes offline")
    p.add_argument("--work", required=True)
    p.add_argument("--key", required=True)
    p.set_defaults(func=cmd_check_key)

    p = sub.add_parser("save", help="answer and save, paced and verified")
    p.add_argument("--work", required=True)
    p.add_argument("--key", required=True)
    p.add_argument("--start", type=int, default=1,
                   help="resume at this question number")
    p.add_argument("--min-delay", type=float, default=32)
    p.add_argument("--max-delay", type=float, default=52)
    p.set_defaults(func=cmd_save)

    p = sub.add_parser("gate", help="review screen must match the key")
    p.add_argument("--work", required=True)
    p.add_argument("--key", required=True)
    p.set_defaults(func=cmd_gate)

    p = sub.add_parser("finish", help="submit the gated run (WRITE)")
    p.add_argument("--work", required=True)
    p.add_argument("--delay", type=float, default=6)
    p.set_defaults(func=cmd_finish)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
