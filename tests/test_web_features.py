import asyncio
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from meshcore_zero import web, web_auth
from meshcore_zero.web_repeater import WebRepeater
try:
    import test_web
except ImportError:
    from tests import test_web


class FeatureTests(test_web.WebTests):
    async def test_hostname_allowlist_keeps_pairing_and_origin_checks(self):
        await self.server.close()
        auth = web_auth.Auth(self.store)
        with patch.object(web.socket, 'gethostname', return_value='cardputer'):
            self.server = web.WebServer(self.ui, port=0, auth=auth)
        self.server.wifi_host='127.0.0.1';await self.server.start()
        for host in ('cardputer','cardputer.local','CARDPUTER.local:'+str(self.server.port)):
            self.assertEqual((await self.call('GET','/',Host=host))[0],200)
            self.assertEqual((await self.call('GET','/api/repeater',Host=host))[0],401)
        for host in ('attacker.local','cardputer.local.evil.test','cardputer@evil.test','cardputer.local:abc'):
            self.assertEqual((await self.call('GET','/',Host=host))[0],403)
        auth.start()
        self.assertEqual((await self.post('/api/pair',{'code':auth.code},Host='cardputer.local',Origin='http://evil.test'))[0],403)
        self.assertEqual(auth.count(),0)
        self.assertEqual((await self.post('/api/pair',{'code':auth.code},Host='cardputer.local',Origin='http://cardputer.local'))[0],200)
    async def test_reply_is_name_only_keeps_draft_and_never_sends(self):
        mid=self.store.add('public','Peer 🔥','Do not quote this',status='received')
        status,result=await self.post('/api/reply',{'chat':'public','message':mid,'draft':'existing'})
        self.assertEqual((status,result),(200,{'text':'@Peer 🔥: existing'}));self.assertFalse(self.backend.sent)
        self.assertEqual((await self.post('/api/reply',{'chat':'public','message':mid,'draft':'x'*150}))[0],400)
        self.store.join('#testing')
        self.assertEqual((await self.post('/api/reply',{'chat':'#testing','message':mid}))[0],404)
        own=self.store.add('public','You','hello',status='sent')
        self.assertEqual((await self.post('/api/reply',{'chat':'public','message':own}))[1]['text'],'@Zero: ')
    async def test_repeater_jobs_validate_before_radio_and_hide_secrets(self):
        key='b'*64
        self.ui.nodes=lambda:[{'public_key':key,'adv_type':2,'name':'Repeater'}]
        self.ui.repeater_passwords=SimpleNamespace(get=lambda _: 'saved-secret')
        r=self.server.repeaters
        with self.assertRaises(ValueError):r.start({'key':key,'action':'write','field':0,'value':'Name','confirm':True})
        with patch('meshcore_zero.web_repeater.request_status',new=AsyncMock(return_value=({'batt_milli_volts':3900,'noise_floor':-110},1700000000))) as status:
            job=r.start({'key':key,'action':'status','use_saved':True});await r.task
            self.assertEqual(status.await_args.args[2],'saved-secret')
            self.assertEqual(r.result['job'],job['job']);self.assertEqual(r.result['state'],'done')
        with patch('meshcore_zero.web_repeater.command',new=AsyncMock(return_value='New name')) as cmd:
            for body in ({'action':'write','field':0,'value':'Name'}, {'action':'write','field':3,'value':'9','confirm':True},{'action':'read','field':True}):
                with self.assertRaises(ValueError):r.start({'key':key,**body})
            cmd.assert_not_called()
            r.start({'key':key,'action':'write','field':0,'value':'New name','confirm':True});await r.task
            self.assertEqual(r.result['value'],'New name')
        self.backend.engine.send_telemetry_request=AsyncMock(return_value={'success':True,'telemetry_data':{'sensors':[{'value':3.9}],'raw_bytes':b'private','frame_bytes':b'private'}})
        r.start({'key':key,'action':'telemetry'});await r.task
        self.assertEqual(r.result['telemetry'],{'sensors':[{'value':3.9}]})
        with patch('meshcore_zero.web_repeater.request_status',new=AsyncMock(side_effect=ValueError('saved-secret'))):
            r.start({'key':key,'action':'status','password':'saved-secret'});await r.task
        self.assertNotIn('saved-secret',json.dumps(r.result))
        with self.assertRaises(ValueError):r.start({'key':key,'action':'read','field':0})
    async def test_repeater_busy_and_shutdown_cancel_without_unhandled_task(self):
        key='b'*64;self.ui.nodes=lambda:[{'public_key':key,'adv_type':2}]
        gate=asyncio.Event()
        async def waiting(*_):await gate.wait()
        with patch('meshcore_zero.web_repeater.request_status',new=waiting):
            self.server.repeaters.start({'key':key,'action':'status','password':''})
            with self.assertRaises(ValueError):self.server.repeaters.start({'key':key,'action':'status','password':''})
            await self.server.repeaters.close()
            self.assertTrue(self.server.repeaters.task.cancelled())
    async def test_favicon_is_the_app_icon(self):
        from pathlib import Path
        status,head,body=await self.call('GET','/favicon.png')
        self.assertEqual(status,200);self.assertIn('image/png',head)
        self.assertEqual(body,Path('packaging/icon.png').read_bytes())

for name in dir(test_web.WebTests):
    if name.startswith('test_') and name not in FeatureTests.__dict__:setattr(FeatureTests,name,None)
