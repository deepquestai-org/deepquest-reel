import hashlib
import json
import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parent
if sys.version_info < (3, 11):
    raise SystemExit('Python 3.11+ required')
manifest = root / 'SOURCE-MANIFEST.sha256'
refresh = sys.argv[1:] == ['--refresh']
lines = []
for entry in manifest.read_text().splitlines():
    expected, name = entry.split('  ', 1)
    source = root / name
    if not source.resolve().is_relative_to(root) or source.is_symlink():
        raise SystemExit('Unexpected path: ' + name)
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    if not refresh and digest != expected:
        raise SystemExit('Unexpected file: ' + name)
    lines.append(f'{digest}  {name}\n')
if refresh:
    manifest.write_text(''.join(lines))
command = [sys.executable, '-B', str(root / 'scripts/cloud.py'), 'plan', '--provider', 'scenora', '--model',
           'seedance-2.0-fast-720p', '--resolution', '720p', '--seconds', '5', '--prompt']
samples = [json.loads(subprocess.check_output(command + [prompt])) for prompt in ['coffee', 'coffee', 'tea']]
if any(sample['uploaded'] or sample['images'] for sample in samples):
    raise SystemExit('Offline plan failed')
if not samples[0]['sha256'] == samples[1]['sha256'] != samples[2]['sha256']:
    raise SystemExit('Approval digest mismatch')
print('PASS: manifest and offline prompt change check')
