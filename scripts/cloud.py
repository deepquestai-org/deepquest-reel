import argparse
import base64
import hashlib
import io
import json
import os
import re
import secrets
import shutil
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from pathlib import Path

if __package__:
    from . import conversation
else:
    import conversation


ORIGIN = 'https://deepquestai.org'
HOST = os.getenv('REEL_TEST_ORIGIN', ORIGIN)
if HOST != ORIGIN and not re.fullmatch(r'http://127\.0\.0\.1:\d{4,5}', HOST):
    raise SystemExit('只允许 Deepquest 官方站点或本机测试地址')
PRIVATE = Path.home() / '.config/deepquest-reel'
TOKEN = PRIVATE / ('device' if HOST == ORIGIN else 'device-test-' + HOST.split(':')[-1])


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def request(path, body=None, binary=False):
    if not TOKEN.exists() or TOKEN.is_symlink() or TOKEN.stat().st_mode & 0o077 or TOKEN.stat().st_uid != os.getuid():
        raise ValueError('请先登录，并确保设备文件仅本人可读')
    secret = TOKEN.read_text().strip()
    if not re.fullmatch('dq_[0-9a-f]{64}', secret):
        raise ValueError('设备文件无效')
    data = json.dumps(body, ensure_ascii=False).encode() if body is not None else None
    req = urllib.request.Request(HOST + '/v1/skill/' + path, data=data, headers={
        'Authorization': 'Bearer ' + secret, 'Content-Type': 'application/json', 'User-Agent': 'Deepquest-Reel/1.2', 'X-Reel-Fox': '1'})
    try:
        with urllib.request.build_opener(NoRedirect).open(req, timeout=60) as response:
            if binary:
                if response.headers.get_content_type() not in ('video/mp4', 'image/jpeg', 'image/png', 'image/webp'):
                    raise ValueError('未取得有效媒体文件')
                return response.read()
            return json.load(response)
    except urllib.error.HTTPError as error:
        if error.code == 401:
            raise ValueError('设备未授权或已失效，请确认网站授权或重新登录') from None
        message = json.load(error).get('error') if error.headers.get_content_type() == 'application/json' else '请检查站点和访问权限'
        raise ValueError(f'{error.code} · {message}') from None


def login(args):
    if not re.fullmatch(r'[^\W_][\w .-]{0,41}', args.label):
        raise ValueError('请使用 1–42 位文字或数字开头的设备名')
    if TOKEN.exists() and not args.replace:
        raise ValueError('已有设备文件，请先执行 account。需要重新配对时先在网页撤销旧设备，再用 login --replace')
    PRIVATE.mkdir(parents=True, mode=0o700, exist_ok=True)
    if PRIVATE.is_symlink() or PRIVATE.stat().st_uid != os.getuid() or PRIVATE.stat().st_mode & 0o077:
        raise ValueError('请检查设备目录的所有者与权限，需 700')
    token = 'dq_' + secrets.token_hex(32)
    marker = hashlib.sha256(token.encode()).hexdigest()
    temp = PRIVATE / secrets.token_hex(12)
    with os.fdopen(os.open(temp, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), 'w') as handle:
        handle.write(token)
    temp.replace(TOKEN)
    issued = int(time.time())
    proof = hashlib.sha256(f'{marker}:{issued}:{args.label}'.encode()).hexdigest()
    params = urllib.parse.urlencode(dict(pair=marker[:-10], issued=issued, label=args.label, proof=proof))
    url = HOST + '/?' + params
    if args.open_browser:
        webbrowser.open(url)
    return dict(verification=url, code=marker[-10:], expires='10 分钟', next='仅在自己发起的浏览器授权页输入设备码，然后执行 ./reel account')


