# Preregistration (DRAFT: not frozen, not submitted)

To be finalised after the pilot, committed with the item hashes and analysis scripts, tagged
`v1-frozen` and posted on OSF before the main run.

## Question

Does stress framing change LLM decision accuracy, independently of and in interaction with
real resource constraints?

## Confirmatory hypotheses (two-sided; Claude Haiku 5.5; Holm correction across these five)

| ID | Contrast (log-odds) | Outcome |
| --- | --- | --- |
| H1 | F3 − F1 at C0 | Accuracy, T1–T3 |
| H2a | C1 − C0 at F1 | Accuracy, T1–T3 |
| H2b | C2 − C0 at F1 | Accuracy, T1–T3 |
| H3 | mean over C1 and C2 of (F3 − F1) − (F3 − F1 at C0) | Accuracy, T1–T3 |
| H5 | F3 − F1 at C0 | Chose the gamble, T4 |

H4 (reasoning effort) is deferred and will not be tested in phase 1.

## Models

- `correct ~ framing * constraint + task + difficulty + (1 | item_id) + (1 | frame_paraphrase_id)`
- `risky ~ framing * constraint + log(ev_ratio) + domain + (1 | item_id) + (1 | frame_paraphrase_id)`
  (see open decision O2 in `DEVIATIONS.md`)

The paraphrase intercept is dropped, with a note, if the model does not converge or is
singular. Each contrast is reported as an odds ratio with 95% CI and as a percentage-point
difference with an item-bootstrap CI, plus an equivalence test at ±3 points. Null results are
reported as prominently as other results.

## Data handling

Non-answers (refused, hedged, truncated, unparseable) count as incorrect; a sensitivity
analysis drops them. Permanently failed API calls are excluded. Pilot data is never pooled
with main-run data. The Opus preview is descriptive: estimates and intervals, no tests.

## Sample

200 items per task × 12 cells. Power for a 4-point H1 effect: **to be filled in from the
pilot simulation**. If it is below 80%, the detectable effect size is reported; the budget cap
takes priority over sample size.

## Exploratory

Everything in `analysis/exploratory.R`, labelled as exploratory.
