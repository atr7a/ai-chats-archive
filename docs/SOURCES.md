# Data sources and license policy

| Dataset | Current status | License / treatment |
|---|---|---|
| `allenai/WildChat-4.8M` | Allowlisted | ODC-BY-1.0; publish curated subset with attribution |
| `NAIST-SE/DevGPT v10` | Allowlisted | CC-BY-4.0; verify Zenodo metadata before reading |
| `sharechat-corpus/ShareChat` | Paused | CC-BY-NC-4.0; excluded pending separate review |
| `anoynsharechat/sharechat` | Paused | CC-BY-NC-4.0; excluded pending separate review |
| `TheChatArchive/TCA-004` | Paused | Mixed per-record / non-commercial collection; excluded pending review |

The current ETL allowlist contains only WildChat and DevGPT. The non-commercial override is fixed to false in the manual sync and release workflows. Paused source records must not enter the new search index, release shards or GitHub Pages build.

The source license of a dataset does not automatically grant rights to every embedded conversation, code sample, personal data item or third-party artifact. Unknown or incompatible licensing is excluded. The MIT license applies only to application source code, not archive data.

Original source-population counts are dataset-card metadata, not counts imported by Open Archive. Published counts must be generated from a completed ETL run and its manifest.
