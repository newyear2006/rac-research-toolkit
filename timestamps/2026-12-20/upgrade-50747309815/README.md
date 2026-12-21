# OpenTimestamps upgrade — 2026-12-20 checkpoint

Source: [workflow run 50747309815](https://github.com/newyear2006/rac-research-toolkit/actions/runs/50747309815).

The original checkpoint and pending receipt in the parent directory remain unchanged. The upgraded receipt in this directory is a byte-for-byte copy of the successful workflow artifact. The workflow reports exit code 0, responses from four calendars, and BitcoinBlockHeaderAttestation entries at heights 980988, 981000 and 981017. Independent verification against a trusted Bitcoin node has NOT been performed. No assertion about block times or authorship is made.

The original manifest SHA-256 is `8c715bc23b2b2c3c63776b000058cd9066fdb98c66e237ed823fc9104f521b26`. Both receipt headers refer to this hash. To verify, copy `../checkpoint.json` and this directory's `checkpoint.json.ots` into a temporary directory, preserving both filenames, and use the official OpenTimestamps client with a configured trusted Bitcoin node (`ots verify checkpoint.json.ots`). Do not restamp the original manifest. Do not edit the evidence files. Record independent verification separately.

The licensed application build `0b45f2f21d2f7338f32b6d6e6c912b7e13bdeb62` passed Chromium full and fixture and Firefox fixture in [run 50691445100](https://github.com/newyear2006/rac-research-toolkit/actions/runs/50691445100). The public Pages probe reported the same build and HTTP 206 for the same-origin catalogue ZIP range; direct cross-origin GitHub release downloads still fail. This is regression and deployment evidence, not an independent legal review or direct click test of all license links. Next: v0.3.3g.2 Historical Image Treemap with local synthetic images, external media requests disabled.

## SHA-256 of archived upgrade evidence

- `checkpoint.json.ots`: `f9538b45b9847892c06550f520ee76c88b5d308381a7bca2fe3d01f66a8b1ebf`
- `manifest-sha256.txt`: `c7942873869e23f4015e48699f5a58fd6265d606654ebbe9b99dfdfda7607147`
- `ots-info-after.txt`: `de6cbd4eaed25af718d1b18c29c3b87c999104ffcbf464a2e02ec5cbeb69a25e`
- `status.txt`: `1b2d70aad1a28d69d2f695b817262cb08c388614f71c06fda5a34e81d293626d`
- `upgrade-exit-code.txt`: `9a271f2a916b0b6ee6cecb2426f0b3206ef074578be55d9bc94f6f3fe3ab86aa`
- `upgrade.log`: `025a7a986dac4f3bb62ad9667ed272a01548884400504957db752b3dd481bbb6`
