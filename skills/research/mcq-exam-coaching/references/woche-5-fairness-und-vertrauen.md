# Woche 5 "Fairness und Vertrauen" — key (14 questions)

**Status: VERIFIED. A full pass with this key scored 100.00 % on 2026-12-14**
(14 of 14 questions, 56 of 56 points). Every row below is confirmed by the score,
including the three external-report questions F12-F14. The machine-readable form is
`woche-5-key.json` in this directory, usable as `--key` for `scripts/ilias_test.py`.

Source deck: `Vorlesung 05 - Fairness und Vertrauen.pdf` in the course folder of the
vault. The three "Letzte Fragen" slides (p. 51-53) mark their own solution with
"(richtig)", always on the second option as printed. Option order in the quiz is
shuffled, so match by text, never by position or by answer id.

## Key

| # | Key (option text prefix) | Ticks | Backing |
|---|---|---|---|
| F1 | Faire Entscheidungsverfahren können Vertrauen stärken; umgekehrt lässt sich aus bestehendem Vertrauen nicht auf die Fairness eines Systems schließen. | 1 | p. 51, marked "(richtig)". The "lange Zeit zuverlässig" option inverts the direction: reliability does not license a fairness inference. |
| F2 | Deceptive Design liegt vor, wenn Gestaltungsentscheidungen menschliche Erwartungen oder kognitive Verzerrungen ausnutzen und dabei Anbieterinteressen priorisieren. | 1 | p. 52, marked "(richtig)". The three distractors each describe a neutral design effect (pre-structuring, speed, hidden information) without the exploitation-plus-provider-interest core. |
| F3 | Verantwortung verteilt sich auf verschiedene Beteiligte; entscheidend sind unter anderem ihre jeweiligen Rollen, Pflichten und Möglichkeiten, Auswirkungen zu beeinflussen. | 1 | p. 53, marked "(richtig)". |
| F4 | Chancengerechtigkeit kann es erforderlich machen, unterschiedliche Ausgangsbedingungen zu berücksichtigen. / Eine Ungleichbehandlung zum Ausgleich bestehender Nachteile kann je nach Perspektive als unfair angesehen werden. / Bei der Verteilung begrenzter Fördermittel kann es Verteilungsgerechtigkeit entsprechen, Personen mit besonders hohem finanziellem Bedarf gezielt zu unterstützen. | 3 | The three fairness principles of p. 9. The "exakt dieselbe Unterstützung" option is the Gleichbehandlung confusion and is the only wrong one. |
| F5 | Utilitarismus: Bei der Anpassung sollte berücksichtigt werden, welche positiven und negativen Folgen sich für alle betroffenen Gruppen ergeben. / Tugendethik: Die Entwickler:innen sollten reflektieren, ob ihr Umgang mit der Benachteiligung Eigenschaften wie Gerechtigkeitssinn und Verantwortungsbewusstsein widerspiegelt. | 2 | Theory-to-statement matching. The Ubuntu option is misassigned (individual benefit is not Ubuntu), and the Pflichtethik option describes a utilitarian criterion. |
| F6 | Nach der Einführung werden regelmäßig die Auswirkungen des Algorithmus geprüft, insbesondere auf möglicherweise benachteiligte Gruppen. | 1 | Dropping sensitive attributes does not exclude discrimination, a one-off bias check does not hold long-term, and developers alone setting the criteria is the technical-expertise fallacy. |
| F7 | Utilitarismus: Bei der Bewertung sollte abgewogen werden, ob der wirtschaftliche Nutzen für das Unternehmen und seine Beschäftigten die Nachteile für die Nutzenden überwiegt und insgesamt positive Folgen entstehen. / Pflichtethik: Die Gestaltung ist problematisch, weil die selbstbestimmte Entscheidung der Nutzenden eingeschränkt und ihre Autonomie nicht ausreichend respektiert wird. / Ubuntu-Ethik: Die Gestaltung sollte auch danach beurteilt werden, ob sie ein respektvolles Verhältnis zwischen Unternehmen und Nutzenden fördert und die gegenseitige Verantwortung berücksichtigt. | 3 | The Tugendethik option is misassigned: it names economic competitiveness, not a virtue. |
| F8 | Erwartungen und Interessen von Nutzenden und Anbietern werden besser aufeinander abgestimmt. / Nutzende werden durch die Gestaltung dabei unterstützt, informierte Entscheidungen zu treffen. / Bestehende Gestaltungspraxis wird kritisch bewertet und es werden alternative User Journeys entwickelt. | 3 | The "Zusätzliche Informationen werden zurückgehalten" option is the opposite of supporting informed decisions. |
| F9 | Verschiedene Akteur:innen können Verantwortung tragen. Diese kann sich entsprechend der Einflussmöglichkeiten und Pflichten aufteilen. | 1 | The other three each assign responsibility to a single actor or to nobody. |
| F10 | Nachvollziehbarkeit und Transparenz hinsichtlich der Funktionsweise und der Grenzen des Systems. / Die Möglichkeit, Entscheidungen zu überprüfen und bei Bedarf menschliche Eingriffe vorzunehmen. / Klare Zuständigkeiten und Verantwortlichkeiten bei der Entwicklung und Nutzung des Systems. | 3 | The fourth option carries the guarantee wording ("Zusicherung", "fehlerfrei", "unabhängig vom Anwendungskontext"). |
| F11 | Wenn Verantwortlichkeiten nachvollziehbar sind, können problematische Entscheidungen und Auswirkungen besser beurteilt und adressiert werden. Das ist eine Voraussetzung für faire und vertrauenswürdige Systeme. / Werden Verantwortung und Urheberschaft bei KI-gestützter Entwicklung weniger sichtbar, wird es schwieriger, die Entwicklung und Auswirkungen eines Systems kritisch zu beurteilen. | 2 | The "ist damit bereits gewährleistet" option is a guarantee distractor; the "weniger entscheidend" option contradicts the transparency material. |
| F12 | Das System berücksichtigte neben Kriminalitätsdaten auch sozioökonomische Merkmale wie Einkommen, Familiengröße und Sozialhilfebezug. / Eine Untersuchung identifizierte mögliche Beeinträchtigungen unter anderem des Rechts auf Gleichbehandlung und der Unschuldsvermutung. / Die Verwendung von Risikoprofilen für bestimmte Gebiete kann dazu führen, dass Menschen aufgrund ihres Wohnorts stärker unter polizeiliche Beobachtung geraten. | 3 | External report. The "ausschließlich Daten über bereits verurteilte Straftäter:innen" option is false: the system also used socio-economic data and could affect other groups. |
| F13 | Polizeibeamt:innen wurden nicht ausreichend über die Grenzen und Risiken des Systems informiert. / Die Vorhersagequalität und der tatsächliche Nutzen des Systems waren umstritten. | 2 | External report. The "unabhängige Kontrollinstanz von Beginn an" option is false, and the "nachvollziehen, welche konkreten Faktoren" option is false because the system was closed. |
| F14 | Obwohl eine frühe Evaluation keine signifikante Verringerung der Kriminalitätsrate in den untersuchten Gebieten nachweisen konnte, wurde die landesweite Einführung weiter vorangetrieben. / Der niederländische Rechnungshof stellte unter anderem Risiken hinsichtlich verzerrter Ergebnisse, Datenschutz und Rechenschaftspflicht fest. / Die Polizei verließ sich bei der Einsatzplanung zunehmend auf algorithmische Vorhersagen, ohne deren Aussagekraft und Grenzen ausreichend zu berücksichtigen. | 3 | External report. The cost-transparency option is not something the report states. |

