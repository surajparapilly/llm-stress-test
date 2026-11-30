# llm-stress-test

Does stress change LLM accuracy? Separating stressful wording from real constraints.

## What this is

A within-item 4 × 3 experiment: four framings (neutral, length-matched filler, mild stress,
high stress) crossed with three constraints (none, output budget, information overload), on
four procedurally generated tasks (arithmetic, weighted decisions, logic grids, risk choices).
Phase 1 runs Claude Haiku 5.5 on the full design, with a small descriptive Claude Opus 5.5
preview, under a hard budget of US$7. The full design is in the spec document in this folder.

**Status:** the pipeline is built and tested on a mock client. No paid model calls have been
made and there are no results.

## Reproduce

Requires [uv](https://docs.astral.sh/uv/) and Docker.

```bash
uv sync --locked
make image      # R 4.4.2 with versions pinned in renv.lock
make all        # verify items, re-score raw logs, rebuild tables and figures (no API calls)
make test
make dryrun     # whole pipeline on the mock client; output in results/mock/ is synthetic
```

Inside the image: `docker run --rm llm-stress make all RSCRIPT=Rscript`.

## Running against the API

Put `ANTHROPIC_API_KEY` in `.env` (ignored by Git) or export it. Every paid target prints a
free worst-case estimate; it submits only with `SUBMIT=--submit`.

| Step | Command |
| --- | --- |
| 1. Pilot, C0 and C2 | `make pilot` |
| 2. Calibrate C1 caps, then pilot C1 | `make pilot-c1` |
| 3. Refusal judge, gates, cost re-projection, power | `make judge-pilot pilot-report power` |
| 4. Manipulation check | `make manipulation` |
| 5. Freeze: commit caps, tag `v1-frozen`, preregister | by hand |
| 6. Haiku main run | `make run` |
| 7. Opus preview (blocked until the open decision is made) | `make preview-c0 preview-rest` |
| 8. Judge, then rebuild everything | `make judge-main all` |

### Budget safety

- Before each batch: committed spend + worst case (counted input tokens, `max_tokens` output)
  must not exceed `stop_at_usd` (US$6.50), or nothing is sent. Use `--max-calls` to send less.
- Spend comes from the `usage` field of each response. Unfinished batches stay reserved at
  their worst case.
- The runner enforces the spending order: Haiku main run before Opus, Opus C0 before the rest.

### Interrupted runs

Run the same command again: it collects any unfinished batch, then sends only missing calls.
If a crash happened while a batch was being created, the runner stops and asks you to check
the provider console, then `runner adopt <intent> <batch_id>` or `runner discard <intent>`.
Keep `results/raw/` (including `batches.jsonl`): it is the record of what was paid for.

## Layout

| Path | Contents |
| --- | --- |
| `config/` | Models, prices, seeds, budget; `caps.yaml` is written by calibration |
| `src/` | Generators, prompts, clients, executor, runner, scorer, judge |
| `analysis/` | R: primary, exploratory and power scripts |
| `data/items/` | Frozen main (`v1/`) and pilot items, with SHA-256 hashes |
| `results/raw/` | One JSONL record per API call |
| `tests/` | Answer re-derivation from item text, prompt length match, parser, resume, budget |

Only the Anthropic and mock clients exist. Other providers need a client in `src/clients/`
and an entry in `clients/registry.py`.

See `DEVIATIONS.md` for implementation decisions and open questions.

## Licence

Code: MIT. Data (items and raw logs) will be released under CC-BY 4.0.
