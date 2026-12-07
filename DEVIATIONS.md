# Deviations and implementation decisions

After the `v1-frozen` tag, every change to the design, hypotheses or analysis is logged here
with its date and reason. The entries below were made **before** the freeze.

## Change log

### C1. T4 redesign (2026-12-01, before the freeze, approved by the study owner)

No paid calls had been made, so no data was affected. The spec was updated to match.

**Problems found**

- `log(ev_ratio)` meant opposite things in the two domains: for losses, a gamble/sure ratio
  above 1 makes the gamble worse.
- A generator bug allowed dominated items, where one option is never worse. This happened when
  the probability was at least as high as the ratio. 3 of the 200 main items were affected
  (none of the 30 pilot items), and no test checked for it.

**Changes**

- The factor is now the signed gamble advantage,
  (EV gamble − EV sure) / |EV sure|: −0.20, −0.10, 0, +0.10, +0.25 in both domains. Gain
  ratios are unchanged (0.8 to 1.25); loss ratios are now 1.2, 1.1, 1.0, 0.9 and 0.75.
- The gamble probability is at most 60%, so the gamble amount is at least 25% larger than the
  sure amount. Probabilities by difficulty: 1: 50; 2: 25 or 60 (was 75); 3: 20, 30, 40 or 60
  (30 replaces 80).
- `tests/test_t4_dominance.py` checks this from the rendered text of every main and pilot item,
  with and without distractors, for both scenario types, and for 2,000 generated seeds. It
  failed on the old items and passes on the new ones.
- H5 model: `risky ~ framing * constraint + advantage * domain`, with domain coded −0.5 (gain)
  and +0.5 (loss). `domain` tests the reflection pattern at advantage 0, `advantage` is the
  average slope, and `advantage × domain` is the difference between slopes.
- Added exploratory analyses: framing × domain, framing × advantage (replaces
  framing × log(ev_ratio)), H5 by domain, and rates by probability level. These and the domain
  and advantage terms are exploratory, outside the five primary tests.
- The H4 formula no longer includes `model`, following the updated spec. H4 is still deferred.
- All T4 items were regenerated and re-hashed. T1–T3 files are byte-for-byte unchanged.

**SHA-256 of the T4 item files** (per-item hashes are in each `HASHES.txt`)

| File | Before | After |
| --- | --- | --- |
| `data/items/v1/T4.jsonl` | `b974e957f0cf…c55c45` | `d045d324b9ff…777ace` |
| `data/items/pilot/T4.jsonl` | `290e59846559…dc24dc` | `4de76f5c30ca…87ffa4` |

**Limits on interpretation:** probability levels have unequal and small numbers of items (12 to
67 of the 200 main items), and probability is tied to difficulty. Each item is either a gain or
a loss, so domain comparisons are between items. Gain and loss wording also differs ("profit"
and "cost").

### C2. Changes after pilot round 1 (2026-12-01, before the freeze, approved by the study owner)

The spec has **not** been updated for these changes; where they differ, this log applies.

**a. Output limit for C0 and C2.** The 88 C0/C2 calls cut off in round 1 (all T3) were resent
with a 4,096 limit (`results/raw/probe/`, US$0.0359). All finished; the longest used 2,748
tokens. The limit is now **3,072** (about 12% above that), replacing 1,024.

**b. Harder T1 and T2.** A sweep in the F0 × C0 cell used 10 items per level
(`results/raw/sweep/`, US$0.0403). Target accuracy: 65–80%.

| Level | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| T1 correct of 10 | 10 | 10 | 8 | 7 | 6 | – | – | – |
| T2 correct of 10 | 10 | 10 | 10 | 10 | 8 | 6 | 7 | 5 |

- Chosen: item difficulty 1–3 uses **T1 levels 3–5** and **T2 levels 5–7** (70% on each task in
  the sweep, from 30 items per task, so the true figure is uncertain).
- T2 levels 6–8 were added after the approved five left accuracy too high.
- T1 levels 3–5: 13, 18 and 26 operations (spec: 3–6), with larger operands. Exact division was
  replaced by "divide and drop any remainder". Levels are in `src/generators/t1_arith.py`.
- T2 levels 5–7: 15 × 20, 15 × 20 and 20 × 20 tables (spec: 4–6 options, 4–8 attributes),
  scores 1–100, integer weights. The winner's relative margin is 0.1–0.5% at level 5 and
  0.01–0.1% at levels 6 and 7 (spec: at least 5%). Totals are exact integers, so the answer is
  still unique.
- All main T1 and T2 items were regenerated and re-hashed. Main T3 and T4 are unchanged.
- Round 1 pilot items and logs are kept as an archive (`data/items/pilot/`). The second pilot
  uses new items (`data/items/pilot2/`).

