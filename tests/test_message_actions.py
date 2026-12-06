import asyncio
import copy
import json
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock
from meshcore_zero.store import Store
from meshcore_zero.ui import UI
from meshcore_zero.radio import Backend
from meshcore_zero.message_actions import valid_route
from meshcore_zero.backup import snapshot,validate,apply_restore

class ActionsTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.store=Store(self.tmp.name);self.addCleanup(self.store.db.close)
        self.store.set('name','Zero');self.store.join('#testing');self.ui=UI(self.store)
        self.chat=next(c for c in self.store.chats() if c['id']=='#testing')

    async def test_search_preserves_letters_and_saved_priority_without_filtering_map(self):
        for key,name in [('aa'*32,'Relay FXX'),('bb'*32,'RELAY ZC'),('cc'*32,'Other')]:
            with self.store.db:self.store.db.execute('INSERT INTO nodes VALUES(?,?)',(key,json.dumps({'public_key':key,'name':name,'adv_type':2})))
        self.ui.repeater_passwords.save('bb'*32,'dummy')
        self.ui.screen='nodes';await self.ui.key('/')
        for c in 'relay':await self.ui.key(c)
        self.assertEqual([n['public_key'] for n in self.ui.visible_nodes()],['bb'*32,'aa'*32])
        self.assertEqual(len(self.ui.nodes()),3)
        await self.ui.key('enter');await self.ui.key('x');self.assertEqual(self.ui.selected,1)
        await self.ui.key('escape');self.assertEqual(self.ui.node_query,'')
        await self.ui.key('/')
        for c in 'fzxcFZXC':await self.ui.key(c)
        self.assertEqual(self.ui.node_query,'fzxcFZXC');self.assertEqual(self.ui.visible_nodes(),[])
        self.ui.render();await self.ui.key('escape');self.ui.node_query='BB';self.assertEqual(self.ui.visible_nodes()[0]['public_key'],'bb'*32)

    async def test_reply_selects_stable_message_and_never_sends_automatically(self):
        old=self.store.add('#testing','Ari 🪐','Meet near the park?')
        latest=self.store.add('#testing','Sam','Another message')
        self.ui.open_chat(self.chat);self.ui.draft='My existing draft'
        await self.ui.key('up');await self.ui.key('up');self.assertEqual(self.ui.message_actions.selected,old)
        await self.ui.key('enter');self.assertEqual(self.ui.message_actions.target['id'],old)
        self.store.add('#testing','Later','Arrives while the menu is open')
        self.ui.render();self.assertEqual(self.ui.message_actions.target['id'],old)
        self.ui.render();await self.ui.key('enter')
        self.assertEqual(self.ui.screen,'chat');self.assertTrue(self.ui.draft.startswith('@Ari 🪐: '));self.assertNotIn('Meet near the park?',self.ui.draft)
        self.assertIn('My existing draft',self.ui.draft);self.assertIsNone(self.ui.message_actions.selected)
        self.assertEqual(len(self.store.history('#testing')),3)
        await self.ui.key('f');await self.ui.key('x');self.assertTrue(self.ui.draft.endswith('draftfx'))

    async def test_new_arrivals_and_reaching_latest_resume_bottom_follow(self):
        for i in range(15):self.store.add('#testing','Ari',f'Message {i}')
        self.ui.open_chat(self.chat);self.ui.draft='keep my draft';self.ui.render()
        for _ in range(8):await self.ui.key('up')
        self.ui.render();self.assertIsNotNone(self.ui.message_actions.selected);self.assertGreater(self.ui.scroll,0)
        self.store.add('#testing','New arrival','Fresh message')
        self.ui.render();self.assertIsNone(self.ui.message_actions.selected);self.assertEqual(self.ui.scroll,0)
        self.assertEqual(self.ui.draft,'keep my draft')
        await self.ui.key('up');await self.ui.key('up');await self.ui.key('down')
        self.assertIsNone(self.ui.message_actions.selected);self.assertEqual(self.ui.scroll,0)
        self.store.add('#testing','New arrival','Another fresh message');self.ui.render()
        self.assertIsNone(self.ui.message_actions.selected);self.assertEqual(self.ui.scroll,0)

    async def test_long_messages_scroll_internally_then_return_to_composer(self):
        self.store.add('#testing','First','Older message')
        newest=self.store.add('#testing','Long','word '*110)
        self.ui.open_chat(self.chat);await self.ui.key('up')
        self.assertEqual(self.ui.message_actions.selected,newest)
        await self.ui.key('up');self.assertEqual(self.ui.message_actions.selected,newest);self.assertGreater(self.ui.scroll,0)
        for _ in range(60):await self.ui.key('up')
        self.assertEqual(self.ui.message_actions.selected,self.store.history('#testing')[0]['id'])
        for _ in range(80):await self.ui.key('down')
        self.assertIsNone(self.ui.message_actions.selected);self.assertEqual(self.ui.scroll,0)

    async def test_route_multi_byte_paths_collisions_unknown_and_missing(self):
        route=json.dumps({'kind':'flood','size':2,'hops':['aabb','ccdd','eeff'],'rssi':-93,'snr':4.5})
        for key,name in [('aabb'+'11'*30,'Hilltop'),('ccdd'+'11'*30,'One'),('ccdd'+'22'*30,'Two')]:
            with self.store.db:self.store.db.execute('INSERT INTO nodes VALUES(?,?)',(key,json.dumps({'public_key':key,'name':name})))
        self.store.add('#testing','Ari','Hello',route=route)
        self.ui.open_chat(self.chat);await self.ui.key('up');await self.ui.key('enter');await self.ui.key('x');await self.ui.key('enter')
        self.assertEqual(self.ui.screen,'message_route');lines=self.ui.message_actions.route_lines()
        self.assertIn('1. AABB · Hilltop ?',lines);self.assertIn('2. CCDD · 2 possible nodes',lines);self.assertIn('3. EEFF · Unknown',lines)
        self.assertEqual(self.ui.active_tab(),0);self.ui.render()
        await self.ui.key('escape');await self.ui.key('escape');await self.ui.key('escape');self.assertIsNone(self.ui.message_actions.selected)
        self.ui.message_actions.target={'route':None,'heard_hops':3}
        self.assertIn('Route not saved',self.ui.message_actions.route_lines()[0])

    async def test_capture_attaches_first_received_path_and_echo_routes(self):
        from openhop_core.protocol import Packet
        from openhop_core.protocol.constants import PAYLOAD_TYPE_GRP_TXT,ROUTE_TYPE_FLOOD
        p=Packet();p.header=(PAYLOAD_TYPE_GRP_TXT<<2)|ROUTE_TYPE_FLOOD;p.payload=bytearray(b'fixture payload');p.payload_len=len(p.payload);p.path_len=(1<<6)|2;p.path=bytearray.fromhex('aabbccdd')
        packet_hash=p.calculate_packet_hash().hex()
        backend=Backend(self.store);backend.radio_received(p.write_to(),-90,3)
        backend.channels={'#testing':0};backend.engine=SimpleNamespace(sync_next_message=lambda:None)
        event=SimpleNamespace(channel_idx=0,channel_name='#testing',text='Ari: Hello',sender_name='Ari',timestamp=1700000000,packet_hash=packet_hash.upper())
        await backend.channel_message(event)
        msg=self.store.history('#testing')[0];self.assertTrue(valid_route(msg['route']));self.assertEqual(json.loads(msg['route'])['hops'],['aabb','ccdd'])
        p.path_len=(1<<6)|1;p.path=bytearray.fromhex('eeff');backend.radio_received(p.write_to(),-80,5)
        self.assertEqual(json.loads(self.store.history('#testing')[0]['route'])['hops'],['aabb','ccdd'])
        p.payload=bytearray(b'other fixture');p.payload_len=len(p.payload)
        backend.radio_received(p.write_to(),-85,4)
        mid=self.store.add('#testing','Zero','Outgoing',status='sending');backend._outgoing_mid=mid
        backend.packet_sent(p)
        self.assertEqual(json.loads(self.store.history('#testing')[-1]['route'])['hops'],['eeff'])

    async def test_battery_toggle_persists_and_backup_routes_accepts_old_backups(self):
        self.ui.screen='settings';self.ui.selected=11;self.ui.battery=100
        await self.ui.key('enter');self.assertEqual(self.store.get('battery_display'),'percent');self.ui.render()
        route=json.dumps({'kind':'flood','size':3,'hops':['aabbcc'],'rssi':-90,'snr':4})
        self.store.add('#testing','Ari','Hello',route=route)
        data=snapshot(self.tmp.name);self.assertEqual(data['messages'][0]['route'],route)
        old=copy.deepcopy(data);old['messages'][0].pop('route');validate(old);self.assertIsNone(old['messages'][0]['route'])
        bad=copy.deepcopy(data);bad['messages'][0]['route']='{}'
        with self.assertRaises(ValueError):validate(bad)
        self.assertEqual(self.store.history('#testing')[0]['route'],route)
        apply_restore(self.store,data,'dummy-password')
        self.assertEqual(self.store.get('battery_display'),'percent');self.assertEqual(self.store.history('#testing')[0]['route'],route)
