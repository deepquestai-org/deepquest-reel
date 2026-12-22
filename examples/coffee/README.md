# Siphon → moka pot · 复刻四拍节奏

Both clips are edits of real footage. The reference is itself a short edit, not the entire source film. The shot choices were made by a human; the software handles the timeline, crop, captions, sound and export. There is no generated object replacement.

## Sources / 原片与许可

Download each **Original file** from Wikimedia Commons. Save them under the names below outside the repository. The video files are not part of the Skill.

| Name | Work and author | SHA-256 of the tested download |
| --- | --- | --- |
| `coffee.webm` | Coffee Circle, [How to brew Coffee using the laws of physics - with the Hario Syphon Technica](https://commons.wikimedia.org/wiki/File:How_to_brew_Coffee_using_the_laws_of_physics_-_with_the_Hario_Syphon_Technica.webm) · [original](https://www.youtube.com/watch?v=ArlEMEpmpyo) | `85c49f236372084fbe95400b8e6686dc76bcab3946bc2907419132196dc61bd5` |
| `moka.webm` | Shokuiku Cuisine, [Brew Coffee for Two with Moka Alessi and Peugeot Bresil Mill — ASMR Coffee Making](https://commons.wikimedia.org/wiki/File:Brewing_Coffee_with_Moka_Alessi_and_Peugeot_Bresil_Mill_-_ASMR_Coffee_Making.webm) · [original](https://www.youtube.com/watch?v=cEo86BFOlIg) | `c7416059f082eec0e406d5b4a4ed3c1d0d65af30a08e4dc874ffdc63a7d1062c` |

Both sources and our coffee comparison MP4 and GIF are under [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/), not the code license. We cut short excerpts, cropped them to portrait, resequenced, captioned and paired them. The comparison retains only the right-hand sound; the GIF is silent. No endorsement implied.

## Run / 复现

Follow the [video setup](../../README.md) first. From a source checkout, put both videos in `~/Movies/reel-coffee/`. For a ZIP or npx install download [reference.json](reference.json) and [cuts.json](cuts.json) separately and substitute their local paths.

```sh
work="$HOME/Movies/reel-coffee"
./reel remix "$work/siphon" "$work/coffee.webm" examples/coffee/reference.json
./reel analyze "$work/analysis" "$(find "$work/siphon/exports" -name video.mp4 -print -quit)" --skip-ocr --skip-asr
./reel remix "$work/moka" "$work/moka.webm" examples/coffee/cuts.json
```

`start` is the source time in seconds. `end` is the cumulative output time, not the end in the original film. `focus` selects the horizontal crop from left (0) to right (1). Captions describe actions; they are not a speech transcript.

| Output | Siphon source start | Moka source start | Beat |
| --- | ---: | ---: | --- |
| 0–1.5 | 4.65 | 31 | Grind / 磨豆 |
| 1.5–3.5 | 11.45 | 138 | Water / 注水 |
| 3.5–5.5 | 24.6 | 226.8 | Extraction / 萃取 |
| 5.5–8 | 59.5 | 263.5 | Finish / 收尾 |

Inspect each `exports/remix-cut-*/` directory for `video.mp4`, `captions.srt` and `quality.json`. Expected: 720×1280, 30 fps, 240 frames, audio and four subtitle entries. The two edits are separate; the [side-by-side presentation](https://github.com/deepquestai-org/deepquest-reel/releases/download/v1.2.0-rc.2/coffee-comparison.mp4) adds labels and a progress bar. The terminal animation uses short local filenames and condensed output, not wall-clock timing.
