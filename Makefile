PYTHON ?= python
COMPOSE ?= docker compose

.PHONY: install build up down rebuild test logs diagnostics summary clean capture-start capture-stop reset demo-failure demo-latency demo-outage demo-transient demo-degraded demo-walkthrough artifact-bundle export-artifacts

install:
	$(PYTHON) -m pip install -r requirements-dev.txt

build:
	$(COMPOSE) build

up:
	$(COMPOSE) up -d --build --wait

down:
	$(COMPOSE) down --remove-orphans

rebuild:
	$(COMPOSE) down --remove-orphans
	$(COMPOSE) build
	$(COMPOSE) up -d --wait

test:
	$(PYTHON) -m scripts.run_tests

summary:
	$(PYTHON) -m scripts.summarize_results --latest-run --publish-latest

logs:
	$(COMPOSE) logs -f --tail=200

diagnostics:
	$(PYTHON) -m scripts.collect_diagnostics --scenario manual-diagnostics

capture-start:
	$(PYTHON) -m scripts.start_capture --name live-capture

capture-stop:
	$(PYTHON) -m scripts.stop_capture --name live-capture

reset:
	$(PYTHON) -m scripts.reset_environment

clean:
	$(PYTHON) -m scripts.reset_environment --compose-down --clean-artifacts

demo-failure:
	$(PYTHON) -m scripts.demo_failure --mode outage

demo-latency:
	$(PYTHON) -m scripts.demo_failure --mode latency

demo-outage:
	$(PYTHON) -m scripts.demo_failure --mode outage

demo-transient:
	$(PYTHON) -m scripts.demo_failure --mode transient-error

demo-degraded:
	$(PYTHON) -m scripts.demo_failure --mode degraded-service

demo-walkthrough:
	$(PYTHON) -m scripts.demo_walkthrough --mode outage

artifact-bundle:
	$(PYTHON) -m scripts.export_artifacts --scope all

export-artifacts:
	$(PYTHON) -m scripts.export_artifacts
