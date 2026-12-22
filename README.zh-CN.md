# Deepquest Reel · 让视频生成前的决定看得见

[English](README.md) · [数据去向](SECURITY.md) · [参与改进](CONTRIBUTING.md)

先拆节奏、改脚本、看配音分镜，再决定要不要上传、花多少积分。这个候选包包含本地客户端和测试，不包含模型服务、运营后台或用户作品。项目由 deepquestai.org 独立开发，与 DeepQuestAI / DeepStack 无关联。

**[下载 v1.2.0-rc.1](https://github.com/deepquestai-org/deepquest-reel/releases/tag/v1.2.0-rc.1)** · 选择 `reel-skill.zip`，对照发布说明验证 SHA-256，解压后进入 `deepquest-reel/`；也可直接使用完整源码目录。无须安装 npm 包。

## 先试一次，不登录、不联网

在解压目录中使用 Python 3.11 或更高版本：

```sh
python3 -B verify.py
./reel doctor
./reel plan --provider scenora --model seedance-2.0-fast-720p --resolution 720p --seconds 5 --prompt '窗边的咖啡杯，镜头缓慢推进。'
```

核对 `uploaded: false`、提示词、素材列表、请求编号和摘要。把“推进”改成“拉远”，摘要应改变。这不是 AI 成片。清单可用于检查文件变化，不能证明发布者身份。

## 用自己的素材跑一次

在 Mac 安装 Python 3.12、FFmpeg（含 ffprobe）、系统中文语音 Tingting。安装依赖时会联网。推荐在解压目录运行：

```sh
python3.12 -m venv ~/.local/share/deepquest-reel/venv
~/.local/share/deepquest-reel/venv/bin/python -m pip install -r requirements.txt
./reel analyze demo 参考片.mp4 --skip-asr --skip-ocr
./reel outline demo 商品.png --brand 我的品牌
```

没有素材时，装好依赖后执行 `python3 demo.py`，会在新目录 `reel-demo` 用 FFmpeg 测试图跑完拆片、两拍配音、字幕和质量检查，输出 5 秒分镜。再次运行须换新目录，例如 `python3 demo.py second-demo`。这不是生成效果示例。

看 `demo/reference/frames.jpg`，按 [SKILL.md](SKILL.md) 填写 `demo/story.json`，再执行 `./reel board demo --stage full`。使用本地素材时无须云端账号。OCR 另需 Swift，转写需本地 Whisper 权重 `REEL_WHISPER_DIR`，链接下载另需 yt-dlp。确认代码后可把目录放入 `~/.codex/skills/deepquest-reel/` 并重开会话，不覆盖已有安装。

云端协议仍在内测，本次发布不开放公共生成服务。仅本人发起 `login` 后，在官网核对设备并输入终端显示的码。`quote` 会上传已确认的内容，`submit` 另行确认积分。尚未开放自助购买。不要将设备码、凭证或未授权素材发给维护者。

本客户端采用 [Apache-2.0](LICENSE) 许可。开源许可不包含云端服务使用权，外部工具、依赖和素材遵循各自条款。
