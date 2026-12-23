import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path


SITE = 'https://deepquestai.org/'
POINTS = SITE + 'start/#points'
AS_OF = '2026-12-22'
VIDEO = {
    'seedance-2.0-fast-720p': ('Seedance 2.0 Fast', (10, 10, 10)),
    'happywan-a-720p': ('HappyWan A', (12, 24, 36)),
    'seedance-2.5-fast-720p': ('Seedance 2.5 Fast', (10, 20, 30)),
    'seedance-2.5-max-720p': ('Seedance 2.5 Max', (45, 45, 45)),
    'happywan-prime-720p': ('HappyWan Prime', (49, 49, 49)),
}
FOX = {
    'ref2va': ('Fox Ref2VA', 5, ('540p', '720p', '768p')),
    'minimax_i2v': ('Fox MiniMax I2V', 4, ('540p', '768p', '1080p')),
}


def estimate(provider, model, resolution, seconds, images):
    if provider == 'scenora' and resolution == '720p' and not images and model in VIDEO and seconds in (5, 10, 15):
        return VIDEO[model][1][seconds // 5 - 1]
    return None


def choices(args, request):
    if args.offline:
        catalog = {'models': [dict(provider='scenora', model=model, resolutions=['720p'], max_images=4,
                                   min_seconds=4, max_seconds=15, operations=['video.generate']) for model in VIDEO]}
        account = None
    else:
        catalog = request('models')
        account = request('me')
    rows = []
    for spec in catalog['models']:
        operation = 'video.generate' if args.kind == 'video' else ('image.edit' if args.images else 'image.generate')
        if operation not in spec['operations'] or not spec.get('min_images', 0) <= args.images <= spec['max_images']:
            continue
        if args.kind == 'video' and not spec['min_seconds'] <= args.seconds <= spec['max_seconds']:
            continue
        if args.resolution not in spec['resolutions']:
            continue
        provider, model = spec['provider'], spec['model']
        cost = spec.get('estimates', {}).get(args.resolution, {}).get(str(args.seconds))
        if not isinstance(cost, int) or cost <= 0:
            cost = estimate(provider, model, args.resolution, args.seconds, args.images)
        if args.offline:
            state = '离线参考，未核对权限'
        elif provider not in catalog['ready']:
            state = '未配置'
        elif catalog['previewOnly'] or not account['paid']:
            state = '仅预演'
        else:
            state = '可询价'
        if cost is not None and args.max_credits is not None and cost > args.max_credits:
            state += ' · 超出预算'
        if account and cost is not None and cost > account['credits']['available']:
            state += ' · 余额不足'
        name = VIDEO[model][0] if model in VIDEO else model.split('/')[-1]
        if provider == 'fox' and model in FOX:
            name = FOX[model][0]
            state += ' · 人工核账'
        rows.append(dict(number=len(rows)+1, name=name, provider=provider, model=model, estimated_credits=cost,
                         min_images=spec.get('min_images', 0), max_images=spec['max_images'], state=state))
    return dict(options=rows, resolution=args.resolution, seconds=args.seconds, images=args.images,
                credits=account['credits'] if account else None, max_credits=args.max_credits, as_of=AS_OF,
                note='仅为积分预估，未知不等于免费。排队时间未提供。选模型不会上传或扣分。',
                next='请按序号或型号选择。' if rows else '未找到匹配型号，请调整规格或核对账户。', points=POINTS)


def approval(row):
    fields = ['id', 'provider', 'model', 'resolution', 'seconds', 'images', 'prompt', 'credits', 'expires']
    return hashlib.sha256(json.dumps([row[field] for field in fields]).encode()).hexdigest()


def quote_card(row, payload):
    if any(row.get(field) != payload[field] for field in ('provider', 'model', 'resolution', 'seconds', 'prompt')) or row['images'] != len(payload['images']):
        raise ValueError('云端记录与已确认方案不一致，停止提交，先查原单')
    if row['status'] != 'quoted' or not row['credits'] or row['expires'] <= time.time():
        return dict(row, next='仅预演或订单已存在、过期，不提交。请核对原单。')
    billing = 'Fox 需要人工核账，成片可先下载，核账前积分仍冻结。' if row['provider']=='fox' else ''
    return dict(row, approval=approval(row), next=billing+f"确认本单 {row['credits']} 积分后才可提交。")


def submit(args, request):
    row = request('jobs/'+args.id)
    if row['id'] != args.id or row['status'] != 'quoted' or row['expires'] <= time.time():
        raise ValueError('不是有效待确认报价，先查原单，禁止重复提交')
    if args.credits <= 0 or row['credits'] != args.credits or args.approval != approval(row):
        raise ValueError('订单、规格或积分与确认内容不符，停止提交')
    if args.max_credits is not None and args.credits > args.max_credits:
        raise ValueError('超过积分上限，不提交')
    account = request('me')
    if not account['paid'] or account['credits']['available'] < args.credits:
        raise ValueError('生成未开放或可用积分不足，未提交')
    try:
        result = request('submit', dict(id=args.id, credits=args.credits, confirm=True, preview=True))
    except (OSError, ValueError) as error:
        raise ValueError(f'提交未确认：{error}。只查 status {args.id}，不要重发。') from None
    return dict(result, id=args.id, credits=args.credits, next='查询原单进度，不要重新提交。', account=SITE)


def deliver(row, directory, request):
    if row['media'] not in ('original.mp4', 'original.png', 'original.jpg', 'original.webp'):
        raise ValueError('原件类型异常，停止交付')
    directory = directory.expanduser().resolve()
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    suffix = Path(row['media']).suffix
    target = directory / ('reel-' + row['id'] + suffix)
    body = request('media/'+row['id']+'/'+row['media'], binary=True)
    digest = hashlib.sha256(body).hexdigest()
    if not body:
        raise ValueError('原件为空，请查原单')
    with tempfile.TemporaryDirectory(dir=directory) as work:
        source = Path(work) / ('original'+suffix)
        source.write_bytes(body)
        source.chmod(0o600)
        quality = {'verified': False, 'note': '未安装 ffprobe，需人工确认播放'}
        if shutil.which('ffprobe'):
            raw = subprocess.run(['ffprobe', '-v', 'error', '-protocol_whitelist', 'file', '-show_entries',
                                  'stream=codec_type,width,height:format=duration', '-of', 'json', str(source)],
                                 capture_output=True, timeout=30)
            if raw.returncode:
                raise ValueError('原件无法解析，不当作成功成片')
            info = json.loads(raw.stdout)
            visual = next((stream for stream in info['streams'] if stream['codec_type'] == 'video'), None)
            if not visual or not visual.get('width') or not visual.get('height'):
                raise ValueError('原件没有有效画面')
            seconds = float(info['format'].get('duration', 0))
            audio = any(stream['codec_type'] == 'audio' for stream in info['streams'])
            quality = dict(verified=True, width=visual['width'], height=visual['height'], seconds=seconds, audio=audio)
            if row['seconds'] and abs(seconds-row['seconds']) > 0.35:
                quality.update(verified=False, note='实际时长和请求不同，请人工复核')
        try:
            os.link(source, target)
        except FileExistsError:
            if target.is_symlink() or not target.is_file() or hashlib.sha256(target.read_bytes()).hexdigest() != digest:
                raise ValueError('同名文件内容不同，请换一个交付目录，不会覆盖') from None
    return dict(file=str(target), bytes=len(body), sha256=digest, quality=quality)


def follow(args, request):
    deadline = time.monotonic()+args.wait
    last_message = None
    while True:
        row = request('jobs/'+args.id)
        if row['id'] != args.id or row.get('erased'):
            raise ValueError('订单不匹配或已清理')
        status = row['status']
        progress = row.get('progress') or {}
        message = progress.get('message') or row.get('error') or status
        summary = dict(id=args.id, model=row['model'], status=status, message=message, credits=row['credits'],
                       pending_billing=row['pendingBilling'], total_s=row['total_s'], account=SITE)
        if status == 'downloaded' and row.get('media') and args.output:
            summary['delivery'] = deliver(row, args.output, request)
        if status in ('downloaded', 'failed', 'cancelled'):
            summary['billing'] = '待核账，保持冻结' if row['pendingBilling'] else ('已核销' if status=='downloaded' else '已解冻')
            return summary
        if status not in ('queued', 'running', 'submitting', 'needs_review'):
            return dict(summary, next='不是已受理的生成任务，不会自动提交')
        left = deadline-time.monotonic()
        if left <= 0 or (status == 'needs_review' and not progress.get('stage')):
            return dict(summary, next='仅查询原单，不重发；可继续 follow 或在网站查看作品与订单。')
        if message != last_message:
            print(json.dumps(summary, ensure_ascii=False), flush=True)
            last_message = message
        time.sleep(min(left, 30 if status == 'needs_review' else 15))
