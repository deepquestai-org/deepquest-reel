# Deepquest Reel | Local-first video planning for agents

[简体中文](README.zh-CN.md) · [Security and data flow](SECURITY.md) · [Contribute](CONTRIBUTING.md) · [Apache-2.0](LICENSE)

Turn a reference clip into a shot plan. Inspect timing, captions, voice and the exact upload list **before** spending any credits. The local tools require neither an account nor a model API key. This is an independent project by the deepquestai.org team, not affiliated with DeepQuestAI / DeepStack.

**[Download v1.2.0-rc.1](https://github.com/deepquestai-org/deepquest-reel/releases/tag/v1.2.0-rc.1)** · Download `reel-skill.zip`, compare its SHA-256 with the release notes, unzip and enter `deepquest-reel/`. You can also use a clean source checkout. No npm installer is required. Run the following checks before installing as a Skill.

### First minute · offline, Python 3.11+

```sh
python3 -B verify.py
./reel doctor
./reel plan --provider scenora --model seedance-2.0-fast-720p --resolution 720p --seconds 5 --prompt 'A coffee cup by the window. Slow push in.'
```

Look for `uploaded: false`. Change one word: the SHA-256 changes. The request ID is new on each plan. This is a request preview, not generated footage. The checksum list detects file changes, not the identity of the publisher.

### Video workflow · macOS

Install FFmpeg/ffprobe, Python 3.12 and the Tingting voice. In this directory:

```sh
python3.12 -m venv ~/.local/share/deepquest-reel/venv
~/.local/share/deepquest-reel/venv/bin/python -m pip install -r requirements.txt
./reel analyze demo my-clip.mp4 --skip-asr --skip-ocr
./reel outline demo my-product.png --brand Studio
```

Use your own authorized inputs. Read `demo/reference/review.md`, fill `story.draft.json` as `story.json` following [SKILL.md](SKILL.md), then run `./reel board demo --stage full`. Optional: macOS Vision OCR with Swift, local Whisper weights for ASR, yt-dlp for permitted HTTPS sources. Copy the folder to your agent's skills directory only after review.

No footage? After installing dependencies, run `python3 demo.py` in a fresh directory on macOS. It uses an FFmpeg test pattern, two captions and system speech to build and check a five-second board, not AI footage.

### Scope and license

The cloud protocol is experimental and not publicly enabled in this release. `login` pairs a device; `quote` transfers the approved text and images to the service. `submit` is a separate credit-bearing operation when enabled. No credit checkout. No cloud backend or third-party templates included.

This client is licensed under [Apache-2.0](LICENSE). This does not grant access to hosted services. External tools, dependencies and input media retain their own terms. Review [SECURITY.md](SECURITY.md) before connecting an account.