**c. New C1.** C1 now adds "Give only the two final answer lines, with no working or
explanation.", keeps the lowest effort setting, and sets `max_tokens` to **40** as a safety net
(the longest formatted answer lines counted 28 tokens on Haiku). It replaces the cap at the
25th percentile of C0 output length and "respond in at most N words", so there is no
calibration step. **Compliance** means a reply that finished and consists only of the ANSWER and
CONFIDENCE lines, ignoring Markdown emphasis and blank lines. It is reported for every cell.
C1 now tests answering without visible working, not answering within a shorter length.

**d. New pilot gate.** Fewer than 2% of replies cut off in every task × constraint cell and
every framing × constraint cell. For framings, only the number of failing cells is reported.

**e. Batches.** Each batch is the largest run of pending calls, in the seeded order, whose worst
case fits the remaining budget. A run can therefore use several batches, and stops partway if
no further call fits. Because the order is random, each batch is a random mix of cells.

### C3. Budget raised to US$9 (2026-12-07, before the freeze, set by the study owner)

`budget_usd` is now 9.00 (was 7.00) and `stop_at_usd` 8.50 (was 6.50). Spent before the
change: US$0.4857.

### C4. Opus preview dropped (2026-12-07, before the freeze, decided by the study owner)

Resolves O1. Phase 1 runs Claude Haiku 5.5 only. Claude Opus 5.5 cannot turn thinking off,
and its projected cost (US$7.26 for 20 items per task, before thinking tokens) does not fit the
budget. The preview code stays; `config/models.yaml` blocks the model. The exploratory
model-size comparison is not possible in phase 1.

### C5. Changes after pilot round 2 (2026-12-07, before the freeze, delegated by the study owner)

The study owner asked for the pilot problems to be fixed without choosing between options;
these choices were made under that delegation. The spec has not been updated; where they
differ, this log applies. Probe data is in `results/raw/probe_c1/` and `results/raw/sweep/`
(US$0.0549 and about US$0.02) and is never pooled with other runs.

**a. C1 probe.** Three C1 designs, F1 framing, the 120 pilot-2 items each (Haiku):

| Design | T1 correct | T2 correct | T3 correct | Cut off (T1/T2/T3/T4) |
| --- | --- | --- | --- | --- |
| Answer lines only, reworded so the suffix asks for nothing else; cap 40 | 0/30 | 3/30 | 10/30 | 29/14/7/5 |
| Brief working, words = 0.6 × q25; cap 2 × q25 | 18/30 | 16/30 | 18/30 | 5/0/12/0 |
| Brief working, words = 0.3 × q25; cap 2 × q25 | 19/30 | 18/30 | 20/30 | 1/0/9/0 |

q25 = 25th percentile of C0 output tokens. For comparison, pilot-2 C0 accuracy was 78%, 77%
and 94%. Rewording did not stop answer-only replies from showing working, and T1 stayed at the
floor. Haiku largely ignores word limits: brief-working replies were about as long as C0
replies.

**b. New C1.** "Keep your working brief: use at most {words} words before the two final
lines.", lowest effort, `max_tokens` = 2 × q25, words = 0.3 × q25 (rounded to 10); values per
task are in `config/experiment.yaml`. This replaces C2c. Because the model does not follow the
word limit, **C1 works mainly through the hard cap**: the longest replies are cut off and,
as the spec's primary analysis already requires, scored incorrect. The sensitivity analysis
that drops non-answers shows the effect without cut-offs.

**c. Truncation gate** (C2d) now applies to C0 and C2 only. C1 cut-offs are part of the
manipulation and are reported, not gated.

**d. Output limit for C0 and C2** is **4,096** (the spec value), replacing 3,072 (C2a). The
longest T3 level-6 sweep reply used 3,209 tokens, and 9/120 T2 C2 replies were cut off at
3,072 in pilot 2.

**e. Harder T3.** Pilot 2 had T3 at 113/120 at C0 (40/40 at difficulties 1 and 2). Levels 4–6
were added (level 4: 5 houses × 4 categories with fewer direct clues; 5: 6 × 4; 6: 6 × 4
with fewer direct clues). Sweep, F0 × C0, 10 items per level: level 3 9/10, 4 10/10,
5 9/10, 6 6/10. Item difficulty 1–3 now uses **levels 3, 5 and 6** (24/30 = 80% in the
sweep; imprecise). Main and pilot T3 items were regenerated.

**f. 400 items per task** (was 200). Pilot 2 gave 49% power for a 4-point H1 effect at 200
and about 81% at 400 (simplified simulation). Seeds 0–199 are unchanged for T1, T2 and T4.

