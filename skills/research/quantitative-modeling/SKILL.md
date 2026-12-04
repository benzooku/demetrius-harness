---
name: quantitative-modeling
description: "Use when modeling a verbal hypothesis quantitatively."
version: 0.1.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [math, modeling, simulation, monte-carlo, queueing, bias, german]
    related_skills: [math-concept-explanation, unslop, responding-to-the-user]
---

# Quantitative modeling of a verbal hypothesis

Taking a hypothesis stated in prose ("men who cheat sleep with more women, so women overestimate how many men are bad") and turning it into numbers that either support or kill it. The deliverable is a model whose every figure traces back to a stated parameter, plus the point where the model stops being trustworthy.

This is not `math-concept-explanation` (that explains a definition from a source document; here there is no source, the model is built from scratch). The two are adjacent but the workflows do not overlap.

## When to Use

- the user asks for a "theoretische mathe aufgabe" and hands over numbers as prose assumptions.
- A claim of the form "X is over/under-represented" needs a derivation, not an opinion.
- A follow-up adds a realism constraint to a model you already built ("include that bad men are coupled 55% of the time").
- A parameter must be inverted ("what share of bad men would it take so that half the women never had one").

## Procedure

**1. Name every parameter with units and a horizon.** Restate the prose as a parameter table before any algebra: population share p, mean duration mu, coupled fraction F, horizon T, and whatever else the prose implies. Every number in the final answer must trace to a parameter or to an assumption you flag explicitly. If the prose is ambiguous, do not pick a reading silently, see step 2.

**2. Resolve ambiguity by modeling both readings.** "A new relationship every 3-10 months" can mean the duration of a relationship or the interval between relationship starts. These give different rates and different answers. Compute both, name them (A and B), state which one you think is the more natural reading and why, and report both. the user accepted this without pushback, and it is the honest form: the reader sees which choice moves the result.

**3. Convert time budgets into event rates with Little's Law.** If the prose gives a fraction of lifetime spent in a state F and a mean duration mu, the event rate is λ = F/mu. Never treat duration and inter-arrival interval as the same number, and never add a coupled fraction on top of a rate that already implies one. Adding a realism constraint changes the rates first and the outputs second, so re-derive the rates before touching results.

**4. Decompose the denominators, all of them.** A "share" is ambiguous until you say of what. For a population of units with heterogeneous turnover, at least four quantities coexist and they can disagree in sign:
- population share (of all units)
- time share (of all unit-time)
- flow share (of newly created units)
- availability share (of units currently free or unsaturated)

The interesting content is the divergence between them, and it is where the bias lives. Build the table. Say in one line which share the subject of the claim actually experiences.

**5. Explain the mechanism, not just the number.** When the flow share beats the population share, say why in mechanical terms: units with faster turnover circulate through the pool more often, so whoever waits encounters them out of proportion. When the availability share lands on the other side of the population share, say that too. A model that reports a divergence without the mechanism reads as a coincidence.

**6. Write the closed form, then validate it on a grid before quoting it.** Derive the analytic expression, then simulate the same process and compare across a grid of p and T. Report both columns and name the divergence. A closed form that was never checked against a simulation is a guess with LaTeX around it. Expect the geometric approximation (1-q)^N to drift near the threshold because real partner sequences are less independent than the formula assumes; use the simulation as the arbiter near the threshold and say so.

**7. Invert by bisection, not by algebra.** When you need the parameter value that hits a target probability, bisect on the validated function and report the threshold from both the closed form and the simulation. The two thresholds differing by a factor of 1.5 is itself a finding worth stating, not something to smooth over.

**8. State which input drives the result.** Run the sensitivity: if the result depends only on the ratio of two rates and not on their absolute level, say that explicitly, and show the line that proves it. A reader who knows which knob matters can judge how much the conclusion survives a wrong assumption.

**9. Surface the equilibrium consequences.** Models like this predict things the user did not ask about and did not know: a nonzero share of the population permanently single, a couple-time balance that constrains the women's side. Those predictions are where the premise usually breaks. Put them in the answer as results, not as caveats.

**10. Close with the falsifiable assumptions, not a disclaimer list.** Name the assumptions that would change the numbers if wrong (homogeneous matching, no selection on observables, parallel relationships modeled as independent streams) and the direction of the change. Then offer the next artifact, usually a plot or a document.

## Shape of the answer

German when the user asks in German. LaTeX for anything with a rate, a fraction, or a threshold. Tables for parallel structure: parameter values, the four-share decomposition, thresholds across horizons, sensitivity across readings. Headers for the main moves, not per-paragraph labels.

Order that worked: the finding that the extra constraint produced (lead with it, it is why the follow-up was asked), the parameter table, the decomposition, the headline numbers, the threshold, sensitivity, limits, then the offer of a plot or document.

Keep the unslop rules in force: no em dashes, no "Let's dive in", no rule-of-three padding, no bold on every noun.

## Pitfalls

- **Quoting an unvalidated closed form.** Derive it, then simulate it on a grid. The two disagreed by more than a factor at intermediate p in practice, and only the grid caught it.
- **Letting a coupled fraction double-count.** Adding "X% of the time in a relationship" on top of a rate already derived from durations inflates everything. Pick one source for the rate.
- **Parallel streams and the time budget.** If a unit holds C concurrent relationships, the per-stream coupled fraction must satisfy 1-(1-f)^C = F for the aggregate F to hold, or the aggregate coupled time inflates with C.
- **Reporting a bias factor without its denominator.** "2.45x" is meaningless alone. Always pair it with the population share it is measured against.
- **Reading a zero in a simulation as a proof.** With n agents, P=0.0000 means "below the resolution of this sample", not "impossible". Say which.
- **Silently choosing one reading of an ambiguous parameter.** Model both, report both.
- **Hiding an equilibrium consequence.** The share of the population left permanently unmatched is a result of the model and usually the most useful line in the answer.

## Verification

Before sending, check:

- Every figure traces to a stated parameter or a flagged assumption.
- Both readings of an ambiguous parameter are present, or the ambiguity was resolved in one clearly labelled line.
- The analytic column was compared against simulation on a grid, and the divergence is stated.
- The mechanism behind any divergence between shares is explained, not just displayed.
- Thresholds are reported from both closed form and simulation when they differ.
- The assumptions that would change the conclusion, and their direction, are named.
