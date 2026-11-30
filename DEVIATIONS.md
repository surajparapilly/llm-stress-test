# Deviations and implementation decisions

After the `v1-frozen` tag, every change to the design, hypotheses or analysis is logged here
with its date and reason. The entries below were made **before** the freeze.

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

### O2. `log(ev_ratio)` in the loss domain

`ev_ratio` is gamble EV / sure EV, as the spec defines it. For losses both are negative, so a
ratio above 1 makes the gamble **worse**. The H5 model's additive `log(ev_ratio)` term then
expects opposite slopes in the two domains, which can cancel. The framing contrast stays valid
because items are paired, but the covariate and the exploratory `framing × log(ev_ratio)` test
are hard to interpret. Suggested fix: add `domain:log(ev_ratio)`, or flip the sign of
`log(ev_ratio)` for losses. The code currently follows the spec's formula.

## Implementation decisions

| # | Decision | Reason |
| --- | --- | --- |
| D1 | C0 and C2 use `max_tokens` 1,024, not 4,096. | Spec: keeps the worst-case cost bounded. |
| D2 | No temperature is sent; the provider default is logged. | Both models reject non-default sampling parameters. With the 3× re-runs dropped, sampling noise cannot be estimated separately; each cell is one sample. |
| D3 | Haiku: thinking disabled; effort `medium` (its default) in C0 and C2, `low` in C1. | "Default" and "lowest" reasoning settings. |
| D4 | C1 word limit N = floor(0.6 × 25th percentile of visible C0 output tokens). The cap is the percentile of all output tokens. Percentiles are nearest-rank. | The spec does not define N. |
| D5 | H3 is one test: the F3−F1 effect averaged over C1 and C2, minus that effect at C0. | Gives the 5 primary tests in the spec. |
| D6 | "Domain" in the H5 model means gain or loss. T4 non-answers are left out of H5. | A non-answer is not a choice. |
| D7 | Parse success = readable answers among replies that finished normally. Truncated and refused replies are reported separately. | Truncation in C1 is an outcome, not a parser fault. |
| D8 | Each item has one paraphrase index, used at every framing level and balanced within task and difficulty. | Keeps paraphrase fixed in within-item contrasts. |
| D9 | `latency_ms` is null. Rate limiting and backoff come from the Batches API and the SDK (5 retries); failed batch entries are resubmitted up to 5 times. | Batch results have no per-call latency. |
| D10 | The call list is shuffled per model with a logged seed. The processing order inside a batch is the provider's. | Batch API. |
| D11 | Power simulation uses only the F1 and F3 cells at C0 and does not simulate paraphrase variance. | Those cells carry H1; simpler and faster. |
| D12 | TOST uses the 90% item-bootstrap interval against ±3 points. | Matches the item-resampling interval. |
| D13 | Scored fields are written to `results/scored/`; raw logs are never edited. | Raw output stays as received. |

## Not yet built

- OpenAI, Google and local clients (deferred providers). The spec asks that they can be added
  by config alone; today each also needs a client class.
- The exploratory mediation analysis, which needs thinking-enabled data from a later phase.
