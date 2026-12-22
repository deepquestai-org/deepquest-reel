import difflib
import hashlib
import re
import subprocess
import tempfile
import wave
from copy import deepcopy
from pathlib import Path

from opencc import OpenCC

import hybrid
from media import ENGINE, contact, digest, ff, probe, read, save, transcript


def outline(project, args):
    import shutil
    reference = read(project / 'reference' / 'analysis.json')
    if not 1 <= len(args.images) <= 9:
        raise ValueError('请选择 1–9 张商品图')
    target = project / 'story.draft.json'
    if target.exists():
        raise ValueError('已有草稿，保留原稿，请编辑或另建工程')
    products = []
    for image in args.images:
        destination = project / 'products' / (digest(image)[:16] + image.suffix.lower())
        destination.parent.mkdir(exist_ok=True)
        if not destination.exists():
            shutil.copyfile(image, destination)
        products.append({'name': image.stem, 'detail': '', 'image': str(destination.relative_to(project))})
    seconds = min(15, max(4, round(reference['seconds'])))
    ratio = seconds / reference['seconds']
    points = [beat['end'] for beat in reference.get('captions') or []] or reference['changes']
    edges = [0, 4]
    for point in points:
        moment = round(point * ratio, 1)
        if min(abs(moment - other) for other in edges + [seconds]) >= 1.0:
            edges.append(moment)
    if len(edges) == 2 and seconds >= 7:
        edges.extend(range(2, seconds - 1, 2))
    edges = sorted(set(edges + [seconds]))
    beats = [{'end': end, 'image': index % len(products) + 1, 'line': '', 'action': ''}
             for index, end in enumerate(edges[1:])]
    save(target, {'brand': args.brand, 'title': '', 'direction': '', 'resolution': '480p', 'preview_end': 4,
                  'language': 'zh', 'products': products, 'beats': beats})
    return {'draft': str(target), 'beats': len(beats), 'seconds': seconds, 'review': '按参考节奏填写新商品信息与台词，保存为 story.json'}


def compile_plan(project, stage):
    spec = read(project / 'story.json')
    products = spec['products']
    if not 1 <= len(products) <= 9 or spec['resolution'] not in ('480p', '720p', '1080p'):
        raise ValueError('支持 1–9 张商品图，分辨率为 480p/720p/1080p')
    if not all(spec[key].strip() for key in ['brand', 'title', 'direction']):
        raise ValueError('请填写品牌、标题及创作方向')
    for product in products:
        if not product['name'].strip() or not product['detail'].strip():
            raise ValueError('商品名称和外观说明不能为空')
        if not (project / product['image']).resolve(strict=True).is_relative_to(project):
            raise ValueError('只允许工程目录内的商品图')
    end = 0
    for beat in spec['beats']:
        if not beat['action'].strip() or not end < beat['end'] or not beat['line'].strip() or len(beat['line']) > 32:
            raise ValueError('每拍截止秒数须递增，台词长度为 1–32 字符')
        if type(beat['image']) is not int or not 1 <= beat['image'] <= len(products):
            raise ValueError('image 应填商品图编号，从 1 开始')
        beat['start'] = end
        end = beat['end']
    seconds = spec['preview_end'] if stage == 'preview' else end
    if not isinstance(seconds, (int, float)) or not 4 <= seconds <= 15 or int(seconds) != seconds or seconds not in [item['end'] for item in spec['beats']]:
        raise ValueError('试片及整片须在 4–15 秒的整数拍尾结束')
    seconds = int(seconds)
    beats = [beat for beat in spec['beats'] if beat['end'] <= seconds]
    keyframes = spec.pop('frames_by_stage', {}).get(stage, [])
    reuse = spec.pop('reuse_by_stage', {}).get(stage, [])
    presenter = spec.pop('presenter', None)
    if spec.get('hybrid'):
        if keyframes or not presenter or spec.get('recipe') != 'hybrid-v1':
            raise ValueError('混合工程需独立主播照，不能混用关键帧')
        spec['host_image'] = presenter
        spec['assets_sha256'] = hybrid.assets(project, products, presenter)
    if keyframes:
        spec['keyframes'] = keyframes
        indexes = [item['beat'] for item in keyframes]
        if indexes[0] != 1 or sorted(set(indexes)) != indexes or indexes[-1] > len(beats):
            raise ValueError('关键帧与分镜不匹配')
        cues = {item['beat']: index for index, item in enumerate(keyframes, 1)}
        for number, frame in reuse:
            if number in cues or not 1 <= frame <= len(keyframes) or not indexes[frame - 1] < number <= len(beats):
                raise ValueError('复用须指定后续未绑定的拍号和已出现的图序号')
            cues[number] = frame
        for item in keyframes:
            if not (project / item['image']).resolve(strict=True).is_relative_to(project):
                raise ValueError('关键帧必须放在工程内')
        active = 1
        for number, beat in enumerate(beats, 1):
            active = cues.get(number, active)
            beat['frame'] = active
        descriptions = [f"图{index}对应第{item['beat']}拍的姿势" for index, item in enumerate(keyframes, 1)]
        descriptions += [f'第{number}拍回到图{frame}的姿势，动作连贯，不重复播放。' for number, frame in reuse]
        descriptions += [f"第{index}款：{item['detail']}" for index, item in enumerate(products, 1)]
    else:
        descriptions = [f"图{index} {item['name']}，{item['detail']}" for index, item in enumerate(products, 1)]
    scenes = [f"{beat['start']:g}–{beat['end']:g}秒 {beat['action']}，说“{beat['line']}”" for beat in beats]
    prompt = '\n'.join([spec['direction'], *descriptions, *scenes,
                        '保持商品颜色、数量、材质、标识和结构，人物全程一致，按顺序说出引号内台词，保留自然环境声，不生成画面文字。'])
    if spec.get('hybrid'):
        prompt = '\n'.join([spec['direction'].replace('图1', '参考照'), '图1 主播本人外观参考。全程空手，不拿商品，不出现道具、包装、价格或字幕。',
                            '固定镜头，只有这位主播按顺序用自然普通话完整说出引号内台词，嘴型同步，句间稍停，不要旁白、音乐或额外话语。', *scenes])
    if len(prompt) > 1000:
        raise ValueError('请精简分镜说明，当前提示词超过本工具设定的 1000 字符')
    return dict(spec, beats=beats, seconds=seconds, prompt=prompt, stage=stage)


