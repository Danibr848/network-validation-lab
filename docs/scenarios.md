# Validation Scenarios

This document explains the core scenarios used in `network-validation-lab`, how to reproduce them, what behavior to expect, and which artifacts should be available after each run.

For the fastest recruiter-friendly walkthrough, run `make demo-walkthrough` and then inspect the generated bundle under `artifacts/diagnostics/`.

The design goal is simple: deterministic scenarios that are realistic enough to discuss in an interview and stable enough to run locally or in CI.

## Scenario Matrix

| Scenario | Objective | Reproduce | Expected Behavior | Technical Value |
| --- | --- | --- | --- | --- |
| Healthy flow | Prove baseline service connectivity | `make test` or `curl http://localhost:8080/proxy-data` | `app` returns healthy proxied data | Establishes a baseline before failure injection |
| Latency | Validate timeout handling under slow backend response | `make demo-latency` | `app` returns a controlled timeout response | Demonstrates deadline handling |
| Outage | Validate behavior during hard dependency loss | `make demo-outage` | `app` returns a controlled connect error | Demonstrates incident-style troubleshooting |
| Transient error | Validate retry and recovery logic | `make demo-transient` | Initial backend failure, final success after retry | Demonstrates resilience validation |
| Degraded service | Validate partial availability behavior | `make demo-degraded` | `app` remains available and surfaces degraded backend data | Demonstrates more than binary up/down testing |
| DNS failure | Validate name-resolution troubleshooting | `pytest tests/test_dns.py -vv` | Invalid backend hostname returns controlled connect error | Demonstrates Docker DNS awareness |

## Healthy Flow

**Objective**

Validate the normal path before any impairment is introduced.

**How to reproduce**

```bash
make up
curl http://localhost:8080/proxy-data
```

**Expected behavior**

- HTTP 200 from `app`
- `backend_response.source` equals `mock-service`
- Single-attempt request without retries

**Expected artifacts**

- None unless diagnostics are requested explicitly

**Technical value**

This gives the project a clean baseline and makes later failures more credible.

## Latency and Timeout Handling

**Objective**

Validate that the application enforces time limits when a dependency becomes slow.

**How to reproduce**

```bash
make demo-latency
```

**Expected behavior**

- `mock-service` switches to slow mode with deterministic delay
- `app` returns a controlled timeout response
- `app.log` contains `backend_request_timeout`

**Expected artifacts**

- `commands/docker-compose-logs.txt`
- `services/app.log`
- `runtime/app-runtime-config.json`
- Optional `captures/*.pcap`

**Technical value**

This demonstrates deadline enforcement instead of basic availability checks.

## Dependency Outage

**Objective**

Validate how the system behaves when a dependency is completely unavailable.

**How to reproduce**

```bash
make demo-outage
```

**Expected behavior**

- `mock-service` is stopped
- `app` returns a controlled connect error
- Diagnostics are collected before the environment is restored

**Expected artifacts**

- `commands/docker-compose-ps.txt`
- `services/mock-service.log`
- `runtime/mock-health.json`
- `metadata.json`

**Technical value**

This is the strongest interview demo because it ties together outage simulation, validation, and evidence collection.

## Transient Error and Retry Recovery

**Objective**

Validate that retry logic can recover from a temporary backend failure.

**How to reproduce**

```bash
make demo-transient
```

**Expected behavior**

- First backend attempt fails with HTTP 500
- `app` retries
- Final response is HTTP 200 with multiple attempts recorded

**Expected artifacts**

- `services/app.log`
- `services/mock-service.log`
- `metadata.json` including observed response details

**Technical value**

This shows recovery behavior, not just negative-path testing.

## Degraded Service

**Objective**

Validate that the system can remain available while explicitly exposing degraded state.

**How to reproduce**

```bash
make demo-degraded
```

**Expected behavior**

- Backend returns a degraded payload
- `app` returns HTTP 200
- Response includes degraded backend metadata

**Expected artifacts**

- `runtime/mock-behavior.json`
- `services/mock-service.log`
- `metadata.json`

**Technical value**

This demonstrates mature systems validation because real systems are often degraded rather than fully down.

## DNS Failure

**Objective**

Validate Docker service discovery and failure behavior when an invalid hostname is used.

**How to reproduce**

```bash
python -m pytest tests/test_dns.py -vv
```

**Expected behavior**

- `client` resolves valid service names through Docker DNS
- Invalid backend hostname produces a controlled connect error
- `app` logs preserve useful failure context

**Expected artifacts**

- Per-test failure bundles under `artifacts/test-runs/.../failed-tests/...` if the test fails
- DNS snapshots from the `client` container

**Technical value**

This is useful when explaining that the project validates more than HTTP responses.

## Diagnostics Bundle Layout

Each diagnostics bundle is organized as:

```text
bundle/
|-- bundle-summary.md
|-- metadata.json
|-- commands/
|-- services/
|-- runtime/
`-- captures/
```

Typical contents:

- `docker compose ps`
- `docker compose config`
- full compose logs
- logs for `app`, `mock-service`, and `client`
- DNS and network snapshots from the `client` container
- runtime snapshots from control endpoints
- optional packet capture

## Design Note

The lab favors deterministic service-level fault injection over low-level packet shaping. That keeps the project portable and stable while still demonstrating validation depth, diagnostics discipline, and troubleshooting ability.
