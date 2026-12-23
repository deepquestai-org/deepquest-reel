# Deepquest Reel

**Recreate the rhythm of a reference video with your own footage.** An open-source Agent Skill for shot analysis, narrated storyboards and local video editing. No account or model key required for local work.

[简体中文](README.zh-CN.md) · [Install](#install) · [Agent prompts](https://deepquestai.org/start/#prompts) · [Privacy](SECURITY.md) · [Release & checksums](https://github.com/deepquestai-org/deepquest-reel/releases/tag/v1.2.0-rc.4)

## One edit, two ways to brew coffee

Grind → add water → extract → finish. The left cut sets the pace. The right cut uses different footage, with the same four beats over eight seconds. We selected the takes by hand. Reel cropped, timed, captioned and exported both videos locally. **No generative object replacement.**

[![Siphon reference and moka pot remix, side by side](https://raw.githubusercontent.com/deepquestai-org/deepquest-reel/main/docs/coffee.gif)](https://github.com/deepquestai-org/deepquest-reel/releases/download/v1.2.0-rc.2/coffee-comparison.mp4)

[Download with sound](https://github.com/deepquestai-org/deepquest-reel/releases/download/v1.2.0-rc.2/coffee-comparison.mp4) · Adapted from [Coffee Circle](https://commons.wikimedia.org/wiki/File:How_to_brew_Coffee_using_the_laws_of_physics_-_with_the_Hario_Syphon_Technica.webm) and [Shokuiku Cuisine](https://commons.wikimedia.org/wiki/File:Brewing_Coffee_with_Moka_Alessi_and_Peugeot_Bresil_Mill_-_ASMR_Coffee_Making.webm), [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/). Recut, reframed, captioned and paired; right audio only, GIF muted. No endorsement implied.

## Install

Node.js 20+ and npm. This pinned release installs the Skill only. No postinstall hooks, model calls or automatic Python downloads.

```sh
npx --yes --package=https://github.com/deepquestai-org/deepquest-reel/releases/download/v1.2.0-rc.4/deepquest-reel-1.2.0-rc.4.tgz deepquest-reel install --agent workbuddy
```

Replace `workbuddy` with one of these targets. Restart your agent or start a fresh session. Try: **“Use deepquest-reel. Run doctor, break my clip into shots and show me the cut points before editing. Keep everything local.”**

| Host | Target | Default skills directory |
| --- | --- | --- |
| WorkBuddy | `workbuddy` | `~/.workbuddy/skills` |
| DoubaoWork / 豆包办公 | `doubao` | `~/DoubaoWork/skills` |
| DeepSeek Harness | `deepseek` | `~/.dsh/skills` |
| Codex / Claude Code | `codex` / `claude` | `~/.codex/skills` / `~/.claude/skills` |
| OpenClaw / CodeBuddy / Trae | `openclaw` / `codebuddy` / `trae` | respective local skills directories |
| Hosts reading shared Agent Skills | `shared` (default) | `~/.agents/skills` |
| Other file-based hosts | use `--dir /path/to/skills` instead | choose the parent directory |

Directory compatibility is not proof a particular app can run shell commands. Use `list` in place of `install --agent workbuddy` to see known paths. `install --agent detected --dry-run` previews existing directories; remove `--dry-run` only if you want all those destinations. For manual installation verify and extract [reel-skill.zip](https://github.com/deepquestai-org/deepquest-reel/releases/download/v1.2.0-rc.4/reel-skill.zip) into your skills directory.

**Upgrading from RC3 or RC2?** Use the original destination. Run `npx --yes deepquest-reel@1.2.0-rc.3 status --agent workbuddy` (use `rc.2` for RC2). Only if it reports `installed`, replace `status` with `uninstall` to move the unchanged copy to a backup, then install RC4. If it reports `different`, preserve local changes and move the old Skill outside the skills folder yourself. Do not remove your projects or device credentials.

**Chat only?** Copy [the planning prompt](PROMPT.md) into Doubao, DeepSeek or another chat. It produces a shot list and script, not video files. Check that service's privacy policy before sharing content.

## See what ran

![Animated excerpts of the real local analyze and remix commands](https://raw.githubusercontent.com/deepquestai-org/deepquest-reel/main/docs/workflow.gif)

Actual command excerpts, condensed for readability. Candidate cuts are suggestions. We kept 1.5, 3.5 and 5.5 seconds. [Both edit lists, source links and commands](https://github.com/deepquestai-org/deepquest-reel/tree/main/examples/coffee) are available separately from the lightweight installer.

### Offline check · Python 3.11+

From the installed `deepquest-reel/` directory:

```sh
python3 -B verify.py
./reel doctor
./reel plan --provider scenora --model seedance-2.0-fast-720p --resolution 720p --seconds 5 --prompt 'A coffee cup by the window. Slow push in.'
```

Look for `uploaded: false`. Change one word and the SHA-256 changes. This is a request preview, not generated footage. The checksum list detects file changes, not the identity of the publisher.

### Video workflow · tested on macOS

Install Python 3.12, FFmpeg and ffprobe. Narrated boards also use the macOS Tingting voice. Run these from the Skill directory and keep projects outside it:

```sh
python3.12 -m venv ~/.local/share/deepquest-reel/venv
~/.local/share/deepquest-reel/venv/bin/python -m pip install -r requirements.txt
./reel analyze ~/reel-demo ~/Movies/my-clip.mp4 --skip-asr --skip-ocr
./reel outline ~/reel-demo ~/Pictures/product.png --brand Studio
```

Review `reference/review.md`, complete `story.draft.json` as `story.json` following [SKILL.md](SKILL.md), then run `./reel board ~/reel-demo --stage full`. OCR needs Swift; ASR needs local Whisper weights. Permitted URL downloads require yt-dlp. No footage? Run `python3 demo.py ~/reel-test` with a new destination for a five-second test pattern with narration and subtitles.

## In-chat workflow

RC4 adds Fox Ref2VA (text or up to four images, 5–15 s) and Fox MiniMax I2V (one starting image, 4–15 s). Use `./reel options --seconds 5 --resolution 768p --images 1` to check the online catalog. No provider keys belong on the client. Fox videos can be downloaded while credits remain on hold for manual billing review. Do not resubmit pending orders.

Ask your agent: “Show models for a five-second vertical clip up to 12 credits. Ask before uploading the prompt, then confirm the exact quote before spending. Track the original job and return the video here.” `./reel options --offline` reads reference estimates locally. Omit `--offline` to check the paired account. Pairing no longer launches a browser by default. Submission requires the quoted `--approval`, exact `--credits` and explicit confirmation. `./reel follow JOB_ID --wait 60 --output ./delivery` only checks the original order and retrieves the finished media. See [credit estimates](https://deepquestai.org/start/#points) or [account history](https://deepquestai.org/) if needed.

## Scope and license

Cloud generation is in beta. `login` pairs a device; `quote` uploads approved text and images; `submit` is a separate credit-bearing operation. No credit checkout. [Security](SECURITY.md) · [Contributing](CONTRIBUTING.md).

[Apache-2.0](LICENSE) covers this client, not example footage, external tools or hosted services. Independent project by the deepquestai.org team. Not affiliated with DeepQuestAI / DeepStack.