def timestamp(seconds, srt=False):
    scale = 1000 if srt else 100
    total, fraction = divmod(round(seconds * scale), scale)
    minutes, second = divmod(total, 60)
    suffix = f',{fraction:03d}' if srt else f'.{fraction:02d}'
    return f'00:{minutes:02d}:{second:02d}' + suffix


def subtitles(plan, folder, board):
    header = '''[Script Info]
ScriptType: v4.00+
PlayResX: 720
PlayResY: 1280
WrapStyle: 0
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Speech,Hiragino Sans GB,52,&H00FFFFFF,&H000000FF,&H00261C10,&H55000000,-1,0,0,0,100,100,1,0,1,3,1,2,42,42,282,1
Style: Brand,Hiragino Sans GB,28,&H00FFFFFF,&H000000FF,&H00322616,&H00000000,-1,0,0,0,100,100,2,0,1,0,0,7,48,48,53,1
Style: Head,Hiragino Sans GB,53,&H00FFFFFF,&H000000FF,&H00322616,&H00000000,-1,0,0,0,100,100,2,0,1,0,0,7,48,48,110,1
Style: Meta,Hiragino Sans GB,27,&H00322616,&H000000FF,&H00FFFFFF,&H00000000,0,0,0,0,100,100,1,0,1,0,0,7,48,48,935,1
Style: Note,Hiragino Sans GB,23,&H00FFFFFF,&H000000FF,&H00261C10,&H00000000,0,0,0,0,100,100,1,0,1,1,0,2,30,30,92,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
'''
    events = []
    srt = []

    def line(style, text, start, stop, position=''):
        clean = re.sub(r'[{}\\\r\n]', '', text)
        events.append(f'Dialogue: 0,{timestamp(start)},{timestamp(stop)},{style},,0,0,0,,{position}{clean}')

    for index, beat in enumerate(plan['beats'], 1):
        start, stop = beat['start'], beat['end']
        text = beat.get('caption', beat['line'])
        srt.append(f'{index}\n{timestamp(start, True)} --> {timestamp(stop, True)}\n{text}\n')
        if plan.get('hybrid'):
            line('Speech', text, start, stop, r'{\an5\pos(360,1072)}')
        elif board and not plan.get('keyframes'):
            name = '  /  '.join(item['name'] for item in plan['products']) if beat.get('focus') == 'pair' else plan['products'][beat['image'] - 1]['name']
            line('Meta', name, start, stop)
            line('Speech', text, start, stop, r'{\an5\pos(360,1084)\bord0\shad0}')
        else:
            line('Speech', text, start, stop)
    if board and not plan.get('keyframes') and not plan.get('hybrid'):
        line('Brand', plan['brand'], 0, plan['seconds'])
        line('Head', plan['title'], 0, plan['seconds'])
    for insert in plan.get('inserts', []):
        line('Speech', insert['label'], insert['start'], insert['end'], r'{\an5\pos(360,131)\fs40\1c&HD6F4FF&}')
    note = ('分镜预演 · 本地合成配音' if board else '剪辑样片') + ('  /  ' + plan['notice'] if plan.get('notice') else '')
    line('Note', note, 0, plan['seconds'])
    (folder / 'captions.ass').write_text(header + '\n'.join(events) + '\n')
    (folder / 'captions.srt').write_text('\n'.join(srt))


