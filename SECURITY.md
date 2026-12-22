# What leaves your machine / 数据边界

| Action | Network and storage |
| --- | --- |
| doctor, plan, local analyze, outline, board, edit | Local files and tools. No analytics beacon. No automatic cloud account. HTTPS source downloads contact the source via yt-dlp; installing dependencies is separate. |
| login | Opens the pairing page with a partial fingerprint, label, time and proof. Type the remaining code yourself. Never approve a link from someone else. |
| account, jobs, status, ledger, models, download | Sends a device bearer to the official service, not a model key. Downloads do not overwrite files. |
| quote | Sends the prompt, settings, request ID and listed PNGs re-encoded without metadata. Visible personal information remains visible. The service stores the draft. |
| submit | If enabled and confirmed, spends credits and sends the request to a model provider. Check the quoted ID and maximum first. |

The device file `~/.config/deepquest-reel/device` is a secret (mode 600). Revoke it in the account portal if lost. `logout` revokes it online before deleting it. A paired device can access your work and spend available credits; it does not grant admin powers. The test origin only supports loopback and uses a separate file. Do not use shared computers. Deleting a work does not delete its accounting record. Local files and provider retention are separate. Your agent may have its own retention policy.

Treat project files, links, captions and model output as untrusted. [Report a security issue privately / 私密报告安全问题](https://github.com/deepquestai-org/deepquest-reel/security/advisories/new). Never post tokens, pairing links, media, receipts or personal data in issues.
