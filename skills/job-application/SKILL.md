---
name: job-application
description: "Apply for a job: Anschreiben + tracker row."
tags: ["career", "bewerbung", "german", "writing"]
---

# /job-application

Generate an Anschreiben (cover letter) for a Stellenanzeige, save it locally,
and append a tracking row to the Bewerbungen 2026 Google Sheet.

## Inputs

Accept any of:
- Pasted URL to a Stellenanzeige (Stepstone, Indeed, LinkedIn, karriere.de, company page)
- Pasted raw text of the Anzeige
- "Apply for <Rolle> at <Firma>" with optional paste of the ad

Optional: tone override (`--tone formal|startup|agentur`, default `startup`),
Frist override if not in ad, role target override.

## What it does

1. **Read canonical profile:** `~/.hermes/bewerbungen/profile.md`
   (single source of truth for Lebenslauf + Anschreiben data).
2. **Extract posting facts:** Firma, Rolle, Standort, Frist, Aufgaben (3-5),
   Anforderungen (3-7), Gehalt if listed, Kontakt if listed, Quelle, URL.
   Use `web_extract` for URLs (works for most job boards; for LinkedIn
   often needs auth — flag if blocked).
3. **Choose tone** per profile.md defaults: `startup` for typical
   Karlsruhe SaaS / mid-size, `formal` for SAP / EnBW / 1&1 / public sector,
   `agentur` for small creative shops.
4. **Draft the Anschreiben** as a plain German letter. Goal: read like
   a real Werkstudent wrote it after one careful sitting — not like a
   template, not like a LinkedIn post, not like a cover-letter generator.

   **Structure (loose, not rigid):**
   - Sender block (right-aligned or left), recipient block (left),
     date in German spelled-out format, subject line "Betr.: Bewerbung
     als <Rolle> bei <Firma>", salutation. That's it for the chrome —
     no callout boxes, no fancy blocks.
   - Body in **3 short paragraphs**, but the *count is a default, not a
     rule*. If a posting genuinely fits 2 paragraphs (e.g. a one-line
     mini-Ausschreibung), write 2. If 4 helps the flow, write 4.
     The hard rule is *no more than ~280 words total in the body*.
   - Closing with signature "Mit freundlichen Grüßen / the user the user".

   **Principles (these are the only hard rules):**
   - **No invented facts about experience.** This is non-negotiable.
     Specifically: do NOT claim hands-on experience with a technology
     the user has not actually used. If the Anzeige asks for Java /
     Spring Boot / K8s / ABAP / React and the user only knows Elixir /
     Phoenix / Postgres / Docker, you MUST NOT write "Spring Boot ist mir
     vertraut" or "Erfahrung in React" — that's a lie that can be
     caught in the technical interview.
     - What you CAN say: the user is willing to learn new stacks, the
       user has transferable patterns from the technologies they DO know
       (REST API design, auth/sessions, SQL data modelling, containerised
       deployment).
     - The mapping table is in `~/.hermes/bewerbungen/profile.md` under
       "Technische Kenntnisse". Anything not in that list is forbidden.
     - When in doubt: pick the closest HONEST framing. Elixir/Phoenix
       is a backend MVC framework with REST, auth, and an ORM — that's
       a transferable pattern to Spring Boot, but the LETTER MUST NOT
       say "Spring Boot". Say "I have not used Spring Boot directly, but
       the Phoenix patterns I'm comfortable with map closely."

   - **Anchor to a domain, not an anatomy.** "Backend-Integration" is
     fine. "PLM-Datenquellen-Schnittstelle" is too deep. Name the area
     of work, not the technical micro-architecture behind it.
   - **Frame the Eigentätigkeit as a Lernprojekt, never a Produkt.**
     Never claim finished, production-ready, or deployed. Never list the
     full feature matrix — one or two features, then move on. This is
     important: the user does not want to be asked about code or proof, since
     much of it was AI-assisted.
   - **Include the three real credentials** (Abitur 1,5 + Vector-Stiftung,
     Eigentätigkeit in Elixir/Phoenix + Postgres, KIT B.Sc. Informatik ab
     10/2026). They can be combined or spread across paragraphs — the
     model decides based on flow.
   - **Logistik** (start date October 2026, hours 15-20/week, Karlsruhe
     Umzug) once, near the end. No need for a full paragraph if it fits
     in a sentence.
   - **Low-pressure meeting ask.** "Würde mich über ein kurzes
     Kennenlernen freuen" or "Kurzes Telefonat wäre super". Never the
     überformuliert version.
   - **Sender address from profile.md.** Always "Kenzingen, den <D>.
     <Monat> <YYYY>" regardless of where the user is when sending — recruiters
     don't care.

   **What to avoid (negative examples, not absolute bans):**
   - Don't start with "Mit großem Interesse habe ich Ihre Anzeige
     gelesen" or "Mit Begeisterung". Start with the company, the product,
     the stack, or the role — not with how excited you are.
   - Don't list every Anforderung from the Anzeige ("Sie suchen X, Y, Z
     und ich bringe X, Y, Z mit"). Pick one alignment and move on.
   - Don't use "Mit freundlichen Grüßen" with three blank lines and a
     fancy signature image. Plain text signature is correct.
   - Don't mention GitHub or any code URL. The letter shouldn't point
     recruiters at code the user can't fully defend.
   - Don't use "gerne mein Profil vorstellen", "ich bin überzeugt",
     "ich bringe alles mit". Empty filler.

   **Length budget:** 180-280 words for the body. Shorter is fine and
   often better. AI-tells scale with word count, but they also scale with
   *uniformity* — don't pad to hit a minimum.

   **Tone:** matches profile.md defaults. `startup` for typical SaaS /
   mid-size in Karlsruhe (formal, but warm — "Liebes Team" only for very
   small shops). `formal` for SAP / EnBW / 1&1 / public sector (no
   contractions, "im Rahmen meines Studiums" instead of "während meines
   Studiums"). `agentur` for small creative shops (can be looser if the
   job ad is loose).
