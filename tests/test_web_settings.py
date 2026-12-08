import sys,json,asyncio
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'vendor'))
from types import SimpleNamespace
from unittest.mock import AsyncMock
try:import test_web
except ImportError:from tests import test_web

class SettingsTests(test_web.WebTests):
    async def test_allowlist_validation_secrets_and_atomic_changes(self):
        self.store.set('identity','private');self.store.set('web_token','private-token')
        self.backend.engine.prefs=SimpleNamespace(node_name='Zero',path_hash_mode=0)
        status,_,raw=await self.call('GET','/api/settings');self.assertEqual(status,200)
        self.assertNotIn(b'private',raw);self.assertNotIn(b'web_token',raw)
        for values in ({'identity':'x'},{'path_bytes':True},{'coding_rate':9},{'auto_dim':'1'},{'scope':'#bad!'},{'name':'x'*32},{'gps_broadcast':'on'}):
            before=list(self.store.db.execute('SELECT key,value FROM settings'))
            self.assertEqual((await self.post('/api/settings',{'values':values}))[0],400)
            self.assertEqual([tuple(r) for r in before],[tuple(r) for r in self.store.db.execute('SELECT key,value FROM settings')])
        self.ui.screen_idle=SimpleNamespace(set_timeout=AsyncMock())
        status,data=await self.post('/api/settings',{'values':{'name':'New 🔥','path_bytes':2,'scope':'local','auto_dim':'60','battery_display':'percent'}})
        self.assertEqual(status,200);self.assertEqual(self.store.get('identity'),'private')
        self.assertEqual(self.store.get('path_bytes_US'),'2');self.assertEqual(self.backend.engine.prefs.node_name,'New 🔥')
        self.ui.screen_idle.set_timeout.assert_awaited_once_with(60)
        self.assertTrue(data['restart_required']);self.assertFalse(self.backend.sent)
    async def test_gps_and_experimental_require_explicit_confirmations(self):
        self.assertEqual((await self.post('/api/settings',{'values':{'gps_broadcast':'on'},'confirm_location':True}))[0],200)
        self.assertEqual(self.store.get('gps_broadcast'),'on')
        self.assertEqual((await self.post('/api/settings',{'values':{'region':'JP'}}))[0],400)
        self.assertEqual(self.store.get('region'),None)
        self.assertEqual((await self.post('/api/settings',{'values':{'region':'JP'},'confirm_experimental':True}))[0],200)
    async def test_save_retains_selected_legacy_radio_and_two_byte_override(self):
        from meshcore_zero.store import radio_config
        self.store.set('region','US');self.store.set('path_bytes_US','2');before=radio_config(self.store)
        status,data=await self.post('/api/settings',{'values':{'region':'US','message_sound':'off'}})
        self.assertEqual(status,200);self.assertEqual(radio_config(self.store),before);self.assertEqual(data['path_bytes'],2)
        self.assertEqual(next(p for p in data['options'] if p['id']=='SCO')['path_bytes'],3)
        self.assertEqual(next(p for p in data['options'] if p['id']=='SCO')['scope'],'sco')
    async def test_restart_is_confirmed_and_serialized_without_transmitting(self):
        b=self.backend;b.close=AsyncMock();b.start=AsyncMock()
        self.assertEqual((await self.post('/api/settings/restart',{}))[0],400)
        await b.send_lock.acquire()
        self.assertEqual((await self.post('/api/settings/restart',{'confirm':True}))[0],400);b.send_lock.release()
        self.assertEqual((await self.post('/api/settings/restart',{'confirm':True}))[0],202)
        await asyncio.gather(*list(self.ui.tasks))
        b.close.assert_awaited_once();b.start.assert_awaited_once();self.assertFalse(b.sent)

    async def test_radio_apply_cannot_bypass_startup_checks(self):
        self.backend.engine=None;self.backend.close=AsyncMock();self.backend.start=AsyncMock()
        self.assertEqual((await self.post('/api/settings/restart',{'confirm':True}))[0],400)
        self.backend.close.assert_not_awaited();self.backend.start.assert_not_awaited()

for name in dir(test_web.WebTests):
 if name.startswith('test_') and name not in SettingsTests.__dict__:setattr(SettingsTests,name,None)