def prepare(args):
    images = args.image
    prompt = args.prompt
    seconds = args.seconds
    if args.project:
        from studio import compile_plan
        if images or prompt or seconds:
            raise ValueError('工程模式不可覆盖分镜、台词和图片')
        plan = compile_plan(args.project, args.stage)
        prompt, seconds = plan['prompt'], plan['seconds']
        assets = plan.get('keyframes', plan['products'])
        images = [args.project / item['image'] for item in assets]
        if plan.get('hybrid'):
            images = [args.project / plan['host_image']]
        if any(not image.resolve().is_relative_to(args.project) for image in images):
            raise ValueError('图片必须位于项目中')
    prompt = (prompt or '').strip()
    if not prompt or len(prompt)>1000 or len(images)>4:
        raise ValueError('请填写 1–1000 字提示词，参考图不超过 4 张')
    if args.model in conversation.VIDEO and (args.provider != 'scenora' or args.resolution != '720p' or seconds is None):
        raise ValueError('此视频模型需要指定 scenora、720p 和时长')
    if args.provider == 'fox' or args.model in conversation.FOX:
        if args.provider != 'fox' or args.model not in conversation.FOX:
            raise ValueError('Fox 模型与渠道不匹配')
        name, minimum, resolutions = conversation.FOX[args.model]
        if not seconds or not minimum <= seconds <= 15 or args.resolution not in resolutions:
            raise ValueError(f'{name} 支持 {minimum}–15 秒，清晰度：{"、".join(resolutions)}')
        if args.model == 'minimax_i2v' and len(images) != 1:
            raise ValueError('Fox MiniMax I2V 需要一张首帧图')
    if seconds is not None and not 4 <= seconds <= 15:
        raise ValueError('视频时长应为 4–15 秒')
    payload = dict(provider=args.provider, model=args.model, seconds=seconds, resolution=args.resolution, prompt=prompt, images=[])
    for path in images:
        from PIL import Image, ImageOps
        with Image.open(path) as picture:
            clean = ImageOps.exif_transpose(picture).convert('RGB')
            clean.thumbnail((1600, 1600))
            clean.info.clear()
            buffer = io.BytesIO()
            clean.save(buffer, format='PNG')
            payload['images'].append('data:image/png;base64,' + base64.b64encode(buffer.getvalue()).decode())
    digest = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
    if args.command == 'plan':
        cost = conversation.estimate(args.provider, args.model, args.resolution, seconds, len(images))
        return dict(payload, images=[str(path) for path in images], sha256=digest, request_id=secrets.token_hex(16), uploaded=False,
                    aspect_ratio='9:16', estimated_credits=cost, as_of=conversation.AS_OF,
                    next='确认提示词、规格和上传清单后才可询价。不是付费授权。')
    if digest != args.approve_upload:
        raise ValueError('素材或规格有变化，请重新执行 plan 并确认上传')
    if not re.fullmatch('[a-f0-9]{32}',args.request_id):
        raise ValueError('请求号无效')
    return conversation.quote_card(request('quote', dict(payload, key=args.request_id)), payload)


