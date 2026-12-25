# Source ledger — Open Archive

Last updated: 2026-12-25

This archive publishes only the curated records written by the latest successful GitHub Actions ETL run. The original corpus population is an upstream property; it is not the number of records stored by Open Archive.

| Source | Upstream volume (source-reported) | License / access | Adapter |
|---|---:|---|---|
| [DevGPT v10](https://zenodo.org/records/16392320) | 17,913 prompt/response pairs; 11,751 code snippets (not a unique-chat count) | CC-BY-4.0 | Zenodo ZIP read with HTTP Range; latest snapshot per source category |
| [ShareChat v2](https://huggingface.co/datasets/sharechat-corpus/ShareChat) | 264,823 conversations reported for the source | CC-BY-NC-4.0; gated | Only the ten working configurations are attempted |
| [anoynsharechat/sharechat](https://huggingface.co/datasets/anoynsharechat/sharechat) | Not stated in the source metadata | CC-BY-NC-4.0 | Conversation grouping uses r.url |
| [WildChat-4.8M](https://huggingface.co/datasets/allenai/WildChat-4.8M) | 3,199,860 conversations reported for the source release | ODC-BY-1.0 | Bounded Parquet range reads |
| [TCA-004](https://huggingface.co/datasets/TheChatArchive/TCA-004) | 227,192 conversations reported for the collection | Mixed row-level licenses; collection non-commercial | Only allowlisted row licenses are published |

## Counting rules

- rows_scanned is the number of upstream rows inspected in the current ETL run.
- published_unique_conversations is the number of selected, de-duplicated records actually written to the generated archive for that source.
- Original source population is shown separately and must never be described as imported records.
- DevGPT's prompt/response pair count is not equivalent to a unique-conversation count.
- Duplicate conversation content is removed using SHA-256 over normalized role/content pairs.

## License and privacy rules

- ShareChat v2 and anoynsharechat/sharechat are non-commercial-only. Publishing them here does not grant commercial reuse rights.
- TCA-004 is non-commercial at collection level and has per-record licenses. Unknown, incompatible, or unallowlisted record licenses are excluded.
- DevGPT v10 retains CC-BY-4.0 attribution; WildChat retains ODC-BY-1.0.
- Secret-like values are replaced in-place with [REDACTED_SECRET]; surrounding text, code, and conversation are retained.
- The workflow reads bounded source rows and streams DevGPT JSON from Zenodo using HTTP Range. It does not commit raw source archives.

The live /sources/ page is generated from the actual ETL manifest after each successful run and reports real per-source scans, accepted records and status.
