# Changelog

All notable changes to the kiarina-agi-data package will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [2.47.0] - 2026-11-29

### Changed (BREAKING)
- `MemoryGraph.find_adjacent_ids()` now filters the returned nodes by `memory_type`. Multi-hop searches can reach matches through intermediate nodes of other types.
- `MemoryGraph.search_ids()` now returns `MemorySearchHit` objects containing the memory ID and its cosine similarity score. Use `hit.id` where an ID is needed.

## [2.45.0] - 2026-11-17

### Changed
- `MemoryGraph.connect()`, `forget()` and `find_adjacent_ids()` read the time from `kiarina.agi.clock.get_clock()` instead of `time.time()`, so decaying connections follow a replaced clock. Requires the `kiarina-agi-base` release with `kiarina.agi.clock`.

## [2.38.0] - 2026-11-06

### Changed (BREAKING)
- Add `FileInfo.asset_hash`, the SHA-256 (hex) of the contents at `asset_uri`, and `with_asset(asset_uri, asset_hash)`. The two are set together or not at all: a FileInfo with only `asset_uri` no longer validates. `file_hash` stays the original file's hash, which differs from `asset_hash` for a resized image or a page range.

## [2.37.0] - 2026-11-06

### Added
- Add `MemoryGraph.find_ids()` for activation-ordered enumeration and `search_ids()` for type/ID-filtered cosine search. `ids=None` searches all nodes; `ids=[]` searches none. Callers ensure embedding-space compatibility.

## [2.36.0] - 2026-10-08

### Changed
- Move `metadata: dict[str, Any]` from `ToolMessage` to `BaseMessage`, so every message can keep free data. It is never sent to a model, and `ToolMessage` keeps it as before.

## [2.34.0] - 2026-09-30

### Changed (BREAKING)
- Make `FileInfo.node_id` optional (`str | None`, default `None`) instead of filling it from the configured node ID.

## [2.31.0] - 2026-09-16

### Added
- Add a general-purpose `Memory` model for text, assets, vectors, and type-specific metadata.
- Add an in-memory `MemoryGraph` with permanent and decaying edges.

### Changed (BREAKING)
- Replace `History.embeddings` and its embedding management methods with `History.memory_graph`.

## [2.19.0] - 2026-07-27

### Added

- Add source and analysis frame rates to video file metadata.
- Add analysis resolution to PDF file metadata.
- Add optional prefix text to file bundle media contents.

### Fixed

- Omit unset optional values from serialized file bundle manifests.

## [2.7.0] - 2026-07-06

### Changed
- Replace broad `Any` annotations in package tests with concrete types.

## [2.6.0] - 2026-07-03

### Added
- Add messages, events, embeddings, file metadata, and related data models for AI agents.

### Changed
- Align internal modules and mirrored tests with Crystal Architecture responsibilities.
- Move public modules from `kiarina.agi.data` to `kiarina.agi`.
- Import AI agent file APIs directly from `kiarina.agi`.
- Import shared AI agent utilities from `kiarina.agi`.
- Correct test fixture type annotations.