def main():
    cli = argparse.ArgumentParser(prog='reel')
    commands = cli.add_subparsers(dest='command', required=True)
    for name in ('doctor', 'account', 'models', 'logout', 'jobs', 'ledger'):
        commands.add_parser(name)
    auth = commands.add_parser('login')
    auth.add_argument('--label', default='My computer')
    browser = auth.add_mutually_exclusive_group()
    browser.add_argument('--no-browser', action='store_true')
    browser.add_argument('--open-browser', action='store_true')
    auth.add_argument('--replace', action='store_true')
    options = commands.add_parser('options', help='按创作规格列出模型及参考积分，不上传素材')
    options.add_argument('--kind', choices=['video', 'image'], default='video')
    options.add_argument('--seconds', type=int, choices=range(4,16))
    options.add_argument('--resolution')
    options.add_argument('--images', type=int, choices=range(5), default=0)
    options.add_argument('--max-credits', type=int)
    options.add_argument('--offline', action='store_true')
    follow = commands.add_parser('follow', help='只查原单，输出进度，可在完成后取回原件')
    follow.add_argument('id')
    follow.add_argument('--output', type=Path)
    follow.add_argument('--wait', type=int, default=0, metavar='SECONDS')
    for name in ('analyze', 'outline', 'board', 'edit', 'plan', 'quote'):
        command = commands.add_parser(name)
        if name in ('plan', 'quote'):
            command.add_argument('project', type=Path, nargs='?')
            command.add_argument('--provider', choices=['scenora', 'yir', 'fox'], required=True)
            command.add_argument('--model', required=True)
            command.add_argument('--resolution', required=True)
            command.add_argument('--image', type=Path, action='append', default=[])
            command.add_argument('--prompt')
            command.add_argument('--seconds', type=int)
            if name == 'quote':
                command.add_argument('--approve-upload', required=True)
                command.add_argument('--request-id', required=True)
        else:
            command.add_argument('project', type=Path)
        if name in ('plan', 'quote', 'board', 'edit'):
            command.add_argument('--stage', choices=['preview', 'full'], default='preview')
        if name == 'analyze':
            command.add_argument('source')
            command.add_argument('--skip-asr', action='store_true')
            command.add_argument('--skip-ocr', action='store_true')
            command.add_argument('--language', default='zh')
        if name == 'outline':
            command.add_argument('images', type=Path, nargs='+')
            command.add_argument('--brand', required=True)
        if name == 'edit':
            command.add_argument('source', type=Path)
    mix = commands.add_parser('remix', help='Recut authorized footage using a timed shot list')
    mix.add_argument('project', type=Path)
    mix.add_argument('source', type=Path)
    mix.add_argument('cuts', type=Path)
    submit = commands.add_parser('submit')
    submit.add_argument('id')
    submit.add_argument('--credits', type=int, required=True)
    submit.add_argument('--approval', required=True)
    submit.add_argument('--max-credits', type=int)
    submit.add_argument('--confirm', action='store_true', required=True)
    download = commands.add_parser('download')
    download.add_argument('id')
    download.add_argument('output', type=Path)
    commands.add_parser('status').add_argument('id')
    args = cli.parse_args()
    if hasattr(args, 'id') and not re.fullmatch('[a-f0-9]{32}', args.id):
        raise ValueError('任务编号无效')
    if getattr(args, 'project', None):
        args.project = args.project.expanduser().resolve()
    if args.command == 'doctor':
        return dict(python=sys.version.split()[0], tools={tool:bool(shutil.which(tool)) for tool in ['ffprobe','say','swiftc','yt-dlp']}, paired_file=TOKEN.exists())
    if args.command == 'login':
        return login(args)
    if args.command == 'options':
        if args.kind == 'image' and args.seconds is not None:
            raise ValueError('图片不指定时长')
        if args.kind == 'video':
            args.seconds = args.seconds or 5
        args.resolution = args.resolution or ('720p' if args.kind=='video' else '1K')
        return conversation.choices(args, request)
    if args.command == 'follow':
        if not 0 <= args.wait <= 600:
            raise ValueError('单次等待范围 0–600 秒')
        return conversation.follow(args, request)
    if args.command == 'logout':
        result = request('logout', {})
        TOKEN.unlink()
        return result
    if args.command in ('account', 'jobs', 'models', 'ledger'):
        return request({'account':'me','jobs':'library'}.get(args.command, args.command))
    if args.command in ('plan', 'quote'):
        return prepare(args)
    if args.command == 'submit':
        return conversation.submit(args, request)
    if args.command in ('status', 'download'):
        row = request('jobs/'+args.id)
        if args.command == 'status':
            return row
        if not row['media'] or row['erased']:
            raise ValueError('作品尚未完成或不存在')
        result = request('media/'+row['id']+'/'+row['media'], binary=True)
        with args.output.open('xb') as handle:
            handle.write(result)
        return dict(file=str(args.output), size=len(result))
    if args.command == 'remix':
        from remix import remix
        return remix(args.project, args.source.resolve(strict=True), args.cuts.resolve(strict=True))
    from media import analyze
    from studio import outline, compile_plan, render
    if args.command == 'analyze':
        return analyze(args)
    if args.command == 'outline':
        return outline(args.project, args)
    return render(args.project, compile_plan(args.project, args.stage), args.source.resolve() if args.command=='edit' else None)


if __name__ == '__main__':
    try:
        print(json.dumps(main(), ensure_ascii=False, indent=None if sys.argv[1:2] == ['follow'] else 2))
    except (ValueError, OSError, ImportError, KeyError, RuntimeError) as error:
        sys.exit(str(error))