def storyboard(project, plan, folder, temporary):
    width, height, rate = 720, 1280, 30
    segments = []
    narration(plan, temporary)
    if plan.get('hybrid'):
        hybrid.compose(project, plan, folder, voice=temporary / 'voice.wav')
        return
    for index, beat in enumerate(plan['beats']):
        segments.append(f"file 'part-{index}.mp4'")
        board_segment(project, plan, beat, temporary / f'part-{index}.mp4', rate)
    (temporary / 'parts.txt').write_text('\n'.join(segments) + '\n')
    filters = (f'pad={width}:{height}:0:200:color=0x122537,drawbox=x=0:y=920:w=720:h=69:color=0xE1F4ED:t=fill,'
               'drawbox=x=48:y=94:w=64:h=4:color=0x91EACB:t=fill,ass=captions.ass')
    if plan.get('keyframes'):
        filters = 'ass=captions.ass'
    ff('-f', 'concat', '-i', temporary / 'parts.txt', '-i', temporary / 'voice.wav', '-vf', filters,
       '-c:v', 'libx264', '-crf', '17', '-c:a', 'aac', '-b:a', '160k', '-movflags', '+faststart', 'video.mp4', cwd=folder)


def board_segment(project, plan, beat, movie, rate):
    product = plan['keyframes'][beat['frame'] - 1] if plan.get('keyframes') else plan['products'][beat['image'] - 1]
    source = (project / product['image']).resolve(strict=True)
    if not source.is_relative_to(project):
        raise ValueError('请使用工程内的商品图')
    frames = round(beat['end'] * rate) - round(beat['start'] * rate)
    if frames < 10:
        raise ValueError('分镜过短')
    focus = beat.get('focus', 'whole')
    framing = {'whole': (1.0, .5, .5), 'detail': (1.45, .5, .45), 'collar': (1.8, .5, .31),
               'zip': (1.7, .5, .53), 'cuff': (1.65, .68, .71)}.get(focus)
    if plan.get('keyframes'):
        filters = ('scale=720:1280:force_original_aspect_ratio=decrease,pad=720:1280:(ow-iw)/2:(oh-ih)/2,'
                   f'setsar=1,fps={rate},format=yuv420p')
        ff('-loop', '1', '-i', source, '-vf', filters, '-frames:v', str(frames), '-c:v', 'libx264', '-crf', '16', movie)
    elif focus == 'pair':
        if len(plan['products']) != 2:
            raise ValueError('并排构图需要两款商品')
        pair = 'scale=360:720:force_original_aspect_ratio=decrease,pad=360:720:(ow-iw)/2:(oh-ih)/2:white,setsar=1'
        filters = f'[0:v]{pair}[left];[1:v]{pair}[right];[left][right]hstack,zoompan=z=1:d={frames}:s=720x720:fps={rate},format=yuv420p'
        ff('-i', project / plan['products'][0]['image'], '-i', project / plan['products'][1]['image'],
           '-filter_complex', filters, '-frames:v', str(frames), '-c:v', 'libx264', '-crf', '16', movie)
    else:
        if not framing:
            raise ValueError('未知的分镜裁切方式')
        zoom, center_x, center_y = framing
        filters = ('scale=2160:2160:force_original_aspect_ratio=decrease,pad=2160:2160:(ow-iw)/2:(oh-ih)/2:white,'
                   f"zoompan=z='{zoom}+.07*on/{frames}':x='iw*{center_x}-iw/zoom/2':y='ih*{center_y}-ih/zoom/2':"
                   f'd={frames}:s=720x720:fps={rate},setsar=1,format=yuv420p')
        ff('-i', source, '-vf', filters, '-frames:v', str(frames), '-c:v', 'libx264', '-crf', '16', movie)


