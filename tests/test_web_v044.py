import json
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"vendor"))
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from meshcore_zero.radio import Backend
from meshcore_zero.repeater_passwords import RepeaterPasswords
from openhop_core import LocalIdentity
from openhop_core.companion.contact_store import ContactStore
try:
    import test_web
except ImportError:
    from tests import test_web

class Improvements(test_web.WebTests):
    async def test_password_saved_only_after_success_and_explicit_forget(self):
        key='ab'*32
        self.ui.nodes=lambda:[{'public_key':key,'adv_type':2,'name':'Repeater'}]
        passwords=self.ui.repeater_passwords=RepeaterPasswords(self.store)
        for succeeds in (False,True):
            request=AsyncMock(return_value=({},None)) if succeeds else AsyncMock(side_effect=ValueError('denied'))
            with patch('meshcore_zero.web_repeater.request_status',request):
                result=await self.post('/api/repeater',{'key':key,'action':'status','password':'example','save_password':True})
                self.assertEqual(result[0],202);await self.server.repeaters.task
            self.assertEqual(passwords.get(key),'example' if succeeds else None)
        nodes=self.server.nodes();self.assertTrue(nodes[0]['saved_password'])
        self.assertNotIn('example',json.dumps(nodes)+json.dumps(self.server.repeaters.result))
        blob=self.store.db.execute('SELECT encrypted FROM repeater_passwords').fetchone()[0]
        self.assertNotIn(b'example',blob)
        with patch('meshcore_zero.web_repeater.request_status',AsyncMock(side_effect=ValueError('denied'))):
            await self.post('/api/repeater',{'key':key,'action':'status','password':'wrong','save_password':True});await self.server.repeaters.task
        self.assertEqual(passwords.get(key),'example')
        self.backend.engine=None
        self.assertEqual((await self.post('/api/repeater',{'key':key,'action':'forget'}))[0],400)
        self.assertEqual((await self.post('/api/repeater',{'key':key,'action':'forget','confirm':True}))[0],202)
        self.assertIsNone(passwords.get(key));self.assertFalse(self.server.nodes()[0]['saved_password'])

    async def test_add_contact_validates_key_and_preserves_learned_route(self):
        backend=Backend(self.store);contacts=ContactStore();own=LocalIdentity().get_public_key()
        backend.engine=SimpleNamespace(is_running=True,get_public_key=lambda:own,
            get_contact_by_key=contacts.get_by_key,add_update_contact=contacts.add,contacts=contacts)
        self.ui.backend=backend
        key=LocalIdentity().get_public_key().hex()
        status,result=await self.post('/api/contact',{'key':key,'name':'Peer 🔥'})
        self.assertEqual((status,result),(200,{'chat':key}));self.assertFalse(self.backend.sent)
        contact=contacts.get_by_key(bytes.fromhex(key));contact.out_path_len=1;contact.out_path=b'\x42'
        self.assertEqual(backend.ensure_contact(key,'Other name'),key)
        self.assertEqual((contact.name,contact.out_path_len,contact.out_path),('Peer 🔥',1,b'\x42'))
        for bad in ('00'*32,'ab',own.hex()):
            self.assertEqual((await self.post('/api/contact',{'key':bad,'name':'Peer'}))[0],400)
        contacts.remove(bytes.fromhex(key))
        backend.engine.send_text_message=AsyncMock(return_value=SimpleNamespace(success=True))
        backend.engine.prefs=SimpleNamespace(node_name='Zero')
        await backend.send(next(c for c in self.store.chats() if c['id']==key),'hello')
        self.assertIsNotNone(contacts.get_by_key(bytes.fromhex(key)))
        self.assertEqual(self.store.history(key)[-1]['status'],'delivered')

    async def test_sender_lookup_includes_existing_dm_without_node_record(self):
        key='ab'*32;self.store.dm(key,'Known peer')
        mid=self.store.add('public','Known peer','hello')
        self.assertEqual((await self.post('/api/message-dm',{'chat':'public','message':mid}))[1],{'chat':key})

for name in dir(test_web.WebTests):
    if name.startswith('test_') and name not in Improvements.__dict__:setattr(Improvements,name,None)
