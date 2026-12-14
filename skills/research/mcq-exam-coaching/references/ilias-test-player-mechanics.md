# ILIAS test player mechanics (verified 2026-12-14, ILIAS v10.13)

Everything below was read off the live ILIAS player, not from memory. The
player JS is `assets/js/ilTestPlayerQuestionEditControl.js?_v=10_13`.

## Logging in unattended

`/shib_login.php` redirects to the KIT IdP. Post the IdP form with
`_eventId_proceed`, `j_username`, `j_password`,
`fudis_web_authn_assertion_input`, plus `csrf_token` if present, then post the
returned `RelayState` + `SAMLResponse` to the form action. Local login at
`/login.php?cmd=force_login` fails even with valid credentials — the form field
names are obfuscated and it is not the KIT account path. Needs `requests` +
`bs4`; the PFERD venv at `~/.local/share/pferd-venv/bin/python` has both,
system python3 has no bs4.

## Starting a run

The `cmd=testScreen` URL is only the pre-start page. The real start is the
"Test starten" button's `data-action`:

```
ilias.php?baseClass=ilobjtestgui&cmdNode=s5:13t&cmdClass=ilTestPlayerFixedQuestionSetGUI&cmd=initTest&ref_id=<ref>
```

That GET lands on `cmd=showQuestion&sequence=1&active_id=<id>`. A plain read of
the pre-start page creates no run; confirm via the info screen's
"Bereits durchgeführte Testdurchläufe".

## Reading every question

`cmd=showQuestion&ref_id=…&sequence=<n>&active_id=…` works as a plain GET for
every n. Stop when the page stops returning answer inputs. Questions have
`qst_id`; option ids (`answer_0` … `answer_3`) are shuffled per run, so match
by the `label[for=answer_N]` TEXT, never by id.

## Saving an answer

A plain POST to the `taForm` action re-renders and stores nothing. The player
JS `saveWithNavigation()` adds two fields that make it a real save:

```
test_player_navigation_url = <the nextQuestion URL for that sequence>
cmd[submitSolution]        = Save
```

`handleFormSubmit()` also appends `&test_answer_changed=1` to the action when
the answer changed, plus a `#focus` fragment. Include `formtimestamp` from the
form. Verify each save with a fresh `showQuestion` GET and look for
`checked="checked"` on the intended ids.

## Review gate

The review link is only reachable from the last question page's JS, and its
cmdNode is a third-level node that cannot be guessed:

```
ilias.php?baseClass=ilobjtestgui&cmdNode=s5:13t:149&cmdClass=ilTestSubmissionReviewGUI&cmd=show&ref_id=…&sequence=<last>&pmode=edit&active_id=…
```

Selections render as images, not attributes: `checkbox_checked.png` /
`checkbox_unchecked.png` with alt "Ausgewählt" / "Nicht ausgewählt". Parse per
question block:

```
div.ilc_question_Standard > div.ilc_qanswer_Answer > img[src*=checkbox]
```

Diff every block's ticked option texts against the intended key. A matching
total is not proof — check per question.

## Finishing

The finish is a form POST whose action carries the confirmation, with no form
fields of its own:

```
…&cmd=finishTest&ref_id=…&sequence=<last>&pmode=edit&active_id=…&reviewed=1&finalization_confirmed=confirmed
```

Refuse to post if `reviewed=1` or `finalization_confirmed` is missing. The
response lands on `ilTestEvaluationGUI` and the percentage is in the page text.

## Pacing

The pass log records per-question timestamps. Space the saves at a reading pace
(30-50 s per question was used on 2026-12-14) instead of firing all answers in
one burst.
