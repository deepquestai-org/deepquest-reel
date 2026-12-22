from pathlib import Path

from media import digest, ff, probe, read


def assets(project, products, presenter=None):
    paths = [item['image'] for item in products]
    if len(paths) != 2:
        raise ValueError('混合模式目前需要两款商品')
    if presenter:
        paths.append(presenter)
    hashes = {}
    for name in paths:
        path = (project / name).resolve(strict=True)
        if not path.is_relative_to(project):
            raise ValueError('混合素材必须在工程内')
        hashes[name] = digest(path)
        if not hashes[name].startswith(path.stem):
            raise ValueError('混合素材已替换，请重新导入并确认预演')
    if len(set(hashes.values())) != len(paths):
        raise ValueError('混合素材重复')
    return hashes


def for_edit(project, plan, source, timings):
    if plan.get('recipe') not in ('hybrid-v1', 'compare-v1'):
        raise ValueError('混合剪辑需要 create 创建的双款工程')
    plan['hybrid'] = True
    plan['assets_sha256'] = assets(project, plan['products'], plan.get('host_image'))
    if timings:
        path = timings.resolve(strict=True)
        if not path.is_relative_to(project / 'exports') or path.name != 'export.json':
            raise ValueError('仅接受本工程已有剪辑的 export.json')
        previous = read(path)
        prior = previous['plan']
        saved_hash = previous['result'].get('source_sha256')
        if not saved_hash and source.is_relative_to(project / 'jobs') and (source.parent / 'state.json').exists():
            saved_hash = read(source.parent / 'state.json').get('sha256')
        if (previous['result']['mode'] != 'cut' or prior['stage'] != plan['stage'] or
                prior['products'] != plan['products'] or not prior.get('timing') or
                digest(source) != saved_hash or Path(previous['result']['source']).resolve() != source):
            raise ValueError('校时记录与原片、商品或阶段不匹配')
        end = 0
        for beat, saved in zip(plan['beats'], prior['beats'], strict=True):
            if saved['line'] != beat['line'] or not end <= saved['start'] < saved['end'] <= plan['seconds']:
                raise ValueError('校时记录与台词或时间范围不匹配')
            beat.update(start=saved['start'], end=saved['end'])
            end = saved['end']
        plan.update(timing=prior['timing'], notice=prior.get('notice', plan.get('notice', '')))
    return plan


def timeline(plan):
    beats = plan['beats']
    if len(beats) not in (3, 8):
        raise ValueError('混合模式仅支持三拍开头或八拍整片')
    points = [round((left['end'] + right['start']) / 2, 3) for left, right in zip(beats, beats[1:])]
    cuts = [(points[0], points[2] if len(beats) == 8 else plan['seconds'], [1, 2], plan['title'])]
    if len(beats) == 8:
        for index, (start, end) in enumerate(((points[2], points[4]), (points[4], points[6])), 1):
            cuts.append((start, end, [index], plan['products'][index - 1]['name']))
    return [dict(start=start, end=end, images=images, label=label) for start, end, images, label in cuts]


def compose(project, plan, folder, source=None, voice=None):
    if source:
        info = probe(source)
        if not info['audio'] or abs(info['seconds'] - plan['seconds']) > .35:
            raise ValueError('原片缺少音轨或与计划时长不符')
        inputs = ['-i', source]
        audio = ['-map', '0:a:0', '-c:a', 'copy']
    else:
        inputs = ['-loop', '1', '-framerate', '30', '-i', project / plan['host_image'], '-i', voice]
        audio = ['-map', '1:a:0', '-c:a', 'aac', '-b:a', '160k']
    filters = ['[0:v]scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,setsar=1,format=yuv420p[host]']
    previous = 'host'
    stream = 1 if source else 2
    for index, insert in enumerate(plan['inserts']):
        start, end = insert['start'], insert['end']
        frames = round((end - start) * 30) + 2
        layers = []
        for number in insert['images']:
            inputs.extend(['-i', project / plan['products'][number - 1]['image']])
            width, height = (360, 438) if len(insert['images']) == 2 else (720, 838)
            name = f'photo{stream}'
            filters.append(f'[{stream}:v]scale={width}:{height}:force_original_aspect_ratio=decrease,'
                           f'pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:color=white,setsar=1[{name}]')
            layers.append(f'[{name}]')
            stream += 1
        stack = 'hstack,' if len(layers) == 2 else ''
        filters.append(''.join(layers) + stack + f'split[front{index}][back{index}]')
        filters.append(f'[back{index}]scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,'
                       f'boxblur=56:3,eq=brightness=-0.22:contrast=0.55:saturation=0.8[blur{index}]')
        filters.append(f'[blur{index}][front{index}]overlay=0:(H-h)/2-38,scale=1440:2560,'
                       f"zoompan=z='1+0.045*on/{frames}':x='(iw-iw/zoom)/2':y='(ih-ih/zoom)/2':"
                       f'd={frames}:s=720x1280:fps=30,setpts=PTS-STARTPTS+{start}/TB[card{index}]')
        filters.append(f"[{previous}][card{index}]overlay=enable='gte(t,{start})*lt(t,{end})'[mix{index}]")
        previous = f'mix{index}'
    filters.append(f'[{previous}]ass=captions.ass[video]')
    ff(*inputs, '-filter_complex', ';'.join(filters), '-map', '[video]', *audio,
       *([] if source else ['-t', str(plan['seconds'])]), '-c:v', 'libx264', '-crf', '17', '-pix_fmt', 'yuv420p',
       '-movflags', '+faststart', 'video.mp4', cwd=folder)
