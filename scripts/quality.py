import re
from pathlib import Path

import numpy as np

from media import digest, ff, model_dir, probe, read, save


def pcm(movie):
    return np.frombuffer(ff('-i', movie, '-vn', '-ar', '16000', '-ac', '1', '-f', 'f32le', '-'), dtype='<f4')


def inspect(project, folder):
    from studio import check_voice, timestamp
    if not folder.is_relative_to(project / 'exports') or folder.parent != project / 'exports':
        raise ValueError('请提供本工程 exports 内的单个导出目录')
    export = read(folder / 'export.json')
    plan, result = export['plan'], export['result']
    movie = folder / 'video.mp4'
    info = probe(movie)
    sha = digest(movie)
    failures, warnings = [], []
    if sha != result['sha256']:
        failures.append('视频文件已变更')
    if (info['width'], info['height']) != (720, 1280) or abs(info['seconds'] - plan['seconds']) > .35:
        failures.append('画幅或时长不符')
    if not info['audio']:
        failures.append('音轨缺失')
    samples = pcm(movie) if info['audio'] else np.array([])
    srt = folder / 'captions.srt'
    blocks = srt.read_text().strip().split('\n\n') if srt.exists() else []
    if len(blocks) != len(plan['beats']):
        failures.append('字幕数量不符')
    previous = 0
    for number, beat in enumerate(plan['beats'], 1):
        start, end = beat['start'], beat['end']
        text = beat.get('caption', beat['line'])
        expected = [str(number), f'{timestamp(start, True)} --> {timestamp(end, True)}', text]
        if not previous <= start < end <= info['seconds'] + .05 or number > len(blocks) or blocks[number - 1].splitlines() != expected:
            failures.append(f'第 {number} 拍字幕或时间错误')
        previous = end
        segment = samples[round(start * 16000):round(end * 16000)]
        if not len(segment) or np.mean(segment ** 2) < 1e-6:
            failures.append(f'第 {number} 拍无有效音量')
        if re.search(r'\d+(?:\.\d+)?\s*元|[¥￥]|秒杀|团券|疗效|治愈|降血', text + beat['line']):
            warnings.append(f'第 {number} 拍含价格、促销或功效用词，需核实依据')
    for name, expected in plan.get('assets_sha256', {}).items():
        path = (project / name).resolve()
        if not path.is_relative_to(project) or not path.is_file() or digest(path) != expected:
            failures.append(f'素材缺失或哈希不符：{Path(name).name}')
    if plan.get('hybrid'):
        from hybrid import timeline
        if plan.get('inserts') != timeline(plan):
            failures.append('商品插入时间或顺序已改变')
    frames = np.frombuffer(ff('-xerror', '-i', movie, '-vf', 'fps=5,scale=64:96,format=gray',
                              '-f', 'rawvideo', '-'), dtype=np.uint8).reshape(-1, 64 * 96)
    black = np.where(frames.mean(axis=1) < 6)[0]
    if len(black):
        failures.append(f'疑似黑帧，首个样本 {black[0] / 5:.1f} 秒')
    speech, correlation = None, None
    board = result['mode'] == 'board'
    if not board:
        source = Path(result['source']).resolve()
        if not source.is_relative_to(project) or not source.is_file():
            warnings.append('原片不在工程内，未比对原声音轨')
        elif digest(source) != result.get('source_sha256'):
            warnings.append('原片哈希缺失或已变化，未比对原声音轨')
        elif info['audio']:
            original = pcm(source)
            count = min(len(samples), len(original))
            if count and samples[:count].std() and original[:count].std():
                correlation = round(float(np.corrcoef(samples[:count], original[:count])[0, 1]), 5)
            if correlation is None or correlation < .95:
                failures.append('输出与原声音轨不一致')
        if plan['stage'] == 'remix':
            warnings.append('混剪使用素材原声，字幕是编辑文案，不是语音转写。')
        elif info['audio'] and model_dir() and (model_dir() / 'model.bin').is_file():
            speech = check_voice(movie, plan)
            if speech['differences']:
                warnings.append('口播转写有差异，需核音：' + '；'.join(
                    f"{item['expected'] or '∅'} → {item['transcript'] or '∅'}" for item in speech['differences']))
        else:
            warnings.append('未完成本地口播核对')
    if plan.get('notice'):
        warnings.append(plan['notice'])
    if plan.get('hybrid') and not plan.get('host_image'):
        warnings.append('旧片混剪仅替换中段，首尾生成商品的标识仍须核实。')
    warnings.append('预演使用静态图和合成配音，不能验证成片人物动作、发音与口型。' if board else
                    '请人工核对人物、口型、商品数量、包装文字和标识。转写不能证明发音正确。')
    status = '技术未通过' if failures else '预演待确认' if board else '成片待复核'
    report = dict(status=status, technical_pass=not failures, sha256=sha, srt_sha256=digest(srt) if srt.exists() else None,
                  media=info, mode=result['mode'],
                  failures=failures, review=warnings, beats=len(plan['beats']), audio_correlation=correlation,
                  speech=speech, inserts=plan.get('inserts', []))
    save(folder / 'quality.json', report)
    lines = [f"# {plan['brand']} · {status}", '', '[视频](video.mp4) · [字幕](captions.srt) · [逐项数据](quality.json)', '',
             f"{info['width']}×{info['height']} · {info['seconds']} 秒 · {len(blocks)} 条字幕 · 黑帧抽样 5 帧/秒", '',
             '## 技术错误', *[f'- {item}' for item in failures or ['无']], '', '## 需确认', *[f'- {item}' for item in warnings]]
    for insert in report['inserts']:
        lines.append(f"- {insert['start']:g}–{insert['end']:g} 秒：{insert['label']}（本机商品图）")
    if (folder / 'frames.jpg').is_file():
        lines.extend(['', '![抽帧](frames.jpg)'])
    (folder / 'quality.md').write_text('\n'.join(lines) + '\n')
    return dict(status=status, technical_pass=not failures, failures=failures, review=warnings, report=str(folder / 'quality.md'))
