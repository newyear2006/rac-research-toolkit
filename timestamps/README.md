# Checkpoint evidence

See [the procedure](../docs/timestamping.md). Keep each exact manifest and original receipt together; never edit a stamped manifest. Never store private research here. A pending receipt is not blockchain verification.

## 2026-12-20

- Source: manual workflow run [50691290419](https://github.com/newyear2006/rac-research-toolkit/actions/runs/50691290419), attempt 1.
- Toolkit: `0b45f2f21d2f7338f32b6d6e6c912b7e13bdeb62`; data: `a51c132cd2cb47cc71da0a760a5825fbc99e4b1e`.
- Manifest: [`checkpoint.json`](2026-12-20/checkpoint.json), SHA-256 `8c715bc23b2b2c3c63776b000058cd9066fdb98c66e237ed823fc9104f521b26`.
- Original calendar receipt: [`checkpoint.json.ots`](2026-12-20/checkpoint.json.ots); original inspection: [`ots-info.txt`](2026-12-20/ots-info.txt).
- Status at archival: four pending calendar attestations; manifest hash matches the receipt header. No independent Bitcoin verification. The later archival commit is not covered by this checkpoint.

Use the manual [upgrade workflow](../.github/workflows/timestamp-upgrade.yml) with checkpoint ID `2026-12-20`. It operates on a copy, never stamps a replacement manifest, and returns a report and receipt artifact. Preserve the original receipt; store any upgraded receipt separately after review. A Bitcoin attestation reported by the client still requires verification against an independently trusted Bitcoin node.
