---
name: mcq-exam-coaching
description: Use when answering the user's multiple-choice exam questions.
version: 1
author: Demetrius
license: MIT
metadata:
  hermes:
    tags: [exam, mcq, quiz, tutoring]
---

# Coaching the user on multiple-choice exam questions

## When to Use

the user sends a screenshot of checkbox questions from a lecture quiz (ethics, tech ethics,
or another course) and asks for the correct answer. Also use when he posts his own
picked answers and asks where he lost points.

the user works through lecture MCQ quizzes (screen-shotted, one checkbox set per question)
and asks for "the correct answer". He wants the answer the course wants, then a short
reason why the distractors fail.

## Rules

1. **Course framing beats philosophically-best answer.** The lecture's own framing wins.
   If a course explicitly introduces a named theory for a slot (e.g. "Ubuntu" for
   community ethics), that is the keyed answer even when a mainstream theory
   (Aristotle's Tugendethik) is defensible. Ask: which option set is the lecture
   organized around?
2. **Find the organizing principle of the option set.** Usually each option maps to
   one theory/criterion (Folgen / Prinzip / Charakter). The keyed answer names the
   right criterion explicitly.
3. **Single-select: one box.** the user lost points by ticking a second "near-miss"
   rephrasing. The distractor style in these quizzes is a plausible restatement, not
   an obviously wrong statement.
4. **Diagnose the pattern, not just the answer.** When the user shows his picks, say which
   option was the trap and why it sounds right.
5. **Absolute/guarantee wording marks a distractor.** In this quiz family the wrong
   multi-select options carry "garantiert", "ausschließlich", "verbindlich
   einklagbar", "nur an Mitglieder", "ohne Bedeutung". The keyed options keep the
   framework open (interpretation required, orientation without legal force). Use this
   as a fast screen, then confirm against the slide.
6. **Deliver the answer list, then the reasons.** the user wants to tick boxes, not read an
   essay: one line per question with the exact option text, followed by a short
   justification and the slide number. Keep it tight: answer first, then 2-4 lines of
   reasoning for the distractors.

## Multi-select quizzes: derive the key from score deltas

the user's quizzes use **checkboxes with several selectable answers** (ILIAS-style).
Rules that pay off:
- Only the **total score** is visible. Per-question feedback may be hidden.
- With one variable change per attempt you can read off which answer is keyed.
- Keep every other answer byte-identical between attempts, otherwise the delta is
  unreadable. Change ONE question per attempt, then use the score as a bit.
- If a question's key must be inferred, the option set excludes at most one
  "plausible rephrase"; a keyed set of 2 is common.

Score-delta arithmetic (two attempts, only question X differs):
- delta = +1 question -> the NEW selection is right, the OLD one was wrong.
- delta = 0 -> either both selections are wrong, or both are right (lenient
  grading that ignores extra ticks).
- Under strict set-equality grading, a selection is wrong if it differs from the
  keyed set in either direction (missing AND extra).

## ILIAS: READ-ONLY, ALWAYS

**Hard rule from the user (2026-11-23, stated explicitly and emphatically): never write to
ILIAS. Never submit answers, never start or finish a test run, never POST a form
that changes state on his behalf, never delete a run. Pull data only. No
exceptions.** Not for a probe, not for "one confirming attempt", not because
retakes are unlimited.

The rule is not ILIAS-specific. It applies to any graded or personal system of
the user's: if a write would create a record a human instructor or the user himself can see,
it is off limits. the user's answer key is his to submit.

Allowed:
- GET pages and read: question texts, option sets, test settings, result overviews,
  the Lernfortschritt page. Reading is fine even when it needs a login (Shibboleth
  at `https://<host>/shib_login.php`, credentials in `~/.config/PFERD/ilias.creds`).
- Derive the key from slides, vault notes, and public sources (ACM Code of Ethics,
  Agile Manifesto) and hand the user the exact option texts to tick himself.

Forbidden:
- Any POST that saves an answer, starts or finishes a run, deletes a run, edits the
  test object, or sends a message.
- Building a test submitter or a probe harness at all.
- Reading "the test can be retaken endlessly" as permission. Unlimited is not
  permitted.

When the key is uncertain: say which items are uncertain, why, and what to try
first. the user runs the attempt and reports the score. That is the whole workflow.

Without writing there is no score oracle, only the total score the user reports back.
Work from content, mark the risky items, and let his own retake be the feedback.

## Where the source material lives

The lecture decks and topic notes for this course are in the Obsidian vault, not
attached to the chat. the user usually says "check the presentation" meaning the deck of
the lecture the quiz belongs to.

- Vault root: `~/vault/`
- Course folder: `~/vault/KIT Informatik BSc WS2026-27/Ethik in der Informatik/`
  - `Vorlesung 01 - Einfuehrung.pdf`, `Vorlesung 02 - Professionelle Ethik.pdf`,
    `Vorlesung 03 - Technikethik.pdf`
  - `01 Themen/<NN> <topic>.md` — one atomic note per slide topic, with the slide
    page number cited in its header
  - `00 Übersichten/Pruefungsthemen.md` — prior quiz questions with own derivations
  - `01 Themen/55 Wochenquiz Vorlesung 03.md` — the format of a solved quiz note

Procedure:
1. Read the PDF deck text, not just the topic notes — the notes are derivations and
   can carry an earlier wrong derivation forward. Use
   `scripts/extract_slides.py` (run with the SYSTEM python3 via terminal; the
   execute_code sandbox python lacks pymupdf) and cite the slide number per answer.
2. Use the topic notes for the "Letzte Fragen" slides and for anything the deck
   states only in a bullet.
3. Questions that name an external framework (Agile Manifesto, ACM Code, EU AI Act)
   must be checked against the live source (agilemanifesto.org, acm.org/code-of-ethics),
   not from memory — the deck itself only links them as "Nachbereitung".

## Course: KIT "Ethik in der Informatik" (B.Sc. Informatik, 1. Jahr)

Prof. Dr. Kathrin Gerling + Anna-Lena Meiners, Forschungsgruppe HCI & Accessibility
(KIT, http://hci.iar.kit.edu). Weekly ILIAS tests, ungraded but:
- **each test needs >= 90% of questions correct** to count as passed
- **>= 80% of all tests must be passed** for the Studienleistung
- each test can be retaken **unlimited times within 2 weeks** of release
- the user sees only the total score, no per-question feedback -> the score is the oracle

The four theories the course teaches (Woche 1 slides):
| Theorie | Leitfrage | Fokus | Moral entsteht aus |
|---|---|---|---|
| Utilitarismus | beste Konsequenzen fuer alle? | Nutzen | Konsequenzen |
| Pflichtethik | kann meine Handlungsregel allgemeines Gesetz sein? | Rechte und Regeln | Universalen Prinzipien |
| Tugendethik | was wuerde eine tugendhafte Person tun? | Charakter/Verantwortung | Tugenden + Urteilskraft |
| Ubuntu | foerdert die Handlung Beziehungen und Gemeinschaft? | Beziehungen/Gemeinschaft | Gegenseitige Anerkennung |

Lecture wording to quote when answering: Ethik = "philosophische Disziplin mit der
Kernfrage: Wie sollen wir handeln?"; Moral = "beschreibt die gelebten Vorstellungen
von richtig und falsch in einer Gesellschaft oder Gruppe" (Gert); Recht =
"restriktive Ausdeutung von Werten und Moral", "Recht und Moral koennen voneinander
abweichen"; "Unterschiedliche ethische Ansätze koennen gleiche oder aehnliche
Urteile hervorbringen, aber begruenden anders"; "Ethische Rahmenwerke".

The last three slides ("Letzte Fragen") show the exact wording of F1-F3 with a
DIFFERENT option order than the quiz -> always match by text, not by position.

## Answer keys

- Woche 1 (10 questions): below, inline.
- Woche 2 "Professionelle Ethik" (13 questions): `references/woche-2-professionelle-ethik.md`
  (full table with slide backing). **Status 2026-11-23: key verified against ILIAS,
  full pass scored 52/52 (100 %).** The first content-only derivation was wrong on
  F8, F9 and F11 — always confirm with the score oracle before handing the user a final list.

## FULL ANSWER KEY (Woche 1, 10 questions) - give the EXACT TEXT, not letters

The quiz shuffles option order -> always tell the user the option TEXT.
- F1 Gemeinschaft im Vordergrund -> **Ubuntu**
- F2 "Du sollst nicht lügen" -> **"ein Ausdruck von Moral, da es sich um eine wertebasierte Regel handelt"**
- F3 Ethiktheorien geben -> **"abstrakte Rahmenwerke, innerhalb derer Empfehlungen fuer die
  Entwicklung von Technologien ausgearbeitet werden koennen"**
- F4 Moral vs Ethik -> **"Moral umfasst Vorstellungen und Normen des richtigen Handelns, Ethik
  reflektiert und prueft diese philosophisch"**
- F5 Recht und Moral -> **"Recht und Moral ueberschneiden sich, sind aber nicht identisch"**
- F6 Software-Security-Tests -> **"weil technische Entscheidungen Werte, Interessen und moegliche
  Folgen fuer unterschiedliche Betroffene beruehren"**
- F7 Utilitarismus -> **"Welche Handlung fuehrt zu den besten Konsequenzen fuer alle Betroffenen?"**
- F8 Kant / Fristverlaengerung -> **"Die Lüge ist falsch, weil eine Maxime, die das Lügen zur
  Erlangung persoenlicher Vorteile erlaubt, nicht widerspruchsfrei als allgemeines Gesetz gelten
  kann."**
- F9 Tugendethik -> **"Welche Eigenschaften und welche praktische Urteilskraft braucht eine gute
  Person, um angemessen zu handeln?"**
- F10 Warum bewerten Theorien unterschiedlich -> **UNRESOLVED**: key is NOT b ("unterschiedliche
  Kriterien ...") and NOT d ("verschiedene moralische Werte und Pflichten gewichten") - both
  scored wrong for the user. Candidates a) "weil ethische Theorien jeweils von unterschiedlichen
  gesellschaftlichen Normen ausgehen und diese als verbindlich voraussetzen" and
  c) "weil dieselbe Handlung aus unterschiedlichen moralischen Perspektiven betrachtet werden
  kann und dabei unterschiedliche Aspekte relevant werden". Try {a,c} first, then {a}, then {c},
  then {a,b}. Each retake is free -> the score is the oracle.

Do NOT repeat these mistakes: (1) recommending Tugendethik for F1 (the lecture's Ubuntu slot
wins), (2) recommending "gegensätzliche Handlungsanleitungen" for F3 (contradicts the summary
slide "gleiche oder aehnliche Urteile, aber begruenden anders").

### Evidence trail
Correct answers:
- F1 Gemeinschaft im Vordergrund -> **Ubuntu** (NOT Tugendethik). CONFIRMED by
  score delta: the user's Tugendethik -> Ubuntu moved 70% -> 80%. Utilitarismus=Folgen,
  Pflichtethik=Regel/Maxime, Tugendethik=Charakter/Tugenden, Ubuntu=Gemeinschaft.
- F2 "Du sollst nicht lügen" -> **"ein Ausdruck von Moral, da es sich um eine wertebasierte Regel handelt"** (Pflichtethik). CONFIRMED (single tick scored right).
- F3 Ethiktheorien geben -> **"abstrakte Rahmenwerke, innerhalb derer Empfehlungen
  fuer die Entwicklung von Technologien ausgearbeitet werden koennen"** (slides
  option 3, quiz option a). Slide-backed: the lecture calls the theories
  "Ethische Rahmenwerke" and says ethics yields no concrete Vorgaben, but
  frameworks in which tech recommendations are developed. The earlier guess
  ("gegensaetzliche Handlungsanleitungen") is NOT supported: the summary slide
  says the opposite ("gleiche oder aehnliche Urteile, aber begruenden anders").
