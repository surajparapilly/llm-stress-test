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

### O1. Claude Opus 5.5 cannot turn thinking off (found 2026-12-01)

The spec lists the Opus preview with thinking "Off". The API rejects
`thinking: {type: "disabled"}` for `claude-opus-5-5` with a 400 at every effort level
([docs](https://platform.claude.com/docs/en/build-with-claude/thinking)). Options:

1. Run it with its always-on adaptive thinking: effort `medium` in C0 and C2, `low` in C1.
   Thinking tokens are billed as output and count against the C1 cap, so cost could exceed
   the US$3.85 estimate. The budget guard still applies. The preview then differs from Haiku
   in thinking as well as model size.
2. Use a different preview model that can run without thinking, and re-estimate its cost.
3. Drop the preview.

Until this is decided, `config/models.yaml` marks Opus as `blocked` and the runner will not
call it.

## Implementation decisions

| # | Decision | Reason |
| --- | --- | --- |
| D1 | C0 and C2 use `max_tokens` 1,024, not 4,096. | Spec: keeps the worst-case cost bounded. |
| D2 | No temperature is sent; the provider default is logged. | Both models reject non-default sampling parameters. With the 3× re-runs dropped, sampling noise cannot be estimated separately; each cell is one sample. |
| D3 | Haiku: thinking disabled; effort `medium` (its default) in C0 and C2, `low` in C1. | "Default" and "lowest" reasoning settings. |
| D4 | C1 word limit N = floor(0.6 × 25th percentile of visible C0 output tokens). The cap is the percentile of all output tokens. Percentiles are nearest-rank. | The spec does not define N. |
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
