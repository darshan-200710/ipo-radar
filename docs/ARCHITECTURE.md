# Architecture

IPO Radar is a local-first Python package with a command-line interface and optional JavaScript GUI. It does not require a hosted service for its offline demo. Forecast outputs are disabled: the current research report and model card do not establish a qualified prospective cohort.

```mermaid
flowchart TD
  CLI[Python CLI] --> S[Python services]
  GUI[Optional GUI source] --> API[Local Node adapter]
  API --> S
  S --> D[Local SQLite and cache]
  S --> L[Local exports and reports]
  S -. explicit authorized collection only .-> P[External source providers]
  X[Synthetic offline demo] --> S
  S -. forecast serving disabled .-> F[Forecasts]
```

## Responsibilities

- `src/ipo_radar/cli/` exposes command behavior. Shared analysis and orchestration live in Python modules so CLI and GUI can use the same rules.
- `src/ipo_radar/live/` owns local snapshot, observation, outcome and research-ledger storage. Read-only commands should not collect data or send alerts implicitly.
- `src/ipo_radar/data/` contains data parsing and transformations. Provider/data rights and availability must be tracked separately from code licensing.
- `gui/server/` is an optional local adapter; `gui/src/` is the browser interface. Node.js 22.12+ is only required to build/run GUI source.
- `models/` and research artifacts may contain private or restricted material. They are not part of the clean Python export.

## Data flow and contributor boundaries

```mermaid
flowchart LR
  Exchange[Exchange sources] -->|explicit authorized collection| Collector[Observation-only collector]
  Collector --> Ledger[(Append-only local SQLite)]
  Ledger --> Read[Read-only diagnostics and private exports]
  Cache[(Local snapshot/cache)] --> Python[Python service and CLI]
  Ledger -. authorized later research only .-> Research[Point-in-time dataset builder]
  Python --> LocalAPI[Loopback Node API]
  LocalAPI --> Browser[React GUI]
  Synthetic[Synthetic fixtures] --> Tests[Offline tests and browser QA]
  Research -. forecast gates not met .-> Disabled[Forecasts remain disabled]
```

The observation ledger records source timestamps and local availability separately. Coverage and health reports describe persisted evidence at a point in time; absence is not a zero, an outage, or exchange-wide coverage without direct evidence. The collector is a distinct process: do not start, restart, stop, or fault-inject it for ordinary read/UI work. Read-only tests use temp directories, never the operator's store.

The 11I research builder accepts only explicit UTC stage cutoffs and an approved, versioned 11M identity manifest. Crosswalks preserve exchange event identifiers and amendment provenance privately. The builder filters by `source_time <= available_at <= cutoff`; no final value is backdated. Readiness-only reports summarize counts without emitting event-level dataset rows. Dataset availability alone does not enable forecasts.

The local GUI server invokes the Python CLI and uses a versioned local dashboard snapshot. Snapshot age, source observation age, and source-health counts are distinct signals. The loopback adapter coalesces matching simultaneous requests, and snapshot writes use temporary-file replacement. Do not expose the server publicly or include its private cache in a contribution.

Automated browser checks validate technical behavior with synthetic data. They do not substitute for the five-person volunteer usability study or independent reviewer sign-off.

## Data and trust boundaries

The installed Python package and synthetic demo can run offline after dependencies are installed. Provider collection is a separate, explicit operation and depends on permitted access. Imported files, provider responses, databases and serialized model artifacts are untrusted inputs. Do not load arbitrary weights or publish raw observations without a rights review. Forecasts, probabilities and intervals remain unavailable until prospective qualification is independently met. See [docs/LOCAL_WORKFLOWS.md](LOCAL_WORKFLOWS.md), [docs/MODEL_CARD.md](MODEL_CARD.md), and [docs/LICENSING_MATRIX.md](LICENSING_MATRIX.md).

The release wheel is Python-only and omits the test suite and GUI source. The full development checkout is needed for contributor test commands; install Node.js 22.12+ only if building or running GUI source. See [docs/RELEASE_REHEARSAL.md](RELEASE_REHEARSAL.md).