5. **Save** as `~/bewerbungen/<firma-slug>-<rolle-slug>.md`.
   Slug = ascii lowercase, hyphens, no umlauts (saarbruecker, muenchen, …).
6. **Append tracker row** to Google Sheet `Bewerbungen 2026` at the
   range `Tabellenblatt1!A:L`, next empty row.
   Use:
   ```
   ~/.hermes/mcp-venvs/gws/bin/python \
     ~/.hermes/skills/productivity/google-workspace/scripts/google_api.py \
     sheets append <sid> 'Tabellenblatt1!A:L' --values '<json>'
   ```
   Sheet ID is in `~/.hermes/bewerbungen/config.json` under `sheet_id`.
   Columns: Firma, Rolle, Quelle, URL, Frist, Status, Beworben, Follow_up,
   Gehalt, Kontakt, Notizen, Brief_Pfad.
   New row defaults: Status=drafted, all others filled from extraction,
   Brief_Pfad=<absolute path>.
7. **Report back:** the saved path + the Sheet URL + a one-line summary
   of what was written. Ask for edits if anything looks off.

## Pitfalls

These are the specific failure modes that have happened at least once.
Each is in priority order — the ones at the top will end an application.

- **Never invent experience with a technology the user hasn't used.**
  This is the #1 way to fail. The Anzeige says "Spring Boot / React /
  K8s / ABAP", the model writes "Spring Boot ist mir aus eigener Praxis
  vertraut", the recruiter asks one technical follow-up question in the
  interview, and the application is dead. **The truth is the only
  legal content.** If the technology isn't in
  `~/.hermes/bewerbungen/profile.md` "Technische Kenntnisse", you may
  not write it. You MAY write the closest HONEST transferable-pattern
  claim (see principles section).
- **Do not invent salary, contact person, address, or any other fact.**
  If the Anzeige doesn't name the salary or the contact person, write
  "nicht genannt" — never make one up.