- F3 Ethiktheorien geben -> **TWO correct: "abstrakte Rahmenwerke, innerhalb derer Empfehlungen
  fuer die Entwicklung von Technologien ausgearbeitet werden koennen" AND "zum Teil
  gegensaetzliche Handlungsanleitungen, und Einschaetzungen muessen daher immer in die
  jeweilige Theorie eingeordnet werden"**. PROVEN by elimination: the user scored wrong with
  {b,d}, with {b} alone and with {a} alone -> the key is a 2-element set, and content fits
  the lecture's thesis in two halves (ethics gives no concrete Vorgaben but abstract
  frameworks; those frameworks conflict, so every assessment must be situated in a theory).
  Fallback ladder if {a,b} still scores wrong: {a,b,d}, {a,d}, {a,c}, {a,b,c}.
- F10 Warum bewerten Theorien unterschiedlich -> **STILL OPEN, only F10 left**. Tried and
  wrong: {b,d}, {b}, {a,c}, {c}. So the key is a 2-element (or 3-element) set that contains
  at least one of a/c and one of b/d. Ladder, one attempt each, 100% = hit:
  1) {b,c} = "unterschiedliche Kriterien ... Folgen, Prinzipien, Charakter" + "unterschiedliche
     moralische Perspektiven ... unterschiedliche Aspekte"   <- most likely (Vergleichsfolie +
     Pluralismusfolie)
  2) {a,b}
  3) {c,d}
  4) {a,d}
  5) {b,c,d}  6) {a,b,c}  7) {a,b,d}  8) {a,c,d}
  Note: 90% already PASSES (>=90% of questions correct per test), F10 is only needed for 100%.
  The quiz reshuffles option order between attempts -> always match by TEXT.
