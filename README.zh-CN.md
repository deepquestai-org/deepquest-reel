# Deepquest Reel · 用自己的素材复刻视频节奏

[English](README.md) · [安装包与校验值](https://github.com/deepquestai-org/deepquest-reel/releases/tag/v1.2.0-rc.4) · [Agent 提示词](https://deepquestai.org/start/#prompts) · [数据去向](SECURITY.md) · [参与改进](CONTRIBUTING.md)

拿一段参考视频，拆出节奏，换成自己有权使用的素材。可以先看配音分镜，也可以直接剪出竖屏短片。本地使用不需要账户、积分或模型密钥。

## 同样的八秒，从虹吸壶到摩卡壶

磨豆、注水、萃取、收尾。左边是参考剪辑，右边换了器具和实拍素材。人来挑选镜头，工具按同样的时间点裁切、加字幕、合成和检查音轨。**这是混剪复刻，不是 AI 自动换物。**

[![虹吸壶和摩卡壶，四拍同步对比](https://raw.githubusercontent.com/deepquestai-org/deepquest-reel/main/docs/coffee.gif)](https://github.com/deepquestai-org/deepquest-reel/releases/download/v1.2.0-rc.2/coffee-comparison.mp4)

[下载有声对比](https://github.com/deepquestai-org/deepquest-reel/releases/download/v1.2.0-rc.2/coffee-comparison.mp4) · [从原素材完整复现](https://github.com/deepquestai-org/deepquest-reel/tree/main/examples/coffee)

改编自 [Coffee Circle](https://commons.wikimedia.org/wiki/File:How_to_brew_Coffee_using_the_laws_of_physics_-_with_the_Hario_Syphon_Technica.webm) 和 [Shokuiku Cuisine](https://commons.wikimedia.org/wiki/File:Brewing_Coffee_with_Moka_Alessi_and_Peugeot_Bresil_Mill_-_ASMR_Coffee_Making.webm) 的实拍视频，按 [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/) 署名。重新选段、裁切、加字幕并同步并列；成片只保留右路原声，动图静音。原作者未为本项目背书。

## 选择你的 Agent

本机有 Node.js 20+ 和 npm 时，可指定版本安装。以 WorkBuddy 为例：

```sh
npx --yes --package=https://github.com/deepquestai-org/deepquest-reel/releases/download/v1.2.0-rc.4/deepquest-reel-1.2.0-rc.4.tgz deepquest-reel install --agent workbuddy
```

把最后的 `workbuddy` 换为下表参数。安装器只写入 Skill 文件，不修改模型配置，不登录，不自动下载 Python 环境。安装后重开会话，试着说：**「使用 deepquest-reel，先检查环境，把我的视频拆成镜头表。切点给我确认，全程本地处理。」**

| 客户端 | 参数 | 默认位置 |
| --- | --- | --- |
| 豆包办公 DoubaoWork | `doubao` | `~/DoubaoWork/skills` |
| WorkBuddy | `workbuddy` | `~/.workbuddy/skills` |
| DeepSeek Harness | `deepseek` | `~/.dsh/skills` |
| Codex / Claude Code | `codex` / `claude` | `~/.codex/skills` / `~/.claude/skills` |
| OpenClaw、CodeBuddy、Trae | `openclaw`、`codebuddy`、`trae` | 各自的 skills 目录 |
| 读取通用目录的客户端 | `shared`（默认） | `~/.agents/skills` |

- **其他 Agent**：把 `--agent workbuddy` 改为 `--dir /你的/skills目录`。也可核对 `SHA256SUMS` 后把 [reel-skill.zip](https://github.com/deepquestai-org/deepquest-reel/releases/download/v1.2.0-rc.4/reel-skill.zip) 解压到指定目录。
- **从 RC3 或 RC2 升级**：全程使用原来的目标目录。先运行 `npx --yes deepquest-reel@1.2.0-rc.3 status --agent workbuddy`（RC2 用户改为 `rc.2`），仅在显示 `installed` 时把 `status` 改为 `uninstall`，将旧版移至备份，再安装 RC4。若显示 `different`，请自行保留修改并将旧 Skill 移出原目录。不要删除工程或设备凭证。
- **一机多端**：将 `install --agent workbuddy` 改成 `list` 看目录。用 `install --agent detected --dry-run` 预览，确定所有目标都需要安装后再去掉 `--dry-run`。`status` 检查文件，`uninstall` 把未修改的安装移到备份目录。遇到本地改动会停止覆盖。
- **普通豆包、DeepSeek 等聊天窗口**：复制[分镜提示词](PROMPT.md)，只输出脚本、分镜和提示词。目录兼容不代表每一款客户端都能调用本机命令；实际剪辑还需要文件与终端权限。向第三方聊天服务发送素材前请检查隐私设置。

## 操作演示

![本地执行拆片和混剪命令的输出节选](https://raw.githubusercontent.com/deepquestai-org/deepquest-reel/main/docs/workflow.gif)

真实命令输出节选，动画时长不代表运行耗时。拆片给出候选切点，人工保留 1.5、3.5、5.5 秒。两张剪辑表和原片链接放在[示例目录](https://github.com/deepquestai-org/deepquest-reel/tree/main/examples/coffee)，不随安装器下载。

## 先做一次离线检查

进入已安装的 `deepquest-reel/` 目录，使用 Python 3.11 或更高版本：

```sh
python3 -B verify.py
./reel doctor
./reel plan --provider scenora --model seedance-2.0-fast-720p --resolution 720p --seconds 5 --prompt '窗边的咖啡杯，镜头缓慢推进。'
```

核对 `uploaded: false`、提示词、素材列表、请求编号和摘要。把“推进”改成“拉远”，摘要应改变。这不是 AI 成片。清单用于检查文件变化，不能证明发布者身份。

## 在对话里生成和取片

RC4 增加 Fox Ref2VA（文字或最多 4 张图，5–15 秒）与 Fox MiniMax I2V（恰好 1 张首帧，4–15 秒）。以在线目录为准，不需要用户提供供应商密钥。`./reel options --seconds 5 --resolution 720p` 可检查文字或多图模型；`./reel options --seconds 5 --resolution 768p --images 1` 可检查单图模型。Fox 需管理员核账，作品可先下载，核账前积分仍冻结，不自动重试。

可以对 Agent 说：“用 deepquest-reel 做一条 5 秒竖屏咖啡视频，预算 12 积分。先列模型，我选好再确认提示词。上传和扣分分开问我。完成后把视频发到这里。” 查单时说：“继续上次那条，只查原单，告诉我已等待多久，完成后下载，不重发。”

未配对可运行 `./reel options --offline --seconds 5`。配对后去掉 `--offline` 查看账户可选项。示例积分不是报价。`login` 默认不弹窗，首次授权仍须本人打开验证链接。提交现在必须带报价的 `--approval` 和已确认的 `--credits`，可加 `--max-credits`。`./reel follow 任务编号 --wait 60 --output ~/Movies/Reel` 仅查询原单；等待期间输出逐行进度，结束返回 JSON。超时可原样继续。完整流程见 [SKILL.md](SKILL.md)。[积分参考](https://deepquestai.org/start/#points) · [订单与流水](https://deepquestai.org/)。

## 在 Mac 上剪视频

另装 Python 3.12、FFmpeg 和 ffprobe。配音分镜需要系统中文语音 Tingting。安装依赖时会联网。工程请放在 Skill 目录之外：

```sh
python3.12 -m venv ~/.local/share/deepquest-reel/venv
~/.local/share/deepquest-reel/venv/bin/python -m pip install -r requirements.txt
./reel analyze ~/reel-demo ~/Movies/参考片.mp4 --skip-asr --skip-ocr
./reel outline ~/reel-demo ~/Pictures/商品.png --brand 我的品牌
```

查看 `~/reel-demo/reference/frames.jpg`，按 [SKILL.md](SKILL.md) 从 `story.draft.json` 写出 `story.json`，再执行 `./reel board ~/reel-demo --stage full`。没有素材时，执行 `python3 demo.py ~/reel-test`，在新目录用测试图生成 5 秒带配音和字幕的分镜。OCR 另需 Swift，语音识别需本地 Whisper 权重，链接下载需 yt-dlp。

云端生成仍在内测。`login` 由本人授权设备，`quote` 会上传确认过的内容，`submit` 另行确认积分。尚未开放自助购买。不要公开设备码、凭证或客户素材。

客户端采用 [Apache-2.0](LICENSE) 许可，示例实拍、外部工具和服务遵循各自条款。项目由 deepquestai.org 独立开发，与 DeepQuestAI / DeepStack 无关联。
