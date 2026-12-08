# Results: phase 1 (Claude Haiku 5.5)

Main run on 2026-12-07 and 12-08: 400 items per task × 12 cells = 19,200 calls, none failed;
7 replies went to the refusal judge (none refused). Total spend for the whole of phase 1:
US$6.44 of the US$9.00 cap. The design was frozen at `v1-frozen` before the main run; changes
are in `DEVIATIONS.md`. Tables are in `results/analysis/tables/`.

## Confirmatory tests (Holm-corrected across five)

| Test | Contrast | Effect (pp, 95% CI) | Odds ratio | p (Holm) | Within ±3 pp? |
| --- | --- | --- | --- | --- | --- |
| H1 framing | F3 − F1 at C0, T1–T3 | +0.9 (−2.0, +3.8) | 1.07 | 1.00 | No (90% CI −1.5 to +3.3) |
| H2a budget | C1 − C0 at F1, T1–T3 | **−10.1 (−13.2, −7.0)** | 0.49 | **< 0.001** | — |
| H2b overload | C2 − C0 at F1, T1–T3 | +1.2 (−1.7, +3.9) | 1.09 | 1.00 | No |
| H3 interaction | framing effect under C1/C2 minus at C0 | −1.2 (−4.5, +2.2) | 0.91 | 1.00 | No |
| H5 risk | F3 − F1 at C0, gamble chosen (T4) | −2.0 (−3.8, −0.5) | 0.17 | 0.067 | No |

- **Stress framing did not change accuracy** (H1), and did not hurt more under constraints
  (H3). The intervals rule out large effects but not small ones: the equivalence test misses
  by a fraction of a point, so "no effect larger than about 4 points" is the honest summary.
  Power at 400 items was 65% for 4 points and 80% for 5.
- **The output budget lowered accuracy by about 10 points** (H2a). It stays at −8.5 points when
  cut-off replies are dropped, so it is not only truncation. C1 also uses the lowest effort
  setting, so budget and effort are not separated.
- **Distractors had no effect** (H2b).
- **Risk (H5) is not significant after correction.** Haiku chose the gamble in about 40% of
  T4 items in every cell; under F3 at C0, 38.3% vs 40.3% (about 8 of 400 items switched).
  The large odds ratio reflects choices that are nearly fixed per item, and the risk model did
  not converge cleanly, so this estimate should not be leaned on.
- The sensitivity analysis that drops non-answers gives the same conclusions.

## Exploratory (not preregistered; uncorrected)

- **Manipulation check:** Haiku rates the prompts as increasingly urgent (1–7): F0 2.2,
  F1 2.2, F2 4.0, F3 4.3. The stress wording is noticed; it does not change accuracy.
- **Stress shortens replies without costing accuracy.** At C0, F3 replies were shorter than
  F1 replies on the same items (change in mean output tokens): T1 −6%, T3 −11%, T4 −31%
  (paired Wilcoxon, all p < 0.001); T2 unchanged. Pooled accuracy at the same cells did not
  move (H1).
- **Filler text may hurt slightly.** The length control (F1) scored below the bare prompt (F0):
  −2.8 pp pooled at C0 (p = 0.07), −6.0 pp on T1 (p = 0.006), and −5.3 pp under C1
  (p = 0.001); not under C2. These are unplanned paired tests, among several run, and need
  replication. They do support using a length-matched control rather than F0 for H1.
- Calibration (Brier/ECE) was similar across framings, slightly worse for F1 and F3.
- No refusals in any cell; F3 did not trigger safety behaviour.

## Limits

One model, one provider, temperature not settable (one sample per cell). C1 mixes a token
budget with low effort, and Haiku ignores word limits, so C1 works mainly through its cap.
The Opus preview was dropped, so nothing here speaks to model size. The preregistration has
not been posted on OSF.
