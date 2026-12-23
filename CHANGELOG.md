# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added

- Ten read-only actions for MiraBox Stream Dock: CI Status, CI Overview, Pull Requests & Issues, Repository Browser
  (knob), Pull Request Queue (knob), Contributions (key and heatmap knob), Security Alerts, Release Downloads, GitHub
  Status and Token & API Budget.
- A fine-grained, read-only GitHub token connected once in the settings and kept in Windows Credential Manager or the
  macOS Keychain.
- Themes mono (default), neon and status; private repository names, titles and alert counts hidden by default.
- A request allow-list, shared pollers with ETags and rate-limit handling, and recovery after network errors and sleep.
- Windows and macOS builds in CI with a smoke test, licence texts, checksums and build provenance.
