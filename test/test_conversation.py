import json
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from scripts import cloud, conversation


class ConversationTest(unittest.TestCase):
    def setUp(self):
        self.job = dict(id='1'*32, provider='scenora', model='happywan-a-720p', seconds=5, resolution='720p',
                        images=0, prompt='coffee', credits=12, expires=int(time.time())+600, status='quoted',
                        total_s=None, pendingBilling=False)
        self.args = SimpleNamespace(id=self.job['id'], credits=12, max_credits=12,
                                    approval=conversation.approval(self.job), wait=0, output=None)

    def test_options_are_local_and_do_not_guess(self):
        with patch.object(cloud, 'request') as request, patch('sys.argv', ['reel','options','--offline','--max-credits','12']):
            options = cloud.main()['options']
            self.assertEqual([10,12,10,45,49], [row['estimated_credits'] for row in options])
            self.assertIn('超出预算', options[-1]['state'])
            request.assert_not_called()
        for duration, images in [(6,0), (5,1)]:
            self.assertIsNone(conversation.estimate('scenora', 'happywan-a-720p', '720p', duration, images))

    def test_access_states_and_specs(self):
        spec = dict(provider='scenora', model='happywan-a-720p', resolutions=['720p'], min_seconds=4,
                    max_seconds=15, max_images=2, operations=['video.generate'])
        for ready, preview, expected in [([],False,'未配置'), (['scenora'],True,'仅预演'), (['scenora'],False,'可询价')]:
            catalog = dict(models=[spec,dict(spec,max_seconds=4),dict(spec,max_images=0)], ready=ready, previewOnly=preview)
            account = dict(paid=not preview, credits=dict(available=30,held=10))
            with patch.object(cloud,'request',side_effect=[catalog,account]), patch('sys.argv',['reel','options','--images','1']):
                result = cloud.main()
                self.assertEqual([expected], [row['state'] for row in result['options']])
                self.assertEqual(10, result['credits']['held'])

    def test_login_does_not_open_browser(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(cloud.webbrowser,'open') as browser:
            private = Path(folder)
            with patch.object(cloud,'PRIVATE',private), patch.object(cloud,'TOKEN',private/'device'), patch('sys.argv',['reel','login']):
                self.assertIn('verification',cloud.main())
            browser.assert_not_called()

    def test_fox_online_options_and_required_frame(self):
        spec = dict(provider='fox', model='minimax_i2v', resolutions=['768p'], min_seconds=4,
                    max_seconds=15, min_images=1, max_images=1, operations=['video.generate'],
                    estimates={'768p': {'5': 3}})
        catalog = dict(ready=['fox'], models=[spec], previewOnly=False)
        account = dict(paid=True, credits=dict(available=2, held=0))
        for count in (0, 1, 2):
            with patch.object(cloud, 'request', side_effect=[catalog, account]), patch('sys.argv', [
                    'reel', 'options', '--resolution', '768p', '--images', str(count)]):
                options = cloud.main()['options']
                if count == 1:
                    self.assertEqual(options[0]['estimated_credits'], 3)
                    self.assertIn('人工核账', options[0]['state'])
                    self.assertIn('余额不足', options[0]['state'])
                else:
                    self.assertEqual(options, [])
        with patch('sys.argv', ['reel', 'plan', '--provider', 'fox', '--model', 'minimax_i2v',
                                '--seconds', '5', '--resolution', '768p', '--prompt', 'coffee']):
            with self.assertRaisesRegex(ValueError, '首帧'):
                cloud.main()

    def test_prompt_change_prevents_upload(self):
        flags = ['--provider','scenora','--model','happywan-a-720p','--seconds','5','--resolution','720p','--prompt']
        with patch('sys.argv',['reel','plan',*flags,'coffee']):
            plan = cloud.main()
        with patch('sys.argv',['reel','quote',*flags,'tea','--approve-upload',plan['sha256'],'--request-id',plan['request_id']]), patch.object(cloud,'request') as request:
            with self.assertRaises(ValueError):
                cloud.main()
            request.assert_not_called()

    def test_preview_and_duplicate_cannot_approve(self):
        for status in ('preview','queued','running','downloaded','quote_expired'):
            row = dict(self.job,status=status)
            self.assertNotIn('approval',conversation.quote_card(row,dict(row,images=[])))
            with self.assertRaises(ValueError):
                conversation.submit(self.args, Mock(return_value=row))

    def test_mismatch_or_budget_blocks_payment(self):
        for change in [dict(expires=1),dict(credits=11),dict(model='other'),dict(id='2'*32),dict(prompt='tea')]:
            request = Mock(return_value=dict(self.job,**change))
            with self.assertRaises(ValueError):
                conversation.submit(self.args,request)
            request.assert_called_once_with('jobs/'+self.args.id)
        self.args.max_credits = 11
        with self.assertRaises(ValueError):
            conversation.submit(self.args,Mock(return_value=self.job))

    def test_unknown_receipt_never_retries(self):
        request = Mock(side_effect=[self.job,dict(paid=True,credits=dict(available=12)),TimeoutError()])
        with self.assertRaisesRegex(ValueError,'不要重发'):
            conversation.submit(self.args,request)
        self.assertEqual(1,sum(call.args[0]=='submit' for call in request.call_args_list))

    def test_follow_only_reads_original_and_keeps_billing_separate(self):
        progress = dict(stage='rendering',message='上游预计总耗时 4–9 分钟')
        request = Mock(side_effect=[dict(self.job,status='running',progress=progress),
                                    dict(self.job,status='downloaded',pendingBilling=True)])
        self.args.wait = 30
        with patch('time.sleep'),patch('builtins.print') as output:
            summary = conversation.follow(self.args,request)
        self.assertEqual(progress['message'],json.loads(output.call_args.args[0])['message'])
        self.assertIn('冻结',summary['billing'])
        self.assertEqual(['jobs/'+self.args.id]*2,[call.args[0] for call in request.call_args_list])

    def test_delivery_never_overwrites(self):
        job = dict(self.job,status='downloaded',media='original.mp4')
        with tempfile.TemporaryDirectory() as folder, patch('shutil.which',return_value=None):
            self.args.output = Path(folder)
            result = conversation.follow(self.args,Mock(side_effect=[job,b'fixture']))
            path = Path(result['delivery']['file'])
            self.assertFalse(result['delivery']['quality']['verified'])
            self.assertEqual(path.stat().st_mode & 0o077,0)
            with self.assertRaises(ValueError):
                conversation.follow(self.args,Mock(side_effect=[job,b'changed']))
            self.assertEqual(path.read_bytes(),b'fixture')
