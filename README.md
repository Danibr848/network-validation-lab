# network-validation-lab

[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](#stack)
[![Docker Compose](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)](#stack)
[![pytest](https://img.shields.io/badge/tests-pytest-0A9EDC?logo=pytest&logoColor=white)](#stack)
[![CI](https://img.shields.io/badge/CI-GitHub_Actions-2088FF?logo=githubactions&logoColor=white)](./.github/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](./LICENSE)

`network-validation-lab` is a reproducible Docker-based validation lab built to demonstrate QA Automation, V&V, systems validation, troubleshooting, and observability in a network-aware environment.

## TL;DR

This project simulates a small multi-service edge or home-network lab where backend failures can be injected deterministically and then investigated through automatically collected diagnostics. It is designed to show that the author can do more than browser-only automation: it demonstrates service validation, timeout and retry analysis, DNS troubleshooting, failure diagnostics, and reproducible incident-style demos.

## Project Snapshot

| Topic | Summary |
| --- | --- |
| Problem solved | Show how to validate service behavior under realistic network-adjacent failures, not only happy-path API or UI flows |
| Key technologies | Python 3.11+, FastAPI, pytest, Docker, Docker Compose, requests/httpx, tcpdump, GitHub Actions |
| Scenarios covered | Healthy flow, latency, timeout, outage, transient backend error, degraded service, DNS failure |
| Diagnostics generated | Compose state, compose logs, per-service logs, runtime snapshots, DNS/network snapshots, optional packet captures |
| Target roles | QA Automation Engineer, SDET, V&V Engineer, Systems Validation Engineer, Platform QA, Network-aware QA |

## Quick Links

- Scenario playbook: [docs/scenarios.md](docs/scenarios.md)
- Portfolio and interview notes: [docs/portfolio-notes.md](docs/portfolio-notes.md)
- Example demo output: [docs/examples/demo-outage-output.txt](docs/examples/demo-outage-output.txt)
- Example test summary: [docs/examples/test-run-summary.md](docs/examples/test-run-summary.md)
- Example diagnostics layout: [docs/examples/diagnostics-bundle-layout.txt](docs/examples/diagnostics-bundle-layout.txt)
- Changelog: [CHANGELOG.md](CHANGELOG.md)

## What this project demonstrates

- QA automation beyond browser-only testing
- Validation and verification of service-to-service behavior
- Deterministic failure injection for latency, outage, retry, degradation, and DNS scenarios
- Diagnostics-first automation with logs, compose state, runtime snapshots, and optional packet captures
- Practical troubleshooting workflows suitable for GitHub, technical screens, and interview walkthroughs
- Reproducible environment design using Docker Compose and host-driven `pytest`

## What makes this different from a typical QA automation repo

- It validates behavior under failure, not only the happy path.
- It treats diagnostics as a product output, not a manual afterthought.
- It includes deterministic outage, latency, retry, degradation, and DNS scenarios.
- It is designed to be explained in interviews as a systems-validation lab, not just a test suite.
- It shows evidence-based troubleshooting through generated artifacts, not only pass/fail results.

## Architecture

The lab uses three services:

- `client`: utility container with `curl`, `ping`, `nslookup`, `getent`, and `tcpdump`
- `app`: intermediate FastAPI service with configurable timeout, retry, and fallback behavior
- `mock-service`: controllable backend that can operate normally, slowly, with errors, or in degraded mode

`pytest` runs from the host and drives the environment through HTTP plus `docker compose exec`, which keeps the workflow simple while still validating Docker networking and service dependencies.

### Service flow

```mermaid
flowchart LR
    H[Host pytest and scripts] --> A[app :8080]
    H --> C[client toolbox]
    A --> M[mock-service :8081]
    C --> A
    C --> M
    C --> D[Docker DNS]
```

### Design choices

- Failure injection is controlled through small runtime endpoints instead of fragile host hacks.
- Diagnostics are a first-class output of the project, not an afterthought.
- Scenarios are deterministic so they can be demonstrated locally and in GitHub Actions.
- Packet capture is optional and pragmatic rather than mandatory and fragile.

## Real-world validation scenarios

This repository currently demonstrates:

- End-to-end healthy connectivity between services
- Timeout handling when a backend becomes slow
- Dependency outage when the backend container is stopped
- Retry recovery after a transient backend error
- Degraded-service behavior where the system stays available with lower-quality data
- DNS and invalid-hostname troubleshooting across Docker networking
- Automatic evidence collection when integration tests fail

Detailed walkthroughs live in [docs/scenarios.md](docs/scenarios.md).

## Repository structure

```text
network-validation-lab/
|-- .github/workflows/ci.yml
|-- app/
|-- artifacts/
|-- client/
|-- docs/
|   |-- examples/
|   |-- portfolio-notes.md
|   `-- scenarios.md
|-- mock-service/
|-- scripts/
|   |-- collect_diagnostics.py
|   |-- common.py
|   |-- demo_failure.py
|   |-- demo_walkthrough.py
|   |-- export_artifacts.py
|   |-- run_tests.py
|   `-- summarize_results.py
|-- tests/
|-- CHANGELOG.md
|-- docker-compose.yml
|-- Makefile
`-- README.md
```

## Stack

- Python 3.11+
- FastAPI
- `pytest`
- Docker and Docker Compose
- `requests` and `httpx`
- `tcpdump`, `curl`, `ping`, `nslookup`, `getent`
- GitHub Actions

## Quick start

### 1. Prepare the environment

```bash
cp .env.example .env
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
```

PowerShell:

```powershell
Copy-Item .env.example .env
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
```

### 2. Start the lab

```bash
make up
```

### 3. Run the validation suite

```bash
make test
```

### 4. Rebuild the latest Markdown summary if needed

```bash
make summary
```

The latest human-readable summary is published to `artifacts/test-runs/summary.md`.

## Recommended Demo Flow

This is the fastest 3-minute flow for GitHub, recruiters, or interviews:

1. Start the lab.

```bash
make up
```

2. Run the guided walkthrough.

```bash
make demo-walkthrough
```

3. Open the generated diagnostics bundle and show:

- `bundle-summary.md`
- `metadata.json`
- `commands/docker-compose-ps.txt`
- `services/app.log`
- `runtime/mock-health.json`

4. Close by opening the latest test summary.

```bash
make summary
```

That sequence demonstrates reproducibility, failure injection, controlled behavior, and evidence-based troubleshooting very quickly.

## Demo Commands

### Guided recruiter-friendly walkthrough

```bash
make demo-walkthrough
```

### Most convincing direct failure demo

```bash
make demo-outage
```

### Other deterministic demos

```bash
make demo-latency
make demo-transient
make demo-degraded
```

### Manual diagnostics snapshot

```bash
make diagnostics
```

### Export all artifacts to a zip bundle

```bash
make artifact-bundle
```

## Screenshots / Example Outputs

These are static representative outputs included in the repo so the project remains easy to scan even without running it:

- Guided outage demo output: [docs/examples/demo-outage-output.txt](docs/examples/demo-outage-output.txt)
- Test summary example: [docs/examples/test-run-summary.md](docs/examples/test-run-summary.md)
- Diagnostics bundle layout: [docs/examples/diagnostics-bundle-layout.txt](docs/examples/diagnostics-bundle-layout.txt)

### Healthy functional call

```bash
curl http://localhost:8080/proxy-data
```

Expected shape:

```json
{
  "attempts": 1,
  "backend_response": {
    "data": {
      "message": "Healthy response from the controllable backend.",
      "network_profile": "edge-home-lab"
    },
    "mode": "normal",
    "source": "mock-service",
    "status": "ok"
  },
  "retried": false,
  "status": "success"
}
```

### Guided outage demo excerpt

```text
[walkthrough] Step 2: run the most relevant scenario: Dependency outage.
[demo] Scenario: Dependency outage
[demo] Stopping mock-service to simulate a dependency outage.
[demo] Observed response:
{
  "body": {
    "failure_type": "connect_error",
    "status": "error"
  },
  "status_code": 502
}
[demo] Collecting diagnostics bundle into artifacts/diagnostics/20260326T101214Z-demo-outage
```

### Test summary excerpt

```text
# Test Run Summary

- Run directory: `artifacts/test-runs/20260326T101102Z`
- Total tests: 12
- Failures: 0
- Errors: 0
- Skipped: 0
- Duration: 9.42s
```

## Diagnostics and Artifacts

When a test fails during the call phase, `tests/conftest.py` creates a diagnostics bundle automatically inside the current test run folder. Manual demos and ad hoc investigations create bundles under `artifacts/diagnostics/`.

Each diagnostics bundle follows this layout:

```text
bundle/
|-- bundle-summary.md
|-- metadata.json
|-- commands/
|   |-- docker-compose-config.txt
|   |-- docker-compose-logs.txt
|   `-- docker-compose-ps.txt
|-- services/
|   |-- app.log
|   |-- client.log
|   `-- mock-service.log
|-- runtime/
|   |-- app-health.json
|   |-- app-runtime-config.json
|   |-- client-getent-hosts.txt
|   |-- client-networking.txt
|   |-- client-nslookup.txt
|   |-- client-resolv-conf.txt
|   |-- mock-behavior.json
|   `-- mock-health.json
`-- captures/
```

That structure makes the project more useful in interviews because it shows how failures are investigated, not just detected.

## Useful Make Targets

```text
make install
make up
make down
make rebuild
make test
make summary
make logs
make diagnostics
make demo-latency
make demo-outage
make demo-transient
make demo-degraded
make demo-walkthrough
make capture-start
make capture-stop
make artifact-bundle
make reset
make clean
```

## CI Workflow

The GitHub Actions workflow:

1. Checks out the repository
2. Installs host-side Python dependencies
3. Builds and starts the Docker lab
4. Runs the validation suite
5. Collects diagnostics on failure
6. Uploads the artifacts directory

This keeps the automation realistic without turning the project into an over-engineered platform.

## How I would explain this project in an interview

I would describe it as a compact systems-validation lab rather than a generic test repo. The key point is that it demonstrates how I validate service behavior under controlled failure conditions and how I preserve evidence for troubleshooting. I would walk through one demo, usually `make demo-walkthrough` or `make demo-outage`, show the structured response from `app`, then open the generated diagnostics bundle and explain how `docker compose ps`, service logs, runtime snapshots, and optional packet captures help isolate the issue.

The second point I would emphasize is design tradeoff. I chose deterministic service-level fault injection over more complex network emulation so the project remains reproducible, easy to run locally, and stable in CI. That is a practical engineering decision, not a shortcut.

## Portfolio Value

This repository is intended to position you as someone who can:

- build reproducible validation environments
- design meaningful integration tests
- reason about retries, timeouts, DNS, and service degradation
- automate diagnostics instead of relying on manual debugging
- communicate technical behavior clearly through logs, summaries, and documentation

## Reusable CV Phrasing

- Built a reproducible Docker-based validation lab to test latency, outage, retry, DNS, and degradation scenarios end to end.
- Implemented automated diagnostics collection for integration failures, including compose state, service logs, runtime snapshots, and optional packet captures.
- Designed a portfolio-ready systems-validation project demonstrating QA automation, troubleshooting, and network-aware test design.

## Roadmap

These are future enhancements, not blockers for the current repo:

- Add a dedicated impairment layer such as `toxiproxy` or a controlled `tc/netem` profile
- Add a Kubernetes-oriented version of the lab for platform-scale validation
- Add Prometheus and Grafana for live metrics and richer observability
- Add longer soak and recovery runs to validate resilience over time

## Limitations

- The lab does not currently emulate packet loss or bandwidth shaping at the kernel level.
- Failure injection is service-level rather than network-stack-level.
- Observability is file-based rather than dashboard-based.

The current scope is deliberate: small enough to run easily, strong enough to demonstrate real systems-validation thinking.
