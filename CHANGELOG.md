# Changelog

All notable changes to `network-validation-lab` are documented in this file.

## [v1.0.0] - 2026-03-26

### Added

- Reproducible Docker-based validation lab with `client`, `app`, and `mock-service`
- Deterministic failure scenarios for latency, outage, transient backend failure, degraded service, and DNS validation
- Automated integration suite with `pytest`
- Diagnostics collection with compose state, service logs, runtime snapshots, and optional packet captures
- Guided demo flow for recruiter and interview walkthroughs
- Markdown and JSON summaries for test runs
- GitHub Actions workflow for build, test, and artifact upload

### Documentation

- Portfolio-focused `README.md`
- Scenario playbook in `docs/scenarios.md`
- Portfolio notes for CV, LinkedIn, and interviews
- Static example outputs under `docs/examples/`

### Notes

- This version prioritizes deterministic, portable fault injection over lower-level network emulation such as `netem`.
- The project is intentionally sized as a strong portfolio MVP rather than a broad platform.

