import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock
from meshcore_zero.store import Store
from meshcore_zero.ui import UI
from meshcore_zero.radio import Backend
from meshcore_zero.screen_idle import ScreenIdle
from meshcore_zero.backup import snapshot,validate

class MessageWakeTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.store=Store(self.tmp.name);self.ui=UI(self.store)
        self.store.join('#testing');self.store.join('#other')
        self.ui.open_chat(next(c for c in self.store.chats() if c['id']=='#testing'))
        self.light=Path(self.tmp.name)/'light';self.light.write_text('40');self.now=[0]
        self.idle=ScreenIdle(Path(self.tmp.name)/'config',self.light,lambda:self.now[0],timeout=30)
        self.ui.screen_idle=self.idle;self.sound=[]
        self.backend=Backend(self.store,message_received=lambda:self.sound.append(True),channel_received=self.ui.channel_received)
        self.backend.engine=SimpleNamespace(sync_next_message=lambda:None,get_contact_by_key=lambda _:SimpleNamespace(name='DM peer'))
        self.backend.channels={'#testing':0,'#other':1}
    async def asyncTearDown(self):await self.idle.close();self.store.db.close();self.tmp.cleanup()
    def dim(self,at=30):self.now[0]=at;self.idle.tick();self.assertEqual(self.light.read_text(),'0')
    def event(self,key='one',channel='#testing'):
        return SimpleNamespace(channel_idx=0 if channel=='#testing' else 1,channel_name=channel,text='Peer: Incoming',sender_name='Peer',timestamp=1700000000,packet_hash=key)
    async def test_default_on_wakes_and_resets_timer_without_changing_draft(self):
        self.assertEqual(self.store.get('wake_current_channel','on'),'on')
        self.ui.draft='keep this draft';self.dim();await self.backend.channel_message(self.event())
        self.assertEqual(self.light.read_text(),'40');self.assertEqual(self.idle.message_deadline,40)
        self.assertEqual(self.ui.draft,'keep this draft');self.assertEqual(len(self.store.history('#testing')),1)
        self.now[0]=39;self.idle.tick();self.assertEqual(self.light.read_text(),'40')
        self.now[0]=40;self.idle.tick();self.assertEqual(self.light.read_text(),'0')
    async def test_next_message_extends_brief_wake_and_key_resumes_normal_timer(self):
        self.dim();await self.backend.channel_message(self.event())
        self.now[0]=38;await self.backend.channel_message(self.event(key='two'))
        self.now[0]=40;self.idle.tick();self.assertEqual(self.light.read_text(),'40')
        self.now[0]=48;self.idle.tick();self.assertEqual(self.light.read_text(),'0')
        await self.backend.channel_message(self.event(key='three'))
        self.now[0]=50;self.assertFalse(await self.idle.activity())
        self.now[0]=60;self.idle.tick();self.assertEqual(self.light.read_text(),'40')
        self.now[0]=80;self.idle.tick();self.assertEqual(self.light.read_text(),'0')
    async def test_message_does_not_shorten_active_user_timeout(self):
        self.now[0]=5;await self.backend.channel_message(self.event())
        self.now[0]=15;self.idle.tick();self.assertEqual(self.light.read_text(),'40')
        self.assertIsNone(self.idle.message_deadline)
    async def test_duplicates_do_not_wake_twice(self):
        self.dim();await self.backend.channel_message(self.event());self.dim(60)
        await self.backend.channel_message(self.event());self.assertEqual(self.light.read_text(),'0')
        self.assertEqual(self.sound,[True])
    async def test_other_channels_dms_and_hidden_views_do_not_wake(self):
        self.dim();await self.backend.channel_message(self.event(channel='#other'))
        self.assertEqual(self.light.read_text(),'0')
        await self.backend.direct_message(SimpleNamespace(sender_key=bytes.fromhex('aa'*32),text='DM',timestamp=1700000000,packet_hash='dm'))
        self.assertEqual(self.light.read_text(),'0')
        for screen in ('settings','nodes','inbox','message_actions','message_route'):
            self.ui.screen=screen;await self.backend.channel_message(self.event(key=screen));self.assertEqual(self.light.read_text(),'0')
        self.ui.screen='chat';self.ui.startup_release=('99',)
        await self.backend.channel_message(self.event(key='modal'));self.assertEqual(self.light.read_text(),'0')
    async def test_muted_open_channel_still_wakes_independently_of_sound(self):
        with self.store.db:self.store.db.execute('UPDATE chats SET muted=1 WHERE id=?',('#testing',))
        self.store.set('message_sound','off');self.dim()
        await self.backend.channel_message(self.event());self.assertEqual(self.light.read_text(),'40');self.assertFalse(self.sound)
    async def test_switch_off_persists_in_backup_and_manual_wake_still_consumed(self):
        self.ui.settings_ui.focus('wake');await self.ui.key('enter')
        self.assertEqual(self.store.get('wake_current_channel'),'off');self.ui.open_chat(next(c for c in self.store.chats() if c['id']=='#testing'))
        self.dim();await self.backend.channel_message(self.event());self.assertEqual(self.light.read_text(),'0')
        self.assertTrue(await self.idle.activity());self.assertFalse(await self.idle.activity())
        data=snapshot(self.tmp.name);validate(data)
        pref=next(r for r in data['settings'] if r['key']=='wake_current_channel');self.assertEqual(pref['value'],'off')
        pref['value']='invalid'
        with self.assertRaises(ValueError):validate(data)
    async def test_failed_wake_callback_does_not_block_message_queue(self):
        self.backend.channel_received=AsyncMock(side_effect=OSError('test display unavailable'))
        sync=[];self.backend.engine.sync_next_message=lambda:sync.append(True)
        with self.assertLogs('meshcore_zero.radio',level='WARNING'):await self.backend.channel_message(self.event())
        self.assertEqual(sync,[True]);self.assertEqual(len(self.store.history('#testing')),1)
