# Architecture decision: Astro + GitHub Pages + GitHub Release data

**Status:** In progress  
**Date:** 2026-12-25  
**Decision:** Replace the legacy Vercel deployment with a static Astro + TypeScript application hosted on GitHub Pages. Keep generated conversation data outside the Git tree in versioned GitHub Releases.

## System boundaries

1. GitHub repository: source code, tests, schemas, small provenance manifest and documentation only.
2. GitHub Actions: validate the ETL, build Astro, package data, and publish releases after explicit manual confirmation.
3. GitHub Releases: immutable compressed JSON shards, search index, manifest and SHA-256 checksums.
4. GitHub Pages: static bilingual application. No server-side API, account scraping, external database, Vercel, Cloudflare Pages or Supabase.

## ETL and source policy

The canonical implementation is `scripts/etl/sync.py`. `scripts/etl/run_sync.py` is a compatibility entry point only; it contains no monkey-patching. The pipeline checks source license metadata, normalizes records, rejects credential-bearing conversations, deduplicates by SHA-256 and emits JSON chunks plus a manifest.

Only `allenai/WildChat-4.8M` (ODC-BY-1.0) and `NAIST-SE/DevGPT v10` (CC-BY-4.0) are allowlisted. ShareChat v2, anoynsharechat/sharechat and TCA-004 are hard-excluded pending separate license review. The non-commercial override remains false.

## Data lifecycle

- The previous generated snapshot was removed from the `main` Git tree: 60 chunk files and one search index, totaling 53,780,376 bytes.
- The small `site/data/archive/manifest.json` and `data/archive/conversation.schema.json` remain in Git.
- The former snapshot remains in `backup-v1` and reachable Git history. No history rewrite has been performed.
- `scripts/package_release_data.py` compresses each shard independently, builds the release manifest and records SHA-256 checksums.
- `release-archive.yml` publishes only a complete ETL snapshot whose sources are a subset of the explicit allowlist.

## Astro application

The `web/` application uses Astro 5 and TypeScript. It provides `/ar/` and `/en/` routes, light/dark design tokens, mobile-first bottom navigation, release-backed search, local-only collections and a conversation reader. The reader uses Marked + DOMPurify, KaTeX, Shiki, collapsed thinking/tool sections, question navigation, sandboxed HTML/SVG previews and ZIP export.

The release manifest maps search-index records to independently compressed shard assets. The reader downloads only the shard for the selected conversation. Prose inherits `dir="auto"`; code is isolated LTR inside `bdi`.

## GitHub Pages operations

The Pages workflow builds and uploads `web/dist`. Repository Pages administration must be enabled by an owner under Settings → Pages → GitHub Actions. The deployment job is gated by the repository variable `PAGES_ENABLED=true`, because the connected GitHub integration cannot change repository administration settings.

## Security

Gitleaks scans reachable Git history with redacted reports. Five historical `generic-api-key` findings remain documented in `SECURITY-AUDIT.md`. The ETL tests representative high-entropy key patterns and rejects credential-bearing conversations. This does not revoke any exposed credential; any confirmed live value must be rotated at its issuer.