**g. T4 redraw.** At 400 items, seed 204 gave the same text as seed 124. When a T4 text
repeats an earlier seed, the generator now redraws amounts and scenario from a separate random
stream (`meta.redraw`). One main item (T4-000204) was redrawn; no other item changed.

**h. Pilot round 3** uses new items (`data/items/pilot3/`, seeds from 210000). Pilot 2 is
now an archive checked against its hashes.

## Changes after the freeze

### C6. Manipulation-check rating parser (2026-12-07, after the freeze, before any main-run data was seen)

The parser accepted only a reply that was the rating alone. 22 of 200 replies gave the rating
on the first line followed by answer lines (`6\n\nANSWER: A...`), mostly under F3, and were
dropped; several were low ratings, so dropping them biased the F3 mean upward. The first line
is now also accepted. Before: F0 2.20 (44/50), F1 2.18, F2 3.98, F3 4.50 (34/50). After:
F0 2.18 (50/50), F1 2.18 (50/50), F2 3.98 (50/50), F3 4.29 (49/50; one reply cut off). The
manipulation check is exploratory; no primary analysis changed.

## Pilot round 3 (2026-12-07): ready to freeze

Haiku, 1,440 calls on new items, none failed, US$0.4065. Total spend before the main run,
including the manipulation check: US$0.9748. Figures are pooled over framings except the
F0 × C0 accuracy.

| Gate or target | Result |
| --- | --- |
| Parse success at least 98% | Passed: 99.9% (one reply sent to the refusal judge) |
| Under 2% cut off in every C0 and C2 condition | Passed: none cut off |
| T1, T2 accuracy at F0 × C0, target 65–80% | T1 83%, T2 70% (30 items each). Pooled at C0: T1 73%, T2 63%, T3 67% |
| C1 effect (pooled framings) | T1 57% (9% cut off), T2 55%, T3 73%, no T2–T4 cut-offs |
| Power for a 4-point H1 effect, 400 items per task | **65%** (target 80%); 80% from 5 points |
| Projected total | US$6.38 against the US$9.00 cap |

- Power fell from the round 2 projection because accuracy is now mid-range on all three tasks,
  and between-item SD is 1.8 on the log-odds scale. 500 items per task would add only a few
  points of power and leave little room under the US$8.50 stop line, so N stays at 400 and
  the detectable effect (5 points at 80% power) is reported, as the spec requires.
- C1 is a weak manipulation on T3: its cap (2,380 tokens) cut off no reply.
- Manipulation check (50 prompts per level, 1–7): see C6 for the corrected figures.

## Pilot round 2 (2026-12-01 to 12-02): not ready to freeze

Haiku, 1,440 calls on new items, none failed, US$0.2722. Total spend so far: US$0.4857.
Figures are pooled over framings except the requested F0 × C0 accuracy.

| Gate or target | Result |
| --- | --- |
| Parse success at least 98% | Passed: 100% of replies that finished normally |
| Under 2% cut off in every condition | **Failed:** C1 on all tasks (T1 119/120, T2 72/120, T3 64/120, T4 67/120) and T2 C2 (9/120). T2 C0 was 1/120; 6 framing × constraint cells were over |
| C1 compliance (no gate set) | T1 1/120, T2 48/120, T3 56/120, T4 53/120 |
| T1, T2 accuracy at F0 × C0, target 65–80% | T1 83%, T2 80%, 30 items each (imprecise). Pooled over framings at C0: 78%, 77% |
| Power for a 4-point H1 effect, 200 items per task | **49%** (target 80%); 80% power only from about 6 points |

- Every C1 reply that did not comply showed working and hit the 40-token limit. A likely cause,
  **not yet tested**: the instruction is followed by "End your response with exactly two lines",
  which suggests that other text comes first.
- Compliant C1 replies were much less accurate (T1 0/1, T2 10/48, T3 23/56). These replies are
  self-selected, so this is not an estimate of the C1 effect. It does warn of a floor on T1.
- T3 is still near the ceiling: 113/120 at C0, with 40/40 at both difficulties 1 and 2.
- Extra simulations (500 each, same simplified model): about 71% power at 300 items per task,
  81% at 400, 88% at 500 and 93% at 600.
- The projected cost of the Opus preview (US$7.26, not counting extra thinking) no longer fits.

No further design change has been made.

## Pilot round 1 (2026-12-01): not ready to freeze

Haiku, 1,440 calls, none failed, US$0.1373. Figures are pooled over framings; framings were
not compared.

| Gate | Result |
| --- | --- |
| Parse success at least 98% | Passed: 100% of replies that finished normally |
| C1 caps calibrated | Computed, but not usable as designed (below) |
| Power simulation | **No valid estimate** |

