import math
import tempfile
from pathlib import Path

def timeline(spec, duration):
    shots = spec.get('shots') if isinstance(spec, dict) else None
    if not isinstance(shots, list) or not 1 <= len(shots) <= 15:
        raise ValueError('Use a shots list with 1–15 entries')
    beats = []
    previous = 0
    for shot in shots:
        if not isinstance(shot, dict):
            raise ValueError('Each shot must be an object')
        start, end, focus = shot.get('start'), shot.get('end'), shot.get('focus', 0.5)
        if not all(type(value) in (int, float) and math.isfinite(value) for value in (start, end, focus)):
            raise ValueError('start, end and focus must be finite numbers')
        label = shot.get('caption')
        if not isinstance(label, str) or not 1 <= len(label.strip()) <= 36 or any(char in label for char in '\n\r{}\\'):
            raise ValueError('Use one plain-text caption per shot, up to 36 characters')
        seconds = round(end - previous, 6)
        if start < 0 or seconds < 0.5 or end > 15 or start + seconds > duration or not 0 <= focus <= 1:
            raise ValueError('Invalid range or focus: use at least 0.5s per shot within the source')
        beats.append(dict(start=previous, end=end, line=label.strip(), source_start=start, focus=focus))
        previous = end
    if not 4 <= previous <= 15:
        raise ValueError('The final timeline must be 4–15 seconds')
    return beats


def remix(project, source, cuts):
    from media import digest, ff, probe, read
    from studio import render

    info = probe(source)
    if not info['audio']:
        raise ValueError('Remix needs a source with audio')
    beats = timeline(read(cuts), info['seconds'])
    inputs = []
    filters = []
    layers = []
    for index, beat in enumerate(beats):
        length = round(beat['end'] - beat['start'], 6)
        frames = round(beat['end'] * 30) - round(beat['start'] * 30)
        samples = frames * 1600
        inputs.extend(['-ss', str(beat['source_start']), '-t', str(length + 0.1), '-i', source])
        filters.append(f'[{index}:v:0]setpts=PTS-STARTPTS,fps=30,scale=720:1280:force_original_aspect_ratio=increase,'
                       f"crop=720:1280:(iw-ow)*{beat['focus']}:(ih-oh)/2,setsar=1,format=yuv420p,"
                       f'tpad=stop_mode=clone:stop_duration=0.1,trim=end_frame={frames},setpts=N/(30*TB)[shot{index}]')
        filters.append(f'[{index}:a:0]aresample=48000,apad=whole_len={samples},atrim=end_sample={samples},asetpts=N/SR/TB,afade=t=in:d=0.012,'
                       f'afade=t=out:st={length-0.012}:d=0.012[sound{index}]')
        layers.append(f'[shot{index}][sound{index}]')
    filters.append(''.join(layers) + f'concat=n={len(beats)}:v=1:a=1[video][audio]')
    source_hash = digest(source)
    folder = project / 'remixes'
    folder.mkdir(parents=True, exist_ok=True)
    if not folder.resolve().is_relative_to(project):
        raise ValueError('Keep remix outputs inside the project')
    master = folder / f'{source_hash[:16]}-{digest(cuts)[:16]}.mp4'
    if master.is_symlink():
        raise ValueError('Refusing a symlink output')
    with tempfile.TemporaryDirectory(dir=folder) as temp:
        movie = Path(temp) / 'edit.mp4'
        ff(*inputs, '-filter_complex', ';'.join(filters), '-map', '[video]', '-map', '[audio]',
           '-c:v', 'libx264', '-crf', '17', '-c:a', 'aac', '-b:a', '160k', '-movflags', '+faststart', movie)
        movie.replace(master)
    plan = dict(brand='Deepquest Reel', stage='remix', beats=beats, seconds=beats[-1]['end'],
                footage_sha256=source_hash, language='en', products=[])
    return render(project, plan, master)
