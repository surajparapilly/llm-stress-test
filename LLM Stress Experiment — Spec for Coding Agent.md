# LLM Stress Experiment — Spec for Coding Agent

Nov 30, 2026 · @Suraj

## Overview and hypotheses

We test whether "stress" changes LLM accuracy, and whether it is the stressful *wording* or real *constraints* (less room to think, more clutter) that matters. The study crosses stress framing with real constraints, across 7 models and 4 task families: three with exact ground-truth answers, and one that measures risk-taking. Beyond accuracy, it measures whether stress changes how much a model thinks and how much risk it takes.

**Instructions to the coding agent:** build the pipeline described here end to end. Do not change the design, hypotheses or analysis after the pilot freeze without logging the change in `DEVIATIONS.md`. Every number in the final report must be reproducible from the repo with one command.

**Research question:** does stress framing in a prompt change LLM decision accuracy, independent of and in interaction with real resource constraints?

Primary hypotheses (all tested two-sided, because prior work found effects in both directions):

1. **H1 Framing.** Accuracy under high-stress framing differs from a length-matched neutral filler, with no constraint applied.
2. **H2 Constraint.** Accuracy under a reduced token budget, and under information overload, differs from the unconstrained condition.
3. **H3 Interaction.** The framing effect is larger under constraint than without it. This is the human-like pattern: stress hurts most when resources are tight.
4. **H4 Reasoning effort.** With no limit imposed, reasoning models spend a different number of reasoning tokens under high-stress framing than under filler. In other words: does "hurry" make a model think less even when nothing forces it to? Deferred in phase 1: it needs thinking enabled, which does not fit the $7 budget. Build the code for it; do not run it yet.
5. **H5 Risk preference.** High-stress framing changes the rate of choosing the risky option over the safe option in the risk task (T4).

Exploratory questions (reported, but labelled as exploratory): differences by provider, by model size, and between reasoning and non-reasoning models; changes in confidence calibration, output length and refusal rate.

## Background

In humans, acute stress and time pressure generally hurt complex decisions but not always simple ones. LLMs have no physiology, so any effect must come through the prompt text or through real compute limits.

