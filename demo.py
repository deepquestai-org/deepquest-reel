import json
import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parent
target = Path(sys.argv[1] if len(sys.argv) == 2 else 'reel-demo').resolve()
target.mkdir(mode=0o700, exist_ok=False)


def run(*args):
    return json.loads(subprocess.check_output([root / 'reel', *args]))


source = target / 'test-pattern.mp4'
subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'testsrc2=size=360x640:rate=24',
                '-t', '5', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', source], check=True)
run('analyze', target, source, '--skip-asr', '--skip-ocr')
images = []
for second in (0, 3):
    image = target / f'frame-{second}.png'
    subprocess.run(['ffmpeg', '-v', 'error', '-ss', str(second), '-i', source, '-frames:v', '1', image], check=True)
    images.append(image)
run('outline', target, *images, '--brand', 'Deepquest Reel')
story = json.loads((target / 'story.draft.json').read_text())
story.update(title='离线测试 · 五秒分镜', direction='只展示测试图样，不生成真实商品。', preview_end=5,
             beats=[dict(end=2.5, image=1, line='先看第一张。', action='定格测试图'),
                    dict(end=5, image=2, line='再看第二张。', action='切换第二帧')])
for number, product in enumerate(story['products'], 1):
    product.update(name=f'测试帧 {number}', detail='彩色测试图')
(target / 'story.json').write_text(json.dumps(story, ensure_ascii=False, indent=2))
result = run('board', target)
if not result['quality']['technical_pass']:
    raise SystemExit(result['quality']['failures'])
print(result['file'])
