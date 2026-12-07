import json
from types import SimpleNamespace
from unittest.mock import AsyncMock
from meshcore_zero.radio import Backend
try:
    import test_web
except ImportError:
    from tests import test_web

class SenderDMTests(test_web.WebTests):
    async def test_unique_channel_sender_opens_dm_without_sending(self):
        key='a'*64
        self.ui.nodes=lambda:[{'public_key':key,'name':'Alice 🔥','adv_type':1}]
        mid=self.store.add('public','Alice 🔥','hello')
        status,data=await self.post('/api/message-dm',{'chat':'public','message':mid})
        self.assertEqual((status,data),(200,{'chat':key}));self.assertFalse(self.backend.sent)
        self.assertEqual(next(c for c in self.store.chats() if c['id']==key)['kind'],'dm')
        self.assertEqual((await self.post('/api/send',{'chat':key,'text':'Private reply'}))[0],202)
        self.assertEqual(self.backend.sent,[(key,'Private reply')])
    async def test_ambiguous_unknown_non_chat_and_own_senders_are_not_guessed(self):
        first,second,own='a'*64,'b'*64,'c'*64
        nodes=[{'public_key':key,'name':'Alice','adv_type':kind} for key,kind in [(first,1),(second,1),(own,1),('d'*64,2)]]
        self.backend.engine.get_public_key=lambda:bytes.fromhex(own)
        self.ui.nodes=lambda:nodes
        mid=self.store.add('public','Alice','shared display name')
        status,data=await self.post('/api/message-dm',{'chat':'public','message':mid})
        self.assertEqual(status,200);self.assertEqual([n['key'] for n in data['candidates']],[first,second])
        self.assertFalse(any(c['kind']=='dm' for c in self.store.chats()))
        self.assertEqual((await self.post('/api/message-dm',{'chat':'public','message':mid,'key':'d'*64}))[0],400)
        self.assertEqual((await self.post('/api/message-dm',{'chat':'public','message':mid,'key':second}))[1],{'chat':second})
        unknown=self.store.add('public','Ali','No prefix guessing')
        self.assertEqual((await self.post('/api/message-dm',{'chat':'public','message':unknown}))[1]['candidates'],[])
        self.store.join('#testing')
        self.assertEqual((await self.post('/api/message-dm',{'chat':'#testing','message':mid}))[0],404)
        out=self.store.add('public','You','own',status='sent')
        self.assertEqual((await self.post('/api/message-dm',{'chat':'public','message':out}))[0],400)
    async def test_received_dm_uses_key_despite_renamed_contact_and_web_send_waits_for_ack(self):
        key='a'*64;backend=Backend(self.store)
        backend.engine=SimpleNamespace(is_running=True,prefs=SimpleNamespace(node_name='Zero'),
            get_contact_by_key=lambda _:SimpleNamespace(name='Contact now'),sync_next_message=lambda:None,
            send_text_message=AsyncMock(return_value=SimpleNamespace(success=True)))
        self.ui.backend=backend
        await backend.direct_message(SimpleNamespace(sender_key=bytes.fromhex(key),text='Private incoming',timestamp=1700000000,packet_hash='dm-fixture'))
        mid=self.store.history(key)[0]['id']
        self.ui.nodes=lambda:[]
        self.assertEqual((await self.post('/api/message-dm',{'chat':key,'message':mid}))[1],{'chat':key})
        state=self.server.state(key)
        self.assertEqual(state['history'][0]['text'],'Private incoming')
        self.assertEqual((await self.post('/api/send',{'chat':key,'text':'Private answer'}))[0],202)
        backend.engine.send_text_message.assert_awaited_once_with(bytes.fromhex(key),'Private answer',wait_for_ack=True)
        self.assertEqual(self.store.history(key)[-1]['status'],'delivered')

for name in dir(test_web.WebTests):
    if name.startswith('test_') and name not in SenderDMTests.__dict__:setattr(SenderDMTests,name,None)