def narration(plan, temporary):
    with wave.open(str(temporary / 'voice.wav'), 'wb') as audio:
        audio.setparams((1, 2, 24000, 0, 'NONE', 'NONE'))
        for index, beat in enumerate(plan['beats']):
            voice = temporary / 'phrase.aiff'
            subprocess.run(['say', '-v', plan.get('voice', 'Tingting'), '-r', '235', '-o', voice, '--', beat['line']], check=True)
            pcm = ff('-i', voice, '-af', 'silenceremove=start_periods=1:start_threshold=-50dB,areverse,'
                     'silenceremove=start_periods=1:start_threshold=-50dB,areverse', '-ar', '24000', '-ac', '1', '-f', 's16le', '-')
            samples = round(beat['end'] * 24000) - round(beat['start'] * 24000)
            speed = max(1, len(pcm) / 2 / (samples - 2200))
            if not pcm or speed > 1.55:
                raise ValueError(f'第 {index+1} 拍语音为空或太密，请精简台词或延长分镜')
            if speed > 1:
                pcm = subprocess.check_output([ENGINE, '-v', 'error', '-f', 's16le', '-ar', '24000',
                    '-ac', '1', '-i', '-', '-af', f'atempo={speed}', '-f', 's16le', '-'], input=pcm)
            audio.writeframes((bytes(1200) + pcm)[:samples*2].ljust(samples*2, b'\0'))


def export_folder(project, plan, source=None):
    mode = 'board' if source is None else 'cut'
    identity = hashlib.sha256((str(plan) + (digest(source) if source else ''.join(
        digest(project / item['image']) for item in plan['products'] + plan.get('keyframes', [])))).encode()).hexdigest()[:12]
    return project / 'exports' / f"{plan['stage']}-{mode}-{identity}"


def render(project, plan, source=None):
    if plan.get('hybrid'):
        plan = dict(plan, inserts=hybrid.timeline(plan))
    mode = 'board' if source is None else 'cut'
    folder = export_folder(project, plan, source)
    folder.mkdir(parents=True, exist_ok=True)
    subtitles(plan, folder, source is None)
    if source is None:
        with tempfile.TemporaryDirectory() as temporary:
            storyboard(project, plan, folder, Path(temporary))
    elif plan.get('hybrid'):
        hybrid.compose(project, plan, folder, source=source)
    else:
        info = probe(source)
        if not info['audio'] or abs(info['seconds'] - plan['seconds']) > .35:
            raise ValueError('素材时间与计划不符或缺少原声，请先检查原片和台词')
        ff('-i', source, '-vf', 'scale=720:1280:force_original_aspect_ratio=decrease,pad=720:1280:(ow-iw)/2:(oh-ih)/2,ass=captions.ass',
           '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '17', '-c:a', 'aac', '-movflags', '+faststart', 'video.mp4', cwd=folder)
    target = folder / 'video.mp4'
    info = probe(target)
    if abs(info['seconds'] - plan['seconds']) > .35 or not info['audio']:
        raise ValueError('输出音轨或时长异常')
    contact(target, folder / 'frames.jpg', info['seconds'])
    result = dict(info, mode=mode, file=str(target), sha256=digest(target), source=str(source) if source else 'local-images+say')
    if source:
        result['source_sha256'] = digest(source)
    save(folder / 'export.json', dict(plan=plan, result=result))
    from quality import inspect
    result['quality'] = inspect(project, folder)
    return result


def normalize(text):
    return re.sub(r'\W', '', OpenCC('t2s').convert(text)).translate(str.maketrans('零一二三四五六七八九', '0123456789')).lower()


def align_captions(plan, result):
    if result['differences'] or not result['words']:
        raise ValueError('口播与脚本有差异，无法自动校时，请先复核 checks')
    words = iter((normalize(word['text']), word) for word in result['words'])
    aligned = deepcopy(plan)
    aligned['timing'] = 'speech'
    previous = 0
    for beat in aligned['beats']:
        expected = normalize(beat['line'])
        matched = ''
        for text, word in words:
            if not text:
                continue
            if not matched:
                beat['start'] = word['start']
            matched += text
            if len(matched) >= len(expected):
                beat['end'] = word['end']
                break
        if not expected or matched != expected or not previous <= beat['start'] < beat['end'] <= plan['seconds']:
            raise ValueError('词边界或时间无法可靠匹配字幕，请人工校时')
        previous = beat['end']
    if any(text for text, word in words):
        raise ValueError('存在额外口播，未自动校时')
    return aligned


def check_voice(source, plan):
    heard = transcript(source, plan.get('language', 'zh'))
    expected = ''.join(beat['line'] for beat in plan['beats'])
    script, actual = normalize(expected), normalize(heard['text'])
    match = difflib.SequenceMatcher(None, script, actual, autojunk=False)
    changes = [{'expected': script[left:right], 'transcript': actual[start:stop]}
               for kind, left, right, start, stop in match.get_opcodes() if kind != 'equal']
    return {'expected': expected, 'heard': heard['text'], 'similarity': round(match.ratio(), 3),
            'differences': changes, 'words': heard['words']}