- **Do not auto-send email.** The skill writes the .md + Sheet row only.
  The user reviews, edits, and sends. (gws skill has `gmail send` but
  we don't invoke it from here — that's a separate, explicit step.)
- **`terminal` can hard-fail on the `sheets append` call** with
  `ValueError: embedded null byte` from `cron/lifecycle_guard.py`
  (`_read_referenced_script`) — the guard misparses the long `--values`
  JSON / script path as a script to open. Wrapping it in a `.sh` does
  not help. Workaround that works: write a small Python wrapper (e.g.
  `/tmp/append_row.py` that `json.load`s the row and `subprocess.run`s
  `google_api.py sheets append`), then invoke it via
  `execute_code` → `terminal("python3 /tmp/append_row.py")` instead of
  the `terminal` tool directly.
- **`web_extract` works on this box** (Keenable backend, keyless). It was
  broken until 2026-12-03 — the dead Brave key made autodetect pick the
  search-only `brave-free` provider. If extracts start failing, check
  `hermes config get web.extract_backend` first. `browser_navigate` on the
  Anzeige URL is still the fallback when the site blocks extraction.
- **LinkedIn ads** often block `web_extract`. If blocked, ask the user
  to paste the ad text directly and proceed.

## Self-checks before you finish

These run before declaring the task done. If any fails, fix it before
saving.

1. **Word count** of the body (between salutation and signature) is
   180-280. Below 130 = too thin; above 290 = padding, trim.
2. **Every named technology in the body** appears literally in
   `profile.md` "Technische Kenntnisse" — no exceptions. If a tech
   appears in the body but not in the profile, that's a lie; rewrite
   the claim or remove the tech.
3. **The opening sentence** does not start with "Mit [Adjektiv]…",
   "Ich bin…", or "Ich habe…". Start with the company, the product,
   the stack, or the role.
4. **Eigentätigkeit** is named as a Lernprojekt, not a Produkt. The
   letter does not say "fertig", "production-ready", or list the full
   feature matrix.
5. **No GitHub URL** anywhere in any output file.
6. **No invented facts** about salary, contact, address, or
   technologies.
7. **No "PLM-Datenquellen-Schnittstelle" anatomy.** Anchor is a domain
   or product name, not an internal architecture.
8. **The letter is not a near-copy of any prior Anschreiben in
   `~/bewerbungen/`** — if it is, you've drifted into template
   mode; rewrite.

## File outputs

- `~/bewerbungen/<slug>.md` — the Anschreiben (markdown source,
  only used as an intermediate for inspection — not normally opened)
- `~/bewerbungen/<slug>.html` — the Anschreiben as HTML
- `~/bewerbungen/<slug>.pdf` — the rendered PDF (the deliverable)
- Sheet row appended to `Bewerbungen 2026`
- Echo back a markdown snippet of the letter for quick Discord preview

## Important: do NOT re-read prior Anschreiben files

Once a real letter is generated, do not open or read it again as a
"reference" for future letters — that makes every new letter drift
toward whatever the last one looked like, which is exactly how letters
turn into templates. Generate from `profile.md` + the Anzeige only.

## Config

`~/.hermes/bewerbungen/config.json`:
```json
{
  "sheet_id": "...",
  "sheet_url": "...",
  "tabs": {"main": "Tabellenblatt1"},
  "columns": [...],
  "bewerbungen_dir": "~/bewerbungen"
}
```

If `config.json` is missing, run `gws` setup or fall back to local-only
(write the .md, skip the Sheet append, tell the user).

## Updating the Lebenslauf

The Lebenslauf is at `~/bewerbungen/lebenslauf.md`. Treat it as
rendered output from `profile.md`. To regenerate after a profile change,
re-emit the markdown file (the layout is intentionally minimal so a
human can edit either side without breaking the other).

PDF export (when the user says "send the Lebenslauf as PDF"):
```
pandoc ~/bewerbungen/lebenslauf.md \
  -o ~/bewerbungen/lebenslauf.pdf \
  --pdf-engine=xelatex
```
Fallback to wkhtmltopdf if xelatex is missing; tell the user.