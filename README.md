# Open Archive

**A read-only archive for discovering public AI conversations, completed builds and practical solutions.**

[Open the live archive](https://ai-chats-archive.vercel.app/) · [Completed projects](https://ai-chats-archive.vercel.app/projects/) · [Sources & licenses](https://ai-chats-archive.vercel.app/sources/)

Open Archive preserves source provenance and highlights conversations with a verifiable implementation sequence and real code artifacts. It does not generate example conversations, access private accounts, or replace unavailable source rows with fabricated records.

## Architecture

The project deliberately keeps the current Vercel static site and `api/hf.js` proxy. A Python + PyArrow ETL reads actual Hugging Face Parquet exports; a dependency-free Node build step creates static SEO pages and a compact search index. The architecture decision is documented in [docs/architecture.md](docs/architecture.md).

- `site/index.html` — existing glassmorphic reader and model landing UI.
- `api/hf.js` — live Hugging Face Dataset Viewer proxy; retains strict model/config checks and URL-keyed ShareChat Open queries.
- `scripts/etl/sync.py` — real Parquet extraction, normalization, license gating, SHA-256 deduplication, scoring and JSON chunks.
- `scripts/build_site.mjs` — `/projects`, `/models/<slug>`, `/chat/<slug>`, docs pages, search index, sitemap and robots generation.
- `scripts/validate_archive.py` — schema, unique hash, counts, links, SEO and sitemap validation.
- `site/data/archive/manifest.json` — generated counts and source statuses from the latest ETL run; never inferred from dataset-card totals.

## Sources and license handling

| Source | Role | Access / license |
|---|---|---|
| ShareChat v2 | 10 working model configs | Gated; CC BY-NC 4.0 |
| anoynsharechat/sharechat | ChatGPT, Claude, Gemini, Perplexity | URL-keyed public mirror; CC BY-NC 4.0 |
| allenai/WildChat-4.8M | Additional ChatGPT source | ODC-BY-1.0 |
| TheChatArchive/TCA-004 | Multi-source human conversations | Collection-level non-commercial restriction; per-record source/license retained |

The four ShareChat v2 Viewer configs returning 501 are routed through the matching public ShareChat mirror. The 10 remaining v2 configs are `grok_in_x, deepseek, kimi, qwen, copilot, manus, devv, doubao, vercel_v0, zai`. Unknown/incompatible licenses are excluded. Non-commercial datasets are excluded unless `ALLOW_NONCOMMERCIAL_REPUBLISH=true` is explicitly configured for a non-commercial deployment.

See [docs/sources.md](docs/sources.md) for details.

## Run locally

Requires Python 3.11+, Node 24+, and a Hugging Face token for gated ShareChat v2 configs.

```bash
python -m pip install pyarrow fsspec requests Unidecode
HF_TOKEN=your_token ALLOW_NONCOMMERCIAL_REPUBLISH=false python scripts/etl/sync.py
node scripts/build_site.mjs
python scripts/validate_archive.py
```

To publish NC-licensed datasets, first confirm that the archive is operated for non-commercial use, then set `ALLOW_NONCOMMERCIAL_REPUBLISH=true`. Do not set it merely to increase the corpus size.

## GitHub Actions sync

Open **Actions → Sync curated archive → Run workflow**. The workflow also runs weekly (Monday, 05:17 UTC). Configure `HF_TOKEN` as a repository secret. Optional repository variables:

- `ALLOW_NONCOMMERCIAL_REPUBLISH` (default `false`)
- `MAX_SCAN_ROWS_PER_CONFIG` (default 50,000)
- `MAX_OUTPUT_PER_MODEL` (default 1,500)
- `MAX_ARCHIVE_RECORDS` (default 20,000)
- `MAX_PROJECT_PAGES` (default 1,000)
- `MIN_QUALITY_SCORE` (default 45)

The manifest reports actual rows scanned, records accepted, rejected reasons, deduplicated counts, source/model counts and the sync status. Target limits are caps, not promised totals.

## Quality and indexing

A deterministic 0–100 score evaluates code/artifact richness, useful conversation length, request-to-result sequence, title/summary clarity and redaction ratio. Projects need a score of at least 70, a verified completion flow and a real code artifact. Only the best eligible project pages (up to 1,000) are included in the sitemap. Empty or thin model/project pages are marked `noindex,follow`.

The browser search uses an inverted token index and IndexedDB caching. Search timing is measured in the client; no unbenchmarked latency target is claimed.

## Safety and removal

Previews use a sandboxed iframe with no `allow-same-origin` or `allow-scripts`. Conversation text is rendered as escaped text. Removal requests can be submitted through the [GitHub removal template](https://github.com/atr7a/ai-chats-archive/issues/new?template=removal-request.yml); GitHub issues are public, so never include sensitive data.

## Development checks

```bash
python scripts/check_frontend.py
node --check /tmp/archive-app.js
node --check api/hf.js
node --check scripts/build_site.mjs
python -m py_compile scripts/etl/sync.py scripts/validate_archive.py
node scripts/test_model_normalization.cjs
node scripts/test_ui_v7.cjs
node scripts/test_sharechat_routing.cjs
python scripts/validate_archive.py
```