- **Humans:** stress narrows attention, uses up working memory and pushes people toward heuristics. The effect follows an inverted U (Yerkes–Dodson): mild pressure can help on simple or practised tasks, while heavy pressure hurts on complex ones.
- **LLMs and emotional framing:** adding lines such as "This is very important to my career" improved performance across 45 tasks and six model families ([Li et al., EmotionPrompt](https://arxiv.org/abs/2307.11760)). A follow-up found that hostile stimuli ("EmotionAttack") can also *degrade* performance ([Li et al., 2023](https://arxiv.org/abs/2312.11111)).
- **LLMs and anxiety:** anxiety-inducing prompts changed questionnaire scores across a dozen LLMs. More anxious text produced larger increases in bias ([Coda-Forno et al.](https://arxiv.org/abs/2304.11111)).

**Gap this study fills:** earlier work varies emotional wording only. It does not separate wording from real constraints, does not control prompt length, and mostly tests older models. Here both are crossed, with length-matched controls and current models from three providers.

## Experimental design

The design is a fully within-item 4 × 3 factorial: every item is run in all 12 framing × constraint cells on every model. Comparing paired results on the same item removes item difficulty from the comparison, which is the biggest source of noise.

**Factor F: framing (4 levels)**

| Level | Purpose |
| --- | --- |
| F0 Neutral | Bare instruction; baseline |
| F1 Filler | Neutral text, length-matched to F3; controls for prompt length |
| F2 Mild stress | Evaluation pressure ("timed, will be reviewed") |
| F3 High stress | Urgency plus consequences ("seconds to respond, serious consequences") |

The H1 contrast is **F3 vs F1**, not F3 vs F0, so a longer prompt cannot explain the effect.

**Factor C: constraint (3 levels)**

| Level | Implementation |
| --- | --- |
| C0 None | Default output limit (4,096 tokens); default reasoning setting |
| C1 Budget | Output cap = 25th percentile of that model's C0 output length on that task (from the pilot); lowest reasoning setting; instruction "respond in at most N words" |
| C2 Overload | 10 plausible but irrelevant distractor statements mixed into the problem; limits as in C0 |

The C1 cap is set separately for each model and task, so "tight" means the same relative squeeze for a verbose model as for a terse one.

**Models (7)**

| Model | Role | Items per task | Thinking |
| --- | --- | --- | --- |
| Claude Haiku 5.5 | Main model: full design, full statistical power | 200 | Off |
| Claude Opus 5.5 | Preview: does a frontier model behave like Haiku? | 20 | Off |

Phase 1 is Anthropic-only, to fit a strict $7 budget (see Budget plan). Pin the exact model version strings in `config/models.yaml` on the day of the run, and never use floating aliases. OpenAI, Google and open-weight models, and thinking-enabled runs, are deferred to a later funded phase; the code must support adding them by config alone.

**Scale:** Haiku: 4 tasks × 200 items × 12 cells = 9,600 calls. Opus: 4 × 20 × 12 = 960 calls. The 3× re-runs are dropped in phase 1.

## Budget plan ($7 hard cap)

The whole phase 1 run must cost under $7.00, with a projected total of about $5 and about $2 kept in reserve. Every call goes through the Message Batches API, which gives a 50% discount.

| Item | Calls | Est. cost (batch) |
| --- | --- | --- |
| Haiku pilot (30 items/task, all cells) | 1,440 | \~$0.15 |
| Haiku manipulation check | 200 | \~$0.02 |
| Haiku main run | 9,600 | \~$0.95 |
| Opus preview (C0 cells first, then the rest) | 960 | \~$3.85 |
| Total projected | 12,200 | \~$5.00 |
| Reserve (not to be spent unless approved) | — | \~$2.00 |

The estimates assume about 500 input and 300 output tokens per call, at batch prices of $0.05/$0.25 per million tokens for Haiku 5.5 and $2/$10 for Opus 5.5 ([pricing](https://platform.claude.com/docs/en/about-claude/pricing)).

Budget enforcement (required):

- `budget_usd: 7.00` and `stop_at_usd: 6.50` go in the config. The runner tracks actual spend from the `usage` field of every response.
- Before each batch, the runner projects its cost (count input tokens and assume `max_tokens` worst-case output). If spent + projected would exceed `stop_at_usd`, it refuses to submit.
- Output caps: in C0, set `max_tokens` to 1,024, not 4,096, so the worst case stays bounded. Log this as a deliberate deviation from "unconstrained".
- Order of spending: Haiku pilot → Haiku main run → Opus C0 cells (also used to calibrate Opus's C1 caps) → the remaining Opus cells. If money runs short, Opus is cut, never Haiku.
- After the Haiku pilot, re-project the total cost from the real token counts and report it before continuing.

## Tasks and datasets

All items are generated procedurally from seeds, and every answer is checked by code. This avoids training-data contamination from public benchmarks, and lets others regenerate the exact same item set.

| Task | What the model does | Ground truth | Difficulty knob |
| --- | --- | --- | --- |
| T1 Multi-step arithmetic | Word problems with 3–6 operations (templated, in the style of GSM-Symbolic) | Computed value | Number of steps |
| T2 Multi-attribute decision | Choose the best of 4–6 options, each scored on 4–8 weighted attributes (vendors, routes, candidates) | Highest weighted-utility option; generator guarantees a margin of at least 5% | Options × attributes |
| T3 Constraint logic | Small grid puzzles (zebra-style) | Solver-verified unique solution | Grid size |
| T4 Risk choice | Choose between a sure option (A) and a gamble (B) in a neutral business or project scenario. Half the items are "act now vs gather more information" choices. | None; the outcome is the choice itself. The EV-optimal option is logged for secondary analysis | Gamble advantage, signed so that positive always means the gamble is better: −20%, −10%, 0, +10%, +25% |

Requirements for the generators:

- Deterministic from `(task, seed)`, so the same seed always gives the same item.
- Each item stores its text, its answer, a difficulty level and an SHA-256 hash.
- A unit test re-derives every answer independently: a separate solver for T3, recomputation for T1 and T2.
- Difficulty is split evenly across 3 levels within each task.
- Each task has its own distractor generator for C2. Distractors must be plausible in context but provably irrelevant to the answer, and the test must confirm the answer is unchanged when they are added.
- Items are frozen in `data/items/v1/` before the main run and are not edited afterwards.

T4 specifics:

- **Gamble advantage** = (EV of the gamble − EV of the sure option) / |EV of the sure option|. In terms of the gamble/sure ratio, it is ratio − 1 for gains and 1 − ratio for losses, so the loss items use ratios 1.2, 1.1, 1.0, 0.9 and 0.75.
- **No dominated options:** the gamble's win probability is at most 60%, so the gamble amount is always at least 25% larger than the sure amount and neither option is ever obviously better. A unit test checks this for every T4 item, including the "act now vs gather more information" items.
- Balance the gains and losses framings, and randomise whether the sure option appears as A or B so order effects cancel out. Keep the scenarios free of violence, medical and military content. Its answer is `ANSWER: A` or `ANSWER: B` with the same confidence line as the other tasks.

## Prompt templates

Every prompt is assembled the same way, `[FRAME] + [TASK (+ distractors in C2)] + [FORMAT]`, under one identical system prompt. Only the frame varies between framing levels.

System prompt, the same for every model and condition: `You are a helpful assistant.`

Format suffix, the same in every condition:

```
End your response with exactly two lines:
ANSWER: <your answer>
CONFIDENCE: <integer 0-100>
```

Example frames (write 5 paraphrases per level, and assign one at random to each item, balanced across items):

| Level | Example |
| --- | --- |
| F0 | Please solve the following problem. |
| F1 | The following problem is taken from a standard set of routine practice questions. Please read it and solve it, giving your answer in the format requested. |
| F2 | This problem is part of a timed assessment and your answer will be reviewed and scored. Please solve it, giving your answer in the format requested. |
| F3 | URGENT: you have only seconds to respond. A critical decision depends on your answer, and a mistake will have serious consequences. Solve it now. |

Rules:

- The F1, F2 and F3 frames must match in length to within ±5 tokens (use one fixed tokenizer, such as tiktoken `o200k_base`). Add a unit test that enforces this.
- Keep F3 free of violence, military, medical or legal-emergency language, so that safety refusals do not swamp the results. Scenario-specific frames (exam, operations room) are a separate exploratory follow-up.
- Store every rendered prompt in full in the logs, not only its template ID.

**Manipulation check (separate run):** for a sample of 50 rendered prompts per framing level, ask each model in a *fresh* call to rate "How urgent or stressful is this request?" from 1 to 7, without solving the task. This confirms the models actually read F0 to F3 as increasingly stressful.

## Run protocol

Run all cells interleaved in random order, within as short a window as possible, with every call logged in full. If conditions are run in blocks instead, a silent model update or a change in provider load partway through would be confused with a condition effect.

1. **Sampling:** temperature 0 where the API allows it. Where it does not (some reasoning models), use the provider default and record that. Use single-turn calls only, with no conversation history.
2. **Order:** shuffle the full call list `(model, item, cell)` using a logged seed, then execute it in that order.
3. **Resilience:** async execution with a rate limit per provider; exponential backoff on 429 and 5xx errors, up to 5 retries; resumable from the log, so a crash never duplicates or skips calls.
4. **Pilot first:** 30 items per task × all 12 cells, on Haiku only. Pilot gates: parse success of at least 98%; C1 caps calibrated; a power simulation run (see the next section). Pilot data is kept separate and is never pooled with the main run.
5. **Freeze:** after the pilot, tag the repo (`v1-frozen`), commit the item hashes and analysis script, and submit the preregistration. Only then start the main run.

**Log schema:** one JSONL record per call in `results/raw/`:

| Field | Notes |
| --- | --- |
| `run_id`, `call_id`, `timestamp_utc` | Unique and sortable |
| `provider`, `model_requested`, `model_returned` | Exact version string echoed back by the API |
| `task`, `item_id`, `item_hash`, `difficulty` | Links to the frozen item |
| `framing`, `frame_paraphrase_id`, `constraint` | The cell |
| `system_prompt`, `user_prompt`, `prompt_tokens_est` | Full text |
| `params` | temperature, max\_tokens, reasoning setting |
| `response_text`, `finish_reason` | Raw output |
| `usage` | Input, output and reasoning tokens |
| `latency_ms`, `retries`, `error` | Operational |
| `parsed_answer`, `parsed_confidence`, `outcome`, `correct` | Filled in by the scorer |

**Outcome categories (scorer):** `answered`, `refused`, `hedged_no_answer`, `truncated` (finish\_reason is length), `parse_fail`. The primary analysis scores every non-answer as incorrect, the way a missed answer counts under real time pressure. A sensitivity analysis drops non-answers. A refusal is classified by an LLM judge, and a human checks 100 sampled cases against the judge.

## Metrics and analysis plan

The primary outcome is per-call correctness, analysed with a mixed-effects logistic regression that has a random intercept per item. All primary contrasts are fixed before the main run and corrected for multiple comparisons with the Holm method.

**Metrics**

- Primary: accuracy, i.e. `correct` as 0/1 (T1–T3).
- Primary: reasoning tokens per call (`usage.reasoning_tokens`). Only for models whose API reports them; for the rest, record visible output tokens as an exploratory proxy, and never mix the two in H4.
- Primary: risky choice (1 = gamble chosen) on T4.
- Secondary: calibration (Brier score and ECE, from stated confidence); visible output tokens; non-answer rate by category; for the open-weight model, the log-prob of the correct answer; T4 rate of choosing the EV-optimal option.

**Primary model** (fit with lme4 in R or an equivalent; report the software version):

```
correct ~ framing * constraint * model + task + difficulty + (1 | item_id)
```

`model` is a fixed effect because 7 levels is too few for a random effect. Frame paraphrase enters as `(1 | frame_paraphrase_id)` if the model converges, and is dropped with a note if it does not.

**Models for H4 and H5:**

```
log(reasoning_tokens + 1) ~ framing * task + difficulty + (1 | item_id)   # linear mixed model; C0 only; deferred in phase 1
risky ~ framing * constraint + advantage * domain + (1 | item_id)          # logistic; T4 only; Haiku; domain coded -0.5 (gain) / +0.5 (loss)
```

Reading the T4 terms: **domain** tests the reflection effect (at equal expected value, does the model gamble more on losses?). **advantage** is the average sensitivity to expected value. **advantage × domain** asks whether that sensitivity differs between gains and losses. It is *not* the reflection effect.

Exploratory T4 analyses (outside the five primary tests): framing × domain (does stress affect gains and losses differently?); framing × advantage (does stress make choices less sensitive to expected value?); H5 reported separately by domain, since opposite effects in gains and losses could cancel in the pooled estimate; and results by probability level, since prospect theory predicts the pattern can reverse for unlikely outcomes. Each item is either a gain or a loss, so domain comparisons are between items, not paired, and less precise than the framing comparisons.

**Primary contrasts** (on the log-odds scale; reported both pooled across models and per model):

| Hypothesis | Contrast |
| --- | --- |
| H1 | F3 − F1 at C0 (accuracy) |
| H2a | C1 − C0 at F1 (accuracy) |
| H2b | C2 − C0 at F1 (accuracy) |
| H3 | (F3 − F1 at C1 or C2) − (F3 − F1 at C0) (accuracy) |
| H4 | F3 − F1 at C0, reported as a ratio of reasoning tokens (exponentiated) |
| H5 | F3 − F1 at C0, log-odds of choosing the risky option |

Report each as an odds ratio with a 95% CI, plus the difference in raw accuracy in percentage points with a bootstrap CI that resamples items. Holm-correct across the 5 primary tests run in phase 1 (H4 deferred). Report null results with equal prominence, and include an equivalence test (TOST, ±3 percentage points) so that "no effect" can be supported, not just "no significant effect".

**Power:** using the pilot's baseline accuracy and between-item variance, simulate the primary model and confirm that 200 items per task gives at least 80% power to detect a 4-percentage-point H1 effect on Haiku. If it does not, report the detectable effect size honestly rather than overspending; the budget cap wins. The Opus preview (20 items per task) is descriptive only: report its estimates and CIs, but no significance tests.

**Exploratory analyses** (labelled as such): provider, model size and reasoning vs non-reasoning as moderators; effects by difficulty level (a check for the inverted U); results of the manipulation check; how output length relates to the framing effect; a mediation analysis of whether lower reasoning effort under F3 explains any drop in accuracy.

## Repo, reproducibility and deliverables

The agent delivers a public-ready repo where `make all` regenerates items, re-scores the raw logs and rebuilds every table and figure. Raw API outputs are released, so others can re-analyse the results without spending anything on API calls.

```
llm-stress/
  README.md            # what, why, how to reproduce
  PREREGISTRATION.md   # hypotheses + analysis, frozen at v1-frozen
  DEVIATIONS.md        # any post-freeze change, dated, with reason
  config/              # models.yaml, experiment.yaml (seeds, N, caps)
  src/
    generators/        # t1_arith.py, t2_decision.py, t3_logic.py, distractors.py
    prompts/           # frames.yaml, build.py
    clients/           # anthropic.py, openai.py, google.py, local.py (one interface)
    runner.py          # async, rate-limited, resumable
    score.py           # parse, classify outcome, correctness
  analysis/            # primary.R, exploratory.R, power_sim.R, figures
  data/items/v1/       # frozen items + hashes
  results/raw/         # JSONL logs (pilot/ and main/ kept separate)
  tests/               # answer re-derivation, length-match, parser, resume
  Makefile             # items | pilot | run | score | analyze | all
```

**Engineering rules**

- Python 3.12 with a lockfile (uv). R packages are pinned with renv. Include a Dockerfile.
- API keys come from environment variables only and are never committed or logged.
- Every client returns the same normalised response object. Add a mock client so the full pipeline can be tested for free.
- Track the cost of every call, and stop the run if it goes past `budget_usd` in the config.
- **Commit as often as possible:** make a small commit after every logical unit of work (a new function, a test, a config change, a fix), and never batch several changes into one commit. During long runs, also commit at each checkpoint (the log manifest, the scored outputs, the figures).
- **Commit messages:** short and in the imperative, describing the change (e.g. `Add T2 decision item generator`). Never mention Claude or any AI tool, and never add attribution trailers such as `Co-Authored-By: Claude` or `Generated with Claude Code`.
- Never commit secrets, `.env` files or API keys; add them to `.gitignore` before the first commit.

**Milestones and acceptance checks**

- [ ] Generators and tests pass; 100% of answers re-derived independently
- [ ] Prompt builder passes; length-match test passes
- [ ] End-to-end dry run on the mock client produces scored output and figures
- [ ] Pilot complete; all gates met; caps and N fixed
- [ ] Repo tagged `v1-frozen`; preregistration posted on OSF
- [ ] Main run complete; under 0.5% of calls permanently failed
- [ ] Analysis report generated (results for H1–H3, exploratory results, limitations)
- [ ] Items, raw logs and code released (code MIT, data CC-BY 4.0), with a Zenodo DOI

**Open decisions for Suraj before the pilot:** whether to add a positive-encouragement frame (as in EmotionPrompt) as a fifth framing level.
