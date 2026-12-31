<p align="center">
  <img src="https://raw.githubusercontent.com/interactive-video-labs/docs/main/logo.svg" width="200" alt="Interactive Video Labs Logo" />
</p>

# Changelog

All notable changes to `interactive-video-backend-core` will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project follows [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## v0.4.0 — 2026-12-31

### ✨ Features

- add multi-CDN fallback, expiresAt normalization, and refresh context contracts (`b74d63e`)

### 🔧 Chores & Dependencies

- **deps:** bump taj54/universal-version-bump in /.github/workflows (`e8a5deb`)

### 📝 Other Changes

- Merge pull request #46 from taj54/main (`351d05b`)
- Merge pull request #44 from interactive-video-labs/dependabot/github_actions/dot-github/workflows/taj54/universal-version-bump-1.7.2 (`283ea39`)

## v0.3.3 2026-12-12

### Added

- enhance README with additional badges for build status, code of conduct, security policy, and GitHub metrics
- add security policy documentation

### Changed

- Merge pull request #42 from taj54/main
- Merge pull request #41 from taj54/main
- //github.com/taj54/interactive-video-backend-core
- Update dependabot configuration for weekly checks
- Merge pull request #40 from taj54/main
- Merge pull request #39 from taj54/main
- Delete renovate.json
- Merge pull request #38 from interactive-video-labs/renovate/sqlalchemy-2.x-lockfile
- update dependency sqlalchemy to v2.1.10

### Fixed

- update logo image source in README
- update dependabot configuration for pip and GitHub Actions

## v0.3.2 2026-12-04

### Added

- implement stream token issuance and refresh logic with validation and auditing

### Changed

- Merge pull request #36 from taj54/main
- main' into main

## v0.3.1 2026-12-04

### Changed

- Merge pull request #34 from taj54/main
- Readme logo updated
- Merge pull request #33 from interactive-video-labs/renovate/pydantic-2.x-lockfile
- update dependency pydantic to v2.14.4
- Merge pull request #31 from interactive-video-labs/renovate/taj54-universal-version-bump-1.x
- update taj54/universal-version-bump action to v1.7.0
- Merge pull request #30 from interactive-video-labs/renovate/httpx-0.x
- update dependency httpx to ^0.29.0
- Merge pull request #28 from taj54/main
- update Developer Guide and README for clarity and formatting
- update Developer Guide and README for version 0.3.0
- //github.com/taj54/interactive-video-backend-core
- update version in README header to remove version number

### Fixed

- update PyPI URL in publish workflow and enhance tag creation logic

## v0.3.0 2026-11-23

### Added

- add live session protocol with WebSocket event handling and decision aggregation

### Changed

- Merge pull request #26 from taj54/main
- Merge pull request #21 from interactive-video-labs/renovate/taj54-universal-version-bump-1.x
- Merge pull request #24 from taj54/main
- update package name in developer guide and README to use 'interactive-video-labs-core'
- Merge pull request #23 from taj54/main
- main' into main
- update package name to remove organization scope
- Merge pull request #22 from taj54/main
- update package name to use underscore instead of slash
- update package name to include organization scope
- Update taj54/universal-version-bump action to v1.6.0

## v0.2.0 2026-11-18

### Changed

- Update version-bump.yml
- Update universal-version-bump action to v1.3.0
- Update universal-version-bump action to v1.2.1
- Merge pull request #16 from interactive-video-labs/renovate/softprops-action-gh-release-3.x
- Update softprops/action-gh-release action to v3
- Merge pull request #13 from interactive-video-labs/renovate/major-github-artifact-actions
- Merge pull request #12 from interactive-video-labs/renovate/python-3.x
- Update dependency python to 3.15
- Update actions/download-artifact action to v8


---

## [0.1.0] - 2026-11-18

### Added

- Initial `interactive-video-backend-core` Python package.
- Pydantic `DecisionSubmission` model for interactive video decisions.
- Pydantic `SessionResumeResponse` model for resumed session state.
- `DecisionLedgerEngine` for choice transition validation.
- Chronological session-state reconstruction from decision submissions.
- `AbstractSessionRepository` async storage interface.
- `SQLAlchemySessionRepository` async SQLAlchemy implementation.
- SQLAlchemy `DecisionModel` for the `ivl_decision_ledger` table.
- UUID-based decision identifiers.
- Optional JSON decision metadata support.
- Async SQLite test database fixture.
- Unit tests for transition validation and state reconstruction.
- Unit tests for SQLAlchemy save and session-state retrieval.
- Package configuration with Python 3.10 support.
- Pydantic 2 and SQLAlchemy 2 dependency support.
- Poetry build configuration.
- MIT license.
- README, developer, and contribution documentation.

### Changed

- No prior versions.

### Fixed

- No prior releases.

---

## Release Links

- [Unreleased](https://github.com/interactive-video-labs/interactive-video-backend-core/compare/v0.1.0...HEAD)
- [0.1.0](https://github.com/interactive-video-labs/interactive-video-backend-core/releases/tag/v0.1.0)