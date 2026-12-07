# `make all` never calls a paid API: it verifies items, re-scores the raw logs and rebuilds
# every table and figure. Targets that can spend money only print a cost estimate unless
# you add SUBMIT=--submit.

PY := uv run python -m
ENVFILE := $(if $(wildcard .env),--env-file .env,)
PAID := uv run $(ENVFILE) python -m
SUBMIT ?=
# Inside the Docker image use RSCRIPT=Rscript.
IMAGE ?= llm-stress
RSCRIPT ?= docker run --rm -e RUN_H4 -v "$(CURDIR)":/work -w /work $(IMAGE) Rscript
RESULTS ?= results

.PHONY: all image items test lint dryrun pilot pilot-report manipulation \
        power run preview-c0 preview-rest judge-pilot judge-main score analyze status

all: items score analyze

image:
	docker build -t $(IMAGE) .

items:
	$(PY) generators.build_items

test:
	uv run pytest -q

lint:
	uv run ruff check src tests

score:
	$(PY) score

analyze:
	$(RSCRIPT) analysis/primary.R $(RESULTS)
	$(RSCRIPT) analysis/exploratory.R $(RESULTS)

# Whole pipeline on the mock client: free, offline, written to results/mock/.
dryrun:
	rm -rf results/mock
	$(PY) runner --mock run pilot3 haiku
	$(PY) judge pilot3 --mock
	$(PY) pilot_report --mock
	$(PY) runner --mock run main haiku
	$(PY) manipulation haiku --mock
	$(PY) runner --mock run main opus --constraints C0
	$(PY) runner --mock run main opus --constraints C1 C2
	$(PY) judge main --mock
	$(PY) score --mock
	$(MAKE) analyze RESULTS=results/mock

# --- Spending order from the spec -----------------------------------------------------
# 1. Pilot (round 3): all 12 cells.
pilot:
	$(PAID) runner run pilot3 haiku $(SUBMIT)

judge-pilot:
	$(PAID) judge pilot3 $(SUBMIT)

pilot-report:
	$(PY) pilot_report

power:
	$(RSCRIPT) analysis/power_sim.R $(RESULTS)

# 2. Manipulation check, then (after tagging v1-frozen) the Haiku main run.
manipulation:
	$(PAID) manipulation haiku $(SUBMIT)

run:
	$(PAID) runner run main haiku $(SUBMIT)

# 3. Preview model: C0 first, then the other cells.
preview-c0:
	$(PAID) runner run main opus --constraints C0 $(SUBMIT)

preview-rest:
	$(PAID) runner run main opus --constraints C1 C2 $(SUBMIT)

judge-main:
	$(PAID) judge main $(SUBMIT)

status:
	$(PY) runner status
