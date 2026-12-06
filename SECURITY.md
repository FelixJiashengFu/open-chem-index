# Security Policy

## Reporting a Vulnerability

If you discover a security vulnerability in the OpenChemIndex web atlas, build toolchain, or catalog ingestion pipeline (such as XSS in markdown/search rendering, unsafe URL handling, or workflow privilege issues), please report it responsibly via [GitHub Security Advisories](https://github.com/FelixJiashengFu/open-chem-index/security/advisories/new) or open a minimal private contact issue rather than posting exploit details publicly.

## Token & Crawler Hygiene

- GitHub Actions uses `CRAWLER_TOKEN` (or scoped `GITHUB_TOKEN`) solely in-memory via HTTPS API headers and never logs or persists credentials into `data/`, `public/`, or workflow artifacts.
- External package registries (CRAN, Bioconductor, Zenodo, Hugging Face, bio.tools, OpenAlex, JuliaHub) are queried through public read-only APIs with polite pacing and zero secret injection.
- Frontend builds are 100% static client-side assets with zero backend state or user telemetry collection.
