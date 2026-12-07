# Preregistration (frozen at tag `v1-frozen`, 2026-12-07; not yet posted on OSF)

Committed with the item hashes (`data/items/v1/HASHES.txt`) and analysis scripts before the
main run.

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
- `risky ~ framing * constraint + advantage * domain + (1 | item_id) + (1 | frame_paraphrase_id)`

`advantage` = (EV gamble − EV sure) / |EV sure|, so positive means the gamble is better; its
levels are −0.20, −0.10, 0, +0.10 and +0.25. `domain` is coded −0.5 (gain) and +0.5 (loss).
No T4 item has a dominated option: the gamble probability is at most 60% and the gamble amount
is at least 25% larger than the sure amount.

The paraphrase intercept is dropped, with a note, if the model does not converge or is
singular. Each contrast is reported as an odds ratio with 95% CI and as a percentage-point
difference with an item-bootstrap CI, plus an equivalence test at ±3 points. Null results are
reported as prominently as other results.

## Constraint conditions

C0: output limit 4,096 tokens, default effort. C1: "Keep your working brief: use at most N words
before the two final lines.", lowest effort, and a hard output cap of twice the 25th percentile
of pilot C0 output length for that task (N = 0.3 × that percentile; values in
`config/experiment.yaml`). The model largely ignores the word limit in piloting, so C1 acts
mainly through the cap: cut-off replies count as incorrect, and the sensitivity analysis shows
the result without them. C2: ten distractor statements, limits as in C0.

## Data handling

Non-answers (refused, hedged, truncated, unparseable) count as incorrect; a sensitivity
analysis drops them. Permanently failed API calls are excluded. Pilot data is never pooled
with main-run data. Phase 1 runs Claude Haiku 5.5 only; the Opus preview was dropped
(`DEVIATIONS.md` C4).

## Sample

400 items per task × 12 cells (19,200 calls). Power for a 4-point H1 effect (round 3 pilot simulation, 500 runs): 65%; 80% power is reached
at a 5-point effect. The budget cap takes priority over sample size, so N stays at 400 and
this detectable effect is reported with the results.

## Exploratory (outside the five primary tests)

T4 model terms:

- `domain`: the reflection pattern. At equal expected value (advantage 0), does the model
  gamble more on losses?
- `advantage`: average sensitivity to expected value across the two domains.
- `advantage × domain`: does that sensitivity differ between gains and losses? This is **not**
  the reflection effect.

Further T4 analyses:

- `framing × domain`: does stress affect gains and losses differently?
- `framing × advantage`: does stress make choices less sensitive to expected value?
- H5 separately for gains and losses, since opposite effects could cancel when pooled.
- Choice rates by probability level, since prospect theory predicts that the pattern can
  reverse for unlikely outcomes.

Domain comparisons are between items, not paired, so they are less precise than framing
comparisons. Probability is tied to difficulty, and some probability groups are small.

Everything else in `analysis/exploratory.R` is also exploratory.
