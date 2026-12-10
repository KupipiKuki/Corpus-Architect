# Corpus Architect

The layer that decides **what corpus is needed, whether what came back is good
enough, and where it goes**. It sits between a project architect (which states a
need) and the Dataset Harvester (which mechanically gathers data).

```
Project Architect            states a requirement
      │
      ▼
Corpus Architect             plans, judges, routes        ◄── this repository
      │  builds a harvest handoff
      │  defines + runs the QAQC protocol
      │  audits: refine / request more / accept
      ▼
Dataset Harvester            gathers + reports, no judgement
      │
      └── returns datasets + provenance + mechanical facts
```

The harvester is deliberately mechanical: it checks only properties it can prove
(licence permitted, split clean, provenance pinned, format readable). **Every
judgement about suitability lives here.**

## Status

**Design stage.** The repository currently holds the contract and the schema,
not an implementation. The behaviour is described, the interfaces are pinned,
and the open questions are listed so they are decided deliberately rather than
discovered later.

## What this repository will contain

| Path | Purpose |
|---|---|
| `docs/CONTRACT.md` | What the Corpus Architect is, its responsibilities, and its boundaries |
| `docs/HARVEST_HANDOFF.md` | The interface to the harvester — grounded in the harvester's real CLI |
| `schemas/` | Machine-readable definitions (request, verdict, index) |
| `docs/` | Design records as the implementation takes shape |

## Relationship to the other repositories

| Repository | Holds |
|---|---|
| [`Dataset-Harvester`](https://github.com/KupipiKuki/Dataset-Harvester) | Acquisition software: sources, gates, dedup, export |
| [`Dataset-Harvester-Operations`](https://github.com/KupipiKuki/Dataset-Harvester-Operations) | Corpus releases, evidence, ops tooling (private) |
| **Corpus Architect** (this) | Requirement → handoff → judgement → routing |

The boundary that matters: the harvester **owns acquisition and mechanical
integrity**; this layer **owns intent and suitability**. A source review, a
category choice, or a "this is good enough" is made here, never in the harvester.

## Licence

Apache-2.0. See `LICENSE`.
