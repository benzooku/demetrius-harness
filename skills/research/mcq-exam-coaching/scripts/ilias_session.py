#!/usr/bin/env python3
"""Log into KIT ILIAS and print the weekly test landscape. Read-only.

Nothing here touches a test object: the only POSTs are the Shibboleth
authentication handshake, and every test page is fetched with GET.

Usage:
    ~/.local/share/pferd-venv/bin/python ilias_session.py ["<course title fragment>"]

Needs requests and bs4; the PFERD venv has both. Credentials come from
~/.config/PFERD/ilias.creds (username= / password=).
"""
import re
import sys
import urllib.parse as up

import requests
from bs4 import BeautifulSoup

BASE = "https://ilias.studium.kit.edu"
CREDS = "~/.config/PFERD/ilias.creds"
UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/126.0 Safari/537.36")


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
        data = {
            "_eventId_proceed": "",
            "j_username": account["username"],
            "j_password": account["password"],
            "fudis_web_authn_assertion_input": "",
        }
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
    session.post(
        up.urljoin(response.url, form["action"]),
        data={"RelayState": relay.get("value", ""),
              "SAMLResponse": assertion.get("value", "")},
        timeout=60,
    )
    response = session.get(BASE + "/ilias.php?baseClass=ilDashboardGUI", timeout=60)
    return "ilDashboardGUI" in response.url


def anchors(html, base):
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup.find_all("a"):
        href = tag.get("href")
        if href:
            yield " ".join(tag.get_text().split()), up.urljoin(base, href.replace("&amp;", "&"))


def text_lines(html):
    soup = BeautifulSoup(html, "html.parser")
    return [line.strip() for line in soup.get_text("\n").splitlines() if line.strip()]


def value_after(lines, label):
    """The info screen renders a label line followed by its value line."""
    for index, line in enumerate(lines):
        if line == label and index + 1 < len(lines):
            return lines[index + 1]
    for index, line in enumerate(lines):
        if line.startswith(label) and index + 1 < len(lines):
            return lines[index + 1]
    return "?"


def main():
    wanted = sys.argv[1] if len(sys.argv) > 1 else "Ethik in der Informatik"
    session = requests.Session()
    session.headers["User-Agent"] = UA
    if not login(session):
        print("login failed", file=sys.stderr)
        return 2

    page = session.get(BASE + "/ilias.php?baseClass=ilmembershipoverviewgui", timeout=60)
    course = next((href for label, href in anchors(page.text, page.url) if wanted in label), None)
    if not course:
        print("course not found in the membership overview", file=sys.stderr)
        return 3

    page = session.get(course, timeout=60)
    folder = next((href for label, href in anchors(page.text, page.url) if "Tests" in label), None)
    if not folder:
        print("no test folder on the course page", file=sys.stderr)
        return 4

    page = session.get(folder, timeout=60)
    ref_ids = []
    for ref in re.findall(r"ref_id=(\d+)", page.text):
        if ref not in ref_ids:
            ref_ids.append(ref)

    for ref in ref_ids:
        info = session.get(
            BASE + "/ilias.php?baseClass=ilObjTestGUI&cmd=infoScreen&ref_id=%s" % ref,
            timeout=60,
        )
        lines = text_lines(info.text)
        title = next((line for line in lines if line.startswith("Test: ")), None)
        if not title:
            continue  # not a test object
        print(title[len("Test: "):].replace(": KIT-ILIAS", ""))
        print("   ref_id     %s" % ref)
        print("   runs done  %s" % value_after(lines, "Bereits durchgeführte Testdurchläufe"))
        print("   run limit  %s" % value_after(lines, "Maximale Anzahl von Testdurchläufen"))
        print("   window     %s -> %s" % (value_after(lines, "Start"), value_after(lines, "Ende")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
