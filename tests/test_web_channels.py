import asyncio
import json
from types import SimpleNamespace
from unittest.mock import patch
from meshcore_zero import web
try:
    import test_web
except ImportError:
    from tests import test_web

class ChannelTests(test_web.WebTests):
    async def test_join_types_normalization_and_no_keys_in_state(self):
        for name in ('testing','#testing','##testing'):
            status,data=await self.post('/api/join',{'type':'hashtag','name':name})
            self.assertEqual(status,200);self.assertEqual(data['chat'],'#testing')
        key='11223344556677889900aabbccddeeff'
        status,data=await self.post('/api/join',{'type':'private','name':'Family','key':key})
        self.assertEqual(status,200);self.assertTrue(data['chat'].startswith('private:'))
        raw=(await self.call('GET','/api/state'))[2];self.assertNotIn(key.encode(),raw)
        row=next(c for c in json.loads(raw)['chats'] if c['id']==data['chat']);self.assertEqual(row['type'],'private')
        self.assertEqual((await self.post('/api/join',{'type':'public'}))[1]['chat'],'public')
        for body in ({'type':'private','name':'Bad','key':'bad'}, {'type':'unknown','name':'x'}, {'type':'private','name':'Public','key':key}, {'type':'private','name':'Bad','key':'0'*32}):
            self.assertEqual((await self.post('/api/join',body))[0],400)
    async def test_leave_requires_confirmation_and_preserves_other_chats(self):
        self.backend.leave_channel=lambda cid:(self.store.leave(cid),self.backend.sync_channels())
        self.store.join('#testing');self.store.join('#keep')
        self.store.add('#testing','Peer','remove');self.store.add('#keep','Peer','retain')
        self.ui.chat={'id':'#testing'};self.ui.draft='draft';self.ui.drafts={'#testing':'draft','#keep':'keep draft'}
        self.ui.screen='channel_options';self.ui.channel_ui=SimpleNamespace(chat={'id':'#testing'})
        self.ui.leave_target={'id':'#testing'}
        self.assertEqual((await self.post('/api/leave',{'chat':'#testing'}))[0],400)
        await self.backend.send_lock.acquire()
        self.assertEqual((await self.post('/api/leave',{'chat':'#testing','confirm':True}))[0],409)
        self.backend.send_lock.release()
        self.assertEqual((await self.post('/api/leave',{'chat':'#testing','confirm':True}))[0],200)
        self.assertEqual(self.store.history('#testing'),[]);self.assertEqual(len(self.store.history('#keep')),1)
        self.assertEqual(self.ui.drafts,{'#keep':'keep draft'});self.assertEqual(self.ui.screen,'inbox')
        self.assertIsNone(self.ui.chat);self.assertIsNone(self.ui.channel_ui.chat);self.assertIsNone(self.ui.leave_target)
        dm=self.store.dm('a'*64,'Contact')
        self.assertEqual((await self.post('/api/leave',{'chat':dm,'confirm':True}))[0],400)
    async def test_observed_hops_use_hash_count_and_unknown_is_not_zero(self):
        def route(kind,hops):return json.dumps({'kind':kind,'size':3,'hops':hops,'rssi':-95,'snr':4})
        mid=self.store.add('public','Peer','two hops',route=route('flood',['aabbcc','ddeeff']))
        self.store.add('public','Peer','zero hops',route=route('flood',[]))
        self.store.add('public','Peer','unknown')
        self.store.add('public','Peer','direct route unknown',route=route('direct',[]))
        out=self.store.add('public','You','outgoing',status='sent')
        with self.store.db:self.store.db.execute('UPDATE messages SET heard_hops=3 WHERE id=?',(out,))
        data=self.server.state('public')['history']
        self.assertEqual([m['hops'] for m in data],[2,0,None,None,3]);self.assertEqual(data[-1]['sender'],'Zero')
        self.assertNotIn('route',data[0])
    async def test_device_gps_demand_is_local_expiring_and_manual_centre_remains(self):
        self.ui.map_ui=SimpleNamespace(centre=lambda:((1,2),'Manual'),dots=lambda _:[])
        self.ui.gps=SimpleNamespace(fresh=lambda:None,status='GPSD waiting')
        self.store.set('map_position','1,2');self.store.set('gps_broadcast','off')
        with patch.object(web.time,'monotonic',return_value=10):
            self.assertEqual((await self.post('/api/map/gps',{}))[0],200)
        self.assertEqual(self.server.gps_until,40)
        gps=self.server.map('gps');self.assertIsNone(gps['centre']);self.assertIn('waiting',gps['source'])
        self.ui.gps.fresh=lambda:SimpleNamespace(latitude=55.9,longitude=-3.2)
        self.assertEqual(self.server.map('gps')['centre'],(55.9,-3.2))
        self.assertEqual(self.server.map('manual')['centre'],(1.0,2.0))
        self.assertEqual(self.store.get('gps_broadcast'),'off');self.assertEqual(self.store.get('map_position'),'1,2')
        with self.assertRaises(ValueError):self.server.map('unknown')

for name in dir(test_web.WebTests):
    if name.startswith('test_') and name not in ChannelTests.__dict__:setattr(ChannelTests,name,None)
