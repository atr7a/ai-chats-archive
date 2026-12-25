# Architecture decision: static archive + deterministic build pipeline

**Status:** Adopted  
**Date:** 2026-12-25  
**Decision:** Keep the existing Vercel static site and api/hf.js; add a deterministic Python Parquet ETL and a dependency-free Node pre-render/build step. Do not migrate to Astro in this release.

## Why this is the lowest-risk fit

The repository currently deploys a static site/ directory with a small serverless read proxy in api/hf.js. Its reader contains verified model normalization, URL-keyed ShareChat Open grouping, official logos, the five-control reader toolbar, mobile drawer behavior and RTL/LTR fixes. There is no existing Astro application or Node bundler. A framework migration would touch routing, build output and the reader while adding little benefit to a mostly static reference archive.

The adopted flow is:

1. GitHub Actions resolves the Hugging Face Dataset Viewer /parquet manifest for approved source/config/split tuples.
2. Python + PyArrow + fsspec read Parquet row groups, normalize messages, preserve source/license provenance, score quality, reject unsafe/unredistributable records and deduplicate by SHA-256.
3. The ETL writes versioned JSON chunks and a measured manifest under site/data/archive/.
4. A Node build script reads only those generated chunks and pre-renders /projects, /models/<slug>, and up to 1,000 real completed-project pages at /chat/<slug>. It also builds a compact inverted search index, canonical metadata, JSON-LD, robots and sitemap.
5. A validator checks schema, content-hash uniqueness, internal links, indexable page content and sitemap/robots consistency.
6. GitHub Actions commits generated static output to main; Vercel deploys the static site. The existing live API remains available for records not present in the curated snapshot.

## Data and licensing boundaries

- The 10 working ShareChat v2 configs are grok_in_x, deepseek, kimi, qwen, copilot, manus, devv, doubao, vercel_v0, zai.
- ChatGPT, Claude, Gemini and Perplexity use anoynsharechat/sharechat; ShareChat Open conversations are keyed by their original url, never by a fabricated conversation ID.
- WildChat-4.8M is an additional ChatGPT source.
- TCA-004 records retain their per-record source provenance and license. Its collection-level non-commercial restriction is honored.
- CC BY-NC/TCA-004 non-commercial material is excluded unless the GitHub Actions variable ALLOW_NONCOMMERCIAL_REPUBLISH=true explicitly confirms the site is operated for non-commercial use. Unknown or incompatible licenses are excluded, not silently relicensed.
- Missing or inaccessible sources are reported in the manifest. Counts are never inferred from dataset card claims or target quotas.

## Quality, routes and indexing

Only conversations passing the ETL's deterministic quality floor enter published chunks. A page is marked indexable only when it is a completed project, has quality >= 70, has a substantive extractive summary and is selected in the top 1,000 completed projects. Other records are not generated as SEO pages. Empty categories/models are noindex,follow.

## Search and caching

The build emits a compact token-to-document inverted index. The browser performs token intersection and quality ranking in memory, with an IndexedDB cache for the downloaded index and search results. No external search service or runtime database is required at this stage. The design intentionally does not claim a measured <50 ms SLA until the actual generated corpus is benchmarked.

## Operations

- Manual: GitHub Actions → Sync curated archive → Run workflow.
- Scheduled: weekly on Monday (UTC).
- Required secret for gated ShareChat v2: HF_TOKEN.
- Optional repository variable: ALLOW_NONCOMMERCIAL_REPUBLISH=true only after confirming the service is non-commercial.
- Environment caps (scan rows, bytes, per-model output and project pages) are explicit workflow variables and are recorded in the manifest.
- Generated counts and source statuses are published from the run output only.