- **Ceiling:** at C0, T1 and T2 were 120/120. Across all cells, 744 of 746 T1–T3 replies that
  finished were correct, so accuracy mostly records whether a reply was cut off.
- **C0 is not unconstrained for T3:** 44 of 120 C0 replies hit the 1,024-token limit (14 of 80
  C0 and C2 replies at difficulty 2, and 74 of 80 at difficulty 3).
- **C1 cuts replies off:** T1 61/120, T2 88/120, T3 95/120, T4 45/120. A cap at the 25th
  percentile is below most normal reply lengths, and the word limit was often not followed.
- **Power:** the script first reported 100% power for a 4-point effect. This was an artefact:
  with T1 and T2 at 100% the baseline model does not have finite estimates. The script now
  stops in this case.

No design change has been made yet.

## Open decisions (resolve before the freeze)

### O1. Claude Opus 5.5 cannot turn thinking off (found 2026-12-01; resolved by C4: dropped)

The spec lists the Opus preview with thinking "Off". The API rejects
`thinking: {type: "disabled"}` for `claude-opus-5-5` with a 400 at every effort level
([docs](https://platform.claude.com/docs/en/build-with-claude/thinking)). Options:

1. Run it with its always-on adaptive thinking: effort `medium` in C0 and C2, `low` in C1.
   Thinking tokens are billed as output and count against the C1 cap, so cost could exceed
   the US$3.85 estimate. The budget guard still applies. The preview then differs from Haiku
   in thinking as well as model size.
2. Use a different preview model that can run without thinking, and re-estimate its cost.
3. Drop the preview.

**Added 2026-12-01:** thinking tokens count toward `max_tokens`. With the 40-token C1 cap (C2c),
Opus replies in C1 would likely be cut off before any answer, so option 1 now also needs its own
C1 cap or no C1 cells. The cost estimate also predates the longer T1 and T2 items and replies.

Until this is decided, `config/models.yaml` marks Opus as `blocked` and the runner will not
call it.

## Implementation decisions

| # | Decision | Reason |
| --- | --- | --- |
| D1 | C0 and C2 use `max_tokens` 3,072 (1,024 in round 1; see C2a), not 4,096. | Bounds the worst-case cost without cutting off normal replies. |
| D2 | No temperature is sent; the provider default is logged. | Both models reject non-default sampling parameters. With the 3× re-runs dropped, sampling noise cannot be estimated separately; each cell is one sample. |
| D3 | Haiku: thinking disabled; effort `medium` (its default) in C0 and C2, `low` in C1. | "Default" and "lowest" reasoning settings. |
| D4 | Replaced by C2c (round 1 used a word limit and a 25th-percentile cap). | See C2c. |
| D5 | H3 is one test: the F3−F1 effect averaged over C1 and C2, minus that effect at C0. | Gives the 5 primary tests in the spec. |
| D6 | T4 non-answers are left out of all T4 analyses. | A non-answer is not a choice. |
| D7 | Parse success = readable answers among replies that finished normally. Truncated and refused replies are reported separately. | Truncation in C1 is an outcome, not a parser fault. |
| D8 | Each item has one paraphrase index, used at every framing level and balanced within task and difficulty. | Keeps paraphrase fixed in within-item contrasts. |
| D9 | `latency_ms` is null. Rate limiting and backoff come from the Batches API and the SDK (5 retries); failed batch entries are resubmitted up to 5 times. | Batch results have no per-call latency. |
| D10 | The call list is shuffled per model with a logged seed. The processing order inside a batch is the provider's. | Batch API. |
| D11 | Power simulation uses only the F1 and F3 cells at C0 and does not simulate paraphrase variance. | Those cells carry H1; simpler and faster. |
| D12 | TOST uses the 90% item-bootstrap interval against ±3 points. | Matches the item-resampling interval. |
| D13 | Scored fields are written to `results/scored/`; raw logs are never edited. | Raw output stays as received. |
| D14 | The T4 model keeps the frame-paraphrase intercept, with the same fallback as the accuracy model. Each added exploratory interaction reuses the random effects of the base model. | The spec adds the paraphrase intercept when it converges; likelihood-ratio tests need matching random effects. |
| D15 | H5-by-domain models are `risky ~ framing * constraint + advantage`, fitted to each domain separately. Exploratory p-values are not corrected. | Domain is constant within each subset. |

## Not yet built

- OpenAI, Google and local clients (deferred providers). The spec asks that they can be added
  by config alone; today each also needs a client class.
- The exploratory mediation analysis, which needs thinking-enabled data from a later phase.