- F4 Moral vs Ethik -> **"Moral umfasst Vorstellungen und Normen des richtigen Handelns, Ethik reflektiert und prüft diese philosophisch"**. CONFIRMED (single tick scored right).
- F5 Recht und Moral -> **"überschneiden sich, sind aber nicht identisch"**. CONFIRMED.
- F6 Software-Security-Tests -> **"weil technische Entscheidungen Werte, Interessen und mögliche Folgen für unterschiedliche Betroffene berühren"**.
- F7 Utilitarismus -> **"Welche Handlung führt zu den besten Konsequenzen für alle Betroffenen?"** CONFIRMED.
- F8 Kant, falscher Grund bei Fristverlängerung -> **"Die Lüge ist falsch, weil eine Maxime, die das Lügen zur Erlangung persönlicher Vorteile erlaubt, nicht widerspruchsfrei als allgemeines Gesetz gelten kann."**
- F9 Tugendethik -> **"Welche Eigenschaften und welche praktische Urteilskraft braucht eine gute Person, um angemessen zu handeln?"** CONFIRMED.
- F10 Warum bewerten Theorien unterschiedlich -> key contains NEITHER b NOR d
  (both scored wrong for the user: {b,d} in run 2, {b} in run 3). Remaining candidates:
  a) "weil ethische Theorien jeweils von unterschiedlichen gesellschaftlichen Normen
  ausgehen und diese als verbindlich voraussetzen" (theory-focused, fits the stem)
  c) "weil dieselbe Handlung aus unterschiedlichen moralischen Perspektiven
  betrachtet werden kann und dabei unterschiedliche Aspekte relevant werden"
  (perspective-focused). Try a first, then c. The old guess (b) was wrong.
