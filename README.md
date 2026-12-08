# llm-stress-test

It is well understood that humans perform much worse under stress. Does stress change LLM accuracy or performance at all? Separating stressful wording from real constraints.

## What this is

A within-item 4 × 3 experiment: four framings (neutral, length-matched filler, mild stress,
high stress) crossed with three constraints (none, output budget, information overload), on
four procedurally generated tasks (arithmetic, weighted decisions, logic grids, risk choices).
Phase 1 runs Claude Haiku 5.5 on the full design, with a small descriptive Claude Opus 5.5
preview, under a hard budget of $9. The full design is in the spec document in this folder.

**Status:** phase 1 complete (Haiku only; the Opus preview was dropped). Results are in
`RESULTS.md`; design changes in `DEVIATIONS.md`. A written report with figures is in
`reports/phase1-report.pdf`.

The two main-run JSONL files (`results/raw/main/calls_haiku.jsonl` and
`results/scored/main.jsonl`, about 110 MB each) are stored with Git LFS. Install
[Git LFS](https://git-lfs.com) before cloning, or run `git lfs pull` afterwards.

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
| 1. Pilot (all 12 cells) | `make pilot` |
| 2. Refusal judge, gates, cost re-projection, power | `make judge-pilot pilot-report power` |
| 3. Manipulation check | `make manipulation` |
| 4. Freeze: tag `v1-frozen`, preregister | by hand |
| 5. Haiku main run | `make run` |
| 6. Opus preview (blocked until the open decision is made) | `make preview-c0 preview-rest` |
| 7. Judge, then rebuild everything | `make judge-main all` |

Pre-freeze diagnostics: `python -m probes sweep` (T1/T2 difficulty) and
`python -m probes rerun-truncated`.

### Budget safety

- Each batch is the largest run of pending calls whose committed spend plus worst case
  (counted input tokens, `max_tokens` output) stays within `stop_at_usd` (US$8.50). Actual
  costs then free room for the next batch; the run stops when no further call fits.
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
| `config/` | Models, prices, seeds, limits and budget |
| `src/` | Generators, prompts, clients, executor, runner, scorer, judge |
| `analysis/` | R: primary, exploratory and power scripts |
| `data/items/` | Main (`v1/`), current pilot, sweep and archived round 1 items, with hashes |
| `results/raw/` | One JSONL record per API call |
| `tests/` | Answer re-derivation from item text, prompt length match, parser, resume, budget |

Only the Anthropic and mock clients exist. Other providers need a client in `src/clients/`
and an entry in `clients/registry.py`.

See `DEVIATIONS.md` for implementation decisions and open questions.

## Licence

Code: MIT. Data (items and raw logs) will be released under CC-BY 4.0.
