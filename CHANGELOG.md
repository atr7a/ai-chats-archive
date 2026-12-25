# Changelog

## 2026-12-25 — Curated archive architecture and data pipeline

- Adopted the existing Vercel static site plus deterministic Python Parquet ETL and Node pre-render build; no Astro migration.
- Added a unified JSON conversation schema with SHA-256 identity, stable slug, provenance, license, quality score, artifacts and messages.
- Added a license-aware ETL for ShareChat v2's 10 working configs, the URL-keyed public ShareChat mirror, WildChat-4.8M and TCA-004.
- Added automatic rejection of greeting-only, heavily redacted, low-quality and unredistributable records. Actual accepted counts are written to the sync manifest.
- Added a weekly/manual GitHub Actions workflow, search-index generation, project/model/chat static page generation, source/about/removal pages, sitemap and robots generation.
- Added archive validation and a public removal-request issue template.
- No target corpus count is reported as an achieved count. Pages are only generated from actual qualifying Parquet records.
