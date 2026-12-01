#!/usr/bin/env python3
"""Sync the two copies of an FW entry and check the finding count.

An FW entry exists twice while the corpus migration is in flight:
the canonical copy in the vault and a historical copy in the app repo
under design/v2/14-FUTURE-WORK/. The vault copy is the same text with
repo-relative paths prefixed by the repo root. Edit one, derive the
other, never hand-edit both.

Usage:
  fw-entry-sync.py --app-copy <path> --vault-copy <path> [--write]
  fw-entry-sync.py --app-copy <path> --count-only

--write   rewrite the vault copy from the app copy (or vice versa if the
          app copy is missing). Without it, only report the differences.

Exit code 0 when the copies agree and the counts are consistent, 1
otherwise. Run it BEFORE committing the write-back: the count is
machine-checked by spine-lint, and a mismatch fails the next session's
lint for a reason nobody will remember.
"""

import argparse
import os
import re
import sys

# repo-relative path -> vault-relative path
PATH_RE = re.compile(
    r"(?<![\w/])((?:apps|design|\.hermes|bin|config|scripts)/[\w./-]+)"
)

# spine-lint's finding-heading shape: bare uppercase severity
HEAD_RE = re.compile(r"^###\s+(\d+)\.\s+(BLOCKER|MAJOR|MINOR)\b", re.M)

# spine-lint's prose count shape: "12 findings" / "12 review findings"
COUNT_RE = re.compile(
    r"(?<![\w-])(\d+)\s+(?:FW-\d+\s+)?(?:review\s+)?(?:findings|issues|defects)",
    re.IGNORECASE,
)
SEV_RE = re.compile(
    r"(?<![\w-])(\d+)\s+(?:blockers?|majors?|minors?|criticals?)", re.IGNORECASE
)


def app_to_vault(text, repo_root):
    return PATH_RE.sub(lambda m: repo_root.rstrip("/") + "/" + m.group(1), text)


def vault_to_app(text, repo_root):
    prefix = repo_root.rstrip("/") + "/"
    return text.replace(prefix, "")


def review_section(text):
    idx = text.find("## Review findings")
    return text[idx:] if idx >= 0 else ""


def frontmatter_findings(text):
    m = re.search(r"^review-findings:\s*(\d+)\s*$", text[:4000], re.M)
    return int(m.group(1)) if m else None


def report(text, label):
    heads = HEAD_RE.findall(review_section(text))
    total = len(heads)
    breakdown = {}
    for _, sev in heads:
        breakdown[sev] = breakdown.get(sev, 0) + 1
    fm = frontmatter_findings(text)
    print(f"  {label}: {total} finding headings, breakdown {breakdown or '{}'}")
    if fm is None:
        print(f"  {label}: NO review-findings in frontmatter")
    elif fm != total:
        print(f"  {label}: MISMATCH frontmatter review-findings={fm} vs {total} headings")
    prose = [int(x) for x in COUNT_RE.findall(text)]
    bad = sorted({n for n in prose if n != total})
    if bad:
        print(f"  {label}: prose counts that disagree with {total}: {bad}")
    sev_sums = []
    for m in re.finditer(r"^([a-z_]+):\s*(.+)$", text, re.M):
        parts = [int(x) for x in SEV_RE.findall(m.group(2))]
        if len(parts) >= 2:
            sev_sums.append((m.group(1), sum(parts)))
    wrong = [(k, v) for k, v in sev_sums if v != total]
    if wrong:
        print(f"  {label}: severity breakdowns that do not sum to {total}: {wrong}")
    return total, fm, (not bad and not wrong and (fm is None or fm == total))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--app-copy", required=True)
    ap.add_argument("--vault-copy")
    ap.add_argument("--repo-root", default="~/repos/blackgem_v2")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--count-only", action="store_true")
    args = ap.parse_args()

    app = None
    vault = None
    if os.path.exists(args.app_copy):
        app = open(args.app_copy, encoding="utf-8").read()
    if args.vault_copy and os.path.exists(args.vault_copy):
        vault = open(args.vault_copy, encoding="utf-8").read()

    if args.count_only:
        ok = True
        for text, label in ((app, "app"), (vault, "vault")):
            if text is None:
                continue
            _, _, good = report(text, label)
            ok = ok and good
        return 0 if ok else 1

    if app is None and vault is None:
        print("neither copy exists")
        return 1

    src, dst, direction = None, None, None
    if app is not None and vault is not None:
        if app_to_vault(app, args.repo_root) == vault:
            print("copies agree")
        else:
            print("COPIES DIFFER")
            if args.write:
                src, dst, direction = args.app_copy, args.vault_copy, "app->vault"
    elif app is not None:
        src, dst, direction = args.app_copy, args.vault_copy, "app->vault"
    else:
        src, dst, direction = args.vault_copy, args.app_copy, "vault->app"

    if src and dst and args.write and direction:
        text = open(src, encoding="utf-8").read()
        out = app_to_vault(text, args.repo_root) if direction == "app->vault" else vault_to_app(text, args.repo_root)
        with open(dst, "w", encoding="utf-8") as fh:
            fh.write(out)
        print(f"wrote {dst} ({direction})")
        src = dst
    elif src and dst and not args.write and direction:
        print(f"would rewrite {dst} from {src} ({direction})")

    ok = True
    for path in (args.app_copy, args.vault_copy):
        if path and os.path.exists(path):
            text = open(path, encoding="utf-8").read()
            _, _, good = report(text, os.path.basename(os.path.dirname(path)) or path)
            ok = ok and good
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
