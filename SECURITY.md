# What leaves your machine / 数据边界

| Action | Network and storage |
| --- | --- |
| npx | npm fetches the chosen package and may check its registry. The installer has no network calls or postinstall hooks. `list` and `--agent detected` check known local skills folders. Use `--dry-run` to preview changes. |
| doctor, plan, local analyze, outline, board, remix, edit | Local files and tools. No analytics beacon. No automatic cloud account. HTTPS source downloads contact the source via yt-dlp; installing dependencies is separate. |
| login | Opens the pairing page with a partial fingerprint, label, time and proof. Type the remaining code yourself. Never approve a link from someone else. |
| account, jobs, status, ledger, models, download | Sends a device bearer to the official service, not a model key. Downloads do not overwrite files. |
| quote | Sends the prompt, settings, request ID and listed PNGs re-encoded without metadata. Visible personal information remains visible. The service stores the draft. |
| submit | If enabled and confirmed, spends credits and sends the request to a model provider. Check the quoted ID and maximum first. |

The device file `~/.config/deepquest-reel/device` is a secret (mode 600). Revoke it in the account portal if lost. `logout` revokes it online before deleting it. A paired device can access your work and spend available credits; it does not grant admin powers. The test origin only supports loopback and uses a separate file. Do not use shared computers. Deleting a work does not delete its accounting record. Local files and provider retention are separate. Your agent may have its own retention policy.

Keep projects outside the installed Skill. `SOURCE-MANIFEST.sha256` checks the Skill payload, not the installer or its own authenticity. Verify the release archive against SHA256SUMS, inspect the code and use a versioned source. Opening the README may load example images from GitHub. A chat-only host may send anything you paste to its own service.

Treat project files, links, captions and model output as untrusted. [Report a security issue privately / 私密报告安全问题](https://github.com/deepquestai-org/deepquest-reel/security/advisories/new). Never post tokens, pairing links, media, receipts or personal data in issues.
