# Open Archive

**An open, read-only archive of public AI conversations and implementation work.**

Open Archive is being rebuilt as a static, source-aware library. It does not connect to private accounts, recover deleted conversations, or fabricate example records. The interface is bilingual (Arabic/English), mobile-first, and designed to run from GitHub Pages.

## Architecture

- **Application:** Astro + TypeScript in `web/`.
- **Hosting target:** GitHub Pages only. No Vercel, Cloudflare Pages, Supabase, or external application database.
- **Data delivery:** versioned GitHub Releases. Compressed JSON conversation shards, a search index, a manifest, and SHA-256 checksums are published as release assets.
- **Repository:** source code, tests, schema, small provenance manifest, and documentation. Generated conversation shards are not committed to `main`.
- **ETL:** one canonical implementation in `scripts/etl/sync.py`. `run_sync.py` is only a compatibility entry point and contains no runtime monkey-patching.

## Source policy

| Source | Current status | License / handling |
|---|---|---|
| `allenai/WildChat-4.8M` | Allowlisted | ODC-BY-1.0; curated subset only |
| `NAIST-SE/DevGPT v10` | Allowlisted | CC-BY-4.0; metadata is checked before streaming |
| `sharechat-corpus/ShareChat` | Paused | CC-BY-NC-4.0; excluded pending separate license review |
| `anoynsharechat/sharechat` | Paused | CC-BY-NC-4.0; excluded pending separate license review |
| `TheChatArchive/TCA-004` | Paused | Mixed/non-commercial collection; excluded pending review |

The paused sources are hard-excluded by the canonical ETL and regression-tested. Their former generated output is retained in the `backup-v1` branch, not in the new `main` site tree. See [DATA-LICENSES.md](DATA-LICENSES.md).

## Data and releases

The previous generated snapshot was removed from the `main` Git tree: 60 JSON chunks and one generated search index (53,780,376 bytes). The small `site/data/archive/manifest.json` and `data/archive/conversation.schema.json` remain.

The previous data is still present in Git history and the backup branch; no history rewrite has been performed. Historical Gitleaks detections are documented in [SECURITY-AUDIT.md](SECURITY-AUDIT.md). The report records five `generic-api-key` detections without publishing any matched values.

To generate a new allowlisted snapshot and publish it as a GitHub Release, use **Actions → Publish curated archive data release → Run workflow** and explicitly confirm the release. The workflow refuses partial ETL output or any source outside the allowlist. It produces compressed shards, a search index, a manifest, and SHA-256 checksums.

## Astro application

The current Astro application includes:

- Arabic and English routes under `/ar/` and `/en/`.
- Neutral light/dark design tokens and a mobile-first bottom navigation.
- Release-backed search and local-only saved conversations.
- A read-only conversation reader with Markdown, KaTeX math, Shiki code highlighting, collapsible thinking/tool sections, question index, safe HTML/SVG preview, individual artifact downloads, and ZIP export.
- Logical CSS layout properties, automatic text direction for prose, and isolated LTR code rendering.

The interface intentionally displays no sample transcript. Until a data Release exists, archive-backed search and reading report that the release index is unavailable.

## GitHub Pages setup

The Pages workflow builds `web/` and uploads a Pages artifact. The repository's GitHub Pages setting must be enabled by an owner:

1. Open **Settings → Pages**.
2. Under **Build and deployment**, choose **GitHub Actions** as the source.
3. Set repository variable `PAGES_ENABLED` to `true` after enabling Pages.
4. Optionally set `PUBLIC_ARCHIVE_MANIFEST_URL`; otherwise the app reads `https://github.com/atr7a/ai-chats-archive/releases/latest/download/manifest.json`.

The connected GitHub integration cannot change repository Pages administration settings. The deployment job remains gated until `PAGES_ENABLED=true`.

## Local development

Requires Node.js 22+.

```bash
cd web
npm install
npm run check
npm run build
npm run preview
```

For the ETL and release packager, use Python 3.11+:

```bash
python -m pip install pyarrow "fsspec[http]" requests Unidecode aiohttp ijson
python -m unittest scripts.etl.test_etl -v
python scripts/etl/test_security.py
python scripts/etl/test_streaming_redaction.py
```

## Workflows

- `quality.yml`: Astro type/build checks, local mobile RTL/LTR viewport checks, ETL security/policy regressions, frontend checks, Arabic/English search tests, and source API smoke tests.
- `secret-audit.yml`: Gitleaks across reachable Git history with redacted report output.
- `sync-archive.yml`: manual only, requires explicit confirmation; generated chunks are not committed to Git.
- `release-archive.yml`: manual only, requires explicit confirmation; creates a versioned GitHub Release containing the allowlisted data assets.
- `pages.yml`: builds the Astro static site and deploys only after Pages is enabled and `PAGES_ENABLED=true`.

## License

The application source code is MIT-licensed. Dataset rights remain governed by each upstream source's license and terms; the MIT license does not relicense archive data. See [DATA-LICENSES.md](DATA-LICENSES.md).
