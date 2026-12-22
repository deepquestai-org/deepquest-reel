import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import imageio_ffmpeg
import numpy as np


ENGINE = imageio_ffmpeg.get_ffmpeg_exe()
RUNTIME = Path.home() / '.local/share/reel-remake'


def save(target, value):
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile('w', dir=target.parent, delete=False) as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(handle.name, target)


def read(target):
    return json.loads(target.read_text(encoding='utf-8'))


def digest(source):
    with source.open('rb') as handle:
        return hashlib.file_digest(handle, 'sha256').hexdigest()


def ff(*args, cwd=None):
    return subprocess.check_output([ENGINE, '-nostdin', '-v', 'error', '-y', *args], cwd=cwd)


def probe(source):
    data = json.loads(subprocess.check_output(['ffprobe', '-v', 'error', '-show_streams',
                                               '-show_format', '-of', 'json', source]))
    stream = next((item for item in data['streams'] if item['codec_type'] == 'video'), None)
    if not stream:
        raise ValueError('没有视频画面')
    return {'seconds': round(float(data['format']['duration']), 3), 'width': stream['width'],
            'height': stream['height'], 'fps': stream['avg_frame_rate'],
            'audio': any(item['codec_type'] == 'audio' for item in data['streams'])}


def model_dir():
    folder = os.getenv('REEL_WHISPER_DIR')
    if folder:
        return Path(folder).expanduser()
    snapshots = Path.home() / '.cache/huggingface/hub/models--Systran--faster-whisper-base/snapshots'
    return next((item.parent for item in snapshots.glob('*/model.bin') if item.is_file()), None)


def transcript(source, language):
    from faster_whisper import WhisperModel
    folder = model_dir()
    if not folder:
        raise ValueError('未发现 Whisper 权重，请设置 REEL_WHISPER_DIR 或使用 --skip-asr')
    recognizer = WhisperModel(str(folder), device='cpu', compute_type='int8', local_files_only=True)
    pcm = ff('-i', source, '-vn', '-ar', '16000', '-ac', '1', '-f', 'f32le', '-')
    segments, info = recognizer.transcribe(np.frombuffer(pcm, dtype='<f4').copy(),
                                          language=language, word_timestamps=True,
                                          condition_on_previous_text=False)
    words = [{'start': round(word.start, 3), 'end': round(word.end, 3), 'text': word.word,
              'score': round(word.probability, 3)} for segment in segments for word in segment.words]
    return {'language': info.language, 'words': words, 'text': ''.join(word['text'] for word in words)}


def contact(source, output, seconds):
    interval = seconds / 12
    ff('-i', source, '-vf', f'fps={1 / interval:.6f}:round=up,scale=240:390:force_original_aspect_ratio=decrease,'
       'pad=240:390:(ow-iw)/2:(oh-ih)/2:color=0x171717,tile=4x3:padding=3:color=0x171717',
       '-frames:v', '1', '-q:v', '2', output)


def cuts(source, seconds):
    raw = ff('-i', source, '-vf', 'fps=10,scale=96:96,format=gray', '-f', 'rawvideo', '-')
    frames = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 96, 96).astype(np.float32)
    delta = np.abs(np.diff(frames, axis=0)).mean(axis=(1, 2))
    threshold = max(12, np.percentile(delta, 85) * 1.4)
    peaks = []
    for index in np.argsort(-delta):
        moment = round((int(index) + 1) / 10, 1)
        if delta[index] < threshold:
            break
        if min(moment, seconds - moment) > .4 and all(abs(moment - other) >= .6 for other in peaks):
            peaks.append(moment)
    return sorted(peaks)


def captions(source, folder, seconds):
    swift = Path(__file__).with_name('vision.swift')
    executable = RUNTIME / ('vision-' + digest(swift)[:12])
    if not executable.exists():
        RUNTIME.mkdir(parents=True, exist_ok=True)
        subprocess.run(['swiftc', swift, '-o', executable], check=True)
    with tempfile.TemporaryDirectory(dir=folder) as temporary:
        ff('-i', source, '-vf', 'fps=5,scale=min(800\\,iw):-2', '-q:v', '2', Path(temporary) / '%05d.jpg')
        lines = subprocess.check_output([executable, temporary], text=True).splitlines()
    scans = [json.loads(line) for line in lines]
    save(folder / 'ocr.json', scans)
    beats = []
    for index, scan in enumerate(scans):
        choices = [item for item in scan if .36 < item['top'] < .88 and item['height'] >= .022]
        if not choices:
            continue
        text = max(choices, key=lambda item: item['height'] * (item['score'] + .3))['text'].strip()
        now = index / 5
        if beats and re.sub(r'\W', '', text) == re.sub(r'\W', '', beats[-1]['text']) and now - beats[-1]['end'] < .41:
            beats[-1]['end'] = min(seconds, round(now + .2, 2))
            beats[-1]['samples'] += 1
        else:
            beats.append({'start': now, 'end': min(seconds, round(now + .2, 2)), 'text': text, 'samples': 1})
    return [beat for beat in beats if beat['samples'] >= 2]


def analyze(args):
    folder = args.project / 'reference'
    folder.mkdir(parents=True, exist_ok=True)
    if args.source.startswith('https://'):
        if not shutil.which('yt-dlp'):
            raise ValueError('没有安装 yt-dlp，请提供本地原片')
        with tempfile.TemporaryDirectory(dir=folder) as temporary:
            result = subprocess.check_output(['yt-dlp', '--ignore-config', '--no-playlist', '--max-filesize',
                '250M', '--no-progress', '--print', 'after_move:filepath', '-o', temporary + '/input.%(ext)s',
                '--', args.source], text=True).strip()
            original = Path(result)
            source = folder / original.name
            if source.exists() and digest(original) != digest(source):
                raise ValueError('请为新参考片选择独立工程')
            shutil.copyfile(original, source)
    else:
        source = Path(args.source).expanduser().resolve(strict=True)
    media = probe(source)
    seconds = media['seconds']
    if not 1 <= seconds <= 180:
        raise ValueError('拆解范围为 1 至 180 秒，请先选取参考片段')
    fingerprint = digest(source)
    report = folder / 'analysis.json'
    if report.exists() and read(report)['sha256'] != fingerprint:
        raise ValueError('请为新参考片选择独立工程')
    contact(source, folder / 'frames.jpg', seconds)
    peaks = cuts(source, seconds)
    spoken = transcript(source, args.language) if media['audio'] and not args.skip_asr else None
    beats = None if args.skip_ocr else captions(source, folder, seconds)
    save(report, dict(media, source=str(source), sha256=fingerprint, changes=peaks, speech=spoken, captions=beats))
    summary = [f'# 参考片拆解 · {seconds:g} 秒', '', '![每格依时间顺序抽样](frames.jpg)', '',
               f'画面变化候选（秒） {peaks}，快速动作也可能触发。', '', '## 口播初稿', '',
               spoken['text'] if spoken else '未转写', '', '## 字幕候选', '']
    summary.extend(f"- {beat['start']:.1f}–{beat['end']:.1f} 秒　{beat['text']}" for beat in beats or [])
    (folder / 'review.md').write_text('\n'.join(summary) + '\n')
    return dict(media, changes=peaks, captions=len(beats) if beats is not None else None, report=str(report))