## F12 to F14 depend on an external report

The stems name the source by URL: the AlgorithmWatch piece on the Dutch police's
Crime Anticipation System, `https://algorithmwatch.org/de/predictive-policing-niederlande-cas/`.
Read it and key from it. These three questions are not answerable from the deck, and
recalling the case from memory is exactly the failure mode that produces a confident
wrong key. Fetch the article, keep the fetched text, and cite what it actually says.

Points the report settles, for the rows above:
- The system combined police data with data from the national statistics office,
  including average district income, family size, welfare recipients and single-person
  households.
- An analysis named at least four individual rights it could impair: autonomy, the
  presumption of innocence, the prohibition of unequal treatment, and explainability.
- The system was closed: officers could not see which data drove a given prediction.
- Officers were not informed about its limits and risks.
- The national audit office found medium-to-high risk on every criterion, across
  accountability, training-data bias, data protection and IT management.
- An early evaluation found no significant crime reduction, and the nationwide rollout
  went ahead anyway.

## Notes for a future session

- The sizes are settled: 1-tick on F1, F2, F3, F6, F9; 2-tick on F5, F11, F13; 3-tick
  on F4, F7, F8, F10, F12, F14. 29 ticks in total.
- The three slide questions mark their own solution with "(richtig)", always on the
  second option as printed. That is the course's key, so take it and spend the effort
  on the questions the deck leaves open.
- One wording trap cost a save on the first attempt: the slide option reads "Deceptive
  Design liegt insbesondere dann vor, wenn…", the quiz option reads "Deceptive Design
  liegt vor, wenn…". Run `check-key` before saving anything.
- The review gate comes before `finishTest`, not after.
